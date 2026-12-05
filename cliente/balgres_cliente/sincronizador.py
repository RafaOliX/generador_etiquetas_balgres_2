# -*- coding: utf-8 -*-
"""Sincronizacion en segundo plano. Nunca bloquea la generacion de etiquetas.

Cada ciclo: reloj -> maestros -> bloque de numeros -> etiquetas -> PDFs.
Sin red: espera y reintenta con espera creciente (30 s, maximo 5 min).
Los maestros se bajan al arrancar y, despues, solo si el operario esta ocioso.
"""

import json
import logging
import os
import threading
import time
import uuid
from datetime import datetime

from .api import Conflicto, ErrorRed, ErrorServidor
from .maestros import ErrorMaestros, Maestros, META_MAESTROS

LOG = logging.getLogger("balgres.sync")
ESPERA_BASE = 30
ESPERA_MAX = 300
DESFASE_MAX = 300
OCIOSO_SEG = 120
META_SOLICITUD = "solicitud_bloque"


class Sincronizador(object):
    def __init__(self, almacen, api, estacion, tamano, umbral, espera=ESPERA_BASE,
                 ocioso=OCIOSO_SEG):
        self.almacen = almacen
        self.api = api
        self.estacion = estacion
        self.tamano = tamano
        self.umbral = umbral
        self.espera = espera
        self.ocioso = ocioso
        self.conectado = False
        self.desfase = None
        self.maestros_nuevos = False
        self._arranque = True
        self._ultima_actividad = time.time()
        self._maestros_rechazada = None
        self._fallos = 0
        self._parar = threading.Event()
        self._despertar = threading.Event()
        self._hilo = None

    # ---------- control del hilo ----------
    def iniciar(self):
        self._hilo = threading.Thread(target=self._bucle, name="sincronizador")
        self._hilo.daemon = True
        self._hilo.start()

    def detener(self):
        self._parar.set()
        self._despertar.set()

    def despertar(self):
        """Pide un ciclo inmediato, por ejemplo tras generar una etiqueta."""
        self._despertar.set()

    def marcar_actividad(self):
        """La interfaz lo llama cuando el operario toca algo."""
        self._ultima_actividad = time.time()

    def tomar_maestros_nuevos(self):
        """True una sola vez por cada cambio de maestros descargado."""
        nuevos = self.maestros_nuevos
        self.maestros_nuevos = False
        return nuevos

    def resumen(self):
        return {
            "conectado": self.conectado,
            "pendientes": self.almacen.contar_pendientes(),
            "numeros": self.almacen.disponibles(),
            "desfase": self.desfase,
            "reloj_mal": self.desfase is not None and abs(self.desfase) > DESFASE_MAX,
        }

    def _bucle(self):
        while not self._parar.is_set():
            try:
                self.ciclo()
                self._fallos = 0
            except Exception as e:
                self._fallos += 1
                LOG.warning("Ciclo de sincronizacion fallo (%d): %s", self._fallos, e)
            if self._fallos:
                espera = min(self.espera * (2 ** min(self._fallos, 4)), ESPERA_MAX)
            else:
                espera = self.espera
            self._despertar.wait(espera)
            self._despertar.clear()

    # ---------- ciclo ----------
    def ciclo(self):
        try:
            estado = self._consultar_reloj()
            self._revisar_maestros(estado)
            self._asegurar_bloque()
            self._enviar_pendientes()
        except ErrorRed:
            self.conectado = False
            raise
        self.conectado = True

    def _consultar_reloj(self):
        r = self.api.estado()
        hora = datetime.strptime(r["hora_servidor"], "%Y-%m-%d %H:%M:%S")
        self.desfase = (datetime.now() - hora).total_seconds()
        if abs(self.desfase) > DESFASE_MAX:
            LOG.warning("Reloj de la PC desfasado %.0f s respecto del servidor", self.desfase)
        return r

    def _ocioso(self):
        return time.time() - self._ultima_actividad >= self.ocioso

    def _revisar_maestros(self, estado):
        remota = estado.get("maestros_version")
        if remota is None:
            return
        cache = self.almacen.leer_meta(META_MAESTROS)
        local = cache.get("version", 0) if cache else 0
        if remota == local:
            self._arranque = False
            return
        if remota == self._maestros_rechazada:
            return
        if not (self._arranque or self._ocioso()):
            return
        try:
            datos = self.api.maestros()
        except ErrorServidor as e:
            LOG.warning("No se pudieron bajar los maestros: %s", e)
            return
        try:
            Maestros.desde_dict(datos)
        except ErrorMaestros as e:
            LOG.error("Maestros version %s rechazados: %s", remota, e)
            self._maestros_rechazada = remota
            return
        self.almacen.guardar_meta(META_MAESTROS, datos)
        self.maestros_nuevos = True
        self._arranque = False
        LOG.info("Maestros actualizados a la version %s", datos["version"])

    def _asegurar_bloque(self):
        if self.almacen.disponibles() >= self.umbral:
            return
        # Mismo solicitud_id mientras no llegue respuesta: el servidor devuelve el mismo bloque.
        solicitud = self.almacen.leer_meta(META_SOLICITUD) or uuid.uuid4().hex
        self.almacen.guardar_meta(META_SOLICITUD, solicitud)
        r = self.api.pedir_bloque(self.estacion, self.tamano, solicitud)
        self.almacen.agregar_bloque(r["desde"], r["hasta"])
        self.almacen.guardar_meta(META_SOLICITUD, None)
        LOG.info("Bloque recibido: %s a %s", r["desde"], r["hasta"])

    def _enviar_pendientes(self):
        # Repite mientras haya avance. Una etiqueta con 409 no bloquea a las demas.
        while not self._parar.is_set():
            lote = self.almacen.pendientes_envio()
            if not lote:
                return
            avance = False
            for fila in lote:
                if not fila["enviada"]:
                    if not self._enviar_registro(fila):
                        continue
                    avance = True
                if self._necesita_pdf(fila) and self._subir_pdf(fila):
                    avance = True
            if not avance:
                return

    def _enviar_registro(self, fila):
        registro = json.loads(fila["datos"])
        registro["uid"] = fila["uid"]
        registro["numero"] = fila["numero"]
        registro["estado"] = fila["estado"]
        registro["estacion"] = self.estacion
        try:
            self.api.enviar_etiqueta(registro)
        except Conflicto as e:
            LOG.error("Numero %s en conflicto con el servidor: %s", fila["numero"], e.detalle)
            self.almacen.registrar_error_envio(fila["uid"], "409 " + e.detalle)
            return False
        except ErrorServidor as e:
            LOG.error("Etiqueta %s rechazada: %s", fila["numero"], e)
            self.almacen.registrar_error_envio(fila["uid"], str(e))
            return False
        self.almacen.marcar_enviada(fila["uid"], fila["estado"])
        return True

    @staticmethod
    def _necesita_pdf(fila):
        return fila["estado"] != "anulada" and bool(fila["pdf_path"]) and not fila["pdf_enviado"]

    def _subir_pdf(self, fila):
        if not os.path.exists(fila["pdf_path"]):
            LOG.error("Falta el PDF %s; no se puede subir", fila["pdf_path"])
            return False
        try:
            self.api.subir_pdf(fila["uid"], fila["pdf_path"])
        except ErrorServidor as e:
            LOG.error("PDF de etiqueta %s rechazado: %s", fila["numero"], e)
            self.almacen.registrar_error_envio(fila["uid"], "pdf " + str(e))
            return False
        self.almacen.marcar_pdf_enviado(fila["uid"])
        return True

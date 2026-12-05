# -*- coding: utf-8 -*-
"""Sincronizacion en segundo plano. Nunca bloquea la generacion de etiquetas.

Cada ciclo: reloj -> bloque de numeros -> etiquetas -> PDFs.
Sin red: espera y reintenta con espera creciente (30 s, maximo 5 min).
"""

import json
import logging
import os
import threading
import uuid
from datetime import datetime

from .api import Conflicto, ErrorRed, ErrorServidor

LOG = logging.getLogger("balgres.sync")
ESPERA_BASE = 30
ESPERA_MAX = 300
DESFASE_MAX = 300
META_SOLICITUD = "solicitud_bloque"


class Sincronizador(object):
    def __init__(self, almacen, api, estacion, tamano, umbral, espera=ESPERA_BASE):
        self.almacen = almacen
        self.api = api
        self.estacion = estacion
        self.tamano = tamano
        self.umbral = umbral
        self.espera = espera
        self.conectado = False
        self.desfase = None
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
            self._consultar_reloj()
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

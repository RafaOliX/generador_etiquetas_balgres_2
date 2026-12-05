# -*- coding: utf-8 -*-
"""Caso de uso: generar e imprimir una etiqueta.

Orden fijo:  numero (local) -> registro -> PDF -> impresion -> estado.
Nunca depende de la red. No existe reimpresion: si algo falla despues de
tomar el numero, ese numero queda ANULADO y se genera una etiqueta nueva.
"""

import logging
import os
import threading

from .errores import ErrorEtiqueta

LOG = logging.getLogger("balgres.servicio")


class Resultado(object):
    def __init__(self, numero, ruta_pdf):
        self.numero = numero
        self.ruta_pdf = ruta_pdf


class Servicio(object):
    def __init__(self, almacen, generador_pdf, impresor, dir_pdf):
        self.almacen = almacen
        self.generador_pdf = generador_pdf
        self.impresor = impresor
        self.dir_pdf = dir_pdf
        self._candado = threading.Lock()

    def generar(self, etiqueta):
        """Lanza ErrorValidacion y SinNumeros ANTES de consumir un numero.
        Lanza ErrorEtiqueta si falla despues de consumirlo."""
        etiqueta.normalizar().validar()
        with self._candado:
            numero = self.almacen.tomar_numero(etiqueta.uid, etiqueta.a_dict())
            ruta = os.path.join(self.dir_pdf, "{:06d}.pdf".format(numero))
            try:
                self.generador_pdf.crear_pdf(etiqueta, numero, ruta)
                self.almacen.actualizar_etiqueta(etiqueta.uid, pdf_path=ruta)
                self.impresor.imprimir(ruta)
            except Exception as e:
                LOG.error("Etiqueta %s anulada: %s", numero, e)
                self.almacen.actualizar_etiqueta(etiqueta.uid, estado="anulada")
                raise ErrorEtiqueta(numero, e)
            self.almacen.actualizar_etiqueta(etiqueta.uid, estado="impresa")
            LOG.info("Etiqueta %s impresa", numero)
            return Resultado(numero, ruta)

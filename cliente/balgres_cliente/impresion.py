# -*- coding: utf-8 -*-
"""Impresion silenciosa con SumatraPDF.

Sumatra confirma que envio el trabajo a la cola de Windows, no que la
impresora haya impreso (un atasco de papel no se detecta por software).
"""

import logging
import os
import subprocess

from .errores import ErrorImpresion

LOG = logging.getLogger("balgres.impresion")
TIMEOUT_SEG = 60


class ImpresorSumatra(object):
    def __init__(self, ruta_sumatra, impresora=""):
        self.ruta_sumatra = ruta_sumatra
        self.impresora = (impresora or "").strip()

    def comando(self, pdf):
        if self.impresora:
            return [self.ruta_sumatra, "-print-to", self.impresora, pdf, "-silent"]
        return [self.ruta_sumatra, "-print-to-default", pdf, "-silent"]

    def imprimir(self, pdf):
        if not os.path.exists(self.ruta_sumatra):
            raise ErrorImpresion("No se encuentra SumatraPDF.exe: {}".format(self.ruta_sumatra))
        if not os.path.exists(pdf):
            raise ErrorImpresion("No existe el PDF a imprimir: {}".format(pdf))
        try:
            codigo = subprocess.call(self.comando(pdf), timeout=TIMEOUT_SEG)
        except subprocess.TimeoutExpired:
            raise ErrorImpresion("SumatraPDF no respondio en {} s".format(TIMEOUT_SEG))
        except OSError as e:
            raise ErrorImpresion("No se pudo ejecutar SumatraPDF: {}".format(e))
        if codigo != 0:
            raise ErrorImpresion("SumatraPDF devolvio el codigo {}".format(codigo))
        LOG.info("Enviado a la cola de impresion: %s", pdf)

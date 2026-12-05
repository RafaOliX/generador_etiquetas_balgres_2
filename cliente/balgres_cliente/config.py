# -*- coding: utf-8 -*-
"""Configuracion del cliente. Todo sale de config.ini junto al ejecutable."""

import os
import sys
import configparser

DEFECTOS = {
    "servidor": {
        "url": "http://192.0.0.47:8080",
        "token": "",
        "timeout": "3",
    },
    "estacion": {
        "id": "PC-ETIQUETAS-01",
    },
    "bloques": {
        "tamano": "500",
        "umbral": "150",
    },
    "impresion": {
        "impresora": "",
        "sumatra": "SumatraPDF.exe",
    },
    "rutas": {
        "datos": "data",
        "plantilla": "plantilla_etiqueta.docx",
    },
}


def carpeta_base():
    """Carpeta del .exe (compilado) o de cliente/ (desarrollo)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config(object):
    def __init__(self, ruta_ini=None):
        self.base = carpeta_base()
        self.ruta_ini = ruta_ini or os.path.join(self.base, "config.ini")
        cp = configparser.ConfigParser()
        for seccion, valores in DEFECTOS.items():
            cp[seccion] = valores
        if os.path.exists(self.ruta_ini):
            cp.read(self.ruta_ini, encoding="utf-8")
        self._cp = cp

    def _ruta(self, valor):
        return valor if os.path.isabs(valor) else os.path.join(self.base, valor)

    @property
    def url(self):
        return self._cp.get("servidor", "url").rstrip("/")

    @property
    def token(self):
        return self._cp.get("servidor", "token")

    @property
    def timeout(self):
        return self._cp.getfloat("servidor", "timeout")

    @property
    def estacion(self):
        return self._cp.get("estacion", "id")

    @property
    def bloque_tamano(self):
        return self._cp.getint("bloques", "tamano")

    @property
    def bloque_umbral(self):
        return self._cp.getint("bloques", "umbral")

    @property
    def impresora(self):
        return self._cp.get("impresion", "impresora").strip()

    @property
    def sumatra(self):
        return self._ruta(self._cp.get("impresion", "sumatra"))

    @property
    def dir_datos(self):
        return self._ruta(self._cp.get("rutas", "datos"))

    @property
    def dir_pdf(self):
        return os.path.join(self.dir_datos, "pdf")

    @property
    def dir_logs(self):
        return os.path.join(self.dir_datos, "logs")

    @property
    def ruta_db(self):
        return os.path.join(self.dir_datos, "cliente.db")

    @property
    def plantilla(self):
        return self._ruta(self._cp.get("rutas", "plantilla"))

    def crear_carpetas(self):
        for d in (self.dir_datos, self.dir_pdf, self.dir_logs):
            if not os.path.isdir(d):
                os.makedirs(d)

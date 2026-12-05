# -*- coding: utf-8 -*-
"""SOLO DESARROLLO: abre la interfaz con Word, impresora y servidor simulados.

    python3 herramientas/probar_interfaz.py [--sin-red] [--falla] [--reloj-mal]

--sin-red     el servidor no responde
--falla       la impresora falla siempre (etiqueta anulada)
--reloj-mal   el servidor reporta una hora 15 anios distinta
"""

import os
import sys
import tempfile
import time
import tkinter as tk
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cliente"))
from balgres_cliente.almacen import Almacen  # noqa: E402
from balgres_cliente.api import ErrorRed  # noqa: E402
from balgres_cliente.errores import ErrorImpresion  # noqa: E402
from balgres_cliente.interfaz import App  # noqa: E402
from balgres_cliente.servicio import Servicio  # noqa: E402
from balgres_cliente.sincronizador import Sincronizador  # noqa: E402


class GeneradorFalso(object):
    def crear_pdf(self, etiqueta, numero, ruta):
        time.sleep(2)  # simula a Word
        with open(ruta, "wb") as f:
            f.write(b"%PDF")


class ImpresorFalso(object):
    def __init__(self, falla):
        self.falla = falla

    def imprimir(self, pdf):
        if self.falla:
            raise ErrorImpresion("sin papel")


class ApiFalsa(object):
    def __init__(self, sin_red, reloj_mal):
        self.sin_red = sin_red
        self.reloj_mal = reloj_mal
        self.siguiente = 1000

    def _red(self):
        if self.sin_red:
            raise ErrorRed("sin red")

    def estado(self):
        self._red()
        hora = datetime.now()
        if self.reloj_mal:
            hora = hora - timedelta(days=5000)
        return {"hora_servidor": hora.strftime("%Y-%m-%d %H:%M:%S"), "version_api": "1"}

    def pedir_bloque(self, estacion, cantidad, solicitud_id):
        self._red()
        desde = self.siguiente
        self.siguiente += cantidad
        return {"desde": desde, "hasta": desde + cantidad - 1}

    def enviar_etiqueta(self, registro):
        self._red()
        return {}

    def subir_pdf(self, uid, ruta):
        self._red()


def main():
    d = tempfile.mkdtemp()
    almacen = Almacen(os.path.join(d, "dev.db"))
    almacen.agregar_bloque(7640, 7690)
    servicio = Servicio(almacen, GeneradorFalso(), ImpresorFalso("--falla" in sys.argv), d)
    api = ApiFalsa("--sin-red" in sys.argv, "--reloj-mal" in sys.argv)
    sync = Sincronizador(almacen, api, "PC-DEV", 20, 5, espera=5)
    root = tk.Tk()
    App(root, almacen, servicio, sync)
    sync.iniciar()
    root.mainloop()


if __name__ == "__main__":
    main()

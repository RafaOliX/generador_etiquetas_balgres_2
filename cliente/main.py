# -*- coding: utf-8 -*-
"""Punto de entrada del cliente: python main.py (o el .exe compilado)."""

import logging
import os
import tkinter as tk
from tkinter import messagebox

from balgres_cliente.almacen import Almacen
from balgres_cliente.api import ClienteApi
from balgres_cliente.config import Config
from balgres_cliente.impresion import ImpresorSumatra
from balgres_cliente.interfaz import App
from balgres_cliente.logs import configurar_logs
from balgres_cliente.servicio import Servicio
from balgres_cliente.sincronizador import Sincronizador
from balgres_cliente.word import GeneradorWord


def main():
    cfg = Config()
    cfg.crear_carpetas()
    configurar_logs(cfg.dir_logs)
    log = logging.getLogger("balgres")
    try:
        almacen = Almacen(cfg.ruta_db)
        api = ClienteApi(cfg.url, cfg.token, cfg.timeout)
        sync = Sincronizador(almacen, api, cfg.estacion, cfg.bloque_tamano, cfg.bloque_umbral)
        generador = GeneradorWord(cfg.plantilla, os.path.join(cfg.dir_datos, "temp"))
        impresor = ImpresorSumatra(cfg.sumatra, cfg.impresora)
        servicio = Servicio(almacen, generador, impresor, cfg.dir_pdf)
        root = tk.Tk()
        try:
            root.iconbitmap(default=os.path.join(cfg.base, "balgres.ico"))
        except tk.TclError:
            log.warning("No se pudo cargar el icono")
        App(root, almacen, servicio, sync)
        sync.iniciar()
        root.mainloop()
    except Exception as e:
        log.exception("El programa no pudo iniciar")
        aviso = tk.Tk()
        aviso.withdraw()
        messagebox.showerror("Balgres", "No se pudo iniciar el programa.\n"
                             "Avise a Sistemas.\n\n{}".format(e))


if __name__ == "__main__":
    main()

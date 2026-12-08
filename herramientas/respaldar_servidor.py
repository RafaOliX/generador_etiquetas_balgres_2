# -*- coding: utf-8 -*-
"""Respaldo del servidor: copia consistente de servidor.db (API de backup de
SQLite, segura con el servicio corriendo) y copia de los PDF que falten. Uso:

    python herramientas/respaldar_servidor.py CARPETA_DATOS CARPETA_RESPALDO [RETENER]

RETENER = cuantas copias de la base se conservan (14 por defecto).
"""

import os
import shutil
import sqlite3
import sys
from datetime import datetime


def respaldar(datos, destino, retener=14):
    origen = os.path.join(datos, "servidor.db")
    if not os.path.exists(origen):
        raise SystemExit("No existe " + origen)
    if not os.path.isdir(destino):
        os.makedirs(destino)
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    salida = os.path.join(destino, "servidor_{}.db".format(sello))
    tmp = salida + ".tmp"
    src = sqlite3.connect(origen, timeout=30)
    dst = sqlite3.connect(tmp)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    c = sqlite3.connect(tmp)
    try:
        estado = c.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        c.close()
    if estado != "ok":
        os.remove(tmp)
        raise SystemExit("Respaldo danado: " + estado)
    os.replace(tmp, salida)

    copias = sorted(f for f in os.listdir(destino)
                    if f.startswith("servidor_") and f.endswith(".db"))
    for f in copias[:-retener]:
        os.remove(os.path.join(destino, f))

    nuevos = 0
    pdf_origen = os.path.join(datos, "pdf")
    for carpeta, _, archivos in os.walk(pdf_origen):
        rel = os.path.relpath(carpeta, pdf_origen)
        for nombre in archivos:
            if not nombre.endswith(".pdf"):
                continue
            dest = os.path.join(destino, "pdf", rel, nombre)
            if not os.path.exists(dest):
                if not os.path.isdir(os.path.dirname(dest)):
                    os.makedirs(os.path.dirname(dest))
                shutil.copy2(os.path.join(carpeta, nombre), dest)
                nuevos += 1
    print("Respaldo OK: {} | PDF nuevos copiados: {}".format(salida, nuevos))


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        print(__doc__)
        sys.exit(2)
    respaldar(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) == 4 else 14)

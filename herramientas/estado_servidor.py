# -*- coding: utf-8 -*-
"""Resumen de solo lectura de servidor.db. Lo usa diagnostico_servidor.ps1. Uso:

    python herramientas/estado_servidor.py RUTA/servidor.db
"""

import os
import sqlite3
import sys

if len(sys.argv) != 2 or not os.path.exists(sys.argv[1]):
    print(__doc__)
    sys.exit(2)
c = sqlite3.connect(sys.argv[1], timeout=10)
print("integridad: " + c.execute("PRAGMA integrity_check").fetchone()[0])
n, ultimo, recibida = c.execute(
    "SELECT COUNT(*), COALESCE(MAX(numero), 0), COALESCE(MAX(recibido), '-') "
    "FROM etiquetas").fetchone()
print("etiquetas: {} | ultimo numero {} | ultima recibida {}".format(n, ultimo, recibida))
print("anuladas: {}".format(c.execute(
    "SELECT COUNT(*) FROM etiquetas WHERE estado = 'anulada'").fetchone()[0]))
print("sin pdf: {}".format(c.execute(
    "SELECT COUNT(*) FROM etiquetas WHERE pdf_path IS NULL AND estado != 'anulada'"
).fetchone()[0]))
b, hasta = c.execute("SELECT COUNT(*), COALESCE(MAX(hasta), 0) FROM bloques").fetchone()
print("bloques: {} | ultimo numero entregado {}".format(b, hasta))

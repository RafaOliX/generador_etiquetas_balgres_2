# -*- coding: utf-8 -*-
"""Cambia el numero donde continua la secuencia. Uso:

    python herramientas/reiniciar_secuencia.py BASE NUMERO
        Salta HACIA ADELANTE hasta NUMERO. No borra nada.

    python herramientas/reiniciar_secuencia.py BASE NUMERO --borrar-pruebas
        BORRA todas las etiquetas y bloques y empieza en NUMERO. Solo si todo es prueba.
"""

import os
import sqlite3
import sys
import uuid
from datetime import datetime

args = [a for a in sys.argv[1:] if a != "--borrar-pruebas"]
borrar = "--borrar-pruebas" in sys.argv
if len(args) != 2 or not args[1].isdigit() or int(args[1]) < 1 or not os.path.exists(args[0]):
    print(__doc__)
    sys.exit(2)
numero = int(args[1])

c = sqlite3.connect(args[0], timeout=10, isolation_level=None)
total, ultima = c.execute("SELECT COUNT(*), MAX(numero) FROM etiquetas").fetchone()
bloques = c.execute("SELECT estacion, desde, hasta FROM bloques ORDER BY desde").fetchall()
print("Etiquetas: {} | ultima: {}".format(total, ultima))
for b in bloques:
    print("Bloque {}: {} a {}".format(*b))

if borrar:
    if input("Escriba BORRAR si TODO es prueba: ") != "BORRAR":
        sys.exit("Cancelado, no se cambio nada")

c.execute("BEGIN IMMEDIATE")
if borrar:
    c.execute("DELETE FROM etiquetas")
    c.execute("DELETE FROM bloques")
entregado = c.execute("SELECT MAX(hasta) FROM bloques").fetchone()[0]
usada = c.execute("SELECT MAX(numero) FROM etiquetas").fetchone()[0]
minimo = max(entregado or 0, usada or 0) + 1
if numero < minimo:
    c.execute("ROLLBACK")
    sys.exit("RECHAZADO: el minimo permitido es {} (habria duplicados)".format(minimo))
if entregado is None:
    c.execute("INSERT OR REPLACE INTO meta (clave, valor) VALUES ('primer_numero', ?)",
              (str(numero),))
elif numero > entregado + 1:
    # Un bloque ficticio marca como entregados los numeros que se saltan.
    c.execute("INSERT INTO bloques (solicitud_id, estacion, desde, hasta, creado) "
              "VALUES (?, 'SALTO', ?, ?, ?)",
              (uuid.uuid4().hex, entregado + 1, numero - 1,
               datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
c.execute("COMMIT")
print("Listo: el proximo bloque empieza en {}".format(numero))

# -*- coding: utf-8 -*-
"""Carga los maestros de maestros_default.py en una base NUEVA del servidor y fija
el primer numero de la secuencia (solo antes de entregar el primer bloque). Uso:

    python3 herramientas/sembrar_servidor.py servidor/data/servidor.db 7640

Si la base ya tiene maestros se niega, para no borrar los cambios hechos con
maestros_servidor.py. --forzar los reemplaza todos (el primer numero es opcional).
"""

import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "cliente"))
sys.path.insert(0, os.path.join(RAIZ, "servidor"))
from app.db import Base, sembrar_maestros  # noqa: E402
from balgres_cliente import maestros_default as m  # noqa: E402

forzar = "--forzar" in sys.argv
args = [a for a in sys.argv[1:] if a != "--forzar"]
if len(args) not in (1, 2):
    print(__doc__)
    sys.exit(2)
db = Base(args[0])
with db.tx() as c:
    hay = c.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
if hay and not forzar:
    print("La base ya tiene {} productos. Use maestros_servidor.py o --forzar.".format(hay))
    sys.exit(1)
primer = int(args[1]) if len(args) == 2 else None
version = sembrar_maestros(db, m.PRODUCTOS, m.EMPAQUES, m.FORMATOS, m.CALIDADES,
                           m.CALIBRES, primer_numero=primer)
print("Maestros sembrados. maestros_version =", version)

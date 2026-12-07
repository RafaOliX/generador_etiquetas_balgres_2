# -*- coding: utf-8 -*-
"""Carga los maestros de maestros_default.py en la base del servidor y fija el
primer numero de la secuencia (solo antes de entregar el primer bloque). Uso:

    python3 herramientas/sembrar_servidor.py servidor/data/servidor.db 7640
"""

import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "cliente"))
sys.path.insert(0, os.path.join(RAIZ, "servidor"))
from app.db import Base, sembrar_maestros  # noqa: E402
from balgres_cliente import maestros_default as m  # noqa: E402

if len(sys.argv) != 3:
    print(__doc__)
    sys.exit(2)
version = sembrar_maestros(Base(sys.argv[1]), m.PRODUCTOS, m.EMPAQUES, m.FORMATOS,
                           m.CALIDADES, m.CALIBRES, primer_numero=int(sys.argv[2]))
print("Maestros sembrados. maestros_version =", version)

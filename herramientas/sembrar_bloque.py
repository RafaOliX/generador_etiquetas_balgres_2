# -*- coding: utf-8 -*-
"""SOLO DESARROLLO: carga un bloque de numeros en la base local del cliente
mientras no existe el servidor. Uso:

    python3 herramientas/sembrar_bloque.py 900001 900050 cliente/data/cliente.db
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cliente"))
from balgres_cliente.almacen import Almacen  # noqa: E402

if len(sys.argv) != 4:
    print(__doc__)
    sys.exit(2)
a = Almacen(sys.argv[3])
a.agregar_bloque(int(sys.argv[1]), int(sys.argv[2]))
print("Disponibles:", a.disponibles())

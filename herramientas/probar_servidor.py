# -*- coding: utf-8 -*-
"""SOLO DESARROLLO: ejecuta el sincronizador real contra un servidor real. Uso:

    python3 herramientas/probar_servidor.py http://127.0.0.1:8089 prueba
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cliente"))
from balgres_cliente.almacen import Almacen  # noqa: E402
from balgres_cliente.api import ClienteApi  # noqa: E402
from balgres_cliente.maestros import cargar_maestros  # noqa: E402
from balgres_cliente.sincronizador import Sincronizador  # noqa: E402

if len(sys.argv) != 3:
    print(__doc__)
    sys.exit(2)

d = tempfile.mkdtemp()
a = Almacen(os.path.join(d, "c.db"))
s = Sincronizador(a, ClienteApi(sys.argv[1], sys.argv[2], 3), "PC-PRUEBA", 10, 5)
s.ciclo()
m = cargar_maestros(a)
print("conectado:", s.conectado, "| desfase s:", round(s.desfase))
print("numeros:", a.disponibles(), "| proximo:", a.proximo_numero())
print("productos:", len(m.productos), "| version:", m.version)

datos = {"uid": "uid-prueba-1", "producto": "ACACIA", "formato": "48X48", "empaque": "BA",
         "calidad": "A", "tono": 25, "calibre": "C", "num_cajas": 10, "seleccionadora": "15",
         "turno": "1", "codigo_producto": "E672351B29", "fecha_local": "2026-12-05 14:02:58"}
n = a.tomar_numero("uid-prueba-1", datos)
ruta = os.path.join(d, "x.pdf")
with open(ruta, "wb") as f:
    f.write(b"%PDF-1.4 prueba")
a.actualizar_etiqueta("uid-prueba-1", pdf_path=ruta, estado="impresa")
s.ciclo()
print("etiqueta", n, "| pendientes:", a.contar_pendientes())

# -*- coding: utf-8 -*-
"""SOLO DESARROLLO: ejecuta el sincronizador real contra un servidor real. Uso:

    python3 herramientas/probar_servidor.py http://127.0.0.1:8089 prueba

Cada corrida usa una base local nueva y un uid nuevo, asi que pide un bloque
nuevo y crea una etiqueta nueva en el servidor.
"""

import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cliente"))
from balgres_cliente.almacen import Almacen  # noqa: E402
from balgres_cliente.api import ClienteApi  # noqa: E402
from balgres_cliente.maestros import cargar_maestros  # noqa: E402
from balgres_cliente.sincronizador import Sincronizador  # noqa: E402


def pdf_minimo(texto):
    """PDF de una pagina, valido, para poder abrirlo y comprobar la subida."""
    flujo = "BT /F1 28 Tf 20 60 Td ({}) Tj ET".format(texto).encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(flujo)).encode() + b" >>\nstream\n" + flujo + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    salida = b"%PDF-1.4\n"
    posiciones = []
    for i, cuerpo in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += str(i).encode() + b" 0 obj\n" + cuerpo + b"\nendobj\n"
    inicio_xref = len(salida)
    salida += b"xref\n0 " + str(len(objetos) + 1).encode() + b"\n0000000000 65535 f \n"
    for p in posiciones:
        salida += "{:010d} 00000 n \n".format(p).encode()
    salida += (b"trailer\n<< /Size " + str(len(objetos) + 1).encode() +
               b" /Root 1 0 R >>\nstartxref\n" + str(inicio_xref).encode() + b"\n%%EOF\n")
    return salida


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

uid = uuid.uuid4().hex
datos = {"uid": uid, "producto": "ACACIA", "formato": "48X48", "empaque": "BA",
         "calidad": "A", "tono": 25, "calibre": "C", "num_cajas": 10, "seleccionadora": "15",
         "turno": "1", "codigo_producto": "E672351B29", "fecha_local": "2026-12-05 14:02:58"}
n = a.tomar_numero(uid, datos)
ruta = os.path.join(d, "x.pdf")
with open(ruta, "wb") as f:
    f.write(pdf_minimo("Etiqueta de prueba {}".format(n)))
a.actualizar_etiqueta(uid, pdf_path=ruta, estado="impresa")
s.ciclo()
print("etiqueta", n, "| pendientes:", a.contar_pendientes())

# -*- coding: utf-8 -*-
"""Lista los titulos de los content controls de un .docx y los compara con los
que el cliente necesita. No requiere Word. Uso:

    python3 herramientas/verificar_plantilla.py cliente/plantilla_etiqueta.docx
"""

import os
import sys
import zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cliente"))
from balgres_cliente.dominio import titulos_controles  # noqa: E402

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def titulos_en(ruta_docx):
    encontrados = {}
    with zipfile.ZipFile(ruta_docx) as z:
        partes = [n for n in z.namelist()
                  if n.startswith("word/") and n.endswith(".xml")
                  and any(k in n for k in ("document", "header", "footer"))]
        for parte in partes:
            raiz = ET.fromstring(z.read(parte))
            for alias in raiz.iter(W + "alias"):
                t = alias.get(W + "val")
                encontrados[t] = encontrados.get(t, 0) + 1
    return encontrados


def main(ruta):
    enc = titulos_en(ruta)
    obligatorios = set(titulos_controles(True))
    todos = set(titulos_controles(False))
    print("Controles encontrados: {}".format(sum(enc.values())))
    faltan = sorted(obligatorios - set(enc))
    opc = sorted((todos - obligatorios) - set(enc))
    sobran = sorted(set(enc) - todos)
    dup = sorted(t for t, n in enc.items() if n > 1)
    print("FALTAN obligatorios:", faltan or "ninguno")
    print("Faltan opcionales  :", opc or "ninguno")
    print("Titulos no usados  :", sobran or "ninguno")
    print("Titulos repetidos  :", dup or "ninguno")
    return 1 if faltan else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))

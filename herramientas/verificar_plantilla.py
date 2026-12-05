# -*- coding: utf-8 -*-
"""Verifica los titulos de los content controls de un .docx sin requerir Word.

    python3 herramientas/verificar_plantilla.py cliente/plantilla_etiqueta.docx

Sale con codigo 1 si faltan titulos o si hay titulos repetidos o sobrantes.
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
    requeridos = set(titulos_controles())
    faltan = sorted(requeridos - set(enc))
    sobran = sorted(set(enc) - requeridos)
    dup = sorted(t for t, n in enc.items() if n > 1)
    print("Controles encontrados: {}".format(sum(enc.values())))
    print("FALTAN:", faltan or "ninguno")
    print("Titulos no usados:", sobran or "ninguno")
    print("Titulos repetidos:", dup or "ninguno")
    return 1 if (faltan or sobran or dup) else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))

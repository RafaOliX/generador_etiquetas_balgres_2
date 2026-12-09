# -*- coding: utf-8 -*-
"""Reporte Excel a partir de las filas de GET /v1/etiquetas."""

import io

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

COLUMNAS = (
    ("numero", "Secuencia"), ("fecha", "Fecha"), ("producto", "Producto"),
    ("formato", "Formato"), ("empaque", "Empaque"), ("num_cajas", "Cajas"),
    ("metros_totales", "Metros"), ("calidad", "Calidad"), ("tono", "Tono"),
    ("calibre", "Calibre"), ("seleccionadora", "Seleccionadora"), ("turno", "Turno"),
    ("estado", "Estado"), ("validacion", "Validacion"), ("validado_por", "Validador"),
    ("fecha_validacion", "Fecha validacion"), ("motivo_rechazo", "Motivo rechazo"),
    ("estacion", "Estacion"),
)


def xlsx(filas, titulo="Reporte"):
    wb = Workbook()
    ws = wb.active
    ws.title = titulo[:31]
    ws.append([t for _, t in COLUMNAS])
    for f in filas:
        ws.append([f.get(c) for c, _ in COLUMNAS])
    ws.freeze_panes = "A2"
    for i, (_, t) in enumerate(COLUMNAS, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(10, len(t) + 2)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()

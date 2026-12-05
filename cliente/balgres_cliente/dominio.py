# -*- coding: utf-8 -*-
"""Reglas de negocio de la etiqueta. Sin tkinter, sin Word, sin red."""

import re
import uuid
from datetime import datetime

CALIDADES_TONO_FIJO = ("B", "C")
CALIDADES_TONO_VARIABLE = ("A", "D")
TONO_FIJO = 50
TONO_MIN = 5
TONO_MAX = 100
TONO_PASO = 5
CAJAS_MIN = 1
CAJAS_MAX = 500
SELECCIONADORAS = ("15", "16")
TURNOS = ("1", "2")


class ErrorValidacion(Exception):
    pass


def calcular_metraje(num_cajas, mtx_caja, metros_x_pal, cajas_por_paleta):
    """Devuelve (paletas, cajas_sueltas, total_metros)."""
    if cajas_por_paleta <= 0:
        raise ErrorValidacion("El empaque tiene cajas por paleta invalido")
    paletas = num_cajas // cajas_por_paleta
    sueltas = num_cajas % cajas_por_paleta
    total = paletas * metros_x_pal + sueltas * mtx_caja
    return paletas, sueltas, round(total, 2)


class Etiqueta(object):
    def __init__(self, producto, formato, empaque, calidad, tono, calibre,
                 num_cajas, seleccionadora, turno, codigo_producto="",
                 uid=None, fecha_local=None):
        self.uid = uid or uuid.uuid4().hex
        self.producto = producto
        self.formato = formato
        self.empaque = empaque
        self.calidad = calidad.upper()
        self.tono = int(tono)
        self.calibre = (calibre or "").strip().upper()
        self.num_cajas = int(num_cajas)
        self.seleccionadora = seleccionadora
        self.turno = turno
        self.codigo_producto = codigo_producto or ""
        self.fecha_local = fecha_local or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def normalizar(self):
        """Aplica las reglas por calidad (B y C: tono 50, calibre '-')."""
        if self.calidad in CALIDADES_TONO_FIJO:
            self.tono = TONO_FIJO
            self.calibre = "-"
        return self

    def validar(self):
        errores = []
        if not self.producto:
            errores.append("Seleccione un PRODUCTO")
        if not self.formato:
            errores.append("Seleccione un FORMATO")
        if not self.empaque:
            errores.append("Seleccione un EMPAQUE")
        if self.calidad not in CALIDADES_TONO_FIJO + CALIDADES_TONO_VARIABLE:
            errores.append("Seleccione una CALIDAD")
        if self.calidad in CALIDADES_TONO_VARIABLE:
            if not (TONO_MIN <= self.tono <= TONO_MAX) or self.tono % TONO_PASO:
                errores.append("El TONO debe ser multiplo de 5 entre 5 y 100")
            if not self.calibre:
                errores.append("Indique el CALIBRE")
        if not (CAJAS_MIN <= self.num_cajas <= CAJAS_MAX):
            errores.append("El numero de CAJAS debe estar entre 1 y 500")
        if self.seleccionadora not in SELECCIONADORAS:
            errores.append("Seleccione la SELECCIONADORA")
        if self.turno not in TURNOS:
            errores.append("Seleccione el TURNO")
        if errores:
            raise ErrorValidacion("\n".join(errores))
        return self

    @property
    def codigo_barras(self):
        base = self.codigo_producto or re.sub(r"\s+", "", self.producto[:8].upper())
        bruto = "{}{}{}{:02d}".format(base, self.empaque.upper(), self.calidad, self.tono)
        limpio = "".join(c for c in bruto if c.isalnum() or c == "-")
        return "*{}*".format(limpio)

    @property
    def fecha_etiqueta(self):
        return datetime.strptime(self.fecha_local, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y")

    def a_dict(self):
        """Datos que viajan al servidor y se guardan en la cola local."""
        return {
            "uid": self.uid,
            "producto": self.producto,
            "formato": self.formato,
            "empaque": self.empaque,
            "calidad": self.calidad,
            "tono": self.tono,
            "calibre": self.calibre,
            "num_cajas": self.num_cajas,
            "seleccionadora": self.seleccionadora,
            "turno": self.turno,
            "codigo_producto": self.codigo_producto,
            "fecha_local": self.fecha_local,
        }

    @classmethod
    def desde_dict(cls, d):
        return cls(d["producto"], d["formato"], d["empaque"], d["calidad"],
                   d["tono"], d["calibre"], d["num_cajas"], d["seleccionadora"],
                   d["turno"], d.get("codigo_producto", ""), d["uid"],
                   d.get("fecha_local"))

    def valores_word(self, numero):
        """Titulo de cada content control de la plantilla -> texto."""
        base = {
            "secuencia": str(numero),
            "producto": self.producto,
            "formato": self.formato,
            "empaque": self.empaque,
            "calidad": self.calidad,
            "tono": str(self.tono),
            "calibre": self.calibre,
            "num_cajas": str(self.num_cajas),
            "fecha": self.fecha_etiqueta,
            "seleccionadora": self.seleccionadora,
            "turno": self.turno,
            "codigo": self.codigo_barras,
        }
        valores = {}
        for clave, valor in base.items():
            valores[clave + "_1"] = valor
            if clave not in CAMPOS_UNICOS:
                valores[clave + "_2"] = valor
        return valores


# Controles que la plantilla DEBE tener. Si falta alguno, no se genera la
# etiqueta (antes se imprimia en blanco sin avisar).
# Campos que aparecen en ambas etiquetas (_1 y _2).
CAMPOS_DOBLES = ("secuencia", "producto", "formato", "empaque", "calidad",
                 "tono", "calibre", "num_cajas", "fecha", "codigo", "turno")
# Campos que aparecen una sola vez en la plantilla (solo _1).
CAMPOS_UNICOS = ("seleccionadora",)


def titulos_controles(solo_obligatorios=True):
    """Titulos que la plantilla debe tener. Hoy no hay campos opcionales,
    por eso ambos valores devuelven la misma lista."""
    dobles = tuple(c + s for c in CAMPOS_DOBLES for s in ("_1", "_2"))
    unicos = tuple(c + "_1" for c in CAMPOS_UNICOS)
    return dobles + unicos

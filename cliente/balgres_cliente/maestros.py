# -*- coding: utf-8 -*-
"""Datos maestros del cliente.

Prioridad: copia guardada en la base local (la que bajo el servidor) y, si no
existe o esta danada, los valores de fabrica de maestros_default.py.
"""

import logging

from . import maestros_default

LOG = logging.getLogger("balgres.maestros")
META_MAESTROS = "maestros"
META_CALIBRES_LOCALES = "calibres_locales"


class ErrorMaestros(Exception):
    pass


class Maestros(object):
    def __init__(self, productos, empaques, formatos, calidades, calibres, version=0):
        self.productos = productos    # nombre -> (formato_por_defecto, codigo)
        self.empaques = empaques      # codigo -> (mtx_caja, metros_x_pal, cajas_por_paleta)
        self.formatos = formatos
        self.calidades = calidades
        self.calibres = calibres
        self.version = version

    @classmethod
    def por_defecto(cls):
        d = maestros_default
        return cls(dict(d.PRODUCTOS), dict(d.EMPAQUES), list(d.FORMATOS),
                   list(d.CALIDADES), list(d.CALIBRES), 0)

    @classmethod
    def desde_dict(cls, d):
        """Valida y construye. Lanza ErrorMaestros si algo no cuadra."""
        try:
            version = int(d["version"])
            formatos = [str(x).strip() for x in d["formatos"]]
            calidades = [str(x).strip() for x in d["calidades"]]
            calibres = [str(x).strip() for x in d["calibres"]]
            productos = {}
            codigos = set()
            for p in d["productos"]:
                nombre = str(p["nombre"]).strip()
                formato = str(p["formato"]).strip()
                codigo = str(p["codigo"]).strip()
                if not nombre or not codigo:
                    raise ErrorMaestros("Producto sin nombre o sin codigo")
                if formato not in formatos:
                    raise ErrorMaestros("Formato inexistente en {}: {}".format(nombre, formato))
                if nombre in productos:
                    raise ErrorMaestros("Producto repetido: {}".format(nombre))
                if codigo in codigos:
                    raise ErrorMaestros("Codigo repetido: {}".format(codigo))
                productos[nombre] = (formato, codigo)
                codigos.add(codigo)
            empaques = {}
            for e in d["empaques"]:
                codigo = str(e["codigo"]).strip()
                datos = (float(e["mtx_caja"]), float(e["metros_x_pal"]),
                         int(e["cajas_por_paleta"]))
                if not codigo or datos[2] <= 0:
                    raise ErrorMaestros("Empaque invalido: {}".format(codigo))
                empaques[codigo] = datos
        except ErrorMaestros:
            raise
        except (KeyError, TypeError, ValueError) as e:
            raise ErrorMaestros("Maestros mal formados: {}".format(e))
        if not (productos and empaques and formatos and calidades and calibres):
            raise ErrorMaestros("Hay listas de maestros vacias")
        return cls(productos, empaques, formatos, calidades, calibres, version)

    def a_dict(self):
        return {
            "version": self.version,
            "productos": [{"nombre": n, "formato": self.productos[n][0],
                           "codigo": self.productos[n][1]}
                          for n in sorted(self.productos)],
            "empaques": [{"codigo": c, "mtx_caja": self.empaques[c][0],
                          "metros_x_pal": self.empaques[c][1],
                          "cajas_por_paleta": self.empaques[c][2]}
                         for c in sorted(self.empaques)],
            "formatos": list(self.formatos),
            "calidades": list(self.calidades),
            "calibres": list(self.calibres),
        }

    def nombres_productos(self):
        return sorted(self.productos)

    def formato_de(self, producto):
        """Formato por defecto del producto; el operario puede cambiarlo."""
        return self.productos[producto][0]

    def codigo_de(self, producto):
        return self.productos[producto][1]


def cargar_maestros(almacen):
    """Maestros del servidor (o de fabrica) mas los calibres que escribio el operario."""
    maestros = None
    datos = almacen.leer_meta(META_MAESTROS)
    if datos:
        try:
            maestros = Maestros.desde_dict(datos)
        except ErrorMaestros as e:
            LOG.error("Copia local de maestros invalida (%s); se usan los de fabrica", e)
    if maestros is None:
        maestros = Maestros.por_defecto()
    for letra in almacen.leer_meta(META_CALIBRES_LOCALES) or []:
        if letra not in maestros.calibres:
            maestros.calibres.append(letra)
    maestros.calibres.sort()
    return maestros


def agregar_calibre_local(almacen, letra):
    """Guarda un calibre escrito por el operario. True si era nuevo."""
    if letra in cargar_maestros(almacen).calibres:
        return False
    locales = almacen.leer_meta(META_CALIBRES_LOCALES) or []
    locales.append(letra)
    almacen.guardar_meta(META_CALIBRES_LOCALES, sorted(set(locales)))
    return True

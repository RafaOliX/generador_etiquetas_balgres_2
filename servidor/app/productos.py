# -*- coding: utf-8 -*-
"""Altas, cambios y bajas de productos. Las usan la API y herramientas/maestros_servidor.py.
Cada cambio sube maestros_version y deja un renglon en cambios_maestros, todo en la
misma transaccion."""

import re
from datetime import datetime

from .db import guardar_meta, leer_meta

PATRON_CODIGO = re.compile(r"^[A-Z0-9-]+$")


class ErrorProducto(ValueError):
    """codigo = codigo HTTP que corresponde (400, 404, 409)."""

    def __init__(self, codigo, texto):
        ValueError.__init__(self, texto)
        self.codigo = codigo


def _subir(c):
    version = int(leer_meta(c, "maestros_version", 0)) + 1
    guardar_meta(c, "maestros_version", version)
    return version


def _texto(formato, codigo):
    return "formato={} codigo={}".format(formato, codigo)


def _registrar(c, momento, quien, accion, producto, antes, despues):
    momento = momento or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("INSERT INTO cambios_maestros (momento, quien, accion, producto, antes, despues) "
              "VALUES (?, ?, ?, ?, ?, ?)",
              (momento, str(quien), accion, producto, antes, despues))


def _validar(c, formato, codigo, nombre_actual=None):
    if formato is not None and not c.execute(
            "SELECT 1 FROM formatos WHERE nombre = ?", (formato,)).fetchone():
        raise ErrorProducto(400, "Formato inexistente: " + formato)
    if codigo is not None:
        if not PATRON_CODIGO.match(codigo):
            raise ErrorProducto(400, "El codigo solo admite A-Z, 0-9 y guion: " + codigo)
        otro = c.execute("SELECT nombre FROM productos WHERE codigo = ?", (codigo,)).fetchone()
        if otro and otro["nombre"] != nombre_actual:
            raise ErrorProducto(409, "El codigo {} ya lo usa {}".format(codigo, otro["nombre"]))


def agregar(db, nombre, formato, codigo, quien="consola", momento=None):
    nombre = (nombre or "").strip().upper()
    formato = (formato or "").strip()
    codigo = (codigo or "").strip().upper()
    if not nombre or not formato or not codigo:
        raise ErrorProducto(400, "Nombre, formato y codigo son obligatorios")
    with db.tx() as c:
        if c.execute("SELECT 1 FROM productos WHERE nombre = ?", (nombre,)).fetchone():
            raise ErrorProducto(409, "Ya existe el producto " + nombre)
        _validar(c, formato, codigo)
        c.execute("INSERT INTO productos (nombre, formato, codigo) VALUES (?, ?, ?)",
                  (nombre, formato, codigo))
        _registrar(c, momento, quien, "agregar", nombre, "", _texto(formato, codigo))
        return _subir(c)


def cambiar(db, nombre, formato=None, codigo=None, quien="consola", momento=None):
    """Si no cambia nada, devuelve la version actual sin subirla."""
    nombre = (nombre or "").strip().upper()
    formato = (formato or "").strip() or None
    codigo = (codigo or "").strip().upper() or None
    if formato is None and codigo is None:
        raise ErrorProducto(400, "Indique formato o codigo")
    with db.tx() as c:
        actual = c.execute("SELECT formato, codigo FROM productos WHERE nombre = ?",
                           (nombre,)).fetchone()
        if actual is None:
            raise ErrorProducto(404, "No existe el producto " + nombre)
        _validar(c, formato, codigo, nombre)
        nuevo_f = formato or actual["formato"]
        nuevo_c = codigo or actual["codigo"]
        if nuevo_f == actual["formato"] and nuevo_c == actual["codigo"]:
            return int(leer_meta(c, "maestros_version", 0))
        c.execute("UPDATE productos SET formato = ?, codigo = ? WHERE nombre = ?",
                  (nuevo_f, nuevo_c, nombre))
        _registrar(c, momento, quien, "cambiar", nombre,
                   _texto(actual["formato"], actual["codigo"]), _texto(nuevo_f, nuevo_c))
        return _subir(c)


def eliminar(db, nombre, quien="consola", momento=None):
    nombre = (nombre or "").strip().upper()
    with db.tx() as c:
        actual = c.execute("SELECT formato, codigo FROM productos WHERE nombre = ?",
                           (nombre,)).fetchone()
        if actual is None:
            raise ErrorProducto(404, "No existe el producto " + nombre)
        if c.execute("SELECT COUNT(*) FROM productos").fetchone()[0] <= 1:
            raise ErrorProducto(409, "No se puede eliminar el ultimo producto")
        c.execute("DELETE FROM productos WHERE nombre = ?", (nombre,))
        _registrar(c, momento, quien, "eliminar", nombre,
                   _texto(actual["formato"], actual["codigo"]), "")
        return _subir(c)


def listar_cambios(db, limite=50):
    with db.tx() as c:
        return [dict(f) for f in c.execute(
            "SELECT momento, quien, accion, producto, antes, despues "
            "FROM cambios_maestros ORDER BY id DESC LIMIT ?", (limite,))]

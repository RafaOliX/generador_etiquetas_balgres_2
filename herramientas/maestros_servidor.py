# -*- coding: utf-8 -*-
"""Cambios a los maestros del servidor sin reemplazarlos. Cada cambio sube
maestros_version y la PC de etiquetas lo baja sola. Uso:

    python herramientas/maestros_servidor.py BASE listar
    python herramientas/maestros_servidor.py BASE agregar "NOMBRE" FORMATO CODIGO
    python herramientas/maestros_servidor.py BASE cambiar "NOMBRE" [--formato F] [--codigo C]
    python herramientas/maestros_servidor.py BASE eliminar "NOMBRE"
"""

import argparse
import os
import re
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "servidor"))
from app.db import Base, guardar_meta, leer_meta  # noqa: E402

PATRON_CODIGO = re.compile(r"^[A-Z0-9-]+$")


def _subir(c):
    version = int(leer_meta(c, "maestros_version", 0)) + 1
    guardar_meta(c, "maestros_version", version)
    return version


def _validar(c, formato, codigo, nombre_actual=None):
    if formato is not None and formato not in [f[0] for f in c.execute(
            "SELECT nombre FROM formatos")]:
        raise ValueError("Formato inexistente: " + formato)
    if codigo is not None:
        if not PATRON_CODIGO.match(codigo):
            raise ValueError("El codigo solo admite A-Z, 0-9 y guion: " + codigo)
        otro = c.execute("SELECT nombre FROM productos WHERE codigo = ?", (codigo,)).fetchone()
        if otro and otro["nombre"] != nombre_actual:
            raise ValueError("El codigo {} ya lo usa {}".format(codigo, otro["nombre"]))


def agregar(db, nombre, formato, codigo):
    nombre = nombre.strip().upper()
    codigo = codigo.strip().upper()
    if not nombre or not codigo:
        raise ValueError("Nombre y codigo son obligatorios")
    with db.tx() as c:
        if c.execute("SELECT 1 FROM productos WHERE nombre = ?", (nombre,)).fetchone():
            raise ValueError("Ya existe el producto " + nombre)
        _validar(c, formato, codigo)
        c.execute("INSERT INTO productos (nombre, formato, codigo) VALUES (?, ?, ?)",
                  (nombre, formato, codigo))
        return _subir(c)


def cambiar(db, nombre, formato=None, codigo=None):
    nombre = nombre.strip().upper()
    codigo = codigo.strip().upper() if codigo else None
    if formato is None and codigo is None:
        raise ValueError("Indique --formato o --codigo")
    with db.tx() as c:
        if not c.execute("SELECT 1 FROM productos WHERE nombre = ?", (nombre,)).fetchone():
            raise ValueError("No existe el producto " + nombre)
        _validar(c, formato, codigo, nombre)
        if formato is not None:
            c.execute("UPDATE productos SET formato = ? WHERE nombre = ?", (formato, nombre))
        if codigo is not None:
            c.execute("UPDATE productos SET codigo = ? WHERE nombre = ?", (codigo, nombre))
        return _subir(c)


def eliminar(db, nombre):
    nombre = nombre.strip().upper()
    with db.tx() as c:
        if not c.execute("SELECT 1 FROM productos WHERE nombre = ?", (nombre,)).fetchone():
            raise ValueError("No existe el producto " + nombre)
        if c.execute("SELECT COUNT(*) FROM productos").fetchone()[0] <= 1:
            raise ValueError("No se puede eliminar el ultimo producto")
        c.execute("DELETE FROM productos WHERE nombre = ?", (nombre,))
        return _subir(c)


def listar(db):
    with db.tx() as c:
        print("maestros_version =", leer_meta(c, "maestros_version", 0))
        filas = c.execute("SELECT * FROM productos ORDER BY nombre").fetchall()
        for f in filas:
            print("{:<20} {:<7} {}".format(f["nombre"], f["formato"], f["codigo"]))
        print("{} producto(s)".format(len(filas)))


def main(argv):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("base")
    sub = p.add_subparsers(dest="orden")
    sub.required = True
    sub.add_parser("listar")
    a = sub.add_parser("agregar")
    a.add_argument("nombre")
    a.add_argument("formato")
    a.add_argument("codigo")
    ch = sub.add_parser("cambiar")
    ch.add_argument("nombre")
    ch.add_argument("--formato")
    ch.add_argument("--codigo")
    e = sub.add_parser("eliminar")
    e.add_argument("nombre")
    args = p.parse_args(argv)
    if not os.path.exists(args.base):
        print("No existe la base: " + args.base)
        return 2
    db = Base(args.base)
    try:
        if args.orden == "listar":
            listar(db)
            return 0
        if args.orden == "agregar":
            v = agregar(db, args.nombre, args.formato, args.codigo)
        elif args.orden == "cambiar":
            v = cambiar(db, args.nombre, args.formato, args.codigo)
        else:
            v = eliminar(db, args.nombre)
    except ValueError as err:
        print("ERROR: " + str(err))
        return 1
    print("Hecho. maestros_version =", v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

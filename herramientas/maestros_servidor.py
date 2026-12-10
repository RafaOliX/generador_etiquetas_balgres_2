# -*- coding: utf-8 -*-
"""Cambios a los productos del servidor sin reemplazar los maestros. Cada cambio sube
maestros_version, queda en el historial y la PC de etiquetas lo baja sola. Uso:

    python herramientas/maestros_servidor.py BASE listar
    python herramientas/maestros_servidor.py BASE agregar "NOMBRE" FORMATO CODIGO
    python herramientas/maestros_servidor.py BASE cambiar "NOMBRE" [--formato F] [--codigo C]
    python herramientas/maestros_servidor.py BASE eliminar "NOMBRE"
    python herramientas/maestros_servidor.py BASE historial

La pantalla Productos del validador hace lo mismo con el mismo codigo.
"""

import argparse
import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "servidor"))
from app.db import Base, leer_meta  # noqa: E402
from app import productos  # noqa: E402


def listar(db):
    with db.tx() as c:
        print("maestros_version =", leer_meta(c, "maestros_version", 0))
        filas = c.execute("SELECT * FROM productos ORDER BY nombre").fetchall()
        for f in filas:
            print("{:<20} {:<7} {}".format(f["nombre"], f["formato"], f["codigo"]))
        print("{} producto(s)".format(len(filas)))


def historial(db):
    for f in productos.listar_cambios(db, 50):
        print("{} | {} | {:<8} | {} | {} -> {}".format(
            f["momento"], f["quien"], f["accion"], f["producto"], f["antes"], f["despues"]))


def main(argv):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("base")
    sub = p.add_subparsers(dest="orden")
    sub.required = True
    sub.add_parser("listar")
    sub.add_parser("historial")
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
        if args.orden == "historial":
            historial(db)
            return 0
        if args.orden == "agregar":
            v = productos.agregar(db, args.nombre, args.formato, args.codigo)
        elif args.orden == "cambiar":
            v = productos.cambiar(db, args.nombre, args.formato, args.codigo)
        else:
            v = productos.eliminar(db, args.nombre)
    except ValueError as err:
        print("ERROR: " + str(err))
        return 1
    print("Hecho. maestros_version =", v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

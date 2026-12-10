# -*- coding: utf-8 -*-
"""Base SQLite del servidor. Un solo escritor: este servicio."""

import os
import sqlite3
from contextlib import contextmanager

ESQUEMA = """
CREATE TABLE IF NOT EXISTS meta (
    clave TEXT PRIMARY KEY,
    valor TEXT
);
CREATE TABLE IF NOT EXISTS bloques (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    solicitud_id TEXT NOT NULL UNIQUE,
    estacion     TEXT NOT NULL,
    desde        INTEGER NOT NULL,
    hasta        INTEGER NOT NULL,
    creado       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS etiquetas (
    uid             TEXT PRIMARY KEY,
    numero          INTEGER NOT NULL UNIQUE,
    estado          TEXT NOT NULL,
    producto        TEXT,
    formato         TEXT,
    empaque         TEXT,
    calidad         TEXT,
    tono            INTEGER,
    calibre         TEXT,
    num_cajas       INTEGER,
    seleccionadora  TEXT,
    turno           TEXT,
    codigo_producto TEXT,
    fecha_local     TEXT NOT NULL,
    estacion        TEXT NOT NULL,
    recibido        TEXT NOT NULL,
    pdf_path        TEXT
);
CREATE TABLE IF NOT EXISTS productos (
    nombre  TEXT PRIMARY KEY,
    formato TEXT NOT NULL,
    codigo  TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS empaques (
    codigo           TEXT PRIMARY KEY,
    mtx_caja         REAL NOT NULL,
    metros_x_pal     REAL NOT NULL,
    cajas_por_paleta INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS formatos  (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS calidades (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS calibres  (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS cambios_maestros (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    momento  TEXT NOT NULL,
    quien    TEXT NOT NULL,
    accion   TEXT NOT NULL,
    producto TEXT NOT NULL,
    antes    TEXT NOT NULL,
    despues  TEXT NOT NULL
);
"""


COLUMNAS_VALIDACION = (
    ("validacion", "validacion TEXT NOT NULL DEFAULT 'pendiente'"),
    ("validado_por", "validado_por TEXT"),
    ("fecha_validacion", "fecha_validacion TEXT"),
    ("motivo_rechazo", "motivo_rechazo TEXT"),
)


def _migrar(conn):
    """Agrega las columnas de validacion a una base anterior. Idempotente."""
    existentes = {f[1] for f in conn.execute("PRAGMA table_info(etiquetas)")}
    for nombre, ddl in COLUMNAS_VALIDACION:
        if nombre not in existentes:
            conn.execute("ALTER TABLE etiquetas ADD COLUMN " + ddl)
    conn.execute("CREATE INDEX IF NOT EXISTS ix_etiquetas_validacion "
                 "ON etiquetas (validacion, numero)")


class Base(object):
    def __init__(self, ruta):
        self.ruta = ruta
        carpeta = os.path.dirname(ruta)
        if carpeta and not os.path.isdir(carpeta):
            os.makedirs(carpeta)
        conn = sqlite3.connect(ruta)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(ESQUEMA)
            _migrar(conn)
            conn.commit()
        finally:
            conn.close()

    @contextmanager
    def tx(self):
        """Transaccion atomica con su propia conexion."""
        conn = sqlite3.connect(self.ruta, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            conn.close()


def leer_meta(c, clave, defecto=None):
    f = c.execute("SELECT valor FROM meta WHERE clave = ?", (clave,)).fetchone()
    return f[0] if f else defecto


def guardar_meta(c, clave, valor):
    c.execute("INSERT OR REPLACE INTO meta (clave, valor) VALUES (?, ?)", (clave, str(valor)))


def sembrar_maestros(db, productos, empaques, formatos, calidades, calibres,
                     primer_numero=None):
    """Reemplaza los maestros y sube maestros_version. Devuelve la version nueva.

    productos: nombre -> (formato, codigo)   empaques: codigo -> (mtx, m_pal, cajas)
    primer_numero fija donde empieza la secuencia; solo se puede antes del primer bloque.
    """
    with db.tx() as c:
        if primer_numero is not None:
            if c.execute("SELECT COUNT(*) FROM bloques").fetchone()[0]:
                raise ValueError("Ya hay bloques asignados; no se puede cambiar el primer numero")
            guardar_meta(c, "primer_numero", int(primer_numero))
        for tabla in ("productos", "empaques", "formatos", "calidades", "calibres"):
            c.execute("DELETE FROM " + tabla)
        c.executemany("INSERT INTO productos (nombre, formato, codigo) VALUES (?, ?, ?)",
                      [(n, f, k) for n, (f, k) in productos.items()])
        c.executemany("INSERT INTO empaques VALUES (?, ?, ?, ?)",
                      [(k, v[0], v[1], v[2]) for k, v in empaques.items()])
        c.executemany("INSERT INTO formatos VALUES (?)", [(x,) for x in formatos])
        c.executemany("INSERT INTO calidades VALUES (?)", [(x,) for x in calidades])
        c.executemany("INSERT INTO calibres VALUES (?)", [(x,) for x in calibres])
        version = int(leer_meta(c, "maestros_version", 0)) + 1
        guardar_meta(c, "maestros_version", version)
        return version


def leer_maestros(c):
    return {
        "version": int(leer_meta(c, "maestros_version", 0)),
        "productos": [{"nombre": f["nombre"], "formato": f["formato"], "codigo": f["codigo"]}
                      for f in c.execute("SELECT * FROM productos ORDER BY nombre")],
        "empaques": [{"codigo": f["codigo"], "mtx_caja": f["mtx_caja"],
                      "metros_x_pal": f["metros_x_pal"],
                      "cajas_por_paleta": f["cajas_por_paleta"]}
                     for f in c.execute("SELECT * FROM empaques ORDER BY codigo")],
        "formatos": [f[0] for f in c.execute("SELECT nombre FROM formatos ORDER BY rowid")],
        "calidades": [f[0] for f in c.execute("SELECT nombre FROM calidades ORDER BY rowid")],
        "calibres": [f[0] for f in c.execute("SELECT nombre FROM calibres ORDER BY nombre")],
    }

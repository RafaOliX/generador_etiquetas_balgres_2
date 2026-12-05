# -*- coding: utf-8 -*-
"""Almacen local (SQLite en disco local, un solo proceso).

Guarda tres cosas: los numeros reservados por el servidor, la cola de
etiquetas pendientes de enviar y la copia de los datos maestros.
Cada operacion abre su propia conexion y es atomica.
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

ESTADOS_ETIQUETA = ("generada", "impresa", "anulada")

PENDIENTE = ("(enviada = 0 OR "
             "(pdf_enviado = 0 AND pdf_path IS NOT NULL AND estado != 'anulada'))")


class SinNumeros(Exception):
    """No quedan numeros disponibles en el bloque local."""


class NumeroEnUso(Exception):
    pass


def _ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Almacen(object):
    def __init__(self, ruta_db):
        self.ruta_db = ruta_db
        carpeta = os.path.dirname(ruta_db)
        if carpeta and not os.path.isdir(carpeta):
            os.makedirs(carpeta)
        self._crear_tablas()

    @contextmanager
    def _tx(self):
        conn = sqlite3.connect(self.ruta_db, timeout=10, isolation_level=None)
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

    def _crear_tablas(self):
        conn = sqlite3.connect(self.ruta_db, timeout=10)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS numeros (
                    numero INTEGER PRIMARY KEY,
                    usado  INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS etiquetas (
                    uid          TEXT PRIMARY KEY,
                    numero       INTEGER NOT NULL UNIQUE,
                    datos        TEXT NOT NULL,
                    estado       TEXT NOT NULL DEFAULT 'generada',
                    pdf_path     TEXT,
                    creada       TEXT NOT NULL,
                    enviada      INTEGER NOT NULL DEFAULT 0,
                    pdf_enviado  INTEGER NOT NULL DEFAULT 0,
                    intentos     INTEGER NOT NULL DEFAULT 0,
                    ultimo_error TEXT
                );
                CREATE TABLE IF NOT EXISTS meta (
                    clave TEXT PRIMARY KEY,
                    valor TEXT
                );
            """)
            conn.commit()
        finally:
            conn.close()

    # ---------- numeros ----------
    def agregar_bloque(self, desde, hasta):
        """Idempotente: repetir el mismo bloque no duplica ni reactiva numeros."""
        with self._tx() as c:
            c.executemany("INSERT OR IGNORE INTO numeros (numero, usado) VALUES (?, 0)",
                          [(n,) for n in range(desde, hasta + 1)])

    def disponibles(self):
        with self._tx() as c:
            return c.execute("SELECT COUNT(*) FROM numeros WHERE usado = 0").fetchone()[0]

    def tomar_numero(self, etiqueta_uid, datos):
        """Marca el menor numero libre como usado y crea la fila de la etiqueta
        en la misma transaccion. Si el programa muere, no queda a medias."""
        with self._tx() as c:
            fila = c.execute("SELECT MIN(numero) FROM numeros WHERE usado = 0").fetchone()
            if fila[0] is None:
                raise SinNumeros()
            numero = fila[0]
            existe = c.execute("SELECT numero FROM etiquetas WHERE uid = ?",
                               (etiqueta_uid,)).fetchone()
            if existe:
                raise NumeroEnUso("La etiqueta {} ya tiene numero".format(etiqueta_uid))
            c.execute("UPDATE numeros SET usado = 1 WHERE numero = ?", (numero,))
            c.execute("INSERT INTO etiquetas (uid, numero, datos, creada) VALUES (?, ?, ?, ?)",
                      (etiqueta_uid, numero, json.dumps(datos, sort_keys=True), _ahora()))
            return numero

    # ---------- etiquetas ----------
    def actualizar_etiqueta(self, uid, estado=None, pdf_path=None):
        with self._tx() as c:
            if estado is not None:
                if estado not in ESTADOS_ETIQUETA:
                    raise ValueError("Estado invalido: {}".format(estado))
                c.execute("UPDATE etiquetas SET estado = ?, enviada = 0 WHERE uid = ?",
                          (estado, uid))
            if pdf_path is not None:
                c.execute("UPDATE etiquetas SET pdf_path = ?, pdf_enviado = 0 WHERE uid = ?",
                          (pdf_path, uid))

    def obtener(self, uid):
        with self._tx() as c:
            f = c.execute("SELECT * FROM etiquetas WHERE uid = ?", (uid,)).fetchone()
            return dict(f) if f else None

    def pendientes_envio(self, limite=20):
        with self._tx() as c:
            filas = c.execute("SELECT * FROM etiquetas WHERE " + PENDIENTE +
                              " ORDER BY numero LIMIT ?", (limite,)).fetchall()
            return [dict(f) for f in filas]

    def contar_pendientes(self):
        with self._tx() as c:
            return c.execute("SELECT COUNT(*) FROM etiquetas WHERE " + PENDIENTE).fetchone()[0]

    
    def marcar_enviada(self, uid, estado=None):
        """Con estado: solo marca si el estado no cambio mientras se env/iaba."""
        with self._tx() as c:
            if estado is None:
                c.execute("UPDATE etiquetas SET enviada = 1, ultimo_error = NULL "
                          "WHERE uid = ?", (uid,))
            else:
                c.execute("UPDATE etiquetas SET enviada = 1, ultimo_error = NULL "
                          "WHERE uid = ? AND estado = ?", (uid, estado))

    def marcar_pdf_enviado(self, uid):
        with self._tx() as c:
            c.execute("UPDATE etiquetas SET pdf_enviado = 1 WHERE uid = ?", (uid,))

    def registrar_error_envio(self, uid, mensaje):
        with self._tx() as c:
            c.execute("UPDATE etiquetas SET intentos = intentos + 1, ultimo_error = ? "
                      "WHERE uid = ?", (str(mensaje)[:300], uid))

    # ---------- meta / maestros ----------
    def guardar_meta(self, clave, valor):
        with self._tx() as c:
            c.execute("INSERT OR REPLACE INTO meta (clave, valor) VALUES (?, ?)",
                      (clave, json.dumps(valor)))

    def leer_meta(self, clave, defecto=None):
        with self._tx() as c:
            f = c.execute("SELECT valor FROM meta WHERE clave = ?", (clave,)).fetchone()
            return json.loads(f[0]) if f else defecto

    # ---------- consultas para la interfaz ----------
    def proximo_numero(self):
        """Menor numero libre, o None si no quedan."""
        with self._tx() as c:
            return c.execute("SELECT MIN(numero) FROM numeros WHERE usado = 0").fetchone()[0]

    def ultima_etiqueta(self):
        """Datos de la etiqueta con el numero mas alto, o None."""
        with self._tx() as c:
            f = c.execute("SELECT datos FROM etiquetas ORDER BY numero DESC LIMIT 1").fetchone()
            return json.loads(f[0]) if f else None

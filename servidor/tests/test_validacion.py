# -*- coding: utf-8 -*-
import os
import sqlite3
import tempfile

from app.db import Base
from tests.test_api import Servidor


class TestValidacion(Servidor):
    def setUp(self):
        Servidor.setUp(self)
        self.bloque(cantidad=10)
        self.enviar(uid="u1", numero=7640)
        self.enviar(uid="u2", numero=7641)
        self.enviar(uid="u3", numero=7642, estado="anulada")
        self.enviar(uid="u4", numero=7643, estado="generada")

    def validar(self, numeros, resultado="validada", motivo=""):
        return self.c.post("/v1/validaciones", json={
            "numeros": numeros, "resultado": resultado, "validador": "01", "motivo": motivo})

    def listar(self, **params):
        r = self.c.get("/v1/etiquetas", params=params)
        self.assertEqual(r.status_code, 200)
        return r.json()

    def numeros(self, **params):
        return [f["numero"] for f in self.listar(**params)]

    def test_lista_pendientes_con_metros(self):
        filas = self.listar(validacion="pendiente", estado="impresa")
        self.assertEqual([f["numero"] for f in filas], [7641, 7640])
        self.assertEqual(filas[0]["metros_totales"], 23.0)
        self.assertEqual(filas[0]["validacion"], "pendiente")

    def test_validar_guarda_validador_y_fecha(self):
        r = self.validar([7640])
        self.assertEqual((r.status_code, r.json()), (200, {"actualizadas": 1, "sin_cambio": 0}))
        f = self.listar(validacion="validada")[0]
        self.assertEqual((f["numero"], f["validado_por"]), (7640, "01"))
        self.assertRegex(f["fecha_validacion"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
        self.assertEqual(self.numeros(validacion="pendiente", estado="impresa"), [7641])

    def test_repetir_es_idempotente(self):
        self.validar([7640])
        r = self.validar([7640])
        self.assertEqual((r.status_code, r.json()["sin_cambio"]), (200, 1))

    def test_rechazo_exige_motivo(self):
        self.assertEqual(self.validar([7640], "rechazada").status_code, 400)
        self.assertEqual(self.validar([7640], "rechazada", "tono mal").status_code, 200)
        self.assertEqual(self.listar(validacion="rechazada")[0]["motivo_rechazo"], "tono mal")

    def test_solo_valida_impresas_existentes(self):
        for n in (7642, 7643, 9999):
            self.assertEqual(self.validar([n]).status_code, 409, n)

    def test_cambio_directo_409_y_reabrir(self):
        self.validar([7640])
        self.assertEqual(self.validar([7640], "rechazada", "x").status_code, 409)
        self.assertEqual(self.validar([7640], "pendiente").status_code, 200)
        f = [x for x in self.listar() if x["numero"] == 7640][0]
        self.assertEqual((f["validacion"], f["validado_por"]), ("pendiente", None))
        self.assertEqual(self.validar([7640], "rechazada", "x").status_code, 200)

    def test_es_atomico(self):
        self.assertEqual(self.validar([7640, 7642]).status_code, 409)
        self.assertEqual(self.numeros(validacion="validada"), [])

    def test_filtros(self):
        self.assertEqual(self.numeros(estado="anulada"), [7642])
        self.assertEqual(self.numeros(producto="ACAC"), [7643, 7642, 7641, 7640])
        self.assertEqual(self.numeros(producto="NADA"), [])
        self.assertEqual(self.numeros(desde="2026-12-06"), [])
        self.assertEqual(len(self.numeros(desde="2026-12-05", hasta="2026-12-05")), 4)
        self.assertEqual(len(self.listar(limite=2)), 2)
        self.assertEqual(self.c.get("/v1/etiquetas", params={"validacion": "x"}).status_code, 400)
        self.assertEqual(self.c.get("/v1/etiquetas", params={"desde": "ayer"}).status_code, 400)

    def test_pdf_descarga(self):
        self.assertEqual(self.c.get("/v1/etiquetas/7640/pdf").status_code, 404)
        self.c.put("/v1/etiquetas/u1/pdf", content=b"%PDF-1.4 uno",
                   headers={"Content-Type": "application/pdf"})
        r = self.c.get("/v1/etiquetas/7640/pdf")
        self.assertEqual((r.status_code, r.content), (200, b"%PDF-1.4 uno"))
        self.assertEqual(r.headers["content-type"], "application/pdf")
        self.assertEqual(self.c.get("/v1/etiquetas/1/pdf").status_code, 404)
        f = [x for x in self.listar() if x["numero"] == 7640][0]
        self.assertTrue(f["tiene_pdf"])

    def test_sin_token_401(self):
        self.assertEqual(self.sin_token.get("/v1/etiquetas").status_code, 401)
        self.assertEqual(self.sin_token.post("/v1/validaciones", json={}).status_code, 401)

    def test_migra_base_anterior(self):
        ruta = os.path.join(tempfile.mkdtemp(), "v.db")
        Base(ruta)
        con = sqlite3.connect(ruta)
        con.execute("DROP INDEX ix_etiquetas_validacion")
        for col in ("validacion", "validado_por", "fecha_validacion", "motivo_rechazo"):
            con.execute("ALTER TABLE etiquetas DROP COLUMN " + col)
        con.commit()
        con.close()
        Base(ruta)
        cols = {r[1] for r in sqlite3.connect(ruta).execute("PRAGMA table_info(etiquetas)")}
        self.assertTrue({"validacion", "validado_por", "fecha_validacion",
                         "motivo_rechazo"} <= cols)


if __name__ == "__main__":
    import unittest
    unittest.main()

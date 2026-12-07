# -*- coding: utf-8 -*-
import os
import re
import tempfile
import unittest
import uuid

from fastapi.testclient import TestClient

from app.db import Base, sembrar_maestros
from app.main import crear_app

PRODUCTOS = {"ACACIA": ("48X48", "E672351B29"), "BIANCO": ("48X48", "E670101B29")}
EMPAQUES = {"BA": (2.3, 110.4, 48)}


def sol():
    return uuid.uuid4().hex


def etiqueta(uid, numero, estado="impresa", estacion="PC-1"):
    return {"uid": uid, "numero": numero, "estado": estado, "producto": "ACACIA",
            "formato": "48X48", "empaque": "BA", "calidad": "A", "tono": 25,
            "calibre": "C", "num_cajas": 10, "seleccionadora": "15", "turno": "1",
            "codigo_producto": "E672351B29", "fecha_local": "2026-12-05 14:02:58",
            "estacion": estacion}


class Servidor(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.ruta = os.path.join(self.dir, "s.db")
        sembrar_maestros(Base(self.ruta), PRODUCTOS, EMPAQUES, ["48X48"], ["A", "B"],
                         ["A", "B", "C"], primer_numero=7640)
        app = crear_app(self.ruta, os.path.join(self.dir, "pdf"), "tok", "UTC")
        self.c = TestClient(app, headers={"X-Token": "tok"})
        self.sin_token = TestClient(app)

    def bloque(self, estacion="PC-1", cantidad=10):
        r = self.c.post("/v1/bloques", json={"estacion": estacion, "cantidad": cantidad,
                                             "solicitud_id": sol()})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def enviar(self, **kw):
        return self.c.post("/v1/etiquetas", json=etiqueta(**kw))


class TestGeneral(Servidor):
    def test_sin_token_401(self):
        r = self.sin_token.get("/v1/estado")
        self.assertEqual(r.status_code, 401)
        self.assertIn("error", r.json())

    def test_token_malo_401(self):
        r = self.sin_token.get("/v1/estado", headers={"X-Token": "otro"})
        self.assertEqual(r.status_code, 401)

    def test_estado(self):
        r = self.c.get("/v1/estado").json()
        self.assertRegex(r["hora_servidor"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
        self.assertEqual((r["version_api"], r["maestros_version"]), ("1", 1))

    def test_ruta_inexistente_formato_error(self):
        r = self.c.get("/v1/nada")
        self.assertEqual(r.status_code, 404)
        self.assertIn("error", r.json())

    def test_datos_invalidos_400(self):
        r = self.c.post("/v1/etiquetas", json={"uid": "x"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("error", r.json())

    def test_maestros(self):
        r = self.c.get("/v1/maestros").json()
        self.assertEqual(r["version"], 1)
        self.assertEqual([p["nombre"] for p in r["productos"]], ["ACACIA", "BIANCO"])
        self.assertEqual(r["empaques"][0]["cajas_por_paleta"], 48)
        self.assertEqual(r["calibres"], ["A", "B", "C"])

    def test_resembrar_sube_version(self):
        sembrar_maestros(Base(self.ruta), PRODUCTOS, EMPAQUES, ["48X48"], ["A"], ["A"])
        self.assertEqual(self.c.get("/v1/estado").json()["maestros_version"], 2)

    def test_primer_numero_no_cambia_con_bloques(self):
        self.bloque()
        with self.assertRaises(ValueError):
            sembrar_maestros(Base(self.ruta), PRODUCTOS, EMPAQUES, ["48X48"], ["A"], ["A"],
                             primer_numero=1)


class TestBloques(Servidor):
    def test_primer_bloque_empieza_en_primer_numero(self):
        b = self.bloque(cantidad=500)
        self.assertEqual((b["desde"], b["hasta"]), (7640, 8139))

    def test_bloques_consecutivos(self):
        self.bloque(cantidad=10)
        b = self.bloque("PC-2", 5)
        self.assertEqual((b["desde"], b["hasta"]), (7650, 7654))

    def test_mismo_solicitud_devuelve_el_mismo_bloque(self):
        s = sol()
        cuerpo = {"estacion": "PC-1", "cantidad": 10, "solicitud_id": s}
        a = self.c.post("/v1/bloques", json=cuerpo).json()
        b = self.c.post("/v1/bloques", json=cuerpo).json()
        self.assertEqual(a, b)
        self.assertEqual(self.bloque()["desde"], 7650)

    def test_solicitud_de_otra_estacion_409(self):
        s = sol()
        self.c.post("/v1/bloques", json={"estacion": "PC-1", "cantidad": 10, "solicitud_id": s})
        r = self.c.post("/v1/bloques", json={"estacion": "PC-2", "cantidad": 10,
                                             "solicitud_id": s})
        self.assertEqual(r.status_code, 409)

    def test_cantidad_fuera_de_rango_400(self):
        for cantidad in (0, 1001):
            r = self.c.post("/v1/bloques", json={"estacion": "PC-1", "cantidad": cantidad,
                                                 "solicitud_id": sol()})
            self.assertEqual(r.status_code, 400)

    def test_solicitud_id_invalido_400(self):
        r = self.c.post("/v1/bloques", json={"estacion": "PC-1", "cantidad": 5,
                                             "solicitud_id": "sol-1"})
        self.assertEqual(r.status_code, 400)


class TestEtiquetas(Servidor):
    def setUp(self):
        Servidor.setUp(self)
        self.bloque(cantidad=10)

    def test_nueva(self):
        r = self.enviar(uid="u1", numero=7640)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"uid": "u1", "numero": 7640, "estado": "impresa"})

    def test_repetir_es_idempotente(self):
        self.enviar(uid="u1", numero=7640)
        self.assertEqual(self.enviar(uid="u1", numero=7640).status_code, 200)

    def test_generada_pasa_a_impresa_y_a_anulada(self):
        self.enviar(uid="u1", numero=7640, estado="generada")
        self.assertEqual(self.enviar(uid="u1", numero=7640, estado="impresa").status_code, 200)
        self.enviar(uid="u2", numero=7641, estado="generada")
        self.assertEqual(self.enviar(uid="u2", numero=7641, estado="anulada").status_code, 200)

    def test_transiciones_no_permitidas_409(self):
        self.enviar(uid="u1", numero=7640, estado="impresa")
        self.assertEqual(self.enviar(uid="u1", numero=7640, estado="generada").status_code, 409)
        self.assertEqual(self.enviar(uid="u1", numero=7640, estado="anulada").status_code, 409)

    def test_anulada_se_registra(self):
        self.assertEqual(self.enviar(uid="u1", numero=7640, estado="anulada").status_code, 200)

    def test_numero_de_otro_uid_409(self):
        self.enviar(uid="u1", numero=7640)
        self.assertEqual(self.enviar(uid="u2", numero=7640).status_code, 409)

    def test_uid_con_otro_numero_409(self):
        self.enviar(uid="u1", numero=7640)
        self.assertEqual(self.enviar(uid="u1", numero=7641).status_code, 409)

    def test_numero_fuera_de_bloque_409(self):
        self.assertEqual(self.enviar(uid="u1", numero=9999).status_code, 409)

    def test_numero_de_bloque_de_otra_estacion_409(self):
        self.assertEqual(self.enviar(uid="u1", numero=7640, estacion="PC-2").status_code, 409)


class TestPdf(Servidor):
    def setUp(self):
        Servidor.setUp(self)
        self.bloque()
        self.enviar(uid="u1", numero=7640)
        self.cab = {"Content-Type": "application/pdf"}

    def subir(self, uid="u1", cuerpo=b"%PDF-1.4 uno", cab=None):
        return self.c.put("/v1/etiquetas/{}/pdf".format(uid), content=cuerpo,
                          headers=cab or self.cab)

    def test_guarda_el_archivo(self):
        r = self.subir()
        self.assertEqual((r.status_code, r.json()["bytes"]), (200, 12))
        ruta = os.path.join(self.dir, "pdf", "2026", "12", "007640.pdf")
        with open(ruta, "rb") as f:
            self.assertEqual(f.read(), b"%PDF-1.4 uno")

    def test_volver_a_subir_sobrescribe(self):
        self.subir()
        self.subir(cuerpo=b"%PDF-1.4 dos")
        ruta = os.path.join(self.dir, "pdf", "2026", "12", "007640.pdf")
        with open(ruta, "rb") as f:
            self.assertEqual(f.read(), b"%PDF-1.4 dos")

    def test_uid_inexistente_404(self):
        self.assertEqual(self.subir(uid="nada").status_code, 404)

    def test_content_type_incorrecto_400(self):
        self.assertEqual(self.subir(cab={"Content-Type": "text/plain"}).status_code, 400)

    def test_no_es_pdf_400(self):
        self.assertEqual(self.subir(cuerpo=b"hola").status_code, 400)

    def test_mayor_de_5mb_400(self):
        self.assertEqual(self.subir(cuerpo=b"%PDF" + b"0" * (5 * 1024 * 1024)).status_code, 400)


if __name__ == "__main__":
    unittest.main()

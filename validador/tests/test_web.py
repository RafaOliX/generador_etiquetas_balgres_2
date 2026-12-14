# -*- coding: utf-8 -*-
import io
import unittest

from openpyxl import load_workbook

from app.api import ErrorApi
from app.web import crear_app


def fila(n):
    return {"numero": n, "uid": "u%d" % n, "estado": "impresa",
            "fecha": "2026-12-08 10:00:00", "producto": "ACACIA", "formato": "48X48",
            "empaque": "BA", "num_cajas": 10, "metros_totales": 23.0, "calidad": "A",
            "tono": 25, "calibre": "C", "seleccionadora": "15", "turno": "1",
            "estacion": "PC-1", "validacion": "pendiente", "validado_por": None,
            "fecha_validacion": None, "motivo_rechazo": None, "tiene_pdf": True}


class ApiFalsa(object):
    def __init__(self):
        self.caida = False
        self.filtros = None
        self.validaciones = []

    def etiquetas(self, **filtros):
        if self.caida:
            raise ErrorApi(503, "la API no responde")
        self.filtros = filtros
        return [fila(7641), fila(7640)]

    def pdf(self, numero):
        if numero != 7640:
            raise ErrorApi(404, "la etiqueta no tiene PDF")
        return b"%PDF-1.4 x"

    def validar(self, numeros, resultado, validador, motivo=""):
        self.validaciones.append((numeros, resultado, validador, motivo))
        return {"actualizadas": len(numeros), "sin_cambio": 0}


class TestWeb(unittest.TestCase):
    def setUp(self):
        self.api = ApiFalsa()
        self.c = crear_app(self.api, ["01", "02"], "123456", "s").test_client()
        self.c.post("/entrar", data={"pin": "123456"})

    def post(self, ruta, **cuerpo):
        return self.c.post(ruta, json=cuerpo)

    def test_index_muestra_validadores(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'data-v="02"', r.data)

    def test_pendientes_filtra_impresas(self):
        r = self.c.get("/api/etiquetas?producto=ACA")
        self.assertEqual([f["numero"] for f in r.get_json()], [7641, 7640])
        f = self.api.filtros
        self.assertEqual((f["validacion"], f["estado"], f["producto"]),
                         ("pendiente", "impresa", "ACA"))

    def test_anuladas_no_filtra_validacion(self):
        self.assertEqual(self.c.get("/api/etiquetas?vista=anuladas").status_code, 200)
        self.assertEqual(self.api.filtros["estado"], "anulada")
        self.assertNotIn("validacion", self.api.filtros)

    def test_vista_invalida_400(self):
        self.assertEqual(self.c.get("/api/etiquetas?vista=x").status_code, 400)

    def test_validar(self):
        r = self.post("/api/validar", validador="01", numeros=[7640, 7641])
        self.assertEqual(r.get_json()["actualizadas"], 2)
        self.assertEqual(self.api.validaciones, [([7640, 7641], "validada", "01", "")])

    def test_validador_desconocido_400(self):
        r = self.post("/api/validar", validador="99", numeros=[7640])
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.api.validaciones, [])

    def test_numeros_invalidos_400(self):
        self.assertEqual(self.post("/api/validar", validador="01", numeros=["x"]).status_code, 400)
        self.assertEqual(self.post("/api/validar", validador="01", numeros=[]).status_code, 400)

    def test_rechazo_exige_motivo(self):
        self.assertEqual(self.post("/api/rechazar", validador="01", numeros=[7640]).status_code, 400)
        r = self.post("/api/rechazar", validador="01", numeros=[7640], motivo=" tono mal ")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.api.validaciones[-1], ([7640], "rechazada", "01", "tono mal"))

    def test_reabrir(self):
        self.post("/api/reabrir", validador="02", numeros=[7640])
        self.assertEqual(self.api.validaciones[-1][1:3], ("pendiente", "02"))

    def test_pdf(self):
        r = self.c.get("/etiqueta/7640/pdf")
        self.assertEqual((r.status_code, r.mimetype, r.data),
                         (200, "application/pdf", b"%PDF-1.4 x"))

    def test_pdf_inexistente_404(self):
        r = self.c.get("/etiqueta/1/pdf")
        self.assertEqual(r.status_code, 404)
        self.assertIn("error", r.get_json())

    def test_api_caida_503(self):
        self.api.caida = True
        r = self.c.get("/api/etiquetas")
        self.assertEqual(r.status_code, 503)
        self.assertIn("no responde", r.get_json()["error"])

    def test_reporte_xlsx(self):
        r = self.c.get("/reporte/pendientes?desde=2026-12-01")
        self.assertEqual(r.status_code, 200)
        ws = load_workbook(io.BytesIO(r.data)).active
        self.assertEqual(ws.max_row, 3)
        self.assertEqual(ws["A1"].value, "Secuencia")
        f = self.api.filtros
        self.assertEqual((f["validacion"], f["estado"], f["desde"], f["limite"]),
                         ("pendiente", "impresa", "2026-12-01", 5000))
        self.assertEqual(self.c.get("/reporte/otro").status_code, 404)


class TestPin(unittest.TestCase):
    def setUp(self):
        self.api = ApiFalsa()
        self.c = crear_app(self.api, ["01"], "123456", "s").test_client()

    def test_sin_sesion_redirige_y_api_401(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/entrar"))
        for ruta in ("/api/etiquetas", "/etiqueta/7640/pdf", "/reporte/completo"):
            self.assertEqual(self.c.get(ruta).status_code, 401, ruta)
        self.assertEqual(self.c.post("/api/validar", json={}).status_code, 401)
        self.assertIsNone(self.api.filtros)
        self.assertEqual(self.api.validaciones, [])

    def test_pin_correcto_abre(self):
        r = self.c.post("/entrar", data={"pin": "123456"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.c.get("/").status_code, 200)
        self.assertEqual(self.c.get("/api/etiquetas").status_code, 200)

    def test_pin_malo_401(self):
        self.assertEqual(self.c.post("/entrar", data={"pin": "000000"}).status_code, 401)
        self.assertEqual(self.c.get("/api/etiquetas").status_code, 401)

    def test_bloqueo_tras_5_fallos(self):
        for _ in range(5):
            self.c.post("/entrar", data={"pin": "mal"})
        self.assertEqual(self.c.post("/entrar", data={"pin": "123456"}).status_code, 429)
        self.assertEqual(self.c.get("/api/etiquetas").status_code, 401)

    def test_salud_sin_pin(self):
        self.assertEqual(self.c.get("/salud").status_code, 200)
        self.api.caida = True
        self.assertEqual(self.c.get("/salud").status_code, 503)

    def test_salir_cierra_sesion(self):
        self.c.post("/entrar", data={"pin": "123456"})
        self.c.get("/salir")
        self.assertEqual(self.c.get("/api/etiquetas").status_code, 401)

    def test_pin_corto_no_arranca(self):
        with self.assertRaises(ValueError):
            crear_app(self.api, ["01"], "123", "s")


class ApiProductos(ApiFalsa):
    def __init__(self):
        ApiFalsa.__init__(self)
        self.productos = []

    def maestros(self):
        return {"version": 3, "formatos": ["36X48", "48X48"], "empaques": [],
                "calidades": [], "calibres": [],
                "productos": [{"nombre": "ACACIA", "formato": "48X48", "codigo": "E1"}]}

    def cambios_maestros(self, limite=50):
        return [{"momento": "2026-12-09 10:00:00", "quien": "01", "accion": "agregar",
                 "producto": "X", "antes": "", "despues": "formato=48X48 codigo=E1"}]

    def agregar_producto(self, nombre, formato, codigo, operador):
        self.productos.append(("agregar", nombre, formato, codigo, operador))
        return {"nombre": nombre.upper(), "maestros_version": 4}

    def cambiar_producto(self, nombre, operador, formato=None, codigo=None):
        self.productos.append(("cambiar", nombre, formato, codigo, operador))
        return {"nombre": nombre.upper(), "maestros_version": 4}

    def eliminar_producto(self, nombre, operador):
        if nombre == "ZZZ":
            raise ErrorApi(404, "No existe el producto ZZZ")
        self.productos.append(("eliminar", nombre, operador))
        return {"nombre": nombre.upper(), "maestros_version": 4}


class TestProductos(unittest.TestCase):
    def setUp(self):
        self.api = ApiProductos()
        self.c = crear_app(self.api, ["01", "02"], "123456", "s").test_client()
        self.c.post("/entrar", data={"pin": "123456"})

    def post(self, ruta, **cuerpo):
        return self.c.post(ruta, json=cuerpo)

    def test_exige_sesion(self):
        otro = crear_app(self.api, ["01"], "123456", "s").test_client()
        self.assertEqual(otro.get("/productos").status_code, 302)
        for ruta in ("/api/productos", "/api/productos/cambios"):
            self.assertEqual(otro.get(ruta).status_code, 401, ruta)
        self.assertEqual(otro.post("/api/productos/agregar", json={}).status_code, 401)
        self.assertEqual(self.api.productos, [])

    def test_pagina_y_lista(self):
        r = self.c.get("/productos")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'<option value="02">', r.data)
        d = self.c.get("/api/productos").get_json()
        self.assertEqual((d["version"], d["formatos"]), (3, ["36X48", "48X48"]))
        self.assertEqual(d["productos"][0]["nombre"], "ACACIA")
        self.assertEqual(self.c.get("/api/productos/cambios").get_json()[0]["quien"], "01")

    def test_agregar(self):
        r = self.post("/api/productos/agregar", validador="01", nombre=" nuevo ",
                      formato="48X48", codigo="e1")
        self.assertEqual(r.get_json()["maestros_version"], 4)
        self.assertEqual(self.api.productos, [("agregar", "nuevo", "48X48", "e1", "01")])

    def test_cambiar_manda_none_si_viene_vacio(self):
        self.post("/api/productos/cambiar", validador="02", nombre="ACACIA",
                  formato="36X48", codigo="")
        self.assertEqual(self.api.productos, [("cambiar", "ACACIA", "36X48", None, "02")])

    def test_eliminar_y_error_de_la_api(self):
        self.post("/api/productos/eliminar", validador="01", nombre="ACACIA")
        self.assertEqual(self.api.productos, [("eliminar", "ACACIA", "01")])
        r = self.post("/api/productos/eliminar", validador="01", nombre="ZZZ")
        self.assertEqual(r.status_code, 404)
        self.assertIn("ZZZ", r.get_json()["error"])

    def test_exige_operador_y_nombre(self):
        for ruta in ("agregar", "cambiar", "eliminar"):
            r = self.post("/api/productos/" + ruta, validador="99", nombre="X")
            self.assertEqual(r.status_code, 400, ruta)
            r = self.post("/api/productos/" + ruta, validador="01", nombre=" ")
            self.assertEqual(r.status_code, 400, ruta)
        self.assertEqual(self.api.productos, [])


if __name__ == "__main__":
    unittest.main()

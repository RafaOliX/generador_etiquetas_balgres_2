# -*- coding: utf-8 -*-
import unittest

from app.db import Base, sembrar_maestros
from tests.test_api import EMPAQUES, PRODUCTOS, Servidor


class TestProductos(Servidor):
    def setUp(self):
        Servidor.setUp(self)
        sembrar_maestros(Base(self.ruta), PRODUCTOS, EMPAQUES, ["36X48", "48X48"],
                         ["A", "B"], ["A", "B", "C"])  # maestros_version = 2

    def maestros(self):
        return self.c.get("/v1/maestros").json()

    def producto(self, nombre):
        return [p for p in self.maestros()["productos"] if p["nombre"] == nombre][0]

    def alta(self, nombre="mont gris", formato="48X48", codigo="e675110b29", operador="01"):
        return self.c.post("/v1/productos", json={"nombre": nombre, "formato": formato,
                                                  "codigo": codigo, "operador": operador})

    def test_agregar(self):
        r = self.alta()
        self.assertEqual((r.status_code, r.json()),
                         (200, {"nombre": "MONT GRIS", "maestros_version": 3}))
        self.assertEqual(self.producto("MONT GRIS")["codigo"], "E675110B29")
        self.assertEqual(self.c.get("/v1/estado").json()["maestros_version"], 3)

    def test_agregar_repetido_409(self):
        self.assertEqual(self.alta(nombre="acacia", codigo="E1").status_code, 409)
        self.assertEqual(self.alta(codigo="E672351B29").status_code, 409)
        self.assertEqual(self.maestros()["version"], 2)

    def test_agregar_invalido_400(self):
        self.assertEqual(self.alta(formato="99X99").status_code, 400)
        self.assertEqual(self.alta(codigo="E 1").status_code, 400)
        r = self.c.post("/v1/productos", json={"nombre": "X", "formato": "48X48",
                                               "codigo": "E1"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.maestros()["version"], 2)

    def test_cambiar_formato_y_codigo(self):
        r = self.c.put("/v1/productos/ACACIA", json={"formato": "36X48", "operador": "01"})
        self.assertEqual((r.status_code, r.json()["maestros_version"]), (200, 3))
        self.assertEqual(self.producto("ACACIA")["formato"], "36X48")
        r = self.c.put("/v1/productos/ACACIA", json={"codigo": "e999", "operador": "01"})
        self.assertEqual(r.json()["maestros_version"], 4)
        self.assertEqual(self.producto("ACACIA")["codigo"], "E999")

    def test_cambiar_sin_cambios_no_sube_version(self):
        r = self.c.put("/v1/productos/ACACIA",
                       json={"formato": "48X48", "codigo": "E672351B29", "operador": "01"})
        self.assertEqual((r.status_code, r.json()["maestros_version"]), (200, 2))
        self.assertEqual(len(self.c.get("/v1/maestros/cambios").json()), 0)

    def test_cambiar_errores(self):
        put = lambda n, **kw: self.c.put("/v1/productos/" + n, json=dict(operador="01", **kw))
        self.assertEqual(put("NOEXISTE", formato="48X48").status_code, 404)
        self.assertEqual(put("ACACIA").status_code, 400)
        self.assertEqual(put("ACACIA", codigo="E670101B29").status_code, 409)
        self.assertEqual(put("ACACIA", formato="99X99").status_code, 400)
        self.assertEqual(self.c.put("/v1/productos/ACACIA", json={}).status_code, 400)
        self.assertEqual(self.maestros()["version"], 2)

    def test_nombre_con_espacios(self):
        self.alta()
        r = self.c.put("/v1/productos/MONT%20GRIS", json={"formato": "36X48", "operador": "01"})
        self.assertEqual(r.status_code, 200)
        r = self.c.delete("/v1/productos/MONT%20GRIS", params={"operador": "01"})
        self.assertEqual(r.status_code, 200)

    def test_eliminar(self):
        r = self.c.delete("/v1/productos/BIANCO", params={"operador": "01"})
        self.assertEqual((r.status_code, r.json()["maestros_version"]), (200, 3))
        self.assertEqual([p["nombre"] for p in self.maestros()["productos"]], ["ACACIA"])
        r = self.c.delete("/v1/productos/ACACIA", params={"operador": "01"})
        self.assertEqual(r.status_code, 409)

    def test_eliminar_errores(self):
        self.assertEqual(self.c.delete("/v1/productos/BIANCO").status_code, 400)
        r = self.c.delete("/v1/productos/NOEXISTE", params={"operador": "01"})
        self.assertEqual(r.status_code, 404)

    def test_historial(self):
        self.alta()
        self.c.put("/v1/productos/MONT GRIS", json={"formato": "36X48", "operador": "02"})
        self.c.delete("/v1/productos/MONT GRIS", params={"operador": "01"})
        filas = self.c.get("/v1/maestros/cambios").json()
        self.assertEqual([f["accion"] for f in filas], ["eliminar", "cambiar", "agregar"])
        self.assertEqual([f["quien"] for f in filas], ["01", "02", "01"])
        self.assertEqual(filas[1]["antes"], "formato=48X48 codigo=E675110B29")
        self.assertEqual(filas[1]["despues"], "formato=36X48 codigo=E675110B29")
        self.assertRegex(filas[2]["momento"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
        self.assertEqual(len(self.c.get("/v1/maestros/cambios?limite=2").json()), 2)
        self.assertEqual(self.c.get("/v1/maestros/cambios?limite=0").status_code, 400)

    def test_sin_token_401(self):
        s = self.sin_token
        self.assertEqual(s.post("/v1/productos", json={}).status_code, 401)
        self.assertEqual(s.put("/v1/productos/ACACIA", json={}).status_code, 401)
        self.assertEqual(s.delete("/v1/productos/ACACIA?operador=01").status_code, 401)
        self.assertEqual(s.get("/v1/maestros/cambios").status_code, 401)


if __name__ == "__main__":
    unittest.main()

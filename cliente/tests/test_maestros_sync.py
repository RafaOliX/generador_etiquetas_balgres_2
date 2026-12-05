# -*- coding: utf-8 -*-
import os
import tempfile
import time
import unittest
from datetime import datetime

from balgres_cliente.almacen import Almacen
from balgres_cliente.maestros import ErrorMaestros, Maestros, META_MAESTROS, cargar_maestros
from balgres_cliente.sincronizador import Sincronizador


def datos(version=1):
    d = Maestros.por_defecto().a_dict()
    d["version"] = version
    return d


class ApiMaestros(object):
    def __init__(self, version=1):
        self.version = version
        self.respuesta = datos(version)
        self.descargas = 0

    def estado(self):
        return {"hora_servidor": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "version_api": "1", "maestros_version": self.version}

    def maestros(self):
        self.descargas += 1
        return self.respuesta


class TestMaestros(unittest.TestCase):
    def setUp(self):
        self.almacen = Almacen(os.path.join(tempfile.mkdtemp(), "c.db"))

    def test_por_defecto_tiene_84_productos(self):
        self.assertEqual(len(Maestros.por_defecto().productos), 84)

    def test_roundtrip(self):
        self.assertEqual(Maestros.desde_dict(datos(7)).a_dict(), datos(7))

    def test_rechaza_formato_inexistente(self):
        d = datos()
        d["productos"][0]["formato"] = "99X99"
        with self.assertRaises(ErrorMaestros):
            Maestros.desde_dict(d)

    def test_rechaza_codigo_repetido(self):
        d = datos()
        d["productos"][1]["codigo"] = d["productos"][0]["codigo"]
        with self.assertRaises(ErrorMaestros):
            Maestros.desde_dict(d)

    def test_rechaza_lista_vacia(self):
        d = datos()
        d["empaques"] = []
        with self.assertRaises(ErrorMaestros):
            Maestros.desde_dict(d)

    def test_cargar_sin_copia_usa_fabrica(self):
        self.assertEqual(cargar_maestros(self.almacen).version, 0)

    def test_cargar_copia_danada_usa_fabrica(self):
        self.almacen.guardar_meta(META_MAESTROS, {"version": 5})
        self.assertEqual(cargar_maestros(self.almacen).version, 0)

    def test_cargar_copia_valida(self):
        self.almacen.guardar_meta(META_MAESTROS, datos(4))
        self.assertEqual(cargar_maestros(self.almacen).version, 4)


class TestSincronizadorMaestros(unittest.TestCase):
    def armar(self, version):
        self.almacen = Almacen(os.path.join(tempfile.mkdtemp(), "c.db"))
        self.almacen.agregar_bloque(1, 20)
        self.api = ApiMaestros(version)
        return Sincronizador(self.almacen, self.api, "PC-1", 10, 5)

    def test_descarga_en_el_arranque(self):
        s = self.armar(2)
        s.ciclo()
        self.assertEqual(self.api.descargas, 1)
        self.assertEqual(cargar_maestros(self.almacen).version, 2)
        self.assertTrue(s.tomar_maestros_nuevos())
        self.assertFalse(s.tomar_maestros_nuevos())

    def test_espera_ocio_despues_del_arranque(self):
        s = self.armar(1)
        s.ciclo()
        self.api.version = 2
        self.api.respuesta = datos(2)
        s.marcar_actividad()
        s.ciclo()
        self.assertEqual(self.api.descargas, 1)
        s._ultima_actividad = time.time() - 1000
        s.ciclo()
        self.assertEqual(self.api.descargas, 2)
        self.assertEqual(cargar_maestros(self.almacen).version, 2)

    def test_misma_version_no_descarga(self):
        s = self.armar(1)
        self.almacen.guardar_meta(META_MAESTROS, datos(1))
        s.ciclo()
        self.assertEqual(self.api.descargas, 0)
        self.assertFalse(s.maestros_nuevos)

    def test_maestros_invalidos_no_reemplazan_ni_repiten(self):
        s = self.armar(3)
        malo = datos(3)
        malo["productos"] = []
        self.api.respuesta = malo
        s.ciclo()
        s.ciclo()
        self.assertEqual(self.api.descargas, 1)
        self.assertIsNone(self.almacen.leer_meta(META_MAESTROS))
        self.assertFalse(s.maestros_nuevos)


if __name__ == "__main__":
    unittest.main()

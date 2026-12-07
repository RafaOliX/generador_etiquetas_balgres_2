# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from balgres_cliente.almacen import Almacen
from balgres_cliente.formulario import EstadoFormulario, es_calibre
from balgres_cliente.maestros import (META_MAESTROS, Maestros, agregar_calibre_local,
                                      cargar_maestros)


class TestCalibre(unittest.TestCase):
    def setUp(self):
        self.almacen = Almacen(os.path.join(tempfile.mkdtemp(), "c.db"))

    def test_es_calibre(self):
        self.assertTrue(es_calibre("A"))
        for malo in ("a", "AB", "1", "-", ""):
            self.assertFalse(es_calibre(malo), malo)

    def test_minuscula_pasa_a_mayuscula(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.elegir_calibre("x")
        self.assertEqual(e.calibre, "X")

    def test_invalido_se_ignora(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.elegir_calibre("C")
        for malo in ("12", "AB", "1", "-"):
            e.elegir_calibre(malo)
            self.assertEqual(e.calibre, "C")

    def test_borrar_deja_vacio(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.elegir_calibre("C")
        e.elegir_calibre("")
        self.assertEqual(e.calibre, "")

    def test_letra_nueva_sobrevive_al_ajuste(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.elegir_calibre("Z")
        e.ajustar_a_maestros(Maestros.por_defecto())
        self.assertEqual(e.calibre, "Z")

    def test_calibre_local_aparece_en_maestros(self):
        self.assertTrue(agregar_calibre_local(self.almacen, "Z"))
        self.assertIn("Z", cargar_maestros(self.almacen).calibres)

    def test_calibre_repetido_no_se_duplica(self):
        self.assertFalse(agregar_calibre_local(self.almacen, "A"))
        agregar_calibre_local(self.almacen, "Z")
        self.assertFalse(agregar_calibre_local(self.almacen, "Z"))
        self.assertEqual(cargar_maestros(self.almacen).calibres.count("Z"), 1)

    def test_calibre_local_se_suma_a_maestros_del_servidor(self):
        agregar_calibre_local(self.almacen, "Z")
        d = Maestros.por_defecto().a_dict()
        d["version"] = 5
        self.almacen.guardar_meta(META_MAESTROS, d)
        m = cargar_maestros(self.almacen)
        self.assertEqual(m.version, 5)
        self.assertIn("Z", m.calibres)


if __name__ == "__main__":
    unittest.main()

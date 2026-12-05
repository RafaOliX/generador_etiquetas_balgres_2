# -*- coding: utf-8 -*-
import re
import unittest

from balgres_cliente import maestros_default as m
from balgres_cliente.dominio import Etiqueta, calcular_metraje


class TestMaestros(unittest.TestCase):
    def test_cantidad_de_productos(self):
        self.assertEqual(len(m.PRODUCTOS), 84)

    def test_formatos_de_productos_son_validos(self):
        for nombre, (formato, _) in m.PRODUCTOS.items():
            self.assertIn(formato, m.FORMATOS, nombre)

    def test_codigos_no_vacios_ni_repetidos(self):
        codigos = [c for _, c in m.PRODUCTOS.values()]
        self.assertTrue(all(codigos))
        self.assertEqual(len(codigos), len(set(codigos)))

    def test_codigo_barras_valido_para_todos(self):
        patron = re.compile(r"^\*[A-Z0-9-]+\*$")
        for nombre in m.PRODUCTOS:
            e = Etiqueta(nombre, m.formato_de(nombre), "BA", "A", 25, "C", 10, "15", "1",
                         codigo_producto=m.codigo_de(nombre))
            self.assertRegex(e.codigo_barras, patron)

    def test_metraje_con_empaque_real(self):
        self.assertEqual(calcular_metraje(50, *m.EMPAQUES["BA"]), (1, 2, 115.0))

    def test_prueba_y_guion_siguen_presentes(self):
        self.assertIn("PRUEBA", m.PRODUCTOS)
        self.assertIn("-", m.PRODUCTOS)


if __name__ == "__main__":
    unittest.main()

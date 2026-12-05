# -*- coding: utf-8 -*-
import unittest

from balgres_cliente.dominio import ErrorValidacion
from balgres_cliente.formulario import EstadoFormulario
from balgres_cliente.maestros import Maestros


class TestValidarPrevio(unittest.TestCase):
    def armar(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.elegir_producto("BIANCO")
        e.empaque = "BA"
        e.elegir_calibre("C")
        e.poner_cajas("10")
        return e

    def test_no_exige_seleccionadora_ni_turno(self):
        self.armar().validar_previo()

    def test_exige_producto(self):
        e = self.armar()
        e.producto = ""
        with self.assertRaises(ErrorValidacion):
            e.validar_previo()

    def test_exige_cajas_validas(self):
        e = self.armar()
        e.poner_cajas("600")
        with self.assertRaises(ErrorValidacion):
            e.validar_previo()

    def test_no_modifica_el_estado(self):
        e = self.armar()
        e.validar_previo()
        self.assertEqual((e.seleccionadora, e.turno), ("", ""))


if __name__ == "__main__":
    unittest.main()

# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from balgres_cliente.almacen import Almacen
from balgres_cliente.dominio import ErrorValidacion
from balgres_cliente.formulario import EstadoFormulario
from balgres_cliente.maestros import Maestros


def completo():
    e = EstadoFormulario(Maestros.por_defecto())
    e.elegir_producto("BIANCO")
    e.empaque = "BA"
    e.cambiar_tono(4)
    e.elegir_calibre("C")
    e.poner_cajas("10")
    e.seleccionadora = "15"
    e.turno = "1"
    return e


class TestFormulario(unittest.TestCase):
    def test_producto_autocompleta_formato(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.elegir_producto("ALAMO")
        self.assertEqual(e.formato, "48X48")
        e.elegir_producto("ANTRACITA")
        self.assertEqual(e.formato, "36X48")

    def test_formato_se_puede_cambiar_a_mano(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.elegir_producto("ANTRACITA")
        e.formato = "36X36"
        self.assertEqual(e.a_etiqueta().formato, "36X36")

    def test_calidad_b_fija_tono_y_calibre(self):
        e = completo()
        e.elegir_calidad("B")
        self.assertEqual((e.tono, e.calibre, e.tono_fijo), (50, "-", True))
        e.cambiar_tono(1)
        e.elegir_calibre("A")
        self.assertEqual((e.tono, e.calibre), (50, "-"))

    def test_volver_a_calidad_a_recupera_valores(self):
        e = completo()
        self.assertEqual((e.tono, e.calibre), (25, "C"))
        e.elegir_calidad("B")
        e.elegir_calidad("A")
        self.assertEqual((e.tono, e.calibre), (25, "C"))

    def test_tono_respeta_limites(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.cambiar_tono(-1)
        self.assertEqual(e.tono, 5)
        e.cambiar_tono(100)
        self.assertEqual(e.tono, 100)

    def test_cajas(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.poner_cajas("abc")
        self.assertEqual(e.num_cajas, 0)
        e.cambiar_cajas(1)
        self.assertEqual(e.num_cajas, 1)
        e.poner_cajas("12")
        self.assertEqual(e.num_cajas, 12)
        e.cambiar_cajas(1000)
        self.assertEqual(e.num_cajas, 500)

    def test_metraje_texto(self):
        e = EstadoFormulario(Maestros.por_defecto())
        self.assertEqual(e.texto_metraje(), "")
        e.empaque = "BA"
        e.poner_cajas("50")
        self.assertEqual(e.texto_metraje(), "1 paleta(s) + 2 caja(s) = 115.00 m")
        e.poner_cajas("48")
        self.assertEqual(e.texto_metraje(), "1 paleta(s) = 110.40 m")
        e.poner_cajas("10")
        self.assertEqual(e.texto_metraje(), "10 caja(s) = 23.00 m")

    def test_a_etiqueta_valida_y_codigo_barras(self):
        et = completo().a_etiqueta().normalizar().validar()
        self.assertEqual(et.codigo_barras, "*E670101B29BAA25*")

    def test_producto_inexistente_no_valida(self):
        e = completo()
        e.producto = "NOEXISTE"
        with self.assertRaises(ErrorValidacion):
            e.a_etiqueta().normalizar().validar()

    def test_cargar_ultima_etiqueta(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.cargar(completo().a_etiqueta().a_dict())
        self.assertEqual((e.producto, e.formato, e.empaque, e.calidad), ("BIANCO", "48X48", "BA", "A"))
        self.assertEqual((e.tono, e.calibre, e.num_cajas), (25, "C", 10))
        self.assertEqual((e.seleccionadora, e.turno), ("15", "1"))

    def test_cargar_descarta_lo_que_ya_no_existe(self):
        e = EstadoFormulario(Maestros.por_defecto())
        e.cargar({"producto": "NOEXISTE", "formato": "99X99", "empaque": "ZZ",
                  "calidad": "A", "tono": 25, "calibre": "C", "num_cajas": 10,
                  "seleccionadora": "99", "turno": "1"})
        self.assertEqual((e.producto, e.formato, e.empaque, e.seleccionadora), ("", "", "", ""))
        self.assertEqual(e.turno, "1")

    def test_ajustar_a_maestros_nuevos(self):
        e = completo()
        m2 = Maestros.por_defecto()
        del m2.productos["BIANCO"]
        e.ajustar_a_maestros(m2)
        self.assertEqual(e.producto, "")


class TestAlmacenInterfaz(unittest.TestCase):
    def setUp(self):
        self.a = Almacen(os.path.join(tempfile.mkdtemp(), "c.db"))

    def test_proximo_numero(self):
        self.assertIsNone(self.a.proximo_numero())
        self.a.agregar_bloque(10, 11)
        self.assertEqual(self.a.proximo_numero(), 10)
        self.a.tomar_numero("a", {})
        self.assertEqual(self.a.proximo_numero(), 11)
        self.a.tomar_numero("b", {})
        self.assertIsNone(self.a.proximo_numero())

    def test_ultima_etiqueta(self):
        self.assertIsNone(self.a.ultima_etiqueta())
        self.a.agregar_bloque(1, 3)
        self.a.tomar_numero("a", {"producto": "X"})
        self.a.tomar_numero("b", {"producto": "Y"})
        self.assertEqual(self.a.ultima_etiqueta(), {"producto": "Y"})


if __name__ == "__main__":
    unittest.main()

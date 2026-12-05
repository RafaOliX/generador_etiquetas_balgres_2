# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from balgres_cliente.almacen import Almacen, SinNumeros
from balgres_cliente.dominio import Etiqueta, ErrorValidacion, calcular_metraje


def nueva(calidad="A", tono=25, calibre="C"):
    return Etiqueta("ACACIA", "48X48", "BA", calidad, tono, calibre, 10, "15", "1",
                    codigo_producto="E670101B29")


class TestDominio(unittest.TestCase):
    def test_calidad_b_fija_tono_y_calibre(self):
        e = nueva("B", 5, "X").normalizar().validar()
        self.assertEqual((e.tono, e.calibre), (50, "-"))

    def test_tono_invalido(self):
        with self.assertRaises(ErrorValidacion):
            nueva("A", 7).normalizar().validar()

    def test_calibre_obligatorio_en_a(self):
        with self.assertRaises(ErrorValidacion):
            nueva("A", 25, "").normalizar().validar()

    def test_codigo_barras(self):
        self.assertEqual(nueva("A", 5).codigo_barras, "*E670101B29BAA05*")

    def test_metraje(self):
        self.assertEqual(calcular_metraje(50, 2.3, 110.4, 48), (1, 2, 115.0))

    def test_valores_word_duplica_etiquetas(self):
        v = nueva().valores_word(7640)
        self.assertEqual(v["secuencia_1"], "7640")
        self.assertEqual(v["secuencia_2"], "7640")
        self.assertEqual(v["codigo_1"], v["codigo_2"])

    def test_roundtrip_dict(self):
        e = nueva()
        self.assertEqual(Etiqueta.desde_dict(e.a_dict()).a_dict(), e.a_dict())


class TestAlmacen(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.a = Almacen(os.path.join(self.dir, "c.db"))

    def test_numeros_correlativos_sin_repetir(self):
        self.a.agregar_bloque(7640, 7644)
        usados = [self.a.tomar_numero("u%d" % i, {}) for i in range(5)]
        self.assertEqual(usados, [7640, 7641, 7642, 7643, 7644])
        with self.assertRaises(SinNumeros):
            self.a.tomar_numero("u9", {})

    def test_bloque_repetido_no_reactiva_usados(self):
        self.a.agregar_bloque(100, 102)
        self.a.tomar_numero("a", {})
        self.a.agregar_bloque(100, 102)
        self.assertEqual(self.a.disponibles(), 2)
        self.assertEqual(self.a.tomar_numero("b", {}), 101)

    def test_cola_y_reenvio(self):
        self.a.agregar_bloque(1, 3)
        self.a.tomar_numero("x", {"k": 1})
        self.assertEqual(self.a.contar_pendientes(), 1)
        self.a.marcar_enviada("x")
        self.assertEqual(self.a.contar_pendientes(), 0)
        self.a.actualizar_etiqueta("x", estado="impresa")
        self.assertEqual(self.a.contar_pendientes(), 1)

    def test_pdf_pendiente_de_subir(self):
        self.a.agregar_bloque(1, 1)
        self.a.tomar_numero("x", {})
        self.a.marcar_enviada("x")
        self.a.actualizar_etiqueta("x", pdf_path="a.pdf")
        self.assertEqual(self.a.contar_pendientes(), 1)
        self.a.marcar_pdf_enviado("x")
        self.assertEqual(self.a.contar_pendientes(), 0)

    def test_meta(self):
        self.a.guardar_meta("m", {"v": 3})
        self.assertEqual(self.a.leer_meta("m"), {"v": 3})
        self.assertIsNone(self.a.leer_meta("nada"))


if __name__ == "__main__":
    unittest.main()

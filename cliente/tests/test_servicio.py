# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from balgres_cliente.almacen import Almacen, SinNumeros
from balgres_cliente.dominio import Etiqueta, ErrorValidacion, titulos_controles
from balgres_cliente.errores import ErrorEtiqueta, ErrorImpresion, ErrorWord
from balgres_cliente.servicio import Servicio


class GeneradorFalso(object):
    def __init__(self, falla=False):
        self.falla = falla
        self.llamadas = []

    def crear_pdf(self, etiqueta, numero, ruta):
        self.llamadas.append(numero)
        if self.falla:
            raise ErrorWord("Word colgado")
        with open(ruta, "wb") as f:
            f.write(b"%PDF")


class ImpresorFalso(object):
    def __init__(self, falla=False):
        self.falla = falla
        self.impresos = []

    def imprimir(self, pdf):
        if self.falla:
            raise ErrorImpresion("sin papel")
        self.impresos.append(pdf)


def etiqueta(calidad="B"):
    return Etiqueta("ACACIA", "48X48", "BA", calidad, 50, "-", 10, "15", "1")


class TestServicio(unittest.TestCase):
    def armar(self, gen=None, imp=None, bloque=(100, 110)):
        d = tempfile.mkdtemp()
        self.almacen = Almacen(os.path.join(d, "c.db"))
        self.almacen.agregar_bloque(*bloque)
        self.gen = gen or GeneradorFalso()
        self.imp = imp or ImpresorFalso()
        return Servicio(self.almacen, self.gen, self.imp, d)

    def test_exito(self):
        s = self.armar()
        r = s.generar(etiqueta())
        self.assertEqual(r.numero, 100)
        self.assertEqual(self.imp.impresos, [r.ruta_pdf])
        fila = self.almacen.pendientes_envio()[0]
        self.assertEqual(fila["estado"], "impresa")
        self.assertEqual(fila["pdf_path"], r.ruta_pdf)

    def test_numeros_consecutivos(self):
        s = self.armar()
        self.assertEqual([s.generar(etiqueta()).numero for _ in range(3)], [100, 101, 102])

    def test_falla_word_anula_y_consume_numero(self):
        s = self.armar(gen=GeneradorFalso(falla=True))
        with self.assertRaises(ErrorEtiqueta) as cm:
            s.generar(etiqueta())
        self.assertEqual(cm.exception.numero, 100)
        self.assertEqual(self.imp.impresos, [])
        self.assertEqual(self.almacen.pendientes_envio()[0]["estado"], "anulada")
        self.gen.falla = False
        self.assertEqual(s.generar(etiqueta()).numero, 101)

    def test_falla_impresora_anula(self):
        s = self.armar(imp=ImpresorFalso(falla=True))
        with self.assertRaises(ErrorEtiqueta):
            s.generar(etiqueta())
        self.assertEqual(self.almacen.pendientes_envio()[0]["estado"], "anulada")

    def test_validacion_no_consume_numero(self):
        s = self.armar()
        malo = Etiqueta("", "48X48", "BA", "B", 50, "-", 10, "15", "1")
        with self.assertRaises(ErrorValidacion):
            s.generar(malo)
        self.assertEqual(self.almacen.disponibles(), 11)

    def test_sin_numeros(self):
        s = self.armar(bloque=(1, 1))
        s.generar(etiqueta())
        with self.assertRaises(SinNumeros):
            s.generar(etiqueta())

    def test_obligatorios_estan_en_valores_word(self):
        v = etiqueta().valores_word(1)
        self.assertTrue(set(titulos_controles(False)) <= set(v))


if __name__ == "__main__":
    unittest.main()

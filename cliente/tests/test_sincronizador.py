# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from datetime import datetime, timedelta

from balgres_cliente.almacen import Almacen
from balgres_cliente.api import Conflicto, ErrorRed, ErrorServidor
from balgres_cliente.sincronizador import Sincronizador


class ApiFalsa(object):
    def __init__(self):
        self.hora = datetime.now()
        self.bloque = (1, 10)
        self.enviados = []
        self.pdfs_subidos = []
        self.fallar_bloque = False
        self.fallar_red_estado = False
        self.conflicto_en = set()
        self.fallar_pdf_en = set()

    def estado(self):
        if self.fallar_red_estado:
            raise ErrorRed("sin red")
        return {"hora_servidor": self.hora.strftime("%Y-%m-%d %H:%M:%S"), "version_api": "1"}

    def pedir_bloque(self, estacion, cantidad, solicitud_id):
        if self.fallar_bloque:
            raise ErrorRed("sin red")
        return {"desde": self.bloque[0], "hasta": self.bloque[1]}

    def enviar_etiqueta(self, registro):
        if registro["numero"] in self.conflicto_en:
            raise Conflicto(409, "numero en uso")
        self.enviados.append(registro)
        return {"uid": registro["uid"], "numero": registro["numero"]}

    def subir_pdf(self, uid, ruta):
        if uid in self.fallar_pdf_en:
            raise ErrorServidor(500, "boom")
        self.pdfs_subidos.append(uid)


class TestSincronizador(unittest.TestCase):
    def armar(self, umbral=5, tamano=10, bloque=(1, 10)):
        d = tempfile.mkdtemp()
        self.almacen = Almacen(os.path.join(d, "c.db"))
        self.api = ApiFalsa()
        self.api.bloque = bloque
        self.dir = d
        return Sincronizador(self.almacen, self.api, "PC-1", tamano, umbral)

    def test_ciclo_pide_bloque_si_quedan_pocos(self):
        s = self.armar(umbral=5, bloque=(1, 10))
        s.ciclo()
        self.assertEqual(self.almacen.disponibles(), 10)
        self.assertTrue(s.conectado)

    def test_no_pide_bloque_si_hay_suficientes(self):
        s = self.armar(umbral=5)
        self.almacen.agregar_bloque(1, 20)
        s.ciclo()
        self.assertEqual(self.almacen.disponibles(), 20)

    def test_mismo_solicitud_id_si_bloque_anterior_no_respondio(self):
        s = self.armar(umbral=5, bloque=(1, 10))
        s.api.fallar_bloque = True
        with self.assertRaises(ErrorRed):
            s.ciclo()
        sol1 = self.almacen.leer_meta("solicitud_bloque")
        self.assertIsNotNone(sol1)
        with self.assertRaises(ErrorRed):
            s.ciclo()
        self.assertEqual(self.almacen.leer_meta("solicitud_bloque"), sol1)
        s.api.fallar_bloque = False
        s.ciclo()
        self.assertIsNone(self.almacen.leer_meta("solicitud_bloque"))

    def test_envia_pendientes_y_marca_enviada(self):
        s = self.armar()
        self.almacen.agregar_bloque(1, 5)
        self.almacen.tomar_numero("u1", {"producto": "ACACIA"})
        s.ciclo()
        self.assertEqual(self.almacen.contar_pendientes(), 0)
        self.assertEqual(len(self.api.enviados), 1)
        self.assertEqual(self.api.enviados[0]["estacion"], "PC-1")

    def test_conflicto_no_detiene_el_resto(self):
        s = self.armar()
        self.almacen.agregar_bloque(1, 5)
        self.almacen.tomar_numero("u1", {})
        self.almacen.tomar_numero("u2", {})
        s.api.conflicto_en = {1}
        s.ciclo()
        self.assertEqual(self.almacen.contar_pendientes(), 1)
        restante = self.almacen.pendientes_envio()[0]
        self.assertEqual(restante["numero"], 1)
        self.assertIn("409", restante["ultimo_error"])

    def test_sube_pdf_pendiente(self):
        s = self.armar()
        self.almacen.agregar_bloque(1, 5)
        self.almacen.tomar_numero("u1", {})
        ruta = os.path.join(self.dir, "1.pdf")
        with open(ruta, "wb") as f:
            f.write(b"%PDF")
        self.almacen.actualizar_etiqueta("u1", pdf_path=ruta)
        s.ciclo()
        self.assertEqual(self.api.pdfs_subidos, ["u1"])
        self.assertEqual(self.almacen.contar_pendientes(), 0)

    def test_no_sube_pdf_de_etiqueta_anulada(self):
        s = self.armar()
        self.almacen.agregar_bloque(1, 5)
        self.almacen.tomar_numero("u1", {})
        ruta = os.path.join(self.dir, "1.pdf")
        with open(ruta, "wb") as f:
            f.write(b"%PDF")
        self.almacen.actualizar_etiqueta("u1", pdf_path=ruta, estado="anulada")
        s.ciclo()
        self.assertEqual(self.api.pdfs_subidos, [])
        self.assertEqual(self.almacen.contar_pendientes(), 0)

    def test_desfase_de_reloj_se_calcula(self):
        s = self.armar()
        self.almacen.agregar_bloque(1, 5)
        s.api.hora = datetime.now() - timedelta(days=365 * 15)
        s.ciclo()
        self.assertGreater(s.desfase, 300)

    def test_sin_red_marca_desconectado(self):
        s = self.armar()
        s.api.fallar_red_estado = True
        with self.assertRaises(ErrorRed):
            s.ciclo()
        self.assertFalse(s.conectado)


if __name__ == "__main__":
    unittest.main()

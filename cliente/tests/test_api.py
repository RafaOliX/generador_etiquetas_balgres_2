# -*- coding: utf-8 -*-
import json
import unittest
import urllib.error

try:
    from unittest import mock
except ImportError:
    import mock

from balgres_cliente.api import ClienteApi, Conflicto, ErrorRed, ErrorServidor


class RespuestaFalsa(object):
    def __init__(self, cuerpo):
        self._cuerpo = cuerpo

    def read(self):
        return self._cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestClienteApi(unittest.TestCase):
    def setUp(self):
        self.api = ClienteApi("http://servidor:8089", "tok123", timeout=1.0)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_estado_ok(self, urlopen):
        cuerpo = json.dumps({"hora_servidor": "2026-12-05 10:00:00", "version_api": "1"})
        urlopen.return_value = RespuestaFalsa(cuerpo.encode("utf-8"))
        r = self.api.estado()
        self.assertEqual(r["version_api"], "1")
        req = urlopen.call_args[0][0]
        self.assertEqual(req.get_header("X-token"), "tok123")
        self.assertEqual(req.full_url, "http://servidor:8089/v1/estado")

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_pedir_bloque_envia_json(self, urlopen):
        urlopen.return_value = RespuestaFalsa(
            json.dumps({"desde": 1, "hasta": 500}).encode("utf-8"))
        r = self.api.pedir_bloque("PC-1", 500, "sol-1")
        self.assertEqual((r["desde"], r["hasta"]), (1, 500))
        req = urlopen.call_args[0][0]
        enviado = json.loads(req.data.decode("utf-8"))
        self.assertEqual(enviado["solicitud_id"], "sol-1")
        self.assertEqual(req.get_header("Content-type"), "application/json; charset=utf-8")

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_409_lanza_conflicto(self, urlopen):
        err = urllib.error.HTTPError("url", 409, "conflicto", {}, None)
        err.read = lambda: b'{"error": "numero en uso"}'
        urlopen.side_effect = err
        with self.assertRaises(Conflicto):
            self.api.enviar_etiqueta({"uid": "x"})

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_500_lanza_error_servidor_no_conflicto(self, urlopen):
        err = urllib.error.HTTPError("url", 500, "boom", {}, None)
        err.read = lambda: b'{"error": "boom"}'
        urlopen.side_effect = err
        with self.assertRaises(ErrorServidor) as cm:
            self.api.enviar_etiqueta({"uid": "x"})
        self.assertNotIsInstance(cm.exception, Conflicto)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_sin_red_lanza_error_red(self, urlopen):
        urlopen.side_effect = OSError("timed out")
        with self.assertRaises(ErrorRed):
            self.api.estado()

    @mock.patch("balgres_cliente.api.open", create=True)
    @mock.patch("urllib.request.OpenerDirector.open")
    def test_subir_pdf_content_type(self, urlopen, open_falso):
        open_falso.return_value.__enter__.return_value.read.return_value = b"%PDF-1.4"
        urlopen.return_value = RespuestaFalsa(json.dumps({"bytes": 8}).encode("utf-8"))
        self.api.subir_pdf("uid-1", "falso.pdf")
        req = urlopen.call_args[0][0]
        self.assertEqual(req.get_header("Content-type"), "application/pdf")
        self.assertEqual(req.data, b"%PDF-1.4")


class TestSinProxy(unittest.TestCase):
    def test_ignora_el_proxy_del_entorno(self):
        import http.server
        import os
        import threading

        class Manejador(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                cuerpo = b'{"version_api": "1"}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def log_message(self, *args):
                pass

        servidor = http.server.HTTPServer(("127.0.0.1", 0), Manejador)
        hilo = threading.Thread(target=servidor.serve_forever)
        hilo.daemon = True
        hilo.start()
        previo = os.environ.get("http_proxy")
        os.environ["http_proxy"] = "http://127.0.0.1:1"  # puerto cerrado: si se usa, falla
        try:
            api = ClienteApi("http://127.0.0.1:{}".format(servidor.server_address[1]),
                             "t", timeout=2.0)
            self.assertEqual(api.estado()["version_api"], "1")
        finally:
            if previo is None:
                del os.environ["http_proxy"]
            else:
                os.environ["http_proxy"] = previo
            servidor.shutdown()
            servidor.server_close()


if __name__ == "__main__":
    unittest.main()

# -*- coding: utf-8 -*-
"""Cliente HTTP del servidor. Contrato: compartido/contrato_api.md.

Solo urllib y json para correr en Python 3.4 (Windows XP). Los errores se
separan en tres grupos para que el sincronizador decida que hacer.
"""

import json
import urllib.error
import urllib.request

TIPO_JSON = "application/json; charset=utf-8"
TIPO_PDF = "application/pdf"


class ErrorRed(Exception):
    """No hubo respuesta del servidor (WiFi caida, timeout, DNS)."""


class ErrorServidor(Exception):
    """El servidor respondio con error."""

    def __init__(self, codigo, detalle):
        self.codigo = codigo
        self.detalle = detalle
        Exception.__init__(self, "Servidor {}: {}".format(codigo, detalle))


class Conflicto(ErrorServidor):
    """409: el numero o el uid ya tienen otro significado. No se reintenta."""


class ClienteApi(object):
    def __init__(self, url, token, timeout=3.0):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout
        # El servidor esta en la red local: se ignora cualquier proxy del sistema
        # (variables http_proxy o configuracion de Internet Explorer en Windows).
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _llamar(self, metodo, ruta, cuerpo=None, tipo=TIPO_JSON):
        cabeceras = {"X-Token": self.token}
        datos = None
        if cuerpo is not None:
            if isinstance(cuerpo, bytes):
                datos = cuerpo
            else:
                datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
            cabeceras["Content-Type"] = tipo
        req = urllib.request.Request(self.url + ruta, data=datos,
                                     headers=cabeceras, method=metodo)
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                crudo = resp.read()
        except urllib.error.HTTPError as e:
            detalle = e.read().decode("utf-8", "replace")
            if e.code == 409:
                raise Conflicto(e.code, detalle)
            raise ErrorServidor(e.code, detalle)
        except OSError as e:
            # URLError y socket.timeout son subclases de OSError
            raise ErrorRed(str(e))
        if not crudo:
            return None
        return json.loads(crudo.decode("utf-8"))

    def estado(self):
        return self._llamar("GET", "/v1/estado")

    def pedir_bloque(self, estacion, cantidad, solicitud_id):
        return self._llamar("POST", "/v1/bloques", {
            "estacion": estacion,
            "cantidad": cantidad,
            "solicitud_id": solicitud_id,
        })

    def enviar_etiqueta(self, registro):
        return self._llamar("POST", "/v1/etiquetas", registro)

    def subir_pdf(self, uid, ruta_pdf):
        with open(ruta_pdf, "rb") as f:
            datos = f.read()
        return self._llamar("PUT", "/v1/etiquetas/{}/pdf".format(uid), datos, TIPO_PDF)

    def maestros(self):
        return self._llamar("GET", "/v1/maestros")

# -*- coding: utf-8 -*-
"""Cliente de la API Balgres (compartido/contrato_api.md). Solo libreria estandar."""

import json
import urllib.error
import urllib.parse
import urllib.request


class ErrorApi(Exception):
    def __init__(self, codigo, texto):
        Exception.__init__(self, texto)
        self.codigo = codigo
        self.texto = texto


class ClienteApi(object):
    def __init__(self, url, token, timeout=15):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout
        # La API esta en la red local: se ignora el proxy del sistema.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _llamar(self, metodo, ruta, cuerpo=None, params=None, crudo=False):
        url = self.url + ruta
        if params:
            limpios = {k: v for k, v in params.items() if v not in (None, "")}
            if limpios:
                url += "?" + urllib.parse.urlencode(limpios)
        cabeceras = {"X-Token": self.token}
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo).encode("utf-8")
            cabeceras["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=datos, headers=cabeceras, method=metodo)
        try:
            with self._opener.open(req, timeout=self.timeout) as r:
                contenido = r.read()
        except urllib.error.HTTPError as e:
            try:
                texto = json.loads(e.read().decode("utf-8")).get("error", "")
            except (ValueError, AttributeError):
                texto = ""
            raise ErrorApi(e.code, texto or "error {}".format(e.code))
        except OSError as e:
            raise ErrorApi(503, "la API no responde: {}".format(e))
        return contenido if crudo else json.loads(contenido.decode("utf-8"))

    def etiquetas(self, **filtros):
        return self._llamar("GET", "/v1/etiquetas", params=filtros)

    def pdf(self, numero):
        return self._llamar("GET", "/v1/etiquetas/{}/pdf".format(int(numero)), crudo=True)

    def validar(self, numeros, resultado, validador, motivo=""):
        return self._llamar("POST", "/v1/validaciones", {
            "numeros": numeros, "resultado": resultado,
            "validador": validador, "motivo": motivo})

    def maestros(self):
        return self._llamar("GET", "/v1/maestros")

    def cambios_maestros(self, limite=50):
        return self._llamar("GET", "/v1/maestros/cambios", params={"limite": limite})

    def agregar_producto(self, nombre, formato, codigo, operador):
        return self._llamar("POST", "/v1/productos", {
            "nombre": nombre, "formato": formato, "codigo": codigo, "operador": operador})

    def cambiar_producto(self, nombre, operador, formato=None, codigo=None):
        cuerpo = {"operador": operador}
        if formato:
            cuerpo["formato"] = formato
        if codigo:
            cuerpo["codigo"] = codigo
        ruta = "/v1/productos/" + urllib.parse.quote(nombre, safe="")
        return self._llamar("PUT", ruta, cuerpo)

    def eliminar_producto(self, nombre, operador):
        ruta = "/v1/productos/" + urllib.parse.quote(nombre, safe="")
        return self._llamar("DELETE", ruta, params={"operador": operador})

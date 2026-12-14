# -*- coding: utf-8 -*-
"""Validador web de etiquetas. Solo habla con la API; nunca abre la base."""

import hashlib
import hmac
import io
import os
import threading
import time
from datetime import datetime, timedelta

from flask import Flask, jsonify, redirect, render_template, request, send_file, session

from .api import ClienteApi, ErrorApi
from .reporte import xlsx

VISTAS = {
    "pendientes": {"validacion": "pendiente", "estado": "impresa"},
    "validadas": {"validacion": "validada", "estado": "impresa"},
    "rechazadas": {"validacion": "rechazada", "estado": "impresa"},
    "anuladas": {"estado": "anulada"},
}
REPORTES = {
    "completo": {},
    "pendientes": {"validacion": "pendiente", "estado": "impresa"},
    "validados": {"validacion": "validada"},
    "rechazados": {"validacion": "rechazada"},
    "anuladas": {"estado": "anulada"},
}
LIMITE_LISTA = 2000
LIMITE_REPORTE = 5000
PIN_MIN = 6
INTENTOS_MAX = 5
BLOQUEO_SEG = 300
SESION_HORAS = 8
LIBRES = ("entrar", "salud", "static")


def crear_app(api, validadores, pin, secreto):
    if len(pin) < PIN_MIN:
        raise ValueError("El PIN debe tener al menos {} caracteres".format(PIN_MIN))
    app = Flask(__name__)
    app.secret_key = hashlib.sha256(("balgres-sesion:" + secreto).encode("utf-8")).digest()
    app.permanent_session_lifetime = timedelta(hours=SESION_HORAS)
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    fallos = {}
    candado = threading.Lock()

    def _error_api(e):
        codigo = e.codigo if 400 <= e.codigo < 600 else 502
        return jsonify({"error": e.texto}), codigo

    app.register_error_handler(ErrorApi, _error_api)

    @app.before_request
    def exigir_pin():
        if request.endpoint in LIBRES or session.get("ok"):
            return None
        if request.path.startswith(("/api/", "/reporte/", "/etiqueta/")):
            return jsonify({"error": "Sesion vencida. Ingrese el PIN."}), 401
        return redirect("/entrar")

    @app.route("/entrar", methods=["GET", "POST"])
    def entrar():
        if request.method == "GET":
            return render_template("entrar.html", error="")
        ip = request.remote_addr or "?"
        ahora = time.time()
        ok = hmac.compare_digest(request.form.get("pin", "").encode("utf-8"),
                                 pin.encode("utf-8"))
        with candado:
            n, hasta = fallos.get(ip, (0, 0))
            if hasta > ahora:
                return render_template("entrar.html",
                                       error="Demasiados intentos. Espere 5 minutos."), 429
            if ok:
                fallos.pop(ip, None)
            else:
                n += 1
                fallos[ip] = (0, ahora + BLOQUEO_SEG) if n >= INTENTOS_MAX else (n, 0)
        if not ok:
            return render_template("entrar.html", error="PIN incorrecto"), 401
        session.clear()
        session.permanent = True
        session["ok"] = True
        return redirect("/")

    @app.get("/salir")
    def salir():
        session.clear()
        return redirect("/entrar")

    @app.get("/salud")
    def salud():
        api.etiquetas(limite=1)
        return jsonify({"ok": True})

    def _filtros_comunes():
        return {k: request.args.get(k, "").strip() for k in ("producto", "desde", "hasta")}

    @app.get("/")
    def index():
        return render_template("index.html", validadores=validadores)

    @app.get("/api/etiquetas")
    def etiquetas():
        vista = request.args.get("vista", "pendientes")
        if vista not in VISTAS:
            return jsonify({"error": "vista invalida"}), 400
        filtros = _filtros_comunes()
        filtros.update(VISTAS[vista], limite=LIMITE_LISTA)
        return jsonify(api.etiquetas(**filtros))

    def _accion(resultado):
        d = request.get_json(silent=True) or {}
        validador = str(d.get("validador", ""))
        if validador not in validadores:
            return jsonify({"error": "Seleccione un validador"}), 400
        try:
            numeros = [int(n) for n in d.get("numeros") or []]
        except (TypeError, ValueError):
            return jsonify({"error": "numeros invalidos"}), 400
        if not numeros:
            return jsonify({"error": "No hay etiquetas seleccionadas"}), 400
        motivo = str(d.get("motivo", "")).strip()
        if resultado == "rechazada" and not motivo:
            return jsonify({"error": "Escriba el motivo del rechazo"}), 400
        return jsonify(api.validar(numeros, resultado, validador, motivo))

    @app.post("/api/validar")
    def validar():
        return _accion("validada")

    @app.post("/api/rechazar")
    def rechazar():
        return _accion("rechazada")

    @app.post("/api/reabrir")
    def reabrir():
        return _accion("pendiente")

    @app.get("/etiqueta/<int:numero>/pdf")
    def pdf(numero):
        return send_file(io.BytesIO(api.pdf(numero)), mimetype="application/pdf",
                         download_name="{:06d}.pdf".format(numero), as_attachment=False)

    @app.get("/reporte/<tipo>")
    def reporte(tipo):
        if tipo not in REPORTES:
            return jsonify({"error": "reporte invalido"}), 404
        filtros = _filtros_comunes()
        filtros.update(REPORTES[tipo])
        filtros["limite"] = LIMITE_REPORTE
        datos = xlsx(api.etiquetas(**filtros), tipo.capitalize())
        nombre = "reporte_{}_{}.xlsx".format(tipo, datetime.now().strftime("%Y%m%d_%H%M"))
        return send_file(io.BytesIO(datos), as_attachment=True, download_name=nombre,
                         mimetype="application/vnd.openxmlformats-officedocument"
                                  ".spreadsheetml.sheet")

    @app.get("/productos")
    def pagina_productos():
        return render_template("productos.html", validadores=validadores)

    @app.get("/api/productos")
    def productos():
        m = api.maestros()
        return jsonify({"version": m["version"], "productos": m["productos"],
                        "formatos": m["formatos"]})

    @app.get("/api/productos/cambios")
    def cambios_productos():
        return jsonify(api.cambios_maestros(50))

    def _producto(accion):
        d = request.get_json(silent=True) or {}
        operador = str(d.get("validador", ""))
        if operador not in validadores:
            return jsonify({"error": "Seleccione quien opera"}), 400
        nombre = str(d.get("nombre", "")).strip()
        if not nombre:
            return jsonify({"error": "Falta el nombre del producto"}), 400
        formato = str(d.get("formato", "")).strip()
        codigo = str(d.get("codigo", "")).strip()
        if accion == "agregar":
            return jsonify(api.agregar_producto(nombre, formato, codigo, operador))
        if accion == "cambiar":
            return jsonify(api.cambiar_producto(nombre, operador, formato or None,
                                                codigo or None))
        return jsonify(api.eliminar_producto(nombre, operador))

    @app.post("/api/productos/agregar")
    def producto_agregar():
        return _producto("agregar")

    @app.post("/api/productos/cambiar")
    def producto_cambiar():
        return _producto("cambiar")

    @app.post("/api/productos/eliminar")
    def producto_eliminar():
        return _producto("eliminar")

    return app


def desde_entorno():
    token = os.environ.get("BALGRES_TOKEN", "")
    if not token:
        raise SystemExit("Falta la variable de entorno BALGRES_TOKEN")
    pin = os.environ.get("BALGRES_PIN", "")
    if len(pin) < PIN_MIN:
        raise SystemExit("BALGRES_PIN falta o tiene menos de {} caracteres".format(PIN_MIN))
    api = ClienteApi(os.environ.get("BALGRES_API_URL", "http://127.0.0.1:8089"), token)
    validadores = [v.strip() for v in
                   os.environ.get("BALGRES_VALIDADORES", "01,02,03,04").split(",") if v.strip()]
    return crear_app(api, validadores, pin, token)

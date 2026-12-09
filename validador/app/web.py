# -*- coding: utf-8 -*-
"""Validador web de etiquetas. Solo habla con la API; nunca abre la base."""

import io
import os
from datetime import datetime

from flask import Flask, jsonify, render_template, request, send_file

from .api import ClienteApi, ErrorApi
from .reporte import xlsx

VISTAS = {"pendientes": "pendiente", "validadas": "validada", "rechazadas": "rechazada"}
REPORTES = {
    "completo": {},
    "pendientes": {"validacion": "pendiente", "estado": "impresa"},
    "validados": {"validacion": "validada"},
    "rechazados": {"validacion": "rechazada"},
    "anuladas": {"estado": "anulada"},
}
LIMITE_LISTA = 2000
LIMITE_REPORTE = 5000


def crear_app(api, validadores):
    app = Flask(__name__)

    def _error_api(e):
        codigo = e.codigo if 400 <= e.codigo < 600 else 502
        return jsonify({"error": e.texto}), codigo

    app.register_error_handler(ErrorApi, _error_api)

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
        filtros.update(validacion=VISTAS[vista], estado="impresa", limite=LIMITE_LISTA)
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

    return app


def desde_entorno():
    if not os.environ.get("BALGRES_TOKEN"):
        raise SystemExit("Falta la variable de entorno BALGRES_TOKEN")
    api = ClienteApi(os.environ.get("BALGRES_API_URL", "http://127.0.0.1:8089"),
                     os.environ["BALGRES_TOKEN"])
    validadores = [v.strip() for v in
                   os.environ.get("BALGRES_VALIDADORES", "01,02,03,04").split(",") if v.strip()]
    return crear_app(api, validadores)

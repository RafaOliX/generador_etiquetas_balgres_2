# -*- coding: utf-8 -*-
"""Arranque de produccion: python run.py (NSSM en el 47, puerto 8081)."""

import os

from waitress import serve

from app.web import desde_entorno

if __name__ == "__main__":
    serve(desde_entorno(), host=os.environ.get("BALGRES_HOST", "0.0.0.0"),
          port=int(os.environ.get("BALGRES_PUERTO", "8081")), threads=4)

# -*- coding: utf-8 -*-
"""API del servidor. Contrato: compartido/contrato_api.md."""

import hmac
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from .db import Base, leer_maestros, leer_meta

VERSION_API = "1"
FORMATO_FECHA = "%Y-%m-%d %H:%M:%S"
PDF_MAX = 5 * 1024 * 1024
TRANSICIONES = {"generada": ("impresa", "anulada")}


class ErrorApi(Exception):
    def __init__(self, codigo, texto):
        self.codigo = codigo
        self.texto = texto


class PedidoBloque(BaseModel):
    estacion: str = Field(min_length=1, max_length=64)
    cantidad: int = Field(ge=1, le=1000)
    solicitud_id: str = Field(pattern=r"^[0-9a-f]{32}$")


class Etiqueta(BaseModel):
    uid: str = Field(min_length=1, max_length=64)
    numero: int = Field(ge=1)
    estado: str = Field(pattern=r"^(generada|impresa|anulada)$")
    producto: str = Field(max_length=100)
    formato: str = Field(max_length=20)
    empaque: str = Field(max_length=20)
    calidad: str = Field(max_length=5)
    tono: int
    calibre: str = Field(max_length=5)
    num_cajas: int
    seleccionadora: str = Field(max_length=5)
    turno: str = Field(max_length=5)
    codigo_producto: str = Field(default="", max_length=40)
    fecha_local: str = Field(pattern=r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
    estacion: str = Field(min_length=1, max_length=64)


def crear_app(ruta_db, dir_pdf, token, zona):
    if not token:
        raise ValueError("Falta el token")
    tz = ZoneInfo(zona)
    db = Base(ruta_db)
    app = FastAPI(title="Balgres API", docs_url=None, redoc_url=None, openapi_url=None)

    def ahora():
        return datetime.now(tz).strftime(FORMATO_FECHA)

    def verificar(x_token: str = Header(default="")):
        if not hmac.compare_digest(x_token.encode("utf-8"), token.encode("utf-8")):
            raise ErrorApi(401, "token invalido")

    @app.exception_handler(ErrorApi)
    async def _error_api(request, exc):
        return JSONResponse({"error": exc.texto}, status_code=exc.codigo)

    @app.exception_handler(RequestValidationError)
    async def _error_datos(request, exc):
        partes = ["{}: {}".format(".".join(str(x) for x in e["loc"][1:]), e["msg"])
                  for e in exc.errors()]
        return JSONResponse({"error": "datos invalidos: " + "; ".join(partes)},
                            status_code=400)

    @app.exception_handler(StarletteHTTPException)
    async def _error_http(request, exc):
        return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)

    @app.get("/v1/estado", dependencies=[Depends(verificar)])
    def estado():
        with db.tx() as c:
            version = int(leer_meta(c, "maestros_version", 0))
        return {"hora_servidor": ahora(), "version_api": VERSION_API,
                "maestros_version": version}

    @app.get("/v1/maestros", dependencies=[Depends(verificar)])
    def maestros():
        with db.tx() as c:
            return leer_maestros(c)

    @app.post("/v1/bloques", dependencies=[Depends(verificar)])
    def pedir_bloque(p: PedidoBloque):
        with db.tx() as c:
            f = c.execute("SELECT * FROM bloques WHERE solicitud_id = ?",
                          (p.solicitud_id,)).fetchone()
            if f is None:
                ultimo = c.execute("SELECT MAX(hasta) FROM bloques").fetchone()[0]
                desde = int(leer_meta(c, "primer_numero", 1)) if ultimo is None else ultimo + 1
                hasta = desde + p.cantidad - 1
                c.execute("INSERT INTO bloques (solicitud_id, estacion, desde, hasta, creado) "
                          "VALUES (?, ?, ?, ?, ?)",
                          (p.solicitud_id, p.estacion, desde, hasta, ahora()))
                return {"desde": desde, "hasta": hasta, "solicitud_id": p.solicitud_id}
            if f["estacion"] != p.estacion:
                raise ErrorApi(409, "solicitud_id usado por otra estacion")
            return {"desde": f["desde"], "hasta": f["hasta"], "solicitud_id": p.solicitud_id}

    @app.post("/v1/etiquetas", dependencies=[Depends(verificar)])
    def registrar_etiqueta(e: Etiqueta):
        with db.tx() as c:
            actual = c.execute("SELECT numero, estado FROM etiquetas WHERE uid = ?",
                               (e.uid,)).fetchone()
            if actual is not None:
                if actual["numero"] != e.numero:
                    raise ErrorApi(409, "el uid ya tiene otro numero")
                if actual["estado"] != e.estado:
                    if e.estado not in TRANSICIONES.get(actual["estado"], ()):
                        raise ErrorApi(409, "transicion no permitida: {} -> {}".format(
                            actual["estado"], e.estado))
                    c.execute("UPDATE etiquetas SET estado = ? WHERE uid = ?",
                              (e.estado, e.uid))
            else:
                if c.execute("SELECT 1 FROM etiquetas WHERE numero = ?",
                             (e.numero,)).fetchone():
                    raise ErrorApi(409, "el numero ya pertenece a otro uid")
                if not c.execute("SELECT 1 FROM bloques WHERE estacion = ? "
                                 "AND ? BETWEEN desde AND hasta",
                                 (e.estacion, e.numero)).fetchone():
                    raise ErrorApi(409, "el numero no pertenece a un bloque de esta estacion")
                datos = e.model_dump()
                datos["recibido"] = ahora()
                c.execute(
                    "INSERT INTO etiquetas (uid, numero, estado, producto, formato, empaque, "
                    "calidad, tono, calibre, num_cajas, seleccionadora, turno, "
                    "codigo_producto, fecha_local, estacion, recibido) VALUES "
                    "(:uid, :numero, :estado, :producto, :formato, :empaque, :calidad, "
                    ":tono, :calibre, :num_cajas, :seleccionadora, :turno, "
                    ":codigo_producto, :fecha_local, :estacion, :recibido)", datos)
        return {"uid": e.uid, "numero": e.numero, "estado": e.estado}

    @app.put("/v1/etiquetas/{uid}/pdf", dependencies=[Depends(verificar)])
    async def subir_pdf(uid: str, request: Request):
        tipo = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if tipo != "application/pdf":
            raise ErrorApi(400, "Content-Type debe ser application/pdf")
        cuerpo = await request.body()
        if len(cuerpo) > PDF_MAX:
            raise ErrorApi(400, "el PDF supera 5 MB")
        if not cuerpo.startswith(b"%PDF"):
            raise ErrorApi(400, "el cuerpo no es un PDF")
        with db.tx() as c:
            f = c.execute("SELECT numero, fecha_local FROM etiquetas WHERE uid = ?",
                          (uid,)).fetchone()
        if f is None:
            raise ErrorApi(404, "la etiqueta no existe; enviela primero con POST /v1/etiquetas")
        carpeta = os.path.join(dir_pdf, f["fecha_local"][0:4], f["fecha_local"][5:7])
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, "{:06d}.pdf".format(f["numero"]))
        tmp = ruta + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(cuerpo)
        os.replace(tmp, ruta)
        with db.tx() as c:
            c.execute("UPDATE etiquetas SET pdf_path = ? WHERE uid = ?", (ruta, uid))
        return {"uid": uid, "bytes": len(cuerpo)}

    return app


def desde_entorno():
    """Para uvicorn: uvicorn app.main:desde_entorno --factory"""
    faltan = [v for v in ("BALGRES_TOKEN", "BALGRES_ZONA") if not os.environ.get(v)]
    if faltan:
        raise SystemExit("Faltan variables de entorno: " + ", ".join(faltan))
    datos = os.environ.get("BALGRES_DATA", "data")
    return crear_app(os.path.join(datos, "servidor.db"), os.path.join(datos, "pdf"),
                     os.environ["BALGRES_TOKEN"], os.environ["BALGRES_ZONA"])

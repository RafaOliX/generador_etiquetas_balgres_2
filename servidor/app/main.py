# -*- coding: utf-8 -*-
"""API del servidor. Contrato: compartido/contrato_api.md."""

import hmac
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import productos as catalogo
from .db import Base, leer_maestros, leer_meta

VERSION_API = "1"
FORMATO_FECHA = "%Y-%m-%d %H:%M:%S"
PDF_MAX = 5 * 1024 * 1024
TRANSICIONES = {"generada": ("impresa", "anulada")}
ESTADOS = ("generada", "impresa", "anulada")
VALIDACIONES = ("pendiente", "validada", "rechazada")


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


class PedidoValidacion(BaseModel):
    numeros: list[int] = Field(min_length=1, max_length=500)
    resultado: str = Field(pattern=r"^(validada|rechazada|pendiente)$")
    validador: str = Field(min_length=1, max_length=20)
    motivo: str = Field(default="", max_length=300)


class PedidoProducto(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    formato: str = Field(min_length=1, max_length=20)
    codigo: str = Field(min_length=1, max_length=40)
    operador: str = Field(min_length=1, max_length=20)


class CambioProducto(BaseModel):
    formato: str | None = Field(default=None, max_length=20)
    codigo: str | None = Field(default=None, max_length=40)
    operador: str = Field(min_length=1, max_length=20)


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

    def _producto(fn, *args):
        try:
            return fn(db, *args)
        except catalogo.ErrorProducto as e:
            raise ErrorApi(e.codigo, str(e))

    @app.post("/v1/productos", dependencies=[Depends(verificar)])
    def crear_producto(p: PedidoProducto):
        v = _producto(catalogo.agregar, p.nombre, p.formato, p.codigo, p.operador, ahora())
        return {"nombre": p.nombre.strip().upper(), "maestros_version": v}

    @app.put("/v1/productos/{nombre}", dependencies=[Depends(verificar)])
    def cambiar_producto(nombre: str, p: CambioProducto):
        v = _producto(catalogo.cambiar, nombre, p.formato, p.codigo, p.operador, ahora())
        return {"nombre": nombre.strip().upper(), "maestros_version": v}

    @app.delete("/v1/productos/{nombre}", dependencies=[Depends(verificar)])
    def eliminar_producto(nombre: str, operador: str = Query(min_length=1, max_length=20)):
        v = _producto(catalogo.eliminar, nombre, operador, ahora())
        return {"nombre": nombre.strip().upper(), "maestros_version": v}

    @app.get("/v1/maestros/cambios", dependencies=[Depends(verificar)])
    def cambios_maestros(limite: int = Query(50, ge=1, le=500)):
        return catalogo.listar_cambios(db, limite)

    def _metros(empaques, empaque, cajas):
        d = empaques.get(empaque)
        if not d or d[2] <= 0 or cajas is None:
            return None
        paletas, sueltas = divmod(cajas, d[2])
        return round(paletas * d[1] + sueltas * d[0], 2)

    @app.get("/v1/etiquetas", dependencies=[Depends(verificar)])
    def listar_etiquetas(validacion: str = "", estado: str = "", producto: str = "",
                         desde: str = "", hasta: str = "",
                         limite: int = Query(500, ge=1, le=5000)):
        if validacion and validacion not in VALIDACIONES:
            raise ErrorApi(400, "validacion invalida")
        if estado and estado not in ESTADOS:
            raise ErrorApi(400, "estado invalido")
        for f in (desde, hasta):
            if f and not re.match(r"^\d{4}-\d{2}-\d{2}$", f):
                raise ErrorApi(400, "fecha invalida, use AAAA-MM-DD")
        donde, args = [], []
        if validacion:
            donde.append("validacion = ?")
            args.append(validacion)
        if estado:
            donde.append("estado = ?")
            args.append(estado)
        if producto:
            donde.append("producto LIKE ?")
            args.append("%" + producto + "%")
        if desde:
            donde.append("substr(fecha_local, 1, 10) >= ?")
            args.append(desde)
        if hasta:
            donde.append("substr(fecha_local, 1, 10) <= ?")
            args.append(hasta)
        sql = "SELECT * FROM etiquetas"
        if donde:
            sql += " WHERE " + " AND ".join(donde)
        sql += " ORDER BY numero DESC LIMIT ?"
        with db.tx() as c:
            empaques = {f["codigo"]: (f["mtx_caja"], f["metros_x_pal"], f["cajas_por_paleta"])
                        for f in c.execute("SELECT * FROM empaques")}
            filas = c.execute(sql, args + [limite]).fetchall()
        return [{
            "numero": f["numero"], "uid": f["uid"], "estado": f["estado"],
            "fecha": f["fecha_local"], "producto": f["producto"], "formato": f["formato"],
            "empaque": f["empaque"], "num_cajas": f["num_cajas"],
            "metros_totales": _metros(empaques, f["empaque"], f["num_cajas"]),
            "calidad": f["calidad"], "tono": f["tono"], "calibre": f["calibre"],
            "seleccionadora": f["seleccionadora"], "turno": f["turno"],
            "estacion": f["estacion"], "validacion": f["validacion"],
            "validado_por": f["validado_por"], "fecha_validacion": f["fecha_validacion"],
            "motivo_rechazo": f["motivo_rechazo"], "tiene_pdf": f["pdf_path"] is not None,
        } for f in filas]

    @app.get("/v1/etiquetas/{numero}/pdf", dependencies=[Depends(verificar)])
    def descargar_pdf(numero: int):
        with db.tx() as c:
            f = c.execute("SELECT fecha_local FROM etiquetas WHERE numero = ?",
                          (numero,)).fetchone()
        if f is None:
            raise ErrorApi(404, "la etiqueta no existe")
        ruta = os.path.join(dir_pdf, f["fecha_local"][0:4], f["fecha_local"][5:7],
                            "{:06d}.pdf".format(numero))
        if not os.path.exists(ruta):
            raise ErrorApi(404, "la etiqueta no tiene PDF")
        return FileResponse(ruta, media_type="application/pdf")

    @app.post("/v1/validaciones", dependencies=[Depends(verificar)])
    def registrar_validacion(p: PedidoValidacion):
        if p.resultado == "rechazada" and not p.motivo.strip():
            raise ErrorApi(400, "el rechazo requiere motivo")
        numeros = sorted(set(p.numeros))
        marcas = ",".join("?" * len(numeros))
        with db.tx() as c:
            filas = {f["numero"]: f for f in c.execute(
                "SELECT numero, estado, validacion FROM etiquetas WHERE numero IN ("
                + marcas + ")", numeros)}
            faltan = [n for n in numeros if n not in filas]
            if faltan:
                raise ErrorApi(409, "no existen: {}".format(faltan[:10]))
            cambiar = []
            for n in numeros:
                f = filas[n]
                if f["estado"] != "impresa":
                    raise ErrorApi(409, "la etiqueta {} no esta impresa".format(n))
                if f["validacion"] == p.resultado:
                    continue
                if (f["validacion"] == "pendiente") == (p.resultado == "pendiente"):
                    raise ErrorApi(409, "la etiqueta {} esta {}; reabrala antes de {}".format(
                        n, f["validacion"], p.resultado))
                cambiar.append(n)
            if p.resultado == "pendiente":
                c.executemany(
                    "UPDATE etiquetas SET validacion = 'pendiente', validado_por = NULL, "
                    "fecha_validacion = NULL, motivo_rechazo = NULL WHERE numero = ?",
                    [(n,) for n in cambiar])
            else:
                momento = ahora()
                motivo = p.motivo.strip() if p.resultado == "rechazada" else None
                c.executemany(
                    "UPDATE etiquetas SET validacion = ?, validado_por = ?, "
                    "fecha_validacion = ?, motivo_rechazo = ? WHERE numero = ?",
                    [(p.resultado, p.validador, momento, motivo, n) for n in cambiar])
        return {"actualizadas": len(cambiar), "sin_cambio": len(numeros) - len(cambiar)}

    return app


def desde_entorno():
    """Para uvicorn: uvicorn app.main:desde_entorno --factory"""
    faltan = [v for v in ("BALGRES_TOKEN", "BALGRES_ZONA") if not os.environ.get(v)]
    if faltan:
        raise SystemExit("Faltan variables de entorno: " + ", ".join(faltan))
    datos = os.environ.get("BALGRES_DATA", "data")
    return crear_app(os.path.join(datos, "servidor.db"), os.path.join(datos, "pdf"),
                     os.environ["BALGRES_TOKEN"], os.environ["BALGRES_ZONA"])

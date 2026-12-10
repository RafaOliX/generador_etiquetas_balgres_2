# Contrato de API: Balgres v2

Base: `http://192.0.0.47:8089`

## Reglas generales

- Cabecera `X-Token: <token>` en todas las llamadas. Sin token o incorrecto: `401`.
- Cuerpo JSON en UTF-8. Fechas `AAAA-MM-DD HH:MM:SS` en hora local de la planta, sin zona.
- Todas las escrituras son idempotentes: repetir una llamada da el mismo resultado.
- Errores: `400` datos invalidos, `401` token, `404` no existe, `409` conflicto, `500`/`503` fallo del servidor. Cuerpo: `{"error": "texto"}`.
- El cliente usa timeout de 3 s. La impresion nunca espera a la red.

## GET /v1/estado

`200` `{"hora_servidor": "2026-12-05 14:03:11", "version_api": "1", "maestros_version": 3}`

`maestros_version` es un entero que sube con cada cambio en los maestros. El cliente lo compara con el que tiene y solo descarga `/v1/maestros` si es distinto.

## POST /v1/bloques

Reserva un bloque de numeros consecutivos para una estacion.

Cuerpo: `{"estacion": "PC-ETIQUETAS-01", "cantidad": 500, "solicitud_id": "<32 hex>"}`

`200` `{"desde": 7640, "hasta": 8139, "solicitud_id": "<32 hex>"}`

- Repetir el mismo `solicitud_id` devuelve el mismo bloque.
- `cantidad` entre 1 y 1000.
- Un numero se entrega una sola vez y nunca se reasigna.

## POST /v1/etiquetas

Registra o actualiza una etiqueta. La clave es `uid`.

Cuerpo:

```json
{
  "uid": "3f9c...",
  "numero": 7640,
  "estado": "impresa",
  "producto": "ACACIA",
  "formato": "48X48",
  "empaque": "BA",
  "calidad": "A",
  "tono": 25,
  "calibre": "C",
  "num_cajas": 10,
  "seleccionadora": "15",
  "turno": "1",
  "codigo_producto": "E670101B29",
  "fecha_local": "2026-12-05 14:02:58",
  "estacion": "PC-ETIQUETAS-01"
}
```

`estado`: `generada` | `impresa` | `anulada`.

`200` `{"uid": "3f9c...", "numero": 7640, "estado": "impresa"}`

`409` cuando:
- el `numero` ya pertenece a otro `uid`, o
- el `uid` ya tiene otro `numero`, o
- el `numero` no pertenece a un bloque entregado a esa `estacion`, o
- la transicion no esta permitida.

Transiciones: `generada -> impresa` o `generada -> anulada`. Reenviar el mismo estado da `200`.

Una etiqueta `anulada` se envia igual. Su numero queda consumido y no aparece como hueco.

## PUT /v1/etiquetas/{uid}/pdf

Cuerpo: bytes del PDF con `Content-Type: application/pdf`. Maximo 5 MB.

`200` `{"uid": "3f9c...", "bytes": 48213}`

`404` si el `uid` no existe. Enviar primero con `POST /v1/etiquetas`.

Volver a subir el mismo `uid` sobrescribe el PDF.

## GET /v1/maestros

`200` `{"version": 3, "productos": [{"nombre": "ACACIA", "formato": "48X48", "codigo": "E672351B29"}], "empaques": [{"codigo": "BA", "mtx_caja": 2.3, "metros_x_pal": 110.4, "cajas_por_paleta": 48}], "formatos": ["36X36", "36X48", "36X72", "48X48"], "calidades": ["A", "B", "C", "D"], "calibres": ["A", "B", "C"]}`

- `version` es la misma que `maestros_version` de `/v1/estado`.
- `formato` del producto es el formato por defecto; el operario puede cambiarlo al generar.
- El cliente descarta la respuesta y conserva sus maestros si hay productos sin nombre o sin codigo, formatos inexistentes, nombres o codigos repetidos, o listas vacias.
- El cliente la descarga al arrancar y despues solo cuando el operario lleva 120 s sin actividad.

## Supuestos a confirmar

1. `hora_servidor` esta en la hora de la planta (no en UTC).
2. Las etiquetas `anulada` se envian al servidor para que su numero figure como usado.

## GET /v1/etiquetas

Lista etiquetas, la mas nueva primero. Filtros opcionales por query: `validacion` (`pendiente|validada|rechazada`), `estado` (`generada|impresa|anulada`), `producto` (contiene), `desde` y `hasta` (`AAAA-MM-DD`, por `fecha_local`), `limite` (1 a 5000, 500 por defecto). `400` si un filtro es invalido.

`200` lista de objetos con: `numero`, `uid`, `estado`, `fecha`, `producto`, `formato`, `empaque`, `num_cajas`, `metros_totales` (calculado con los empaques actuales), `calidad`, `tono`, `calibre`, `seleccionadora`, `turno`, `estacion`, `validacion`, `validado_por`, `fecha_validacion`, `motivo_rechazo`, `tiene_pdf`.

## GET /v1/etiquetas/{numero}/pdf

`200` con `application/pdf`. `404` si la etiqueta o su PDF no existen.

## POST /v1/validaciones

Cuerpo: `{"numeros": [7640, 7641], "resultado": "validada", "validador": "01", "motivo": ""}`

`resultado`: `validada` | `rechazada` (exige `motivo`) | `pendiente` (reabre). Maximo 500 numeros.

`200` `{"actualizadas": 2, "sin_cambio": 0}`. Si una etiqueta ya tiene ese resultado, no cambia (`sin_cambio`).

`409` y no se cambia ninguna cuando: algun numero no existe, alguna etiqueta no esta `impresa`, o el cambio no es permitido. Permitido: `pendiente -> validada|rechazada` y `validada|rechazada -> pendiente`.

## Productos (maestros)

Los usa la pantalla Productos del validador. Cada cambio sube `maestros_version` y queda en el historial, en la misma transaccion. `operador` identifica a quien hizo el cambio (maximo 20 caracteres). Nombre y codigo se guardan en mayusculas.

## POST /v1/productos

Cuerpo: `{"nombre": "MONT GRIS", "formato": "48X48", "codigo": "E675110B29", "operador": "01"}`

`200` `{"nombre": "MONT GRIS", "maestros_version": 4}`

`400` formato inexistente o codigo con caracteres fuera de A-Z, 0-9 y guion. `409` el producto ya existe o el codigo ya lo usa otro.

## PUT /v1/productos/{nombre}

Cuerpo: `{"formato": "36X48", "codigo": "E670001B29", "operador": "01"}`. `formato` y `codigo` son opcionales, pero debe venir al menos uno.

`200` `{"nombre": "...", "maestros_version": 5}`. Si no cambia nada, la version no sube. `404` no existe. `400` y `409` como arriba.

## DELETE /v1/productos/{nombre}?operador=01

`200` `{"nombre": "...", "maestros_version": 6}`. `404` no existe. `409` si es el ultimo producto. Las etiquetas ya generadas se conservan.

## GET /v1/maestros/cambios

Query `limite` (1 a 500, 50 por defecto). `200` lista, la mas nueva primero, de `{momento, quien, accion, producto, antes, despues}`. `accion`: `agregar` | `cambiar` | `eliminar`.

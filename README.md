# Generador de etiquetas Balgres v2

Sistema de etiquetas de paletas. Una PC con Windows XP genera e imprime las etiquetas sin
depender de la red. Un servidor central (192.0.0.47) asigna bloques de numeros, recibe los
registros y los PDF, y un validador web permite validar o rechazar cada etiqueta.

Principio: una etiqueta nunca depende de la red. La red solo sincroniza despues.

## Estructura

    cliente/       app Tkinter para Windows XP (Python 3.4.4)
    servidor/      API FastAPI + SQLite (Python 3.14, servicio BalgresApi, puerto 8089)
    validador/     web Flask + waitress (Python 3.14, servicio BalgresValidador, puerto 8081)
    compartido/    contrato de la API (fuente de verdad)
    herramientas/  diagnostico, respaldos, maestros, utilidades de prueba
    docs/          CONTEXTO.md (decisiones y estado), OPERACION.md (manual del servidor)

## Flujo

    PC XP ---HTTP 8089 (X-Token)---> BalgresApi (servidor.db + pdf\)
    Navegador --HTTP 8081--> BalgresValidador --HTTP 127.0.0.1:8089--> BalgresApi
    02:00 BalgresRespaldo -> C:\Balgres\respaldo ; 02:30 BalgresRespaldoExterno -> 192.0.0.11

1. GENERAR en la PC: numero del bloque local -> Word llena la plantilla -> PDF -> SumatraPDF imprime.
2. Un hilo envia el registro y el PDF a la API. Sin red, la PC sigue imprimiendo y acumula pendientes.
3. El validador web lista las etiquetas impresas pendientes y las valida o rechaza (validadores 01-04).

Si falla Word o la impresora despues de tomar el numero, el numero queda `anulada` y se
genera una etiqueta nueva. No existe reimpresion.

## Pruebas (WSL)

    cd cliente   && python3 -m unittest discover -s tests -t .
    cd servidor  && .venv/bin/python -m unittest discover -s tests -t .
    cd validador && .venv/bin/python -m unittest discover -s tests -t .
    python3 herramientas/verificar_plantilla.py cliente/plantilla_etiqueta.docx
    python3 herramientas/probar_interfaz.py [--sin-red] [--falla] [--reloj-mal]

Cliente compatible con Python 3.4 (sin f-strings, anotaciones de tipo, subprocess.run, typing
ni dataclasses). Word e impresion solo se prueban en Windows con Word instalado.

## Documentacion

- docs/CONTEXTO.md: decisiones, estado, lecciones y pendientes.
- docs/OPERACION.md: manual de operacion del servidor 47 (diagnostico, fallas, comandos).
- servidor/DESPLIEGUE.md: instalacion desde cero (API, validador, respaldos).
- compartido/contrato_api.md: contrato de la API.

## Convenciones de commit

Conventional Commits: `feat`, `fix`, `docs`, `test`, `chore`, `refactor`, con alcance opcional.

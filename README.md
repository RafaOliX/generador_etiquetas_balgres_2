# Generador de etiquetas Balgres v2

Sistema de etiquetas de paletas para una PC con Windows XP. Cliente en Tkinter que
llena una plantilla Word, genera el PDF e imprime; servidor central que asigna bloques
de numeros de secuencia y recibe los registros.

Principio: una etiqueta nunca depende de la red. La red solo sincroniza despues.

## Estructura

    cliente/       app Tkinter para Windows XP (Python 3.4.4)
    servidor/      API y base de datos (Python 3.12, Docker)
    compartido/    contrato de la API
    herramientas/  utilidades de desarrollo y migracion
    docs/          contexto y decisiones (ver docs/CONTEXTO.md)

## Cliente

Requisitos en la PC XP: Python 3.4.4 (solo para compilar), pywin32, Microsoft Word 2007,
SumatraPDF.exe, y las fuentes de codigo de barras instaladas.

Compatibilidad 3.4: sin f-strings, sin anotaciones de tipo, sin `subprocess.run`.

Configuracion: copiar `cliente/config.ini.ejemplo` a `cliente/config.ini` y ajustar URL
del servidor, token y estacion. Dejar `impresora =` vacio usa la predeterminada de Windows.

Flujo al presionar GENERAR:

1. Se toma el siguiente numero del bloque local (transaccion atomica).
2. Word llena la plantilla y exporta el PDF.
3. Se imprime con SumatraPDF.
4. Se marca `impresa` y un hilo en segundo plano envia el registro y el PDF al servidor.

Si falla Word o la impresora despues de tomar el numero, el numero queda `anulada` y se
genera una etiqueta nueva. No existe reimpresion.

## Pruebas

    cd cliente
    python3 -m unittest discover -s tests -t .

Verificar que la plantilla tiene los controles requeridos:

    python3 herramientas/verificar_plantilla.py cliente/plantilla_etiqueta.docx

Para probar sin servidor, cargar un bloque de numeros de desarrollo:

    python3 herramientas/sembrar_bloque.py 900001 900050 cliente/data/cliente.db

Word e impresion solo se prueban en Windows con Word instalado.

## Estado

Hecho: configuracion, reglas de negocio, almacen local, generacion de PDF, impresion y
servicio. Pendiente: cliente de API y sincronizador, interfaz, servidor, build y prueba
en XP. Detalle y decisiones en `docs/CONTEXTO.md`.

## Convenciones de commit

Conventional Commits: `feat`, `fix`, `docs`, `test`, `chore`, `refactor`, con alcance
opcional (`feat(cliente): ...`).

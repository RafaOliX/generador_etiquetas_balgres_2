# Contexto del proyecto: Generador de etiquetas Balgres v2

## Objetivo
Rehacer el sistema que genera etiquetas de paletas en una PC con Windows XP,
eliminando duplicados de secuencia, saltos de numeracion y etiquetas que se
imprimen pero no aparecen en el servidor. Debe funcionar aunque la WiFi falle.

## Estilo de trabajo que exige el usuario
- Respuestas concisas y profesionales, sin introduccion ni conclusion, sin divagar.
- No asumir: preguntar cuando falte un dato.
- Codigo entregado en bloques `cat > archivo <<'EOF'` listos para pegar en WSL.
- Todo el cliente debe ser compatible con Python 3.4.4 (sin f-strings, sin
  anotaciones de tipo, sin subprocess.run, sin typing, sin dataclasses).
- Entorno de desarrollo: WSL, repo en ~/projects/work/generador_etiquetas_balgres_2
- Repo viejo (solo referencia): ~/projects/work/Generador_Etiquetas_Balgres
  (git@github.com:RafaOliX/Generador_Etiquetas_Balgres.git)

## Entorno de produccion
- PC de etiquetas: Windows XP (equipo de ~2002), WiFi con dongle USB (inestable),
  impresora Canon por USB (a veces vuelve una HP LaserJet P1102w). Misma PC controla
  una paletizadora/PLC: el programa debe consumir poco y no bloquear la interfaz.
- Microsoft Word 2007 (plantilla .docx con content controls, se exporta a PDF).
- SumatraPDF para imprimir en silencio (reusar el .exe actual que ya funciona en XP).
- Una sola PC genera etiquetas. Operarios de ~70 anos: interfaz minima, sin decisiones.
- Servidor actual: 192.0.0.3 (Windows Server 2012), recurso compartido
  \\192.0.0.3\Sistemas\SeleccionEtiquetas con produccion_balgres.db (SQLite).
- Servidor nuevo: 192.0.0.47 (Windows Server 2025), Docker Engine (contenedores
  Windows, imagen python:3.12-windowsservercore-ltsc2025). Ya corre el validador web.
- PUERTO PENDIENTE: el usuario menciono 8080 y 8089. Confirmar cual es el del
  validador y cual usara la API nueva. La URL vive en config.ini.
- Validador web (aparte, ya existe): hoy lee la base SQLite directo del servidor 3 y
  la bloquea. En el diseno nuevo consume la API; nunca abre la base.

## Problemas del sistema viejo (diagnostico)
Cada PC tenia su secuencia local y sincronizaba copiando archivos SQLite por WiFi.
Datos reales de produccion_balgres.db (secuencia 7639 al momento del analisis):
- 4313 filas, 4306 secuencias distintas: 7 duplicadas (3201, 3973, 4491, 5854, 5917,
  5919, 7403). 755 huecos = 1290 numeros faltantes (ej. salto 7627 -> 7638).
- Sin indice unico sobre numero_secuencia. Campo `sincronizado` inutil (3898 en 0).
- 61 registros con fecha 2011 (reloj de la PC mal).
- Dos versiones en produccion segun pdf_path: D:\SeleccionEtiquetas3.3 y 4.1; el repo
  viejo no coincide con lo que corre en la PC.
- Estados: 3628 VALIDADO, 676 RECHAZADO, 9 PENDIENTE.
- Volumen: promedio 29 etiquetas/dia, maximo 65/dia, maximo 12/hora.
- Maestros: 84 productos, 4 empaques (BA, WZ, CX, GO), 4 formatos, 4 calidades, 3 calibres.
Bugs del codigo viejo: botones muertos (agregar/eliminar formato no existen en
database.py; config_red.json nunca se lee; checkbox de sincronizacion sin efecto),
"Sincronizar ahora" pisaba la base del servidor, "Reiniciar secuencia" solo tocaba la
local, pdf_corrector calculaba otro codigo de barras que el generador.

## Decisiones tomadas
- Se queda Python 3.4.4 + Tkinter + pywin32 + Word 2007 en el cliente (ultimo Python
  que corre en XP). Compilado con PyInstaller (probar en VM con XP desde el inicio).
- Servidor: Python 3.12 + FastAPI + SQLite (un solo escritor: el servicio) en Docker.
  El validador web consume endpoints de lectura de la API.
- Numeros por BLOQUES asignados por el servidor (por defecto 500, se pide otro cuando
  quedan menos de 150). Cubre un fin de semana sin red. La etiqueta NUNCA depende de la
  red para generarse ni imprimirse; la red solo sincroniza despues.
- Los numeros sin usar de un bloque se liberan a un pool comun solo cuando la PC los
  reporta; nunca se reasignan automaticamente (huecos por perdida se marcan a mano).
- NO hay reimpresion. Si falla Word o la impresora tras tomar el numero, ese numero
  queda `anulada` y se genera una etiqueta nueva.
- Estados: generada -> impresa, con anulada como salida. Pendiente de enviar = flags
  locales (enviada, pdf_enviado).
- Sin login. La estacion queda registrada en cada registro.
- Sin Excel automatico; los reportes se exportan desde el servidor cuando se pidan.
- No migrar historico: solo continuar la secuencia (ultimo numero + 1, verificado el
  dia del corte con produccion detenida).
- Plantilla Word actual se mantiene. Controles por titulo: <campo>_1 y <campo>_2 para
  secuencia, producto, formato, empaque, calidad, tono, calibre, num_cajas, fecha,
  codigo (obligatorios) y seleccionadora, turno, empaletador, supervisor, observaciones.
- Codigo de barras: *codigo_producto + empaque + calidad + tono(2 digitos)* (sin calibre).
- Calidad B y C: tono fijo 50 y calibre "-". Calidad A y D: tono multiplo de 5 entre 5
  y 100 y calibre obligatorio. Cajas 1 a 500. Seleccionadora 15 o 16. Turno 1 o 2.
- Impresora: la predeterminada de Windows (`impresora =` vacio en config.ini).
- PDF guardado como {numero:06d}.pdf; el servidor los guarda para el validador web.
- La fecha de la etiqueta sale de la PC; el cliente comparara su hora con la del
  servidor y avisara si difiere (pendiente de implementar).

## Borrador del contrato de API (no implementado, sujeto a confirmacion)
Cabecera X-Token en todas las llamadas. Todas idempotentes.
- GET  /v1/estado        -> {hora_servidor, version_api}
- GET  /v1/maestros      -> {version, productos, empaques, formatos, calidades, calibres}
- POST /v1/bloques       {estacion, cantidad, solicitud_id} -> {desde, hasta}
                         (mismo solicitud_id devuelve el mismo bloque)
- POST /v1/etiquetas     {uid, numero, estado, datos..., fecha_local, estacion}
                         -> 200; 409 si el numero pertenece a otro uid
- PUT  /v1/etiquetas/{uid}/pdf   (application/pdf)
Base del servidor: indice UNIQUE en numero, tabla de bloques, estados. Script de
migracion: leer maestros de la base vieja, fijar secuencia en 7639+1 (o el valor real
al momento del corte).

## Estado actual del repositorio
Hecho (19 pruebas pasan en Python moderno; Word e impresion NO probados, requieren XP):
- cliente/balgres_cliente/config.py     config.ini junto al ejecutable
- cliente/balgres_cliente/dominio.py    reglas, metraje, codigo de barras, titulos de plantilla
- cliente/balgres_cliente/almacen.py    SQLite local: numeros, cola de etiquetas, maestros
- cliente/balgres_cliente/word.py       DispatchEx, llena controles, SaveAs PDF (17)
- cliente/balgres_cliente/impresion.py  SumatraPDF -print-to-default / -print-to
- cliente/balgres_cliente/servicio.py   numero -> registro -> PDF -> imprimir -> estado
- herramientas/verificar_plantilla.py   falla si faltan, sobran o se repiten titulos
- herramientas/sembrar_bloque.py        solo desarrollo
- Plantilla: seleccionadora_1 (unica), turno_1/_2, resto de campos en _1 y _2.
  Sin empaletador, supervisor ni observaciones.

Pendiente, en este orden:
1. api.py (cliente HTTP, timeout 3 s) y compartido/contrato_api.md.
2. sincronizador.py (hilo liviano, reintentos, bloques, subida de PDF).
3. Interfaz Tkinter (CONECTADO / SIN CONEXION / pendientes: N, GENERAR, aviso de anulada).
4. Servidor FastAPI + Dockerfile (contenedor Windows) + script de migracion.
5. Build PyInstaller y prueba en VM con Windows XP.
6. Corte en produccion con la PC detenida; archivar el repo viejo.

## Riesgos abiertos
- Word por etiqueta puede ser lento en una PC de 2002: medir; si hace falta, Word
  residente con recuperacion automatica.
- Sumatra confirma envio a la cola, no que la impresora haya impreso.
- Si la PC pierde su base local con numeros sin reportar, quedan huecos.
- Verificar pywin32/PyInstaller con Python 3.4 en XP antes de seguir con la interfaz.

## Decisiones (sesion de maestros)
- Reloj mal (desfase > 300 s): el cliente AVISA, no bloquea. Los operarios reportan a Sistemas para corregir la hora a mano. resumen()["reloj_mal"].
- Maestros: base local (meta "maestros") con prioridad sobre maestros_default.py. /v1/estado trae maestros_version; se descargan al arrancar y luego solo con 120 s de inactividad. Maestros invalidos se descartan.
- Productos con codigo provisional: "-" (E000000X00, ejemplo), TUY CAICO, TUY DARK, YARE DARK, MURETTO NERO, MURETTO GRIGIO, VERONA ARENA, TUY BIANCO (E00000001 a E00000007). Sistemas aun no define el codigo real. PRUEBA se mantiene.
- Formato: se autocompleta segun el producto pero el operario puede cambiarlo.
- Interfaz: tras imprimir, el formulario conserva los valores. Disenada para 800x600 y adaptable (grid con pesos), fuentes grandes.
- Correccion de interfaz: formato, empaque y calibre son listas desplegables (los maestros pueden crecer). Calidad se queda en botones. Seleccionadora y turno NO estan en el formulario: se preguntan en cada GENERAR (primero seleccionadora, luego turno). Cancelar la pregunta no consume numero.
- Calibre: el operario lo escribe (una letra A-Z, se pasa a mayuscula). Si es nuevo, se guarda en la base local (meta "calibres_locales") al imprimir con exito y se suma a los calibres del servidor. Pendiente en el servidor: agregar a la tabla de calibres los que lleguen en etiquetas y subir maestros_version.
- Indicador de red: ya no hay etiqueta CONECTADO / SIN CONEXION. La barra superior solo muestra "Siguiente: N"; el estado va en texto gris pequeno abajo a la derecha ("sync ok/--, pend, nums").

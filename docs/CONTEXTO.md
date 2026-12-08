# Contexto del proyecto: Generador de etiquetas Balgres v2

## Objetivo
Rehacer el sistema que genera etiquetas de paletas en una PC con Windows XP,
eliminando duplicados de secuencia, saltos de numeracion y etiquetas que se
imprimen pero no aparecen en el servidor. Debe funcionar aunque la WiFi falle.

## Estilo de trabajo que exige el usuario
- Respuestas concisas y profesionales, sin introduccion ni conclusion, sin divagar.
- No asumir: preguntar cuando falte un dato.
- Codigo en bloques `cat > archivo <<'EOF'` listos para pegar en WSL, y decir que probar.
- Parches sobre archivos existentes: verificar con assert/grep antes de reemplazar. El
  usuario pega la salida de la terminal para confirmar.
- Todo el cliente debe ser compatible con Python 3.4.4 (sin f-strings, sin
  anotaciones de tipo, sin subprocess.run, sin typing, sin dataclasses).
- Entorno de desarrollo: WSL (zsh), repo en ~/projects/work/generador_etiquetas_balgres_2
  Repo viejo (solo referencia): ~/projects/work/Generador_Etiquetas_Balgres
  Repo nuevo: github.com/RafaOliX/generador_etiquetas_balgres_2
- Commits: Conventional Commits.

## Entorno de produccion
- PC de etiquetas: Windows XP (equipo de ~2002, Pentium, RAM posiblemente 4 GB: sin
  confirmar), WiFi con dongle USB (inestable), impresora Canon por USB (a veces una
  HP LaserJet P1102w). Misma PC controla una paletizadora/PLC: el programa debe consumir
  poco y no bloquear la interfaz. Pantalla pequena (800x600).
- Microsoft Word 2007 (plantilla .docx con content controls, se exporta a PDF).
- SumatraPDF para imprimir en silencio (el .exe actual ya funciona en XP).
- Una sola PC genera etiquetas. Operarios de ~70 anos: interfaz minima, sin decisiones.
- Servidor viejo: 192.0.0.3 (Windows Server 2012), recurso compartido con
  produccion_balgres.db (SQLite). Solo referencia.
- Servidor nuevo: 192.0.0.47 (Windows Server 2025), Docker Engine (contenedores
  Windows, imagen python:3.12-windowsservercore-ltsc2025). Se puede instalar ahi.
  Puerto de la API: 8089 (libre). El validador web usa 8080.
- Validador web (aparte, ya existe): hoy lee la base SQLite del servidor 3 y la bloquea.
  En el diseno nuevo consumira la API; nunca abre la base.
- En la red hay un proxy Squid (balgppxy): el cliente ignora cualquier proxy.

## Problemas del sistema viejo (diagnostico)
Cada PC tenia su secuencia local y sincronizaba copiando archivos SQLite por WiFi.
Datos de produccion_balgres.db (secuencia 7639 al momento del analisis): 4313 filas,
7 secuencias duplicadas, 1290 numeros faltantes, sin indice unico, 61 registros con
fecha 2011 (reloj de la PC mal). Volumen: promedio 29 etiquetas/dia, maximo 65/dia,
maximo 12/hora. Maestros: 84 productos, 4 empaques (BA, WZ, CX, GO), 4 formatos,
4 calidades, 3 calibres. Bugs viejos: botones muertos, "Sincronizar ahora" pisaba la
base del servidor, "Reiniciar secuencia" solo tocaba la local.

## Decisiones tomadas
### Arquitectura
- Cliente: Python 3.4.4 + Tkinter + pywin32 + Word 2007, compilado con PyInstaller.
- Servidor: Python 3.12 + FastAPI + SQLite (un solo escritor) en Docker.
- Numeros por BLOQUES asignados por el servidor (500; se pide otro cuando quedan menos
  de 150). La etiqueta NUNCA depende de la red; la red solo sincroniza despues.
- Los numeros no usados nunca se reasignan automaticamente (huecos se marcan a mano).
- NO hay reimpresion. Si falla Word o la impresora tras tomar el numero, el numero queda
  `anulada` (se envia al servidor y figura como usado) y se genera una etiqueta nueva.
- Estados: generada -> impresa | anulada. Pendiente de enviar = flags locales
  (enviada, pdf_enviado). marcar_enviada(uid, estado) no pisa un cambio de estado.
- Sin login. La estacion queda registrada en cada registro.
- Sin Excel automatico. No se migra historico: solo se continua la secuencia
  (primer_numero se fija con herramientas/sembrar_servidor.py en el corte).
- Contrato de API: compartido/contrato_api.md (fuente de verdad).

### Reglas de negocio
- Codigo de barras: *codigo_producto + empaque + calidad + tono(2 digitos)* (sin calibre).
- Calidad B y C: tono fijo 50 y calibre "-". Calidad A y D: tono multiplo de 5 entre 5 y
  100 y calibre obligatorio. Cajas 1 a 500. Seleccionadora 15 o 16. Turno 1 o 2.
- Plantilla Word: controles por titulo <campo>_1 y <campo>_2 (secuencia, producto,
  formato, empaque, calidad, tono, calibre, num_cajas, fecha, codigo, turno);
  seleccionadora_1 es unica. 23 controles. Sin empaletador, supervisor ni observaciones.
- PDF guardado como {numero:06d}.pdf. Impresora: la predeterminada de Windows.

### Reloj
- Fecha de la etiqueta sale de la PC. Desfase > 300 s respecto al servidor: el cliente
  AVISA (franja roja), no bloquea. Operarios reportan a Sistemas para corregir la hora.
- El servidor da hora_servidor en la zona BALGRES_ZONA (America/Caracas); un contenedor
  Windows usa UTC por defecto y daria falso aviso. Verificado en prueba: desfase 1 s.

### Maestros
- Base local (meta "maestros") tiene prioridad sobre maestros_default.py (respaldo de
  fabrica, migrado de la base vieja: 84 productos).
- /v1/estado trae maestros_version; el cliente descarga /v1/maestros al arrancar y luego
  solo con 120 s de inactividad. Maestros invalidos se descartan. Se aplican en caliente.
- Codigos provisionales (Sistemas aun no define el codigo real): "-" (E000000X00,
  ejemplo), TUY CAICO, TUY DARK, YARE DARK, MURETTO NERO, MURETTO GRIGIO, VERONA ARENA,
  TUY BIANCO (E00000001 a E00000007). PRUEBA se mantiene.
- Formato: se autocompleta segun el producto pero el operario puede cambiarlo.
- Calibre: el operario escribe una letra A-Z (mayuscula automatica). Si es nueva, se
  guarda en la base local (meta "calibres_locales") al imprimir con exito y se suma a la
  lista. El servidor aun no los recibe.

### Interfaz
- Ventana maximizada, adaptable (grid con pesos), fuentes grandes.
- PRODUCTO, FORMATO, EMPAQUE, CALIBRE: listas desplegables. CALIDAD: botones. TONO: - y +
  de 5 en 5. CAJAS: escritas, con - y +. Metraje calculado visible.
- SELECCIONADORA y TURNO se preguntan en cada GENERAR (primero seleccionadora, luego
  turno). Cancelar no consume numero. Tras imprimir el formulario conserva los valores.
- Validacion antes de preguntar; errores en franja roja bajo el boton, sin ventanas modales.
- Word e impresion corren en hilo aparte. La barra superior solo muestra "Siguiente: N";
  el estado de red va en texto gris pequeno abajo ("sync ok/--  pend  nums").
- Cierre de emergencia Ctrl+Alt+Shift+F12; la X de la ventana no cierra.

### Servidor
- servidor/app (FastAPI + SQLite). Variables de entorno obligatorias: BALGRES_TOKEN,
  BALGRES_ZONA; BALGRES_DATA (carpeta de servidor.db y pdf/). Arranque:
  uvicorn app.main:desde_entorno --factory --port 8089
- 409 si el numero no pertenece a un bloque entregado a esa estacion. No cambiar
  estacion.id en config.ini despues de recibir bloques.
- Maestros del servidor se siembran con herramientas/sembrar_servidor.py desde
  maestros_default.py (tambien fija el primer numero, solo antes del primer bloque).
- PDF en {BALGRES_DATA}/pdf/AAAA/MM/{numero:06d}.pdf.
- Despliegue actual: NATIVO en el 47 (ver servidor/DESPLIEGUE.md). El Dockerfile NO se ha probado.

## Estado actual del repositorio
Hecho y probado en WSL (cliente 79 pruebas, servidor 29 pruebas; integracion real
cliente-servidor con herramientas/probar_servidor.py: bloque, etiqueta, PDF valido):
- cliente/balgres_cliente: config, dominio, almacen, errores, logs, word, impresion,
  servicio, api, sincronizador, maestros, maestros_default, formulario, interfaz.
- cliente/main.py (punto de entrada), cliente/config.ini.ejemplo, plantilla y Sumatra.
- servidor/app (db.py, main.py), servidor/tests, Dockerfile, DESPLIEGUE.md.
- herramientas: verificar_plantilla, sembrar_bloque, sembrar_servidor, probar_interfaz,
  probar_servidor (solo desarrollo).
NO probado (requiere XP/Windows): Word, impresion, interfaz en XP, PyInstaller, Docker.

Como probar:
    cd cliente && python3 -m unittest discover -s tests -t .
    cd servidor && .venv/bin/python -m unittest discover -s tests -t .
    python3 herramientas/probar_interfaz.py [--sin-red] [--falla] [--reloj-mal]
    python3 herramientas/verificar_plantilla.py cliente/plantilla_etiqueta.docx

## Pendiente, en este orden
1. Desplegar el servidor en 192.0.0.47 con Docker (ver servidor/DESPLIEGUE.md). Dato
   abierto: si el servidor tiene salida a internet para bajar la imagen base y pip.
   Generar token largo; probar con curl desde otra PC; luego poner url y token en el
   config.ini del cliente.
2. Decidir el boton "NO SALIO LA ETIQUETA": Sumatra devuelve 0 al encolar, no al imprimir.
   Propuesta: boton visible solo tras imprimir; pasa el ultimo numero a anulada, vacia la
   cola con win32print y deja generar otra. Requiere permitir impresa -> anulada en el
   contrato. Dato abierto: si la impresora de esa PC imprime otros documentos.
3. Build PyInstaller y prueba en VM con Windows XP (pywin32 con Python 3.4, fuentes de
   codigo de barras CODE3X / IDAutomation Code39, rendimiento de Word en la PC real).
4. Servidor: endpoints de lectura para el validador web, calibres nuevos de los
   operarios, reporte de huecos, edicion de maestros.
5. Sistemas define los codigos reales de los productos provisionales.
6. Corte en produccion con la PC detenida (fijar primer_numero = ultimo + 1); archivar
   el repo viejo.

## Riesgos abiertos
- Word por etiqueta puede ser lento en una PC de 2002: medir; si hace falta, Word
  residente con recuperacion automatica.
- Sumatra confirma envio a la cola, no que la impresora haya impreso.
- Si la PC pierde su base local con numeros sin reportar, quedan huecos.
- Pywin32/PyInstaller con Python 3.4 en XP sin verificar.
- La zona horaria de la PC XP debe coincidir con BALGRES_ZONA o saldra el aviso de reloj.
- Plantilla de produccion en la PC XP: comparar md5 con cliente/plantilla_etiqueta.docx
  (certutil -hashfile ruta MD5 en XP; md5sum en WSL).
- RAM y CPU de la PC XP sin confirmar.

## Despliegue en 192.0.0.47 (2026-12-07)
- Nativo, sin Docker: Python 3.14 en servidor\.venv, servicio NSSM BalgresApi (inicio
  automatico), puerto 8089, firewall solo 192.0.0.0/24. Responde /v1/estado.
- Datos en C:\Balgres\datos. Token en C:\Balgres\secretos\servidor.env (fuera del repo;
  se roto una vez porque se pego en un chat).
- Validador viejo intacto: 8080 (BalgresWeb) con nginx en 80.
- Docker sin resolver: Docker Desktop ya no esta; el motor 29.10.1 quedo registrado pero
  docker.exe da "Acceso denegado". Se retoma despues como tarea aparte.
- primer_numero = 8000 (margen sobre ~7639). Solo se puede cambiar antes del primer
  bloque. Reconfirmar el maximo del sistema viejo en el corte.
- El punto 1 de "Pendiente" queda reemplazado por: respaldo de servidor.db, prueba de
  integracion en instancia aparte, probar desde otra PC y poner url y token en config.ini.
- NO ejecutar herramientas/probar_servidor.py contra el 8089 de produccion.

## Operacion del servidor (2026-12-07)
- Manual para terceros: docs/OPERACION.md (diagnostico, fallas, productos, respaldo, token, mudanza).
- Herramientas: diagnostico_servidor.ps1, respaldar_servidor.py, estado_servidor.py,
  maestros_servidor.py (alta/cambio/baja de productos sin reemplazar; sube maestros_version).
- sembrar_servidor.py se niega si ya hay maestros (solo --forzar). No usarlo en produccion.
- Respaldo: tarea BalgresRespaldo 02:00 a C:\Balgres\respaldo (14 copias, mismo disco C:).
- Integracion real probada en instancia aparte (puerto 8090, C:\Balgres\prueba): OK.
- Pendiente: nombre DNS para el servidor, copia de respaldo en otro equipo, validador nuevo
  (necesita app.py viejo sin el net use), cambiar la clave de Administrador.

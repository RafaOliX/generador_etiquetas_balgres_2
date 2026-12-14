# Contexto del proyecto: Generador de etiquetas Balgres v2
Actualizado: 2026-12-08

## Objetivo
Rehacer el sistema que genera etiquetas de paletas en una PC con Windows XP, eliminando
duplicados de secuencia, saltos de numeracion y etiquetas que se imprimen pero no aparecen
en el servidor. Debe funcionar aunque la WiFi falle. Reemplazar el validador web viejo, que
abria la base SQLite del servidor 3 por un recurso compartido.

## Estilo de trabajo que exige el usuario
- Respuestas concisas y profesionales, sin introduccion ni conclusion.
- No asumir: preguntar cuando falte un dato.
- Codigo en bloques `cat > archivo <<'EOF'` listos para pegar en WSL; decir que probar y que salida esperar.
- Parches verificados con assert/grep. El usuario pega la salida de la terminal para confirmar.
- Bloques separados por equipo (WSL, 47, 11, 31, PC 69); no avanzar sin la salida del anterior.
- Repo: ~/projects/work/generador_etiquetas_balgres_2 (github.com/RafaOliX/generador_etiquetas_balgres_2).
  Repo viejo (solo referencia): ~/projects/work/Generador_Etiquetas_Balgres.

## Equipos
| Equipo | Rol |
|---|---|
| PC de etiquetas | Windows XP (~2002), WiFi por dongle USB (inestable), Canon USB (a veces HP LaserJet P1102w), Word 2007, SumatraPDF, pantalla 800x600. Controla tambien la paletizadora/PLC: el programa debe consumir poco. WORKGROUP. RAM/CPU sin confirmar |
| 192.0.0.47 (BALGRES-SVRODOO) | Windows Server 2025, WORKGROUP. BalgresApi (8089), BalgresValidador (8081), respaldos. Tambien BalgresWeb (validador viejo, 8080), BalgresDocs, nginx (80) y VMs de Odoo: NO tocar |
| 192.0.0.11 | Servidor de archivos del dominio. Recurso oculto ETIQUETAS_SELECCION$ = E:\Datos Informatica\ETIQUETAS_SELECCION (respaldo externo) |
| 192.0.0.31 (SRVBALG) | Controlador de dominio BALGRES.CORP, NetBIOS BALGCORP |
| 192.0.0.3 | Servidor viejo (Windows Server 2012) con produccion_balgres.db. Solo historico |
| PC 69 (BALG-I5-7TH-RO) | Desarrollo: Windows 11 + WSL2 (zsh), Word 365 |
| VM XP (por montar) | Compilacion y prueba del cliente |

Red: proxy Squid (balgppxy). Cliente y validador ignoran el proxy (red local).

## Problemas del sistema viejo
Cada PC tenia su secuencia local y sincronizaba copiando SQLite por WiFi. En produccion_balgres.db
(secuencia 7639): 4313 filas, 7 secuencias duplicadas, 1290 numeros faltantes, sin indice unico,
61 registros con fecha 2011 (reloj mal). Volumen: 29 etiquetas/dia promedio, 65/dia max, 12/hora max.
Bugs: botones muertos, "Sincronizar ahora" pisaba la base del servidor, "Reiniciar secuencia" solo
tocaba la local. El validador viejo (Flask, 8080) abria la base por \\192.0.0.3 con net use y una
clave de Administrador escrita en el codigo.

## Arquitectura
    PC XP ---HTTP 8089 (X-Token)---> BalgresApi (FastAPI + SQLite, unico escritor de servidor.db)
    Navegador --HTTP 8081--> BalgresValidador (Flask + waitress) --HTTP 127.0.0.1:8089--> BalgresApi
    02:00 BalgresRespaldo (backup SQLite + PDF) -> C:\Balgres\respaldo (14 copias)
    02:30 BalgresRespaldoExterno (robocopy, cuenta balgres_tarea) -> \\192.0.0.11\ETIQUETAS_SELECCION$\respaldo_47

## Decisiones
### General
- Cliente: Python 3.4.4 + Tkinter + pywin32 + Word 2007, compilado con PyInstaller.
- Servidor: Python 3.14 + FastAPI + SQLite, nativo con NSSM. Docker en pausa.
- Numeros por BLOQUES del servidor (500; se pide otro con menos de 150). La etiqueta NUNCA depende
  de la red. Los numeros no usados nunca se reasignan (huecos se marcan a mano).
- NO hay reimpresion: si falla Word o la impresora tras tomar el numero, queda `anulada`
  (se envia y figura como usado) y se genera otra.
- Estados: generada -> impresa | anulada. Pendiente de enviar = flags locales (enviada, pdf_enviado).
- Sin login. La estacion queda en cada registro. Sin Excel automatico en el cliente.
- No se migra historico: se continua la secuencia. primer_numero = 8000 (fijado; solo cambia antes del primer bloque).
- compartido/contrato_api.md es la fuente de verdad.

### Reglas de negocio
- Codigo de barras: *codigo_producto + empaque + calidad + tono(2 digitos)* (sin calibre).
- Calidad B y C: tono 50 y calibre "-". A y D: tono multiplo de 5 (5-100) y calibre obligatorio.
  Cajas 1-500. Seleccionadora 15 o 16. Turno 1 o 2.
- Plantilla Word: controles <campo>_1 y <campo>_2 (secuencia, producto, formato, empaque, calidad,
  tono, calibre, num_cajas, fecha, codigo, turno); seleccionadora_1 unica. 23 controles.
- PDF {numero:06d}.pdf. Impresora: la predeterminada de Windows.

### Reloj
- Fecha de la etiqueta = reloj de la PC. Desfase > 300 s con el servidor: franja roja, no bloquea.
- hora_servidor en BALGRES_ZONA (America/Caracas).

### Maestros
- Copia local (meta "maestros") con prioridad sobre maestros_default.py (84 productos de fabrica).
- /v1/estado publica maestros_version; el cliente baja /v1/maestros al arrancar y luego con 120 s
  de inactividad. Maestros invalidos se descartan. Se aplican en caliente.
- Altas/cambios/bajas en el servidor con herramientas/maestros_servidor.py (sube la version).
- Codigos provisionales: "-" (E000000X00), TUY CAICO, TUY DARK, YARE DARK, MURETTO NERO, MURETTO
  GRIGIO, VERONA ARENA, TUY BIANCO (E00000001 a E00000007). PRUEBA se mantiene.
- Formato autocompletado por producto, editable. Calibre: letra A-Z; las nuevas se guardan localmente
  (meta "calibres_locales"); el servidor aun no las recibe.

### Interfaz del cliente
- Ventana maximizada, fuentes grandes. Listas: producto, formato, empaque, calibre. Calidad: botones.
  Tono: - y + de 5 en 5. Cajas: escritas con - y +. Metraje visible.
- Seleccionadora y turno se preguntan en cada GENERAR; cancelar no consume numero.
- Validacion antes de preguntar; errores en franja roja. Word e impresion en hilo aparte.
- Barra superior: "Siguiente: N". Estado de red en gris pequeno ("sync ok/--  pend  nums").
- Cierre de emergencia Ctrl+Alt+Shift+F12; la X no cierra.

### Servidor (API)
- servidor/app (db.py, main.py). Variables: BALGRES_TOKEN, BALGRES_ZONA, BALGRES_DATA.
- 409 si el numero no pertenece a un bloque de esa estacion: no cambiar estacion.id en la PC.
- PDF en {BALGRES_DATA}/pdf/AAAA/MM/{numero:06d}.pdf.
- Validacion: columnas validacion (pendiente|validada|rechazada), validado_por, fecha_validacion,
  motivo_rechazo; migracion automatica al arrancar. Solo etiquetas `impresa` se validan.
  Transiciones pendiente -> validada|rechazada y vuelta a pendiente. Rechazo exige motivo. Atomico.

### Validador
- validador/ (Flask + waitress), servicio BalgresValidador 8081, DependOnService BalgresApi.
  Variables: BALGRES_TOKEN, BALGRES_API_URL, BALGRES_PUERTO, BALGRES_VALIDADORES (defecto 01,02,03,04).
- Solo habla con la API; el token queda en el servidor. Sin CDN. Sin login (como el viejo);
  acceso limitado por firewall a 192.0.0.0/24.
- Conserva: pendientes, filtro, validadores 01-04, validar, rechazar con motivo, abrir PDF, reportes
  Excel. Agrega: filtros por fecha, vistas validadas/rechazadas, reabrir, reporte de anuladas.
- Reportes: maximo 5000 filas por descarga. Historico anterior al corte: validador viejo (8080).
- PIN general (BALGRES_PIN, minimo 6): sesion de 8 h, bloqueo de 5 min tras 5 fallos por IP. Sin cifrado (HTTP).
  /salud sin PIN para el diagnostico. El selector 01-04 sigue siendo por confianza.
- Pantalla Productos (/productos): alta, cambio y baja con el mismo PIN. API POST/PUT/DELETE /v1/productos,
  GET /v1/maestros/cambios (historial en la tabla cambios_maestros). Empaques, formatos y calidades siguen sin herramienta.

### Respaldo
- Local: respaldar_servidor.py (API backup de SQLite + integrity_check), 14 copias + PDF nuevos.
- Externo: copiar_respaldo_externo.ps1 (robocopy /E /XO, sin /MIR) como cuenta local balgres_tarea
  (grupo S-1-5-32-559 para inicio por lotes) con credencial BALGCORP\svc_respaldo_etiq guardada con
  cmdkey en su perfil. En el 11: recurso oculto ETIQUETAS_SELECCION$ (share Change, NTFS M).

## Estado actual (2026-12-08)
Probado:
- WSL: cliente 79 pruebas, servidor 40, validador 12. Integracion real cliente-servidor
  (probar_servidor.py contra instancia local 8090) y validador en navegador contra esa instancia.
- 47: BalgresApi y BalgresValidador en Running, endpoints de validacion activos, migracion aplicada,
  base integra, 0 etiquetas, 0 bloques, maestros v1. Validador visible desde la PC 69 en http://192.0.0.47:8081.
- Respaldo local y externo con LastTaskResult 0; copias presentes en el 11.
Prueba A (PC 69, Python 3.12 portable): word.py con Word 365 genera el PDF, 23 controles, ~6 s por etiqueta (8.7 s la primera).
Build (2026-12-09, Windows Sandbox): Python 3.4.4 x86 + pip==19.1.1 + pypiwin32==219 (pywin32 221 no esta en PyPI)
+ pyinstaller==3.2.1 + pefile==2017.11.5. cliente/balgres.spec, modo carpeta, console=True. El .exe abre, llega a Word
y al paso de imprimir. Sin VM XP: el primer arranque fue en produccion. Bloque 8000-8499 recibido; la 8000 quedo
anulada por falta de SumatraPDF.exe.
NO probado: impresion real con Sumatra e impresora, Word 2007 y fuentes Code39 en XP, tiempo por etiqueta en XP,
las 79 pruebas bajo Python 3.4 (no se pego la salida), presencia de pythoncom34.dll y pywintypes34.dll en dist.

## Lecciones de la instalacion
- Un servicio ejecuta el codigo que cargo al arrancar: tras un git pull que toque servidor/ o
  validador/ hay que reiniciar. Orden obligatorio: stop BalgresValidador, restart BalgresApi,
  start BalgresValidador ("nssm restart BalgresApi" falla si el validador corre).
- cmdkey guarda credenciales por usuario: guardarlas con runas como la cuenta que ejecuta la tarea.
- Una tarea con usuario local necesita el derecho de inicio por lotes (error 2147943785):
  grupo "Usuarios del registro de rendimiento" (S-1-5-32-559).
- Dominio NetBIOS = BALGCORP (no BALGRES). Cuenta nueva del AD: desmarcar "debe cambiar la contrasena"
  y marcar "nunca expira".
- La raiz del recurso "Datos Informatica" no da acceso a la cuenta de servicio: por eso el recurso oculto propio.
- Consolas del 11 y del 31 deben estar elevadas (sin elevar: Acceso denegado, registro Security ilegible).
- Error 1219 en net use: la sesion ya tiene otra conexion al 11 con otro usuario; probar desde runas.

## Pendiente
1. PC 69: probar word.py e impresion.py reales (Word 365, impresora local) con etiqueta PRUEBA;
   verificar_plantilla.py; medir segundos por etiqueta.
2. VM XP: Python 3.4.4 32 bits, pywin32 compatible con 3.4, PyInstaller 3.4; build del cliente y
   prueba con Word 2007, SumatraPDF y fuentes de codigo de barras.
3. Cambios visuales del validador.
4. DNS en el DC 31: etiquetas.balgres.corp y validador.balgres.corp -> 192.0.0.47.
5. Corte: PC detenida, confirmar maximo del sistema viejo < 8000, config.ini de la PC (url, token,
   estacion.id), nginx: proxy_pass de validador.balgres.corp de 8080 a 8081.
6. Codigos reales de los productos provisionales (Sistemas).
7. Servidor: recibir calibres nuevos de los operarios; reporte de huecos.
8. Seguridad: cambiar la clave de Administrador del 192.0.0.3 (estaba en claro en app.py del
   validador viejo, repo publico en GitHub) y poner ese repo en privado.
9. En pausa: boton "NO SALIO LA ETIQUETA"; Docker (docker.exe da "Acceso denegado" en el 47).

## Riesgos abiertos
- Word por etiqueta puede ser lento en una PC de 2002: medir; si hace falta, Word residente.
- Sumatra confirma envio a la cola, no que la impresora haya impreso.
- Si la PC pierde su base local con numeros sin reportar, quedan huecos.
- pywin32/PyInstaller con Python 3.4 en XP sin verificar.
- La zona horaria de la PC XP debe coincidir con BALGRES_ZONA o saldra el aviso de reloj.
- Plantilla de produccion en la PC XP: comparar md5 con cliente/plantilla_etiqueta.docx.
- Restaurar un respaldo viejo puede hacer que el servidor olvide bloques ya entregados (ver OPERACION.md).

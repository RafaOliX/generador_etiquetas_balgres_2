# Manual de operacion del servidor de etiquetas (192.0.0.47)

Para quien no conoce el proyecto. Todo se hace en PowerShell **como Administrador** en el 47
(escritorio remoto o SSH). Si algo no esta claro, no improvisar: la PC de etiquetas sigue
imprimiendo aunque el servidor este caido y guarda lo pendiente para enviarlo despues.

## 1. Arquitectura

    PC XP (cliente) --HTTP 8089, cabecera X-Token--> BalgresApi --> C:\Balgres\datos\servidor.db, pdf\
    Navegador --HTTP 8081--> BalgresValidador --HTTP 127.0.0.1:8089--> BalgresApi
    02:00 tarea BalgresRespaldo        --> C:\Balgres\respaldo (14 copias de la base + PDF)
    02:30 tarea BalgresRespaldoExterno --> \\192.0.0.11\ETIQUETAS_SELECCION$\respaldo_47

- La API es el unico proceso que abre servidor.db. El validador y la PC solo hablan HTTP.
- El token vive en servidor.env, en la configuracion de los dos servicios y en config.ini de la PC.
  El navegador nunca lo ve.
- BalgresValidador depende de BalgresApi: Windows no deja detener la API con el validador corriendo.
- Cada servicio ejecuta el codigo que cargo al arrancar: despues de un git pull hay que reiniciarlos (seccion 10).

## 2. Que hay y donde esta
| Cosa | Ubicacion / valor |
|---|---|
| Codigo (git) | C:\generador_etiquetas_balgres_2 |
| Python de la API | C:\generador_etiquetas_balgres_2\servidor\.venv\Scripts\python.exe (Python 3.14 de C:\Python314) |
| Python del validador | C:\generador_etiquetas_balgres_2\validador\.venv\Scripts\python.exe |
| NSSM | C:\nssm\nssm-2.24\win64\nssm.exe |
| Servicio API | BalgresApi, puerto 8089, firewall "Balgres API 8089" (solo 192.0.0.0/24) |
| Servicio validador | BalgresValidador, puerto 8081, firewall "Balgres Validador 8081" (solo 192.0.0.0/24) |
| Base | C:\Balgres\datos\servidor.db (SQLite WAL: tambien -wal y -shm) |
| PDF | C:\Balgres\datos\pdf\AAAA\MM\NNNNNN.pdf |
| Logs | C:\Balgres\datos\logs: api.log, api_error.log, validador.log, validador_error.log, respaldo_externo.log |
| Respaldo local | C:\Balgres\respaldo (tarea BalgresRespaldo, 02:00, 14 copias) |
| Respaldo externo | 11: E:\Datos Informatica\ETIQUETAS_SELECCION\respaldo_47 (tarea BalgresRespaldoExterno, 02:30) |
| Secretos | C:\Balgres\secretos\servidor.env (BALGRES_TOKEN) |
| No tocar | BalgresWeb (validador viejo, 8080), BalgresDocs, nginx (80), VMs de Odoo |

Variables de sesion (pegar primero en cada consola nueva):
```powershell
$py   = "C:\generador_etiquetas_balgres_2\servidor\.venv\Scripts\python.exe"
$vpy  = "C:\generador_etiquetas_balgres_2\validador\.venv\Scripts\python.exe"
$nssm = "C:\nssm\nssm-2.24\win64\nssm.exe"
$db   = "C:\Balgres\datos\servidor.db"
cd C:\generador_etiquetas_balgres_2
```

## 3. Revision rapida (hacer esto primero siempre)
```powershell
powershell -ExecutionPolicy Bypass -File herramientas\diagnostico_servidor.ps1
```
Revisa: commit del codigo, ambos servicios, puertos 8089 y 8081, API (/v1/estado y
GET /v1/etiquetas), validador (pagina y lista), integridad de la base, ultimo respaldo local,
resultado de ambas tareas, ultimo respaldo externo, disco y ultimas lineas de error.
Todo [OK] = bien. Sale con codigo 1 si hay alguna [FALLA].

## 4. Si algo falla
| Sintoma | Causa probable | Que hacer |
|---|---|---|
| Servicio detenido | Caida del proceso | `& $nssm start BalgresApi` y luego `& $nssm start BalgresValidador`; si vuelve a caer, ver logs (seccion 5) |
| `nssm restart BalgresApi` dice "dependen otros servicios" | El validador depende de la API | Reinicio ordenado (seccion 5) |
| Validador muestra "Method Not Allowed" o diagnostico da 405 en GET /v1/etiquetas | La API corre codigo anterior al ultimo pull | Reinicio ordenado (seccion 5) |
| Validador muestra "la API no responde" | BalgresApi caida | Ver api_error.log; iniciar la API |
| Validador muestra "token invalido" | Token distinto en BalgresValidador | Seccion 11 |
| PC de etiquetas: "sync --" y pendientes crecen | Red o servidor | La PC sigue imprimiendo. Resolver el servidor; se sincroniza sola |
| PC de etiquetas: error 401 | Token de config.ini distinto | Seccion 11 |
| PC de etiquetas: error 409 | Numero fuera de bloque o estacion distinta | No cambiar `estacion.id` en config.ini. Avisar a Sistemas |
| La base no pasa integrity_check | Base danada | NO reiniciar ni borrar nada. Restaurar (seccion 9.4) |
| Respaldo local con mas de 36 h | Tarea fallando | `Start-ScheduledTask BalgresRespaldo` y ver resultado |
| respaldo_externo.log: "FALLA: sin acceso" | Clave de svc_respaldo_etiq cambiada, vencida o bloqueada; 11 apagado | Seccion 9.3 |
| BalgresRespaldoExterno con resultado 2147943785 | balgres_tarea sin derecho de inicio por lotes | `Add-LocalGroupMember -SID S-1-5-32-559 -Member balgres_tarea` |
| BalgresRespaldoExterno con resultado 267011 | La tarea nunca se ejecuto | Ver eventos del programador (abajo) |
| Disco con poco espacio | Logs o respaldos | Revisar C:\Balgres\datos\logs y C:\Balgres\respaldo |
| Docker | No se usa | No instalar ni tocar |

Eventos del programador de tareas:
```powershell
wevtutil set-log Microsoft-Windows-TaskScheduler/Operational /enabled:true
Get-WinEvent -LogName Microsoft-Windows-TaskScheduler/Operational -MaxEvents 30 |
  Where-Object Message -like "*BalgresRespaldo*" | Format-List TimeCreated, Id, Message
```

## 5. Servicios y logs
```powershell
Get-Service BalgresApi, BalgresValidador

# Reinicio ordenado (SIEMPRE asi cuando se reinicia la API)
& $nssm stop BalgresValidador
& $nssm restart BalgresApi
& $nssm start BalgresValidador

# Solo el validador (no afecta a la API ni a la PC)
& $nssm restart BalgresValidador

# Comprobar que la API de verdad se reinicio: el PID cambia
(Get-CimInstance Win32_Service -Filter "Name='BalgresApi'").ProcessId

Get-Content C:\Balgres\datos\logs\api_error.log -Tail 50
Get-Content C:\Balgres\datos\logs\validador_error.log -Tail 50
netstat -ano | findstr ":8089 :8081"

# Configuracion de los servicios (no muestra el token)
& $nssm get BalgresApi AppParameters
& $nssm get BalgresApi AppDirectory
& $nssm get BalgresValidador AppParameters
& $nssm get BalgresValidador DependOnService
```
uvicorn y waitress escriben su registro en stderr: es normal ver lineas INFO en api_error.log
y validador_error.log. Si el validador no inicia, casi siempre es la API caida o el puerto 8081 ocupado.

## 6. Consultar la API a mano (solo lectura)
| Metodo y ruta | Lo usa | Para que |
|---|---|---|
| GET /v1/estado | PC, diagnostico | Hora del servidor, version de API y de maestros |
| GET /v1/maestros | PC | Productos, empaques, formatos, calidades, calibres |
| POST /v1/bloques | PC | Reservar numeros (idempotente por solicitud_id) |
| POST /v1/etiquetas | PC | Registrar o actualizar estado de una etiqueta |
| PUT /v1/etiquetas/{uid}/pdf | PC | Subir el PDF |
| GET /v1/etiquetas | Validador | Listar con filtros (validacion, estado, producto, desde, hasta, limite) |
| GET /v1/etiquetas/{numero}/pdf | Validador | Descargar el PDF |
| POST /v1/validaciones | Validador | Validar, rechazar o reabrir (atomico, max 500) |

```powershell
$h = @{ "X-Token" = (Select-String -Path C:\Balgres\secretos\servidor.env -Pattern "^BALGRES_TOKEN=").Line.Substring(14) }
Invoke-RestMethod http://127.0.0.1:8089/v1/estado -Headers $h
Invoke-RestMethod "http://127.0.0.1:8089/v1/etiquetas?validacion=pendiente&estado=impresa&limite=20" -Headers $h |
  Format-Table numero, fecha, producto, num_cajas, metros_totales, validacion
Invoke-RestMethod "http://127.0.0.1:8089/v1/etiquetas?estado=anulada&desde=2026-12-01" -Headers $h |
  Format-Table numero, fecha, producto, estacion
(Invoke-RestMethod http://127.0.0.1:8089/v1/maestros -Headers $h).productos | Format-Table nombre, formato, codigo
Invoke-WebRequest http://127.0.0.1:8089/v1/etiquetas/8000/pdf -Headers $h -OutFile $env:TEMP\008000.pdf
Remove-Variable h
& $py herramientas\estado_servidor.py $db
```
No hacer POST ni PUT a mano en produccion. No ejecutar herramientas\probar_servidor.py contra el 8089.

## 7. Productos (agregar, cambiar, eliminar)
Pantalla (recomendado): validador web, enlace **Productos** (http://192.0.0.47:8081/productos). Elegir quien opera (01-04), editar formato o codigo en la fila y GUARDAR, o ELIMINAR (pide confirmacion). Producto nuevo en la franja superior. Debajo queda el historial de cambios (quien, cuando, valor anterior y nuevo). Mismas reglas que la consola y el mismo codigo.

Por consola (alternativa; tambien deja historial, `historial` lo muestra):
```powershell
& $py herramientas\maestros_servidor.py $db listar
& $py herramientas\maestros_servidor.py $db agregar "NOMBRE NUEVO" 48X48 E670000B29
& $py herramientas\maestros_servidor.py $db cambiar "NOMBRE" --formato 36X48
& $py herramientas\maestros_servidor.py $db cambiar "NOMBRE" --codigo E670001B29
& $py herramientas\maestros_servidor.py $db eliminar "NOMBRE"
```
Como llega a la PC:
1. Cada cambio sube `maestros_version` en la base (transaccion atomica).
2. GET /v1/estado publica la version; la PC la compara con la suya en cada ciclo de sincronizacion.
3. Si es distinta, la PC baja GET /v1/maestros cuando el operario lleva 120 s sin tocar la pantalla.
4. La PC valida (sin listas vacias, sin nombres ni codigos repetidos, formatos existentes) y aplica
   en caliente. Si son invalidos, conserva los anteriores.

Reglas: formatos validos 36X36, 36X48, 36X72, 48X48; el codigo solo admite A-Z, 0-9 y guion y no se
repite; un producto eliminado deja de aparecer en la PC pero sus etiquetas se conservan. No hace falta
reiniciar nada. NO usar `sembrar_servidor.py --forzar` en produccion: reemplaza todos los maestros.

## 8. Validador web
Direccion: http://192.0.0.47:8081 (despues del corte: http://validador.balgres.corp).

Acceso: pide un PIN general (BALGRES_PIN en servidor.env, minimo 6 caracteres). La sesion dura 8 horas y hay boton Salir. 5 PIN erroneos desde una IP bloquean 5 minutos (reiniciar BalgresValidador lo libera). El PIN viaja sin cifrar por la LAN. /salud responde sin PIN y la usa el diagnostico. Sin BALGRES_PIN el servicio no arranca.

Cambiar el PIN (lo escribe usted en la consola; no pegarlo en chats):
```powershell
$p = Read-Host "PIN nuevo (minimo 6 caracteres)"
$l = @(Get-Content C:\Balgres\secretos\servidor.env | Where-Object { $_ -notmatch '^BALGRES_PIN=' }) + "BALGRES_PIN=$p"
Set-Content -Encoding ASCII C:\Balgres\secretos\servidor.env $l
$t = (Select-String -Path C:\Balgres\secretos\servidor.env -Pattern "^BALGRES_TOKEN=").Line.Substring(14)
& $nssm set BalgresValidador AppEnvironmentExtra "BALGRES_TOKEN=$t" "BALGRES_API_URL=http://127.0.0.1:8089" "BALGRES_PUERTO=8081" "BALGRES_PIN=$p"
Remove-Variable t, p, l
& $nssm restart BalgresValidador
```

Uso:
1. Elegir el validador (01 a 04). El navegador lo recuerda.
2. Vista "Pendientes": etiquetas impresas sin validar, la mas nueva primero. Filtros por producto y fechas, boton Buscar.
3. Marcar filas (clic en la fila o casilla) y VALIDAR; para RECHAZAR escribir antes el motivo.
4. Vistas "Validadas" y "Rechazadas": REABRIR devuelve las marcadas a pendiente (para corregir un error).
   Vista "Anuladas": solo consulta; normalmente no tienen PDF.
5. ABRIR ETIQUETA (una sola fila marcada) muestra el PDF.
6. Reporte Excel: completo, pendientes, validados, rechazados o anuladas, con los filtros puestos.
   Maximo 5000 filas por descarga: para mas, filtrar por fechas.

Reglas del servidor: solo se validan etiquetas `impresa`; validada o rechazada solo puede volver a
pendiente; el rechazo exige motivo; si una etiqueta del lote no cumple, no cambia ninguna.

Cambiar la lista de validadores (AppEnvironmentExtra reemplaza TODAS las variables, incluir todas):
```powershell
$t = (Select-String -Path C:\Balgres\secretos\servidor.env -Pattern "^BALGRES_TOKEN=").Line.Substring(14)
& $nssm set BalgresValidador AppEnvironmentExtra "BALGRES_TOKEN=$t" "BALGRES_API_URL=http://127.0.0.1:8089" "BALGRES_PUERTO=8081" "BALGRES_PIN=$((Select-String -Path C:\Balgres\secretos\servidor.env -Pattern '^BALGRES_PIN=').Line.Substring(12))" "BALGRES_VALIDADORES=01,02,03,04,05"
Remove-Variable t
& $nssm restart BalgresValidador
```

## 9. Respaldo
### 9.1 Local
Tarea `BalgresRespaldo` a las 02:00: copia consistente de servidor.db (API de backup de SQLite,
segura con el servicio corriendo), verifica integrity_check, conserva 14 copias y copia los PDF nuevos.
```powershell
Get-ScheduledTaskInfo BalgresRespaldo | Select LastRunTime, LastTaskResult   # 0 = bien
Start-ScheduledTask BalgresRespaldo                                          # correr ahora
Get-ChildItem C:\Balgres\respaldo -Filter servidor_*.db | Sort LastWriteTime | Select Name, Length
```

### 9.2 Externo (copia en el 11)
Tarea `BalgresRespaldoExterno` a las 02:30: corre como la cuenta local `balgres_tarea` y ejecuta
herramientas\copiar_respaldo_externo.ps1, que copia C:\Balgres\respaldo a
`\\192.0.0.11\ETIQUETAS_SELECCION$\respaldo_47` con robocopy /E /XO (sin /MIR: si el origen se borra,
el destino se conserva; el destino acumula copias). En el 11 la carpeta real es
`E:\Datos Informatica\ETIQUETAS_SELECCION`, compartida como recurso oculto ETIQUETAS_SELECCION$
(Administradores: Full; BALGCORP\svc_respaldo_etiq: Change; NTFS de la cuenta: M).
La credencial del 11 (BALGCORP\svc_respaldo_etiq, clave sin vencimiento) esta guardada con cmdkey
en el perfil de `balgres_tarea`. Log: C:\Balgres\datos\logs\respaldo_externo.log.
```powershell
Get-ScheduledTaskInfo BalgresRespaldoExterno | Select LastRunTime, LastTaskResult   # 0 = bien
Start-ScheduledTask BalgresRespaldoExterno                                          # correr ahora
Get-Content C:\Balgres\datos\logs\respaldo_externo.log -Tail 5   # debe terminar en "OK: robocopy codigo 0|1"
```
Codigos de robocopy: 0 nada nuevo, 1 copio archivos, 2-7 avisos sin error, 8 o mas error.

### 9.3 Renovar la credencial del 11
Si cambio la clave de svc_respaldo_etiq (o el log dice "FALLA: sin acceso"). Una linea a la vez:
```powershell
runas /user:$env:COMPUTERNAME\balgres_tarea "cmd /k cd /d C:\"
# en la ventana nueva (es la sesion de balgres_tarea):
net use \\192.0.0.11\IPC$ /user:BALGCORP\svc_respaldo_etiq *
net use \\192.0.0.11\IPC$ /delete
cmdkey /delete:192.0.0.11
cmdkey /add:192.0.0.11 /user:BALGCORP\svc_respaldo_etiq /pass
dir "\\192.0.0.11\ETIQUETAS_SELECCION$"
```
| Error | Significa |
|---|---|
| 1326 | Clave o usuario incorrecto. Dominio NetBIOS = BALGCORP. En el AD: sin "debe cambiar la contrasena", "nunca expira", habilitada |
| 1907 / 1331 / 1909 | Debe cambiar la clave / deshabilitada / bloqueada |
| 5 (Acceso denegado) | Permisos del recurso o NTFS en el 11 |
| 1219 | La sesion ya tiene otra conexion al 11 con otro usuario: probar desde la ventana de runas |

cmdkey guarda credenciales por usuario: guardarla SIEMPRE desde la ventana de balgres_tarea.
Si cambia la clave de `balgres_tarea`, volver a registrar la tarea (servidor/DESPLIEGUE.md, seccion 6.3).

### 9.4 Restaurar (solo si la base esta danada o se perdio)
```powershell
& $nssm stop BalgresValidador
& $nssm stop BalgresApi
Copy-Item C:\Balgres\respaldo\servidor_AAAAMMDD_HHMMSS.db C:\Balgres\datos\servidor.db -Force
Remove-Item C:\Balgres\datos\servidor.db-wal, C:\Balgres\datos\servidor.db-shm -ErrorAction SilentlyContinue
& $nssm start BalgresApi
& $nssm start BalgresValidador
& $py herramientas\estado_servidor.py C:\Balgres\datos\servidor.db
```
Si el 47 perdio tambien C:\Balgres\respaldo, la copia esta en el 11 (E:\Datos Informatica\ETIQUETAS_SELECCION\respaldo_47).
CUIDADO: los bloques entregados y las etiquetas recibidas DESPUES de ese respaldo se pierden. Si la
PC ya uso numeros de un bloque que el servidor ya no recuerda, podria haber duplicados. Antes de
reactivar la PC, avisar a Sistemas y comparar el "ultimo numero entregado" de estado_servidor.py
con el "Siguiente: N" de la PC.

## 10. Actualizar el codigo
Desde WSL siempre: probar, git commit, git push; despues, en el 47:
```powershell
Start-ScheduledTask BalgresRespaldo; Start-Sleep 15
Get-ScheduledTaskInfo BalgresRespaldo | Select LastRunTime, LastTaskResult   # 0
git pull
git diff --name-only ORIG_HEAD HEAD                 # que archivos cambiaron
& $py  -m pip install -q -r servidor\requirements.txt
& $vpy -m pip install -q -r validador\requirements.txt
# Si cambio algo en servidor\ o validador\: reinicio ordenado
& $nssm stop BalgresValidador
& $nssm restart BalgresApi
& $nssm start BalgresValidador
powershell -ExecutionPolicy Bypass -File herramientas\diagnostico_servidor.ps1
```
Si solo cambiaron docs\ o herramientas\ no hace falta reiniciar (los scripts se leen en cada ejecucion).

## 11. Rotar el token
```powershell
$b = New-Object byte[] 32
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
$t = -join ($b | ForEach-Object { $_.ToString("x2") })
(Get-Content C:\Balgres\secretos\servidor.env) -replace '^BALGRES_TOKEN=.*', "BALGRES_TOKEN=$t" |
  Set-Content -Encoding ASCII C:\Balgres\secretos\servidor.env
& $nssm set BalgresApi AppEnvironmentExtra "BALGRES_TOKEN=$t" "BALGRES_ZONA=America/Caracas" "BALGRES_DATA=C:\Balgres\datos"
& $nssm set BalgresValidador AppEnvironmentExtra "BALGRES_TOKEN=$t" "BALGRES_API_URL=http://127.0.0.1:8089" "BALGRES_PUERTO=8081" "BALGRES_PIN=$((Select-String -Path C:\Balgres\secretos\servidor.env -Pattern '^BALGRES_PIN=').Line.Substring(12))"
Remove-Variable t, b
& $nssm stop BalgresValidador
& $nssm restart BalgresApi
& $nssm start BalgresValidador
powershell -ExecutionPolicy Bypass -File herramientas\diagnostico_servidor.ps1
```
AppEnvironmentExtra reemplaza todas las variables del servicio: si BalgresValidador tiene
BALGRES_VALIDADORES, agregarla tambien. BALGRES_PIN ya se lee de servidor.env. Luego copiar el token nuevo (abrir servidor.env) al
config.ini de la PC de etiquetas. Mientras la PC tenga el token viejo recibe 401 y acumula
pendientes (no pierde nada). Nunca pegar el token en chats, correos ni en el repositorio.

## 12. Cuentas y credenciales (sin secretos)
| Cuenta / secreto | Donde existe | Para que | Donde se guarda |
|---|---|---|---|
| BALGRES_TOKEN | 47 | Autentica PC y validador ante la API | servidor.env, AppEnvironmentExtra de BalgresApi y BalgresValidador, config.ini de la PC |
| balgres_tarea | Cuenta local del 47 | Ejecuta BalgresRespaldoExterno. Miembro de S-1-5-32-559. Lectura en C:\Balgres\respaldo, modificar en C:\Balgres\datos\logs | Gestor de claves de Sistemas; registrada en la tarea |
| BALGCORP\svc_respaldo_etiq | AD (DC 192.0.0.31) | Escribir en ETIQUETAS_SELECCION$ del 11. Sin vencimiento, solo Usuarios del dominio | Gestor de claves de Sistemas; cmdkey en el perfil de balgres_tarea |
| Administrador local del 47 | 47 | Administracion | Gestor de claves de Sistemas |

## 13. Mudar a otro servidor
1. En el viejo: `& $nssm stop BalgresValidador`, `& $nssm stop BalgresApi`, luego `Start-ScheduledTask BalgresRespaldo`.
2. Copiar al nuevo: el ultimo `servidor_*.db` (como `C:\Balgres\datos\servidor.db`), la carpeta `pdf\` y `servidor.env`.
3. En el nuevo: seguir servidor/DESPLIEGUE.md (API, validador, respaldos, firewall). NO ejecutar `sembrar_servidor.py`.
4. Mantener el MISMO token y el mismo `estacion.id` de la PC.
5. Apuntar la PC al nuevo servidor (url de config.ini, o mejor el nombre DNS) y el nginx del validador.
6. Probar con el diagnostico y generar una etiqueta de PRUEBA.

## 14. Lo que no se debe hacer
- Borrar o editar `servidor.db` a mano con el servicio corriendo.
- Copiar `servidor.db` con copiar/pegar: usar siempre el respaldo (copia consistente).
- Ejecutar `herramientas\probar_servidor.py` contra el 8089: consume un bloque real.
- Cambiar `primer_numero` despues de entregar el primer bloque (no se puede).
- Hacer `nssm restart BalgresApi` sin detener antes el validador.
- Guardar la credencial del 11 desde la cuenta Administrador (cmdkey es por usuario).
- Tocar BalgresWeb, BalgresDocs, nginx ni las VMs de Odoo (nginx solo el dia del corte).

## 15. Cambiar el numero de la secuencia

| Caso | Que usar |
|---|---|
| Produccion: continuar desde un numero MAYOR | 15.1 (no borra nada) |
| Solo hubo pruebas: volver a empezar en un numero | 15.2 (BORRA etiquetas y bloques) |
| Produccion: volver a un numero menor | No se puede: habria duplicados |

Antes, en los dos casos: cerrar el programa en TODAS las PC y hacer respaldo
(`Start-ScheduledTask BalgresRespaldo`, resultado 0). Comandos en el 47, uno a uno,
con las variables de la seccion 2. Cambiar 9000 por el numero deseado.

### 15.1 Saltar hacia adelante
```powershell
& $py herramientas\reiniciar_secuencia.py $db 9000
```

### 15.2 Reiniciar borrando pruebas
```powershell
& $nssm stop BalgresValidador
& $nssm stop BalgresApi
& $py herramientas\reiniciar_secuencia.py $db 8000 --borrar-pruebas
```
Solo si termino en "Listo", apartar los PDF de prueba:
```powershell
$sello = Get-Date -Format yyyyMMdd_HHmm
Rename-Item C:\Balgres\datos\pdf "pdf_pruebas_$sello"
Rename-Item C:\Balgres\respaldo\pdf "pdf_pruebas_$sello"
```
Siempre volver a iniciar:
```powershell
& $nssm start BalgresApi
& $nssm start BalgresValidador
```
Destruir las hojas de prueba: sus numeros se repetiran.

### 15.3 En cada PC (despues de 15.1 o 15.2)
La PC conserva los numeros de su bloque anterior. Para que tome uno nuevo, confirmar antes
de cerrar que decia `pend 0` (en 15.2 no importa) y, en la carpeta del programa:

    ren data data_anterior

Abrir las PC una por una, con red. Cada una mostrara en "Siguiente" su numero nuevo.

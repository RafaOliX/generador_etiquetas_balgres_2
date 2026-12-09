# Manual de operacion del servidor de etiquetas (192.0.0.47)

Para quien no conoce el proyecto. Todo se hace en PowerShell, como Administrador,
en el servidor 47 (por SSH o escritorio remoto). Si algo no esta claro, no improvisar:
la PC de etiquetas sigue imprimiendo aunque el servidor este caido, y guarda lo
pendiente para enviarlo despues.

## 1. Que hay y donde esta
| Cosa | Ubicacion |
|---|---|
| Codigo | C:\generador_etiquetas_balgres_2 |
| Programa Python | C:\generador_etiquetas_balgres_2\servidor\.venv\Scripts\python.exe |
| Servicio | BalgresApi (puerto 8089) |
| Base de datos y PDF | C:\Balgres\datos (servidor.db, pdf\) |
| Logs | C:\Balgres\datos\logs (api.log, api_error.log) |
| Respaldos | C:\Balgres\respaldo (tarea BalgresRespaldo, 02:00 diario) |
| Token (secreto) | C:\Balgres\secretos\servidor.env |
| Validador viejo (no tocar) | servicio BalgresWeb, puerto 8080, nginx en 80 |

Variables que se usan en los comandos de abajo (pegar primero en cada sesion nueva):
```powershell
$py  = "C:\generador_etiquetas_balgres_2\servidor\.venv\Scripts\python.exe"
$nssm = "C:\nssm\nssm-2.24\win64\nssm.exe"
cd C:\generador_etiquetas_balgres_2
```

## 2. Revision rapida (hacer esto primero siempre)
```powershell
powershell -ExecutionPolicy Bypass -File herramientas\diagnostico_servidor.ps1
```
Revisa servicio, puerto, API, integridad de la base, ultimo respaldo, disco y log.
Todo en [OK] = el servidor esta bien. Una [FALLA] dice que parte revisar (seccion 3).

## 3. Si algo falla
| Sintoma | Que hacer |
|---|---|
| Servicio detenido | `& $nssm start BalgresApi`; si vuelve a caer, ver el log (seccion 4) |
| Puerto 8089 sin escuchar con el servicio en Running | `& $nssm restart BalgresApi` y repetir el diagnostico |
| API no responde pero el servicio corre | Ver `api_error.log`; reiniciar el servicio |
| Respaldo viejo (mas de 36 h) | `Start-ScheduledTask BalgresRespaldo` y ver seccion 6 |
| La base no pasa integrity_check | NO reiniciar ni borrar nada. Restaurar el ultimo respaldo (seccion 6) |
| Disco con poco espacio | Revisar `C:\Balgres\datos\logs` y `C:\Balgres\respaldo` |
| La PC de etiquetas muestra "sync --" y pendientes que crecen | Problema de red o servidor. La PC sigue imprimiendo. Resolver el servidor y se sincroniza sola |
| Error 401 en la PC | El token de config.ini no coincide con el del servidor (seccion 8) |
| Error 409 en la PC | Numero fuera de bloque o estacion distinta. No cambiar `estacion.id` en config.ini. Avisar a Sistemas |
| Docker | No se usa. No instalar ni tocar |

## 4. Servicio y logs
```powershell
Get-Service BalgresApi                 # estado
& $nssm restart BalgresApi             # reiniciar
& $nssm stop BalgresApi                # detener
& $nssm start BalgresApi               # iniciar
Get-Content C:\Balgres\datos\logs\api_error.log -Tail 50
Get-Content C:\Balgres\datos\logs\api.log -Tail 50
netstat -ano | findstr ":8089"
```
Probar la API a mano (sin mostrar el token):
```powershell
$t = (Select-String -Path C:\Balgres\secretos\servidor.env -Pattern "^BALGRES_TOKEN=").Line.Substring(14)
Invoke-RestMethod http://127.0.0.1:8089/v1/estado -Headers @{ "X-Token" = $t }
```

## 5. Productos (agregar, cambiar, eliminar)
```powershell
$db = "C:\Balgres\datos\servidor.db"
& $py herramientas\maestros_servidor.py $db listar
& $py herramientas\maestros_servidor.py $db agregar "NOMBRE NUEVO" 48X48 E670000B29
& $py herramientas\maestros_servidor.py $db cambiar "NOMBRE" --formato 36X48
& $py herramientas\maestros_servidor.py $db cambiar "NOMBRE" --codigo E670001B29
& $py herramientas\maestros_servidor.py $db eliminar "NOMBRE"
```
- Formatos validos: 36X36, 36X48, 36X72, 48X48. El codigo no se repite.
- No hace falta reiniciar nada. La PC descarga el cambio sola cuando el operario
  lleva 120 s sin tocar la pantalla.
- Un producto eliminado ya no aparece en la PC, pero las etiquetas viejas se conservan.
- NO usar `sembrar_servidor.py --forzar` en produccion: reemplaza todos los maestros.

## 6. Respaldo
Automatico: tarea `BalgresRespaldo` a las 02:00, conserva 14 copias de la base y copia los PDF.
```powershell
Get-ScheduledTaskInfo BalgresRespaldo | Select LastRunTime, LastTaskResult   # resultado 0 = bien
Start-ScheduledTask BalgresRespaldo                                          # correr ahora
Get-ChildItem C:\Balgres\respaldo -Filter servidor_*.db | Sort LastWriteTime | Select Name, Length
```
Copia fuera del servidor: tarea `BalgresRespaldoExterno` a las 02:30, corre como la cuenta
local `balgres_tarea` y copia `C:\Balgres\respaldo` a `\\192.0.0.11\ETIQUETAS_SELECCION$\respaldo_47`
(en el 11: `E:\Datos Informatica\ETIQUETAS_SELECCION`, recurso oculto). La credencial del 11
(`BALGCORP\svc_respaldo_etiq`, clave sin vencimiento) esta guardada con cmdkey en el perfil de
`balgres_tarea`. Log: `C:\Balgres\datos\logs\respaldo_externo.log`.
```powershell
Get-ScheduledTaskInfo BalgresRespaldoExterno | Select LastRunTime, LastTaskResult   # 0 = bien
Start-ScheduledTask BalgresRespaldoExterno                                          # correr ahora
Get-Content C:\Balgres\datos\logs\respaldo_externo.log -Tail 5
```
Si cambia la clave de `svc_respaldo_etiq`, volver a guardarla (una linea a la vez):
```powershell
runas /user:$env:COMPUTERNAME\balgres_tarea "cmd /k cd /d C:\"
# en la ventana nueva:
cmdkey /delete:192.0.0.11
cmdkey /add:192.0.0.11 /user:BALGCORP\svc_respaldo_etiq /pass
dir "\\192.0.0.11\ETIQUETAS_SELECCION$"
```
Si cambia la clave de `balgres_tarea`, volver a registrar la tarea con la clave nueva.

Restaurar (solo si la base esta danada o se perdio):
```powershell
& $nssm stop BalgresApi
Copy-Item C:\Balgres\respaldo\servidor_AAAAMMDD_HHMMSS.db C:\Balgres\datos\servidor.db -Force
Remove-Item C:\Balgres\datos\servidor.db-wal, C:\Balgres\datos\servidor.db-shm -ErrorAction SilentlyContinue
& $nssm start BalgresApi
& $py herramientas\estado_servidor.py C:\Balgres\datos\servidor.db
```
CUIDADO: los bloques entregados y las etiquetas recibidas DESPUES de ese respaldo se
pierden. Si la PC ya uso numeros de un bloque que el servidor ya no recuerda, podria
haber duplicados. Antes de reactivar la PC, avisar a Sistemas y comparar el "ultimo
numero entregado" de estado_servidor.py con el "Siguiente: N" de la PC.
Si no hay otro disco o PC, los respaldos viven en el mismo C: del servidor: copiar
C:\Balgres\respaldo a otro equipo de vez en cuando.

## 7. Actualizar el codigo
```powershell
git pull
& $py -m pip install -r servidor\requirements.txt
& $nssm restart BalgresApi
powershell -ExecutionPolicy Bypass -File herramientas\diagnostico_servidor.ps1
```
Desde la PC de desarrollo (WSL) siempre: probar, `git commit`, `git push`; y recien despues `git pull` en el 47.

## 8. Rotar el token
```powershell
$b = New-Object byte[] 32
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
$t = -join ($b | ForEach-Object { $_.ToString("x2") })
(Get-Content C:\Balgres\secretos\servidor.env) -replace '^BALGRES_TOKEN=.*', "BALGRES_TOKEN=$t" | Set-Content -Encoding ASCII C:\Balgres\secretos\servidor.env
& $nssm set BalgresApi AppEnvironmentExtra "BALGRES_TOKEN=$t" "BALGRES_ZONA=America/Caracas" "BALGRES_DATA=C:\Balgres\datos"
& $nssm restart BalgresApi
```
Luego copiar el token nuevo (abrir servidor.env) al `config.ini` de la PC de etiquetas.
Nunca pegar el token en chats, correos ni en el repositorio.

## 9. Mudar a otro servidor
1. En el viejo: `& $nssm stop BalgresApi`, luego un respaldo (`Start-ScheduledTask BalgresRespaldo`).
2. Copiar al nuevo el ultimo `servidor_*.db` (renombrarlo `servidor.db` en `C:\Balgres\datos`), la carpeta `pdf\` y `servidor.env`.
3. En el nuevo: instalar Python, clonar el repo y crear servicio y firewall como en `servidor/DESPLIEGUE.md`. NO ejecutar `sembrar_servidor.py`.
4. Mantener el MISMO token y el mismo `estacion.id` de la PC.
5. Apuntar la PC al nuevo servidor (cambiar la URL en config.ini, o mejor el nombre DNS).
6. Probar con el diagnostico y generar una etiqueta de PRUEBA.

## 10. Lo que no se debe hacer
- Borrar o editar `servidor.db` a mano con el servicio corriendo.
- Copiar `servidor.db` con copiar/pegar: usar siempre el respaldo (copia consistente).
- Ejecutar `herramientas\probar_servidor.py` contra el 8089: consume un bloque real.
- Cambiar `primer_numero` despues de entregar el primer bloque (no se puede).
- Tocar BalgresWeb, BalgresDocs, nginx ni las VMs de Odoo.

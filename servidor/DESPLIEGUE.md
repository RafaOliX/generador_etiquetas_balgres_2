# Despliegue del servidor (192.0.0.47)

Estado: NATIVO (Python 3.14 + NSSM), sin Docker. Instalado y verificado el 2026-12-08:
API (8089), validador (8081), respaldo local (02:00) y respaldo externo al 11 (02:30).
Este documento sirve para reinstalar o mudar. La operacion diaria esta en docs/OPERACION.md.
Todo en PowerShell **elevado**.

## 0. Requisitos
- Windows Server con PowerShell 5.1. Python 3.14 en C:\Python314, Git, NSSM 2.24 en C:\nssm\nssm-2.24.
- Salida a GitHub (git pull) y acceso SMB (445) al 192.0.0.11.
- Puertos 8089 y 8081 libres. No usar 8080 ni 80 (validador viejo y nginx).

```powershell
$repo = "C:\generador_etiquetas_balgres_2"
$nssm = "C:\nssm\nssm-2.24\win64\nssm.exe"
```

## 1. Codigo y carpetas
```powershell
git clone https://github.com/RafaOliX/generador_etiquetas_balgres_2.git $repo
New-Item -ItemType Directory -Force C:\Balgres\datos\logs, C:\Balgres\respaldo, C:\Balgres\secretos | Out-Null
```

## 2. Token (servidor.env)
Solo en una instalacion nueva. Al mudar se copia el servidor.env existente (mismo token que la PC).
```powershell
$b = New-Object byte[] 32
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
$t = -join ($b | ForEach-Object { $_.ToString("x2") })
Set-Content -Encoding ASCII C:\Balgres\secretos\servidor.env "BALGRES_TOKEN=$t"
Remove-Variable t, b
icacls C:\Balgres\secretos /inheritance:r /grant:r "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F"
```
S-1-5-32-544 = Administradores, S-1-5-18 = SYSTEM: nadie mas lee el token.

## 3. API: servicio BalgresApi (8089)
```powershell
C:\Python314\python.exe -m venv $repo\servidor\.venv
& $repo\servidor\.venv\Scripts\python.exe -m pip install -r $repo\servidor\requirements.txt
Push-Location $repo\servidor
.venv\Scripts\python.exe -m unittest discover -s tests -t . 2>&1 | Select-Object -Last 3   # OK
Pop-Location
```
Base nueva unicamente (NO al mudar): sembrar maestros y fijar el primer numero.
```powershell
& $repo\servidor\.venv\Scripts\python.exe $repo\herramientas\sembrar_servidor.py C:\Balgres\datos\servidor.db 8000
```
Servicio y firewall:
```powershell
$t = (Select-String -Path C:\Balgres\secretos\servidor.env -Pattern "^BALGRES_TOKEN=").Line.Substring(14)
& $nssm install BalgresApi "$repo\servidor\.venv\Scripts\python.exe" "-m uvicorn app.main:desde_entorno --factory --host 0.0.0.0 --port 8089"
& $nssm set BalgresApi AppDirectory "$repo\servidor"
& $nssm set BalgresApi AppEnvironmentExtra "BALGRES_TOKEN=$t" "BALGRES_ZONA=America/Caracas" "BALGRES_DATA=C:\Balgres\datos"
& $nssm set BalgresApi AppStdout "C:\Balgres\datos\logs\api.log"
& $nssm set BalgresApi AppStderr "C:\Balgres\datos\logs\api_error.log"
& $nssm set BalgresApi Start SERVICE_AUTO_START
New-NetFirewallRule -DisplayName "Balgres API 8089" -Direction Inbound -Protocol TCP -LocalPort 8089 -RemoteAddress 192.0.0.0/24 -Action Allow | Out-Null
& $nssm start BalgresApi
Invoke-RestMethod http://127.0.0.1:8089/v1/estado -Headers @{ "X-Token" = $t }
Remove-Variable t
```
Variables: BALGRES_TOKEN (obligatoria), BALGRES_ZONA (obligatoria; hora_servidor en hora de planta),
BALGRES_DATA (carpeta de servidor.db, pdf\). La base se crea y migra sola al arrancar.

## 4. Validador: servicio BalgresValidador (8081)
```powershell
C:\Python314\python.exe -m venv $repo\validador\.venv
& $repo\validador\.venv\Scripts\python.exe -m pip install -r $repo\validador\requirements.txt
Push-Location $repo\validador
.venv\Scripts\python.exe -m unittest discover -s tests -t . 2>&1 | Select-Object -Last 3   # OK
Pop-Location

$t = (Select-String -Path C:\Balgres\secretos\servidor.env -Pattern "^BALGRES_TOKEN=").Line.Substring(14)
# PIN del validador (minimo 6 caracteres). Al mudar, servidor.env ya lo trae.
if (-not (Select-String -Path C:\Balgres\secretos\servidor.env -Pattern "^BALGRES_PIN=" -Quiet)) {
  $p = Read-Host "PIN del validador"
  Add-Content -Encoding ASCII C:\Balgres\secretos\servidor.env "BALGRES_PIN=$p"; Remove-Variable p
}
& $nssm install BalgresValidador "$repo\validador\.venv\Scripts\python.exe" "run.py"
& $nssm set BalgresValidador AppDirectory "$repo\validador"
& $nssm set BalgresValidador AppEnvironmentExtra "BALGRES_TOKEN=$t" "BALGRES_API_URL=http://127.0.0.1:8089" "BALGRES_PUERTO=8081" "BALGRES_PIN=$((Select-String -Path C:\Balgres\secretos\servidor.env -Pattern '^BALGRES_PIN=').Line.Substring(12))"
& $nssm set BalgresValidador AppStdout "C:\Balgres\datos\logs\validador.log"
& $nssm set BalgresValidador AppStderr "C:\Balgres\datos\logs\validador_error.log"
& $nssm set BalgresValidador DependOnService BalgresApi
& $nssm set BalgresValidador Start SERVICE_AUTO_START
Remove-Variable t
New-NetFirewallRule -DisplayName "Balgres Validador 8081" -Direction Inbound -Protocol TCP -LocalPort 8081 -RemoteAddress 192.0.0.0/24 -Action Allow | Out-Null
& $nssm start BalgresValidador
(Invoke-WebRequest http://127.0.0.1:8081/ -UseBasicParsing).StatusCode    # 200
Invoke-RestMethod http://127.0.0.1:8081/api/etiquetas                      # lista (vacia en base nueva)
```
Variables: BALGRES_TOKEN, BALGRES_PIN (obligatoria, minimo 6 caracteres, vive en servidor.env),
BALGRES_API_URL (defecto http://127.0.0.1:8089), BALGRES_PUERTO (defecto 8081),
BALGRES_HOST (defecto 0.0.0.0), BALGRES_VALIDADORES (defecto 01,02,03,04).
Por DependOnService, para reiniciar la API: stop validador, restart API, start validador.

## 5. Respaldo local: tarea BalgresRespaldo (02:00)
Equivalente a la instalada (comprobar con `(Get-ScheduledTask BalgresRespaldo).Actions`):
```powershell
$a = New-ScheduledTaskAction -Execute "$repo\servidor\.venv\Scripts\python.exe" `
  -Argument "herramientas\respaldar_servidor.py C:\Balgres\datos C:\Balgres\respaldo 14" -WorkingDirectory $repo
$d = New-ScheduledTaskTrigger -Daily -At 02:00
Register-ScheduledTask -TaskName BalgresRespaldo -Action $a -Trigger $d -User "SYSTEM" -RunLevel Highest | Out-Null
Start-ScheduledTask BalgresRespaldo; Start-Sleep 15
Get-ScheduledTaskInfo BalgresRespaldo | Select LastRunTime, LastTaskResult   # 0
```

## 6. Respaldo externo al 11: tarea BalgresRespaldoExterno (02:30)
### 6.1 AD (DC 192.0.0.31, "Usuarios y equipos de Active Directory")
- Cuenta `svc_respaldo_etiq` (NetBIOS: BALGCORP\svc_respaldo_etiq; UPN svc_respaldo_etiq@BALGRES.CORP).
- Desmarcar "El usuario debe cambiar la contrasena en el siguiente inicio de sesion".
- Marcar "La contrasena nunca expira". Miembro solo de "Usuarios del dominio" (NO Protected Users: impide NTLM).
- El 47 es WORKGROUP y se conecta por IP: solo puede autenticarse por NTLM.

### 6.2 Servidor 11 (consola elevada, un comando a la vez)
```powershell
icacls "E:\Datos Informatica\ETIQUETAS_SELECCION" /grant "BALGCORP\svc_respaldo_etiq:(OI)(CI)M"
New-SmbShare -Name 'ETIQUETAS_SELECCION$' -Path "E:\Datos Informatica\ETIQUETAS_SELECCION" -FullAccess "BUILTIN\Administradores" -ChangeAccess "BALGCORP\svc_respaldo_etiq"
Get-SmbShareAccess -Name 'ETIQUETAS_SELECCION$'
```
Se usa un recurso propio porque la raiz del recurso "Datos Informatica" no da acceso a la cuenta
(Windows abre la raiz del recurso al acceder y daba "Acceso denegado").

### 6.3 Servidor 47
Cuenta local que ejecuta la tarea (clave nueva, guardarla en el gestor de Sistemas):
```powershell
$cred = Get-Credential -UserName "balgres_tarea" -Message "Clave de la cuenta local balgres_tarea"
New-LocalUser -Name balgres_tarea -Password $cred.Password -PasswordNeverExpires -UserMayNotChangePassword -Description "Tarea BalgresRespaldoExterno"
Add-LocalGroupMember -SID S-1-5-32-559 -Member balgres_tarea      # derecho de inicio de sesion por lotes
icacls C:\Balgres\respaldo /grant "balgres_tarea:(OI)(CI)RX"
icacls C:\Balgres\datos\logs /grant "balgres_tarea:(OI)(CI)M"
```
Credencial del 11 en el perfil de balgres_tarea (en la ventana de runas, una linea a la vez):
```powershell
runas /user:$env:COMPUTERNAME\balgres_tarea "cmd /k cd /d C:\"
# en la ventana nueva:
net use \\192.0.0.11\IPC$ /user:BALGCORP\svc_respaldo_etiq *
net use \\192.0.0.11\IPC$ /delete
cmdkey /add:192.0.0.11 /user:BALGCORP\svc_respaldo_etiq /pass
dir "\\192.0.0.11\ETIQUETAS_SELECCION$"
```
Tarea (en la misma consola donde se creo $cred):
```powershell
$accion  = New-ScheduledTaskAction -Execute "powershell.exe" `
  -Argument '-NoProfile -ExecutionPolicy Bypass -File "C:\generador_etiquetas_balgres_2\herramientas\copiar_respaldo_externo.ps1"'
$disparo = New-ScheduledTaskTrigger -Daily -At 02:30
$ajustes = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 1) -StartWhenAvailable
Register-ScheduledTask -TaskName BalgresRespaldoExterno -Action $accion -Trigger $disparo -Settings $ajustes `
  -User "$env:COMPUTERNAME\balgres_tarea" -Password $cred.GetNetworkCredential().Password -RunLevel Limited | Out-Null
Remove-Variable cred
Start-ScheduledTask BalgresRespaldoExterno; Start-Sleep 30
Get-ScheduledTaskInfo BalgresRespaldoExterno | Select LastRunTime, LastTaskResult   # 0
Get-Content C:\Balgres\datos\logs\respaldo_externo.log -Tail 5                     # OK: robocopy codigo 1
```
Si cambia la clave de balgres_tarea: `Unregister-ScheduledTask BalgresRespaldoExterno -Confirm:$false`
y repetir este bloque (Get-Credential con la clave nueva).

## 7. Verificacion final
```powershell
powershell -ExecutionPolicy Bypass -File $repo\herramientas\diagnostico_servidor.ps1
```
Todo [OK]. Desde otra PC de la red: http://192.0.0.47:8081 muestra el validador sin errores.

## 8. Corte (pendiente; no antes)
1. PC de etiquetas detenida. Confirmar que el maximo del sistema viejo es menor que primer_numero (8000).
2. DNS en el DC 31: etiquetas.balgres.corp y validador.balgres.corp -> 192.0.0.47.
3. config.ini de la PC: url (http://etiquetas.balgres.corp:8089), token, estacion.id.
4. nginx del 47: proxy_pass de validador.balgres.corp de http://127.0.0.1:8080 a http://127.0.0.1:8081,
   `nginx -t` y recarga. El validador viejo (8080) queda para consultar el historico anterior al corte.
5. Generar una etiqueta PRUEBA y verla en el validador. Diagnostico completo.

## 9. Docker (NO usado)
El Dockerfile existe pero nunca se ejecuto. En el 47 docker.exe da "Acceso denegado" (sin resolver).
Usaria el mismo puerto que BalgresApi: habria que detener el servicio antes.

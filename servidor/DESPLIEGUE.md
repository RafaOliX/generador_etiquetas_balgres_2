# Despliegue del servidor (192.0.0.47)

Estado: NATIVO (Python + NSSM). Docker queda pendiente, ver el final.

## Rutas en el 47
- Codigo: C:\generador_etiquetas_balgres_2 (git pull)
- Entorno: C:\generador_etiquetas_balgres_2\servidor\.venv (Python 3.14, C:\Python314)
- Datos: C:\Balgres\datos (servidor.db, pdf\, logs\)
- Variables y token: C:\Balgres\secretos\servidor.env (nunca al repo)
- Servicio: BalgresApi (NSSM, inicio automatico), puerto 8089
- Firewall: regla "Balgres API 8089", solo 192.0.0.0/24
- El validador viejo sigue en 8080 (BalgresWeb) con nginx en 80. No tocar.

## Instalacion (ya hecha)
```powershell
C:\Python314\python.exe -m venv C:\generador_etiquetas_balgres_2\servidor\.venv
C:\generador_etiquetas_balgres_2\servidor\.venv\Scripts\python.exe -m pip install -r C:\generador_etiquetas_balgres_2\servidor\requirements.txt
$n = "C:\nssm\nssm-2.24\win64\nssm.exe"
& $n install BalgresApi "C:\generador_etiquetas_balgres_2\servidor\.venv\Scripts\python.exe" "-m uvicorn app.main:desde_entorno --factory --host 0.0.0.0 --port 8089"
& $n set BalgresApi AppDirectory "C:\generador_etiquetas_balgres_2\servidor"
& $n set BalgresApi AppEnvironmentExtra "BALGRES_TOKEN=<token>" "BALGRES_ZONA=America/Caracas" "BALGRES_DATA=C:\Balgres\datos"
& $n set BalgresApi AppStdout "C:\Balgres\datos\logs\api.log"
& $n set BalgresApi AppStderr "C:\Balgres\datos\logs\api_error.log"
& $n set BalgresApi Start SERVICE_AUTO_START
New-NetFirewallRule -DisplayName "Balgres API 8089" -Direction Inbound -Protocol TCP -LocalPort 8089 -RemoteAddress 192.0.0.0/24 -Action Allow
```

## Sembrar maestros y primer numero
Solo antes de entregar el primer bloque:
```powershell
cd C:\generador_etiquetas_balgres_2
servidor\.venv\Scripts\python.exe herramientas\sembrar_servidor.py C:\Balgres\datos\servidor.db <primer_numero>
```

## Actualizar
```powershell
cd C:\generador_etiquetas_balgres_2
git pull
servidor\.venv\Scripts\python.exe -m pip install -r servidor\requirements.txt
C:\nssm\nssm-2.24\win64\nssm.exe restart BalgresApi
```

## Rotar el token
Generar uno nuevo, actualizar servidor.env y AppEnvironmentExtra, reiniciar el
servicio y copiarlo al config.ini de la PC de etiquetas.

## Verificar
```powershell
Invoke-RestMethod http://127.0.0.1:8089/v1/estado -Headers @{ "X-Token" = $env:BALGRES_TOKEN }
```

## Docker (NO probado)
El Dockerfile existe pero nunca se ejecuto. En el 47 docker.exe da "Acceso denegado"
y esta sin resolver. Con el motor funcionando:
```powershell
docker build -t balgres-api servidor
docker run -d --restart unless-stopped -p 8089:8089 `
  --env-file C:\Balgres\secretos\servidor.env -e BALGRES_DATA=C:/datos `
  -v C:\Balgres\datos:C:\datos balgres-api
```
Antes habria que detener el servicio BalgresApi, que usa el mismo puerto.

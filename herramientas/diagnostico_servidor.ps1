# Diagnostico del servidor de etiquetas (solo lectura). Sale con 1 si hay alguna [FALLA].
#   powershell -ExecutionPolicy Bypass -File C:\generador_etiquetas_balgres_2\herramientas\diagnostico_servidor.ps1
param(
  [string]$Repo = "C:\generador_etiquetas_balgres_2",
  [string]$Datos = "C:\Balgres\datos",
  [string]$Respaldo = "C:\Balgres\respaldo",
  [string]$EnvFile = "C:\Balgres\secretos\servidor.env",
  [int]$PuertoApi = 8089,
  [int]$PuertoValidador = 8081,
  [int]$HorasMax = 36
)
$Py = Join-Path $Repo "servidor\.venv\Scripts\python.exe"
$Inv = [Globalization.CultureInfo]::InvariantCulture
$script:fallas = 0
function Ok($t)    { Write-Host ("[OK]    " + $t) -ForegroundColor Green }
function Mal($t)   { Write-Host ("[FALLA] " + $t) -ForegroundColor Red; $script:fallas++ }
function Aviso($t) { Write-Host ("[AVISO] " + $t) -ForegroundColor Yellow }
function Info($t)  { Write-Host ("        " + $t) }

Info ("Codigo: " + (git -C $Repo log -1 --oneline 2>$null))

# --- Servicios y puertos ---
foreach ($n in "BalgresApi", "BalgresValidador") {
  $s = Get-Service $n -ErrorAction SilentlyContinue
  if (-not $s) { Mal ("No existe el servicio " + $n) }
  elseif ($s.Status -ne "Running") { Mal ("Servicio " + $n + ": " + $s.Status) }
  else { Ok ("Servicio " + $n + " en ejecucion") }
}
foreach ($p in $PuertoApi, $PuertoValidador) {
  if (Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue) {
    Ok ("Puerto " + $p + " escuchando")
  } else { Mal ("Nada escucha en el puerto " + $p) }
}

# --- Token (no se muestra) ---
$token = ""
if (Test-Path $EnvFile) {
  $l = Select-String -Path $EnvFile -Pattern "^BALGRES_TOKEN=" | Select-Object -First 1
  if ($l) { $token = $l.Line.Substring(14) }
}
if (-not $token) { Mal ("No se pudo leer BALGRES_TOKEN de " + $EnvFile) }
$cab = @{ "X-Token" = $token }

# --- API ---
$api = "http://127.0.0.1:" + $PuertoApi
try {
  $r = Invoke-RestMethod ($api + "/v1/estado") -Headers $cab -TimeoutSec 5
  Ok ("API responde. Hora servidor " + $r.hora_servidor + ", maestros v" + $r.maestros_version)
  $dif = ((Get-Date) - [datetime]::ParseExact($r.hora_servidor, "yyyy-MM-dd HH:mm:ss", $Inv)).TotalSeconds
  if ([math]::Abs($dif) -gt 300) {
    Aviso ("hora_servidor difiere " + [math]::Round($dif) + " s del reloj del 47 (revisar BALGRES_ZONA o la hora)")
  }
} catch { Mal ("API no responde en /v1/estado: " + $_.Exception.Message) }
try {
  $null = Invoke-RestMethod ($api + "/v1/etiquetas?limite=1") -Headers $cab -TimeoutSec 5
  Ok "API con endpoints del validador (GET /v1/etiquetas)"
} catch {
  Mal ("GET /v1/etiquetas falla: " + $_.Exception.Message +
       " | si es 405: la API corre codigo viejo -> reinicio ordenado (OPERACION.md seccion 5)")
}
try {
  $null = Invoke-RestMethod ($api + "/v1/maestros/cambios?limite=1") -Headers $cab -TimeoutSec 5
  Ok "API con endpoints de productos (GET /v1/maestros/cambios)"
} catch {
  Mal ("GET /v1/maestros/cambios falla: " + $_.Exception.Message +
       " | si es 404: la API corre codigo viejo -> reinicio ordenado (OPERACION.md seccion 5)")
}

# --- Validador ---
$val = "http://127.0.0.1:" + $PuertoValidador
try {
  $c = (Invoke-WebRequest ($val + "/entrar") -UseBasicParsing -TimeoutSec 5).StatusCode
  $null = Invoke-RestMethod ($val + "/salud") -TimeoutSec 15
  Ok ("Validador responde (pagina de PIN " + $c + ", enlace con la API OK)")
} catch { Mal ("Validador falla: " + $_.Exception.Message) }

# --- Base ---
$db = Join-Path $Datos "servidor.db"
if (-not (Test-Path $db)) { Mal ("No existe " + $db) }
else {
  $out = & $Py (Join-Path $PSScriptRoot "estado_servidor.py") $db
  $out | ForEach-Object { Info $_ }
  if ($out -contains "integridad: ok") { Ok "Base integra" } else { Mal "La base no pasa integrity_check" }
}

# --- Respaldo local ---
$ult = Get-ChildItem $Respaldo -Filter "servidor_*.db" -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $ult) { Mal "No hay respaldos locales" }
else {
  $h = [math]::Round(((Get-Date) - $ult.LastWriteTime).TotalHours, 1)
  $t = "Ultimo respaldo local hace " + $h + " h (" + $ult.Name + ")"
  if ($h -gt $HorasMax) { Mal $t } else { Ok $t }
}

# --- Tareas programadas ---
foreach ($tarea in "BalgresRespaldo", "BalgresRespaldoExterno") {
  $i = Get-ScheduledTaskInfo $tarea -ErrorAction SilentlyContinue
  if (-not $i) { Mal ("No existe la tarea " + $tarea) }
  elseif ($i.LastTaskResult -ne 0) {
    Mal ("Tarea " + $tarea + ": ultimo resultado " + $i.LastTaskResult + " (" + $i.LastRunTime + ")")
  } else { Ok ("Tarea " + $tarea + ": ultimo resultado 0 (" + $i.LastRunTime + ")") }
}

# --- Respaldo externo (ultima linea OK/FALLA del log) ---
$logExt = Join-Path $Datos "logs\respaldo_externo.log"
$linea = $null
if (Test-Path $logExt) {
  $linea = Select-String -Path $logExt -Pattern '^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} (OK|FALLA)' |
    Select-Object -Last 1
}
if (-not $linea) { Mal "Respaldo externo: sin registros en respaldo_externo.log" }
else {
  $f = [datetime]::ParseExact($linea.Line.Substring(0, 19), "yyyy-MM-dd HH:mm:ss", $Inv)
  $h = [math]::Round(((Get-Date) - $f).TotalHours, 1)
  $t = "Respaldo externo hace " + $h + " h: " + $linea.Line.Substring(20)
  if ($linea.Line -match " FALLA" -or $h -gt $HorasMax) { Mal $t } else { Ok $t }
}

# --- Disco ---
$libre = [math]::Round((Get-PSDrive C).Free / 1GB, 1)
if ($libre -lt 5) { Aviso ("Disco C: con " + $libre + " GB libres") } else { Ok ("Disco C: " + $libre + " GB libres") }

# --- Ultimas lineas de error ---
foreach ($n in "api_error.log", "validador_error.log") {
  $f = Join-Path $Datos ("logs\" + $n)
  if (Test-Path $f) { Write-Host ("--- ultimas lineas de " + $n + " ---"); Get-Content $f -Tail 5 }
}
if ($script:fallas) { Write-Host ("`n" + $script:fallas + " falla(s)") -ForegroundColor Red; exit 1 }
Write-Host "`nTodo en orden" -ForegroundColor Green

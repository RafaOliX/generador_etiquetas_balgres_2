# Diagnostico del servidor de etiquetas (solo lectura).
#   powershell -File C:\generador_etiquetas_balgres_2\herramientas\diagnostico_servidor.ps1
param(
  [string]$Datos = "C:\Balgres\datos",
  [string]$Respaldo = "C:\Balgres\respaldo",
  [string]$EnvFile = "C:\Balgres\secretos\servidor.env",
  [string]$Py = "C:\generador_etiquetas_balgres_2\servidor\.venv\Scripts\python.exe",
  [int]$Puerto = 8089
)
$script:fallas = 0
function Ok($t)    { Write-Host ("[OK]    " + $t) -ForegroundColor Green }
function Mal($t)   { Write-Host ("[FALLA] " + $t) -ForegroundColor Red; $script:fallas++ }
function Aviso($t) { Write-Host ("[AVISO] " + $t) -ForegroundColor Yellow }

$s = Get-Service BalgresApi -ErrorAction SilentlyContinue
if (-not $s) { Mal "No existe el servicio BalgresApi" }
elseif ($s.Status -ne "Running") { Mal ("Servicio BalgresApi: " + $s.Status) }
else { Ok "Servicio BalgresApi en ejecucion" }

if (Get-NetTCPConnection -LocalPort $Puerto -State Listen -ErrorAction SilentlyContinue) {
  Ok ("Puerto " + $Puerto + " escuchando")
} else { Mal ("Nada escucha en el puerto " + $Puerto) }

$token = ""
if (Test-Path $EnvFile) {
  $l = Select-String -Path $EnvFile -Pattern "^BALGRES_TOKEN=" | Select-Object -First 1
  if ($l) { $token = $l.Line.Substring(14) }
}
try {
  $r = Invoke-RestMethod ("http://127.0.0.1:" + $Puerto + "/v1/estado") -Headers @{ "X-Token" = $token } -TimeoutSec 5
  Ok ("API responde. Hora servidor " + $r.hora_servidor + ", maestros v" + $r.maestros_version)
} catch { Mal ("API no responde: " + $_.Exception.Message) }

$db = Join-Path $Datos "servidor.db"
if (-not (Test-Path $db)) { Mal ("No existe " + $db) }
else {
  $out = & $Py (Join-Path $PSScriptRoot "estado_servidor.py") $db
  $out | ForEach-Object { Write-Host ("        " + $_) }
  if ($out -contains "integridad: ok") { Ok "Base integra" } else { Mal "La base no pasa integrity_check" }
}

$ult = Get-ChildItem $Respaldo -Filter "servidor_*.db" -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $ult) { Mal "No hay respaldos" }
else {
  $h = [math]::Round(((Get-Date) - $ult.LastWriteTime).TotalHours, 1)
  if ($h -gt 36) { Mal ("Ultimo respaldo hace " + $h + " h (" + $ult.Name + ")") }
  else { Ok ("Ultimo respaldo hace " + $h + " h (" + $ult.Name + ")") }
}

$libre = [math]::Round((Get-PSDrive C).Free / 1GB, 1)
if ($libre -lt 5) { Aviso ("Disco C: con " + $libre + " GB libres") } else { Ok ("Disco C: " + $libre + " GB libres") }

$log = Join-Path $Datos "logs\api_error.log"
if (Test-Path $log) {
  Write-Host "--- ultimas lineas de api_error.log ---"
  Get-Content $log -Tail 8
}
if ($script:fallas) { Write-Host ("`n" + $script:fallas + " falla(s)") -ForegroundColor Red; exit 1 }
Write-Host "`nTodo en orden" -ForegroundColor Green

# Menu de operacion del servidor. No muestra secretos.
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
  Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
  exit
}
$repo = Split-Path $PSScriptRoot -Parent
$nssm = "C:\nssm\nssm-2.24\win64\nssm.exe"
$py   = "$repo\servidor\.venv\Scripts\python.exe"
$vpy  = "$repo\validador\.venv\Scripts\python.exe"
$logs = "C:\Balgres\datos\logs"

function Diagnostico { powershell -ExecutionPolicy Bypass -File "$repo\herramientas\diagnostico_servidor.ps1" }
function Reiniciar {
  & $nssm stop BalgresValidador
  & $nssm restart BalgresApi
  & $nssm start BalgresValidador
}
function Respaldar {
  Start-ScheduledTask BalgresRespaldo
  do { Start-Sleep 3 } while ((Get-ScheduledTask BalgresRespaldo).State -eq "Running")
  $r = (Get-ScheduledTaskInfo BalgresRespaldo).LastTaskResult
  Write-Host "Resultado del respaldo (0 = bien): $r"
  return ($r -eq 0)
}

while ($true) {
  Write-Host "`n=== BALGRES ===" -ForegroundColor Cyan
  Write-Host "1 Diagnostico"
  Write-Host "2 Resumen de etiquetas y bloques"
  Write-Host "3 Log de la API en vivo (Ctrl+C cierra el menu)"
  Write-Host "4 Ultimos errores"
  Write-Host "5 Respaldar ahora"
  Write-Host "6 Reiniciar servicios"
  Write-Host "7 Actualizar codigo"
  Write-Host "8 Saltar la secuencia a un numero mayor"
  Write-Host "0 Salir"
  switch (Read-Host "Opcion") {
    "1" { Diagnostico }
    "2" { & $py "$repo\herramientas\estado_servidor.py" C:\Balgres\datos\servidor.db }
    "3" { Get-Content "$logs\api.log" -Tail 20 -Wait }
    "4" {
      foreach ($f in "api_error.log", "validador_error.log") {
        Write-Host "--- $f ---" -ForegroundColor Yellow
        Get-Content "$logs\$f" -Tail 20
      }
    }
    "5" { $null = Respaldar }
    "6" { if ((Read-Host "Reiniciar? (s/n)") -eq "s") { Reiniciar; Diagnostico } }
    "7" {
      if (Respaldar) {
        git -C $repo pull
        if ($LASTEXITCODE -ne 0) { Write-Host "Fallo git pull: no se reinicia" -ForegroundColor Red }
        else {
          & $py  -m pip install -q -r "$repo\servidor\requirements.txt"
          & $vpy -m pip install -q -r "$repo\validador\requirements.txt"
          Reiniciar
          Diagnostico
        }
      }
    }
    "8" {
      $n = Read-Host "Numero desde el que debe continuar (Enter cancela)"
      if ($n -match '^\d+$') {
        if ((Read-Host "Saltar a ${n}? No se puede deshacer (s/n)") -eq "s") {
          if (Respaldar) { & $py "$repo\herramientas\reiniciar_secuencia.py" C:\Balgres\datos\servidor.db $n }
        }
      }
    }
    "0" { exit }
  }
}

# Copia C:\Balgres\respaldo al servidor 11 (respaldo fuera del 47).
#   powershell -ExecutionPolicy Bypass -File herramientas\copiar_respaldo_externo.ps1
# La credencial del 11 NO va aqui: se guarda una vez con cmdkey en la cuenta
# que ejecuta la tarea programada. Sin /MIR: si el origen se borra, el destino se conserva.
param(
  [string]$Origen = "C:\Balgres\respaldo",
  [string]$Destino = "\\192.0.0.11\Datos Informatica\ETIQUETAS_SELECCION\respaldo_47",
  [string]$Log = "C:\Balgres\datos\logs\respaldo_externo.log"
)
function Escribir($t) {
  Add-Content -Path $Log -Value ((Get-Date -Format "yyyy-MM-dd HH:mm:ss") + " " + $t)
}
if (-not (Test-Path $Origen)) { Escribir ("FALLA: no existe " + $Origen); exit 1 }
$raiz = Split-Path $Destino -Parent
if (-not (Test-Path $raiz)) { Escribir ("FALLA: sin acceso a " + $raiz + " (credencial o red)"); exit 1 }

robocopy $Origen $Destino /E /XO /XF *.tmp /R:2 /W:10 /NP /NDL /NJH /LOG+:$Log | Out-Null
$codigo = $LASTEXITCODE
if ($codigo -ge 8) { Escribir ("FALLA: robocopy codigo " + $codigo); exit 1 }

$ult = Get-ChildItem $Origen -Filter "servidor_*.db" | Sort-Object LastWriteTime | Select-Object -Last 1
if ($ult -and -not (Test-Path (Join-Path $Destino $ult.Name))) {
  Escribir ("FALLA: no se copio " + $ult.Name); exit 1
}
Escribir ("OK: robocopy codigo " + $codigo + ", ultima base " + $(if ($ult) { $ult.Name } else { "-" }))
exit 0

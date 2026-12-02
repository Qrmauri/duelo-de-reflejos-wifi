param([Parameter(Mandatory=$true)][string]$Ip, [switch]$Reemplazar)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    $argumentos = @("crear_certificado.py", $Ip)
    if ($Reemplazar) { $argumentos += "--reemplazar" }
    & .\.venv\Scripts\python.exe @argumentos
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el certificado" }
} finally { Pop-Location }

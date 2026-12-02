$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    & .\.venv\Scripts\python.exe iniciar.py
    if ($LASTEXITCODE -ne 0) { throw "No se pudo iniciar el intermediario" }
} finally { Pop-Location }

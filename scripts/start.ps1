$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (!(Test-Path '.\dist\index.html') -or !(Test-Path '.\.venv\Scripts\python.exe')) {
    throw 'Run scripts\install.ps1 first.'
}
Write-Host 'Open http://127.0.0.1:8765 in your browser. Press Ctrl+C to stop.'
& .\.venv\Scripts\python.exe -m uvicorn noesis.api:app --host 127.0.0.1 --port 8765
exit $LASTEXITCODE


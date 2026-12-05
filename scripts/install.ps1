$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
Get-Command python, node, pnpm.cmd | Out-Null
if (!(Test-Path '.\.venv\Scripts\python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE) { throw 'Could not create the project environment.' }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.lock
if ($LASTEXITCODE) { throw 'Python dependency installation failed.' }
pnpm.cmd install --frozen-lockfile
if ($LASTEXITCODE) { throw 'Frontend dependency installation failed.' }
pnpm.cmd run build
if ($LASTEXITCODE) { throw 'Frontend build failed.' }


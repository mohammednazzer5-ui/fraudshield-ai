$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"
if (!(Test-Path ".env")) { Copy-Item ".env.example" ".env" }
if (!(Test-Path ".venv\Scripts\python.exe")) { py -3.12 -m venv .venv; if ($LASTEXITCODE -ne 0) { throw "Install Python 3.12 and the Python launcher first." } }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed." }
& .\.venv\Scripts\python.exe setup_demo.py
if ($LASTEXITCODE -ne 0) { throw "Demo setup failed. Check DATABASE_URL." }
Set-Location "$root\frontend"
if (!(Test-Path ".env.local")) { Copy-Item ".env.example" ".env.local" }
npm.cmd ci
if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
Set-Location $root
Write-Host "Setup complete. Keep the printed passwords. Open two terminals to run scripts\start-backend.ps1 and scripts\start-frontend.ps1."

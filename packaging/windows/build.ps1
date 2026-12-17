$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot\..\.."
$PSNativeCommandUseErrorActionPreference = $true
python packaging/windows/engine.py
npm.cmd --prefix web ci
npm.cmd --prefix web test
npm.cmd --prefix web run build
$env:BYEDPI_PATH = (Resolve-Path bin/ciadpi.exe).Path
python -m pytest -q
$env:PLAYWRIGHT_BROWSERS_PATH = '0'
python -m playwright install --only-shell chromium
python -m PyInstaller --clean --noconfirm --onefile --windowed --noupx `
    --name ByeDPI-Lab --add-data 'web/dist;web/dist' --add-data 'bin/ciadpi.exe;bin' `
    --add-data 'packaging/windows/ByeDPI-LICENSE.txt;licenses' `
    --collect-all playwright --collect-submodules uvicorn --collect-submodules dns `
    --hidden-import sqlalchemy.dialects.sqlite --hidden-import websockets.server run.py
$exe = (Resolve-Path dist/ByeDPI-Lab.exe).Path
$hash = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  ByeDPI-Lab.exe" | Set-Content dist/ByeDPI-Lab.exe.sha256 -Encoding ascii
Write-Host "ByeDPI-Lab.exe SHA-256 $hash"

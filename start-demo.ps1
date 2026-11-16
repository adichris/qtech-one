$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv/Scripts/python.exe')) {
    python -m venv .venv
    & ./.venv/Scripts/python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
$env:DJANGO_DEBUG = '1'
& ./.venv/Scripts/python.exe manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'Migration failed.' }
& ./.venv/Scripts/python.exe manage.py seed_demo
if ($LASTEXITCODE -ne 0) { throw 'Demo initialization failed.' }
& ./.venv/Scripts/python.exe manage.py upgrade_demo
if ($LASTEXITCODE -ne 0) { throw 'Demo upgrade failed.' }
Get-Content runtime/demo-access.txt
& ./.venv/Scripts/python.exe manage.py runserver 127.0.0.1:8000 --noreload

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not (Test-Path '.venv\Scripts\python.exe')) {
    py -m venv .venv
}

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -m pip install --upgrade pip
& $python -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
& $python (Join-Path $PSScriptRoot 'manage.py') check
& $python (Join-Path $PSScriptRoot 'manage.py') migrate
& $python (Join-Path $PSScriptRoot 'manage.py') seed_demo
& $python (Join-Path $PSScriptRoot 'manage.py') runserver

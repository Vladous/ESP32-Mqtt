# Creates a local virtual environment (.venv in the skill folder) and installs
# the Python dependencies into it - no global Python changes.
# Note: installing packages requires internet access to PyPI.

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$venv = Join-Path $root '.venv'

python -m venv $venv
& (Join-Path $venv 'Scripts\python.exe') -m pip install --quiet -r (Join-Path $PSScriptRoot 'requirements.txt')

Write-Host "Done. Run the CLI with:"
Write-Host "  $venv\Scripts\python.exe $PSScriptRoot\mqtt_control.py --help"

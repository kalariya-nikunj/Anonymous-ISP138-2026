# Agent 01 demo: run the tests, replay the synthetic night, open the 07:00 IST digest.
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File scripts\demo_agent01.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    Write-Host "Creating the project virtual environment (.venv)..."
    py -3.13 -m venv .venv
    .\.venv\Scripts\python -m pip install --quiet -e ".[dev]"
}

Write-Host "`n--- 1. Automated tests (offline) ---"
.\.venv\Scripts\python -m pytest
if ($LASTEXITCODE -ne 0) { throw "Tests failed - stopping the demo." }

Write-Host "`n--- 2. Replay the FIXTURE night and write digests ---"
.\.venv\Scripts\zavix-events demo

Write-Host "`nDigests saved in data\reports. Opening the 07:00 IST digest in Notepad..."
notepad .\data\reports\digest_2026-12-18_0700_IST.md

# Evening price update, in one step: fetch Tej HQ end-of-day prices for everything you hold or watch,
# then write the shared price files. Run it after about 18:30 IST on trading days (Tej HQ retries at 21:30).
# Run by hand:  powershell -ExecutionPolicy Bypass -File scripts\evening_prices.ps1
# NOT scheduled. Adding it to Windows Task Scheduler is a separate step that needs the owner's approval.
param([string]$PortfolioDb = "data\portfolio.db")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path $PortfolioDb)) { Write-Host "No $PortfolioDb yet - add your holdings on the website first."; exit 1 }
.\.venv\Scripts\zavix-prices sync --portfolio-db $PortfolioDb
.\.venv\Scripts\zavix-prices export --portfolio-db $PortfolioDb
Write-Host "`nDone. Open the website and press 'Process next trading day' on the Trade page to fill waiting orders."

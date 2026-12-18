# Morning briefing in one step: read the enabled official feeds once, then write the 07:00 IST briefing.
# Run by hand:  powershell -ExecutionPolicy Bypass -File scripts\morning_briefing.ps1
# Optional portfolio: add -PortfolioDb data\portfolio.db -Book MY-HOLDINGS -Prices private\prices.json
# NOT scheduled. Adding it to Windows Task Scheduler is a separate step that needs the owner's approval.
param(
    [string]$PortfolioDb = "",
    [string]$Book = "",
    [string]$Prices = "",
    [string]$Profile = "balanced"
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

Write-Host "--- 1. Collect enabled official feeds (others are skipped) ---"
.\.venv\Scripts\zavix-events collect-live

$now = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
$briefArgs = @("run", "--as-of", $now, "--profile", $Profile)
if ($PortfolioDb -ne "") { $briefArgs += @("--portfolio-db", $PortfolioDb, "--book", $Book, "--prices", $Prices) }

Write-Host "`n--- 2. Briefing (Agents 01 -> 02 -> 03 -> 04) ---"
.\.venv\Scripts\zavix-brief @briefArgs

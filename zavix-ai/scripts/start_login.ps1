# Reuse the deployed site's public Supabase configuration for local sign-in.
$ErrorActionPreference = "Stop"
$zavixRoot = Split-Path -Parent $PSScriptRoot
$zavixPublic = Invoke-RestMethod -Uri "https://zavix-ai.vercel.app/api/config" -TimeoutSec 20
if ($zavixPublic.supabase_url -ne "https://egdzgttbvjwdvgtulisf.supabase.co" -or
    $zavixPublic.supabase_anon_key -notlike "sb_publishable_*") {
    throw "Could not confirm Zavix's public login configuration."
}
$env:SUPABASE_URL = $zavixPublic.supabase_url
$env:SUPABASE_ANON_KEY = $zavixPublic.supabase_anon_key
$env:ZAVIX_SHOWCASE_DEV = "0"
& (Join-Path $zavixRoot ".venv\Scripts\python.exe") -u (Join-Path $zavixRoot "showcase\serve.py") --port 8770

# `make demo` entrypoint for Windows PowerShell.
# The Bash equivalent is scripts/make_demo.sh.
$ErrorActionPreference = "Stop"

if ((-not (Test-Path .env)) -and (Test-Path .env.example)) {
    Write-Host "[make demo] no .env found; copying .env.example. Edit it and re-run."
    Copy-Item .env.example .env
    exit 1
}

if (Test-Path .env) {
    Get-Content .env | ForEach-Object {
        if ($_ -match '^\s*#') { return }
        if ($_ -match '^\s*$') { return }
        $parts = $_ -split '=', 2
        if ($parts.Length -eq 2) {
            $name = $parts[0].Trim()
            $value = $parts[1].Trim()
            Set-Item -Path "env:$name" -Value $value
        }
    }
}

$gitSha = "dev"
try { $gitSha = (git rev-parse --short HEAD).Trim() } catch {}
Write-Host "[make demo] git SHA = $gitSha"
Write-Host "[make demo] using docker compose"

docker compose -f infra/docker-compose.demo.yml up --build

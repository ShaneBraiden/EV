#!/usr/bin/env bash
# `make demo` entrypoint for macOS / Linux. The Windows equivalent is
# scripts/make_demo.ps1.
set -euo pipefail

if [ ! -f .env ] && [ -f .env.example ]; then
    echo "[make demo] no .env found; copying .env.example. Edit it and re-run."
    cp .env.example .env
    exit 1
fi

# shellcheck disable=SC1091
[ -f .env ] && set -a && . ./.env && set +a

echo "[make demo] git SHA = $(git rev-parse --short HEAD 2>/dev/null || echo dev)"
echo "[make demo] using docker compose"

docker compose -f infra/docker-compose.demo.yml up --build

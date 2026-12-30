#!/usr/bin/env bash
set -euo pipefail

# Pull-model continuous deployment helper (can be scheduled via cron)
cd "$(dirname "$0")/.."

docker compose pull -q
docker compose up -d

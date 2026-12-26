#!/usr/bin/env bash
# Public HTTPS URL for the local API.
set -euo pipefail
exec cloudflared tunnel --url "http://localhost:${PORT:-8787}"

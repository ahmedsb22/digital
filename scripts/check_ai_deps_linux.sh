#!/usr/bin/env bash
cd /mnt/c/Users/user/Desktop/futur1 || exit 1
.venv-linux/bin/python - <<'PY'
import fastapi, uvicorn, psycopg, pypdf, docx, httpx, yaml, prometheus_fastapi_instrumentator
print("AI deps OK")
PY

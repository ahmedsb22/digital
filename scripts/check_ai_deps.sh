#!/usr/bin/env bash
cd /mnt/c/Users/user/Desktop/futur1 || exit 1
python3 - <<'PY'
mods = ["fastapi","uvicorn","psycopg","multipart","pypdf","docx","httpx","yaml","prometheus_fastapi_instrumentator"]
missing = []
for m in mods:
    try:
        __import__(m)
    except Exception as exc:
        missing.append(f"{m}: {exc}")
print("OK" if not missing else "MISSING\n" + "\n".join(missing))
PY

#!/usr/bin/env bash
for h in 127.0.0.1 "$(ip route | awk '/default/{print $3; exit}')"; do
  if timeout 3 bash -c "exec 3<>/dev/tcp/$h/5433" 2>/dev/null; then echo "$h:5433 OK"; else echo "$h:5433 FAIL"; fi
done
python3 - <<'PY' 2>&1 || true
try:
    import psycopg
    print("psycopg WSL OK")
except Exception as e:
    print("psycopg absent:", e)
PY

#!/usr/bin/env bash
cd /mnt/c/Users/user/Desktop/futur1 || exit 1
echo "=== docker ps ==="
docker ps --format '{{.Names}} | {{.Status}} | {{.Ports}}' 2>&1 | head -30
echo
echo "=== postgres 51118 ==="
./.venv/Scripts/python.exe - <<'PY'
import psycopg
try:
    c = psycopg.connect("postgresql://postgres@127.0.0.1:51118/postgres", connect_timeout=3)
    print("PG OK", c.execute("select version()").fetchone()[0][:50])
except Exception as e:
    print("PG FAIL", repr(e))
PY
echo
echo "=== ports ==="
ss -ltn 2>/dev/null | grep -E ':(8081|8082|8083|8084|8085|8000|3000|51118|5432)\b' || echo none
echo
echo "=== HTTP ==="
for p in 8081 8082 8083 8084 8085 8000 3000; do
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 3 "http://127.0.0.1:$p/" || echo ERR)
  health=$(curl -s -o /dev/null -w '%{http_code}' -m 3 "http://127.0.0.1:$p/actuator/health" || echo ERR)
  echo "port $p root=$code health=$health"
done
echo
echo "=== health bodies ==="
for p in 8083 8085; do echo "--- $p ---"; curl -s -m 3 "http://127.0.0.1:$p/actuator/health" | head -c 800; echo; done
echo "--- 8000 ---"; curl -s -m 3 "http://127.0.0.1:8000/api/ai/health" | head -c 500; echo
echo
echo "=== windows java/python/node ==="
tasklist.exe //FI "IMAGENAME eq java.exe" 2>/dev/null | tail -10
tasklist.exe //FI "IMAGENAME eq python.exe" 2>/dev/null | tail -10
tasklist.exe //FI "IMAGENAME eq node.exe" 2>/dev/null | tail -10

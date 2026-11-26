#!/usr/bin/env python3
import json, threading, time, urllib.request

BASE     = "http://localhost:8088"
WORKERS  = 10     # utilisateurs simultanés
DURATION = 30     # secondes

def call(method, path, token=None, payload=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path,
        data=json.dumps(payload).encode() if payload else None,
        headers=headers, method=method)
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=15) as r:
        body = r.read()
    return (time.perf_counter() - t0) * 1000, body

lat, errs = [], [0]
lock = threading.Lock()

def worker(token):
    i, stop = 0, time.time() + DURATION
    while time.time() < stop:
        i += 1
        try:
            ms, _ = call("GET", "/api/tickets", token)
            if i % 5 == 0:   # 1 création de ticket toutes les 5 iterations
                ms, _ = call("POST", "/api/tickets", token,
                    {"title": f"Charge-{threading.get_ident()}-{i}",
                     "description": "Test de charge", "priority": "LOW"})
            with lock:
                lat.append(ms)
        except Exception:
            with lock:
                errs[0] += 1

try:
    ms, body = call("POST", "/api/auth/login",
                    payload={"email": "admin@smartdesk.io", "password": "Admin@12345"})
    auth = json.loads(body)
    token = (auth.get("token") or auth.get("accessToken") or auth.get("jwt")) if isinstance(auth, dict) else None
    if not token:
        raise SystemExit(f"Token introuvable — reponse login : {body[:200]}")
    print(f"Login OK ({ms:.0f} ms)")
except SystemExit:
    raise
except Exception as e:
    raise SystemExit(f"Login echoue : {e} — verifie le chemin /api/auth/login")

t0 = time.time()
ts = [threading.Thread(target=worker, args=(token,), daemon=True) for _ in range(WORKERS)]
for t in ts: t.start()
for t in ts: t.join()
elapsed = time.time() - t0

n = len(lat); s = sorted(lat)
print(f"\nRequetes OK : {n}   Erreurs : {errs[0]}")
print(f"Debit       : {n/elapsed:.1f} req/s sur {elapsed:.0f} s")
if n:
    print(f"p50 = {s[int(n*.50)]:.0f} ms | p95 = {s[int(n*.95)]:.0f} ms | p99 = {s[int(n*.99)]:.0f} ms | max = {s[-1]:.0f} ms")

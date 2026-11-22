"""Vérification visuelle et fonctionnelle du frontend servi par nginx.

Prérequis : stack Docker (ou locale) démarrée, Chrome installé.
Usage :
    .venv/Scripts/python.exe scripts/ui_check.py
Captures dans .run/ui/.
"""
from __future__ import annotations

import os
import sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get("FRONTEND_URL", "http://127.0.0.1:3000")
CHROME = os.environ.get("CHROME_PATH", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
OUT = os.path.join(os.path.dirname(__file__), "..", ".run", "ui")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

os.makedirs(OUT, exist_ok=True)


def main() -> int:
    errors: list[str] = []
    failed: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=CHROME if os.path.exists(CHROME) else None,
            headless=True,
            args=["--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 950}, locale="fr-FR")
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("requestfailed", lambda request: failed.append(f"{request.method} {request.url}"))

        page.goto(BASE, wait_until="networkidle")
        page.screenshot(path=os.path.join(OUT, "01-login.png"), full_page=True)
        print("✓ page de connexion rendue")

        page.locator(".demo-account").first.click()
        page.locator("button.btn-primary.btn-block").click()
        page.wait_for_selector(".hero-card", timeout=30000)
        page.wait_for_selector(".kpi-value", timeout=30000)
        page.wait_for_timeout(800)
        page.screenshot(path=os.path.join(OUT, "02-dashboard.png"), full_page=True)
        print("✓ tableau de bord après connexion")

        page.get_by_role("button", name="Assistant IA").click()
        page.wait_for_selector(".chat-card", timeout=15000)
        page.wait_for_load_state("networkidle")
        page.screenshot(path=os.path.join(OUT, "03-chat.png"), full_page=True)
        print("✓ page assistant")

        page.get_by_role("button", name="Tickets").click()
        page.wait_for_selector(".toolbar", timeout=15000)
        page.screenshot(path=os.path.join(OUT, "04-tickets.png"), full_page=True)
        print("✓ page tickets")

        page.get_by_role("button", name="Base de connaissances").click()
        page.wait_for_selector(".dropzone", timeout=15000)
        page.wait_for_selector(".kb-table", timeout=30000)
        page.wait_for_timeout(500)
        page.screenshot(path=os.path.join(OUT, "05-knowledge.png"), full_page=True)
        print("✓ page base de connaissances")

        page.get_by_role("button", name="Utilisateurs").click()
        page.wait_for_timeout(1200)
        page.screenshot(path=os.path.join(OUT, "06-users.png"), full_page=True)
        print("✓ page utilisateurs")

        browser.close()

    failures = [item for item in failed if "favicon" not in item]
    print(f"\nerreurs JavaScript : {len(errors)}")
    for error in errors[:8]:
        print(f"  - {error}")
    print(f"requêtes échouées : {len(failures)}")
    for item in failures[:8]:
        print(f"  - {item}")
    return 1 if failures or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Scénario de bout en bout de la plateforme SmartDesk (via l'API gateway).

Prérequis : stack démarrée avec scripts/run-local.sh.
Usage : .venv/Scripts/python.exe scripts/e2e_test.py
"""
from __future__ import annotations

import os
import sys
import time
import uuid

import httpx

BASE = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8088")
AGENT = ("agent@smartdesk.io", "Agent@12345")
ADMIN = ("admin@smartdesk.io", "Admin@12345")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

checks = 0


def check(condition: bool, label: str, detail: str = "") -> None:
    global checks
    if condition:
        checks += 1
        print(f"  ✓ {label}")
    else:
        print(f"  ✗ {label} {detail}")
        raise SystemExit(1)


def login(client: httpx.Client, credentials: tuple[str, str]) -> tuple[str, dict]:
    response = client.post("/api/auth/login", json={"email": credentials[0], "password": credentials[1]})
    check(response.status_code == 200, f"connexion {credentials[0]}", response.text[:200])
    body = response.json()
    return body["token"], body["user"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def main() -> int:
    print("== SmartDesk — scénario de bout en bout ==")
    with httpx.Client(base_url=BASE, timeout=180.0) as client:
        response = client.get("/actuator/health")
        check(response.status_code == 200 and response.json().get("status") == "UP",
              "gateway opérationnel", response.text[:200])

        response = client.get("/api/tickets")
        check(response.status_code == 401, "accès sans jeton refusé (401)", str(response.status_code))

        # --- Inscription et profil ---
        email = f"e2e.{uuid.uuid4().hex[:8]}@smartdesk.io"
        registration = client.post("/api/auth/register", json={
            "email": email,
            "password": "E2ePassword@123",
            "fullName": "Utilisateur E2E",
            "department": "Qualité",
        })
        check(registration.status_code == 201, "inscription d'un collaborateur", registration.text[:200])
        collaborator_token = registration.json()["token"]
        collaborator = registration.json()["user"]

        me = client.get("/api/auth/me", headers=auth_headers(collaborator_token))
        check(me.status_code == 200 and me.json()["email"] == email, "profil /api/auth/me")

        bad_login = client.post("/api/auth/login", json={"email": email, "password": "mauvais-mot-de-passe"})
        check(bad_login.status_code == 401, "mauvais mot de passe refusé")

        # --- Assistant RAG ---
        question = "Comment réinitialiser mon mot de passe oublié ?"
        answer = client.post("/api/ai/chat", headers=auth_headers(collaborator_token),
                             json={"message": question, "user_id": collaborator["id"]})
        check(answer.status_code == 200, "appel de l'assistant RAG", answer.text[:300])
        payload = answer.json()
        check(len(payload["answer"]) > 40, "réponse non vide de l'assistant")
        check(len(payload["sources"]) >= 1, "sources retournées par le RAG")
        check("mot de passe" in payload["answer"].lower() or "sso" in payload["answer"].lower(),
              "réponse ancrée dans la base de connaissances", payload["answer"][:120])

        history = client.get(f"/api/ai/conversations/{payload['session_id']}/messages",
                             headers=auth_headers(collaborator_token))
        check(history.status_code == 200 and len(history.json()) == 2,
              "historique de conversation persisté")

        # --- Tickets ---
        ticket = client.post("/api/tickets", headers=auth_headers(collaborator_token), json={
            "title": "Connexion VPN impossible depuis le télétravail",
            "description": "Le client VPN renvoie une erreur d'authentification depuis ce matin.",
            "category": "NETWORK",
            "priority": "HIGH",
        })
        check(ticket.status_code == 201, "création d'un ticket", ticket.text[:300])
        ticket_body = ticket.json()
        check(ticket_body["reference"].startswith("TCK-"), "référence de ticket générée")

        listing = client.get("/api/tickets", headers=auth_headers(collaborator_token))
        check(listing.status_code == 200 and any(t["id"] == ticket_body["id"] for t in listing.json()),
              "le collaborateur voit son ticket")

        agent_token, agent = login(client, AGENT)
        comment = client.post(f"/api/tickets/{ticket_body['id']}/comments",
                              headers=auth_headers(agent_token),
                              json={"content": "Merci, nous vérifions le serveur d'authentification."})
        check(comment.status_code == 201, "commentaire d'un agent")

        update = client.patch(f"/api/tickets/{ticket_body['id']}", headers=auth_headers(agent_token),
                              json={"status": "IN_PROGRESS", "assignedToId": agent["id"],
                                    "assignedToName": agent["fullName"]})
        check(update.status_code == 200 and update.json()["status"] == "IN_PROGRESS",
              "prise en charge du ticket par l'agent", update.text[:200])

        stats = client.get("/api/tickets/stats", headers=auth_headers(agent_token))
        check(stats.status_code == 200 and stats.json()["totalTickets"] >= 1, "statistiques tickets")

        # --- Notifications ---
        notifications = client.get("/api/notifications", headers=auth_headers(collaborator_token))
        check(notifications.status_code == 200, "liste des notifications")
        titles = [item["title"] for item in notifications.json()]
        check(any(ticket_body["reference"] in title for title in titles),
              "notification de création reçue", str(titles[:5]))

        unread = client.get("/api/notifications/unread-count", headers=auth_headers(collaborator_token))
        check(unread.json()["count"] >= 1, "compteur de notifications non lues")

        # --- Base de connaissances ---
        content = (
            "# Procédure E2E — redémarrage du client VPN\n\n"
            "## Étapes\n"
            "1. Fermer complètement le client VPN.\n"
            "2. Relancer le service SmartDesk VPN.\n"
            "3. Se reconnecter avec ses identifiants professionnels.\n\n"
            "## Vérification\n"
            "Si l'erreur persiste, contacter le support avec la référence du ticket.\n"
        )
        uploaded = client.post("/api/kb/documents", headers=auth_headers(agent_token),
                               data={"title": "Procédure E2E redémarrage VPN", "category": "NETWORK"},
                               files={"file": ("procedure-e2e-vpn.md", content.encode("utf-8"), "text/markdown")})
        check(uploaded.status_code == 201, "import d'un document", uploaded.text[:300])
        document = uploaded.json()
        check(document["status"] == "INDEXED" and document["chunkCount"] > 0,
              "document indexé via le service IA", str(document)[:300])

        search = client.post("/api/ai/search", headers=auth_headers(agent_token),
                             json={"query": "Comment redémarrer le client VPN ?", "top_k": 3})
        check(search.status_code == 200 and len(search.json()["hits"]) >= 1,
              "recherche sémantique pgvector", search.text[:250])

        kb_stats = client.get("/api/kb/stats", headers=auth_headers(agent_token))
        check(kb_stats.status_code == 200 and kb_stats.json()["totalDocuments"] >= 1, "statistiques base de connaissances")

        # --- Administration ---
        admin_token, _ = login(client, ADMIN)

        forbidden_delete = client.delete(f"/api/kb/documents/{document['id']}",
                                         headers=auth_headers(agent_token))
        check(forbidden_delete.status_code == 403, "suppression réservée aux administrateurs")
        removed = client.delete(f"/api/kb/documents/{document['id']}", headers=auth_headers(admin_token))
        check(removed.status_code == 204, "suppression du document de test")
        users = client.get("/api/auth/users", headers=auth_headers(admin_token))
        check(users.status_code == 200 and len(users.json()) >= 2, "liste des utilisateurs (admin)")
        forbidden = client.get("/api/auth/users", headers=auth_headers(collaborator_token))
        check(forbidden.status_code == 403, "accès admin refusé à un collaborateur")

        ai_health = client.get("/api/ai/health", headers=auth_headers(admin_token))
        check(ai_health.status_code == 200 and ai_health.json()["database"], "santé du service IA")

    print(f"\n{checks} vérifications réussies — scénario de bout en bout valide.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

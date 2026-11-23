"""Scénario complet SmartDesk : CRUD, RAG, agent, notifications.

Le script crée ses propres données avec un suffixe unique, vérifie les codes HTTP
et le contenu, puis supprime/désactive ce qu'il a créé. Il est prévu pour la
stack Docker exposée sur le gateway 8088 (ou GATEWAY_URL).

Usage :
    .venv/Scripts/python.exe scripts/full_check.py
    GATEWAY_URL=http://127.0.0.1:8085 .venv/Scripts/python.exe scripts/full_check.py
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import time
import uuid

import httpx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8088").rstrip("/")
ADMIN = ("admin@smartdesk.io", "Admin@12345")
AGENT = ("agent@smartdesk.io", "Agent@12345")
COLLABORATOR = ("sara.benali@smartdesk.io", "User@12345")
CHECKED = 0
FAILED = 0


def check(condition: bool, label: str, detail: str = "") -> None:
    global CHECKED, FAILED
    if condition:
        CHECKED += 1
        print(f"  ✓ {label}")
    else:
        FAILED += 1
        print(f"  ✗ {label} {detail[:300]}")
        raise AssertionError(label)


def login(client: httpx.Client, credentials: tuple[str, str]) -> tuple[str, dict]:
    response = client.post("/api/auth/login", json={
        "email": credentials[0], "password": credentials[1],
    })
    check(response.status_code == 200, f"connexion {credentials[0]}", response.text)
    body = response.json()
    return body["token"], body["user"]


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def wait_for_notification(client: httpx.Client, token: str, ticket_id: str) -> dict:
    for _ in range(12):
        response = client.get("/api/notifications", headers=headers(token))
        check(response.status_code == 200, "liste des notifications", response.text)
        for item in response.json():
            if item.get("ticketId") == ticket_id:
                return item
        time.sleep(1)
    check(False, "notification du ticket reçue (Kafka/HTTP)")
    return {}


def cleanup(client: httpx.Client, admin: str, ticket_id: str | None,
            agent_ticket_id: str | None, document_id: str | None,
            user_id: str | None) -> None:
    print("\n  Nettoyage des données de test…")
    for label, identifier, path in (
        ("ticket CRUD", ticket_id, "/api/tickets/{}"),
        ("ticket agent", agent_ticket_id, "/api/tickets/{}"),
        ("document KB", document_id, "/api/kb/documents/{}"),
    ):
        if identifier:
            response = client.delete(path.format(identifier), headers=headers(admin))
            print(f"    - suppression {label}: HTTP {response.status_code}")
    if user_id:
        response = client.delete(f"/api/auth/users/{user_id}", headers=headers(admin))
        print(f"    - suppression utilisateur: HTTP {response.status_code}")
        if response.status_code != 204:
            response = client.patch(f"/api/auth/users/{user_id}/active",
                                    headers=headers(admin), json={"active": False})
            print(f"    - repli désactivation utilisateur: HTTP {response.status_code}")


def main() -> int:
    suffix = uuid.uuid4().hex[:8]
    email = f"check.{suffix}@smartdesk.io"
    ticket_id = agent_ticket_id = document_id = user_id = None
    admin_token = agent_token = collaborator_token = ""

    print("== SmartDesk — vérification complète ==")
    print(f"Gateway : {BASE}")
    with httpx.Client(base_url=BASE, timeout=240.0) as client:
        try:
            health = client.get("/actuator/health")
            check(health.status_code == 200 and health.json().get("status") == "UP",
                  "gateway opérationnel", health.text)
            no_token = client.get("/api/tickets")
            check(no_token.status_code == 401, "accès sans JWT refusé (401)", str(no_token.status_code))

            admin_token, admin = login(client, ADMIN)
            agent_token, agent = login(client, AGENT)
            collaborator_token, collaborator = login(client, COLLABORATOR)

            # --- Utilisateurs (C, R, U ; pas de D physique) ---
            registered = client.post("/api/auth/register", json={
                "email": email, "password": "Check@12345",
                "fullName": "Utilisateur Check", "department": "Qualité",
            })
            check(registered.status_code == 201, "inscription d'un utilisateur temporaire", registered.text)
            user = registered.json()["user"]
            user_id = user["id"]
            user_token = registered.json()["token"]

            me = client.get("/api/auth/me", headers=headers(user_token))
            check(me.status_code == 200 and me.json()["email"] == email, "lecture du profil /me", me.text)
            profile = client.patch("/api/auth/me", headers=headers(user_token),
                                   json={"fullName": "Utilisateur Check Modifié",
                                         "department": "Support"})
            check(profile.status_code == 200
                  and profile.json()["fullName"] == "Utilisateur Check Modifié",
                  "mise à jour du profil /me", profile.text)

            users = client.get("/api/auth/users", headers=headers(admin_token))
            check(users.status_code == 200 and any(u["id"] == user_id for u in users.json()),
                  "liste des utilisateurs (ADMIN)", users.text)
            forbidden = client.get("/api/auth/users", headers=headers(collaborator_token))
            check(forbidden.status_code == 403, "liste utilisateurs refusée au collaborateur", forbidden.text)

            role = client.patch(f"/api/auth/users/{user_id}/role", headers=headers(admin_token),
                                json={"role": "AGENT"})
            check(role.status_code == 200 and role.json()["role"] == "AGENT",
                  "changement de rôle (ADMIN)", role.text)
            role = client.patch(f"/api/auth/users/{user_id}/role", headers=headers(admin_token),
                                json={"role": "COLLABORATOR"})
            check(role.status_code == 200 and role.json()["role"] == "COLLABORATOR",
                  "retour au rôle COLLABORATOR", role.text)

            # --- Tickets : C, R, U, D ---
            created = client.post("/api/tickets", headers=headers(user_token), json={
                "title": f"Vérification CRUD {suffix}",
                "description": "Ticket créé par le script de validation complet.",
                "category": "SOFTWARE", "priority": "HIGH",
            })
            check(created.status_code == 201, "création d'un ticket", created.text)
            ticket = created.json()
            ticket_id = ticket["id"]
            check(ticket["reference"].startswith("TCK-"), "référence TCK générée", str(ticket))

            listing = client.get("/api/tickets", headers=headers(user_token))
            check(listing.status_code == 200 and any(t["id"] == ticket_id for t in listing.json()),
                  "le créateur voit son ticket", listing.text)
            detail = client.get(f"/api/tickets/{ticket_id}", headers=headers(user_token))
            check(detail.status_code == 200 and detail.json()["id"] == ticket_id,
                  "lecture du détail du ticket", detail.text)

            comment = client.post(f"/api/tickets/{ticket_id}/comments", headers=headers(agent_token),
                                  json={"content": "Commentaire de vérification."})
            check(comment.status_code == 201, "ajout d'un commentaire", comment.text)
            comment_id = comment.json()["id"]
            comments = client.get(f"/api/tickets/{ticket_id}/comments", headers=headers(user_token))
            check(comments.status_code == 200 and len(comments.json()) >= 1,
                  "lecture des commentaires", comments.text)
            edited = client.patch(f"/api/tickets/{ticket_id}/comments/{comment_id}",
                                  headers=headers(agent_token),
                                  json={"content": "Commentaire modifié."})
            check(edited.status_code == 200 and edited.json()["content"] == "Commentaire modifié.",
                  "modification d'un commentaire", edited.text)
            forbidden_comment = client.delete(f"/api/tickets/{ticket_id}/comments/{comment_id}",
                                              headers=headers(user_token))
            check(forbidden_comment.status_code == 403,
                  "suppression commentaire refusée au non-auteur", str(forbidden_comment.status_code))
            deleted_comment = client.delete(f"/api/tickets/{ticket_id}/comments/{comment_id}",
                                            headers=headers(agent_token))
            check(deleted_comment.status_code == 204, "suppression de son commentaire", deleted_comment.text)

            updated = client.patch(f"/api/tickets/{ticket_id}", headers=headers(agent_token), json={
                "status": "IN_PROGRESS", "priority": "MEDIUM",
                "assignedToId": agent["id"], "assignedToName": agent["fullName"],
            })
            check(updated.status_code == 200 and updated.json()["status"] == "IN_PROGRESS",
                  "mise à jour statut/priorité/assignation (AGENT)", updated.text)
            stats = client.get("/api/tickets/stats", headers=headers(agent_token))
            check(stats.status_code == 200 and stats.json()["totalTickets"] >= 1,
                  "statistiques tickets", stats.text)

            # --- Notifications : R + U (pas de D) ---
            notification = wait_for_notification(client, user_token, ticket_id)
            check(bool(notification.get("id")), "notification liée au ticket", str(notification))
            unread = client.get("/api/notifications/unread-count", headers=headers(user_token))
            check(unread.status_code == 200 and unread.json()["count"] >= 1,
                  "compteur de non-lues", unread.text)
            read_one = client.patch(f"/api/notifications/{notification['id']}/read",
                                    headers=headers(user_token))
            check(read_one.status_code == 200 and read_one.json()["read"] is True,
                  "marquage d'une notification lue", read_one.text)
            read_all = client.patch("/api/notifications/read-all", headers=headers(user_token))
            check(read_all.status_code == 200, "marquage de toutes les notifications lues", read_all.text)
            deleted_notification = client.delete(f"/api/notifications/{notification['id']}",
                                                 headers=headers(user_token))
            check(deleted_notification.status_code == 204, "suppression d'une notification", deleted_notification.text)
            deleted_all = client.delete("/api/notifications", headers=headers(user_token))
            check(deleted_all.status_code == 204, "suppression de toutes les notifications", deleted_all.text)
            empty_notifications = client.get("/api/notifications", headers=headers(user_token))
            check(empty_notifications.status_code == 200 and empty_notifications.json() == [],
                  "liste de notifications vidée", empty_notifications.text)

            # --- Base de connaissances : C, R, download, reindex, D ---
            content = (
                f"# Procédure de vérification {suffix}\n\n"
                "Pour redémarrer le client VPN, fermer l'application puis la relancer.\n"
                "En cas d'échec, ouvrir un ticket avec la référence du poste.\n"
            )
            uploaded = client.post("/api/kb/documents", headers=headers(agent_token),
                                   data={"title": f"Document Check {suffix}", "category": "NETWORK"},
                                   files={"file": (f"check-{suffix}.md", content.encode(), "text/markdown")})
            check(uploaded.status_code == 201, "import d'un document KB", uploaded.text)
            document = uploaded.json()
            document_id = document["id"]
            check(document["status"] == "INDEXED" and document["chunkCount"] > 0,
                  "document indexé par le service IA", str(document))

            docs = client.get("/api/kb/documents", headers=headers(agent_token))
            check(docs.status_code == 200 and any(d["id"] == document_id for d in docs.json()),
                  "liste des documents KB", docs.text)
            doc_detail = client.get(f"/api/kb/documents/{document_id}", headers=headers(agent_token))
            check(doc_detail.status_code == 200, "lecture des métadonnées du document", doc_detail.text)
            download = client.get(f"/api/kb/documents/{document_id}/download",
                                  headers=headers(agent_token))
            check(download.status_code == 200 and len(download.content) > 0,
                  "téléchargement du document", str(download.status_code))
            reindexed = client.post(f"/api/kb/documents/{document_id}/reindex",
                                    headers=headers(agent_token))
            check(reindexed.status_code == 200, "réindexation du document", reindexed.text)
            metadata = client.patch(f"/api/kb/documents/{document_id}",
                                    headers=headers(agent_token),
                                    json={"title": f"Document Check {suffix} v2",
                                          "category": "SOFTWARE"})
            check(metadata.status_code == 200
                  and metadata.json()["title"].endswith("v2")
                  and metadata.json()["category"] == "SOFTWARE",
                  "modification des métadonnées KB", metadata.text)
            kb_stats = client.get("/api/kb/stats", headers=headers(agent_token))
            check(kb_stats.status_code == 200 and kb_stats.json()["totalDocuments"] >= 1,
                  "statistiques KB", kb_stats.text)

            # --- RAG ---
            rag = client.post("/api/ai/chat", headers=headers(user_token), json={
                "message": "Comment réinitialiser mon mot de passe oublié ?",
                "user_id": user_id,
            })
            check(rag.status_code == 200, "chat RAG", rag.text[:500])
            rag_body = rag.json()
            check(len(rag_body.get("answer", "")) > 40, "réponse RAG non vide", str(rag_body)[:300])
            check(len(rag_body.get("sources", [])) >= 1, "sources RAG retournées", str(rag_body)[:300])
            history = client.get(f"/api/ai/conversations/{rag_body['session_id']}/messages",
                                 headers=headers(user_token))
            check(history.status_code == 200 and len(history.json()) == 2,
                  "historique de conversation persisté", history.text)
            conversations = client.get("/api/ai/conversations", headers=headers(user_token),
                                       params={"user_id": user_id})
            check(conversations.status_code == 200
                  and any(item["id"] == rag_body["session_id"] for item in conversations.json()),
                  "liste des conversations IA", conversations.text)
            deleted_conversation = client.delete(
                f"/api/ai/conversations/{rag_body['session_id']}",
                headers=headers(user_token), params={"user_id": user_id})
            check(deleted_conversation.status_code == 204, "suppression de la conversation", deleted_conversation.text)
            conversations = client.get("/api/ai/conversations", headers=headers(user_token),
                                       params={"user_id": user_id})
            check(conversations.status_code == 200
                  and all(item["id"] != rag_body["session_id"] for item in conversations.json()),
                  "conversation supprimée absente", conversations.text)

            search = client.post("/api/ai/search", headers=headers(agent_token),
                                 json={"query": "Comment redémarrer le client VPN ?", "top_k": 3})
            check(search.status_code == 200 and len(search.json().get("hits", [])) >= 1,
                  "recherche sémantique pgvector", search.text[:300])

            # --- Agent : function calling réel + suppression du ticket créé ---
            agent_chat = client.post("/api/ai/agent/chat", headers=headers(agent_token), json={
                "message": f"Crée un ticket urgent intitulé AgentCheck {suffix} pour un écran bleu."
            })
            check(agent_chat.status_code == 200, "chat agent", agent_chat.text[:500])
            agent_body = agent_chat.json()
            check(agent_body.get("action_taken") == "create_ticket",
                  "l'agent a exécuté create_ticket", str(agent_body)[:400])
            match = re.search(r"TCK-[A-F0-9]+", str(agent_body.get("tool_result", "")))
            check(bool(match), "référence du ticket créé par l'agent", str(agent_body)[:400])
            reference = match.group(0)
            found = client.get("/api/tickets", headers=headers(admin_token), params={"q": reference})
            check(found.status_code == 200 and len(found.json()) == 1,
                  f"ticket agent {reference} retrouvé", found.text[:300])
            agent_ticket_id = found.json()[0]["id"]

            deleted = client.delete(f"/api/tickets/{ticket_id}", headers=headers(admin_token))
            check(deleted.status_code == 204, "suppression du ticket CRUD (ADMIN)", deleted.text)
            gone = client.get(f"/api/tickets/{ticket_id}", headers=headers(admin_token))
            check(gone.status_code == 404, "ticket supprimé absent (404)", str(gone.status_code))
            ticket_id = None

            deleted_doc = client.delete(f"/api/kb/documents/{document_id}", headers=headers(admin_token))
            check(deleted_doc.status_code == 204, "suppression du document (ADMIN)", deleted_doc.text)
            gone_doc = client.get(f"/api/kb/documents/{document_id}", headers=headers(admin_token))
            check(gone_doc.status_code == 404, "document supprimé absent (404)", str(gone_doc.status_code))
            document_id = None

            deleted_user = client.delete(f"/api/auth/users/{user_id}", headers=headers(admin_token))
            check(deleted_user.status_code == 204, "suppression de l'utilisateur (ADMIN)", deleted_user.text)
            login_deleted = client.post("/api/auth/login", json={
                "email": email, "password": "Check@12345",
            })
            check(login_deleted.status_code == 401, "connexion refusée après suppression", str(login_deleted.status_code))
            user_id = None

            print(f"\n{CHECKED} vérifications réussies, {FAILED} échec(s).")
            return 0
        except Exception as exc:
            print(f"\n✗ ÉCHEC : {exc}")
            print(f"{CHECKED} vérifications réussies, {FAILED} échec(s).")
            return 1
        finally:
            if admin_token:
                cleanup(client, admin_token, ticket_id, agent_ticket_id, document_id, user_id)


if __name__ == "__main__":
    sys.exit(main())

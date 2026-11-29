# 11 — Référence API

## 1. Principes

- **Base URL** : `http://localhost:8088` (Docker) ou `http://localhost:8085` (local).
- Toutes les routes passent par le gateway, sauf mention « service direct ».
- Authentification : `Authorization: Bearer <jwt>`.
- Le gateway **écrase** les en-têtes `X-User-*` : un client ne peut pas usurper une
  identité.
- Les corps sont en JSON, sauf les uploads (`multipart/form-data`).
- Les dates sont en ISO-8601 UTC.

```mermaid
flowchart LR
    C["Client"] -->|"Bearer JWT"| G["Gateway"]
    G -->|"X-User-Id · Role"| S["Service"]
    S -->|"JSON"| G
    G -->|"JSON"| C
```

---

## 2. Erreurs

Format uniforme :

```json
{
  "timestamp": "2026-11-27T21:57:53Z",
  "status": 400,
  "error": "Bad Request",
  "message": "Catégorie invalide : INVALIDE",
  "path": "/api/tickets"
}
```

| Code | Signification |
|---|---|
| `200` | Succès |
| `201` | Ressource créée |
| `202` | Demande acceptée (reset) |
| `204` | Succès sans contenu |
| `400` | Validation, enum invalide |
| `401` | Jeton absent, invalide ou expiré |
| `403` | Rôle insuffisant, ressource d'autrui |
| `404` | Ressource introuvable |
| `409` | Conflit (email déjà utilisé) |
| `413` | Fichier trop volumineux |
| `422` | Corps non parsable (FastAPI) |
| `500` | Erreur interne |
| `502` | Fournisseur LLM a refusé |
| `503` | Dépendance indisponible |

---

## 3. Authentification

| Méthode | Route | Accès | Description |
|---|---|---|---|
| POST | `/api/auth/register` | public | Créer un compte |
| POST | `/api/auth/login` | public | Obtenir un JWT |
| POST | `/api/auth/password-reset/request` | public | Demander un reset |
| POST | `/api/auth/password-reset/confirm` | public | Confirmer avec le jeton |
| GET | `/api/auth/me` | authentifié | Profil courant |
| PATCH | `/api/auth/me` | authentifié | Modifier nom/département |
| GET | `/api/auth/users` | ADMIN | Lister les utilisateurs |
| PATCH | `/api/auth/users/{id}/role` | ADMIN | Changer le rôle |
| PATCH | `/api/auth/users/{id}/active` | ADMIN | Activer/désactiver |
| DELETE | `/api/auth/users/{id}` | ADMIN | Supprimer |
| GET | `/api/auth/stats` | ADMIN | Statistiques |
| GET | `/api/auth/internal/users/{id}` | interne | Lecture par un service |

**Exemple — login**

```bash
TOKEN=$(curl -s -X POST http://localhost:8088/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"agent@smartdesk.io","password":"Agent@12345"}' | jq -r .token)
```

**Exemple — reset**

```bash
curl -s -X POST http://localhost:8088/api/auth/password-reset/request \
  -H 'Content-Type: application/json' \
  -d '{"email":"sara.benali@smartdesk.io"}'
```

---

## 4. Tickets

| Méthode | Route | Accès | Description |
|---|---|---|---|
| POST | `/api/tickets` | authentifié | Créer un ticket |
| GET | `/api/tickets` | authentifié | Lister (filtré par rôle) |
| GET | `/api/tickets/stats` | AGENT/ADMIN | Statistiques |
| GET | `/api/tickets/{id}` | auteur ou support | Détail |
| PATCH | `/api/tickets/{id}` | support, ou clôture par l'auteur | Mettre à jour |
| GET | `/api/tickets/{id}/comments` | auteur ou support | Lister les commentaires |
| POST | `/api/tickets/{id}/comments` | auteur ou support | Ajouter un commentaire |
| PATCH | `/api/tickets/{id}/comments/{commentId}` | auteur | Modifier |
| DELETE | `/api/tickets/{id}/comments/{commentId}` | auteur ou ADMIN | Supprimer |
| POST | `/api/tickets/{id}/attachments` | auteur ou support | Uploader (≤ 10 Mo) |
| GET | `/api/tickets/{id}/attachments` | auteur ou support | Lister |
| GET | `/api/tickets/{id}/attachments/{attachmentId}` | auteur ou support | Télécharger |
| DELETE | `/api/tickets/{id}/attachments/{attachmentId}` | propriétaire ou support | Supprimer |
| DELETE | `/api/tickets/{id}` | ADMIN | Supprimer |

**Filtres de liste** : `status`, `priority`, `q`, `assignedToMe`.

**Exemple — créer**

```bash
curl -s -X POST http://localhost:8088/api/tickets \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{
    "title": "VPN HS",
    "description": "accès distant impossible",
    "category": "NETWORK",
    "priority": "HIGH"
  }'
```

**Enum invalide → 400**

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://localhost:8088/api/tickets \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"x","description":"y","category":"INVALIDE"}'
# 400
```

---

## 5. Base de connaissances

| Méthode | Route | Accès | Description |
|---|---|---|---|
| POST | `/api/kb/documents` | AGENT/ADMIN | Importer (multipart) |
| GET | `/api/kb/documents` | authentifié | Lister |
| GET | `/api/kb/documents/{id}` | authentifié | Métadonnées |
| PATCH | `/api/kb/documents/{id}` | AGENT/ADMIN | Titre/catégorie |
| GET | `/api/kb/documents/{id}/download` | authentifié | Télécharger l'original |
| POST | `/api/kb/documents/{id}/reindex` | AGENT/ADMIN | Réindexer |
| DELETE | `/api/kb/documents/{id}` | ADMIN | Supprimer |
| GET | `/api/kb/stats` | authentifié | Statistiques |

**Exemple — import**

```bash
curl -s -X POST http://localhost:8088/api/kb/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F 'file=@procédure_vpn.pdf' \
  -F 'title=Procédure VPN' \
  -F 'category=RESEAU'
```

---

## 6. Notifications

| Méthode | Route | Accès | Description |
|---|---|---|---|
| POST | `/api/notifications/internal` | `INTERNAL_TOKEN` | Création interne |
| GET | `/api/notifications?limit=50` | authentifié | Lister les siennes |
| GET | `/api/notifications/unread-count` | authentifié | Compteur |
| PATCH | `/api/notifications/{id}/read` | propriétaire | Marquer lue |
| PATCH | `/api/notifications/read-all` | authentifié | Tout marquer lu |
| DELETE | `/api/notifications/{id}` | propriétaire | Supprimer |
| DELETE | `/api/notifications` | authentifié | Tout supprimer |

---

## 7. Assistant IA

| Méthode | Route | Accès | Description |
|---|---|---|---|
| GET | `/api/ai/health` | service direct (public) | État DB, LLM, embeddings |
| GET | `/api/ai/ready` | service direct | Readiness (DB + modèle) |
| POST | `/api/ai/ingest` | interne | Ingestion (appelée par KB) |
| POST | `/api/ai/search` | via gateway | Recherche avec trace |
| POST | `/api/ai/chat` | via gateway | Réponse JSON |
| POST | `/api/ai/chat/stream` | via gateway | Réponse SSE |
| POST | `/api/ai/agent/chat` | via gateway | Agent + outils |
| POST | `/api/ai/tickets/suggest` | via gateway | Suggestion pour un ticket |
| GET | `/api/ai/conversations?user_id=` | via gateway | Lister les conversations |
| DELETE | `/api/ai/conversations/{id}?user_id=` | via gateway | Supprimer |
| GET | `/api/ai/conversations/{id}/messages` | via gateway | Historique |
| PATCH | `/api/ai/documents/{doc_id}` | via gateway | Métadonnées |
| DELETE | `/api/ai/documents/{doc_id}` | via gateway | Retirer de l'index |
| GET | `/api/ai/stats` | via gateway | Statistiques du corpus |
| GET | `/api/ai/roi/summary` | via gateway | Totaux FinOps + modèle |
| GET | `/api/ai/roi/daily?days=30` | via gateway | Série quotidienne |
| POST | `/api/ai/feedback` | via gateway | Feedback `-1` / `+1` |
| POST | `/api/ai/classify` | via gateway | Catégorie suggérée |

### 7.1 Chat

```bash
curl -s -X POST http://localhost:8088/api/ai/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message":"Comment se connecter au VPN ?"}' | jq '{answer, sources}'
```

Réponse :

```json
{
  "request_id": "…",
  "session_id": "…",
  "answer": "Pour vous connecter au VPN, … [S1]",
  "sources": [
    {
      "doc_id": "…",
      "title": "Procédure VPN",
      "category": "RESEAU",
      "chunk_index": 2,
      "score": 0.83,
      "excerpt": "…"
    }
  ],
  "provider": "ollama:mxbai-embed-large",
  "model": "qwen:latest",
  "latency_ms": 1840,
  "used_llm": true,
  "grounded": true,
  "strategy": "advanced",
  "rewritten_query": "connexion VPN accès distant MFA",
  "timings": { "rewrite_ms": 4200, "retrieval_ms": 310, "rerank_ms": 4, "total_ms": 4514 }
}
```

### 7.2 Streaming

```bash
curl -N -X POST http://localhost:8000/api/ai/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"message":"Comment se connecter au VPN ?"}'
```

```text
event: meta
data: {"type":"meta","sources":[…],"session_id":"…"}

event: token
data: {"type":"token","text":"Pour"}

event: done
data: {"type":"done","answer":"…","used_llm":true,"latency_ms":1840}
```

### 7.3 Agent

```bash
curl -s -X POST http://localhost:8088/api/ai/agent/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message":"Mon écran est cassé, crée un ticket urgent."}' | jq
```

Réponse :

```json
{
  "answer": "J'ai créé le ticket TCK-20261127-AB12 (priorité URGENT).",
  "action_taken": "create_ticket",
  "actions": [{ "tool": "create_ticket", "result": "✅ SUCCÈS : ticket …" }],
  "tool_result": "✅ SUCCÈS : ticket …",
  "model": "qwen2.5-coder:1.5b"
}
```

### 7.4 Classifieur

```bash
curl -s -X POST http://localhost:8088/api/ai/classify \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"subject":"VPN ne se connecte plus","description":"accès distant impossible"}' | jq
```

```json
{
  "category": "RESEAU",
  "confidence": 0.81,
  "abstained": false,
  "requires_human_validation": true,
  "source": "ml:champion"
}
```

### 7.5 Feedback

```bash
curl -s -X POST http://localhost:8088/api/ai/feedback \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"request_id":"…","rating":1,"comment":"clair","user_id":"…"}'
```

---

## 8. Routes internes

| Route | Protection | Usage |
|---|---|---|
| `GET /api/auth/internal/users/{id}` | réseau interne | Lecture d'un utilisateur |
| `POST /api/notifications/internal` | `INTERNAL_TOKEN` | Création d'une notification |
| `POST /api/ai/ingest` | réseau interne | Ingestion documentaire |
| `POST /api/ai/tickets/suggest` | réseau interne | Suggestion pour un ticket |
| `GET /actuator/health` | public | Sonde |
| `GET /api/ai/health` | public (service) | Sonde IA |

Le gateway **bloque** explicitement `/api/auth/internal/**`.

---

## 9. OpenAPI

| Service | URL |
|---|---|
| auth | `http://localhost:8081/swagger-ui.html` |
| tickets | `http://localhost:8082/swagger-ui.html` |
| base de connaissances | `http://localhost:8083/swagger-ui.html` |
| notifications | `http://localhost:8084/swagger-ui.html` |
| gateway | `http://localhost:8088/swagger-ui.html` |
| IA (FastAPI) | `http://localhost:8001/docs` |

---

## 10. Limites de l'API

- **Pas de pagination** : les listes renvoient tout (suffisant pour la démo).
- **Pas de versionnement d'URL** (`/v1`) : le contrat est stable, mais non versionné.
- **Pas de rate limiting** : à ajouter en production.
- **Pas de webhooks** sortants.
- **Pas de GraphQL** : REST uniquement.

# 12 — Sécurité

## 1. Modèle de confiance

```mermaid
flowchart LR
    U["Navigateur"] -->|"1. JWT Bearer"| G["API Gateway"]
    G -->|"2. Vérifie HS256"| G
    G -->|"3. Écrase X-User-*"| S["Service métier"]
    S -->|"4. Lit l'identité<br/>dans les en-têtes"| S
    S -->|"5. INTERNAL_TOKEN"| I["Service interne"]
    AI["Service IA"] -->|"6. Clé LLM<br/>côté serveur"| L["Fournisseur LLM"]
```

**Principe** : un seul composant vérifie le jeton. Les services font confiance aux
en-têtes **parce qu'ils ne sont pas exposés** et que le gateway les réécrit
systématiquement.

---

## 2. Authentification

| Élément | Choix |
|---|---|
| Algorithme | HS256 (secret partagé) |
| Émission | `auth-service` |
| Vérification | `api-gateway` |
| Durée de vie | 24 h (`JWT_TTL_SECONDS`) |
| Claims | `sub`, `email`, `name`, `role`, `department` |
| Stockage client | `localStorage` (démo) |
| Mots de passe | BCrypt |
| Reset | jeton haché, expiration, usage unique |

```mermaid
sequenceDiagram
    participant C as Client
    participant A as auth-service
    participant G as Gateway
    C->>A: login
    A->>A: BCrypt.matches
    A-->>C: JWT signé HS256
    C->>G: Authorization: Bearer JWT
    G->>G: parse + vérification signature
    G->>G: suppression des X-User-* du client
    G->>G: injection des claims
    G-->>C: réponse
```

**Pourquoi HS256 et pas RS256 ?** Le projet a un seul émetteur et un seul vérificateur,
sur un périmètre fermé. HS256 est plus simple à déployer. En production multi-équipes,
RS256 avec rotation de clés serait préférable.

---

## 3. Autorisation

### 3.1 Rôles

| Rôle | Portée |
|---|---|
| `COLLABORATOR` | Ses tickets, la base en lecture, l'assistant |
| `AGENT` | Tous les tickets, import/réindexation, ROI |
| `ADMIN` | Tout, y compris utilisateurs et suppressions |

### 3.2 Contrôles

| Contrôle | Où | Exemple |
|---|---|---|
| Rôle requis | Contrôleur | `GET /api/auth/users` → ADMIN |
| Propriété | Service | Un collaborateur ne lit que ses tickets |
| Cloisonnement des listes | Repository | Filtre par `createdById` |
| Suppression | Contrôleur | `DELETE /api/tickets/{id}` → ADMIN |
| Route interne | Gateway | `/api/auth/internal/**` bloqué |
| Jeton interne | Contrôleur | `INTERNAL_TOKEN` pour les notifications |

```mermaid
flowchart TD
    R["Requête"] --> A{"Authentifié ?"}
    A -->|"non"| E401["401"]
    A -->|"oui"| RO{"Rôle suffisant ?"}
    RO -->|"non"| E403["403"]
    RO -->|"oui"| OW{"Propriétaire ou support ?"}
    OW -->|"non"| E403
    OW -->|"oui"| OK["Traitement"]
```

**Point important** : le rôle vient du **jeton**, jamais d'un champ du corps. Un client ne
peut pas s'auto-promouvoir en ajoutant `"role": "ADMIN"`.

---

## 4. Secrets

| Secret | Utilisé par | Rotation |
|---|---|---|
| `JWT_SECRET` | auth-service, gateway | Changer les deux + redémarrer → tous les jetons sont invalidés |
| `INTERNAL_TOKEN` | ticket-service, notification-service | Changer les deux + redémarrer |
| `POSTGRES_PASSWORD` | Tous | Changer le mot de passe + `SPRING_DATASOURCE_PASSWORD` |
| `LLM_API_KEY` / `GROQ_API_KEY` | Service IA | Révoquer puis régénérer côté fournisseur |
| `MAIL_PASSWORD` | auth-service | Rotation SMTP |

**Règles**

- `.env` n'est **jamais** commité (`.gitignore`).
- `.env.example` documente les variables sans valeur réelle.
- Aucune clé n'est exposée au frontend : le navigateur ne parle qu'au gateway.
- Les valeurs par défaut des `application.yml` sont des **replis de développement**
  explicitement non-production.

```bash
# Générer un secret fort
openssl rand -hex 32

# Vérifier qu'aucun secret n'est suivi par git
git ls-files | grep -E '\.env$' || echo "aucun .env suivi"
```

---

## 5. Sécurité des entrées

| Surface | Contrôle |
|---|---|
| Upload KB | 20 Mo max, extensions contrôlées, extraction texte |
| Pièces jointes | 10 Mo max, types contrôlés, stockage hors webroot |
| Champs texte | Validation Jakarta (`@NotBlank`, `@Size`) |
| Enums | 400 explicite, jamais 500 |
| JSON | Pydantic côté IA, Jackson côté Java |
| Chemins de fichiers | Noms stockés générés, pas de concaténation utilisateur |
| Requêtes SQL | Paramétrées (`%s`, JPA) |

**Pas de `eval`, pas de shell, pas de désérialisation Java native.** Les fichiers ne sont
jamais servis directement par le serveur web : le téléchargement passe par un contrôleur
qui vérifie l'accès.

---

## 6. Sécurité LLM

| Risque | Réponse |
|---|---|
| **Injection de prompt** | Le prompt système interdit de sortir du contexte ; les outils sont une liste fermée (`create_ticket`) |
| **Hallucination** | Réponse fondée sur des extraits + citation obligatoire |
| **Fuite de données** | Seul le contexte extrait est envoyé ; pas de corpus complet |
| **Clé exposée** | Clé lue côté serveur, jamais renvoyée par l'API |
| **Coût incontrôlé** | Tokens bornés (`max_tokens`), journalisation, disjoncteur |
| **Fournisseur compromis** | Bascule possible, pas de dépendance unique |
| **Prompt stocké** | Volontairement absent de `llm_calls` |

**Limite honnête** : il n'y a pas de filtre anti-injection avancé (type NeMo Guardrails).
Le périmètre des outils est volontairement minuscule, ce qui réduit fortement la surface.

---

## 7. Modèle de menaces

| Menace | Vecteur | Impact | Mitigation | Statut |
|---|---|---|---|---|
| Usurpation d'identité | En-têtes `X-User-*` forgés | Élevé | Gateway écrase les en-têtes | ✅ |
| Vol de jeton | XSS | Élevé | Pas de HTML injecté, CSP à ajouter | ⚠️ |
| Élévation de privilèges | Champ `role` dans le corps | Élevé | Rôle issu du jeton | ✅ |
| Accès horizontal | IDOR sur `/tickets/{id}` | Moyen | Vérification de propriété | ✅ |
| Injection SQL | Paramètres | Élevé | Requêtes paramétrées | ✅ |
| Upload malveillant | Fichier exécutable | Moyen | Types contrôlés, stockage isolé | ✅ |
| Déni de service | Uploads volumineux | Moyen | Limites 10/20 Mo, timeouts | ⚠️ |
| Fuite de secrets | `.env` commité | Élevé | `.gitignore`, audit | ✅ |
| Interception réseau | HTTP en local | Moyen | HTTPS en production | ⚠️ |
| Rejeu Kafka | Redélivrance | Faible | Idempotence `eventId` | ✅ |
| Prompt injection | Question malveillante | Moyen | Outils fermés, pas d'exécution | ⚠️ |
| Dépendance vulnérable | CVE | Moyen | `pip-audit`, `npm audit`, Trivy | ✅ |

Légende : ✅ traité · ⚠️ partiellement traité ou dépendant du déploiement.

---

## 8. RGPD et données personnelles

| Principe | Application |
|---|---|
| **Minimisation** | Seuls email, nom, département sont stockés |
| **Finalité** | Support informatique, pas de profilage marketing |
| **Droit d'accès** | Un utilisateur voit son profil et ses conversations |
| **Droit à l'effacement** | Suppression de compte, purge des conversations |
| **Sécurité** | BCrypt, JWT, cloisonnement, secrets hors dépôt |
| **Transparence** | Documentation des flux vers le fournisseur LLM |

```bash
# Simulation (aucune écriture)
python scripts/rgpd_purge.py

# Application
python scripts/rgpd_purge.py --apply
```

**Ce qui n'est pas envoyé à un LLM distant** : la base complète, les mots de passe, les
identités. Seuls la question et les extraits pertinents le sont.

---

## 9. Limites et recommandations

1. **mTLS** entre services en production (aujourd'hui : réseau Docker + en-têtes).
2. **Rate limiting** sur le login et les endpoints IA.
3. **CSP** stricte côté frontend, jetons en cookie `HttpOnly` plutôt qu'en `localStorage`.
4. **Rotation des clés** automatisée (Vault, secrets Kubernetes scellés).
5. **Audit trail** des actions administratives (partiellement présent via `AuditRecorder`).
6. **Tests d'intrusion** et **scan d'images** en CI (Trivy est déjà branché).
7. **Politique de rétention** formalisée par type de donnée.

## 10. Résumé

La sécurité de SmartDesk est **cohérente avec son périmètre** : un point d'entrée unique,
une identité signée et propagée, des rôles vérifiés côté serveur, des secrets hors du
code, des uploads bornés et des dépendances auditées. Les manques (mTLS, rate limiting,
CSP) sont connus et documentés — ils ne sont pas cachés derrière une promesse de
« sécurité enterprise ».

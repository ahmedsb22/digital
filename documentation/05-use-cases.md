# 05 — Cas d'utilisation

## 1. Acteurs

| Acteur | Description | Droits |
|---|---|---|
| **Collaborateur** | Employé qui rencontre un problème informatique | Lire la base, interroger l'assistant, créer et suivre ses tickets, commenter, lire ses notifications |
| **Agent de support** | Technicien qui traite les demandes | Tout ce que fait le collaborateur + voir tous les tickets, affecter, changer statut/priorité, importer et réindexer des documents, consulter le ROI |
| **Administrateur** | Responsable de la plateforme | Tout + gérer les utilisateurs et les rôles, supprimer tickets et documents |
| **Assistant IA** | Acteur système | Lire le corpus, produire des réponses, classifier, créer un ticket via une identité technique |
| **Système de notification** | Acteur système | Consommer les événements et créer des notifications |
| **Exploitant** | Acteur technique | Déployer, superviser, restaurer |
| **Data / ML engineer** | Acteur technique | Entraîner, évaluer, promouvoir le modèle |

## 2. Diagramme de cas d'utilisation

> Représentation UML-style en Mermaid : les acteurs sont à gauche et à droite, les cas
> d'utilisation au centre. Les liens indiquent qui déclenche quoi.

```mermaid
flowchart LR
    COL(["Collaborateur"])
    AG(["Agent de support"])
    AD(["Administrateur"])
    AI(["Assistant IA"])
    SYS(["Système"])

    subgraph UC["SmartDesk"]
        U1["UC-01 S'authentifier"]
        U2["UC-02 Gérer son profil"]
        U3["UC-03 Créer un ticket"]
        U4["UC-04 Suivre ses tickets"]
        U5["UC-05 Interroger l'assistant"]
        U6["UC-06 Créer un ticket via l'agent"]
        U7["UC-07 Commenter un ticket"]
        U8["UC-08 Traiter un ticket"]
        U9["UC-09 Importer un document"]
        U10["UC-10 Réindexer un document"]
        U11["UC-11 Consulter la base"]
        U12["UC-12 Gérer les utilisateurs"]
        U13["UC-13 Supprimer un ticket"]
        U14["UC-14 Supprimer un document"]
        U15["UC-15 Consulter le ROI"]
        U16["UC-16 Classifier un ticket"]
        U17["UC-17 Recevoir une notification"]
        U18["UC-18 Réinitialiser son mot de passe"]
    end

    COL --> U1
    COL --> U2
    COL --> U3
    COL --> U4
    COL --> U5
    COL --> U6
    COL --> U7
    COL --> U11
    COL --> U17
    COL --> U18

    AG --> U1
    AG --> U8
    AG --> U9
    AG --> U10
    AG --> U11
    AG --> U15
    AG --> U16
    AG --> U17

    AD --> U12
    AD --> U13
    AD --> U14
    AD --> U15

    AI --> U5
    AI --> U6
    AI --> U16

    SYS --> U17
```

## 3. Fiches détaillées

### UC-01 — S'authentifier

| Champ | Valeur |
|---|---|
| **Acteurs** | Collaborateur, Agent, Administrateur |
| **Objectif** | Obtenir un JWT valide |
| **Préconditions** | Compte existant et actif |
| **Déclencheur** | Soumission du formulaire de connexion |
| **Scénario nominal** | 1. Saisie email/mot de passe. 2. Vérification BCrypt. 3. Génération JWT. 4. Retour du profil. |
| **Alternatives** | Mot de passe erroné → 401 ; compte désactivé → 403 |
| **Postconditions** | Token stocké côté client, session ouverte |
| **Règles** | HS256, expiration 24 h, en-têtes `X-User-*` écrasés par le gateway |

### UC-02 — Gérer son profil

| Champ | Valeur |
|---|---|
| **Acteurs** | Tous les utilisateurs authentifiés |
| **Objectif** | Mettre à jour nom et département |
| **Scénario nominal** | `PATCH /api/auth/me` avec `fullName`, `department` |
| **Postconditions** | Profil mis à jour, réponse sans hash de mot de passe |
| **Règles** | Validation de longueur ; email et rôle non modifiables par l'utilisateur |

### UC-03 — Créer un ticket

| Champ | Valeur |
|---|---|
| **Acteurs** | Collaborateur |
| **Objectif** | Déclarer un incident |
| **Préconditions** | Authentifié |
| **Scénario nominal** | 1. Saisie titre/description. 2. Suggestion ML optionnelle. 3. Validation. 4. Création. 5. Notification. |
| **Alternatives** | Catégorie invalide → 400 ; IA HS → ticket créé sans suggestion |
| **Postconditions** | Ticket `OPEN` avec référence unique |
| **Règles** | L'auteur est déduit des en-têtes, jamais du corps |

### UC-04 — Suivre ses tickets

| Champ | Valeur |
|---|---|
| **Acteurs** | Collaborateur |
| **Objectif** | Voir l'état de ses demandes |
| **Scénario nominal** | `GET /api/tickets` filtré par rôle, puis détail et commentaires |
| **Règles** | Un collaborateur ne voit que ses tickets ; un agent voit tout |

### UC-05 — Interroger l'assistant

| Champ | Valeur |
|---|---|
| **Acteurs** | Collaborateur, Agent |
| **Objectif** | Obtenir une réponse fondée sur les documents |
| **Préconditions** | Corpus indexé |
| **Scénario nominal** | 1. Question. 2. Réécriture. 3. Recherche. 4. Rerank. 5. Génération citée. 6. Persistance. |
| **Alternatives** | Aucun hit → message + ticket ; LLM HS → extrait |
| **Postconditions** | Message assistant + sources dans `chat_messages` |
| **Règles** | Réponse uniquement à partir du contexte, citation obligatoire |

### UC-06 — Créer un ticket via l'agent

| Champ | Valeur |
|---|---|
| **Acteurs** | Collaborateur, Assistant IA |
| **Objectif** | Transformer une phrase en ticket réel |
| **Préconditions** | Modèle avec capacité `tools`, `ticket-service` joignable |
| **Scénario nominal** | 1. Message. 2. Le LLM appelle `create_ticket`. 3. Exécution HTTP. 4. Reformulation. |
| **Alternatives** | Outil inconnu → erreur ; service HS → message d'échec |
| **Postconditions** | Ticket réel, référence non inventée |
| **Règles** | Boucle bornée à 3 tours, identité technique `AGENT` |

### UC-07 — Commenter un ticket

| Champ | Valeur |
|---|---|
| **Acteurs** | Collaborateur (son ticket), Agent, Admin |
| **Objectif** | Ajouter une information |
| **Scénario nominal** | `POST /api/tickets/{id}/comments` |
| **Règles** | Commentaires modifiables par leur auteur, supprimables par l'auteur ou un admin |

### UC-08 — Traiter un ticket

| Champ | Valeur |
|---|---|
| **Acteurs** | Agent, Admin |
| **Objectif** | Affecter, changer statut/priorité, résoudre |
| **Scénario nominal** | 1. Prise en charge. 2. Commentaire. 3. Note de résolution. 4. `RESOLVED`. |
| **Alternatives** | Collaborateur → 403 |
| **Postconditions** | Statut cohérent, notification au demandeur |

### UC-09 — Importer un document

| Champ | Valeur |
|---|---|
| **Acteurs** | Agent, Admin |
| **Objectif** | Enrichir la base de connaissances |
| **Préconditions** | Rôle support |
| **Scénario nominal** | Upload → stockage → ingestion → chunks → `INDEXED` |
| **Alternatives** | Format invalide → 400 ; IA HS → `FAILED` |
| **Postconditions** | Document interrogeable par l'assistant |

### UC-10 — Réindexer un document

| Champ | Valeur |
|---|---|
| **Acteurs** | Agent, Admin |
| **Objectif** | Recalculer les embeddings après un changement de modèle |
| **Scénario nominal** | `POST /api/kb/documents/{id}/reindex` |
| **Règles** | Upsert par `doc_id`, aucune duplication de chunks |

### UC-11 — Consulter la base

| Champ | Valeur |
|---|---|
| **Acteurs** | Tous les authentifiés |
| **Objectif** | Voir les documents et leurs métadonnées |
| **Scénario nominal** | Liste, détail, téléchargement de l'original |
| **Règles** | Le téléchargement ne expose pas le chemin de stockage |

### UC-12 — Gérer les utilisateurs

| Champ | Valeur |
|---|---|
| **Acteurs** | Administrateur |
| **Objectif** | Lister, changer un rôle, activer/désactiver, supprimer |
| **Scénario nominal** | `GET /api/auth/users`, `PATCH .../role`, `PATCH .../active` |
| **Règles** | Un admin ne peut pas se supprimer lui-même (garde-fou) |

### UC-13 — Supprimer un ticket

| Champ | Valeur |
|---|---|
| **Acteurs** | Administrateur |
| **Objectif** | Retirer un ticket erroné |
| **Scénario nominal** | `DELETE /api/tickets/{id}` → 204 |
| **Règles** | Suppression définitive, réservée à l'admin |

### UC-14 — Supprimer un document

| Champ | Valeur |
|---|---|
| **Acteurs** | Administrateur |
| **Objectif** | Retirer un document obsolète |
| **Scénario nominal** | `DELETE /api/kb/documents/{id}` → fichier + index + métadonnées |
| **Postconditions** | Le document n'apparaît plus dans les sources |

### UC-15 — Consulter le ROI

| Champ | Valeur |
|---|---|
| **Acteurs** | Agent, Admin |
| **Objectif** | Comprendre coût et valeur de l'assistant |
| **Scénario nominal** | `GET /api/ai/roi/summary` et `/daily` |
| **Règles** | Données synthétiques exclues, formules documentées |

### UC-16 — Classifier un ticket

| Champ | Valeur |
|---|---|
| **Acteurs** | Collaborateur, Agent, Assistant IA |
| **Objectif** | Obtenir une catégorie suggérée |
| **Scénario nominal** | `POST /api/ai/classify` → catégorie + confiance |
| **Alternatives** | Confiance < 0,6 → `OTHER` ; modèle absent → 503 |
| **Règles** | Validation humaine obligatoire |

### UC-17 — Recevoir une notification

| Champ | Valeur |
|---|---|
| **Acteurs** | Tous, Système |
| **Objectif** | Être informé d'un changement |
| **Scénario nominal** | Événement → Kafka → notification → compteur |
| **Alternatives** | Kafka HS → HTTP interne |
| **Règles** | Idempotence par `eventId`, lecture seule de ses notifications |

### UC-18 — Réinitialiser son mot de passe

| Champ | Valeur |
|---|---|
| **Acteurs** | Utilisateur |
| **Objectif** | Retrouver l'accès |
| **Scénario nominal** | Demande → jeton → e-mail → confirmation |
| **Alternatives** | Sans SMTP, jeton créé mais pas d'envoi |
| **Règles** | Jeton à usage unique, expirant, réponse 202 systématique |

## 4. Matrice des permissions

| Capacité | Collaborateur | Agent | Admin |
|---|---|---|---|
| Lire la base | ✅ | ✅ | ✅ |
| Poser une question | ✅ | ✅ | ✅ |
| Créer un ticket | ✅ | ✅ | ✅ |
| Voir tous les tickets | ❌ | ✅ | ✅ |
| Affecter / changer statut | ❌ | ✅ | ✅ |
| Commenter | ✅ (les siens) | ✅ | ✅ |
| Supprimer un ticket | ❌ | ❌ | ✅ |
| Importer un document | ❌ | ✅ | ✅ |
| Réindexer | ❌ | ✅ | ✅ |
| Supprimer un document | ❌ | ❌ | ✅ |
| Gérer les utilisateurs | ❌ | ❌ | ✅ |
| Consulter le ROI | ❌ | ✅ | ✅ |
| Voir ses notifications | ✅ | ✅ | ✅ |

## 5. Relations entre cas d'utilisation

```mermaid
flowchart LR
    U3["UC-03 Créer un ticket"] -.->|"include"| U16["UC-16 Classifier"]
    U3 -.->|"include"| U17["UC-17 Notifier"]
    U5["UC-05 Interroger"] -.->|"extend si non couvert"| U3
    U6["UC-06 Agent crée"] -.->|"include"| U3
    U9["UC-09 Importer"] -.->|"include"| U10["UC-10 Réindexer"]
    U9 -.->|"include"| U5
    U8["UC-08 Traiter"] -.->|"include"| U17
```

- **`include`** : l'action est systématiquement exécutée.
- **`extend`** : l'action s'ajoute dans certaines conditions (question non couverte).

# 04 — Scénarios de bout en bout

Chaque scénario est **exécutable** sur la stack démarrée. Les identifiants, routes et
codes HTTP correspondent au code. Les scénarios sont ordonnés comme une démonstration de
soutenance.

---

## S1 — Le collaborateur obtient une réponse sourcée

| | |
|---|---|
| **Acteur** | Collaborateur (`sara.benali@smartdesk.io`) |
| **Objectif** | Savoir comment se connecter au VPN sans ouvrir de ticket |
| **Préconditions** | Stack démarrée, au moins un document VPN indexé |
| **Référence** | W5, UC-05 |

**Étapes**

1. Se connecter, puis ouvrir **Assistant IA**.
2. Poser : « Comment me connecter au VPN depuis chez moi ? »
3. Lire la réponse et vérifier la présence de `[S1]` et des sources.

**Résultat attendu**

- Réponse en français, fondée sur la procédure VPN.
- Un ou plusieurs marqueurs `[S1]`, `[S2]`.
- Panneau « Sources » avec titre, catégorie, extrait.
- `grounded: true`, `strategy: advanced`, `used_llm: true`.

**Cas d'erreur**

| Situation | Résultat |
|---|---|
| Aucun document pertinent | Message « je n'ai pas trouvé » + invitation à créer un ticket |
| Ollama indisponible | Extrait le plus pertinent + avertissement explicite |
| Question vide | 422 (validation Pydantic) |

**Critère d'acceptation** : la réponse contient au moins une citation et la source
affichée correspond à un document réellement présent dans la base.

---

## S2 — L'assistant ne sait pas et propose un ticket

| | |
|---|---|
| **Acteur** | Collaborateur |
| **Objectif** | Obtenir de l'aide sur un sujet absent de la base |
| **Préconditions** | Corpus sans procédure sur le sujet |

**Étapes**

1. Demander : « Comment réinitialiser le firmware de la machine à café ? »
2. Constater l'absence de source pertinente.
3. Cliquer sur « Créer un ticket » depuis la réponse.

**Résultat attendu**

- `grounded: false`, `sources: []`.
- Message explicite, sans invention.
- Le formulaire de ticket est pré-rempli avec la question.

**Critère d'acceptation** : aucune source inventée ; le parcours vers le ticket est
possible en un clic.

---

## S3 — L'agent IA crée un vrai ticket

| | |
|---|---|
| **Acteur** | Collaborateur + agent IA |
| **Objectif** | Créer un ticket à partir d'une phrase |
| **Préconditions** | `ticket-service` joignable, modèle avec capacité `tools` |

**Étapes**

1. Dans l'assistant : « Mon écran est cassé, crée un ticket urgent. »
2. Observer l'appel d'outil.
3. Vérifier la référence renvoyée.
4. Ouvrir **Tickets** et retrouver le ticket.

**Résultat attendu**

- `action_taken: "create_ticket"`.
- Référence au format `TCK-XXXXXX`.
- Ticket visible avec la priorité `URGENT` et la catégorie cohérente.
- Le ticket contient l'identité technique de l'assistant comme créateur.

**Cas d'erreur**

| Situation | Résultat |
|---|---|
| Modèle sans `tools` | Réponse textuelle, pas de ticket |
| `ticket-service` HS | Message d'échec déterministe, jamais une fausse référence |
| Modèle répète l'appel | La boucle s'arrête, le résultat réel est utilisé |

**Critère d'acceptation** : la référence affichée existe réellement dans `ticket_db`.

---

## S4 — Création d'un ticket avec suggestion ML

| | |
|---|---|
| **Acteur** | Collaborateur |
| **Objectif** | Créer un ticket correctement catégorisé |
| **Préconditions** | `models/champion.joblib` présent |

**Étapes**

1. Ouvrir **Tickets → Nouveau**.
2. Saisir « VPN ne se connecte plus » / « accès distant impossible ».
3. Cliquer **Suggérer la catégorie (IA)**.
4. Accepter ou corriger la proposition.
5. Créer.

**Résultat attendu**

- Catégorie proposée avec un score de confiance.
- `requires_human_validation: true`.
- Le ticket est créé avec la catégorie confirmée.

**Variante — abstention**

Saisir « ça marche pas » / « ?? ». Le classifieur renvoie `OTHER` et `abstained: true`.
C'est le comportement attendu : pas de fausse certitude.

**Critère d'acceptation** : la suggestion n'est jamais appliquée sans action humaine.

---

## S5 — Import et indexation d'une procédure

| | |
|---|---|
| **Acteur** | Agent de support |
| **Objectif** | Rendre une nouvelle procédure interrogeable |
| **Préconditions** | Rôle `AGENT` ou `ADMIN` |

**Étapes**

1. Ouvrir **Base de connaissances → Importer**.
2. Choisir un PDF, renseigner titre et catégorie.
3. Attendre le statut `INDEXED`.
4. Vérifier `GET /api/kb/stats` (`documents`, `chunks`).
5. Poser une question dont la réponse est dans ce document.

**Résultat attendu**

- Fichier stocké, métadonnées persistées.
- `chunkCount > 0`.
- Le document apparaît dans les sources de l'assistant.
- Le cache est invalidé : la liste des documents est à jour.

**Cas d'erreur**

| Situation | Résultat |
|---|---|
| Format non supporté | 400 |
| Fichier vide | 400 « aucun texte exploitable » |
| Fichier > 20 Mo | 413 |
| Service IA HS | Statut `FAILED` + message, pas de document fantôme |

---

## S6 — Réindexation après changement de modèle d'embedding

| | |
|---|---|
| **Acteur** | Agent ou exploitant |
| **Objectif** | Restaurer la recherche après un changement de fournisseur |
| **Préconditions** | Chunks indexés avec `mxbai-embed-large`, Ollama indisponible |

**Étapes**

1. Constater que l'assistant répond « je n'ai pas trouvé ».
2. Vérifier `/api/ai/health` : `embedding_provider: hash:1024`.
3. Déclencher une recherche : `_ensure_embeddings()` détecte le changement.
4. Vérifier que les chunks sont réindexés.

**Résultat attendu**

- Les embeddings sont recalculés avec le fournisseur actif.
- La recherche renvoie de nouveau des chunks.
- La qualité est celle du repli lexical, pas celle d'Ollama.

**Critère d'acceptation** : aucune perte de contenu ; seuls les vecteurs changent.

---

## S7 — Ticket traité et notifié

| | |
|---|---|
| **Acteur** | Agent de support |
| **Objectif** | Prendre en charge et résoudre un ticket |
| **Préconditions** | Un ticket `OPEN` existe |

**Étapes**

1. Filtrer les tickets `OPEN`.
2. S'affecter le ticket → `IN_PROGRESS`.
3. Ajouter un commentaire.
4. Renseigner la note de résolution → `RESOLVED`.
5. Vérifier la notification côté collaborateur.

**Résultat attendu**

- Statut et `assignedTo` mis à jour.
- Commentaire horodaté avec l'auteur.
- Notification créée (Kafka ou HTTP).
- Le collaborateur voit le compteur de non-lues augmenter.

**Cas d'erreur**

| Situation | Résultat |
|---|---|
| Collaborateur tente `PATCH` | 403 |
| Ticket d'un autre collaborateur | 404/403 selon la ressource |
| Transition invalide | 400 |

---

## S8 — Dashboard ROI après une journée d'usage

| | |
|---|---|
| **Acteur** | Admin / Agent |
| **Objectif** | Mesurer le coût et la valeur de l'assistant |
| **Préconditions** | Plusieurs appels LLM et feedbacks enregistrés |

**Étapes**

1. Poser 3 questions à l'assistant.
2. Donner un feedback `+1` sur une réponse.
3. Ouvrir **ROI & FinOps**.

**Résultat attendu**

- `total_calls`, `total_prompt_tokens`, `total_output_tokens` cohérents.
- `total_cost_usd` non nul si un fournisseur payant est utilisé, nul avec Ollama.
- `estimated_net_value` calculé par `v_roi_daily`.
- Le modèle champion affiche `real_f1` et `abstention_threshold`.

**Critère d'acceptation** : chaque appel de l'étape 1 apparaît dans `llm_calls`.

---

## S9 — Panne totale du fournisseur LLM

| | |
|---|---|
| **Acteur** | Système |
| **Objectif** | Rester utile malgré la panne |
| **Préconditions** | Tous les fournisseurs configurés sont injoignables |

**Étapes**

1. Couper Ollama et invalider la clé API.
2. Poser une question couverte par la base.

**Résultat attendu**

- Pas de HTTP 500.
- Réponse = meilleur extrait documentaire + mention d'indisponibilité.
- `used_llm: false`.
- Le disjoncteur passe à `open` après le seuil.
- Les tickets peuvent toujours être créés.

**Critère d'acceptation** : le parcours de consultation reste disponible.

---

## S10 — Le collaborateur n'a pas accès à l'administration

| | |
|---|---|
| **Acteur** | Collaborateur |
| **Objectif** | Vérifier le cloisonnement |
| **Préconditions** | Compte `COLLABORATOR` |

**Étapes**

1. Tenter `GET /api/auth/users`.
2. Tenter `DELETE /api/tickets/{id}`.
3. Tenter `POST /api/kb/documents`.
4. Tenter `GET /api/tickets/stats`.

**Résultat attendu**

- 403 pour chaque appel.
- L'interface masque les entrées réservées.
- Aucune fuite d'information dans le message d'erreur.

---

## S11 — Reset de mot de passe

| | |
|---|---|
| **Acteur** | Utilisateur |
| **Objectif** | Retrouver l'accès à son compte |
| **Préconditions** | `MAIL_HOST` configuré (sinon le jeton est créé sans e-mail) |

**Étapes**

1. Ouvrir `#/reset`.
2. Saisir l'e-mail.
3. Recevoir le lien `?token=...`.
4. Définir un nouveau mot de passe.
5. Se reconnecter.

**Résultat attendu**

- 202 à la demande (pas de fuite sur l'existence du compte).
- Jeton à usage unique, avec expiration.
- 204 à la confirmation, puis login OK.

---

## S12 — Démonstration publique

| | |
|---|---|
| **Acteur** | Jury, recruteur |
| **Objectif** | Tester sans installer |
| **Préconditions** | Stack locale + tunnel actif |

**Étapes**

1. Ouvrir l'URL du tunnel (lue dans `.run/tunnel.url`).
2. Se connecter avec un compte de démonstration.
3. Suivre S1, S3 et S8.

**Résultat attendu**

- Le frontend et les API répondent via le tunnel.
- Aucun secret n'est exposé.
- Les limites (latence CPU, URL éphémère) sont annoncées.

---

## Matrice de couverture

| Scénario | Auth | Tickets | KB | RAG | Agent | ML | FinOps | Notif |
|---|---|---|---|---|---|---|---|---|
| S1 | ✅ | | | ✅ | | | | |
| S2 | ✅ | ✅ | | ✅ | | | | |
| S3 | ✅ | ✅ | | | ✅ | | ✅ | ✅ |
| S4 | ✅ | ✅ | | | | ✅ | | |
| S5 | ✅ | | ✅ | ✅ | | | | |
| S6 | ✅ | | ✅ | ✅ | | | | |
| S7 | ✅ | ✅ | | | | | | ✅ |
| S8 | ✅ | | | ✅ | | ✅ | ✅ | |
| S9 | ✅ | ✅ | | ✅ | | | | |
| S10 | ✅ | ✅ | ✅ | | | | | |
| S11 | ✅ | | | | | | | |
| S12 | ✅ | ✅ | | ✅ | ✅ | ✅ | ✅ | ✅ |

## Arbre de décision de l'assistant

```mermaid
flowchart TD
    A["Question"] --> B{"Documents pertinents ?"}
    B -->|"oui"| C["Réponse sourcée"]
    C --> D{"L'utilisateur est satisfait ?"}
    D -->|"oui"| E["Feedback +1"]
    D -->|"non"| F["Reformuler ou créer un ticket"]
    B -->|"non"| G["Message d'absence de contexte"]
    G --> F
    F --> H["Ticket + notification"]
    H --> I["Agent prend en charge"]
    I --> J["Résolution + feedback"]
```

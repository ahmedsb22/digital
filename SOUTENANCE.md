# Dossier de soutenance — SmartDesk

**Plateforme de support IT augmentée par l'IA**

Projet de fin d'études · 2026

| | |
|---|---|
| **Durée cible** | 20 minutes de présentation + 10 à 15 minutes de questions |
| **Format court** | 10 minutes (variante indiquée sur chaque slide) |
| **Public** | Jury technique et non technique |
| **Support** | Ce document + démonstration live + dépôt GitHub |
| **Message central** | « Une réponse sourcée, une action réelle, un coût mesuré. » |

---

## 0. Le pitch de 30 secondes

> « Dans une entreprise, le support IT répond dix fois à la même question, les procédures
> sont enterrées dans des PDF, et les tickets arrivent mal classés. SmartDesk répond à
> partir des documents internes, cite ses sources, crée un ticket quand il ne sait pas,
> et mesure le coût réel de chaque appel IA. Ce n'est pas un chatbot : c'est une chaîne
> complète, testée et évaluée, avec ses limites documentées. »

---

## 1. Fiche du projet

| Élément | Valeur |
|---|---|
| **Nom** | SmartDesk |
| **Problème** | Support IT répétitif, connaissance dispersée, tickets mal classés, coûts IA invisibles |
| **Solution** | RAG sourcé + agent + classifieur ML + gouvernance FinOps |
| **Architecture** | 5 services Spring Boot + 1 service IA FastAPI + React + PostgreSQL/pgvector + Kafka |
| **Données** | 6 bases, entrepôt dbt, migrations versionnées |
| **IA** | Groq / DeepInfra / Ollama, embeddings `mxbai-embed-large` 1024 dim |
| **Qualité** | 11 tests Java, E2E 30/30 puis 44/44, DeepEval 15/15, CI bloquante |
| **Résultats clés** | RAG hit@1 38 % → 88 %, F1 réel 0,702, PSI 0,0017 |
| **Dépôt** | `github.com/ahmedsb22/digital` |
| **Documentation** | `documentation/` (16 fichiers, 82 diagrammes Mermaid) |

---

## 2. Minutage

### Format 20 minutes

| Bloc | Slides | Durée |
|---|---|---|
| Ouverture et problème | 1–3 | 2 min |
| Démonstration | 4 | 4 min |
| Architecture | 5–6 | 3 min |
| RAG et agent | 7–9 | 4 min |
| ML et FinOps | 10–11 | 3 min |
| Données, sécurité, qualité | 12–14 | 2 min |
| Limites et conclusion | 15–16 | 2 min |
| **Total** | | **20 min** |

### Format 10 minutes

| Bloc | Slides | Durée |
|---|---|---|
| Problème + promesse | 1–3 | 1 min 30 |
| Démo | 4 | 2 min |
| Architecture + RAG | 5–8 | 4 min |
| ML + FinOps | 10–11 | 1 min 30 |
| Limites + conclusion | 15–16 | 1 min |

**Règle** : la démo ne dépasse jamais 4 minutes. Si elle casse, on passe au plan B sans
s'excuser longuement.

---

## 3. Storyline en cinq actes

1. **Le constat** — le support répète, la connaissance se perd, l'IA coûte sans preuve.
2. **La réponse** — un assistant qui cherche, cite, agit et s'abstient.
3. **La preuve** — architecture, démo, chiffres mesurés.
4. **La rigueur** — évaluation honnête, limites assumées, sécurité.
5. **La suite** — ce qui est prêt, ce qui ne l'est pas, et pourquoi.

---

## 4. Plan de slides

### Slide 1 — Titre

**À l'écran**

- SmartDesk
- « Comprendre la question. Citer la preuve. Agir. Mesurer. »
- Nom, formation, date
- Une capture du dashboard en fond discret

**Notes orales**

> « Bonjour. Je vais vous présenter SmartDesk, une plateforme de support informatique qui
> répond à partir des procédures internes, cite ses sources, crée un ticket quand elle ne
> sait pas, et mesure le coût de chaque appel IA. »

**Durée** : 30 s.

---

### Slide 2 — Le problème

**À l'écran**

| Symptôme | Coût |
|---|---|
| Procédures dispersées | Les mêmes questions reviennent |
| Questions mal formulées | La recherche par mots-clés échoue |
| Tickets mal classés | Mauvaise priorisation |
| LLM non gouvernés | Coût invisible, réponses non traçables |
| Aucun historique | Impossible de prouver le ROI |

**Notes orales**

> « Le problème n'est pas seulement de répondre vite. C'est de répondre juste, de pouvoir
> le prouver, et de savoir combien ça coûte. Un chatbot qui invente une procédure est plus
> dangereux qu'une absence de réponse. »

**Durée** : 45 s.

---

### Slide 3 — La promesse

**À l'écran**

1. **Sourcé** — chaque réponse cite `[S1]`, `[S2]` et son document.
2. **Actionnable** — l'agent crée un vrai ticket via un outil.
3. **Mesuré** — tokens, latence, coût, feedback dans un dashboard.

**Notes orales**

> « Trois promesses, et trois preuves : les citations sont dans la réponse, la référence
> du ticket existe réellement en base, et le coût est journalisé appel par appel. »

**Durée** : 45 s.

---

### Slide 4 — Démonstration

**À l'écran** : l'application réelle.

**Scénario (4 minutes)**

| # | Action | Ce que le jury doit voir |
|---|---|---|
| 1 | Connexion `admin@smartdesk.io` | Dashboard, rôles |
| 2 | « Comment se connecter au VPN ? » | Réponse sourcée `[S1]`, panneau Sources |
| 3 | « Comment réinitialiser la machine à café ? » | Absence de contexte + proposition de ticket |
| 4 | « Mon écran est cassé, crée un ticket urgent » | L'agent appelle `create_ticket`, référence réelle |
| 5 | Créer un ticket « ça marche pas » | Classifieur → `OTHER` (abstention) |
| 6 | Ouvrir ROI & FinOps | Coût, tokens, valeur nette, F1 réel |

**Notes orales**

> « Regardez la source : ce n'est pas une réponse générique, c'est l'extrait d'une
> procédure interne. »  
> « Ici, l'assistant ne sait pas : il ne fabrique pas, il propose un ticket. »  
> « L'agent ne simule pas : la référence renvoyée existe dans la base. »  
> « Et ici, le classifieur préfère dire “je ne sais pas” plutôt que de se tromper. »

**Plan B** : captures d'écran dans `.run/ui/` et rapport `docs/models/classification_report.md`.

**Durée** : 4 min.

---

### Slide 5 — Architecture

**À l'écran** (schéma ASCII ou capture de `documentation/02-architecture.md`)

```text
Navigateur
    │ HTTPS / SSE
    ▼
API Gateway (JWT, CORS, routage)
    ├── auth-service        → auth_db
    ├── ticket-service      → ticket_db ── Kafka ──► notification-service → notification_db
    ├── knowledge-base      → kb_db
    ├── notification        → notification_db
    └── ai-assistant        → ai_db (pgvector) + smartdesk_dw
                                 │
                                 └── Groq / DeepInfra / Ollama
```

**Notes orales**

> « Un seul point d'entrée, une base par service, et le service IA est le seul à connaître
> pgvector. Le gateway valide le JWT et écrase les en-têtes d'identité : un client ne peut
> pas se faire passer pour quelqu'un d'autre. »

**Durée** : 1 min 30.

---

### Slide 6 — Pourquoi ces choix

**À l'écran**

| Choix | Raison | Alternative écartée |
|---|---|---|
| Microservices | Frontières de domaine, migrations indépendantes | Monolithe (démo plus simple, moins riche) |
| PostgreSQL + pgvector | Un seul moteur, ACID, HNSW, SQL | Qdrant/Weaviate (service en plus) |
| Kafka | Découplage ticket → notification | HTTP seul (couplage fort) |
| FastAPI | Écosystème Python ML/RAG | Service Java (moins naturel) |
| TF-IDF + LogReg | Interprétable, rapide, calibré | BERT (lourd, opaque) |

**Notes orales**

> « Chaque choix a un coût. Les microservices coûtent de la RAM ; pgvector coûte de la
> précision face à une base vectorielle dédiée ; TF-IDF coûte du rappel face à un
> transformer. J'assume ces compromis parce qu'ils sont adaptés à la contrainte de 4 Go
> et à l'exigence d'explicabilité. »

**Durée** : 1 min 30.

---

### Slide 7 — RAG : naïf vs avancé

**À l'écran**

| Jeu | Stratégie | hit@1 | hit@5 | MRR |
|---|---|---|---|---|
| Facile | baseline | 100 % | 100 % | 1,000 |
| Facile | advanced | 100 % | 100 % | 1,000 |
| Difficile | baseline | 38 % | 88 % | 0,625 |
| Difficile | advanced | **88 %** | **100 %** | **0,906** |

**Notes orales**

> « Sur les questions faciles, les deux stratégies sont parfaites. La différence apparaît
> sur les paraphrases : “je bosse de la maison, rien ne marche” ne contient ni VPN ni
> accès distant. La réécriture et le rerank font passer le hit@1 de 38 à 88 %. »

**Durée** : 1 min.

---

### Slide 8 — Pipeline RAG

**À l'écran**

```text
Question
  → réécriture (LLM + repli heuristique)
  → recherche vectorielle (réécrite + brute)
  → fusion sans doublon
  → rerank hybride (0,55 vecteur + 0,30 BM25 + 0,15 titre)
  → top 5
  → prompt strict « réponds uniquement à partir du contexte »
  → réponse + [S1]…[S5]
```

**Notes orales**

> « Trois garde-fous : on garde toujours la question brute, le rerank est déterministe et
> peu coûteux, et si le modèle oublie les citations, le service les ajoute. Le coût de la
> réécriture est de 5 à 7 secondes sur CPU ; c'est le prix de la qualité sur les
> paraphrases. »

**Durée** : 1 min 30.

---

### Slide 9 — Agent et fonction calling

**À l'écran**

```text
« Mon écran est cassé, crée un ticket urgent »
  → le LLM choisit create_ticket
  → tools.py appelle ticket-service
  → ticket réel TCK-XXXXXX
  → le LLM reformule le résultat
```

**Notes orales**

> « L'agent ne se contente pas de dire “je vais créer un ticket”. Il le crée. La boucle est
> bornée à trois tours, un échec d'outil n'est jamais présenté comme un succès, et une
> référence de ticket n'est jamais inventée : elle vient de la réponse HTTP. »

**Durée** : 1 min 30.

---

### Slide 10 — Classifieur ML : l'honnêteté

**À l'écran**

| Jeu | F1 | Accuracy |
|---|---|---|
| Synthétique | 1,000 | 1,000 |
| **Réel (49 exemples)** | **0,702** | **0,653** |

- Calibration sigmoïde, abstention sous 0,60.
- 7 abstentions sur 49.
- Écart synthétique − réel : +0,298, **assumé**.

**Notes orales**

> « Un F1 de 1,000 sur un jeu synthétique ne prouve rien : le générateur utilise le même
> vocabulaire que le modèle. Sur 49 phrases écrites à la main, le F1 tombe à 0,702. C'est
> ce chiffre-là que la CI vérifie, avec un seuil à 0,65. Et quand le modèle n'est pas
> sûr, il répond OTHER plutôt que de se tromper. »

**Durée** : 1 min 30.

---

### Slide 11 — FinOps et ROI

**À l'écran**

- `llm_calls` : provider, modèle, tokens, latence, `cost_usd`, repli.
- `v_roi_daily` (temps réel) et `mart_roi_daily` (dbt, historique).
- Dashboard : coût, tokens, valeur nette, F1 réel.

**Notes orales**

> « Chaque appel est journalisé, sans le prompt. Le coût est estimé à partir des tokens et
> d'une table de prix. La valeur nette est une approximation : elle ne prouve pas la
> causalité, elle donne un ordre de grandeur. C'est écrit dans l'ADR. »

**Durée** : 1 min 30.

---

### Slide 12 — Données et MLOps

**À l'écran**

```text
Sources → staging dbt → mart_roi_daily
Données → train.py → évaluation réelle → MLflow → champion
Production → feedback → drift PSI → réentraînement
```

**Notes orales**

> « Le modèle champion n'est promu que s'il dépasse le champion de 0,02 de F1 sur le même
> jeu réel. La dérive est surveillée par PSI : 0,0017 aujourd'hui, donc stable. La
> reproductibilité est assurée par les SHA-256 des datasets et une seed fixe. »

**Durée** : 1 min.

---

### Slide 13 — Sécurité

**À l'écran**

| Couche | Mesure |
|---|---|
| Identité | JWT HS256, BCrypt, 24 h |
| Autorisation | RBAC + vérification de propriété |
| En-têtes | Gateway écrase `X-User-*` |
| Interne | `INTERNAL_TOKEN`, routes internes bloquées |
| Uploads | 10/20 Mo, types contrôlés |
| Secrets | `.env` ignoré, clés côté serveur |
| Dépendances | `pip-audit`, `npm audit`, Trivy, SBOM |

**Notes orales**

> « Le point clé : le rôle vient du jeton, jamais du corps de la requête. Un collaborateur
> ne peut pas s'auto-promouvoir. Les limites sont connues : pas de mTLS, pas de rate
> limiting, CSP à ajouter. »

**Durée** : 45 s.

---

### Slide 14 — Qualité et CI

**À l'écran**

| Vérification | Résultat |
|---|---|
| Tests Java | 11/11 |
| E2E | 30/30 |
| `full_check` | 44/44 |
| DeepEval | 15/15 |
| ML (F1 réel) | 0,702 ≥ 0,65 |
| RAG (hit@5) | 100 % ≥ 30 % |
| Sécurité | Trivy, audits, SBOM |

**Notes orales**

> « La CI ne se contente pas de compiler : elle vérifie le F1 réel, le rappel du RAG, les
> vulnérabilités et la validité des manifestes Kubernetes. Un modèle qui régresse bloque
> la build. »

**Durée** : 45 s.

---

### Slide 15 — Limites et feuille de route

**À l'écran**

| Limite | Réponse |
|---|---|
| Machine 4 Go | Modèle 1,5 B, API, repli documentaire |
| Précision@5 = 0,625 | Cross-encoder optionnel, déduplication |
| Français uniquement | Modèle multilingue |
| Pas de mTLS / rate limiting | À ajouter en production |
| Juge LLM non exécuté | Métriques déterministes en CI |

**Notes orales**

> « Je préfère présenter ces limites que de prétendre que tout est prêt pour la
> production. Ce qui est solide, c'est la chaîne : elle fonctionne, elle est mesurée, et
> elle sait dégrader proprement. »

**Durée** : 1 min.

---

### Slide 16 — Conclusion

**À l'écran**

> **Comprendre la question. Citer la preuve. Agir. Mesurer.**

- 3 piliers : RAG sourcé, agent réel, FinOps.
- 1 conviction : l'honnêteté des métriques fait la crédibilité.
- 1 prochaine étape : cross-encoder + mTLS + multilingue.

**Notes orales**

> « SmartDesk n'est pas un prototype qui “fait semblant”. C'est une chaîne complète, avec
> des tests, des chiffres reproductibles et des limites explicites. Je vous remercie, je
> suis disponible pour vos questions. »

**Durée** : 30 s.

---

## 5. Script de démonstration détaillé

### Préparation (avant d'entrer)

```bash
bash scripts/run-local.sh          # ou docker compose --profile core up -d
curl -sf http://localhost:8085/actuator/health
curl -sf http://localhost:8000/api/ai/health | jq
```

- Ouvrir trois onglets : application, Swagger IA, dossier `docs/models/`.
- Fermer les notifications système.
- Vérifier que le corpus contient les 5 documents de démonstration.
- Préparer un ticket de secours si la création live échoue.

### Déroulé

| Étape | Geste | Phrase |
|---|---|---|
| 1 | Login admin | « Un seul point d'entrée, un JWT, trois rôles. » |
| 2 | Question VPN | « La réponse cite S1 : c'est un extrait réel, pas une paraphrase du modèle. » |
| 3 | Question hors corpus | « Il ne sait pas, il le dit, et il propose un ticket. » |
| 4 | Agent | « L'agent crée le ticket, la référence existe. » |
| 5 | Ticket ambigu | « Le classifieur s'abstient : OTHER, validation humaine. » |
| 6 | ROI | « Chaque appel est compté, en tokens et en dollars. » |
| 7 | Rapport ML | « F1 synthétique 1,000, F1 réel 0,702 : l'écart est le vrai sujet. » |

### Si la démo casse

1. **Ne pas s'excuser longuement.** Dire : « Je passe au plan B. »
2. Ouvrir les captures `.run/ui/`.
3. Montrer `scripts/e2e_test.py` et son résultat 30/30.
4. Montrer `docs/models/classification_report.md`.
5. Reprendre le fil oral.

---

## 6. Les dix chiffres à citer

| # | Chiffre | Ce qu'il prouve |
|---|---|---|
| 1 | **38 % → 88 %** de hit@1 | Le RAG avancé bat le RAG naïf sur les paraphrases |
| 2 | **100 %** de hit@5 | Le bon document est toujours dans le top 5 |
| 3 | **0,906** de MRR | Le classement est bon, pas seulement le rappel |
| 4 | **0,702** de F1 réel | Le modèle est utile sur des phrases réelles |
| 5 | **7/49** abstentions | Le modèle préfère ne pas répondre |
| 6 | **1,000 vs 0,702** | L'écart synthétique/réel est assumé |
| 7 | **0,0017** de PSI | Pas de dérive détectée |
| 8 | **15/15** DeepEval | Les réponses sont citées et complètes |
| 9 | **30/30** et **44/44** | Les parcours fonctionnent de bout en bout |
| 10 | **11/11** tests Java | Le socle est testé |

**Règle** : ne jamais citer un chiffre sans dire sur quel jeu et avec quelle commande il a
été obtenu.

---

## 7. Questions du jury et réponses

### Q1 — Pourquoi des microservices pour un projet de cette taille ?

> « C'est un choix pédagogique et architectural : montrer l'isolation des domaines, les
> migrations par service, le routage et la sécurité centralisée. Le coût est réel : 5 JVM
> sur 4 Go. En production réelle, un monolithe modulaire serait probablement plus
> raisonnable au démarrage. »

### Q2 — Pourquoi pgvector et pas Qdrant ou Weaviate ?

> « Une base en moins à exploiter, un seul moteur ACID, et HNSW est suffisant pour un
> corpus interne. Qdrant serait plus rapide à grande échelle, mais ajouterait un service
> et une sauvegarde de plus. »

### Q3 — Pourquoi TF-IDF + régression logistique et pas un transformer ?

> « Pour l'interprétabilité, la vitesse et la calibration. Sur 1 500 exemples et 4 Go de
> RAM, un BERT serait plus précis mais opaque et plus lourd. Le vrai sujet n'est pas le
> modèle, c'est l'évaluation honnête. »

### Q4 — Votre F1 synthétique est de 1,000. N'est-ce pas suspect ?

> « Si, et c'est pour ça que je ne le mets pas en avant. Le jeu synthétique est templatisé,
> il partage le vocabulaire du générateur. Le chiffre qui compte est 0,702 sur 49 phrases
> écrites à la main. La CI bloque sous 0,65 sur ce jeu réel. »

### Q5 — Comment empêchez-vous les hallucinations ?

> « Trois niveaux : le prompt interdit de répondre hors contexte ; la réponse doit citer
> `[S1]` ; et si aucun document n'est trouvé, le service répond qu'il ne sait pas. Ça
> réduit fortement le risque, ça ne l'élimine pas à 100 %. »

### Q6 — Que se passe-t-il si Ollama tombe ?

> « Les embeddings basculent sur un repli déterministe `hash:1024`, et les chunks sont
> réindexés automatiquement avec le fournisseur actif. La qualité devient lexicale, mais
> l'assistant reste utilisable. Si tous les LLM tombent, il renvoie le meilleur extrait
> documentaire au lieu d'une erreur 500. »

### Q7 — Comment calculez-vous le coût ?

> « `pricing.py` applique un prix par million de tokens d'entrée et de sortie, selon le
> fournisseur et le modèle. Le coût est stocké dans `llm_calls` et agrégé dans
> `v_roi_daily`. Ollama est à coût nul. »

### Q8 — Votre ROI est-il prouvé ?

> « Non, et je ne le prétends pas. La valeur nette est une approximation basée sur les
> feedbacks positifs et un temps de traitement moyen. Il n'y a pas de groupe témoin, donc
> pas de causalité. C'est documenté dans l'ADR 0004. »

### Q9 — Comment évaluez-vous le RAG ?

> « Deux bancs : `eval_rag.py` pour le retrieval (hit@1, hit@5, MRR, précision@5) sur
> 15 questions dont 8 paraphrases difficiles ; DeepEval pour la génération, avec des
> métriques déterministes de citation, longueur et mot-clé. Le juge LLM est branché mais
> n'a pas tourné sur cette machine. »

### Q10 — Pourquoi Kafka si vous avez un repli HTTP ?

> « Kafka découple et rejoue ; le repli HTTP garantit que la notification fonctionne même
> sans broker. L'`eventId` sert d'identifiant de notification, donc une redélivrance ne
> crée pas de doublon. »

### Q11 — Pourquoi pas Keycloak / OIDC ?

> « Un émetteur et un vérificateur uniques : HS256 suffit et reste simple à démontrer.
> Keycloak ajouterait un service, un realm et des comptes à maintenir. En entreprise
> multi-équipes, OIDC serait le bon choix. »

### Q12 — Qu'est-ce qui n'est pas prêt pour la production ?

> « mTLS entre services, rate limiting, CSP stricte, rotation automatisée des secrets,
> sauvegardes testées à grande échelle, et un juge LLM exécuté en CI. Le reste — tests,
> CI, migrations, observabilité — est en place. »

### Q13 — Comment scalez-vous ?

> « Le gateway et les services sont stateless : on peut répliquer horizontalement. Le
> service IA est le point chaud à cause des embeddings ; on peut le séparer en service
> d'embedding et service de génération, et passer à une base vectorielle dédiée. »

### Q14 — Pourquoi le seuil d'abstention est-il 0,60 ?

> « C'est un compromis trouvé empiriquement : assez haut pour éviter les erreurs
> silencieuses, assez bas pour ne pas tout envoyer en `OTHER`. Il est stocké dans
> `champion.json`, donc ajustable sans redéployer le code. »

### Q15 — Comment protégez-vous les données envoyées au LLM ?

> « Seuls la question et les extraits pertinents sont envoyés. La base complète, les mots
> de passe et les identités ne le sont jamais. Les clés sont côté serveur, et les prompts
> ne sont pas stockés en base. »

### Q16 — Et l'injection de prompt ?

> « Le périmètre d'action est minuscule : un seul outil, `create_ticket`, avec des
> arguments validés. Il n'y a pas d'exécution de code ni de requête arbitraire. C'est une
> mitigation par la surface, pas un filtre avancé. »

### Q17 — Pourquoi 4 Go de RAM ?

> « C'est la machine de validation. Ça a dicté des choix : PostgreSQL unique, TF-IDF,
> rerank déterministe, pas de cross-encoder par défaut, pas d'observabilité permanente.
> Ces contraintes sont devenues une force : elles obligent à justifier chaque brique. »

### Q18 — Qu'avez-vous appris ?

> « Que le plus dur n'est pas de brancher un LLM, c'est de prouver qu'il répond juste, de
> mesurer ce qu'il coûte, et de savoir quoi faire quand il tombe. Le RAG et l'évaluation
> sont des problèmes d'ingénierie, pas des problèmes de prompt. »

### Q19 — Que feriez-vous avec trois mois de plus ?

> « Un cross-encoder mesuré avant/après, mTLS et rate limiting, un juge LLM en CI, un
> modèle multilingue, et une déduplication des chunks voisins pour améliorer la
> précision@5. »

### Q20 — Pourquoi ce projet ?

> « Parce qu'il relie trois choses que j'aime : un produit utile, de l'ingénierie de
> données et d'IA, et une exigence de preuve. Un assistant qui cite ses sources et avoue
> ses limites, c'est plus intéressant qu'un chatbot qui a toujours l'air sûr de lui. »

---

## 8. Questions pièges

| Question | Mauvaise réponse | Bonne réponse |
|---|---|---|
| « Votre IA est-elle fiable à 100 % ? » | « Oui, grâce au RAG. » | « Non. Elle est sourcée et évaluée, mais elle peut se tromper. C'est pour ça qu'il y a des citations et une abstention. » |
| « Votre ROI est-il réel ? » | « Oui, on économise X euros. » | « C'est une estimation, pas une preuve causale. Les formules et les limites sont dans l'ADR. » |
| « Pourquoi si peu de tests ? » | « 11 suffisent. » | « 11 tests Java, 30 vérifications E2E, 44 étendues, 15 DeepEval. Ce qui n'est pas couvert est documenté. » |
| « Pourquoi ce modèle si simple ? » | « Parce que je n'avais pas le temps. » | « Parce qu'il est interprétable, calibré et adapté à 1 500 exemples. Un modèle plus gros n'aurait pas résolu le manque de données réelles. » |
| « Votre architecture est-elle prête pour la production ? » | « Oui. » | « Non, pas entièrement : mTLS, rate limiting et rotation des secrets manquent. Le socle est prêt, pas l'exploitation à grande échelle. » |

---

## 9. Ce qu'il ne faut pas dire

- « Zéro hallucination. »
- « F1 de 100 % en production. »
- « Le ROI est prouvé. »
- « C'est prêt pour la production. »
- « Il suffit de… » (minimiser une brique complexe).
- « Ce n'est qu'un prototype » (minimiser son propre travail).
- Citer un chiffre sans son jeu de données.

---

## 10. Checklist

### J-7

- [ ] Stack relancée depuis zéro, sans erreur.
- [ ] Documents de démonstration indexés.
- [ ] Comptes de démonstration testés.
- [ ] Captures d'écran à jour.
- [ ] PDF de soutenance exporté et relu.
- [ ] Démo répétée deux fois en 4 minutes.

### J-1

- [ ] Batterie chargée, câble HDMI.
- [ ] Mode avion / notifications coupées.
- [ ] Ollama et les modèles présents (`ollama list`).
- [ ] `.env` avec les secrets de démonstration.
- [ ] Plan B : captures + rapports dans un dossier local.
- [ ] Une copie du PDF sur clé USB.

### Jour J

- [ ] Arriver 15 minutes avant.
- [ ] Lancer la stack et vérifier `/health`.
- [ ] Ouvrir les onglets dans l'ordre de la démo.
- [ ] Fermer tout ce qui peut afficher une notification.
- [ ] Respirer. Le jury veut comprendre, pas piéger.

---

## 11. Plan B hors ligne

Si la démo live n'est pas possible :

1. Montrer les captures `.run/ui/01-login.png` … `06-users.png`.
2. Montrer `scripts/e2e_test.py` et son rapport : **30/30**.
3. Montrer `docs/models/classification_report.md` : F1 synthétique vs réel.
4. Montrer `docs/models/model_card.md` : usage, limites, maintenance.
5. Montrer `documentation/09-ia-rag.md` : pipeline et résultats.
6. Montrer l'onglet **Actions** de GitHub : CI, SBOM, images.

**Phrase de transition** : « La démo live n'est pas disponible sur cette machine, voici les
preuves d'exécution et les rapports générés. »

---

## 12. Export PDF

Le PDF est généré à partir de ce document avec Chrome headless :

```bash
py -3 scripts/md_to_pdf.py SOUTENANCE.md SOUTENANCE.pdf
```

Ou manuellement :

```bash
pandoc SOUTENANCE.md -o SOUTENANCE.pdf --pdf-engine=xelatex \
  -V geometry:margin=2cm -V lang=fr
```

**Conseil** : vérifier que les tableaux ne sont pas coupés entre deux pages et que les
accents sont corrects. Le script peut aussi conserver le HTML intermédiaire avec
`--html .run/soutenance.html`.

---

*Document de soutenance — SmartDesk · 2026*

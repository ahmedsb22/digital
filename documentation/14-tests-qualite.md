# 14 — Tests et qualité

## 1. Pyramide de tests

```mermaid
flowchart TB
    E2E["Bout en bout<br/>e2e_test.py · full_check.py · ui_check.py"]
    INT["Intégration<br/>MockMvc · Testcontainers · Kafka"]
    UNIT["Unitaires<br/>JWT · exceptions · passerelle LLM · chunking"]
    EVAL["Évaluations<br/>RAG · DeepEval · ML"]

    UNIT --> INT --> E2E
    EVAL --> E2E
```

| Niveau | Ce qu'il vérifie | Coût | Fréquence |
|---|---|---|---|
| Unitaire | Logique isolée | ms | À chaque commit |
| Intégration | HTTP + base réelle | secondes | À chaque commit |
| E2E | Parcours complet via gateway | minutes | Avant démo / CI |
| Évaluations | Qualité IA | minutes | CI + avant soutenance |

---

## 2. Tests Java

| Suite | Contenu | Résultat |
|---|---|---|
| `JwtServiceTest` (common) | Génération, validation, expiration, altération | 4/4 |
| `JwtServiceTest` (auth) | Variante service | ✅ |
| `AuthFlowIT` | Inscription, doublon, login, mauvais mot de passe, profil | 2/2 |
| `TicketFlowIT` | Création, commentaire, prise en charge, 403, suppression admin | 1/1 |
| `KnowledgeBaseFlowIT` | Upload + indexation, stats, refus agent, suppression admin | 2/2 |
| `NotificationFlowIT` | Notification interne, lecture, compteur | 2/2 |
| `TicketPersistenceIT` | PostgreSQL éphémère via Testcontainers | conditionnel |
| `TicketEventPublishingIT` | Publication d'événement | conditionnel |
| `TicketEventKafkaIT` | Consommation Kafka | conditionnel |
| `ApiExceptionHandlerTest` | Mapping des erreurs | ✅ |

**Total historisé : 11 tests, 0 échec** (`BUILD SUCCESS`).

Les tests Testcontainers sont annotés `@Testcontainers(disabledWithoutDocker = true)` :
ils s'exécutent quand Docker est disponible et sont ignorés proprement sinon. C'est un
choix explicite pour que la suite reste verte sur une machine sans démon Docker
accessible.

```bash
source .run/db.env && export SMARTDESK_DB_IT=true && mvn test
```

---

## 3. Tests du service IA

| Suite | Contenu |
|---|---|
| `test_llm_gateway.py` | 10 tests : 429 → bascule, 402, 3 timeouts → circuit ouvert, panne totale, 401 non retentable, JSON, tools, streaming, bascule streaming |

```bash
cd ai-service && python -m pytest tests/ -q
```

**Ce qui est couvert** : la logique de sélection, la classification des erreurs, l'état du
disjoncteur, le parsing JSON et les appels d'outils.

---

## 4. Scénario de bout en bout

```bash
.venv/Scripts/python scripts/e2e_test.py
```

Couverture : santé gateway, 401 sans jeton, inscription/login/mauvais mot de passe,
profil, chat RAG sourcé + historique, création de ticket + commentaire + prise en charge +
statistiques, notifications, import et indexation d'un document, recherche vectorielle,
stats KB, refus de suppression pour un agent, suppression admin, liste des utilisateurs,
403 collaborateur, santé IA.

**Résultat : 30/30.**

### Scénario étendu

```bash
.venv/Scripts/python scripts/full_check.py
```

Ajoute : CRUD tickets complet, téléchargement/réindexation KB, notifications lues,
agent. **Résultat : 44/44** (23/11/2026).

```mermaid
flowchart LR
    A["e2e_test.py<br/>30 vérifications"] --> C["Parcours nominal"]
    B["full_check.py<br/>44 vérifications"] --> D["Parcours étendu"]
    C --> E["Verdict"]
    D --> E
```

---

## 5. Évaluation RAG

```bash
.venv/Scripts/python scripts/eval_rag.py --compare
```

| Jeu | Stratégie | hit@1 | hit@5 | MRR | précision@5 |
|---|---|---|---|---|---|
| Facile | baseline | 100 % | 100 % | 1,000 | 0,829 |
| Facile | advanced | 100 % | 100 % | 1,000 | 0,886 |
| Difficile | baseline | 38 % | 88 % | 0,625 | 0,450 |
| Difficile | advanced | **88 %** | **100 %** | **0,906** | **0,625** |

**Seuil CI** : `hit@5 ≥ 0,30` (le rappel ne doit pas s'effondrer).

### DeepEval

```bash
.venv/Scripts/python scripts/eval_deepeval.py --no-judge
```

- `PatternMatchMetric` sur la citation `[S1]`, la longueur minimale et le mot-clé métier.
- **15/15**, 100 % de citations, 100 % de mots-clés.
- Juge LLM optionnel (`--judge ollama` ou `--judge openai`).

```mermaid
flowchart TD
    A["15 questions"] --> B["Réponse RAG"]
    B --> C{"Citation [S1] ?"}
    B --> D{"Longueur >= 80 ?"}
    B --> E{"Mot-clé métier ?"}
    C & D & E --> F["Score déterministe"]
    F --> G{"Seuils atteints ?"}
    G -->|"oui"| H["CI verte"]
    G -->|"non"| I["CI rouge"]
```

---

## 6. Évaluation ML

```bash
python scripts/eval_ml.py
```

- F1 macro réel, seuil **0,65**.
- Code de sortie non nul si le seuil n'est pas atteint → CI bloquante.

| Métrique | Valeur |
|---|---|
| F1 synthétique | 1,000 |
| F1 réel | 0,702 |
| Accuracy réelle | 0,653 |
| Abstentions | 7/49 |
| PSI | 0,0017 (stable) |

---

## 7. Vérification UI

```bash
.venv/Scripts/python scripts/ui_check.py
```

Parcours navigateur : connexion, dashboard, assistant, tickets, base de connaissances,
utilisateurs. Vérifie l'absence d'erreurs JavaScript et de requêtes échappées.

**Résultat mesuré** : 0 erreur JS, 0 requête échouée.

---

## 8. Charge

```bash
python scripts/load_test.py
```

Le script mesure la latence et le débit sur les endpoints principaux. Il ne remplace pas
un test de charge de production (pas de scénario distribué, pas de montée en charge
progressive), mais il donne un ordre de grandeur.

---

## 9. Portes CI

| Job | Seuil | Bloquant |
|---|---|---|
| `backend` | `mvn verify` | ✅ |
| `ai-service` | `compileall` + `pip-audit` | ✅ |
| `frontend` | `npm audit` + build | ✅ |
| `ml-eval` | F1 réel ≥ 0,65 | ✅ |
| `rag-eval` | hit@5 ≥ 0,30 | ✅ |
| `security` | Trivy CRITICAL/HIGH | ⚠️ (rapport) |
| `manifests` | `kubeconform -strict` | ✅ |
| `eval.yml` | DeepEval | ✅ |

```mermaid
flowchart LR
    P["Commit"] --> B["Build"]
    B --> T["Tests"]
    T --> M["ML gate"]
    M --> R["RAG gate"]
    R --> S["Sécurité"]
    S --> D["Déployable"]
```

---

## 10. Ce qui n'est pas couvert

| Zone | Raison | Risque |
|---|---|---|
| Tests de charge distribués | Pas d'outil ni d'infra | Moyen |
| Tests d'intrusion | Hors périmètre | Moyen |
| Tests multi-navigateurs | Un seul navigateur | Faible |
| Tests de migration de données réelles | Données de démo | Faible |
| Juge LLM en CI | Coût / RAM | Moyen |
| Cross-encoder en CI | Modèle lourd | Faible |
| Tests de reprise après sinistre | Pas de scénario | Moyen |

Ces manques sont **assumés et documentés** : ils ne sont pas présentés comme couverts.

---

## 11. Reproductibilité

| Élément | Comment |
|---|---|
| Dataset | SHA-256 dans `champion.json` et `comparison.json` |
| Entraînement | Seed 42, split fixe |
| RAG | Questions figées dans `eval_rag.py` |
| E2E | Comptes et documents de démonstration déterministes |
| CI | Versions figées (JDK 21, Node 20, Python 3.11) |

**Un résultat sans commande reproductible n'est pas un résultat.** Chaque chiffre de cette
documentation est rattaché à un script du dépôt.

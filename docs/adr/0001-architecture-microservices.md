# ADR 0001 — Architecture microservices et une base par service

## Contexte

SmartDesk doit couvrir quatre domaines distincts (identité, tickets, base de
connaissances, notifications) plus un service IA spécialisé (pgvector, embeddings,
génération). Le projet est un PFE soumis à une contrainte forte de 4 Go de RAM sur la
machine de validation, tout en devant rester démontrable et testable.

## Décision

- Un **point d'entrée unique** (`api-gateway`) valide le JWT et propage l'identité via
  les en-têtes `X-User-*`, qu'il écrase systématiquement.
- **Une base PostgreSQL par service** (`auth_db`, `ticket_db`, `kb_db`,
  `notification_db`, `ai_db`), avec migrations Flyway sauf pour `ai_db` (schéma créé au
  démarrage).
- Le **service IA est le seul** à connaître pgvector ; le service KB reste la source de
  vérité des métadonnées documentaires.
- Les échanges asynchrones passent par Kafka (`ticket-events`), les appels internes
  synchrones par HTTP avec `INTERNAL_TOKEN`.

## Alternatives écartées

- **Monolithe** : plus simple à déployer, mais ne permet pas de démontrer l'isolation,
  les migrations par domaine ni le routage.
- **Base partagée** : réduit le nombre de conteneurs, mais crée un couplage fort et
  empêche l'évolution indépendante des schémas.

## Conséquences

- **Positives** : frontières claires, tests d'intégration par service, gateway unique
  pour la sécurité, possibilité de monter chaque service séparément.
- **Négatives** : 5 JVM + PostgreSQL + Kafka dépassent vite 4 Go ; la validation Docker
  complète nécessite une machine plus large ou des profils exclusifs.
- **Dette assumée** : `ai_db` n'a pas de migrations versionnées ; à corriger avant T05.

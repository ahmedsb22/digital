# ADR 0002 — RAG avancé plutôt que Naive RAG

## Contexte

Les questions réelles des collaborateurs sont mal formulées (« je bosse de la maison,
rien ne marche ») et ne partagent pas le vocabulaire des procédures (« VPN »,
« authentification à deux facteurs »). Une recherche vectorielle directe sur la question
brute rate les paraphrases.

## Décision

Deux stratégies coexistent, comparables sur les mêmes questions :

1. **baseline** (Naive RAG) : embedding de la question → cosinus top-k → prompt.
2. **advanced** (défaut) :
   - **pre-retrieval** : réécriture par LLM (JSON) avec **garantie d'expansions métier**
     déterministes, repli heuristique si le LLM échoue ;
   - **retrieval** : recherche sur la question réécrite **et** sur la question brute,
     fusion sans doublon ;
   - **post-retrieval** : rerank hybride `0,55 × vecteur + 0,30 × BM25 + 0,15 × titre`
     (ou classement listwise par LLM avec `RAG_RERANK_MODE=llm`) ;
   - génération avec citation obligatoire `[S1]…` et extrait de repli si le LLM tombe.

## Mesures (15 questions, top_k = 5)

| Jeu | baseline hit@1 | advanced hit@1 | baseline MRR | advanced MRR |
|---|---|---|---|---|
| Facile | 100 % | 100 % | 1,000 | 1,000 |
| Difficile (paraphrases) | 38 % | **88 %** | 0,625 | **0,906** |

Coût : la réécriture LLM ajoute ~5–7 s par question sur CPU ; le rerank hybride prend
~4 ms.

## Alternatives écartées

- **Cross-encoder** : meilleur en précision, mais ~90 Mo à 2 Go de RAM et un temps de
  calcul incompatible avec la machine de validation.
- **RAGAS** : remplacé par DeepEval (métriques déterministes disponibles hors ligne).

## Conséquences

- **Positives** : gain massif sur les paraphrases, comportement dégradé mais utile quand
  le LLM est indisponible, coût de rerank négligeable.
- **Négatives** : latence accrue en mode advanced, précision@5 encore limitée par les
  chunks voisins (0,625), dépendance à la qualité de la réécriture.

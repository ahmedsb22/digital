# ADR 0006 — Cross-encoder en option mesurée, hybride par défaut
## Contexte
Le rerank hybride (BM25 + vecteur + titre) plafonne à précision@5 = 0,625.
## Décision
`RAG_RERANK_MODE=cross_encoder` charge `ms-marco-MiniLM-L-6-v2` à la demande, avec
repli automatique sur l'hybride en cas d'échec mémoire. Défaut inchangé : `hybrid`.
## Alternatives écartées
Cross-encoder permanent (RAM), rerank LLM systématique (5–7 s/question sur CPU).
## Conséquences
+ Gain de précision activable et **mesuré** via `eval_rag.py`.
− Deux chemins de code à maintenir ; le modèle n'est pas multilingue (FR dégradé).

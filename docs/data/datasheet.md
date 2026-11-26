# Fiche de données
| Jeu | Origine | Taille | is_synthetic | Usage autorisé |
|---|---|---|---|---|
| train_synthetic.csv | générateur déterministe (seed 42) | 300 | true | entraînement uniquement |
| eval_manual.csv | rédigé à la main | 10 | false | évaluation, promotion |
| llm_calls / feedback | production | variable | false | ROI, FinOps |
Biais connus : 5 catégories équilibrées artificiellement ; français uniquement ;
aucune donnée personnelle envoyée à une API externe.

# Rapport de classification — SmartDesk

- **Modèle** : TF-IDF (1-2 g) + LogisticRegression **calibré** (sigmoid) + abstention
- **Seuil d'abstention** : 0.6 (confiance < seuil → `OTHER`, validation humaine)
- **Dataset synthétique** : `data-platform/ml/train_synthetic.csv` (sha256 `fc311ddc3d4b342a…`)
- **Jeu réel** : `data-platform/ml/eval_manual.csv` (sha256 `c2f688d7d2781c82…`, 49 exemples écrits à la main)
- **Entraîné le** : 2026-11-27T19:13:05.078057+00:00

## 1) Synthétique (borne haute, split 20 %)

- **Accuracy** : 1.0000
- **F1 macro** : 1.0000
- **F1 macro (CV 5-fold)** : 1.0000 ± 0.0000

| Classe | Précision | Rappel | F1 | Support |
|--------|-----------|--------|----|---------|
| RESEAU | 1.0000 | 1.0000 | 1.0000 | 60 |
| ACCES | 1.0000 | 1.0000 | 1.0000 | 60 |
| MATERIEL | 1.0000 | 1.0000 | 1.0000 | 60 |
| LOGICIEL | 1.0000 | 1.0000 | 1.0000 | 60 |
| EMAIL | 1.0000 | 1.0000 | 1.0000 | 60 |

## 2) Réel (honnête, écrit à la main)

- **Accuracy** : 0.6531
- **F1 macro** : 0.7020
- **Abstentions** : 7 / 49 (confiance < 0.6)

| Classe | Précision | Rappel | F1 | Support |
|--------|-----------|--------|----|---------|
| RESEAU | 0.6667 | 0.6000 | 0.6316 | 10 |
| ACCES | 0.6250 | 0.5556 | 0.5882 | 9 |
| MATERIEL | 0.8000 | 0.8000 | 0.8000 | 10 |
| LOGICIEL | 0.7500 | 0.6000 | 0.6667 | 10 |
| EMAIL | 1.0000 | 0.7000 | 0.8235 | 10 |

## 3) Analyse de l'écart & limites

- Écart synthétique − réel : **+0.2980** (F1).
- Le synthétique est templatisé → il surestime la performance (borne haute).
- Le jeu réel (phrases variées, bruit) reflète mieux la production ; l'écart est **assumé et documenté**.
- L'abstention sous seuil renvoie `OTHER` → validation humaine (pas de faux positif silencieux).
- Limites : français uniquement, 5 catégories, pas de données personnelles réelles.
- ✅ Objectif F1 réel > 0.70 **atteint**.

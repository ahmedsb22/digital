# Baseline SmartDesk

Généré le 2026-11-26 16:01 sur asus.

## État de la stack
- PostgreSQL : `127.0.0.1:${DB_PORT:-?}`
- Services Java (5) : `auth / ticket / kb / notification / gateway`
- Service IA : FastAPI (FastAPI + pgvector)
- Frontend : React + Vite

## Résultats mesurés
| Vérification | Exit code |
|---|---|
| pytest passerelle LLM | `0` |
| e2e_test.py | `2` |
| full_check.py | `2` |

## Configuration LLM
- Fournisseur principal : DeepInfra (OpenAI-compatible)
- Repli : Ollama local (qwen2.5-coder:1.5b)
- Passerelle avec disjoncteur : 10 tests pytest (429, timeouts, panne totale, JSON, tools, streaming)

## Limites connues
- Machine de validation : 4 Go de RAM (WSL 3,5 Go)
- Ollama qwen:latest OOM sur cette machine → repli sur coder 1.5b
- DeepInfra 402 si solde nul → bascule automatique sur Ollama

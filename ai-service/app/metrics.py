from prometheus_client import Counter, Histogram, Gauge

LLM_REQUESTS = Counter("llm_requests_total", "Nombre d'appels LLM", ["provider", "model", "route", "status"])
LLM_LATENCY = Histogram("llm_latency_seconds", "Latence des appels LLM", ["provider", "model"], buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0))
LLM_FALLBACK = Counter("llm_fallback_total", "Nombre de bascules", ["from_provider", "to_provider"])
LLM_BREAKER = Gauge("llm_breaker_state", "État du disjoncteur (0=closed, 1=open)", ["provider"])
LLM_TOKENS = Counter("llm_tokens_total", "Nombre de tokens", ["provider", "direction"])
LLM_COST = Counter("llm_cost_usd_total", "Coût estimé USD", ["provider", "model"])

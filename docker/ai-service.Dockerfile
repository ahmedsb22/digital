FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY ai-service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY ai-service/ ./

# Modèle champion (ML) versionné : consommé par POST /api/ai/classify.
# `models/` est à la racine du dépôt (contexte de build = racine).
COPY models/ ./models/

RUN useradd --create-home --shell /usr/sbin/nologin smartdesk \
    && chown -R smartdesk:smartdesk /app
USER smartdesk

EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=10s --start-period=30s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/ai/health', timeout=8).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

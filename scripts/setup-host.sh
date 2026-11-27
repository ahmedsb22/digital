#!/usr/bin/env bash
# Prépare l'hôte WSL pour exécuter les tests SmartDesk :
#  - dépendances Python (PEP 668 : --user --break-system-packages)
#  - JDK 21 persistant (Maven)
#  - IP Ollama (hôte Windows) écrite dans .env (délimiteur | pour éviter le /)
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

echo "== [1/3] Dépendances Python =="
python3 -m pip install --user --break-system-packages \
  httpx scikit-learn pandas joblib deepeval playwright || true
python3 -m playwright install chromium || true

echo "== [2/3] JDK 21 (persistant) =="
JDK=/usr/lib/jvm/java-21-openjdk-amd64
if [ -d "$JDK" ]; then
  export JAVA_HOME="$JDK"
  export PATH="$JAVA_HOME/bin:$PATH"
  grep -q "JAVA_HOME=$JDK" "$HOME/.bashrc" 2>/dev/null || {
    echo "export JAVA_HOME=$JDK" >> "$HOME/.bashrc"
    echo 'export PATH="$JAVA_HOME/bin:$PATH"' >> "$HOME/.bashrc"
  }
  java -version
else
  echo "JDK 21 absent : sudo apt install -y openjdk-21-jdk"
fi

echo "== [3/3] IP Ollama (hôte Windows) =="
WINIP=$(ip route show default 2>/dev/null | awk '/default/ {print $3}')
if [ -n "${WINIP:-}" ]; then
  # Délimiteur | : l'URL contient des /, sinon sed échoue.
  sed -i "s|^DOCKER_OLLAMA_URL=.*|DOCKER_OLLAMA_URL=http://${WINIP}:11434|" .env
  echo "Ollama -> http://${WINIP}:11434"
  grep '^DOCKER_OLLAMA_URL=' .env
else
  echo "Impossible de détecter l'IP hôte (met DOCKER_OLLAMA_URL manuellement)."
fi

echo
echo "Terminé. Relance l'IA puis teste :"
echo "  docker compose --profile core up -d ai-assistant-service"
echo "  curl -s http://localhost:8001/api/ai/health | jq '.embedding_provider'"
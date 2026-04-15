#!/bin/bash
set -e

OLLAMA_URL="${OLLAMA_BASE_URL:-http://ollama:11434}"
CHAT_MODEL="${OLLAMA_CHAT_MODEL:-llama3.2:1b}"
EMBED_MODEL="${OLLAMA_EMBED_MODEL:-nomic-embed-text:latest}"

echo "Waiting for Ollama to be ready at $OLLAMA_URL ..."
until curl -sf "$OLLAMA_URL/api/tags" > /dev/null 2>&1; do
    sleep 2
done
echo "Ollama is ready."

# Pull models only if not already present
pull_if_missing() {
    local model="$1"
    if curl -sf "$OLLAMA_URL/api/tags" | grep -q "\"name\":\"$model\""; then
        echo "Model '$model' already present, skipping pull."
    else
        echo "Pulling model '$model' ..."
        curl -sf -X POST "$OLLAMA_URL/api/pull" -d "{\"name\":\"$model\"}" \
            --no-buffer | grep -E '"status"' || true
        echo "Model '$model' pulled."
    fi
}

pull_if_missing "$CHAT_MODEL"
pull_if_missing "$EMBED_MODEL"

echo "Starting Ollix app..."
exec chainlit run app.py --host 0.0.0.0 --port 8000

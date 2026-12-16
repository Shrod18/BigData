#!/bin/bash
# --- LANGFLOW PROXY STOP ---
pkill -TERM -u "$(id -u)" -f "^socat TCP4-LISTEN:7862," || true

# --- OPERATON STOP ---
"$HOME/BigData/stop-operaton.sh" || true
# --- OPERATON STOP END ---

# --- AIRFLOW PROXY STOP ---
pkill -TERM -u "$(id -u)" -f "^socat .*TCP4-LISTEN:8087," || true
rm -f "$HOME/.local/state/bigdata/airflow-proxy.pid"
# --- AIRFLOW PROXY STOP END ---


# --- AIRFLOW STOP ---
echo "Arret Airflow..."
(cd "$HOME/BigData" && docker compose --profile airflow rm -s -f airflow)
# --- AIRFLOW STOP END ---


PROJECT="$HOME/BigData"
STATE="$HOME/.local/state/bigdata"


echo ""
echo "=========================================="
echo "        ARRET INFRA BIGDATA"
echo "=========================================="
echo ""


# ============================================================
# STREAMLIT
# ============================================================

echo "Arret Streamlit..."

pkill -f "streamlit run.*dashboard.py" \
    2>/dev/null || true


# Stop dbt before stopping its data source.
echo "Arrêt du worker dbt..."
if [ -f "$PROJECT/dbt_worker.py" ]; then
    if ! "$PROJECT/.venv/bin/python" "$PROJECT/dbt_worker.py" --stop; then
        echo "ERREUR : worker dbt encore actif ; RustFS conservé."
        exit 1
    fi
fi

# ============================================================
# OPENCODE
# ============================================================

echo "Arret OpenCode..."

pkill -f "opencode serve" \
    2>/dev/null || true


# ============================================================
# SYNCHRONISATIONS
# ============================================================

echo "Arret synchronisations..."

pkill -f "sync-opencode-log.sh" \
    2>/dev/null || true

pkill -f "sync-opencode-s3.sh" \
    2>/dev/null || true


# ============================================================
# SPARK BATCH
# ============================================================

echo "Arret job Spark / Rustfs eventuel..."

pkill -f "spark_dashboard_export.py" \
    2>/dev/null || true
pkill -f "rustfs_dashboard_export.py" \
    2>/dev/null || true

# ============================================================
# DOCSIFY
# ============================================================

echo ""
echo "Arrêt de Docsify..."

DOCSIFY_PID="$STATE/docsify.pid"

if [ -f "$DOCSIFY_PID" ]; then

    PID=$(cat "$DOCSIFY_PID")

    if kill -0 "$PID" 2>/dev/null; then
        kill "$PID" 2>/dev/null
        echo "Docsify arrêté."
    else
        echo "Docsify n'était plus actif."
    fi

    rm -f "$DOCSIFY_PID"

else

    # Sécurité si le fichier PID n'existe plus
    pkill -f "http.server 3000" 2>/dev/null || true

    echo "Docsify arrêté si présent."
fi

# ============================================================
# PID
# ============================================================

rm -f \
    "$STATE/streamlit.pid" \
    "$STATE/opencode.pid" \
    "$STATE/opencode-sync.pid" \
    "$STATE/s3-sync.pid" \
    "$STATE/spark-export.pid" \
    "$STATE/llm-metrics.pid"


echo ""
echo "Services batch arrêtés."
echo ""

# ==========================================================
# ARRET STACK TEMPS REEL : REDPANDA + ARROYO + SPARK
# ==========================================================

echo
echo "======================================"
echo "  ARRET STREAMING BIGDATA"
echo "======================================"

PROJECT="${PROJECT:-$HOME/BigData}"
STATE="$HOME/.local/state/bigdata"

echo
echo "[STOP] Spark Structured Streaming..."
pkill -f "$PROJECT/spark_redpanda_stream.py" 2>/dev/null || true
rm -f "$STATE/spark-redpanda-stream.pid"
echo "✅ Spark Streaming arrêté."

echo
echo "[STOP] Arroyo Cluster..."
pkill -f "$HOME/.cargo/bin/arroyo cluster" 2>/dev/null || true
pkill -f "$HOME/.cargo/bin/arroyo worker" 2>/dev/null || true
rm -f "$STATE/arroyo-cluster.pid"
echo "✅ Arroyo arrêté."

echo
echo "[STOP] Producteur Redpanda..."
pkill -f "$PROJECT/redpanda_producer.py" 2>/dev/null || true
rm -f "$STATE/redpanda-producer.pid"
echo "✅ Producteur arrêté."


# --- LLM METRICS STOP ---

echo
echo "[STOP] Métriques LLM..."

pkill -f "$PROJECT/llm_metrics_producer.py" \
    2>/dev/null || true

rm -f "$STATE/llm-metrics.pid"

echo "✅ Collecteur métriques LLM arrêté."

# --- LLM METRICS STOP END ---

echo
echo "[STOP] Redpanda..."
if [ -x "$PROJECT/stop-redpanda.sh" ]; then
    "$PROJECT/stop-redpanda.sh" || true
else
    echo "⚠️ stop-redpanda.sh introuvable."
fi

echo
echo "✅ Stack streaming arrêtée."


# --- OBSERVABILITY STOP ---

echo
echo "======================================"
echo "  ARRET PROMETHEUS / GRAFANA"
echo "======================================"

if [ -f "$HOME/BigData/docker-compose.observability.yml" ]; then
    cd "$HOME/BigData"

    docker compose \
        -f docker-compose.observability.yml \
        down

    echo "✅ Prometheus / Grafana arrêtés."
fi

# --- OBSERVABILITY STOP END ---

# ============================================================
# RUSTFS
# ============================================================

echo "Arret RustFS..."

cd "$PROJECT" || exit 1

if docker compose version >/dev/null 2>&1; then

    docker compose down

else

    docker-compose down

fi


echo "Infrastructure BigData arrêtée (volumes conservés)."

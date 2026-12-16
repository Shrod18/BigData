#!/bin/bash
export DBT_INTERVAL_SECONDS=0

PROJECT="$HOME/BigData"
STATE="$HOME/.local/state/bigdata"

mkdir -p "$STATE"

cd "$PROJECT" || exit 1


echo ""
echo "=========================================="
echo "       DEMARRAGE INFRA BIGDATA"
echo "=========================================="
echo ""


# ============================================================
# 1/8 - PYTHON
# ============================================================

echo "[1/8] Environnement Python..."

if [ ! -f "$PROJECT/.venv/bin/activate" ]; then
    echo "ERREUR : .venv introuvable."
    exit 1
fi

source "$PROJECT/.venv/bin/activate"

PYTHON="$PROJECT/.venv/bin/python"

echo "$($PYTHON --version)"


# ============================================================
# 2/8 - RUSTFS
# ============================================================

echo ""
echo "[2/8] RustFS..."

if docker compose version >/dev/null 2>&1; then
    docker compose up -d
else
    docker-compose up -d
fi

echo "Attente de RustFS..."

for i in {1..20}
do
    if curl -s \
        -o /dev/null \
        http://127.0.0.1:9000
    then
        echo "RustFS operationnel."
        break
    fi

    sleep 1
done


# ============================================================
# 3/8 - OPENCODE
# ============================================================

echo ""
echo "[3/8] OpenCode..."

OPENCODE_BIN="$(
    command -v opencode 2>/dev/null || true
)"

if [ -z "$OPENCODE_BIN" ] \
   && [ -x "$HOME/.opencode/bin/opencode" ]
then
    OPENCODE_BIN="$HOME/.opencode/bin/opencode"
fi

if [ -n "$OPENCODE_BIN" ]; then

    if pgrep -f "opencode serve" >/dev/null; then
        echo "OpenCode deja actif."
    else
        nohup "$OPENCODE_BIN" serve \
            > "$STATE/opencode.log" \
            2>&1 &

        echo $! > "$STATE/opencode.pid"

        echo "OpenCode demarre."
    fi

else
    echo "OpenCode introuvable."
fi


# ============================================================
# 4/8 - SYNC LOGS
# ============================================================

echo ""
echo "[4/8] Synchronisation logs..."

if [ -f "$PROJECT/sync-opencode-log.sh" ]; then

    chmod +x "$PROJECT/sync-opencode-log.sh"

    if pgrep -f "sync-opencode-log.sh" >/dev/null; then
        echo "Sync logs deja active."
    else
        nohup "$PROJECT/sync-opencode-log.sh" \
            > "$STATE/opencode-sync.log" \
            2>&1 &

        echo $! > "$STATE/opencode-sync.pid"

        echo "Sync logs demarree."
    fi

else
    echo "Script sync logs introuvable."
fi


# ============================================================
# 5/8 - SYNC FICHIERS S3
# ============================================================

echo ""
echo "[5/8] Synchronisation fichiers..."

SYNC_SCRIPT=""

if [ -f "$PROJECT/sync-opencode-s3.sh" ]; then

    SYNC_SCRIPT="$PROJECT/sync-opencode-s3.sh"

elif [ -f "$HOME/sync-opencode-s3.sh" ]; then

    SYNC_SCRIPT="$HOME/sync-opencode-s3.sh"

fi

if [ -n "$SYNC_SCRIPT" ]; then

    chmod +x "$SYNC_SCRIPT"

    if pgrep -f "sync-opencode-s3.sh" >/dev/null; then
        echo "Sync S3 deja active."
    else
        nohup "$SYNC_SCRIPT" \
            > "$STATE/s3-sync.log" \
            2>&1 &

        echo $! > "$STATE/s3-sync.pid"

        echo "Sync S3 demarree."
    fi

else
    echo "Aucun script sync S3."
fi


# ============================================================
# 6/8 - STREAMLIT
# ============================================================

echo ""
echo "[6/8] Dashboard Streamlit..."

if ss -ltn | grep -q ':8501'; then

    echo "Dashboard deja actif."

else

    nohup "$PYTHON" \
        -m streamlit run \
        "$PROJECT/dashboard.py" \
        --server.headless true \
        --server.fileWatcherType none \
        > "$STATE/streamlit.log" \
        2>&1 &

    echo $! > "$STATE/streamlit.pid"

    echo "Dashboard demarre."
fi


# ============================================================
# 7/8 - DOCSIFY
# ============================================================

echo ""
echo "[7/8] Documentation Docsify..."

if [ ! -f "$PROJECT/docs/index.html" ]; then

    echo "ERREUR : docs/index.html introuvable."

elif ss -ltn | grep -q ':3000'; then

    echo "Docsify deja actif."

else

    nohup "$PYTHON" \
        -m http.server 3000 \
        --directory "$PROJECT/docs" \
        > "$STATE/docsify.log" \
        2>&1 &

    echo $! > "$STATE/docsify.pid"

    echo "Docsify demarre."
fi


# ============================================================
# 8/8 - INVENTAIRE RUSTFS
# ============================================================

echo ""
echo "[8/8] Inventaire RustFS..."

if pgrep -f "rustfs_dashboard_export.py" >/dev/null; then

    echo "Inventaire RustFS deja en cours."

else

    nohup "$PYTHON" \
        "$PROJECT/rustfs_dashboard_export.py" \
        > "$STATE/rustfs-export.log" \
        2>&1 &

    echo $! > "$STATE/rustfs-export.pid"

    echo "Inventaire RustFS lance en arriere-plan."
fi


# ============================================================
# FIN
# ============================================================

echo ""
echo "=========================================="
echo "        INFRA BIGDATA DEMARREE"
echo "=========================================="
echo ""

echo "Dashboard Streamlit :"
echo "  http://localhost:8501"

echo ""

echo "Documentation Docsify :"
echo "  http://localhost:3000"

echo ""

echo "RustFS :"
echo "  http://localhost:9001"

echo ""

echo "API S3 RustFS :"
echo "  http://localhost:9000"

echo ""

echo "Spark :"
echo "  lancement manuel depuis le dashboard"

echo ""

echo "Logs :"
echo "  $STATE"

echo ""


# ==========================================================
# --- LANGFLOW START ---

echo ""
echo "======================================"
echo "  DEMARRAGE LANGFLOW"
echo "======================================"

cd "$HOME/BigData"

if timeout 120s docker compose -p bigdata-langflow \
    -f docker-compose.langflow.yml up -d; then

    LANGFLOW_IP=$(docker inspect \
        -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' \
        bigdata-langflow)

    pkill -TERM -u "$(id -u)" \
        -f '^socat TCP4-LISTEN:7862,' || true

    if [[ "$LANGFLOW_IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then

        nohup socat \
            TCP4-LISTEN:7862,bind=127.0.0.1,reuseaddr,fork \
            TCP4:"$LANGFLOW_IP":7860 \
            > /tmp/langflow-proxy.log 2>&1 < /dev/null &

        echo "Langflow : http://localhost:7862"
        echo "Initialisation du serveur en cours."

    else
        echo "ERREUR : adresse IP Langflow invalide."
    fi

else
    echo "ERREUR : impossible de demarrer Langflow."
fi

# --- LANGFLOW START END ---

# STACK TEMPS REEL : REDPANDA + ARROYO + SPARK / ICEBERG
# ==========================================================

echo
echo "======================================"
echo "  STREAMING BIGDATA"
echo "======================================"

PROJECT="${PROJECT:-$HOME/BigData}"
STATE="$HOME/.local/state/bigdata"
mkdir -p "$STATE"

# ----------------------------------------------------------
# 1. REDPANDA
# ----------------------------------------------------------

echo
echo "[STREAM 1/6] Redpanda..."

if [ -x "$PROJECT/start-redpanda.sh" ]; then
    "$PROJECT/start-redpanda.sh" || true
else
    echo "⚠️ start-redpanda.sh introuvable."
fi

echo "Attente de Kafka sur 127.0.0.1:19092..."

KAFKA_OK=0

for i in $(seq 1 30); do
    if nc -z 127.0.0.1 19092 2>/dev/null; then
        KAFKA_OK=1
        break
    fi
    sleep 1
done

if [ "$KAFKA_OK" -ne 1 ]; then
    echo "❌ Redpanda / Kafka indisponible sur :19092"
else
    echo "✅ Redpanda opérationnel."
fi


# ----------------------------------------------------------
# 2. TOPICS ARROYO
# Création volontaire via le listener externe :19092
# ----------------------------------------------------------

echo
echo "[STREAM 2/6] Topics Arroyo..."

if [ "$KAFKA_OK" -eq 1 ] && [ -x "$PROJECT/.venv-spark35/bin/python" ]; then

    "$PROJECT/.venv-spark35/bin/python" - <<'PYTOPICS'
from confluent_kafka.admin import AdminClient, NewTopic

admin = AdminClient({
    "bootstrap.servers": "127.0.0.1:19092,127.0.0.1:29092,127.0.0.1:39092"
})

wanted = {
    "opencode.logs.arroyo2": 3,
    "opencode.processed.arroyo2": 3,
    "opencode.offsets.arroyo2": 3,
    "opencode.llm.metrics": 3,
}

existing = admin.list_topics(timeout=10).topics

to_create = [
    NewTopic(name, num_partitions=partitions, replication_factor=3)
    for name, partitions in wanted.items()
    if name not in existing
]

if to_create:
    futures = admin.create_topics(to_create)

    for name, future in futures.items():
        try:
            future.result()
            print(f"✅ Topic créé : {name}")
        except Exception as exc:
            print(f"⚠️ {name}: {exc}")

metadata = admin.list_topics(timeout=10)

for name in wanted:
    if name in metadata.topics:
        partitions = len(metadata.topics[name].partitions)
        print(f"✅ {name} ({partitions} partitions)")
    else:
        print(f"❌ Topic absent : {name}")
PYTOPICS

else
    echo "⚠️ Impossible de vérifier/créer les topics."
fi


# ----------------------------------------------------------
# 3. PRODUCTEUR OPENCODE -> REDPANDA
# ----------------------------------------------------------

echo
echo "[STREAM 3/6] Producteur OpenCode → Redpanda..."

# Evite qu'un ancien producteur sur opencode.logs continue.
pkill -f "$PROJECT/redpanda_producer.py" 2>/dev/null || true
sleep 1

if [ -x "$PROJECT/.venv-spark35/bin/python" ] && \
   [ -f "$PROJECT/redpanda_producer.py" ]; then

    nohup env \
        REDPANDA_BROKER="127.0.0.1:19092,127.0.0.1:29092,127.0.0.1:39092" \
        REDPANDA_TOPIC="opencode.logs.arroyo2" \
        "$PROJECT/.venv-spark35/bin/python" \
        "$PROJECT/redpanda_producer.py" \
        > "$STATE/redpanda-producer.log" 2>&1 &

    echo $! > "$STATE/redpanda-producer.pid"

    echo "✅ Producteur lancé."
    echo "   logs → opencode.logs.arroyo2"
else
    echo "⚠️ redpanda_producer.py ou .venv-spark35 introuvable."
fi


# --- LLM METRICS START ---

# ----------------------------------------------------------
# 4. METRIQUES LLM -> REDPANDA
# ----------------------------------------------------------

echo
echo "[STREAM 4/6] Métriques LLM..."

if pgrep -f "$PROJECT/llm_metrics_producer.py" >/dev/null; then

    echo "✅ Collecteur métriques LLM déjà actif."

elif [ -x "$PROJECT/.venv-spark35/bin/python" ] && \
     [ -f "$PROJECT/llm_metrics_producer.py" ]; then

    nohup "$PROJECT/.venv-spark35/bin/python" \
        "$PROJECT/llm_metrics_producer.py" \
        > "$STATE/llm-metrics.log" 2>&1 &

    echo $! > "$STATE/llm-metrics.pid"

    sleep 1

    if pgrep -f "$PROJECT/llm_metrics_producer.py" >/dev/null; then
        echo "✅ Collecteur métriques LLM lancé."
        echo "   → opencode.llm.metrics"
    else
        echo "⚠️ Le collecteur LLM s'est arrêté."
        echo "   Voir : $STATE/llm-metrics.log"
    fi

else

    echo "⚠️ llm_metrics_producer.py ou .venv-spark35 introuvable."

fi

# --- LLM METRICS START END ---


# ----------------------------------------------------------
# 5. ARROYO CLUSTER
# ----------------------------------------------------------

echo
echo "[STREAM 5/6] Arroyo Cluster..."

ARROYO_BIN="$HOME/.cargo/bin/arroyo"

# On ne veut plus utiliser l'ancien mode `arroyo run`.
pkill -f "$ARROYO_BIN run" 2>/dev/null || true

if pgrep -f "$ARROYO_BIN cluster" >/dev/null; then
    echo "✅ Arroyo Cluster déjà actif."
else
    if [ -x "$ARROYO_BIN" ]; then

        nohup "$ARROYO_BIN" cluster \
            > "$STATE/arroyo-cluster.log" 2>&1 &

        echo $! > "$STATE/arroyo-cluster.pid"

        echo "Attente d'Arroyo sur :5115..."

        for i in $(seq 1 30); do
            if nc -z 127.0.0.1 5115 2>/dev/null; then
                break
            fi
            sleep 1
        done

        if nc -z 127.0.0.1 5115 2>/dev/null; then
            echo "✅ Arroyo Cluster opérationnel."
        else
            echo "⚠️ Arroyo n'écoute pas encore sur :5115."
        fi
    else
        echo "⚠️ Binaire Arroyo introuvable : $ARROYO_BIN"
    fi
fi


# ----------------------------------------------------------
# 6. SPARK STRUCTURED STREAMING -> ICEBERG
# ----------------------------------------------------------

echo
echo "[STREAM 6/6] Spark Streaming → Iceberg..."

# Arrête une ancienne instance Spark Streaming éventuelle.
pkill -f "$PROJECT/spark_redpanda_stream.py" 2>/dev/null || true
sleep 1

if [ -x "$PROJECT/.venv-spark35/bin/python" ] && \
   [ -f "$PROJECT/spark_redpanda_stream.py" ]; then

    nohup env \
        JAVA_HOME="/usr/lib/jvm/java-17-openjdk-amd64" \
        PATH="/usr/lib/jvm/java-17-openjdk-amd64/bin:$PATH" \
        SPARK_LOCAL_IP="127.0.0.1" \
        REDPANDA_BROKER="127.0.0.1:19092,127.0.0.1:29092,127.0.0.1:39092" \
        REDPANDA_TOPIC="opencode.processed.arroyo2" \
        "$PROJECT/.venv-spark35/bin/python" \
        "$PROJECT/spark_redpanda_stream.py" \
        > "$STATE/spark-redpanda-stream.log" 2>&1 &

    echo $! > "$STATE/spark-redpanda-stream.pid"

    echo "✅ Spark Streaming lancé."
    echo "   opencode.processed.arroyo2"
    echo "              ↓"
    echo "   rustfs.opencode.logs_stream"
else
    echo "⚠️ spark_redpanda_stream.py ou .venv-spark35 introuvable."
fi


# ----------------------------------------------------------
# RESUME
# ----------------------------------------------------------

echo
echo "======================================"
echo "  STREAMING DEMARRE"
echo "======================================"

echo "Redpanda Console : http://localhost:8080"
echo "Kafka            : 127.0.0.1:19092"
echo "Arroyo           : http://localhost:5115"
echo
echo "Source Kafka     : opencode.logs.arroyo2"
echo "Sortie Arroyo    : opencode.processed.arroyo2"
echo "RustFS Parquet   : s3://opencode-data/arroyo/processed/"
echo "Iceberg          : rustfs.opencode.logs_stream"
echo
echo "Logs :"
echo "  $STATE/redpanda-producer.log"
echo "  $STATE/llm-metrics.log"
echo "  $STATE/arroyo-cluster.log"
echo "  $STATE/spark-redpanda-stream.log"
echo



# --- OBSERVABILITY START ---

if [ "${ENABLE_MONITORING:-0}" = "1" ]; then

    echo "Demarrage Prometheus / Grafana..."

    if timeout 90s docker compose \
        -f "$PROJECT/docker-compose.observability.yml" up -d; then

        echo "Prometheus : http://localhost:9090"
        echo "Grafana : http://localhost:3001"

    else
        echo "ATTENTION : monitoring non demarre."
    fi

else
    echo "Monitoring desactive pour economiser la RAM."
fi

# --- OBSERVABILITY END ---

# --- OPERATON START ---

if [ "${ENABLE_OPERATON:-0}" = "1" ]; then
    echo "Demarrage Operaton (BPMN)..."
    "$PROJECT/start-operaton.sh" || echo "ATTENTION : Operaton non demarre."
else
    echo "Operaton desactive pour economiser la RAM (ENABLE_OPERATON=1 pour l'activer)."
fi

# --- OPERATON END ---

# --- DBT WORKER START ---
echo
echo "[DBT] Transformations analytiques..."
if [ -x "$PROJECT/.venv-dbt/bin/dbt" ] && [ -f "$PROJECT/dbt_worker.py" ]; then
    nohup "$PROJECT/.venv-dbt/bin/python" "$PROJECT/dbt_worker.py" --loop \
        --interval "${DBT_INTERVAL_SECONDS:-3600}" --min-ram "${DBT_MIN_RAM_MB:-1500}" \
        >> "$STATE/dbt-service.log" 2>&1 < /dev/null &
    echo "Worker dbt demandé (intervalle automatique : ${DBT_INTERVAL_SECONDS:-3600} s ; 0 = manuel)."
    echo "Page dbt : http://localhost:8501"
else
    echo "⚠️ dbt ou dbt_worker.py introuvable."
fi
# --- DBT WORKER END ---






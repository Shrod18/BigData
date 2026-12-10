import json
import subprocess
from pathlib import Path

import pandas as pd
import streamlit as st


PROJECT = (
    Path.home()
    / "BigData"
)

PYTHON = (
    PROJECT
    / ".venv-spark35"
    / "bin"
    / "python"
)

TOPIC = "opencode.llm.metrics"

BROKERS = (
    "127.0.0.1:19092,"
    "127.0.0.1:29092,"
    "127.0.0.1:39092"
)


def load_metrics():

    code = f'''
import json
from confluent_kafka import Consumer, TopicPartition

topic = "{TOPIC}"

c = Consumer({{
    "bootstrap.servers": "{BROKERS}",
    "group.id": "dashboard-llm-metrics",
    "enable.auto.commit": False,
    "auto.offset.reset": "earliest"
}})

meta = c.list_topics(
    topic,
    timeout=8
)

parts = sorted(
    meta.topics[topic].partitions
)

assign = []

highs = {{}}

for p in parts:

    tp = TopicPartition(
        topic,
        p
    )

    low, high = (
        c.get_watermark_offsets(
            tp,
            timeout=8
        )
    )

    # On limite l'affichage aux
    # 500 derniers événements / partition.
    start = max(
        low,
        high - 500
    )

    assign.append(
        TopicPartition(
            topic,
            p,
            start
        )
    )

    highs[p] = high

c.assign(assign)

rows = []

empty = 0

while empty < 5:

    msg = c.poll(0.3)

    if msg is None:
        empty += 1
        continue

    empty = 0

    if msg.error():
        continue

    try:
        rows.append(
            json.loads(
                msg.value().decode(
                    "utf-8"
                )
            )
        )
    except Exception:
        pass

c.close()

print(
    json.dumps(
        rows,
        ensure_ascii=False
    )
)
'''

    try:

        result = subprocess.run(
            [
                str(PYTHON),
                "-c",
                code,
            ],

            cwd=str(
                PROJECT
            ),

            capture_output=True,

            text=True,

            timeout=15,
        )

        if result.returncode != 0:

            return (
                pd.DataFrame(),
                result.stderr
            )

        rows = json.loads(
            result.stdout
            or "[]"
        )

        return (
            pd.DataFrame(
                rows
            ),
            None
        )

    except Exception as exc:

        return (
            pd.DataFrame(),
            str(exc)
        )


def render_llm_metrics():

    st.header(
        "🧠 Métriques LLM"
    )

    st.caption(
        "Tokens, longueur des sorties, "
        "modèle, température et latence."
    )

    df, error = load_metrics()

    if error:

        st.error(
            "Impossible de récupérer "
            "les métriques LLM."
        )

        st.code(
            error
        )

        return

    if df.empty:

        st.info(
            "Aucune métrique reçue pour "
            "le moment. Génère de nouveaux "
            "logs OpenCode/Pi."
        )

        return

    numeric = [
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "estimated_tokens",
        "word_count",
        "char_count",
        "temperature",
        "latency_ms",
    ]

    for col in numeric:

        if col in df.columns:

            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            )

    real_output = (
        df["output_tokens"]
        .fillna(0)
        .sum()
        if "output_tokens" in df
        else 0
    )

    estimated = (
        df["estimated_tokens"]
        .fillna(0)
        .sum()
        if "estimated_tokens" in df
        else 0
    )

    words = (
        df["word_count"]
        .fillna(0)
        .sum()
        if "word_count" in df
        else 0
    )

    c1, c2, c3, c4 = (
        st.columns(4)
    )

    c1.metric(
        "Output tokens réels",
        int(real_output)
    )

    c2.metric(
        "Tokens estimés",
        int(estimated)
    )

    c3.metric(
        "Mots",
        int(words)
    )

    c4.metric(
        "Événements",
        len(df)
    )

    if "temperature" in df:

        temps = (
            df["temperature"]
            .dropna()
        )

        if not temps.empty:

            st.metric(
                "Température moyenne",
                f"{temps.mean():.2f}"
            )

    st.subheader(
        "Tokens"
    )

    token_cols = [
        c
        for c in [
            "input_tokens",
            "output_tokens",
            "total_tokens",
            "estimated_tokens",
        ]
        if c in df.columns
    ]

    if token_cols:

        chart = (
            df[token_cols]
            .fillna(0)
            .tail(100)
        )

        st.line_chart(
            chart
        )

    if (
        "model" in df.columns
        and df["model"].notna().any()
    ):

        st.subheader(
            "Modèles utilisés"
        )

        st.bar_chart(
            df["model"]
            .dropna()
            .value_counts()
        )

    st.subheader(
        "Dernières métriques"
    )

    wanted = [
        "timestamp",
        "model",
        "temperature",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "estimated_tokens",
        "word_count",
        "char_count",
        "latency_ms",
        "token_source",
        "source_file",
    ]

    cols = [
        c
        for c in wanted
        if c in df.columns
    ]

    st.dataframe(
        df[cols]
        .tail(100)
        .iloc[::-1],

        use_container_width=True,

        hide_index=True
    )

    st.caption(
        "real = tokens fournis par la source ; "
        "estimated_only = estimation locale. "
        "La température reste vide si elle "
        "n'est pas présente dans les logs."
    )

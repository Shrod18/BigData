from pathlib import Path
import json
import subprocess

import pandas as pd
import streamlit as st


PROJECT_DIR = Path.home() / "BigData"

STATE_DIR = (
    Path.home()
    / ".local"
    / "state"
    / "bigdata"
)

OFFSET_SCRIPT = (
    PROJECT_DIR
    / "offset_snapshot.py"
)

PYTHON_OFFSETS = (
    PROJECT_DIR
    / ".venv-spark35"
    / "bin"
    / "python"
)


def get_offsets():

    if not OFFSET_SCRIPT.exists():
        return (
            pd.DataFrame(),
            "offset_snapshot.py introuvable"
        )

    if not PYTHON_OFFSETS.exists():
        return (
            pd.DataFrame(),
            ".venv-spark35 introuvable"
        )

    try:
        result = subprocess.run(
            [
                str(PYTHON_OFFSETS),
                str(OFFSET_SCRIPT),
            ],
            cwd=str(PROJECT_DIR),
            capture_output=True,
            text=True,
            timeout=10,
        )

        if result.returncode != 0:
            return (
                pd.DataFrame(),
                result.stderr.strip()
                or "Erreur offsets"
            )

        data = json.loads(
            result.stdout.strip()
        )

        return (
            pd.DataFrame(data),
            None
        )

    except Exception as exc:
        return (
            pd.DataFrame(),
            str(exc)
        )


def tail_log(
    path,
    lines=80
):
    try:
        if not path.exists():
            return None

        content = path.read_text(
            encoding="utf-8",
            errors="replace"
        ).splitlines()

        return "\n".join(
            content[-lines:]
        )

    except Exception as exc:
        return f"Erreur lecture log : {exc}"


def render_content():

    df, error = get_offsets()

    if error:
        st.error(
            "Impossible de récupérer les offsets."
        )

        st.code(
            error
        )

    elif df.empty:
        st.info(
            "Aucune donnée d'offset disponible."
        )

    else:
        total_lag = int(
            df["Lag"].sum()
        )

        max_lag = int(
            df["Lag"].max()
        )

        ok_count = int(
            (df["Lag"] == 0).sum()
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Lag total",
            total_lag
        )

        c2.metric(
            "Lag maximum",
            max_lag
        )

        c3.metric(
            "Partitions à jour",
            f"{ok_count}/{len(df)}"
        )

        if total_lag == 0:
            st.success(
                "✅ Arroyo est à jour sur "
                "toutes les partitions."
            )
        else:
            st.warning(
                f"🟠 Retard total : "
                f"{total_lag} message(s)"
            )

        st.subheader(
            "📍 Offsets par partition"
        )

        display_df = df.copy()

        display_df["Etat"] = (
            display_df["Etat"]
            .replace({
                "OK": "✅ OK",
                "RETARD": "🟠 RETARD",
                "PAS ENCORE LU": "🟠 PAS ENCORE LU",
                "VIDE": "⚪ VIDE",
            })
        )

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )

        st.subheader(
            "📊 Lag par partition"
        )

        st.bar_chart(
            df.set_index(
                "Partition"
            )["Lag"]
        )


    # =====================================================
    # LOGS
    # =====================================================

    st.divider()

    st.subheader(
        "📜 Logs temps réel"
    )

    log_files = {
        "Producteur Redpanda":
            STATE_DIR / "redpanda-producer.log",

        "Arroyo":
            STATE_DIR / "arroyo-cluster.log",

        "Spark Streaming":
            STATE_DIR / "spark-redpanda-stream.log",
    }

    found = False

    for name, path in log_files.items():

        content = tail_log(
            path
        )

        if content is None:
            continue

        found = True

        with st.expander(
            f"📄 {name}",
            expanded=False
        ):
            st.caption(
                str(path)
            )

            st.code(
                content,
                language="text"
            )

    if not found:
        st.info(
            "Aucun log temps réel trouvé "
            "dans ~/.local/state/bigdata."
        )


def render_offsets_dashboard():

    st.header(
        "📡 Streaming temps réel"
    )

    st.caption(
        "Offsets Redpanda → Arroyo, "
        "consumer lag et logs du pipeline."
    )

    # Streamlit récent :
    # actualisation automatique toutes les 3 secondes.
    if hasattr(
        st,
        "fragment"
    ):

        @st.fragment(
            run_every="3s"
        )
        def live_panel():
            render_content()

        live_panel()

    else:
        # Compatibilité anciennes versions
        if st.button(
            "🔄 Actualiser"
        ):
            st.rerun()

        render_content()

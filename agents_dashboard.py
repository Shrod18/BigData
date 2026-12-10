from __future__ import annotations

import pandas as pd
import streamlit as st
from agent_comparison_stats import render_agent_comparison_stats

from opencode_dashboard import load_logs, load_rustfs_logs, opencode_running

try:
    from pi_live_dashboard import render_pi_live_dashboard
    PI_LIVE_AVAILABLE = True
    PI_LIVE_IMPORT_ERROR = ""
except Exception as exc:
    PI_LIVE_AVAILABLE = False
    PI_LIVE_IMPORT_ERROR = repr(exc)

try:
    from pi_stats_reader import (
        project_session_files as _project_session_files,
        read_session as _read_session,
    )
    PI_STATS_AVAILABLE = True
    PI_STATS_IMPORT_ERROR = ""
except Exception as exc:
    PI_STATS_AVAILABLE = False
    PI_STATS_IMPORT_ERROR = repr(exc)

try:
    from opencode_pi_benchmark import render_agent_benchmark
    BENCHMARK_AVAILABLE = True
except Exception:
    BENCHMARK_AVAILABLE = False


OPENCODE_REFRESH_SECONDS = 5


def _human_size(value: int | float) -> str:
    size = float(value or 0)
    for unit in ["o", "Ko", "Mo", "Go"]:
        if size < 1024 or unit == "Go":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} Go"


def _opencode_snapshot() -> dict:
    try:
        load_logs.clear()
    except Exception:
        pass

    events, local_files = load_logs()

    sessions = 0
    prompts = 0
    responses = 0
    last_activity = pd.NaT

    if not events.empty:
        if "session_id" in events.columns:
            sessions = events.loc[
                events["session_id"].fillna("").astype(str).str.len() > 0,
                "session_id",
            ].nunique()

        if "timestamp" in events.columns:
            ts = pd.to_datetime(events["timestamp"], errors="coerce").dropna()
            if not ts.empty:
                last_activity = ts.max()

        if "type" in events.columns:
            types = events["type"].fillna("").astype(str).str.lower()
            prompts = int(types.str.contains(r"user|prompt", regex=True, na=False).sum())
            responses = int(
                types.str.contains(r"assistant|response|answer", regex=True, na=False).sum()
            )

    total_size = (
        int(pd.to_numeric(local_files["size_bytes"], errors="coerce").fillna(0).sum())
        if not local_files.empty and "size_bytes" in local_files.columns
        else 0
    )

    return {
        "events": events,
        "files": local_files,
        "running": opencode_running(),
        "sessions": int(sessions),
        "prompts": prompts,
        "responses": responses,
        "last_activity": last_activity,
        "total_size": total_size,
    }


def _render_opencode_live_body() -> None:
    data = _opencode_snapshot()
    events = data["events"]

    st.subheader("🔴 OpenCode en direct")
    st.caption(
        f"Lecture des logs locaux avec actualisation automatique toutes les "
        f"{OPENCODE_REFRESH_SECONDS} secondes."
    )

    last_text = (
        pd.Timestamp(data["last_activity"]).strftime("%d/%m/%Y %H:%M:%S")
        if pd.notna(data["last_activity"])
        else "—"
    )

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("État", "🟢 Actif" if data["running"] else "⚪ Non détecté")
    c2.metric("Sessions", data["sessions"])
    c3.metric("Événements", len(events))
    c4.metric("Fichiers JSON", len(data["files"]))
    c5.metric("Dernière activité", last_text)

    p1, p2, p3 = st.columns(3)
    p1.metric("Prompts détectés", data["prompts"])
    p2.metric("Réponses détectées", data["responses"])
    p3.metric("Volume local", _human_size(data["total_size"]))

    if not events.empty:
        recent = events.copy()

        if "timestamp" in recent.columns:
            recent["timestamp"] = pd.to_datetime(recent["timestamp"], errors="coerce")
            recent = recent.sort_values("timestamp", ascending=False)

        wanted = [
            c for c in
            ["timestamp", "session_id", "type", "content", "source_file"]
            if c in recent.columns
        ]

        if wanted:
            display = recent[wanted].head(30).copy()

            if "content" in display.columns:
                display["content"] = (
                    display["content"]
                    .fillna("")
                    .astype(str)
                    .str.replace("\n", " ", regex=False)
                    .str.slice(0, 500)
                )

            st.markdown("**Activité récente**")
            st.dataframe(display, use_container_width=True, hide_index=True)


if hasattr(st, "fragment"):
    @st.fragment(run_every=OPENCODE_REFRESH_SECONDS)
    def render_opencode_live() -> None:
        _render_opencode_live_body()
elif hasattr(st, "experimental_fragment"):
    @st.experimental_fragment(run_every=OPENCODE_REFRESH_SECONDS)
    def render_opencode_live() -> None:
        _render_opencode_live_body()
else:
    def render_opencode_live() -> None:
        st.warning("Cette version de Streamlit ne prend pas en charge l'auto-refresh.")
        _render_opencode_live_body()


def _render_opencode_history() -> None:
    events, local_files = load_logs()
    rustfs = load_rustfs_logs()

    st.divider()
    st.subheader("Statistiques OpenCode")

    tab1, tab2, tab3, tab4 = st.tabs(
        ["📈 Activité", "💬 Sessions", "🔎 Explorer", "🔄 Pipeline"]
    )

    with tab1:
        if events.empty:
            st.info("Aucun événement OpenCode exploitable.")
        else:
            activity = events.copy()

            if "timestamp" in activity.columns:
                activity["timestamp"] = pd.to_datetime(
                    activity["timestamp"], errors="coerce"
                )
                activity = activity.dropna(subset=["timestamp"])

                if not activity.empty:
                    activity["jour"] = activity["timestamp"].dt.floor("D")
                    daily = activity.groupby("jour").size().rename("événements")
                    st.line_chart(daily, use_container_width=True)

            if "type" in events.columns:
                types = (
                    events["type"]
                    .fillna("event")
                    .replace("", "event")
                    .value_counts()
                    .head(15)
                )
                if not types.empty:
                    st.bar_chart(types, use_container_width=True)

            if not local_files.empty:
                st.dataframe(
                    local_files.sort_values("modified_at", ascending=False).head(25),
                    use_container_width=True,
                    hide_index=True,
                )

    with tab2:
        if events.empty or "session_id" not in events.columns:
            st.info("Aucune session OpenCode disponible.")
        else:
            tmp = events.copy()
            if "content" not in tmp.columns:
                tmp["content"] = ""
            tmp["content"] = tmp["content"].fillna("").astype(str)
            tmp["caractères"] = tmp["content"].str.len()

            grouped = (
                tmp.groupby("session_id", dropna=False)
                .agg(
                    événements=("session_id", "size"),
                    première_activité=("timestamp", "min"),
                    dernière_activité=("timestamp", "max"),
                    caractères=("caractères", "sum"),
                    fichiers=("source_file", "nunique"),
                )
                .reset_index()
                .sort_values("dernière_activité", ascending=False)
            )

            st.dataframe(grouped.head(100), use_container_width=True, hide_index=True)

    with tab3:
        if events.empty:
            st.info("Aucun événement à explorer.")
        else:
            query = st.text_input(
                "Rechercher dans les logs OpenCode",
                placeholder="Spark, Iceberg, erreur...",
                key="agents_opencode_search",
            )

            filtered = events.copy()

            if query.strip() and "content" in filtered.columns:
                filtered = filtered[
                    filtered["content"]
                    .fillna("")
                    .astype(str)
                    .str.contains(query.strip(), case=False, na=False, regex=False)
                ]

            if "timestamp" in filtered.columns:
                filtered = filtered.sort_values("timestamp", ascending=False)

            st.dataframe(filtered.head(300), use_container_width=True, hide_index=True)

    with tab4:
        st.code(
            """OpenCode
   ↓
logs JSON dans ~/BigData/logs/
   ↓
sync-opencode-log.sh
   ↓
RustFS / S3
   ↓
Spark / Iceberg
   ↓
Parquet + metadata
   ↓
Streamlit""",
            language="text",
        )

        if not rustfs.empty:
            st.caption(
                f"{len(rustfs)} objet(s) de logs visibles dans le cache RustFS."
            )


def _pi_sessions_snapshot() -> dict:
    if not PI_STATS_AVAILABLE:
        return {
            "sessions": [],
            "session_count": 0,
            "prompts": 0,
            "responses": 0,
            "tools": 0,
            "errors": 0,
            "tokens": 0,
            "cost": 0.0,
            "avg_duration": None,
        }

    sessions = []

    for path in _project_session_files():
        try:
            item = _read_session(path)
        except Exception:
            item = None
        if item:
            sessions.append(item)

    durations = [
        s["avg_duration"]
        for s in sessions
        if s.get("avg_duration") is not None
    ]

    return {
        "sessions": sessions,
        "session_count": len(sessions),
        "prompts": sum(int(s.get("prompts", 0)) for s in sessions),
        "responses": sum(int(s.get("responses", 0)) for s in sessions),
        "tools": sum(int(s.get("tool_results", 0)) for s in sessions),
        "errors": sum(int(s.get("tool_errors", 0)) for s in sessions),
        "tokens": sum(int(s.get("tokens", 0)) for s in sessions),
        "cost": sum(float(s.get("cost", 0.0)) for s in sessions),
        "avg_duration": (
            sum(durations) / len(durations) if durations else None
        ),
    }


def _render_pi_history() -> None:
    st.divider()
    st.subheader("Statistiques Pi.dev")

    if not PI_STATS_AVAILABLE:
        st.warning(
            "Le lecteur de statistiques Pi.dev n'est pas disponible : "
            f"{PI_STATS_IMPORT_ERROR}"
        )
        return

    data = _pi_sessions_snapshot()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sessions BigData", data["session_count"])
    c2.metric("Prompts", data["prompts"])
    c3.metric("Réponses", data["responses"])
    c4.metric("Outils exécutés", data["tools"])

    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Erreurs outils", data["errors"])
    d2.metric("Tokens", f"{data['tokens']:,}".replace(",", " "))
    d3.metric("Coût enregistré", f"${data['cost']:.4f}")
    d4.metric(
        "Temps moyen",
        f"{data['avg_duration']:.1f} s"
        if data["avg_duration"] is not None
        else "—",
    )

    rows = []
    for s in data["sessions"]:
        rows.append(
            {
                "session": s.get("session_name") or s.get("session_id"),
                "modèle": (
                    f"{s.get('provider', '')}/{s.get('model', '')}"
                ).strip("/"),
                "prompts": s.get("prompts", 0),
                "réponses": s.get("responses", 0),
                "outils": s.get("tool_results", 0),
                "erreurs": s.get("tool_errors", 0),
                "tokens": s.get("tokens", 0),
                "temps_moyen_s": s.get("avg_duration"),
                "dernière_écriture": s.get("mtime"),
            }
        )

    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _render_comparison_summary() -> None:
    st.subheader("Comparaison des agents")
    st.caption(
        "Cette vue compare les statistiques disponibles. Certaines métriques "
        "ne sont pas strictement équivalentes car les formats de logs diffèrent."
    )

    oc = _opencode_snapshot()
    pi = _pi_sessions_snapshot()

    table = pd.DataFrame(
        [
            {
                "Métrique": "Sessions",
                "OpenCode": oc["sessions"],
                "Pi.dev": pi["session_count"],
            },
            {
                "Métrique": "Prompts détectés",
                "OpenCode": oc["prompts"] if oc["prompts"] else "non distingués",
                "Pi.dev": pi["prompts"],
            },
            {
                "Métrique": "Réponses détectées",
                "OpenCode": oc["responses"] if oc["responses"] else "non distinguées",
                "Pi.dev": pi["responses"],
            },
            {
                "Métrique": "Événements / outils",
                "OpenCode": len(oc["events"]),
                "Pi.dev": pi["tools"],
            },
            {
                "Métrique": "Erreurs outils",
                "OpenCode": "non disponible",
                "Pi.dev": pi["errors"],
            },
            {
                "Métrique": "Tokens",
                "OpenCode": "non disponible",
                "Pi.dev": pi["tokens"],
            },
            {
                "Métrique": "Temps moyen",
                "OpenCode": "non disponible",
                "Pi.dev": (
                    f"{pi['avg_duration']:.1f} s"
                    if pi["avg_duration"] is not None
                    else "—"
                ),
            },
        ]
    )

    st.dataframe(table, use_container_width=True, hide_index=True)

    st.markdown(
        """
Pour comparer réellement la qualité des deux agents :

```text
même prompt + même modèle + même projet
              ↓
       OpenCode vs Pi.dev
```
"""
    )


def render_agents_dashboard() -> None:
    st.title("🤖 Agents IA")
    st.caption(
        "Supervision d'OpenCode et Pi.dev, statistiques et comparaison."
    )

    view = st.radio(
        "Agent affiché",
        ["OpenCode", "Pi.dev", "Comparaison"],
        horizontal=True,
        key="agents_ai_view",
    )

    if view == "OpenCode":
        render_opencode_live()
        _render_opencode_history()

    elif view == "Pi.dev":
        if PI_LIVE_AVAILABLE:
            render_pi_live_dashboard()
        else:
            st.warning(
                "Le suivi temps réel Pi.dev n'a pas pu être importé : "
                f"{PI_LIVE_IMPORT_ERROR}"
            )
        _render_pi_history()

    else:
        _render_comparison_summary()
        st.divider()

        quota_blocked = render_agent_comparison_stats(_opencode_snapshot())
        st.divider()

        if quota_blocked:
            st.info(
                "Le benchmark automatique est temporairement désactivé pour éviter "
                "d'attendre inutilement un timeout alors que le quota gratuit "
                "OpenRouter est épuisé."
            )
        elif BENCHMARK_AVAILABLE:
            render_agent_benchmark()
        else:
            st.info(
                "Le module `opencode_pi_benchmark.py` n'est pas installé. "
                "La comparaison statistique fonctionne, mais pas le benchmark "
                "automatique même prompt / même modèle."
            )

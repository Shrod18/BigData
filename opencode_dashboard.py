from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from pi_live_dashboard import render_pi_live_dashboard
from opencode_pi_benchmark import render_agent_benchmark

PROJECT = Path.home() / "BigData"
LOG_DIR = PROJECT / "logs"
CACHE_DIR = Path.home() / ".local" / "state" / "bigdata" / "dashboard_cache"
RUSTFS_LOGS = CACHE_DIR / "rustfs_logs.csv"
MAX_FILES = 250
MAX_EVENTS = 5000


def _pick(d, *names, default=""):
    if not isinstance(d, dict):
        return default
    lower = {str(k).lower(): v for k, v in d.items()}
    for n in names:
        if n.lower() in lower and lower[n.lower()] not in (None, ""):
            return lower[n.lower()]
    return default


def _text(v):
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return " ".join(_text(x) for x in v if x is not None).strip()
    if isinstance(v, dict):
        x = _pick(v, "text", "content", "message", "value", "output", "response")
        if x:
            return _text(x)
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def _ts(v, fallback):
    try:
        if isinstance(v, (int, float)):
            unit = "ms" if v > 10_000_000_000 else "s"
            return pd.to_datetime(v, unit=unit, errors="coerce")
        if v not in (None, ""):
            return pd.to_datetime(v, errors="coerce")
    except Exception:
        pass
    return pd.Timestamp(fallback)


def _walk(node, source, fallback, inherited_session="", depth=0):
    if depth > 10:
        return []

    rows = []

    if isinstance(node, list):
        for x in node:
            rows.extend(_walk(x, source, fallback, inherited_session, depth + 1))
            if len(rows) >= MAX_EVENTS:
                break
        return rows

    if not isinstance(node, dict):
        return rows

    session = str(
        _pick(
            node,
            "session_id", "sessionId", "session",
            "conversation_id", "conversationId",
            default=inherited_session or Path(source).stem,
        )
    )

    keys = {str(k).lower() for k in node}
    event_keys = {
        "content", "text", "message", "prompt", "response", "output",
        "role", "type", "event", "timestamp", "created_at", "createdat",
        "session_id", "sessionid",
    }

    if keys & event_keys:
        content = _text(
            _pick(node, "content", "text", "message", "prompt", "response", "output")
        ).strip()
        typ = str(_pick(node, "type", "event", "role", "kind", default="event"))
        stamp = _pick(node, "timestamp", "created_at", "createdAt", "time", "date")

        if content or typ != "event" or stamp:
            rows.append(
                {
                    "timestamp": _ts(stamp, fallback),
                    "session_id": session,
                    "type": typ,
                    "content": content,
                    "source_file": source,
                }
            )

    for value in node.values():
        if isinstance(value, (dict, list)):
            rows.extend(_walk(value, source, fallback, session, depth + 1))
            if len(rows) >= MAX_EVENTS:
                break

    return rows


@st.cache_data(ttl=30, show_spinner=False)
def load_logs():
    event_cols = ["timestamp", "session_id", "type", "content", "source_file"]
    file_cols = ["source_file", "size_bytes", "modified_at", "status"]

    if not LOG_DIR.exists():
        return pd.DataFrame(columns=event_cols), pd.DataFrame(columns=file_cols)

    files = sorted(
        [p for p in LOG_DIR.rglob("*.json") if p.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )[:MAX_FILES]

    events, inventory = [], []

    for p in files:
        try:
            stat = p.stat()
            rel = str(p.relative_to(PROJECT))
            inventory.append(
                {
                    "source_file": rel,
                    "size_bytes": stat.st_size,
                    "modified_at": pd.Timestamp.fromtimestamp(stat.st_mtime),
                    "status": "ok",
                }
            )

            with p.open("r", encoding="utf-8", errors="replace") as f:
                data = json.load(f)

            events.extend(
                _walk(
                    data,
                    rel,
                    datetime.fromtimestamp(stat.st_mtime),
                )
            )
            if len(events) >= MAX_EVENTS:
                break

        except Exception:
            try:
                stat = p.stat()
                inventory.append(
                    {
                        "source_file": str(p.relative_to(PROJECT)),
                        "size_bytes": stat.st_size,
                        "modified_at": pd.Timestamp.fromtimestamp(stat.st_mtime),
                        "status": "JSON illisible",
                    }
                )
            except Exception:
                pass

    df = pd.DataFrame(events[:MAX_EVENTS], columns=event_cols)
    files_df = pd.DataFrame(inventory, columns=file_cols)

    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        for c in ["session_id", "type", "content", "source_file"]:
            df[c] = df[c].fillna("").astype(str)
        df = df.drop_duplicates()

    return df, files_df


@st.cache_data(ttl=30, show_spinner=False)
def load_rustfs_logs():
    if not RUSTFS_LOGS.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(RUSTFS_LOGS)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=10, show_spinner=False)
def opencode_running():
    try:
        r = subprocess.run(
            ["pgrep", "-f", "opencode"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        return r.returncode == 0 and bool(r.stdout.strip())
    except Exception:
        return False


def _size(n):
    n = float(n or 0)
    for unit in ["o", "Ko", "Mo", "Go"]:
        if n < 1024 or unit == "Go":
            return f"{n:.1f} {unit}"
        n /= 1024


def render_opencode_dashboard():
    st.title("🤖 OpenCode")
    st.caption("Suivi de l'activité OpenCode et de ses logs dans le Data Lake.")

    render_pi_live_dashboard()
    st.divider()

    events, local_files = load_logs()
    rustfs = load_rustfs_logs()

    sessions = (
        events.loc[events["session_id"].str.len() > 0, "session_id"].nunique()
        if not events.empty else 0
    )
    last = (
        events["timestamp"].dropna().max()
        if not events.empty and "timestamp" in events else pd.NaT
    )
    last_txt = last.strftime("%d/%m/%Y %H:%M") if pd.notna(last) else "—"
    total_size = int(local_files["size_bytes"].sum()) if not local_files.empty else 0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("OpenCode", "Actif" if opencode_running() else "Non détecté")
    c2.metric("Sessions", sessions)
    c3.metric("Événements", len(events))
    c4.metric("Fichiers JSON", len(local_files))
    c5.metric("Dernière activité", last_txt)

    st.caption(
        f"Volume local : {_size(total_size)} • "
        f"Logs visibles dans le cache RustFS : {len(rustfs)}"
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "📈 Activité",
            "💬 Sessions",
            "🔎 Explorer",
            "🔄 Pipeline",
            "⚖️ OpenCode vs Pi.dev",
        ]
    )

    with tab1:
        if events.empty:
            st.info("Aucun événement OpenCode exploitable dans ~/BigData/logs/.")
        else:
            activity = events.dropna(subset=["timestamp"]).copy()
            if not activity.empty:
                activity["jour"] = activity["timestamp"].dt.floor("D")
                daily = activity.groupby("jour").size().rename("événements")
                st.subheader("Activité dans le temps")
                st.line_chart(daily, use_container_width=True)

            types = events["type"].replace("", "event").value_counts().head(15)
            if not types.empty:
                st.subheader("Types d'événements")
                st.bar_chart(types, use_container_width=True)

            if not local_files.empty:
                st.subheader("Fichiers de logs récents")
                st.dataframe(
                    local_files.sort_values("modified_at", ascending=False).head(25),
                    use_container_width=True,
                    hide_index=True,
                )

    with tab2:
        if events.empty:
            st.info("Aucune session disponible.")
        else:
            tmp = events.copy()
            tmp["caractères"] = tmp["content"].str.len()
            summary = (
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
            st.dataframe(summary.head(100), use_container_width=True, hide_index=True)

            options = [x for x in summary["session_id"].astype(str) if x]
            if options:
                selected = st.selectbox(
                    "Détail d'une session",
                    options,
                    key="opencode_session_detail",
                )
                detail = events[
                    events["session_id"].astype(str) == selected
                ].sort_values("timestamp")
                st.dataframe(
                    detail[["timestamp", "type", "content", "source_file"]].tail(300),
                    use_container_width=True,
                    hide_index=True,
                )

    with tab3:
        if events.empty:
            st.info("Aucun log à explorer.")
        else:
            a, b, c = st.columns([2, 1, 1])
            with a:
                query = st.text_input(
                    "Rechercher dans le contenu",
                    placeholder="Spark, Iceberg, erreur...",
                    key="opencode_search",
                )
            with b:
                types = sorted(x for x in events["type"].unique() if x)
                typ = st.selectbox("Type", ["Tous"] + types, key="opencode_type")
            with c:
                sessions_list = sorted(x for x in events["session_id"].unique() if x)
                ses = st.selectbox(
                    "Session",
                    ["Toutes"] + sessions_list,
                    key="opencode_session_filter",
                )

            filtered = events.copy()
            if query.strip():
                filtered = filtered[
                    filtered["content"].str.contains(
                        query.strip(), case=False, na=False, regex=False
                    )
                ]
            if typ != "Tous":
                filtered = filtered[filtered["type"] == typ]
            if ses != "Toutes":
                filtered = filtered[filtered["session_id"] == ses]

            filtered = filtered.sort_values("timestamp", ascending=False)
            st.caption(f"{len(filtered)} événement(s).")
            st.dataframe(
                filtered[
                    ["timestamp", "session_id", "type", "content", "source_file"]
                ].head(500),
                use_container_width=True,
                hide_index=True,
            )

    with tab4:
        st.subheader("Parcours des données OpenCode")
        st.code(
            """OpenCode
   ↓
logs JSON dans ~/BigData/logs/
   ↓
sync-opencode-log.sh
   ↓
RustFS / S3 : s3://opencode-data/logs/
   ↓
Spark / Iceberg
   ↓
Parquet + metadata
   ↓
Streamlit""",
            language="text",
        )

        p1, p2, p3 = st.columns(3)

        with p1:
            st.markdown("**Logs locaux**")
            if LOG_DIR.exists():
                st.success(f"{len(local_files)} fichier(s)")
            else:
                st.error("Dossier logs absent")

        with p2:
            st.markdown("**Cache RustFS**")
            if RUSTFS_LOGS.exists():
                when = datetime.fromtimestamp(
                    RUSTFS_LOGS.stat().st_mtime
                ).strftime("%d/%m/%Y %H:%M")
                st.success(f"Disponible • {when}")
            else:
                st.warning("rustfs_logs.csv absent")

        with p3:
            st.markdown("**Logs inventoriés S3**")
            if len(rustfs):
                st.success(f"{len(rustfs)} objet(s)")
            else:
                st.warning("Aucun objet dans le cache")

        if not rustfs.empty:
            st.subheader("Inventaire RustFS des logs")
            st.dataframe(rustfs.head(200), use_container_width=True, hide_index=True)

    with tab5:
        render_agent_benchmark()

    st.divider()
    st.caption(
        "La page lit uniquement les logs locaux et le cache existant : "
        "elle ne relance ni Spark ni un scan S3 à chaque navigation."
    )

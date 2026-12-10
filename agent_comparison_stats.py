from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

CACHE_DIR = Path.home() / ".local" / "state" / "bigdata" / "dashboard_cache"
BENCHMARK_CSV = CACHE_DIR / "opencode_vs_pi.csv"
QUOTA_STATE = CACHE_DIR / "openrouter_quota_state.json"


def _as_int(value: Any) -> int:
    try:
        if value is None or pd.isna(value):
            return 0
        return int(value)
    except Exception:
        return 0


def _fmt_dt(value: Any) -> str:
    if value is None:
        return "—"
    try:
        ts = pd.Timestamp(value)
        if pd.isna(ts):
            return "—"
        return ts.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return "—"


def _fmt_seconds(value: Any) -> str:
    try:
        v = float(value)
        if pd.isna(v):
            return "—"
        return f"{v:.1f} s"
    except Exception:
        return "—"


def _load_history() -> pd.DataFrame:
    if not BENCHMARK_CSV.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(BENCHMARK_CSV)
    except Exception:
        return pd.DataFrame()


def _parse_reset_epoch(text: str) -> float | None:
    if not text:
        return None

    patterns = [
        r'X-RateLimit-Reset[^0-9]{1,40}([0-9]{10,13})',
        r'x-ratelimit-reset[^0-9]{1,40}([0-9]{10,13})',
        r'resets_at[^0-9]{1,40}([0-9]{10,13})',
    ]

    for pattern in patterns:
        m = re.search(pattern, text, flags=re.IGNORECASE)
        if not m:
            continue
        raw = m.group(1)
        try:
            epoch = float(raw)
            if len(raw) >= 13:
                epoch /= 1000.0
            return epoch
        except Exception:
            pass

    return None


def _quota_marker(text: str) -> bool:
    low = (text or "").lower()
    return (
        "free-models-per-day" in low
        or "free model requests per day" in low
        or (
            "rate limit exceeded" in low
            and "x-ratelimit-remaining" in low
            and ('"0"' in low or "'0'" in low)
        )
    )


def _write_quota_state(blocked: bool, reset_epoch: float | None, source: str) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "blocked": bool(blocked),
        "reset_epoch": reset_epoch,
        "detected_at": datetime.now(timezone.utc).timestamp(),
        "source": source,
    }
    QUOTA_STATE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _read_quota_state() -> dict[str, Any]:
    if not QUOTA_STATE.exists():
        return {}
    try:
        return json.loads(QUOTA_STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _detect_quota_from_history(history: pd.DataFrame) -> dict[str, Any]:
    now = datetime.now(timezone.utc).timestamp()
    state = _read_quota_state()

    if state.get("blocked"):
        reset_epoch = state.get("reset_epoch")
        if reset_epoch is None or float(reset_epoch) > now:
            return state
        _write_quota_state(False, None, "reset_passed")
        state = {}

    if history.empty:
        return state

    recent = history.tail(30).iloc[::-1]

    for _, row in recent.iterrows():
        text = "\n".join(
            str(v)
            for v in row.tolist()
            if v is not None and not (isinstance(v, float) and pd.isna(v))
        )

        if not _quota_marker(text):
            continue

        reset_epoch = _parse_reset_epoch(text)

        if reset_epoch is None:
            now_dt = datetime.now(timezone.utc)
            tomorrow = pd.Timestamp(now_dt).normalize() + pd.Timedelta(days=1)
            reset_epoch = tomorrow.timestamp()

        if reset_epoch > now:
            _write_quota_state(True, reset_epoch, "benchmark_history")
            return _read_quota_state()

    return state


def get_openrouter_quota_status() -> dict[str, Any]:
    history = _load_history()
    state = _detect_quota_from_history(history)

    blocked = bool(state.get("blocked"))
    reset_epoch = state.get("reset_epoch")

    if blocked and reset_epoch:
        try:
            if float(reset_epoch) <= datetime.now(timezone.utc).timestamp():
                _write_quota_state(False, None, "reset_passed")
                blocked = False
                reset_epoch = None
        except Exception:
            pass

    return {
        "blocked": blocked,
        "reset_epoch": reset_epoch,
        "source": state.get("source", ""),
    }


def _aggregate_pi() -> dict[str, Any]:
    try:
        from pi_stats_reader import project_session_files, read_session
    except Exception:
        return {}

    rows = []
    total_bytes = 0

    try:
        paths = project_session_files()
    except Exception:
        paths = []

    for path in paths:
        try:
            total_bytes += path.stat().st_size
        except Exception:
            pass

        try:
            row = read_session(path)
        except Exception:
            row = {}

        if row:
            rows.append(row)

    durations = [
        float(r["avg_duration"])
        for r in rows
        if r.get("avg_duration") is not None
    ]

    mtimes = [
        pd.Timestamp(r.get("mtime"))
        for r in rows
        if r.get("mtime") is not None
    ]

    return {
        "sessions": len(rows),
        "prompts": sum(_as_int(r.get("prompts")) for r in rows),
        "responses": sum(_as_int(r.get("responses")) for r in rows),
        "tools": sum(_as_int(r.get("tool_results")) for r in rows),
        "tool_errors": sum(_as_int(r.get("tool_errors")) for r in rows),
        "tokens": sum(_as_int(r.get("tokens")) for r in rows),
        "avg_duration": (sum(durations) / len(durations)) if durations else None,
        "last_activity": max(mtimes) if mtimes else None,
        "bytes": total_bytes,
    }


def _aggregate_opencode(snapshot: dict[str, Any]) -> dict[str, Any]:
    events = snapshot.get("events")
    tool_events = 0
    error_events = 0

    if isinstance(events, pd.DataFrame) and not events.empty:
        if "type" in events.columns:
            types = events["type"].fillna("").astype(str)
            tool_events = int(types.str.contains("tool", case=False, regex=False).sum())
            error_events += int(types.str.contains("error", case=False, regex=False).sum())

        if "content" in events.columns:
            content = events["content"].fillna("").astype(str)
            content_errors = content.str.contains(
                r"\berror\b|\berreur\b|exception|timeout|délai dépassé",
                case=False,
                regex=True,
            )
            error_events = max(error_events, int(content_errors.sum()))

    return {
        "sessions": _as_int(snapshot.get("sessions")),
        "prompts": _as_int(snapshot.get("prompts")),
        "responses": _as_int(snapshot.get("responses")),
        "events": len(events) if isinstance(events, pd.DataFrame) else _as_int(snapshot.get("events")),
        "tools": tool_events,
        "tool_errors": error_events,
        "tokens": None,
        "avg_duration": None,
        "last_activity": snapshot.get("last_activity"),
        "bytes": _as_int(snapshot.get("total_size")),
    }


def _success_series(history: pd.DataFrame, col: str) -> pd.Series:
    if col not in history.columns:
        return pd.Series(dtype=bool)

    s = history[col]
    if s.dtype == bool:
        return s

    return (
        s.astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "yes", "oui", "success", "succès"])
    )


def _benchmark_stats(history: pd.DataFrame, prefix: str) -> dict[str, Any]:
    if history.empty:
        return {
            "tests": 0,
            "successes": 0,
            "success_rate": None,
            "avg_seconds": None,
            "median_seconds": None,
            "avg_words": None,
            "timeouts": 0,
        }

    ok_col = f"{prefix}_ok"
    sec_col = f"{prefix}_seconds"
    words_col = f"{prefix}_words"
    error_col = f"{prefix}_error"

    ok = _success_series(history, ok_col)
    tests = len(history)
    successes = int(ok.sum()) if len(ok) else 0

    secs = (
        pd.to_numeric(history[sec_col], errors="coerce")
        if sec_col in history.columns
        else pd.Series(dtype=float)
    )
    words = (
        pd.to_numeric(history[words_col], errors="coerce")
        if words_col in history.columns
        else pd.Series(dtype=float)
    )

    if len(ok) == tests and tests:
        success_secs = secs[ok.values]
        success_words = words[ok.values]
    else:
        success_secs = secs
        success_words = words

    errors = (
        history[error_col].fillna("").astype(str)
        if error_col in history.columns
        else pd.Series([""] * tests)
    )

    return {
        "tests": tests,
        "successes": successes,
        "success_rate": (100.0 * successes / tests) if tests else None,
        "avg_seconds": float(success_secs.mean()) if not success_secs.dropna().empty else None,
        "median_seconds": float(success_secs.median()) if not success_secs.dropna().empty else None,
        "avg_words": float(success_words.mean()) if not success_words.dropna().empty else None,
        "timeouts": int(errors.str.contains("délai dépassé|timeout", case=False, regex=True).sum()),
    }


def _ratio(num: int, den: int) -> str:
    if not den:
        return "—"
    return f"{num / den:.2f}"


def render_agent_comparison_stats(opencode_snapshot: dict[str, Any]) -> bool:
    history = _load_history()
    quota = _detect_quota_from_history(history)

    st.subheader("📊 Statistiques comparatives")

    oc = _aggregate_opencode(opencode_snapshot)
    pi = _aggregate_pi()

    st.markdown("#### Activité observée")

    activity = pd.DataFrame(
        {
            "Indicateur": [
                "Sessions",
                "Prompts",
                "Réponses",
                "Réponses / prompt",
                "Actions outils",
                "Erreurs outils / événements d'erreur",
                "Dernière activité",
            ],
            "OpenCode": [
                oc["sessions"],
                oc["prompts"],
                oc["responses"],
                _ratio(oc["responses"], oc["prompts"]),
                oc["tools"],
                oc["tool_errors"],
                _fmt_dt(oc["last_activity"]),
            ],
            "Pi.dev": [
                pi.get("sessions", 0),
                pi.get("prompts", 0),
                pi.get("responses", 0),
                _ratio(pi.get("responses", 0), pi.get("prompts", 0)),
                pi.get("tools", 0),
                pi.get("tool_errors", 0),
                _fmt_dt(pi.get("last_activity")),
            ],
        }
    )
    st.dataframe(activity, use_container_width=True, hide_index=True)

    chart_df = pd.DataFrame(
        {
            "OpenCode": [oc["prompts"], oc["responses"], oc["tools"]],
            "Pi.dev": [
                pi.get("prompts", 0),
                pi.get("responses", 0),
                pi.get("tools", 0),
            ],
        },
        index=["Prompts", "Réponses", "Outils"],
    )
    st.bar_chart(chart_df)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tokens Pi.dev suivis", f"{pi.get('tokens', 0):,}".replace(",", " "))
    c2.metric("Durée moy. tour Pi.dev", _fmt_seconds(pi.get("avg_duration")))
    c3.metric("Volume logs OpenCode", f"{oc['bytes'] / 1024:.1f} Ko" if oc["bytes"] else "—")
    c4.metric("Volume sessions Pi.dev", f"{pi.get('bytes', 0) / 1024:.1f} Ko" if pi.get("bytes") else "—")

    st.caption(
        "Les métriques ne sont affichées que lorsqu'elles existent dans les logs locaux. "
        "Le suivi des tokens et de la durée par tour est actuellement plus détaillé côté Pi.dev."
    )

    st.markdown("#### Historique des benchmarks")

    oc_b = _benchmark_stats(history, "opencode")
    pi_b = _benchmark_stats(history, "pi")

    if history.empty:
        st.info("Aucun historique de benchmark enregistré pour le moment.")
    else:
        bench = pd.DataFrame(
            {
                "Indicateur": [
                    "Tests enregistrés",
                    "Tests réussis",
                    "Taux de réussite",
                    "Latence moyenne (succès)",
                    "Latence médiane (succès)",
                    "Longueur moyenne réponse",
                    "Timeouts",
                ],
                "OpenCode": [
                    oc_b["tests"],
                    oc_b["successes"],
                    f"{oc_b['success_rate']:.0f} %" if oc_b["success_rate"] is not None else "—",
                    _fmt_seconds(oc_b["avg_seconds"]),
                    _fmt_seconds(oc_b["median_seconds"]),
                    f"{oc_b['avg_words']:.0f} mots" if oc_b["avg_words"] is not None else "—",
                    oc_b["timeouts"],
                ],
                "Pi.dev": [
                    pi_b["tests"],
                    pi_b["successes"],
                    f"{pi_b['success_rate']:.0f} %" if pi_b["success_rate"] is not None else "—",
                    _fmt_seconds(pi_b["avg_seconds"]),
                    _fmt_seconds(pi_b["median_seconds"]),
                    f"{pi_b['avg_words']:.0f} mots" if pi_b["avg_words"] is not None else "—",
                    pi_b["timeouts"],
                ],
            }
        )
        st.dataframe(bench, use_container_width=True, hide_index=True)

        if (
            "date" in history.columns
            and "opencode_seconds" in history.columns
            and "pi_seconds" in history.columns
        ):
            trend = history[["date", "opencode_seconds", "pi_seconds"]].copy()
            trend["date"] = pd.to_datetime(trend["date"], errors="coerce")
            trend["opencode_seconds"] = pd.to_numeric(trend["opencode_seconds"], errors="coerce")
            trend["pi_seconds"] = pd.to_numeric(trend["pi_seconds"], errors="coerce")
            trend = trend.dropna(subset=["date"]).set_index("date")
            trend = trend.rename(
                columns={
                    "opencode_seconds": "OpenCode",
                    "pi_seconds": "Pi.dev",
                }
            )
            if not trend.empty:
                st.caption("Évolution du temps des benchmarks enregistrés")
                st.line_chart(trend)

    st.markdown("#### Quota OpenRouter")

    blocked = bool(quota.get("blocked"))
    reset_epoch = quota.get("reset_epoch")

    if blocked:
        reset_text = "inconnue"
        if reset_epoch:
            try:
                reset_dt = datetime.fromtimestamp(float(reset_epoch), tz=timezone.utc).astimezone()
                reset_text = reset_dt.strftime("%d/%m/%Y à %H:%M")
            except Exception:
                pass

        st.error(
            "⛔ Quota gratuit OpenRouter épuisé. "
            f"Le benchmark est désactivé jusqu'à la réinitialisation estimée : {reset_text}."
        )
        st.caption(
            "Détection locale à partir du dernier 429 enregistré : "
            "aucune requête API supplémentaire n'est consommée pour vérifier le quota."
        )
    else:
        st.success("✅ Aucun blocage de quota OpenRouter connu dans l'historique local.")
        st.caption(
            "La détection est basée sur les erreurs 429 enregistrées par les benchmarks "
            "et n'effectue pas de requête OpenRouter supplémentaire."
        )

    return blocked

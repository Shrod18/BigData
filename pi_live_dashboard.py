from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

PROJECT_DIR = (Path.home() / "BigData").resolve()
PI_SESSIONS_DIR = Path.home() / ".pi" / "agent" / "sessions"
REFRESH_SECONDS = 2
MAX_TIMELINE_ROWS = 80


def _redact(text: str) -> str:
    """Masque quelques formats de clés avant affichage."""
    out = str(text or "")
    rules = [
        (r"sk-or-v1-[A-Za-z0-9._-]+", "[CLE_OPENROUTER_MASQUEE]"),
        (r"oc_sk[A-Za-z0-9._-]+", "[CLE_OPENCODE_MASQUEE]"),
        (r"(?i)(authorization\s*:\s*bearer\s+)[^\s\"']+", r"\1[CLE_MASQUEE]"),
        (r"(?i)((?:api[_-]?key|token|secret)\s*[=:]\s*)[^\s\"']+", r"\1[CLE_MASQUEE]"),
    ]
    for pattern, replacement in rules:
        out = re.sub(pattern, replacement, out)
    return out


def _content_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return _redact(content)
    if isinstance(content, (int, float, bool)):
        return str(content)
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
                continue
            if not isinstance(block, dict):
                continue
            typ = str(block.get("type", "")).lower()
            if typ in {"text", "thinking"}:
                value = block.get("text") or block.get("thinking") or block.get("content")
                if value:
                    parts.append(str(value))
            elif typ in {"toolcall", "tool_call", "tool-use", "tool_use"}:
                name = block.get("name") or block.get("toolName") or block.get("tool") or "outil"
                args = block.get("arguments") or block.get("input") or block.get("args") or {}
                try:
                    args = json.dumps(args, ensure_ascii=False)
                except Exception:
                    args = str(args)
                parts.append(f"[outil: {name}] {args}")
        return _redact("\n".join(parts).strip())
    if isinstance(content, dict):
        for key in ("text", "content", "message", "output", "result"):
            if content.get(key) not in (None, ""):
                return _content_text(content[key])
        try:
            return _redact(json.dumps(content, ensure_ascii=False))
        except Exception:
            return _redact(str(content))
    return _redact(str(content))


def _ts(value: Any) -> pd.Timestamp:
    if value in (None, ""):
        return pd.NaT
    try:
        if isinstance(value, (int, float)):
            unit = "ms" if value > 10_000_000_000 else "s"
            ts = pd.to_datetime(value, unit=unit, utc=True, errors="coerce")
        else:
            ts = pd.to_datetime(value, utc=True, errors="coerce")
        return ts.tz_convert(None) if pd.notna(ts) else pd.NaT
    except Exception:
        return pd.NaT


def _project_sessions() -> list[Path]:
    if not PI_SESSIONS_DIR.exists():
        return []
    files = sorted(
        PI_SESSIONS_DIR.rglob("*.jsonl"),
        key=lambda p: p.stat().st_mtime if p.exists() else 0,
        reverse=True,
    )
    result: list[Path] = []
    for path in files:
        try:
            with path.open("r", encoding="utf-8", errors="replace") as f:
                header = json.loads(f.readline())
            cwd = header.get("cwd")
            if cwd and Path(cwd).expanduser().resolve() == PROJECT_DIR:
                result.append(path)
                if len(result) >= 30:
                    break
        except Exception:
            continue
    return result


def _read_latest_session(path: Path) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    if isinstance(item, dict):
                        entries.append(item)
                except json.JSONDecodeError:
                    # Pi peut être en train d'écrire la dernière ligne.
                    continue
    except Exception:
        return {}

    if not entries:
        return {}

    header = entries[0] if entries[0].get("type") == "session" else {}
    session_id = str(header.get("id") or path.stem)
    session_name = ""
    provider = ""
    model = ""
    thinking = ""
    prompts: list[dict[str, Any]] = []
    responses: list[dict[str, Any]] = []
    timeline: list[dict[str, Any]] = []
    tool_results = 0
    tool_errors = 0
    total_tokens = 0
    total_cost = 0.0

    for entry in entries:
        typ = str(entry.get("type", ""))
        ets = _ts(entry.get("timestamp"))

        if typ == "session_info":
            session_name = str(entry.get("name") or session_name)
            continue
        if typ == "model_change":
            provider = str(entry.get("provider") or provider)
            model = str(entry.get("modelId") or entry.get("model") or model)
            timeline.append({"timestamp": ets, "kind": "Modèle", "content": f"{provider}/{model}".strip("/"), "error": False})
            continue
        if typ == "thinking_level_change":
            thinking = str(entry.get("thinkingLevel") or thinking)
            continue
        if typ == "usage":
            usage = entry.get("usage") or {}
            if isinstance(usage, dict):
                total_tokens += int(usage.get("totalTokens") or usage.get("total_tokens") or 0)
                cost = usage.get("cost") or {}
                if isinstance(cost, dict):
                    try:
                        total_cost += float(cost.get("total") or 0)
                    except Exception:
                        pass
            continue
        if typ != "message":
            continue

        message = entry.get("message") or {}
        if not isinstance(message, dict):
            continue
        role = str(message.get("role") or "")
        mts = _ts(message.get("timestamp"))
        if pd.isna(mts):
            mts = ets
        text = _content_text(message.get("content"))

        if role == "user":
            prompts.append({"timestamp": mts, "text": text})
            timeline.append({"timestamp": mts, "kind": "Prompt", "content": text, "error": False})

        elif role == "assistant":
            provider = str(message.get("provider") or provider)
            model = str(message.get("model") or model)
            thinking = str(message.get("thinkingLevel") or thinking)
            usage = message.get("usage") or {}
            if isinstance(usage, dict):
                total_tokens += int(usage.get("totalTokens") or usage.get("total_tokens") or 0)
                cost = usage.get("cost") or {}
                if isinstance(cost, dict):
                    try:
                        total_cost += float(cost.get("total") or 0)
                    except Exception:
                        pass
            stop_reason = str(message.get("stopReason") or "")
            responses.append({"timestamp": mts, "text": text, "stop_reason": stop_reason})
            timeline.append({"timestamp": mts, "kind": "Réponse", "content": text, "error": stop_reason.lower() in {"error", "aborted"}})

        elif role == "toolResult":
            tool_results += 1
            is_error = bool(message.get("isError"))
            if is_error:
                tool_errors += 1
            tool_name = str(message.get("toolName") or "outil")
            timeline.append({"timestamp": mts, "kind": f"Outil · {tool_name}", "content": text, "error": is_error})

    durations: list[float] = []
    for i, prompt in enumerate(prompts):
        start = prompt["timestamp"]
        if pd.isna(start):
            continue
        next_prompt = prompts[i + 1]["timestamp"] if i + 1 < len(prompts) else pd.NaT
        candidates = [
            r["timestamp"]
            for r in responses
            if pd.notna(r["timestamp"])
            and r["timestamp"] >= start
            and (pd.isna(next_prompt) or r["timestamp"] < next_prompt)
        ]
        if candidates:
            durations.append(max(0.0, (max(candidates) - start).total_seconds()))

    waiting = False
    if prompts:
        last_user = prompts[-1]["timestamp"]
        last_assistant = responses[-1]["timestamp"] if responses else pd.NaT
        waiting = pd.notna(last_user) and (pd.isna(last_assistant) or last_assistant < last_user)

    try:
        mtime = datetime.fromtimestamp(path.stat().st_mtime)
    except Exception:
        mtime = datetime.now()

    tdf = pd.DataFrame(timeline)
    if not tdf.empty:
        tdf["timestamp"] = pd.to_datetime(tdf["timestamp"], errors="coerce")
        tdf = tdf.sort_values("timestamp", ascending=False)

    return {
        "session_id": session_id,
        "session_name": session_name,
        "path": str(path),
        "mtime": mtime,
        "provider": provider,
        "model": model,
        "thinking": thinking,
        "prompts": len(prompts),
        "responses": len(responses),
        "tool_results": tool_results,
        "tool_errors": tool_errors,
        "tokens": total_tokens,
        "cost": total_cost,
        "waiting": waiting,
        "last_prompt": prompts[-1]["text"] if prompts else "",
        "last_response": responses[-1]["text"] if responses else "",
        "last_duration": durations[-1] if durations else None,
        "avg_duration": sum(durations) / len(durations) if durations else None,
        "timeline": tdf,
    }


def _pi_process_active() -> bool:
    try:
        p = subprocess.run(["ps", "-eo", "args="], capture_output=True, text=True, timeout=1.5, check=False)
    except Exception:
        return False
    for raw in p.stdout.splitlines():
        line = raw.strip()
        low = line.lower()
        if "streamlit" in low:
            continue
        if "/.local/bin/pi" in line or re.search(r"(^|\s)pi(\s|$)", line) or "pi-coding-agent" in low:
            return True
    return False


def _render_live_body() -> None:
    st.subheader("🔴 Pi.dev en direct")
    st.caption(
        f"Actualisation automatique toutes les {REFRESH_SECONDS} s à partir des sessions JSONL de Pi.dev."
    )

    files = _project_sessions()
    if not files:
        st.info("Aucune session Pi.dev de ~/BigData détectée. Dans l'autre terminal, lance : `cd ~/BigData && pi`.")
        return

    session = _read_latest_session(files[0])
    if not session:
        st.warning("La dernière session Pi.dev est momentanément illisible.")
        return

    seconds_since_write = max(0.0, (datetime.now() - session["mtime"]).total_seconds())
    process_active = _pi_process_active()

    if session["waiting"] and seconds_since_write < 60:
        status = "🟠 Réponse en cours"
    elif process_active:
        status = "🟢 Pi actif"
    elif seconds_since_write <= 10:
        status = "🟢 Activité récente"
    else:
        status = "⚪ Inactif"

    model_label = f"{session['provider']}/{session['model']}".strip("/") or "—"

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("État", status)
    c2.metric("Modèle", model_label)
    c3.metric("Prompts", session["prompts"])
    c4.metric("Réponses", session["responses"])
    c5.metric("Dernier tour", f"{session['last_duration']:.1f} s" if session["last_duration"] is not None else "—")

    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Outils exécutés", session["tool_results"])
    d2.metric("Erreurs outils", session["tool_errors"])
    d3.metric("Tokens session", f"{session['tokens']:,}".replace(",", " "))
    d4.metric("Coût enregistré", f"${session['cost']:.4f}")

    title = session["session_name"] or session["session_id"]
    st.caption(
        f"Session : `{title}` • dernière écriture : {session['mtime'].strftime('%d/%m/%Y %H:%M:%S')} ({seconds_since_write:.0f} s)"
    )

    left, right = st.columns(2)
    with left:
        st.markdown("**Dernier prompt**")
        if session["last_prompt"]:
            st.code(session["last_prompt"][-5000:], language=None)
        else:
            st.caption("Aucun prompt enregistré.")

    with right:
        st.markdown("**Dernière réponse**")
        if session["waiting"]:
            st.info("Prompt reçu. La réponse apparaîtra dès qu'elle sera persistée par Pi.dev.")
        elif session["last_response"]:
            st.markdown(session["last_response"][-8000:])
        else:
            st.caption("Aucune réponse enregistrée.")

    timeline = session["timeline"]
    if isinstance(timeline, pd.DataFrame) and not timeline.empty:
        st.markdown("**Flux d'activité récent**")
        display = timeline.head(MAX_TIMELINE_ROWS).copy()
        display["heure"] = display["timestamp"].dt.strftime("%H:%M:%S")
        display["état"] = display["error"].map({True: "❌", False: "✅"})
        display["contenu"] = (
            display["content"].fillna("").astype(str).str.replace("\n", " ", regex=False).str.slice(0, 500)
        )
        st.dataframe(display[["heure", "état", "kind", "contenu"]], use_container_width=True, hide_index=True)

    if session["avg_duration"] is not None:
        st.caption(f"Temps moyen des tours terminés : {session['avg_duration']:.1f} s.")

    with st.expander("Détails techniques Pi.dev"):
        st.write(f"Fichier de session : `{session['path']}`")
        st.write(f"Raisonnement : `{session['thinking'] or '—'}`")
        st.write(f"Sessions BigData détectées : `{len(files)}`")


if hasattr(st, "fragment"):
    @st.fragment(run_every=REFRESH_SECONDS)
    def render_pi_live_dashboard() -> None:
        _render_live_body()
elif hasattr(st, "experimental_fragment"):
    @st.experimental_fragment(run_every=REFRESH_SECONDS)
    def render_pi_live_dashboard() -> None:
        _render_live_body()
else:
    def render_pi_live_dashboard() -> None:
        st.warning("Auto-refresh indisponible : mets Streamlit à jour vers >= 1.37 pour le vrai suivi temps réel.")
        _render_live_body()

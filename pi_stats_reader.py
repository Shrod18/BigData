from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_DIR = (Path.home() / "BigData").resolve()
PI_SESSIONS_DIR = Path.home() / ".pi" / "agent" / "sessions"
MAX_SESSIONS = 50


def _parse_ts(value: Any) -> pd.Timestamp:
    if value in (None, ""):
        return pd.NaT
    try:
        if isinstance(value, (int, float)):
            unit = "ms" if value > 10_000_000_000 else "s"
            ts = pd.to_datetime(value, unit=unit, utc=True, errors="coerce")
        else:
            ts = pd.to_datetime(value, utc=True, errors="coerce")
        if pd.isna(ts):
            return pd.NaT
        return ts.tz_convert(None)
    except Exception:
        return pd.NaT


def _session_cwd(path: Path) -> Path | None:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            first = f.readline().strip()
        if not first:
            return None
        obj = json.loads(first)
        cwd = obj.get("cwd")
        if not cwd:
            return None
        return Path(cwd).expanduser().resolve()
    except Exception:
        return None


def project_session_files() -> list[Path]:
    if not PI_SESSIONS_DIR.exists():
        return []

    files = sorted(
        PI_SESSIONS_DIR.rglob("*.jsonl"),
        key=lambda p: p.stat().st_mtime if p.exists() else 0,
        reverse=True,
    )

    result: list[Path] = []
    for path in files:
        if _session_cwd(path) == PROJECT_DIR:
            result.append(path)
        if len(result) >= MAX_SESSIONS:
            break

    return result


def read_session(path: Path) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []

    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    entries.append(obj)
    except Exception:
        return {}

    if not entries:
        return {}

    header = entries[0] if entries[0].get("type") == "session" else {}

    session_id = str(header.get("id") or path.stem)
    session_name = ""
    provider = ""
    model = ""

    prompts = 0
    responses = 0
    tool_results = 0
    tool_errors = 0
    tokens = 0
    cost = 0.0

    user_times: list[pd.Timestamp] = []
    assistant_times: list[pd.Timestamp] = []

    for entry in entries:
        entry_type = str(entry.get("type") or "")

        if entry_type == "session_info":
            session_name = str(entry.get("name") or session_name)

        elif entry_type == "model_change":
            provider = str(entry.get("provider") or provider)
            model = str(entry.get("modelId") or entry.get("model") or model)

        elif entry_type == "message":
            msg = entry.get("message") or {}
            if not isinstance(msg, dict):
                continue

            role = str(msg.get("role") or "")
            ts = _parse_ts(msg.get("timestamp") or entry.get("timestamp"))

            if role == "user":
                prompts += 1
                if pd.notna(ts):
                    user_times.append(ts)

            elif role == "assistant":
                responses += 1
                provider = str(msg.get("provider") or provider)
                model = str(msg.get("model") or model)

                usage = msg.get("usage") or {}
                if isinstance(usage, dict):
                    try:
                        total = (
                            usage.get("totalTokens")
                            or usage.get("total_tokens")
                            or ((usage.get("input") or 0) + (usage.get("output") or 0))
                            or 0
                        )
                        tokens += int(total)
                    except Exception:
                        pass

                    c = usage.get("cost") or {}
                    if isinstance(c, dict):
                        try:
                            cost += float(c.get("total") or 0)
                        except Exception:
                            pass

                if pd.notna(ts):
                    assistant_times.append(ts)

            elif role == "toolResult":
                tool_results += 1
                if bool(msg.get("isError")):
                    tool_errors += 1

        elif entry_type == "usage":
            usage = entry.get("usage") or {}
            if isinstance(usage, dict):
                try:
                    total = (
                        usage.get("totalTokens")
                        or usage.get("total_tokens")
                        or ((usage.get("input") or 0) + (usage.get("output") or 0))
                        or 0
                    )
                    tokens += int(total)
                except Exception:
                    pass

                c = usage.get("cost") or {}
                if isinstance(c, dict):
                    try:
                        cost += float(c.get("total") or 0)
                    except Exception:
                        pass

    durations: list[float] = []
    for i, start in enumerate(user_times):
        next_start = user_times[i + 1] if i + 1 < len(user_times) else pd.NaT
        candidates = [
            t for t in assistant_times
            if t >= start and (pd.isna(next_start) or t < next_start)
        ]
        if candidates:
            durations.append((max(candidates) - start).total_seconds())

    try:
        mtime = datetime.fromtimestamp(path.stat().st_mtime)
    except Exception:
        mtime = datetime.now()

    return {
        "session_id": session_id,
        "session_name": session_name,
        "provider": provider,
        "model": model,
        "prompts": prompts,
        "responses": responses,
        "tool_results": tool_results,
        "tool_errors": tool_errors,
        "tokens": tokens,
        "cost": cost,
        "avg_duration": (sum(durations) / len(durations)) if durations else None,
        "mtime": mtime,
        "path": str(path),
    }

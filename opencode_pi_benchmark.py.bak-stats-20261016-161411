from __future__ import annotations

import csv
import subprocess
from concurrent.futures import ThreadPoolExecutor
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_DIR = Path.home() / "BigData"
CACHE_DIR = Path.home() / ".local" / "state" / "bigdata" / "dashboard_cache"
RESULTS_FILE = CACHE_DIR / "opencode_vs_pi.csv"

DEFAULT_MODEL = "openrouter/cohere/north-mini-code:free"
OPENCODE_BENCH_CONFIG = str(Path.home() / ".local/state/bigdata/opencode_benchmark.json")

PRESET_PROMPTS = {
    "Architecture du projet": (
        "Sans modifier aucun fichier, analyse ce projet BigData et explique clairement "
        "son architecture, le rôle de RustFS, Redpanda, Spark, Iceberg, Parquet et Streamlit, "
        "ainsi que le chemin batch et le chemin temps réel."
    ),
    "Diagnostic technique": (
        "Sans modifier aucun fichier, examine le projet et identifie trois risques ou points "
        "d'amélioration techniques. Pour chacun, explique la cause, l'impact et une correction "
        "concrète adaptée à ce projet."
    ),
    "Compréhension AGENTS.md": (
        "Sans modifier aucun fichier, explique le rôle de AGENTS.md dans ce projet et indique "
        "comment ses consignes influencent ton travail d'agent de développement."
    ),
    "Analyse du dashboard": (
        "Sans modifier aucun fichier, analyse dashboard.py et les modules associés. Résume "
        "l'organisation du dashboard Streamlit et propose trois améliorations pertinentes "
        "sans casser les pages existantes."
    ),
    "Prompt personnalisé": "",
}


def _run(cmd: list[str], timeout: int = 120) -> dict:
    start = time.perf_counter()
    try:
        p = subprocess.run(
            cmd,
            cwd=str(PROJECT_DIR),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        elapsed = time.perf_counter() - start
        stdout = (p.stdout or "").strip()
        stderr = (p.stderr or "").strip()
        return {
            "ok": p.returncode == 0 and bool(stdout),
            "seconds": elapsed,
            "response": stdout,
            "error": stderr if p.returncode != 0 else "",
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "seconds": float(timeout),
            "response": "",
            "error": f"Délai dépassé ({timeout} s)",
        }
    except FileNotFoundError:
        return {
            "ok": False,
            "seconds": 0.0,
            "response": "",
            "error": f"Commande introuvable : {cmd[0]}",
        }
    except Exception as exc:
        return {
            "ok": False,
            "seconds": 0.0,
            "response": "",
            "error": str(exc),
        }


def _metrics(text: str) -> dict:
    text = text or ""
    return {
        "chars": len(text),
        "words": len(text.split()),
        "lines": len(text.splitlines()),
        "code_blocks": text.count("```") // 2,
    }


def _append_result(row: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    exists = RESULTS_FILE.exists()
    with RESULTS_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def _save_scores(run_id: str, scores: dict) -> None:
    if not RESULTS_FILE.exists():
        return
    try:
        df = pd.read_csv(RESULTS_FILE)
    except Exception:
        return
    if "run_id" not in df.columns:
        return

    mask = df["run_id"].astype(str) == str(run_id)
    for key, value in scores.items():
        df.loc[mask, key] = value
    df.to_csv(RESULTS_FILE, index=False)


def _score_form(run_id: str) -> None:
    st.subheader("Évaluation de la qualité")
    st.caption(
        "Note les deux réponses sur les mêmes critères. "
        "Le score reste manuel afin de ne pas introduire un troisième modèle IA comme juge."
    )

    criteria = [
        ("exactitude", "Exactitude"),
        ("pertinence", "Pertinence"),
        ("clarte", "Clarté"),
        ("completude", "Complétude"),
        ("projet", "Compréhension du projet"),
    ]

    with st.form(f"quality_{run_id}"):
        left, right = st.columns(2)
        oc_scores, pi_scores = {}, {}

        with left:
            st.markdown("### OpenCode")
            for key, label in criteria:
                oc_scores[key] = st.slider(
                    label, 0, 5, 3, key=f"{run_id}_oc_{key}"
                )

        with right:
            st.markdown("### Pi.dev")
            for key, label in criteria:
                pi_scores[key] = st.slider(
                    label, 0, 5, 3, key=f"{run_id}_pi_{key}"
                )

        submitted = st.form_submit_button("💾 Enregistrer l'évaluation")

    if submitted:
        oc_total = sum(oc_scores.values())
        pi_total = sum(pi_scores.values())

        payload = {
            **{f"opencode_{k}": v for k, v in oc_scores.items()},
            **{f"pi_{k}": v for k, v in pi_scores.items()},
            "opencode_score_total": oc_total,
            "pi_score_total": pi_total,
            "quality_winner": (
                "OpenCode" if oc_total > pi_total
                else "Pi.dev" if pi_total > oc_total
                else "Égalité"
            ),
        }
        _save_scores(run_id, payload)
        st.success(
            f"Évaluation enregistrée — OpenCode : {oc_total}/25 • "
            f"Pi.dev : {pi_total}/25"
        )


def _history() -> None:
    if not RESULTS_FILE.exists():
        st.info("Aucun benchmark enregistré pour le moment.")
        return

    try:
        df = pd.read_csv(RESULTS_FILE)
    except Exception as exc:
        st.warning(f"Historique illisible : {exc}")
        return

    if df.empty:
        st.info("Aucun benchmark enregistré pour le moment.")
        return

    st.subheader("Historique des comparaisons")
    cols = [
        c for c in [
            "date", "model", "prompt_name",
            "opencode_ok", "pi_ok",
            "opencode_seconds", "pi_seconds",
            "opencode_words", "pi_words",
            "opencode_score_total", "pi_score_total",
            "quality_winner",
        ]
        if c in df.columns
    ]
    st.dataframe(
        df[cols].sort_values("date", ascending=False).head(100),
        use_container_width=True,
        hide_index=True,
    )

    if {"opencode_seconds", "pi_seconds"}.issubset(df.columns):
        oc_t = pd.to_numeric(df["opencode_seconds"], errors="coerce").mean()
        pi_t = pd.to_numeric(df["pi_seconds"], errors="coerce").mean()
        st.subheader("Temps moyen")
        st.bar_chart(
            pd.DataFrame(
                {"Temps moyen (s)": [oc_t, pi_t]},
                index=["OpenCode", "Pi.dev"],
            )
        )

    if {"opencode_score_total", "pi_score_total"}.issubset(df.columns):
        oc_q = pd.to_numeric(df["opencode_score_total"], errors="coerce").dropna()
        pi_q = pd.to_numeric(df["pi_score_total"], errors="coerce").dropna()
        if len(oc_q) or len(pi_q):
            st.subheader("Qualité moyenne")
            st.bar_chart(
                pd.DataFrame(
                    {
                        "Qualité moyenne /25": [
                            oc_q.mean() if len(oc_q) else None,
                            pi_q.mean() if len(pi_q) else None,
                        ]
                    },
                    index=["OpenCode", "Pi.dev"],
                )
            )


def render_agent_benchmark() -> None:
    st.header("⚖️ OpenCode vs Pi.dev")
    st.write(
        "Ce benchmark envoie **exactement le même prompt** à OpenCode et Pi.dev, "
        "avec **exactement le même modèle**. On compare donc surtout le comportement "
        "des deux agents : contexte, instructions, orchestration et qualité de réponse."
    )

    st.info(
        "Utilise un modèle concret pour une comparaison valide. "
        "Évite `openrouter/free` ici : ce routeur peut sélectionner un modèle différent "
        "d'une requête à l'autre."
    )

    model = st.text_input(
        "Modèle identique pour les deux agents",
        value=DEFAULT_MODEL,
        help="Modèle fixe conseillé : openrouter/cohere/north-mini-code:free",
        key="benchmark_model",
    )

    prompt_name = st.selectbox(
        "Test",
        list(PRESET_PROMPTS.keys()),
        key="benchmark_prompt_name",
    )

    prompt = st.text_area(
        "Prompt envoyé aux deux agents",
        value=PRESET_PROMPTS[prompt_name],
        height=160,
        key=f"benchmark_prompt_{prompt_name}",
    )

    st.caption(
        "Les deux commandes sont lancées depuis ~/BigData. "
        "Le dashboard ne lit, n'affiche et n'enregistre aucune clé API. "
        "OpenCode et Pi.dev sont lancés en parallèle avec un délai maximal "
        "de 120 secondes chacun."
    )

    if st.button(
        "▶️ Lancer la comparaison",
        type="primary",
        disabled=not bool(model.strip() and prompt.strip()),
        key="run_agent_benchmark",
    ):
        model_value = model.strip()

        if model_value.startswith("openrouter/"):
            opencode_model = model_value
            pi_model = model_value[len("openrouter/"):]
        else:
            opencode_model = f"openrouter/{model_value}"
            pi_model = model_value


        # Prépare une fois un contexte projet identique pour les deux agents.
        context_candidates = [
            "README.md",
            "AGENTS.md",
            "docker-compose.yml",
            "docker-compose.yaml",
            "compose.yml",
            "compose.yaml",
            "start-all.sh",
            "status-all.sh",
            "dashboard.py",
            "agents_dashboard.py",
            "redpanda_producer.py",
            "spark_redpanda_stream.py",
            "spark_dashboard_export.py",
        ]

        context_parts = []
        context_chars = 0
        context_limit = 22000

        for rel in context_candidates:
            fp = Path.home() / "BigData" / rel

            if not fp.is_file():
                continue

            try:
                content = fp.read_text(
                    encoding="utf-8",
                    errors="replace",
                )
            except Exception:
                continue

            content = content[:5000]
            block_text = (
                "\\n===== "
                + rel
                + " =====\\n"
                + content
                + "\\n"
            )

            if context_chars + len(block_text) > context_limit:
                remaining = context_limit - context_chars

                if remaining > 300:
                    context_parts.append(block_text[:remaining])

                break

            context_parts.append(block_text)
            context_chars += len(block_text)

        project_context = "".join(context_parts)

        benchmark_prompt = (
            "Tu participes à un benchmark entre deux agents de développement. "
            "Les deux agents reçoivent exactement le même contexte ci-dessous. "
            "N\'utilise aucun outil et ne tente pas d\'explorer le disque. "
            "Base-toi uniquement sur le contexte fourni. "
            "Réponds directement et en 700 mots maximum."
            "\\n\\nCONTEXTE DU PROJET :\\n"
            + project_context
            + "\\n\\nQUESTION DU BENCHMARK :\\n"
            + prompt.strip()
        )

        opencode_cmd = [
            "env",
            f"OPENCODE_CONFIG={OPENCODE_BENCH_CONFIG}",
            "opencode",
            "run",
            "--auto",
            "--agent",
            "benchmark",
            "--model",
            opencode_model,
            benchmark_prompt,
        ]

        pi_cmd = [
            "pi",
            "--approve",
            "--no-tools",
            "--provider",
            "openrouter",
            "--model",
            pi_model,
            "--print",
            benchmark_prompt,
        ]
        with st.spinner(
            "Benchmark en cours : OpenCode et Pi.dev travaillent en parallèle..."
        ):
            with ThreadPoolExecutor(max_workers=2) as pool:
                oc_future = pool.submit(_run, opencode_cmd, 120)
                pi_future = pool.submit(_run, pi_cmd, 120)
                oc = oc_future.result()
                pi = pi_future.result()

        oc_m = _metrics(oc["response"])
        pi_m = _metrics(pi["response"])
        run_id = datetime.now().strftime("%Y%m%d%H%M%S%f")

        row = {
            "run_id": run_id,
            "date": datetime.now().isoformat(timespec="seconds"),
            "model": model.strip(),
            "prompt_name": prompt_name,
            "prompt": prompt.strip(),
            "opencode_ok": oc["ok"],
            "pi_ok": pi["ok"],
            "opencode_seconds": round(oc["seconds"], 3),
            "pi_seconds": round(pi["seconds"], 3),
            "opencode_chars": oc_m["chars"],
            "pi_chars": pi_m["chars"],
            "opencode_words": oc_m["words"],
            "pi_words": pi_m["words"],
            "opencode_lines": oc_m["lines"],
            "pi_lines": pi_m["lines"],
            "opencode_code_blocks": oc_m["code_blocks"],
            "pi_code_blocks": pi_m["code_blocks"],
            "opencode_response": oc["response"],
            "pi_response": pi["response"],
            "opencode_error": oc["error"],
            "pi_error": pi["error"],
            "opencode_score_total": "",
            "pi_score_total": "",
            "quality_winner": "",
        }
        _append_result(row)

        st.session_state["last_agent_benchmark"] = {
            "run_id": run_id,
            "opencode": oc,
            "pi": pi,
            "opencode_metrics": oc_m,
            "pi_metrics": pi_m,
        }

    result = st.session_state.get("last_agent_benchmark")

    if result:
        st.subheader("Résultats")
        oc = result["opencode"]
        pi = result["pi"]
        oc_m = result["opencode_metrics"]
        pi_m = result["pi_metrics"]

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("OpenCode", "Succès" if oc["ok"] else "Erreur", f"{oc['seconds']:.2f} s")
        m2.metric("Pi.dev", "Succès" if pi["ok"] else "Erreur", f"{pi['seconds']:.2f} s")
        m3.metric("Réponse OpenCode", f"{oc_m['words']} mots", f"{oc_m['chars']} caractères")
        m4.metric("Réponse Pi.dev", f"{pi_m['words']} mots", f"{pi_m['chars']} caractères")

        left, right = st.columns(2)

        with left:
            st.markdown("### OpenCode")
            if oc["ok"]:
                st.markdown(oc["response"])
            else:
                st.error(oc["error"] or "Erreur OpenCode")

        with right:
            st.markdown("### Pi.dev")
            if pi["ok"]:
                st.markdown(pi["response"])
            else:
                st.error(pi["error"] or "Erreur Pi.dev")

        if oc["ok"] and pi["ok"]:
            _score_form(result["run_id"])

    st.divider()
    _history()

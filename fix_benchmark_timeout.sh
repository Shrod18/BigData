#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

if [ ! -f opencode_pi_benchmark.py ]; then
    echo "❌ opencode_pi_benchmark.py introuvable dans ~/BigData"
    exit 1
fi

STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP="opencode_pi_benchmark.py.bak-timeout-${STAMP}"
cp opencode_pi_benchmark.py "$BACKUP"

python3 - <<'PY'
from pathlib import Path
import re

p = Path("opencode_pi_benchmark.py")
s = p.read_text(encoding="utf-8")

if "from concurrent.futures import ThreadPoolExecutor" not in s:
    s = s.replace(
        "import subprocess\n",
        "import subprocess\nfrom concurrent.futures import ThreadPoolExecutor\n",
        1,
    )

s = re.sub(
    r"def _run\(cmd: list\[str\], timeout: int = 240\) -> dict:",
    "def _run(cmd: list[str], timeout: int = 600) -> dict:",
    s,
    count=1,
)

old = '''        with st.spinner("Benchmark en cours : OpenCode puis Pi.dev..."):
            oc = _run(
                ["opencode", "run", "--model", model.strip(), prompt.strip()]
            )
            pi = _run(
                ["pi", "--print", "--model", model.strip(), prompt.strip()]
            )
'''

new = '''        model_value = model.strip()

        if model_value.startswith("openrouter/"):
            opencode_model = model_value
            pi_model = model_value[len("openrouter/"):]
        else:
            opencode_model = f"openrouter/{model_value}"
            pi_model = model_value

        opencode_cmd = [
            "opencode",
            "run",
            "--auto",
            "--model",
            opencode_model,
            prompt.strip(),
        ]

        pi_cmd = [
            "pi",
            "--approve",
            "--provider",
            "openrouter",
            "--model",
            pi_model,
            "--print",
            prompt.strip(),
        ]

        with st.spinner(
            "Benchmark en cours : OpenCode et Pi.dev travaillent en parallèle..."
        ):
            with ThreadPoolExecutor(max_workers=2) as pool:
                oc_future = pool.submit(_run, opencode_cmd, 600)
                pi_future = pool.submit(_run, pi_cmd, 600)
                oc = oc_future.result()
                pi = pi_future.result()
'''

if old not in s:
    raise SystemExit(
        "❌ Bloc de lancement du benchmark introuvable. "
        "Aucune modification n'a été appliquée."
    )

s = s.replace(old, new, 1)

s = s.replace(
    'DEFAULT_MODEL = "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free"',
    'DEFAULT_MODEL = "openrouter/nvidia/nemotron-3.5-lightning:free"',
    1,
)

s = s.replace(
    'help="Exemple gratuit actuel via OpenRouter.",',
    'help="Modèle fixe conseillé : openrouter/nvidia/nemotron-3.5-lightning:free",',
    1,
)

old_caption = '''    st.caption(
        "Les deux commandes sont lancées depuis ~/BigData. "
        "Le dashboard ne lit, n'affiche et n'enregistre aucune clé API."
    )
'''
new_caption = '''    st.caption(
        "Les deux commandes sont lancées depuis ~/BigData. "
        "Le dashboard ne lit, n'affiche et n'enregistre aucune clé API. "
        "OpenCode et Pi.dev sont lancés en parallèle avec un délai maximal "
        "de 600 secondes chacun."
    )
'''
if old_caption in s:
    s = s.replace(old_caption, new_caption, 1)

p.write_text(s, encoding="utf-8")

print("✅ Benchmark corrigé")
print("   - exécution en parallèle")
print("   - timeout 600 s")
print("   - OpenCode avec --auto")
print("   - Pi.dev avec --approve")
print("   - provider OpenRouter explicite côté Pi")
print("   - modèle par défaut : Nemotron 3.5 Lightning Free")
PY

PYTHON_BIN=".venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
    PYTHON_BIN="python3"
fi

"$PYTHON_BIN" -m py_compile opencode_pi_benchmark.py

echo
echo "✅ Correction terminée."
echo "Sauvegarde : $BACKUP"
echo
echo "Redémarre ensuite :"
echo "  ./stop-all.sh"
echo "  ./start-all.sh"

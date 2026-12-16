"""Configuration du robot, alignée sur start-all.sh / start-rpa.sh.

Les services contrôlés sont ceux listés par start-rpa.sh dans
~/.local/state/bigdata/rpa_services. Sans ce fichier : variable d'environnement
RPA_SERVICES, sinon streamlit, docsify et rustfs.
"""
import os
from pathlib import Path

TOUS = {
    "streamlit": "http://localhost:8501",
    "docsify": "http://localhost:3000",
    "rustfs": "http://localhost:9001",
    "redpanda_console": "http://localhost:8080",
    "arroyo": "http://localhost:5115",
    "langflow": "http://localhost:7862",
}


def _services():
    fichier = Path.home() / ".local/state/bigdata/rpa_services"
    texte = os.getenv("RPA_SERVICES") or (
        fichier.read_text() if fichier.exists() else "streamlit docsify rustfs"
    )
    return [s for s in texte.replace(",", " ").split() if s in TOUS]


DASHBOARDS = {nom: TOUS[nom] for nom in _services()}
BROKER = os.getenv(
    "REDPANDA_BROKER", "127.0.0.1:19092,127.0.0.1:29092,127.0.0.1:39092"
).split(",")
TOPIC = "rpa.controles"

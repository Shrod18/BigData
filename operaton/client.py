"""Accès à l'API REST d'Operaton, partagé par worker.py et deployer.py."""
import os
from pathlib import Path

import requests

URL = os.getenv("OPERATON_URL", "http://127.0.0.1:8085/engine-rest")
IDENTIFIANTS = Path.home() / ".config/bigdata/operaton.env"


def session():
    valeurs = dict(
        ligne.split("=", 1)
        for ligne in IDENTIFIANTS.read_text().splitlines()
        if "=" in ligne and not ligne.startswith("#")
    )
    s = requests.Session()
    s.auth = (valeurs["OPERATON_BPM_ADMINUSER_ID"], valeurs["OPERATON_BPM_ADMINUSER_PASSWORD"])
    return s

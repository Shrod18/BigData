# Module RPA (Robot Framework)

Le robot ouvre les six interfaces de la plateforme, vérifie qu'elles s'affichent sans erreur,
prend une capture et publie OK/KO dans le topic Redpanda `rpa.controles`.

1. Copier `rpa/` et `airflow/dags/rpa_controle_quotidien.py` à la racine du projet (`~/BigData`).
2. Démarrer la plateforme avec `./start-all.sh` (URL et brokers : `rpa/config.py`).
3. Lancer : `./rpa/run.sh` (sans Redpanda : `./rpa/run.sh --variable PUBLIER:False`).
4. Lire le rapport : `logs/rpa/report.html`.

Prérequis (WSL/Linux) : Python 3 avec venv, Node.js et npm. Le premier lancement télécharge Chromium ;
s'il manque des bibliothèques système : `sudo npx playwright install-deps chromium`.

Sans navigateur (si Chromium bloque) : `./rpa/run.sh --variable NAVIGATEUR_ACTIF:False`

## Démarrage léger

`./start-rpa.sh` lance seulement RustFS, Streamlit et Docsify. Options :
`WITH_REDPANDA=1`, `WITH_ARROYO=1`, `WITH_LANGFLOW=1`, `WITH_OPENCODE=1`.
Le robot ne contrôle que les services démarrés (liste écrite dans
`~/.local/state/bigdata/rpa_services`). Publication Redpanda : `WITH_REDPANDA=1`.

## Conception agentique d'un PPTX

`./rpa/run_pptx.sh` : OpenCode lit `pptx_agent/brief.md`, écrit `build_deck.py` (python-pptx),
LibreOffice capture chaque diapositive, OpenCode regarde les captures et corrige (3 itérations).
Résultats dans `logs/rpa/pptx/` : `deck_final.pptx`, `planche_finale.png`, `planche_iteration_N.png`,
traces des agents. Options : `--variable ITERATIONS:2`, `--variable MODELE:fournisseur/modele`,
`--variable FLAGS:"--auto"`. Prérequis : `sudo apt install -y libreoffice-impress poppler-utils fonts-liberation fonts-crosextra-carlito`.

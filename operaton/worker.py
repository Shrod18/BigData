"""Exécute les tâches de service du processus BPMN (modèle « external task »).

Operaton n'exécute rien lui-même : ce programme lui demande du travail pour les
topics ci-dessous, l'exécute dans WSL, puis renvoie le résultat.
Un échec métier (EchecPipeline) suit la branche d'erreur du diagramme ; une
erreur imprévue est retentée, puis signalée comme incident dans Cockpit.
"""
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

PROJET = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJET))
import dbt_worker as dbt  # noqa: E402

from client import URL, session  # noqa: E402

WORKER = "bigdata-worker"
VERROU_MS = 120_000
DELAI_DBT = 1800
TABLES = {"dim_sessions", "mart_opencode_daily_activity"}
API = session()


class EchecPipeline(Exception):
    """Échec attendu, à traiter par une personne dans Tasklist."""


def appel(chemin, corps, timeout=15):
    rep = API.post(f"{URL}{chemin}", json=corps, timeout=timeout)
    rep.raise_for_status()
    return rep


def verifier_rustfs(tache):
    try:
        requests.get("http://127.0.0.1:9000/minio/health/live", timeout=15).raise_for_status()
    except requests.RequestException as exc:
        raise EchecPipeline(f"RustFS ne répond pas sur le port 9000 ({type(exc).__name__}).")
    return {}


def transformer_dbt(tache):
    if dbt.read_json(dbt.STATUS).get("status") == "running" and dbt.running_pid():
        raise EchecPipeline("Une transformation dbt est déjà en cours.")
    debut = datetime.now(timezone.utc)
    ponctuel = None
    if dbt.running_pid():
        dbt.REQUEST.touch()  # le worker dbt de start-all.sh prend la demande
    else:
        ponctuel = subprocess.Popen(
            [str(PROJET / ".venv-dbt/bin/python"), str(PROJET / "dbt_worker.py"), "--once"]
        )
    limite = time.monotonic() + DELAI_DBT
    try:
        while time.monotonic() < limite:
            # Lu avant le statut : si dbt est fini, le statut lu ensuite est définitif.
            termine = ponctuel is not None and ponctuel.poll() is not None
            statut = dbt.read_json(dbt.STATUS)
            if statut.get("started_at") and datetime.fromisoformat(statut["started_at"]) >= debut:
                etat = statut.get("status")
                if etat == "success":
                    return {"dbt_demarre_a": {"value": statut["started_at"], "type": "String"}}
                if etat in ("error", "deferred", "stopped"):
                    raise EchecPipeline(f"dbt ({etat}) : {statut.get('message', '')}")
            if termine:
                raise EchecPipeline("Le worker dbt s'est arrêté sans donner de résultat.")
            appel(f"/external-task/{tache['id']}/extendLock",
                  {"workerId": WORKER, "newDuration": VERROU_MS})
            time.sleep(5)
        raise EchecPipeline("Délai maximal dbt dépassé (30 min).")
    finally:
        if ponctuel is None:
            dbt.REQUEST.unlink(missing_ok=True)
        elif ponctuel.poll() is None:
            ponctuel.terminate()
            ponctuel.wait()


def controler_cache(tache):
    cache = dbt.read_json(dbt.DATA)
    if not TABLES.issubset(cache.get("tables", {})):
        raise EchecPipeline("Cache Streamlit incomplet.")
    debut = tache["variables"]["dbt_demarre_a"]["value"]
    if datetime.fromisoformat(cache["generated_at"]) < datetime.fromisoformat(debut):
        raise EchecPipeline("Le cache Streamlit n'a pas été actualisé.")
    return {
        f"lignes_{nom}": {"value": cache["tables"][nom].get("count", 0), "type": "Long"}
        for nom in sorted(TABLES)
    }


TOPICS = {
    "bigdata-verifier-rustfs": verifier_rustfs,
    "bigdata-transformer-dbt": transformer_dbt,
    "bigdata-controler-cache": controler_cache,
}


def traiter(tache):
    base = f"/external-task/{tache['id']}"
    nom = tache["topicName"]
    print(f"{datetime.now():%H:%M:%S} {nom} : début", flush=True)
    try:
        variables = TOPICS[nom](tache)
        appel(f"{base}/complete", {"workerId": WORKER, "variables": variables})
        print(f"{datetime.now():%H:%M:%S} {nom} : OK", flush=True)
    except EchecPipeline as exc:
        print(f"{datetime.now():%H:%M:%S} {nom} : ECHEC {exc}", flush=True)
        appel(f"{base}/bpmnError", {
            "workerId": WORKER, "errorCode": "PIPELINE_KO", "errorMessage": str(exc)})
    except Exception as exc:
        print(f"{datetime.now():%H:%M:%S} {nom} : ERREUR {exc!r}", flush=True)
        restants = 2 if tache.get("retries") is None else tache["retries"] - 1
        appel(f"{base}/failure", {
            "workerId": WORKER, "errorMessage": repr(exc)[:500],
            "retries": max(restants, 0), "retryTimeout": 30_000})


def main():
    print("Worker Operaton prêt.", flush=True)
    while True:
        try:
            taches = appel("/external-task/fetchAndLock", {
                "workerId": WORKER, "maxTasks": 1, "asyncResponseTimeout": 20_000,
                "topics": [{"topicName": t, "lockDuration": VERROU_MS} for t in TOPICS],
            }, timeout=30).json()
            for tache in taches:
                traiter(tache)
        except requests.RequestException as exc:
            print(f"Operaton injoignable, nouvel essai dans 10 s : {exc}", flush=True)
            time.sleep(10)


if __name__ == "__main__":
    main()

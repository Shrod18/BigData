from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import time

import pendulum

from airflow.sdk import DAG
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.python import PythonOperator


STATE = Path("/opt/airflow/bigdata-state")
CACHE = STATE / "dashboard_cache"
STATUS = CACHE / "dbt_status.json"
DATA = CACHE / "dbt_data.json"
REQUEST = STATE / "dbt.request"


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def dbt_build_and_export():

    if not (STATE / "dbt-worker.pid").exists():
        raise RuntimeError("Worker dbt absent dans WSL")

    previous = read_json(STATUS)

    if previous.get("status") == "running":
        raise RuntimeError("Une transformation dbt est deja en cours")

    started = datetime.now(timezone.utc)

    REQUEST.touch()

    print("Transformation dbt demandee", flush=True)

    deadline = time.monotonic() + 1800

    while time.monotonic() < deadline:

        status = read_json(STATUS)
        started_at = status.get("started_at")

        if started_at:

            execution = datetime.fromisoformat(started_at)

            if execution >= started:

                current = status.get("status")

                print(f"Etat dbt : {current}", flush=True)

                if current == "success":
                    return started.isoformat()

                if current in ("error", "deferred", "stopped"):
                    raise RuntimeError(
                        status.get("message", current)
                    )

        time.sleep(10)

    REQUEST.unlink(missing_ok=True)

    raise TimeoutError("Delai maximal dbt depasse")


def check_dashboard_cache(ti):

    started_at = ti.xcom_pull(
        task_ids="dbt_build_and_export"
    )

    data = read_json(DATA)

    expected = {
        "dim_sessions",
        "mart_opencode_daily_activity"
    }

    if not expected.issubset(data.get("tables", {})):
        raise RuntimeError("Cache Streamlit incomplet")

    generated_at = data.get("generated_at")

    if not generated_at or not started_at:
        raise RuntimeError("Date du cache absente")

    if datetime.fromisoformat(generated_at) < datetime.fromisoformat(started_at):
        raise RuntimeError("Le cache n'a pas ete actualise")

    print("Cache Streamlit valide")

    for name, table in data["tables"].items():
        print(f"{name} : {table.get('count', 0)} lignes")

    return generated_at


with DAG(
    dag_id="bigdata_dbt_pipeline",
    description="Orchestration ELT OpenCode avec dbt et Spark",
    start_date=pendulum.datetime(
        2026, 12, 1, tz="Europe/Paris"
    ),
    schedule="@hourly",
    catchup=False,
    max_active_runs=1,
    max_active_tasks=1,
    default_args={
        "owner": "pauline",
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    },
    tags=["bigdata", "dbt", "spark", "iceberg"],
) as dag:

    check_rustfs = BashOperator(
        task_id="check_rustfs",
        bash_command=(
            "curl --fail --silent --show-error "
            "--max-time 15 "
            "http://rustfs:9000/minio/health/live"
        ),
    )

    dbt_build = PythonOperator(
        task_id="dbt_build_and_export",
        python_callable=dbt_build_and_export,
        execution_timeout=timedelta(minutes=35),
    )

    check_cache = PythonOperator(
        task_id="check_dashboard_cache",
        python_callable=check_dashboard_cache,
    )

    check_rustfs >> dbt_build >> check_cache

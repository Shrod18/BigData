"""Lance chaque jour le robot de contrôle de la plateforme."""
import os
from datetime import datetime

from airflow import DAG

try:  # Airflow 3
    from airflow.providers.standard.operators.bash import BashOperator
except ImportError:  # Airflow 2
    from airflow.operators.bash import BashOperator

PROJET = os.getenv("BIGDATA_HOME", os.path.expanduser("~/BigData"))

with DAG(
    dag_id="rpa_controle_quotidien",
    start_date=datetime(2026, 12, 1),
    schedule="@daily",
    catchup=False,
) as dag:
    BashOperator(task_id="controle_dashboards", bash_command=f"bash '{PROJET}/rpa/run.sh' ")

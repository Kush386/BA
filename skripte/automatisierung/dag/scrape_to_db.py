import os
import subprocess
import logging
import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator

# Zeitzone für Europe/Zurich
local_tz = pendulum.timezone("Europe/Zurich")

# Standard‑Parameter für alle Tasks
default_args = {
    "owner": "ubuntu",
    "depends_on_past": False,
    "start_date": pendulum.datetime(2025, 4, 26, tz=local_tz),  # liegt bewusst in der Vergangenheit
    "email": [
        "p.zinniker@gmail.com",
        "vejsekus@students.zhaw.ch",
    ],
    "email_on_failure": True,                                   # E-Mails wenn ein task failed
    "retries": 0,                                               # kein Retry
}

# ---------------------------------------------------------------------------
# Helper‑Funktionen, die jeweils ein Python‑Skript via subprocess ausführen
# ---------------------------------------------------------------------------

def _run_python_script(script_path: str):
    """Führt ein externes Python-Skript aus und streamt stdout/stderr in Echtzeit in den Airflow-Log."""
    logging.info("Starte %s", os.path.basename(script_path))

    env = {**os.environ, "PATH": "/usr/bin:" + os.environ.get("PATH", "")}
    process = subprocess.Popen(
        ["/home/ubuntu/airflow_env/venv/bin/python", script_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        bufsize=1,
    )

    # Zeilen direkt weiterleiten
    for line in process.stdout:
        logging.info(line.rstrip())

    process.wait()

    if process.returncode != 0:
        logging.error("Fehler in %s (Returncode %s)", os.path.basename(script_path), process.returncode)
        raise subprocess.CalledProcessError(process.returncode, process.args)

def run_scraping_script():
    _run_python_script("/home/ubuntu/aw_scraping/skripte/scraping/aw_scraping.py")

def run_clean_data_script():
    _run_python_script("/home/ubuntu/aw_scraping/skripte/bereinigung/aw_bereinigung.py")

def run_db_load_script():
    _run_python_script("/home/ubuntu/aw_scraping/skripte/datenbank_load/immobilien.py")

# ---------------------------------------------------------------------------
# Bash‑Snippet zum Aufruf der Datenbank‑Prozedur
# ---------------------------------------------------------------------------
BASH_SCRIPT = r"""
set -euo pipefail
PGPASSWORD='{{ conn.postgres_master.password }}' \
psql -v ON_ERROR_STOP=1 \
     -h "{{ conn.postgres_master.host }}" \
     -U "{{ conn.postgres_master.login }}" \
     -d "{{ conn.postgres_master.schema }}" \
     -c "CALL create_immo_angereichert_daily();"
"""

# ---------------------------------------------------------------------------
# Definition des DAG "scrape_to_db"
# ---------------------------------------------------------------------------
with DAG(
    dag_id="scrape_to_db",                    # Name
    description="Scraping ➜ Bereinigung ➜ DB‑Load ➜ Enrichment",
    default_args=default_args,
    schedule_interval="15 10 * * *",          # täglich 10:15 Europe/Zurich
    catchup=False,                            # kein Backfill
) as dag:

    # 1) Scraping
    run_scraping = PythonOperator(
        task_id="run_scraping",
        python_callable=run_scraping_script,
    )

    # 2) Datenbereinigung
    clean_data = PythonOperator(
        task_id="clean_data",
        python_callable=run_clean_data_script,
    )

    # 3) DB‑Load Immobilien
    immo_db_load = PythonOperator(
        task_id="immo_db_load",
        python_callable=run_db_load_script,
    )

    # 4) Enrichment – Aufruf der Prozedur
    enrich_data = BashOperator(
        task_id="enrich_data",
        bash_command=BASH_SCRIPT,
        env={
            "PATH": "/usr/bin:/bin",
            "PGPASSWORD": "{{ conn.postgres_master.password }}",
        },
    )

    # Task‑Reihenfolge
    run_scraping >> clean_data >> immo_db_load >> enrich_data

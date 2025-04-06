from airflow import DAG
from airflow.operators.python_operator import PythonOperator
from datetime import datetime, timedelta
import subprocess

# Standard-Argumente für den DAG
default_args = {
    'owner': 'ubuntu',
    'depends_on_past': False,
    'start_date': datetime(2025, 4, 1),
    'email': ['p.zinniker@gmail.com', 'vejsekus@students.zhaw.ch'],
    'email_on_failure': True,   # Bei Fehlschlag automatischer E-Mail-Versand
    'email_on_retry': False,
    'retries': 0,
    'retry_delay': timedelta(minutes=5),
}

# Task 1: AW-Scraping-Skript mit System-Python /usr/bin/python3 ausführen
def run_scraping():
    subprocess.run(["/usr/bin/python3", "/home/ubuntu/aw_scraping/skripte/scraping/aw_scraping.py"], check=True)

# Task 2: Bereinigungs-Skript mit System-Python ausführen
def run_bereinigung():
    subprocess.run(["/usr/bin/python3", "/home/ubuntu/aw_scraping/skripte/bereinigung/aw_bereinigung.py"], check=True)

# Task 3: DB-Load-Skript mit System-Python ausführen
def run_datenbank_load():
    subprocess.run(["/usr/bin/python3", "/home/ubuntu/aw_scraping/skripte/datenbank_load/immobilien.py"], check=True)

# DAG-Definition
with DAG(
    dag_id='aw_scraping_dag',
    default_args=default_args,
    description='Führt nacheinander AW-Scraping, Bereinigung und DB-Load Skripte aus',
    schedule_interval='35 9 * * *',  # Täglich um 09:35 Uhr
    catchup=False
) as dag:

    # Airflow-Tasks mit PythonOperator
    scraping_task = PythonOperator(
        task_id='run_scraping',
        python_callable=run_scraping
    )

    bereinigung_task = PythonOperator(
        task_id='run_bereinigung',
        python_callable=run_bereinigung
    )

    db_load_task = PythonOperator(
        task_id='run_datenbank_load',
        python_callable=run_datenbank_load
    )

    # Task-Abfolge festlegen
    scraping_task >> bereinigung_task >> db_load_task

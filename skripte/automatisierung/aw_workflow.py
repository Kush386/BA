from airflow import DAG
from airflow.operators.bash import BashOperator
from datetime import datetime, timedelta

default_args = {
    'owner': 'ubuntu',
    'depends_on_past': False,
    'start_date': datetime(2025, 4, 1),
    'email': ['p.zinniker@gmail.com', 'vejsekus@students.zhaw.ch'],
    'email_on_failure': True,  # Bei Fehler wird automatisch eine E-Mail versendet
    'email_on_retry': False,
    'retries': 0,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
    dag_id='aw_scraping_dag',
    default_args=default_args,
    description='Führt nacheinander AW-Scraping, Bereinigung und DB-Load Skripte aus',
    schedule_interval='0 8 * * *',  # Täglich um 08:00 Uhr
    catchup=False,
) as dag:

    scraping_task = BashOperator(
        task_id='run_scraping',
        bash_command='python3 /home/ubuntu/aw_scraping/skripte/scraping/aw_scraping.py'
    )

    bereinigung_task = BashOperator(
        task_id='run_bereinigung',
        bash_command='python3 /home/ubuntu/aw_scraping/skripte/bereinigung/aw_bereinigung.py'
    )

    db_load_task = BashOperator(
        task_id='run_datenbank_load',
        bash_command='python3 /home/ubuntu/aw_scraping/skripte/datenbank_load/immobilien.py'
    )

    # Die Tasks werden nacheinander ausgeführt. Bei einem Fehler in einem Task
    # bricht der DAG ab und die E-Mail wird versendet.
    scraping_task >> bereinigung_task >> db_load_task

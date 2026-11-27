"""DAG diario: ingesta OCDS → Glue (bronze→silver) → Crawler → dbt build (gold).

Variables de Airflow requeridas: lake_bucket, glue_job_name, crawler_name, dbt_project_dir.
Funciona en Amazon MWAA o en Airflow local (apache-airflow-providers-amazon).
Requiere el paquete ``ocds_pipeline`` instalado en el entorno de Airflow (ver README).
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from airflow import DAG
from airflow.models import Variable
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.providers.amazon.aws.operators.glue import GlueJobOperator
from airflow.providers.amazon.aws.operators.glue_crawler import GlueCrawlerOperator


def ingest_year_to_bronze(**context) -> str:
    """Invoca el caso de uso de ingesta; el DAG no contiene lógica de negocio."""
    from ocds_pipeline.bootstrap import build_ingest_annual_dataset

    use_case = build_ingest_annual_dataset(data_dir=Path("/tmp"), bucket=Variable.get("lake_bucket"))
    return use_case.execute(year=context["logical_date"].year, ingest_date=dt.date.today())


with DAG(
    dag_id="peru_procurement_pipeline",
    start_date=dt.datetime(2026, 1, 1),
    schedule="0 6 * * *",  # 06:00 UTC = 01:00 hora de Lima
    catchup=False,
    default_args={"retries": 2, "retry_delay": dt.timedelta(minutes=10)},
    tags=["ocds", "lakehouse"],
) as dag:
    ingest = PythonOperator(task_id="ingest_bronze", python_callable=ingest_year_to_bronze)

    # Glue procesa exactamente el archivo que se acaba de ingerir (no todo el historial
    # de bronze), así cada corrida diaria no duplica procesos de días anteriores.
    bronze_to_silver = GlueJobOperator(
        task_id="bronze_to_silver",
        job_name="{{ var.value.glue_job_name }}",
        script_args={"--bronze_path": "{{ ti.xcom_pull(task_ids='ingest_bronze') }}"},
        wait_for_completion=True,
    )

    crawl_silver = GlueCrawlerOperator(task_id="crawl_silver", config={"Name": "{{ var.value.crawler_name }}"})

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="cd {{ var.value.dbt_project_dir }} && dbt build --fail-fast",
    )

    ingest >> bronze_to_silver >> crawl_silver >> dbt_build

"""AWS Glue (PySpark): bronze JSONL.gz → silver Parquet particionado por año.

Es un adaptador más: reutiliza la capa anticorrupción (``release_translator``) y
el modelo de persistencia (``silver_tables``), así produce exactamente las mismas
tablas que el modo local y su lógica ya está cubierta por los tests.
El paquete ``ocds_pipeline`` se adjunta al job con ``--extra-py-files``.

Parámetros del job:
    --bronze_path  s3://<bucket>/bronze/ocds/year=2025/ingest_date=2026-11-27/2025.jsonl.gz
    --silver_path  s3://<bucket>/silver/ocds
"""
import json
import sys

from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

from ocds_pipeline.adapters.ocds.release_translator import (
    InvalidReleaseError,
    extract_releases,
    translate_release,
)
from ocds_pipeline.adapters.silver.silver_tables import (
    PARTITION_COLUMN,
    SILVER_SCHEMAS,
    SILVER_TABLES,
    as_ordered_values,
    to_silver_rows,
)

SPARK_TYPES = {"string": StringType(), "double": DoubleType(), "int": LongType()}


def spark_schema(table):
    return StructType([StructField(column, SPARK_TYPES[kind], True) for column, kind in SILVER_SCHEMAS[table]])


def line_to_table_rows(line):
    """Convierte una línea JSONL en pares (tabla, valores). Las líneas inválidas se descartan."""
    try:
        document = json.loads(line)
    except ValueError:
        return []
    table_rows = []
    for release in extract_releases(document):
        try:
            process = translate_release(release)
        except InvalidReleaseError:
            continue
        for table, rows in to_silver_rows(process).items():
            table_rows.extend((table, as_ordered_values(table, row)) for row in rows)
    return table_rows


def write_table(spark, table_rows, table, silver_path):
    values = table_rows.filter(lambda pair: pair[0] == table).map(lambda pair: pair[1])
    (
        spark.createDataFrame(values, schema=spark_schema(table))
        .repartition(PARTITION_COLUMN)
        .write.mode("overwrite")
        .partitionBy(PARTITION_COLUMN)
        .parquet(f"{silver_path.rstrip('/')}/{table}/")
    )


def main():
    args = getResolvedOptions(sys.argv, ["JOB_NAME", "bronze_path", "silver_path"])
    spark_context = SparkContext()
    glue_context = GlueContext(spark_context)
    spark = glue_context.spark_session
    # Solo reemplaza los años presentes en esta corrida; el resto de particiones se conserva.
    spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")

    job = Job(glue_context)
    job.init(args["JOB_NAME"], args)

    table_rows = (
        spark_context.textFile(args["bronze_path"])
        .filter(lambda line: line.strip())
        .flatMap(line_to_table_rows)
        .cache()
    )
    for table in SILVER_TABLES:
        write_table(spark, table_rows, table, args["silver_path"])

    job.commit()


if __name__ == "__main__":
    main()

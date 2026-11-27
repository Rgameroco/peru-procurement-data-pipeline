"""Adaptador de entrada: línea de comandos.

Ejemplos:
    python -m ocds_pipeline ingest --year 2025
    python -m ocds_pipeline ingest --year 2025 --bucket mi-bucket
    python -m ocds_pipeline transform data/bronze/ocds/year=2025/ingest_date=2026-11-27/2025.jsonl.gz --limit 5000
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
from pathlib import Path
from typing import List, Optional

from ... import bootstrap

log = logging.getLogger("ocds_pipeline")


def main(argv: Optional[List[str]] = None) -> None:
    args = _build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args.handler(args)


def _run_ingest(args: argparse.Namespace) -> None:
    use_case = bootstrap.build_ingest_annual_dataset(args.data_dir, args.bucket)
    location = use_case.execute(args.year, dt.date.today())
    log.info("Dataset %s guardado en %s", args.year, location)


def _run_transform(args: argparse.Namespace) -> None:
    use_case = bootstrap.build_silver_tables(args.out)
    report = use_case.execute(str(args.input), args.limit)
    log.info(
        "Procesos: %d | descartados: %d | filas por tabla: %s",
        report.processes,
        report.skipped_records,
        report.rows_per_table,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ocds_pipeline",
        description="Pipeline de contrataciones públicas del Perú (OCDS).",
        epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser("ingest", help="Descarga un año a la capa bronze")
    ingest.add_argument("--year", type=int, required=True, help="Año de los procesos")
    ingest.add_argument("--data-dir", type=Path, default=Path("data"), help="Carpeta local (default: data/)")
    ingest.add_argument("--bucket", help="Bucket S3; si se omite, se guarda en local")
    ingest.set_defaults(handler=_run_ingest)

    transform = commands.add_parser("transform", help="Convierte bronze en tablas silver (Parquet)")
    transform.add_argument("input", type=Path, help="Archivo .jsonl.gz de la capa bronze")
    transform.add_argument("--out", type=Path, default=Path("data/silver"), help="Salida (default: data/silver)")
    transform.add_argument("--limit", type=int, help="Procesar solo los primeros N procesos")
    transform.set_defaults(handler=_run_transform)

    return parser

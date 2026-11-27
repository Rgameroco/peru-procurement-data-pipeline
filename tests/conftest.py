"""Datos de prueba compartidos: un release OCDS realista y constructores del dominio."""
from __future__ import annotations

import copy
import gzip
import json
from pathlib import Path
from typing import Any, Callable, Dict, Iterable

import pytest

from ocds_pipeline.domain import (
    Award,
    Contract,
    ContractingProcess,
    Money,
    Organization,
    Party,
    Tender,
)

_SAMPLE_RELEASE: Dict[str, Any] = {
    "ocid": "ocds-dgv273-seacev3-1000001",
    "date": "2025-03-10T10:00:00-05:00",
    "buyer": {"id": "PE-RUC-20131370998", "name": "MUNICIPALIDAD PROVINCIAL DE AREQUIPA"},
    "tender": {
        "id": "1000001",
        "title": "ADQUISICION DE EQUIPOS DE COMPUTO",
        "status": "complete",
        "procurementMethod": "open",
        "procurementMethodDetails": "Licitación Pública",
        "mainProcurementCategory": "goods",
        "value": {"amount": "150000.50", "currency": "PEN"},
        "datePublished": "2025-02-01T09:00:00-05:00",
        "tenderers": [{"id": "PE-RUC-1"}, {"id": "PE-RUC-2"}],
    },
    "awards": [
        {
            "id": "A1",
            "status": "active",
            "date": "2025-02-20T00:00:00-05:00",
            "value": {"amount": 140000, "currency": "PEN"},
            "suppliers": [{"id": "PE-RUC-20600000001", "name": "TECNO SAC"}],
        }
    ],
    "contracts": [
        {
            "id": "C1",
            "awardID": "A1",
            "status": "active",
            "dateSigned": "2025-03-05T00:00:00-05:00",
            "value": {"amount": 140000, "currency": "PEN"},
        }
    ],
    "parties": [
        {
            "id": "PE-RUC-20600000001",
            "name": "TECNO SAC",
            "roles": ["supplier", "tenderer"],
            "address": {"region": "AREQUIPA"},
        },
        {"id": "PE-RUC-20131370998", "name": "MUNICIPALIDAD PROVINCIAL DE AREQUIPA", "roles": ["buyer"]},
    ],
}


@pytest.fixture
def ocds_release() -> Dict[str, Any]:
    """Copia nueva en cada test, para que modificarla no afecte a otros."""
    return copy.deepcopy(_SAMPLE_RELEASE)


@pytest.fixture
def make_process() -> Callable[..., ContractingProcess]:
    """Construye un ContractingProcess válido; cada test cambia solo lo que le importa."""

    def _make(ocid: str = "ocds-test-1", year: int = 2025, **overrides: Any) -> ContractingProcess:
        defaults = dict(
            ocid=ocid,
            year=year,
            buyer=Organization(id="BUYER-1", name="ENTIDAD"),
            tender=Tender(
                id="T1",
                title="COMPRA",
                status="complete",
                procurement_method="open",
                procurement_method_details="Licitación Pública",
                main_category="goods",
                value=Money(1000.0, "PEN"),
                published_at=f"{year}-01-15",
                number_of_tenderers=2,
            ),
            awards=(Award("A1", "active", f"{year}-02-01", Money(900.0, "PEN"), (Organization("S1", "PROV"),)),),
            contracts=(Contract("C1", "A1", "active", f"{year}-03-01", Money(900.0, "PEN")),),
            parties=(Party(Organization("S1", "PROV"), ("supplier",), "LIMA"),),
        )
        defaults.update(overrides)
        return ContractingProcess(**defaults)

    return _make


@pytest.fixture
def write_jsonl_gz(tmp_path: Path) -> Callable[[Iterable[str]], Path]:
    """Escribe líneas en un .jsonl.gz temporal y devuelve su ruta."""

    def _write(lines: Iterable[str]) -> Path:
        path = tmp_path / "bronze.jsonl.gz"
        with gzip.open(path, "wt", encoding="utf-8") as file:
            for line in lines:
                file.write(line + "\n")
        return path

    return _write


def as_json(document: Dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False)

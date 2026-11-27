"""Modelo de persistencia de la capa silver: cómo se aplana un proceso en tablas.

Es una preocupación de infraestructura (no de dominio), compartida por el
escritor Parquet local y el job de AWS Glue para que ambos produzcan lo mismo.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from ...domain import Award, Contract, ContractingProcess, Organization, Party

Row = Dict[str, Any]

# Columnas de cada tabla y su tipo lógico ("string", "double" o "int").
SILVER_SCHEMAS: Dict[str, List[Tuple[str, str]]] = {
    "tenders": [
        ("ocid", "string"),
        ("tender_id", "string"),
        ("title", "string"),
        ("status", "string"),
        ("procurement_method", "string"),
        ("procurement_method_details", "string"),
        ("main_category", "string"),
        ("amount", "double"),
        ("currency", "string"),
        ("buyer_id", "string"),
        ("buyer_name", "string"),
        ("date_published", "string"),
        ("number_of_tenderers", "int"),
        ("year", "int"),
    ],
    "awards": [
        ("ocid", "string"),
        ("award_id", "string"),
        ("status", "string"),
        ("award_date", "string"),
        ("amount", "double"),
        ("currency", "string"),
        ("year", "int"),
    ],
    "award_suppliers": [
        ("ocid", "string"),
        ("award_id", "string"),
        ("supplier_id", "string"),
        ("supplier_name", "string"),
        ("year", "int"),
    ],
    "contracts": [
        ("ocid", "string"),
        ("contract_id", "string"),
        ("award_id", "string"),
        ("status", "string"),
        ("date_signed", "string"),
        ("amount", "double"),
        ("currency", "string"),
        ("year", "int"),
    ],
    "parties": [
        ("ocid", "string"),
        ("party_id", "string"),
        ("name", "string"),
        ("roles", "string"),
        ("region", "string"),
        ("year", "int"),
    ],
}

SILVER_TABLES: Tuple[str, ...] = tuple(SILVER_SCHEMAS)
PARTITION_COLUMN = "year"


def to_silver_rows(process: ContractingProcess) -> Dict[str, List[Row]]:
    """Aplana un proceso en filas para cada tabla silver."""
    return {
        "tenders": [_tender_row(process)],
        "awards": [_award_row(process, award) for award in process.awards],
        "award_suppliers": [
            _award_supplier_row(process, award, supplier)
            for award in process.awards
            for supplier in award.suppliers
        ],
        "contracts": [_contract_row(process, contract) for contract in process.contracts],
        "parties": [_party_row(process, party) for party in process.parties],
    }


def as_ordered_values(table: str, row: Row) -> Tuple[Any, ...]:
    """Valores de la fila en el orden del esquema (lo que necesita Spark)."""
    return tuple(row[column] for column, _ in SILVER_SCHEMAS[table])


def _tender_row(process: ContractingProcess) -> Row:
    tender = process.tender
    return {
        "ocid": process.ocid,
        "tender_id": tender.id,
        "title": tender.title,
        "status": tender.status,
        "procurement_method": tender.procurement_method,
        "procurement_method_details": tender.procurement_method_details,
        "main_category": tender.main_category,
        "amount": tender.value.amount,
        "currency": tender.value.currency,
        "buyer_id": process.buyer.id,
        "buyer_name": process.buyer.name,
        "date_published": tender.published_at,
        "number_of_tenderers": tender.number_of_tenderers,
        "year": process.year,
    }


def _award_row(process: ContractingProcess, award: Award) -> Row:
    return {
        "ocid": process.ocid,
        "award_id": award.id,
        "status": award.status,
        "award_date": award.awarded_at,
        "amount": award.value.amount,
        "currency": award.value.currency,
        "year": process.year,
    }


def _award_supplier_row(process: ContractingProcess, award: Award, supplier: Organization) -> Row:
    return {
        "ocid": process.ocid,
        "award_id": award.id,
        "supplier_id": supplier.id,
        "supplier_name": supplier.name,
        "year": process.year,
    }


def _contract_row(process: ContractingProcess, contract: Contract) -> Row:
    return {
        "ocid": process.ocid,
        "contract_id": contract.id,
        "award_id": contract.award_id,
        "status": contract.status,
        "date_signed": contract.signed_at,
        "amount": contract.value.amount,
        "currency": contract.value.currency,
        "year": process.year,
    }


def _party_row(process: ContractingProcess, party: Party) -> Row:
    return {
        "ocid": process.ocid,
        "party_id": party.organization.id,
        "name": party.organization.name,
        "roles": ",".join(party.roles),
        "region": party.region,
        "year": process.year,
    }

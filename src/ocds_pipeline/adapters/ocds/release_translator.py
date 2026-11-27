"""Capa anticorrupción: traduce el formato externo OCDS al modelo de dominio.

Todo el conocimiento sobre nombres de campos OCDS (``tenderPeriod``, ``awardID``,
``dateSigned``...) vive aquí y en ningún otro lugar.
"""
from __future__ import annotations

import math
from typing import Any, Iterator, Mapping, Optional, Tuple

from ...domain import (
    UNKNOWN_YEAR,
    Award,
    Contract,
    ContractingProcess,
    Money,
    Organization,
    Party,
    Tender,
)

JsonObject = Mapping[str, Any]


class InvalidReleaseError(ValueError):
    """El release no tiene la información mínima para formar un proceso."""


def extract_releases(document: JsonObject) -> Iterator[JsonObject]:
    """Devuelve los compiled releases contenidos en un documento OCDS.

    Acepta un release directo, un record con ``compiledRelease`` o un paquete
    con ``records`` o ``releases``. Un record sin ``compiledRelease`` no se
    usa: sus releases son versiones parciales del mismo proceso.
    """
    if not isinstance(document, Mapping):
        return
    if "compiledRelease" in document:
        if isinstance(document["compiledRelease"], Mapping):
            yield document["compiledRelease"]
    elif isinstance(document.get("records"), list):
        for record in document["records"]:
            yield from extract_releases(record)
    elif isinstance(document.get("releases"), list):
        if _is_release_package(document):
            yield from (release for release in document["releases"] if isinstance(release, Mapping))
    elif "ocid" in document:
        yield document


def translate_release(release: JsonObject) -> ContractingProcess:
    """Convierte un compiled release OCDS en un ``ContractingProcess``."""
    if not isinstance(release, Mapping):
        raise InvalidReleaseError("El release no es un objeto JSON.")
    ocid = _text(release.get("ocid"))
    if not ocid:
        raise InvalidReleaseError("El release no tiene OCID.")

    tender_data = _object(release.get("tender"))
    return ContractingProcess(
        ocid=ocid,
        year=_process_year(release, tender_data),
        buyer=_organization(release.get("buyer")),
        tender=_tender(tender_data),
        awards=tuple(_award(a) for a in _objects(release.get("awards"))),
        contracts=tuple(_contract(c) for c in _objects(release.get("contracts"))),
        parties=tuple(_party(p) for p in _objects(release.get("parties"))),
    )


def _is_release_package(document: JsonObject) -> bool:
    """Un paquete de releases no tiene OCID propio; un record sí."""
    return "ocid" not in document


# --- Entidades -------------------------------------------------------------------


def _tender(data: JsonObject) -> Tender:
    return Tender(
        id=_text(data.get("id")),
        title=_text(data.get("title")),
        status=_text(data.get("status")),
        procurement_method=_text(data.get("procurementMethod")),
        procurement_method_details=_text(data.get("procurementMethodDetails")),
        main_category=_text(data.get("mainProcurementCategory")),
        value=_money(data.get("value")),
        published_at=_tender_publication_date(data),
        number_of_tenderers=_number_of_tenderers(data),
    )


def _award(data: JsonObject) -> Award:
    return Award(
        id=_text(data.get("id")),
        status=_text(data.get("status")),
        awarded_at=_text(data.get("date")),
        value=_money(data.get("value")),
        suppliers=tuple(_organization(s) for s in _objects(data.get("suppliers"))),
    )


def _contract(data: JsonObject) -> Contract:
    return Contract(
        id=_text(data.get("id")),
        award_id=_text(data.get("awardID")),
        status=_text(data.get("status")),
        signed_at=_text(data.get("dateSigned")),
        value=_money(data.get("value")),
    )


def _party(data: JsonObject) -> Party:
    roles = data.get("roles") if isinstance(data.get("roles"), list) else []
    return Party(
        organization=_organization(data),
        roles=tuple(str(role) for role in roles),
        region=_text(_object(data.get("address")).get("region")),
    )


def _organization(data: Any) -> Organization:
    data = _object(data)
    return Organization(id=_text(data.get("id")), name=_text(data.get("name")))


def _money(data: Any) -> Money:
    data = _object(data)
    return Money(amount=_number(data.get("amount")), currency=_text(data.get("currency")))


# --- Reglas de interpretación ----------------------------------------------------


def _tender_publication_date(tender: JsonObject) -> Optional[str]:
    """Fecha de publicación; si falta, el inicio del periodo de la convocatoria."""
    return _text(tender.get("datePublished")) or _text(_object(tender.get("tenderPeriod")).get("startDate"))


def _number_of_tenderers(tender: JsonObject) -> Optional[int]:
    """Usa el dato declarado; si falta, cuenta los postores listados."""
    declared = _integer(tender.get("numberOfTenderers"))
    if declared is not None:
        return declared
    listed = _objects(tender.get("tenderers"))
    return len(listed) or None


def _process_year(release: JsonObject, tender: JsonObject) -> int:
    """Año del proceso: el de la convocatoria o, si no hay, el del release."""
    for date in (_tender_publication_date(tender), _text(release.get("date"))):
        year = _year_of(date)
        if year is not None:
            return year
    return UNKNOWN_YEAR


# --- Conversión segura de valores JSON -------------------------------------------


def _object(value: Any) -> JsonObject:
    return value if isinstance(value, Mapping) else {}


def _objects(value: Any) -> Tuple[JsonObject, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item for item in value if isinstance(item, Mapping))


def _text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _number(value: Any) -> Optional[float]:
    """Número finito o ``None``. Descarta "NaN" e "Infinity", que float() sí acepta."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _integer(value: Any) -> Optional[int]:
    number = _number(value)
    return int(number) if number is not None else None


def _year_of(date: Optional[str]) -> Optional[int]:
    if date and len(date) >= 4 and date[:4].isdigit():
        return int(date[:4])
    return None

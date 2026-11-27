"""Modelo de dominio de una contratación pública.

Un ``ContractingProcess`` es la raíz del agregado: agrupa todo lo que ocurre bajo
un mismo OCID (la convocatoria, sus adjudicaciones, contratos y participantes).
El dominio no conoce el formato OCDS, ni Parquet, ni AWS.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet, Optional, Tuple

UNKNOWN_YEAR = 0


@dataclass(frozen=True)
class Money:
    """Monto con su moneda. Cualquiera de los dos puede faltar en la fuente."""

    amount: Optional[float]
    currency: Optional[str]

    @classmethod
    def unknown(cls) -> "Money":
        return cls(amount=None, currency=None)


@dataclass(frozen=True)
class Organization:
    """Entidad compradora o proveedor, identificado normalmente por su RUC."""

    id: Optional[str]
    name: Optional[str]


@dataclass(frozen=True)
class Tender:
    """Convocatoria del proceso de contratación."""

    id: Optional[str]
    title: Optional[str]
    status: Optional[str]
    procurement_method: Optional[str]
    procurement_method_details: Optional[str]
    main_category: Optional[str]
    value: Money
    published_at: Optional[str]
    number_of_tenderers: Optional[int]


@dataclass(frozen=True)
class Award:
    """Adjudicación (buena pro) otorgada a uno o más proveedores."""

    id: Optional[str]
    status: Optional[str]
    awarded_at: Optional[str]
    value: Money
    suppliers: Tuple[Organization, ...] = ()


@dataclass(frozen=True)
class Contract:
    """Contrato firmado a partir de una adjudicación."""

    id: Optional[str]
    award_id: Optional[str]
    status: Optional[str]
    signed_at: Optional[str]
    value: Money


@dataclass(frozen=True)
class Party:
    """Participante del proceso y los roles que cumple en él."""

    organization: Organization
    roles: Tuple[str, ...]
    region: Optional[str]


@dataclass(frozen=True)
class ContractingProcess:
    """Raíz del agregado: un proceso de contratación identificado por su OCID."""

    ocid: str
    year: int
    buyer: Organization
    tender: Tender
    awards: Tuple[Award, ...] = ()
    contracts: Tuple[Contract, ...] = ()
    parties: Tuple[Party, ...] = ()

    def __post_init__(self) -> None:
        if not self.ocid:
            raise ValueError("Un proceso de contratación requiere un OCID.")

    def contracted_award_ids(self) -> FrozenSet[str]:
        """IDs de las adjudicaciones que ya tienen al menos un contrato."""
        return frozenset(c.award_id for c in self.contracts if c.award_id)

    def awards_without_contract(self) -> Tuple[Award, ...]:
        """Adjudicaciones que todavía no se convierten en contrato.

        Es la señal de negocio clave: un proveedor con buena pro y sin contrato
        firmado suele necesitar capital de trabajo.
        """
        contracted = self.contracted_award_ids()
        return tuple(award for award in self.awards if award.id not in contracted)

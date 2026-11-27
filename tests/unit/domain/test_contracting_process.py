import pytest

from ocds_pipeline.domain import Award, Contract, ContractingProcess, Money, Organization


def test_process_requires_an_ocid(make_process):
    with pytest.raises(ValueError, match="OCID"):
        make_process(ocid="")


def test_award_with_signed_contract_is_not_pending(make_process):
    process = make_process()

    assert process.awards_without_contract() == ()


def test_award_without_contract_is_pending(make_process):
    pending = Award("A2", "active", "2025-02-10", Money(500.0, "PEN"), (Organization("S2", "OTRO"),))
    process = make_process(awards=make_process().awards + (pending,))

    assert process.awards_without_contract() == (pending,)


def test_contract_without_award_reference_is_ignored(make_process):
    orphan_contract = Contract("C9", None, "active", "2025-03-01", Money.unknown())
    process = make_process(contracts=(orphan_contract,))

    assert process.contracted_award_ids() == frozenset()
    assert [a.id for a in process.awards_without_contract()] == ["A1"]


def test_process_is_immutable(make_process):
    process = make_process()

    with pytest.raises(AttributeError):
        process.ocid = "otro"  # type: ignore[misc]


def test_unknown_money_has_no_amount_nor_currency():
    assert Money.unknown() == Money(amount=None, currency=None)


def test_process_without_awards_has_nothing_pending(make_process):
    process: ContractingProcess = make_process(awards=(), contracts=())

    assert process.awards_without_contract() == ()

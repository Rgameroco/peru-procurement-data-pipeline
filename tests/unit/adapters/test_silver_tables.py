from ocds_pipeline.adapters.silver.silver_tables import (
    SILVER_SCHEMAS,
    SILVER_TABLES,
    as_ordered_values,
    to_silver_rows,
)
from ocds_pipeline.domain import Award, Money, Organization


def test_produces_one_row_per_entity(make_process):
    rows = to_silver_rows(make_process())

    assert {table: len(r) for table, r in rows.items()} == {
        "tenders": 1,
        "awards": 1,
        "award_suppliers": 1,
        "contracts": 1,
        "parties": 1,
    }


def test_every_row_has_exactly_the_schema_columns(make_process):
    rows = to_silver_rows(make_process())

    for table in SILVER_TABLES:
        expected_columns = [column for column, _ in SILVER_SCHEMAS[table]]
        for row in rows[table]:
            assert list(row) == expected_columns


def test_consortium_award_creates_one_row_per_supplier(make_process):
    consortium = Award(
        "A1", "active", "2025-02-01", Money(900.0, "PEN"),
        (Organization("S1", "UNO"), Organization("S2", "DOS")),
    )

    rows = to_silver_rows(make_process(awards=(consortium,)))

    assert [r["supplier_id"] for r in rows["award_suppliers"]] == ["S1", "S2"]


def test_every_row_carries_the_process_year_for_partitioning(make_process):
    rows = to_silver_rows(make_process(year=2019))

    assert {row["year"] for table_rows in rows.values() for row in table_rows} == {2019}


def test_tender_row_includes_buyer(make_process):
    tender_row = to_silver_rows(make_process())["tenders"][0]

    assert (tender_row["buyer_id"], tender_row["buyer_name"]) == ("BUYER-1", "ENTIDAD")


def test_party_roles_are_joined_as_text(make_process):
    assert to_silver_rows(make_process())["parties"][0]["roles"] == "supplier"


def test_ordered_values_follow_schema_order(make_process):
    award_row = to_silver_rows(make_process())["awards"][0]

    assert as_ordered_values("awards", award_row) == ("ocds-test-1", "A1", "active", "2025-02-01", 900.0, "PEN", 2025)

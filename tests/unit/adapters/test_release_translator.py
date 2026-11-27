import pytest

from ocds_pipeline.adapters.ocds.release_translator import (
    InvalidReleaseError,
    extract_releases,
    translate_release,
)
from ocds_pipeline.domain import UNKNOWN_YEAR, Money, Organization


class TestTranslateRelease:
    def test_maps_identity_buyer_and_year(self, ocds_release):
        process = translate_release(ocds_release)

        assert process.ocid == "ocds-dgv273-seacev3-1000001"
        assert process.buyer == Organization("PE-RUC-20131370998", "MUNICIPALIDAD PROVINCIAL DE AREQUIPA")
        assert process.year == 2025

    def test_converts_tender_amount_from_text_to_number(self, ocds_release):
        tender = translate_release(ocds_release).tender

        assert tender.value == Money(150000.50, "PEN")
        assert tender.procurement_method_details == "Licitación Pública"

    def test_counts_listed_tenderers_when_total_is_not_declared(self, ocds_release):
        assert translate_release(ocds_release).tender.number_of_tenderers == 2

    def test_prefers_declared_number_of_tenderers(self, ocds_release):
        ocds_release["tender"]["numberOfTenderers"] = 7

        assert translate_release(ocds_release).tender.number_of_tenderers == 7

    def test_links_award_supplier_and_contract(self, ocds_release):
        process = translate_release(ocds_release)

        assert process.awards[0].suppliers == (Organization("PE-RUC-20600000001", "TECNO SAC"),)
        assert process.contracts[0].award_id == "A1"
        assert process.awards_without_contract() == ()

    def test_keeps_party_roles_and_region(self, ocds_release):
        supplier = translate_release(ocds_release).parties[0]

        assert supplier.roles == ("supplier", "tenderer")
        assert supplier.region == "AREQUIPA"

    def test_uses_tender_period_when_publication_date_is_missing(self, ocds_release):
        del ocds_release["tender"]["datePublished"]
        ocds_release["tender"]["tenderPeriod"] = {"startDate": "2024-12-30T00:00:00-05:00"}

        process = translate_release(ocds_release)

        assert process.tender.published_at == "2024-12-30T00:00:00-05:00"
        assert process.year == 2024

    def test_falls_back_to_release_date_for_year(self, ocds_release):
        del ocds_release["tender"]["datePublished"]

        assert translate_release(ocds_release).year == 2025

    def test_marks_year_as_unknown_without_any_date(self):
        assert translate_release({"ocid": "ocds-x-1"}).year == UNKNOWN_YEAR

    def test_tolerates_missing_sections(self):
        process = translate_release({"ocid": "ocds-x-1"})

        assert process.awards == process.contracts == process.parties == ()
        assert process.tender.value == Money.unknown()

    def test_invalid_amount_becomes_unknown(self, ocds_release):
        ocds_release["tender"]["value"]["amount"] = "N/A"

        assert translate_release(ocds_release).tender.value.amount is None

    def test_ignores_malformed_items_in_lists(self, ocds_release):
        ocds_release["awards"].append("no es un objeto")

        assert len(translate_release(ocds_release).awards) == 1

    @pytest.mark.parametrize("ocid", [None, "", "   "])
    def test_rejects_release_without_ocid(self, ocid):
        with pytest.raises(InvalidReleaseError):
            translate_release({"ocid": ocid})

    @pytest.mark.parametrize("release", [None, "texto", 123, ["lista"]])
    def test_rejects_release_that_is_not_an_object(self, release):
        with pytest.raises(InvalidReleaseError):
            translate_release(release)

    @pytest.mark.parametrize("amount", ["NaN", "Infinity", "-inf", float("nan")])
    def test_non_finite_amounts_become_unknown(self, ocds_release, amount):
        ocds_release["tender"]["value"]["amount"] = amount

        assert translate_release(ocds_release).tender.value.amount is None

    def test_non_finite_number_of_tenderers_falls_back_to_listed_count(self, ocds_release):
        ocds_release["tender"]["numberOfTenderers"] = "NaN"

        assert translate_release(ocds_release).tender.number_of_tenderers == 2


class TestExtractReleases:
    def test_plain_release(self, ocds_release):
        assert list(extract_releases(ocds_release)) == [ocds_release]

    def test_record_with_compiled_release(self, ocds_release):
        assert list(extract_releases({"ocid": "r", "compiledRelease": ocds_release})) == [ocds_release]

    def test_record_package(self, ocds_release):
        assert list(extract_releases({"records": [{"compiledRelease": ocds_release}]})) == [ocds_release]

    def test_release_package(self, ocds_release):
        assert list(extract_releases({"releases": [ocds_release, ocds_release]})) == [ocds_release] * 2

    @pytest.mark.parametrize("document", [{"foo": "bar"}, [], "texto", None])
    def test_unknown_documents_yield_nothing(self, document):
        assert list(extract_releases(document)) == []

    @pytest.mark.parametrize("compiled", [None, "texto", []])
    def test_record_with_invalid_compiled_release_yields_nothing(self, compiled):
        assert list(extract_releases({"ocid": "r", "compiledRelease": compiled})) == []

    def test_record_without_compiled_release_is_not_read_as_a_release(self, ocds_release):
        record = {"ocid": ocds_release["ocid"], "releases": [ocds_release]}

        assert list(extract_releases(record)) == []

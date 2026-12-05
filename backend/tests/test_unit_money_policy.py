"""Unit tests: money parsing and evidence confidence policy v1 (pure functions)."""

import pytest

from app.core.money import AmountParseError, format_tnd, parse_amount_text, parse_document_amount, parse_millimes_field
from app.services.evidence.policy import (
    EvidenceFacts,
    assess_evidence,
    count_weighted_confidence,
    verified_coverage,
    weighted_confidence,
)


# ------------------------------------------------------------------ money
@pytest.mark.parametrize("text,expected", [
    ("1 250,500 DT", 1_250_500),
    ("1250,500", 1_250_500),
    ("1.250,500 TND", 1_250_500),
    ("1,250.500", 1_250_500),
    ("125,5 DT", 125_500),
    ("45 DT", 45_000),
    ("12.25", 12_250),
    ("950 millimes", 950),
])
def test_parse_amount_text_local_formats(text, expected):
    assert parse_amount_text(text) == expected


@pytest.mark.parametrize("text,code", [
    ("250,000", "ambiguous"),  # thousands or millimes? review required
    ("1,250", "ambiguous"),
    ("100 EUR", "unsupported_currency"),
    ("-5 DT", "invalid"),
    ("abc", "invalid"),
    ("1,2345", "invalid"),
    ("", "missing"),
])
def test_parse_amount_text_rejects_ambiguous_or_invalid(text, code):
    with pytest.raises(AmountParseError) as exc:
        parse_amount_text(text)
    assert exc.value.code == code


def test_document_amount_tnd_convention_is_explicit_and_reviewed():
    value, note = parse_document_amount("250,000", tnd_document=True)
    assert value == 250_000 and note and "review" in note
    with pytest.raises(AmountParseError):
        parse_document_amount("250,000", tnd_document=False)


def test_millimes_field_is_integer_only():
    assert parse_millimes_field("92000") == 92000
    for bad in ("92.5", "1e3", "-1", True, 1.5):
        with pytest.raises(AmountParseError):
            parse_millimes_field(bad)


def test_format_tnd():
    assert format_tnd(1_250_500) == "1 250,500 TND"


# ------------------------------------------------------------------ evidence policy
def test_readme_weighted_confidence_example_is_89_5_and_verified_coverage_60():
    items = [(1_000_000, 100), (2_000_000, 95), (1_500_000, 90), (500_000, 45)]
    assert weighted_confidence(items) == 89.5
    verified = [(1_000_000, True), (2_000_000, True), (1_500_000, False), (500_000, False)]
    assert verified_coverage(verified) == 60.0


def test_zero_denominator_returns_null():
    assert weighted_confidence([]) is None
    assert verified_coverage([(0, True)]) is None
    assert count_weighted_confidence([]) is None


def test_tier_values_match_policy_v1():
    tiers = {
        "app_settled": assess_evidence(EvidenceFacts("app_settled", trusted_server_event=True)),
        "partner_api": assess_evidence(EvidenceFacts("partner_api")),
        "uploaded_partner_export": assess_evidence(EvidenceFacts("uploaded_partner_export")),
        "manual_entry": assess_evidence(EvidenceFacts("manual_entry")),
    }
    assert {k: v.adjusted_confidence for k, v in tiers.items()} == {
        "app_settled": 100, "partner_api": 95, "uploaded_partner_export": 75, "manual_entry": 30}
    assert tiers["app_settled"].independently_verified and tiers["partner_api"].independently_verified
    assert not tiers["uploaded_partner_export"].independently_verified


def test_app_settled_tier_requires_trusted_server_event():
    with pytest.raises(ValueError):
        assess_evidence(EvidenceFacts("app_settled", trusted_server_event=False))


def _doc(**kw):
    base = dict(source_kind="document", document_type="invoice", stamp_visible=True, issuer_registry_match=True,
                issuer_identifiable=True, structure_checks_passed=True, merchant_reviewed=True)
    base.update(kw)
    return assess_evidence(EvidenceFacts(**base))


def test_stamped_document_needs_all_checks_for_90():
    assert _doc().adjusted_confidence == 90
    # A visible stamp alone does not earn 90.
    for missing in ({"issuer_registry_match": False}, {"structure_checks_passed": False},
                    {"merchant_reviewed": False}, {"has_unresolved_flags": True}, {"stamp_visible": False}):
        a = _doc(**missing)
        assert a.tier_code == "ORDINARY_DOCUMENT" and a.adjusted_confidence == 70, missing
        assert not a.independently_verified


def test_handwritten_ledger_45_and_unreviewed_excluded():
    assert assess_evidence(EvidenceFacts("ledger_document", document_type="ledger",
                                         merchant_reviewed=True)).adjusted_confidence == 45
    assert assess_evidence(EvidenceFacts("ledger_document", document_type="ledger")).adjusted_confidence is None


def test_penalties_applied_once_with_reasons_and_floor():
    a = assess_evidence(EvidenceFacts("uploaded_partner_export", missing_noncritical=["due_date", "due_date", "ref"],
                                      classification_uncertain=True))
    assert a.adjusted_confidence == 75 - 10 - 15
    assert [p["code"] for p in a.penalties] == ["missing_noncritical_field", "unclear_classification"]
    low = assess_evidence(EvidenceFacts("manual_entry", missing_noncritical=["x"], classification_uncertain=True,
                                        open_low_severity_flags=["A"]))
    assert low.adjusted_confidence == 0  # floor at 0 (30 - 35)


def test_corrected_amount_downgrades_to_self_reported():
    a = _doc(amount_corrected_unverified=True)
    assert a.tier_code == "MANUAL_SELF_REPORTED" and a.adjusted_confidence == 30


def test_critical_missing_excluded_not_imputed():
    a = assess_evidence(EvidenceFacts("uploaded_partner_export", critical_missing=["amount"]))
    assert a.tier_code == "EXCLUDED" and a.adjusted_confidence is None


def test_native_provenance_stays_100_despite_penalty_inputs():
    a = assess_evidence(EvidenceFacts("app_settled", trusted_server_event=True, classification_uncertain=True))
    assert a.adjusted_confidence == 100

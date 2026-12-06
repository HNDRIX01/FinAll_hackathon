"""Evidence confidence policy v1 (README section 7). Pure, deterministic functions.

Confidence values are transparent heuristic source-quality values configured for the
demo. They are NOT measured accuracy, probability of truth, fraud probability or
repayment probability. Extraction quality is reported separately and never upgrades
source trust. No LLM output can raise confidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field

POLICY_VERSION = "evidence-confidence-policy-v1"

TIERS: dict[str, dict] = {
    "APP_SETTLED": {"base": 100, "label": "Trusted native settled event (SIMULATED app service)"},
    "PARTNER_AUTHENTICATED": {"base": 95, "label": "Partner transaction via connector (SIMULATED verification)"},
    "STAMPED_CHECKED_REVIEWED": {"base": 90, "label": "Stamped document, issuer/structure checks passed, reviewed"},
    "UPLOADED_PARTNER_EXPORT": {"base": 75, "label": "Uploaded partner export, not independently authenticated"},
    "ORDINARY_DOCUMENT": {"base": 70, "label": "Invoice/receipt with identifiable issuer, limited verification"},
    "HANDWRITTEN_LEDGER_REVIEWED": {"base": 45, "label": "Handwritten ledger reviewed by user"},
    "MANUAL_SELF_REPORTED": {"base": 30, "label": "Manual self-reported entry"},
    "VOICE_SELF_REPORTED": {"base": 30, "label": "Voice declaration confirmed by the user (self-reported)"},
    "EXCLUDED": {"base": None, "label": "Unknown, unreadable or unresolved: excluded pending review"},
}

PENALTIES: dict[str, int] = {
    "missing_noncritical_field": 10,
    "unclear_classification": 15,
    "open_low_severity_flag": 10,
}

# Source kinds that count as independently verified records for verified coverage.
VERIFIED_SOURCE_KINDS = {"app_settled": "trusted_app_settlement_record (SIMULATED)",
                         "partner_api": "simulated_partner_connector (mock, not a live verification)"}


@dataclass
class EvidenceFacts:
    """Facts established by deterministic checks (never by the LLM)."""

    source_kind: str  # app_settled, partner_api, uploaded_partner_export, document, ledger_document, manual_entry
    trusted_server_event: bool = False  # only the native settlement service may set this
    document_type: str | None = None
    stamp_visible: bool | None = None
    issuer_registry_match: bool = False
    issuer_identifiable: bool = False
    structure_checks_passed: bool = False
    merchant_reviewed: bool = False
    has_unresolved_flags: bool = False
    critical_missing: list[str] = field(default_factory=list)  # e.g. amount, date
    missing_noncritical: list[str] = field(default_factory=list)
    classification_uncertain: bool = False
    amount_corrected_unverified: bool = False
    open_low_severity_flags: list[str] = field(default_factory=list)
    self_reported_base: int | None = None  # configured voice confidence; can only lower the tier base (D42)


@dataclass
class EvidenceAssessment:
    tier_code: str
    source_kind: str
    base_confidence: int | None
    adjusted_confidence: int | None
    penalties: list[dict]
    reasons: list[str]
    independently_verified: bool
    verification_method: str
    policy_version: str = POLICY_VERSION


def _document_tier(f: EvidenceFacts, reasons: list[str]) -> str:
    if f.document_type == "ledger":
        if not f.merchant_reviewed:
            reasons.append("Handwritten ledger not yet reviewed by the merchant")
            return "EXCLUDED"
        reasons.append("Handwritten ledger: self-reported values reviewed by the merchant")
        return "HANDWRITTEN_LEDGER_REVIEWED"
    checks = {
        "stamp or signature visible": bool(f.stamp_visible),
        "issuer matches synthetic issuer registry": f.issuer_registry_match,
        "structure checks passed (line sum, dates, reference)": f.structure_checks_passed,
        "merchant reviewed extracted values": f.merchant_reviewed,
        "no unresolved review flags": not f.has_unresolved_flags,
    }
    if all(checks.values()):
        reasons.append("All documented checks passed: " + ", ".join(checks))
        reasons.append("Registry match is an issuer check, not cryptographic authentication")
        return "STAMPED_CHECKED_REVIEWED"
    failed = [k for k, v in checks.items() if not v]
    if f.stamp_visible and failed:
        reasons.append("A visible stamp alone does not earn the stamped tier; failed: " + ", ".join(failed))
    if f.issuer_identifiable or f.issuer_registry_match:
        reasons.append("Ordinary document with identifiable issuer and limited verification")
        return "ORDINARY_DOCUMENT"
    reasons.append("Issuer not identifiable: treated as ordinary document with missing issuer")
    f.missing_noncritical.append("issuer")
    return "ORDINARY_DOCUMENT"


def assess_evidence(f: EvidenceFacts) -> EvidenceAssessment:
    reasons: list[str] = []
    penalties: list[dict] = []

    if f.critical_missing:
        reasons.append("Key field(s) missing: " + ", ".join(f.critical_missing)
                       + "; review required instead of imputing")
        return EvidenceAssessment("EXCLUDED", f.source_kind, None, None, [], reasons, False, "none")

    if f.source_kind == "app_settled":
        if not f.trusted_server_event:
            raise ValueError("APP_SETTLED tier requires a trusted server-side settlement event")
        tier = "APP_SETTLED"
        reasons.append("Server-recorded settled event (SIMULATED app). Proves the settlement record, "
                       "not business purpose or repayment capacity")
    elif f.source_kind == "partner_api":
        tier = "PARTNER_AUTHENTICATED"
        reasons.append("Retrieved through consented partner connector (SIMULATED mock partner)")
    elif f.source_kind == "uploaded_partner_export":
        tier = "UPLOADED_PARTNER_EXPORT"
        reasons.append("Merchant-uploaded partner export with plausible records; not authenticated")
    elif f.source_kind in ("document", "ledger_document"):
        tier = _document_tier(f, reasons)
    elif f.source_kind == "manual_entry":
        tier = "MANUAL_SELF_REPORTED"
        reasons.append("Self-reported manual entry; no independent proof")
    elif f.source_kind == "voice_entry":
        tier = "VOICE_SELF_REPORTED"
        reasons.append("Voice declaration confirmed by the user; speech recognition and confirmation are not "
                       "independent proof")
    else:
        tier = "EXCLUDED"
        reasons.append(f"Unknown source kind {f.source_kind!r}")

    if tier == "EXCLUDED":
        return EvidenceAssessment(tier, f.source_kind, None, None, [], reasons, False, "none")

    if f.amount_corrected_unverified and tier not in ("APP_SETTLED", "MANUAL_SELF_REPORTED", "VOICE_SELF_REPORTED"):
        reasons.append(f"Amount/date corrected by user and not verified against the original: "
                       f"downgraded from {tier} to MANUAL_SELF_REPORTED")
        tier = "MANUAL_SELF_REPORTED"

    base = TIERS[tier]["base"]
    if tier == "VOICE_SELF_REPORTED" and f.self_reported_base is not None:
        base = max(0, min(base, int(f.self_reported_base)))
    if tier != "APP_SETTLED":  # native provenance stays 100 when valid
        applied: set[str] = set()
        if f.missing_noncritical:
            applied.add("missing_noncritical_field")
            penalties.append({"code": "missing_noncritical_field", "points": PENALTIES["missing_noncritical_field"],
                              "reason": "Missing noncritical field(s): " + ", ".join(sorted(set(f.missing_noncritical)))})
        if f.classification_uncertain:
            penalties.append({"code": "unclear_classification", "points": PENALTIES["unclear_classification"],
                              "reason": "Economic classification unclear"})
        if f.open_low_severity_flags:
            penalties.append({"code": "open_low_severity_flag", "points": PENALTIES["open_low_severity_flag"],
                              "reason": "Unresolved low-severity flag(s): " + ", ".join(sorted(set(f.open_low_severity_flags)))})
    adjusted = max(0, base - sum(p["points"] for p in penalties))
    verified = f.source_kind in VERIFIED_SOURCE_KINDS and tier in ("APP_SETTLED", "PARTNER_AUTHENTICATED")
    method = VERIFIED_SOURCE_KINDS.get(f.source_kind, "none") if verified else "none"
    return EvidenceAssessment(tier, f.source_kind, base, adjusted, penalties, reasons, verified, method)


# ------------------------------------------------------------------ portfolio metrics
def weighted_confidence(items: list[tuple[int, int]]) -> float | None:
    """items: (abs_amount_millimes, confidence). Returns None when denominator is zero."""
    denom = sum(abs(a) for a, _ in items)
    if denom == 0:
        return None
    return round(sum(abs(a) * c for a, c in items) / denom, 2)


def verified_coverage(items: list[tuple[int, bool]]) -> float | None:
    """items: (abs_amount_millimes, independently_verified). Percentage or None."""
    denom = sum(abs(a) for a, _ in items)
    if denom == 0:
        return None
    return round(sum(abs(a) for a, v in items if v) / denom * 100, 2)


def count_weighted_confidence(confidences: list[int]) -> float | None:
    if not confidences:
        return None
    return round(sum(confidences) / len(confidences), 2)

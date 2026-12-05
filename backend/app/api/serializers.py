"""Response serializers. Never expose storage keys, password hashes or other tenants' data."""

from __future__ import annotations

from app.models import (
    AppPayment,
    AssessmentSnapshot,
    CanonicalEvent,
    Consent,
    Evidence,
    ImportBatch,
    ImportRow,
    ReviewFlag,
    ShareGrant,
)
from app.services.evidence.policy import TIERS
from app.services.passports.service import grant_state


def evidence_out(e: Evidence, role: str | None = None) -> dict:
    return {
        "id": e.id, "role": role, "source_kind": e.source_kind, "provider_id": e.provider_id,
        "tier_code": e.tier_code, "tier_label": TIERS.get(e.tier_code, {}).get("label"),
        "base_confidence": e.base_confidence if e.tier_code != "EXCLUDED" else None,
        "adjusted_confidence": e.adjusted_confidence, "penalties": e.penalties, "reasons": e.reasons,
        "independently_verified": e.independently_verified, "verification_method": e.verification_method,
        "extraction_quality": e.extraction_quality, "review_status": e.review_status,
        "policy_version": e.policy_version, "simulated": e.simulated, "batch_id": e.batch_id,
        "document_id": e.document_id, "created_at": e.created_at.isoformat(),
    }


def event_out(e: CanonicalEvent, best: tuple | None = None) -> dict:
    return {
        "id": e.id, "kind": e.kind, "category": e.category, "flow": e.flow, "amount_millimes": e.amount_millimes,
        "currency": e.currency, "event_date": e.event_date.isoformat(), "status": e.status,
        "external_namespace": e.external_namespace, "external_ref": e.external_ref,
        "settlement_ref": e.settlement_ref, "obligation_id": e.obligation_id,
        "reverses_event_id": e.reverses_event_id, "canonical_state": e.canonical_state,
        "classification_status": e.classification_status, "confidence": e.confidence,
        "independently_verified": e.independently_verified, "simulated": e.simulated,
        "description": e.description, "best_source_kind": best[0] if best else None,
        "best_tier": best[1] if best else None,
    }


def batch_out(b: ImportBatch, rows: list[ImportRow] | None = None, total_rows: int | None = None) -> dict:
    out = {
        "id": b.id, "source_kind": b.source_kind, "provider_id": b.provider_id, "status": b.status,
        "document_id": b.document_id, "consent_id": b.consent_id,
        "period_from": b.period_from.isoformat() if b.period_from else None,
        "period_to": b.period_to.isoformat() if b.period_to else None,
        "content_sha256": b.content_hash, "extraction_provider": b.extraction_provider,
        "header": b.header, "summary": b.summary, "simulated": b.simulated,
        "duplicate_of_batch_id": b.duplicate_of_batch_id, "created_at": b.created_at.isoformat(),
        "confirmed_at": b.confirmed_at.isoformat() if b.confirmed_at else None,
    }
    if rows is not None:
        out["rows"] = [row_out(r) for r in rows]
        out["rows_total"] = total_rows
    return out


def row_out(r: ImportRow) -> dict:
    return {"id": r.id, "row_index": r.row_index, "record_type": r.record_type, "raw": r.raw,
            "normalized": r.normalized, "errors": r.errors, "warnings": r.warnings, "status": r.status,
            "corrected_fields": r.corrected_fields}


def flag_out(f: ReviewFlag) -> dict:
    return {"id": f.id, "merchant_id": f.merchant_id, "rule_code": f.rule_code, "severity": f.severity,
            "status": f.status, "explanation": f.explanation, "details": f.details, "event_ids": f.event_ids,
            "evidence_ids": f.evidence_ids, "batch_id": f.batch_id, "resolution": f.resolution,
            "resolution_reason": f.resolution_reason, "resolved_by_user_id": f.resolved_by_user_id,
            "resolved_at": f.resolved_at.isoformat() if f.resolved_at else None,
            "created_at": f.created_at.isoformat()}


def consent_out(c: Consent) -> dict:
    from app.core.time import utcnow

    state = "revoked" if c.revoked_at else ("expired" if c.expires_at <= utcnow() else "active")
    return {"id": c.id, "partner_id": c.partner_id, "scope": c.scope, "purpose": c.purpose,
            "date_from": c.date_from.isoformat(), "date_to": c.date_to.isoformat(),
            "created_at": c.created_at.isoformat(), "expires_at": c.expires_at.isoformat(),
            "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None, "state": state}


def payment_out(p: AppPayment) -> dict:
    return {"id": p.id, "provider_event_id": p.provider_event_id, "kind": p.kind, "direction": p.direction,
            "amount_millimes": p.amount_millimes, "counterparty_label": p.counterparty_label, "status": p.status,
            "original_payment_id": p.original_payment_id, "value_date": p.value_date.isoformat(),
            "event_id": p.event_id, "simulated": True,
            "label": "SIMULATED in-app payment (synthetic funds, no real money movement)"}


def snapshot_summary(s: AssessmentSnapshot) -> dict:
    return {"id": s.id, "version": s.version, "period_from": s.period_from.isoformat(),
            "period_to": s.period_to.isoformat(), "policy_version": s.policy_version,
            "score_status": s.score_status, "score": s.score, "payload_sha256": s.payload_sha256,
            "generated_at": s.generated_at.isoformat()}


def grant_out(g: ShareGrant, institution_name: str | None = None) -> dict:
    return {"id": g.id, "institution_id": g.institution_id, "institution_name": institution_name,
            "snapshot_id": g.snapshot_id, "scope": g.scope, "purpose": g.purpose,
            "expires_at": g.expires_at.isoformat(), "revoked_at": g.revoked_at.isoformat() if g.revoked_at else None,
            "created_at": g.created_at.isoformat(), "state": grant_state(g)}

"""Normalization -> reconciliation -> canonical history.

Every source (native app, partner connector, uploaded export, extracted document,
ledger, manual entry) posts through `Poster`, so all of them share the same dedup,
conflict and confidence logic.

Rules implemented here:
* An event is identified by (merchant, external_namespace, external_ref, kind).
* Re-importing the same source record is idempotent (no new evidence, no inflation).
* A different source with identical values is linked as corroborating evidence;
  event confidence = max of accepted linked evidence (never averaged or summed).
* Conflicting amounts/dates are never silently resolved: the conflicting evidence and
  the event are quarantined and a CONFLICTING_AMOUNTS review flag is opened.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.models import (
    CanonicalEvent,
    EventEvidence,
    Evidence,
    Obligation,
    PaymentAllocation,
)
from app.services.evidence.flags import raise_flag
from app.services.evidence.policy import EvidenceAssessment

ALLOWED_STATUS_TRANSITIONS = {
    ("in_transit", "delivered"),
    ("in_transit", "returned"),
    ("pending", "settled"),
    ("pending", "failed"),
    ("initiated", "pending"),
    ("initiated", "settled"),
    ("initiated", "failed"),
}


@dataclass
class EventSpec:
    kind: str
    category: str
    flow: str
    amount_millimes: int
    event_date: date
    status: str
    namespace: str
    ref: str
    settlement_ref: str | None = None
    description: str = ""
    simulated: bool = False
    classification_status: str = "confirmed"
    reverses_event_id: int | None = None


@dataclass
class SourceInfo:
    source_kind: str  # evidence source kind
    assessment: EvidenceAssessment
    provider_id: str | None = None
    batch_id: int | None = None
    document_id: int | None = None
    row_id: int | None = None
    app_payment_id: int | None = None
    simulated: bool = False
    extraction_quality: dict | None = None
    review_status: str = "accepted"  # accepted | pending_review | quarantined


@dataclass
class PostStats:
    created: int = 0
    already_present: int = 0
    corroborated: int = 0
    status_updated: int = 0
    conflicts: int = 0
    excluded: int = 0
    flags: list[int] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items()}


def _same_source(ev: Evidence, src: SourceInfo) -> bool:
    if ev.source_kind != src.source_kind:
        return False
    if src.source_kind in ("partner_api", "uploaded_partner_export"):
        return ev.provider_id == src.provider_id
    if src.source_kind in ("document", "ledger_document"):
        return ev.document_id == src.document_id
    if src.source_kind == "app_settled":
        return ev.app_payment_id == src.app_payment_id
    return ev.row_id == src.row_id and ev.batch_id == src.batch_id


class Poster:
    def __init__(self, db: Session, merchant_id: int, actor_user_id: int | None):
        self.db = db
        self.merchant_id = merchant_id
        self.actor_user_id = actor_user_id
        self.stats = PostStats()

    # ------------------------------------------------------------------ evidence
    def _make_evidence(self, src: SourceInfo, review_status: str | None = None) -> Evidence:
        a = src.assessment
        ev = Evidence(
            merchant_id=self.merchant_id,
            batch_id=src.batch_id,
            document_id=src.document_id,
            row_id=src.row_id,
            app_payment_id=src.app_payment_id,
            provider_id=src.provider_id,
            source_kind=src.source_kind,
            policy_version=a.policy_version,
            tier_code=a.tier_code,
            base_confidence=a.base_confidence if a.base_confidence is not None else 0,
            adjusted_confidence=a.adjusted_confidence,
            penalties=a.penalties,
            reasons=a.reasons,
            independently_verified=a.independently_verified,
            verification_method=a.verification_method,
            extraction_quality=src.extraction_quality,
            review_status=review_status or src.review_status,
            simulated=src.simulated,
        )
        if a.tier_code == "EXCLUDED" and ev.review_status == "accepted":
            ev.review_status = "pending_review"
        self.db.add(ev)
        self.db.flush()
        return ev

    def linked_evidence(self, event_id: int) -> list[tuple[Evidence, str]]:
        rows = self.db.execute(
            select(Evidence, EventEvidence.role)
            .join(EventEvidence, EventEvidence.evidence_id == Evidence.id)
            .where(EventEvidence.event_id == event_id)
        ).all()
        return [(e, r) for e, r in rows]

    def refresh_event(self, event: CanonicalEvent) -> None:
        refresh_event_confidence(self.db, event)

    # ------------------------------------------------------------------ posting
    def post(self, spec: EventSpec, src: SourceInfo) -> CanonicalEvent | None:
        if spec.amount_millimes < 0:
            raise ValueError("Canonical amounts are nonnegative; use flow to express direction")
        existing = self.db.scalar(
            select(CanonicalEvent).where(
                CanonicalEvent.merchant_id == self.merchant_id,
                CanonicalEvent.external_namespace == spec.namespace,
                CanonicalEvent.external_ref == spec.ref,
                CanonicalEvent.kind == spec.kind,
            )
        )
        if existing is None:
            evidence = self._make_evidence(src)
            state = {"accepted": "accepted", "pending_review": "pending_review"}.get(
                evidence.review_status, "quarantined")
            event = CanonicalEvent(
                merchant_id=self.merchant_id,
                kind=spec.kind,
                category=spec.category,
                flow=spec.flow,
                amount_millimes=spec.amount_millimes,
                currency="TND",
                event_date=spec.event_date,
                status=spec.status,
                external_namespace=spec.namespace,
                external_ref=spec.ref,
                settlement_ref=spec.settlement_ref,
                reverses_event_id=spec.reverses_event_id,
                canonical_state=state,
                classification_status=spec.classification_status,
                simulated=spec.simulated,
                description=spec.description,
            )
            self.db.add(event)
            self.db.flush()
            self.db.add(EventEvidence(event_id=event.id, evidence_id=evidence.id, role="primary"))
            self.db.flush()
            self.refresh_event(event)
            self.stats.created += 1
            return event
        return self._reconcile_existing(existing, spec, src)

    def _reconcile_existing(self, event: CanonicalEvent, spec: EventSpec, src: SourceInfo):
        linked = self.linked_evidence(event.id)
        same_source = any(_same_source(e, src) for e, _ in linked)
        amount_diff = event.amount_millimes != spec.amount_millimes
        date_diff = event.event_date != spec.event_date
        status_diff = event.status != spec.status
        transition_ok = (event.status, spec.status) in ALLOWED_STATUS_TRANSITIONS

        if not amount_diff and not date_diff and not status_diff:
            if same_source:
                self.stats.already_present += 1
                return event
            evidence = self._make_evidence(src)
            self.db.add(EventEvidence(event_id=event.id, evidence_id=evidence.id, role="corroborating"))
            self.db.flush()
            self.refresh_event(event)
            self.stats.corroborated += 1
            return event

        # An allowed status progression (e.g. in_transit -> delivered) may legitimately move
        # the event date (order date -> delivery date); the amount must still agree.
        if not amount_diff and status_diff and transition_ok:
            old = event.status
            event.status = spec.status
            event.event_date = spec.event_date
            if not same_source:
                evidence = self._make_evidence(src)
                self.db.add(EventEvidence(event_id=event.id, evidence_id=evidence.id, role="corroborating"))
            self.db.flush()
            self.refresh_event(event)
            audit(self.db, actor_user_id=self.actor_user_id, action="event.status_updated",
                  entity_type="canonical_event", entity_id=event.id, merchant_id=self.merchant_id,
                  meta={"from": old, "to": spec.status, "source": src.source_kind})
            self.stats.status_updated += 1
            return event

        # Conflict: never silently pick a value.
        evidence = self._make_evidence(src, review_status="quarantined")
        self.db.add(EventEvidence(event_id=event.id, evidence_id=evidence.id, role="conflicting"))
        if amount_diff or date_diff:
            rule = "CONFLICTING_AMOUNTS"
            explanation = (f"{spec.kind} {spec.ref}: sources disagree "
                           f"(amount {event.amount_millimes} vs {spec.amount_millimes} millimes, "
                           f"date {event.event_date} vs {spec.event_date}). Event excluded from "
                           "indicators until an authorized review decides.")
            event.canonical_state = "quarantined"
            severity = "high" if amount_diff else "medium"
        else:
            rule = "IMPOSSIBLE_STATUS_TRANSITION"
            explanation = (f"{spec.kind} {spec.ref}: status change {event.status} -> {spec.status} "
                           "is not an allowed transition; new evidence quarantined for review.")
            severity = "medium"
        primary = next((e for e, r in linked if r == "primary"), None)
        flag = raise_flag(
            self.db, merchant_id=self.merchant_id, rule_code=rule, severity=severity,
            explanation=explanation,
            dedup_key=f"{rule}:{event.id}:{evidence.id}",
            event_ids=[event.id], evidence_ids=[evidence.id] + ([primary.id] if primary else []),
            batch_id=src.batch_id,
            details={
                "side_by_side": {
                    "existing": {"amount_millimes": event.amount_millimes, "event_date": str(event.event_date),
                                 "status": event.status,
                                 "source_kind": primary.source_kind if primary else None,
                                 "confidence": primary.adjusted_confidence if primary else None},
                    "incoming": {"amount_millimes": spec.amount_millimes, "event_date": str(spec.event_date),
                                 "status": spec.status, "source_kind": src.source_kind,
                                 "confidence": src.assessment.adjusted_confidence},
                },
                "namespace": spec.namespace, "reference": spec.ref, "kind": spec.kind,
            },
        )
        self.db.flush()
        sync_obligation_state(self.db, event)
        self.stats.conflicts += 1
        self.stats.flags.append(flag.id)
        return event

    # ------------------------------------------------------------------ obligations
    def post_obligation(self, spec: EventSpec, due_date: date | None, src: SourceInfo) -> Obligation | None:
        event = self.post(spec, src)
        if event is None:
            return None
        ob = self.db.scalar(
            select(Obligation).where(
                Obligation.merchant_id == self.merchant_id,
                Obligation.counterparty_namespace == spec.namespace,
                Obligation.reference == spec.ref,
            )
        )
        if ob is None:
            ob = Obligation(
                merchant_id=self.merchant_id, counterparty_namespace=spec.namespace, reference=spec.ref,
                issued_date=spec.event_date, due_date=due_date, amount_due_millimes=spec.amount_millimes,
                canonical_state=event.canonical_state,
            )
            self.db.add(ob)
            self.db.flush()
            event.obligation_id = ob.id
        elif due_date and ob.due_date and due_date != ob.due_date and event.canonical_state != "quarantined":
            raise_flag(
                self.db, merchant_id=self.merchant_id, rule_code="SUSPICIOUS_REUSED_INVOICE_ID",
                explanation=f"Invoice {spec.ref} appears with different due dates ({ob.due_date} vs {due_date})",
                dedup_key=f"REUSED:{ob.id}:{due_date}", event_ids=[event.id], batch_id=src.batch_id,
                details={"existing_due_date": str(ob.due_date), "incoming_due_date": str(due_date)},
            )
            event.canonical_state = "quarantined"
        sync_obligation_state(self.db, event)
        return ob

    def allocate_payment(self, obligation: Obligation, payment_event: CanonicalEvent, amount: int,
                         paid_date: date, batch_id: int | None = None) -> None:
        exists = self.db.scalar(
            select(PaymentAllocation).where(
                PaymentAllocation.obligation_id == obligation.id,
                PaymentAllocation.payment_event_id == payment_event.id,
            )
        )
        if exists:
            return
        self.db.add(PaymentAllocation(obligation_id=obligation.id, payment_event_id=payment_event.id,
                                      amount_millimes=amount, paid_date=paid_date))
        self.db.flush()
        total = self.db.scalar(
            select(func.coalesce(func.sum(PaymentAllocation.amount_millimes), 0))
            .where(PaymentAllocation.obligation_id == obligation.id)
        )
        if total > obligation.amount_due_millimes:
            raise_flag(
                self.db, merchant_id=self.merchant_id, rule_code="OVER_ALLOCATED_OBLIGATION",
                explanation=(f"Payments allocated to {obligation.reference} ({total} millimes) exceed the "
                             f"amount due ({obligation.amount_due_millimes}). Reliability caps per obligation."),
                dedup_key=f"OVERALLOC:{obligation.id}", event_ids=[payment_event.id], batch_id=batch_id,
                details={"allocated_millimes": total, "amount_due_millimes": obligation.amount_due_millimes},
            )


def refresh_event_confidence(db: Session, event: CanonicalEvent) -> None:
    rows = db.execute(
        select(Evidence, EventEvidence.role)
        .join(EventEvidence, EventEvidence.evidence_id == Evidence.id)
        .where(EventEvidence.event_id == event.id)
    ).all()
    usable = [e for e, role in rows if role in ("primary", "corroborating")
              and e.review_status == "accepted" and e.adjusted_confidence is not None]
    event.confidence = max((e.adjusted_confidence for e in usable), default=None)
    event.independently_verified = any(e.independently_verified for e in usable)


def sync_obligation_state(db: Session, event: CanonicalEvent) -> None:
    if event.kind == "purchase_invoice" and event.obligation_id:
        ob = db.get(Obligation, event.obligation_id)
        if ob:
            ob.canonical_state = event.canonical_state
            ob.amount_due_millimes = event.amount_millimes

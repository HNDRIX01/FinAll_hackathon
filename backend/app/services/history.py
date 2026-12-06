"""Plain money history for the ordinary user (D40).

A read model over the canonical history, the wallet and the savings ledger. It only relabels what
the deterministic engines already decided: amounts, states, verification and payment allocations are
read, never recomputed, and nothing here feeds the score or evidence confidence.

- Courier parcel rows (COD sales, delivery fees, refunds) that belong to a payout are folded into
  that payout, so one economic event is one line. Parcels still waiting for a payout stay visible.
- Invoices are obligations: they are never shown as money out. Their payments are separate lines.
- Canonical events already merge records that several documents support, so nothing is listed twice.
- Verification is described in words from the stored flags; document extraction quality is never
  presented as authenticity."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.models import (
    AppPayment,
    CanonicalEvent,
    Document,
    EventEvidence,
    Evidence,
    ImportRow,
    KnownIssuer,
    Obligation,
    Partner,
    PaymentAllocation,
    ReviewFlag,
    SavingsGoal,
    SavingsMovement,
    WalletAccount,
    WalletTransfer,
)
from app.services.evidence.flags import RULES

CORRECTION_RULE = "MERCHANT_CORRECTION_REQUEST"
FOLDED = {"cod_sale", "delivery_fee", "customer_refund"}
VIEWS = ("all", "in", "out", "documents", "savings")

TITLES = {
    "cash_sale": "Cash sale",
    "app_sale": "Sale paid in Inclusion",
    "cod_settlement": "Courier payout",
    "cod_sale": "Delivery sale",
    "delivery_fee": "Delivery fee",
    "customer_refund": "Refund to a customer",
    "app_refund": "Refund to a customer",
    "transfer_reversal": "Payment returned",
    "supplier_invoice": "Invoice",
    "supplier_payment": "Invoice payment",
    "operating_expense": "Expense",
    "everyday_purchase": "Purchase",
    "utility_bill": "Bill payment",
    "p2p_transfer_in": "Money received",
    "p2p_transfer_out": "Money sent",
    "incentive_reward": "Reward",
    "incentive_reward_recovery": "Reward taken back",
    # Phase 3 voice categories (D43)
    "credit_sale": "Sale on credit",
    "customer_advance": "Customer deposit",
    "financing_proceeds": "Money borrowed",
    "loan_repayment": "Loan repayment",
    "external_savings": "To a savings account",
    "other_inflow": "Money in",
    "other_outflow": "Money out",
}

# source_kind -> (short code, plain label)
SOURCES = {
    "app_settled": ("wallet", "Inclusion payment"),
    "partner_api": ("partner", "Sent by a partner"),
    "uploaded_partner_export": ("export", "Partner export file you uploaded"),
    "document": ("document", "Document you uploaded"),
    "ledger_document": ("notebook", "Notebook page you uploaded"),
    "manual_entry": ("manual", "Added by you"),
    "voice_entry": ("voice", "Your voice recording, confirmed by you"),
}
DOCUMENT_SOURCES = {"document", "ledger_document"}

VERIFICATION = {
    "verified_partner": ("Verified by a partner",
                         "A partner sent this record directly to Inclusion (a simulated partner in this demo)."),
    "verified_app": ("Verified: paid in Inclusion",
                     "This payment happened in the Inclusion wallet, so Inclusion recorded it directly."),
    "recorded": ("Information recorded",
                 "This record counts in your history. It is based on information you provided, such as a "
                 "document you uploaded or an entry you made. A partner has not confirmed it. Reading a "
                 "document does not prove that it is genuine."),
    "awaiting": ("Awaiting verification", "This record is waiting for a check before it fully counts."),
    "needs_info": ("Additional information needed",
                   "Something does not match. Open “Records to check” and tell us which value is right."),
    "not_counted": ("Not counted", "This record was left out after a check. It does not count in your history."),
}


def _clean(text: str | None) -> str | None:
    if not text:
        return None
    t = text.replace("SYNTHETIC seed: ", "").strip()
    return t or None


def _short_name(name: str | None) -> str | None:
    """'Fournisseur X (SIMULATED supplier)' -> 'Fournisseur X'; the shell already labels the demo simulated."""
    if not name:
        return None
    return name.split(" (SIMULATED")[0].split(" (SYNTHETIC")[0].split(" (synthetic")[0].strip() or None


@dataclass
class _Ctx:
    events: dict[int, CanonicalEvent]
    links: dict[int, list[tuple[Evidence, str]]] = field(default_factory=dict)  # event -> [(evidence, role)]
    counterparty: dict[int, str] = field(default_factory=dict)
    flags_by_event: dict[int, list[ReviewFlag]] = field(default_factory=lambda: defaultdict(list))
    paid_by_obligation: dict[int, int] = field(default_factory=dict)
    obligations: dict[int, Obligation] = field(default_factory=dict)
    parcels: dict[str, list[CanonicalEvent]] = field(default_factory=lambda: defaultdict(list))


def _load(db: Session, merchant_id: int, event_ids: list[int] | None = None) -> _Ctx:
    q = select(CanonicalEvent).where(CanonicalEvent.merchant_id == merchant_id)
    events = {e.id: e for e in db.scalars(q).all()}
    ctx = _Ctx(events=events)
    ids = list(events) if event_ids is None else [i for i in event_ids if i in events]

    rows = db.execute(select(EventEvidence.event_id, EventEvidence.role, Evidence)
                      .join(Evidence, Evidence.id == EventEvidence.evidence_id)
                      .where(Evidence.merchant_id == merchant_id)).all()
    for event_id, role, ev in rows:
        ctx.links.setdefault(event_id, []).append((ev, role))

    for f in db.scalars(select(ReviewFlag).where(ReviewFlag.merchant_id == merchant_id,
                                                 ReviewFlag.status == "open")).all():
        for eid in f.event_ids or []:
            ctx.flags_by_event[eid].append(f)
        if f.evidence_ids:
            for eid, links in ctx.links.items():
                if any(ev.id in f.evidence_ids for ev, _ in links) and f not in ctx.flags_by_event[eid]:
                    ctx.flags_by_event[eid].append(f)

    ctx.obligations = {o.id: o for o in db.scalars(select(Obligation).where(Obligation.merchant_id == merchant_id))}
    for ob_id, amount in db.execute(select(PaymentAllocation.obligation_id, PaymentAllocation.amount_millimes)
                                    .where(PaymentAllocation.obligation_id.in_(list(ctx.obligations) or [0]))).all():
        ctx.paid_by_obligation[ob_id] = ctx.paid_by_obligation.get(ob_id, 0) + amount

    for e in events.values():
        if e.category in FOLDED and e.settlement_ref:
            ctx.parcels[e.settlement_ref].append(e)

    # Counterparties: partner and registry names by namespace, then wallet, app and document rows.
    ns_names = {p.id: _short_name(p.display_name) for p in db.scalars(select(Partner)).all()}
    for ki in db.scalars(select(KnownIssuer)).all():
        ns_names[f"issuer:{ki.tax_identifier}"] = _short_name(ki.name)
    row_ids = {ev.row_id for links in ctx.links.values() for ev, _ in links
               if ev.row_id and ev.source_kind in DOCUMENT_SOURCES}
    row_names: dict[int, str] = {}
    if row_ids:
        for r in db.scalars(select(ImportRow).where(ImportRow.id.in_(row_ids))).all():
            name = _short_name((r.normalized or {}).get("issuer_name"))
            if name:
                row_names[r.id] = name
                ns = (r.normalized or {}).get("namespace")
                if ns and ("issuer_name" in (r.corrected_fields or []) or ns not in ns_names):
                    ns_names[ns] = name
    wallet_ids = [i for i in ids if events[i].external_namespace == "wallet"]
    if wallet_ids:
        transfers = db.scalars(select(WalletTransfer).where(
            (WalletTransfer.sender_event_id.in_(wallet_ids)) | (WalletTransfer.recipient_event_id.in_(wallet_ids)))).all()
        acc_ids = {t.sender_account_id for t in transfers} | {t.recipient_account_id for t in transfers}
        accounts = {a.id: a for a in db.scalars(select(WalletAccount).where(WalletAccount.id.in_(acc_ids))).all()}
        for t in transfers:
            if t.sender_event_id:
                ctx.counterparty[t.sender_event_id] = _short_name(accounts[t.recipient_account_id].display_name)
            if t.recipient_event_id:
                ctx.counterparty[t.recipient_event_id] = _short_name(accounts[t.sender_account_id].display_name)
    app_ids = {ev.app_payment_id for links in ctx.links.values() for ev, _ in links if ev.app_payment_id}
    app_labels = {p.id: p.counterparty_label for p in db.scalars(select(AppPayment).where(AppPayment.id.in_(app_ids)))
                  } if app_ids else {}
    for i in ids:
        if i in ctx.counterparty:
            continue
        e = events[i]
        name = None
        for ev, _ in ctx.links.get(i, []):
            if ev.app_payment_id and app_labels.get(ev.app_payment_id):
                name = _short_name(app_labels[ev.app_payment_id])
            elif ev.row_id and ev.row_id in row_names:
                name = row_names[ev.row_id]
            if name:
                break
        name = name or ns_names.get(e.external_namespace)
        if name:
            ctx.counterparty[i] = name
    return ctx


def _best_source(ctx: _Ctx, event_id: int) -> str | None:
    links = ctx.links.get(event_id, [])
    if not links:
        return None
    primary = [ev for ev, role in links if role == "primary"] or [ev for ev, _ in links]
    best = max(primary, key=lambda ev: ev.adjusted_confidence or 0)
    return best.source_kind


def _verification(ctx: _Ctx, e: CanonicalEvent) -> str:
    flags = ctx.flags_by_event.get(e.id, [])
    if e.canonical_state == "rejected":
        return "not_counted"
    if e.canonical_state == "quarantined" or any(f.rule_code != CORRECTION_RULE for f in flags):
        return "needs_info"
    if e.canonical_state == "pending_review" or e.status == "pending" or flags:
        return "awaiting"
    if e.independently_verified:
        return "verified_app" if _best_source(ctx, e.id) == "app_settled" else "verified_partner"
    return "recorded"


def _item(ctx: _Ctx, e: CanonicalEvent) -> dict:
    title = TITLES.get(e.category, e.kind.replace("_", " ").capitalize())
    if e.category == "own_account_transfer":
        title = "From your own account" if e.flow == "in" else "To your own account"
    if e.category == "supplier_invoice":
        kind = "invoice"
    elif e.category == "credit_sale":
        kind = "receivable"
    elif e.category == "external_savings":
        kind = "savings"
    elif e.flow == "in":
        kind = "money_in"
    elif e.flow == "out":
        kind = "money_out"
    elif e.category == "cod_sale" and e.status in ("delivered", "in_transit") and not e.settlement_ref:
        kind = "waiting"
    else:
        kind = "other"
    direction = "in" if e.flow == "in" else ("out" if e.flow == "out" else "none")

    status = None
    outstanding = None
    if e.canonical_state == "rejected":
        status = {"code": "not_counted", "label": "Not counted", "tone": "neutral"}
    elif e.canonical_state in ("quarantined", "pending_review") or any(
            f.rule_code != CORRECTION_RULE for f in ctx.flags_by_event.get(e.id, [])):
        status = {"code": "needs_check", "label": "Needs a check", "tone": "attention"}
    elif kind == "invoice" and e.obligation_id in ctx.obligations:
        ob = ctx.obligations[e.obligation_id]
        paid = ctx.paid_by_obligation.get(ob.id, 0)
        outstanding = max(0, ob.amount_due_millimes - paid)
        if outstanding == 0:
            status = {"code": "paid", "label": "Paid", "tone": "good"}
        elif paid > 0:
            status = {"code": "partly_paid", "label": "Partly paid", "tone": "attention"}
        else:
            status = {"code": "unpaid", "label": "Not paid yet", "tone": "attention"}
    elif kind == "receivable":
        status = {"code": "customer_owes", "label": "Customer has not paid yet", "tone": "attention"}
    elif kind == "waiting":
        status = ({"code": "on_its_way", "label": "Parcel on its way", "tone": "neutral"} if e.status == "in_transit"
                  else {"code": "waiting_payout", "label": "Waiting for courier payout", "tone": "neutral"})
    elif e.status == "pending":
        status = {"code": "pending", "label": "Pending", "tone": "neutral"}

    source = _best_source(ctx, e.id)
    note = _clean(e.description) if e.category in ("cash_sale", "operating_expense") else None
    if e.external_namespace == "voice" or (e.description or "").startswith("Voice: "):
        note = (e.description or "")[len("Voice: "):] or note
    parcels = len([p for p in ctx.parcels.get(e.settlement_ref or "", []) if p.category == "cod_sale"]) \
        if e.category == "cod_settlement" else None
    return {
        "id": f"e-{e.id}",
        "event_id": e.id,
        "date": e.event_date.isoformat(),
        "type": kind,
        "title": title,
        "counterparty": ctx.counterparty.get(e.id),
        "note": note,
        "amount_millimes": e.amount_millimes,
        "direction": direction,
        "status": status,
        "outstanding_millimes": outstanding,
        "parcels": parcels,
        "source": SOURCES.get(source, (None, None))[0] if source else None,
        "simulated": e.simulated,
        "batch_ids": sorted({ev.batch_id for ev, _ in ctx.links.get(e.id, []) if ev.batch_id}),
    }


def _savings_items(db: Session, user_id: int) -> list[dict]:
    goals = {g.id: g for g in db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == user_id)).all()}
    if not goals:
        return []
    out = []
    for m in db.scalars(select(SavingsMovement).where(SavingsMovement.goal_id.in_(list(goals)),
                                                      SavingsMovement.kind.in_(("deposit", "withdrawal")),
                                                      SavingsMovement.amount_millimes > 0)).all():
        g = goals[m.goal_id]
        out.append({
            "id": f"s-{m.id}", "event_id": None, "date": m.local_date.isoformat(), "type": "savings",
            "title": "Moved to savings" if m.kind == "deposit" else "Taken from savings",
            "counterparty": g.purpose or "Savings goal", "note": None, "amount_millimes": m.amount_millimes,
            "direction": "none", "status": None, "outstanding_millimes": None, "parcels": None,
            "source": "savings", "simulated": True, "batch_ids": [], "_sort": m.id,
        })
    return out


def _visible(e: CanonicalEvent) -> bool:
    """Parcel rows that belong to a payout are shown inside that payout; returned parcels and
    unsettled fees moved no money and stay in the detailed records only."""
    if e.category in FOLDED:
        if e.settlement_ref:
            return False
        return e.category == "cod_sale" and e.status in ("delivered", "in_transit")
    return True


def list_history(db: Session, merchant_id: int, user_id: int, *, view: str = "all", q: str | None = None,
                 date_from: date | None = None, date_to: date | None = None, batch_id: int | None = None,
                 offset: int = 0, limit: int = 50) -> dict:
    ctx = _load(db, merchant_id)
    items = [_item(ctx, e) for e in ctx.events.values() if _visible(e)]
    for it in items:
        it["_sort"] = it["event_id"]
    if batch_id is None:
        items += _savings_items(db, user_id)
    else:
        items = [it for it in items if batch_id in it["batch_ids"]]

    def keep(it: dict) -> bool:
        if view == "in" and it["direction"] != "in":
            return False
        if view == "out" and it["direction"] != "out":
            return False
        if view == "savings" and it["type"] != "savings":
            return False
        if view == "documents" and not (it["type"] == "invoice" or it["source"] in ("document", "notebook")):
            return False
        if date_from and it["date"] < date_from.isoformat():
            return False
        if date_to and it["date"] > date_to.isoformat():
            return False
        if q:
            hay = " ".join(str(it.get(k) or "") for k in ("title", "counterparty", "note")).lower()
            if q.lower().strip() not in hay:
                return False
        return True

    items = [it for it in items if keep(it)]
    items.sort(key=lambda it: (it["date"], it["_sort"] or 0), reverse=True)
    for it in items:
        it.pop("_sort", None)
    return {"items": items[offset:offset + limit], "total": len(items), "offset": offset, "limit": limit,
            "view": view}


def history_detail(db: Session, merchant_id: int, event_id: int) -> dict:
    e = db.get(CanonicalEvent, event_id)
    if e is None or e.merchant_id != merchant_id:
        raise NotFound("Record not found")
    ctx = _load(db, merchant_id, [event_id])
    item = _item(ctx, e)
    code = _verification(ctx, e)
    label, explanation = VERIFICATION[code]
    if code == "recorded" and _best_source(ctx, e.id) == "voice_entry":
        explanation = ("You said this in a voice recording and confirmed it. It counts as information you "
                       "provided (self-reported). Voice entries never move money in your wallet.")
    name = item["counterparty"]

    facts: list[dict] = []

    def fact(label: str, value, kind: str = "text") -> None:
        if value not in (None, ""):
            facts.append({"label": label, "value": value, "kind": kind})

    payment = None
    payout = None
    related: list[dict] = []
    if e.category == "supplier_invoice":
        ob = ctx.obligations.get(e.obligation_id) if e.obligation_id else None
        fact("Supplier", name)
        fact("Invoice number", e.external_ref)
        fact("Issued", e.event_date.isoformat(), "date")
        if ob is not None:
            fact("Due", ob.due_date.isoformat() if ob.due_date else None, "date")
            allocs = db.execute(select(PaymentAllocation, CanonicalEvent)
                                .join(CanonicalEvent, CanonicalEvent.id == PaymentAllocation.payment_event_id)
                                .where(PaymentAllocation.obligation_id == ob.id)
                                .order_by(PaymentAllocation.paid_date)).all()
            paid = sum(a.amount_millimes for a, _ in allocs)
            payment = {"total_millimes": ob.amount_due_millimes, "paid_millimes": paid,
                       "outstanding_millimes": max(0, ob.amount_due_millimes - paid),
                       "due_date": ob.due_date.isoformat() if ob.due_date else None,
                       "payments": [{"event_id": pe.id, "date": a.paid_date.isoformat(),
                                     "amount_millimes": a.amount_millimes} for a, pe in allocs]}
    elif e.category == "supplier_payment":
        fact("Paid to", name)
        fact("Paid on", e.event_date.isoformat(), "date")
        fact("Payment reference", e.external_ref)
        for a in db.scalars(select(PaymentAllocation).where(PaymentAllocation.payment_event_id == e.id)).all():
            inv = db.scalar(select(CanonicalEvent).where(CanonicalEvent.obligation_id == a.obligation_id,
                                                         CanonicalEvent.kind == "purchase_invoice"))
            if inv is not None:
                related.append({"event_id": inv.id, "title": f"Invoice {inv.external_ref}",
                                "amount_millimes": inv.amount_millimes, "date": inv.event_date.isoformat()})
    elif e.category == "cod_settlement":
        parcels = ctx.parcels.get(e.settlement_ref or "", [])
        sales = [p for p in parcels if p.category == "cod_sale" and p.status == "delivered"]
        fact("Courier", name)
        fact("Paid on", e.event_date.isoformat(), "date")
        fact("Payout reference", e.external_ref)
        payout = {"parcels": len([p for p in parcels if p.category == "cod_sale"]),
                  "delivered": len(sales),
                  "returned": len([p for p in parcels if p.category == "cod_sale" and p.status == "returned"]),
                  "sales_millimes": sum(p.amount_millimes for p in sales),
                  "fees_millimes": sum(p.amount_millimes for p in parcels if p.category == "delivery_fee"),
                  "refunds_millimes": sum(p.amount_millimes for p in parcels if p.category == "customer_refund"),
                  "net_millimes": e.amount_millimes}
    else:
        fact("To" if e.flow == "out" else "From", name)
        fact("Date", e.event_date.isoformat(), "date")
        fact("What it was", item["note"])
        if e.external_namespace == "wallet":
            t = db.scalar(select(WalletTransfer).where((WalletTransfer.sender_event_id == e.id)
                                                       | (WalletTransfer.recipient_event_id == e.id)))
            if t is not None:
                fact("Receipt number", t.public_ref)
                fact("Note", t.note)
        elif e.category not in ("cash_sale", "operating_expense"):
            fact("Reference", e.external_ref)

    sources: list[dict] = []
    seen: set = set()
    doc_ids = {ev.document_id for ev, _ in ctx.links.get(e.id, []) if ev.document_id}
    docs = {d.id: d for d in db.scalars(select(Document).where(Document.id.in_(doc_ids))).all()} if doc_ids else {}
    for ev, role in sorted(ctx.links.get(e.id, []), key=lambda x: (x[1] != "primary", -(x[0].adjusted_confidence or 0))):
        key = (ev.source_kind, ev.document_id, ev.provider_id)
        if key in seen:
            continue
        seen.add(key)
        code_, slabel = SOURCES.get(ev.source_kind, ("other", "Other source"))
        d = docs.get(ev.document_id) if ev.document_id else None
        sources.append({
            "kind": code_, "label": slabel, "simulated": ev.simulated,
            "role": {"primary": "Main source", "corroborating": "Also confirms it",
                     "conflicting": "Disagrees"}.get(role, "Source"),
            "document": None if d is None else {"id": d.id, "filename": d.original_filename, "mime_type": d.mime_type,
                                                "uploaded_at": d.created_at.date().isoformat()},
        })

    checks = [{"id": f.id, "title": RULES.get(f.rule_code, {}).get("title", "Needs a check"),
               "explanation": f.explanation, "is_correction_request": f.rule_code == CORRECTION_RULE}
              for f in ctx.flags_by_event.get(e.id, [])]
    return {
        "item": item,
        "facts": facts,
        "payment": payment,
        "payout": payout,
        "related": related,
        "verification": {"code": code, "label": label, "explanation": explanation},
        "sources": sources,
        "checks": checks,
        "correction_requested": any(c["is_correction_request"] for c in checks),
        "can_request_correction": e.canonical_state != "rejected",
    }

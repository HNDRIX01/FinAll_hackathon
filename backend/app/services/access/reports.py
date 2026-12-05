"""Consent-scoped partner report: an allowlisted projection of an immutable snapshot.

The snapshot (and its SHA-256) is unchanged Phase 1 output; the partner receives only the
scope items the applicant approved. Internal review-flag rule codes and explanations, raw
documents, invoice/obligation references and other third-party identifiers are never included:
open review items are disclosed as counts in plain language."""

from __future__ import annotations

import html
import re

from app.core.money import format_tnd
from app.models import AssessmentSnapshot, ShareGrant
from app.services.analytics.policy import BLOCKING_SEVERITIES

SCOPE_ITEMS = ("score", "evidence_confidence", "history_summary", "obligations")
SCOPE_LABELS = {
    "score": "Complementary score with its explanation and status",
    "evidence_confidence": "Evidence reliability and verified coverage",
    "history_summary": "Monthly income and expense history",
    "obligations": "Bills and supplier obligations paid on time (totals only)",
}
LEGACY_FULL_SCOPE = "snapshot_with_evidence_summary"
_RULE_CODE = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")


def parse_scope(scope: str | None) -> list[str]:
    if not scope or scope == LEGACY_FULL_SCOPE:
        return list(SCOPE_ITEMS)
    items = [s.strip() for s in scope.split(",") if s.strip()]
    return [s for s in SCOPE_ITEMS if s in items]


def encode_scope(items: list[str]) -> str:
    bad = [i for i in items if i not in SCOPE_ITEMS]
    if bad or not items:
        from app.core.errors import ValidationFailed

        raise ValidationFailed("Choose at least one valid scope item: " + ", ".join(SCOPE_ITEMS))
    return ",".join(s for s in SCOPE_ITEMS if s in items)


def _strip_codes(text: str) -> str:
    return _RULE_CODE.sub("[internal check]", text)


def build(snap: AssessmentSnapshot, grant: ShareGrant) -> dict:
    p = snap.payload
    a = p["analytics"]
    items = parse_scope(grant.scope)
    open_flags = p["review_status"]["open_flags"]
    report: dict = {
        "report_type": "Inclusion partner report (SYNTHETIC DEMO)",
        "applicant": {k: p["merchant"][k] for k in ("merchant_ref", "display_name", "sector",
                                                     "synthetic_demo_profile")},
        "snapshot": {"id": snap.id, "version": snap.version, "generated_at": p["generated_at"],
                     "period": a["period"], "policies": p["policies"], "payload_sha256": snap.payload_sha256},
        "authorized_scope": [{"item": i, "label": SCOPE_LABELS[i]} for i in items],
        "purpose": grant.purpose,
        "access_expires_at": grant.expires_at.isoformat(),
        "review_status": {
            "open_items": len(open_flags),
            "material_open_items": sum(1 for f in open_flags if f["severity"] in BLOCKING_SEVERITIES),
            "note": ("Some records were still under review when this report was generated; they are excluded "
                     "from the indicators.") if open_flags else "No records were under review.",
        },
        "exclusions": {"events_not_accepted": p["exclusions"]["events_not_accepted"],
                       "note": p["exclusions"]["note"]},
        "labels": p["labels"],
        "limitations": p["limitations"],
        "notice": ("Authorized for the stated purpose only. The partner keeps its own financing decision. "
                   "Revocation stops future access but cannot recall copies already downloaded."),
    }
    if "score" in items:
        s = a["score"]
        report["score"] = {
            "status": s["status"], "score": s["score"], "score_display": s["score_display"],
            "policy_version": s["policy_version"], "weights": s["weights"],
            "reasons": [_strip_codes(r) for r in s["reasons"]],
            "subscores": {k: {"value": v["value"], "explanation": _strip_codes(v["explanation"]),
                              "missing": [_strip_codes(m) for m in v["missing"]]}
                          for k, v in s["subscores"].items()},
            "recommendation": s["recommendation"], "disclaimer": s["disclaimer"],
        }
    if "evidence_confidence" in items:
        e = a["evidence"]
        report["evidence"] = {k: e[k] for k in ("basis", "income", "expenses", "overall", "source_breakdown")}
    if "history_summary" in items:
        report["history"] = {"monthly": a["monthly"], "totals": a["totals"]}
        if "seasonal_pattern" in a:
            report["history"]["seasonal_pattern"] = a["seasonal_pattern"]
    if "obligations" in items:
        o = a["obligations"]
        report["obligations"] = {k: o[k] for k in (
            "due_in_period", "amount_due_millimes", "paid_on_time_millimes", "paid_late_millimes",
            "unpaid_millimes", "fully_on_time_count", "not_yet_due_count", "without_due_date",
            "outstanding_accepted_millimes")}
        report["obligations"]["unresolved_count"] = len(o["unresolved_references"])
    return report


def summary_fields(snap: AssessmentSnapshot, grant: ShareGrant) -> dict:
    """Snapshot header for partner listings; the score appears only when in scope."""
    out = {"id": snap.id, "version": snap.version, "period_from": snap.period_from.isoformat(),
           "period_to": snap.period_to.isoformat(), "policy_version": snap.policy_version,
           "payload_sha256": snap.payload_sha256, "generated_at": snap.generated_at.isoformat()}
    if "score" in parse_scope(grant.scope):
        out.update({"score_status": snap.score_status, "score": snap.score})
    return out


def render_html(report: dict) -> str:
    esc = html.escape

    def pct(v):
        return "n/a" if v is None else f"{v:.1f}%"

    parts = [f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Partner report v{report['snapshot']['version']} — {esc(report['applicant']['merchant_ref'])}</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;color:#111}}table{{border-collapse:collapse;width:100%;margin:1rem 0}}
td,th{{border:1px solid #ccc;padding:4px 8px;font-size:13px;text-align:left}}.sim{{background:#fff3cd;padding:8px;border:1px solid #e0c97f}}</style>
</head><body>
<div class="sim">SYNTHETIC DEMO — simulated partners and app payments; not a credit decision.</div>
<h1>Partner report — {esc(report['applicant']['display_name'])} ({esc(report['applicant']['merchant_ref'])})</h1>
<p>Period {report['snapshot']['period']['from']} to {report['snapshot']['period']['to']} · Snapshot
 v{report['snapshot']['version']} generated {esc(report['snapshot']['generated_at'])} · SHA-256
 {report['snapshot']['payload_sha256'][:16]}…</p>
<p><b>Purpose:</b> {esc(report['purpose'])} · <b>Access until:</b> {esc(report['access_expires_at'])}</p>
<p><b>Authorized scope:</b> {esc(', '.join(i['label'] for i in report['authorized_scope']))}</p>"""]
    if "score" in report:
        s = report["score"]
        rows = "".join(f"<tr><td>{esc(k)}</td><td>{'Not enough evidence' if v['value'] is None else v['value']}</td>"
                       f"<td>{esc(v['explanation'])}</td><td>{esc('; '.join(v['missing']))}</td></tr>"
                       for k, v in s["subscores"].items())
        parts.append(f"<h2>Complementary score (score complémentaire): {esc(str(s['score_display']))}</h2>"
                     f"<p>Status: <b>{esc(s['status'])}</b> · Policy {esc(s['policy_version'])}</p>"
                     f"<p>{esc(s['recommendation'])}</p><ul>{''.join(f'<li>{esc(r)}</li>' for r in s['reasons'])}</ul>"
                     f"<table><tr><th>Dimension</th><th>Subscore</th><th>Explanation</th><th>Missing</th></tr>{rows}"
                     f"</table><p><i>{esc(s['disclaimer'])}</i></p>")
    if "evidence" in report:
        e = report["evidence"]
        parts.append("<h2>Evidence reliability (fiabilité des justificatifs)</h2>"
                     f"<p>Weighted evidence confidence — income {pct(e['income']['weighted_evidence_confidence'])}, "
                     f"expenses {pct(e['expenses']['weighted_evidence_confidence'])}. Verified coverage — income "
                     f"{pct(e['income']['verified_coverage_pct'])}, expenses {pct(e['expenses']['verified_coverage_pct'])}, "
                     f"overall {pct(e['overall']['verified_coverage_pct'])}.</p><p>{esc(e['basis'])}</p>")
    if "history" in report:
        rows = "".join(
            f"<tr><td>{m['month']}</td><td>{format_tnd(m['gross_revenue_millimes'])}</td>"
            f"<td>{format_tnd(m['cash_receipts_millimes'])}</td><td>{format_tnd(m['operating_outflows_millimes'])}</td>"
            f"<td>{format_tnd(m['net_operating_cash_flow_millimes'])}</td><td>{m['sales_coverage']}</td></tr>"
            for m in report["history"]["monthly"])
        parts.append("<h2>Monthly history</h2><table><tr><th>Month</th><th>Gross revenue</th><th>Cash receipts</th>"
                     f"<th>Operating outflows</th><th>Net cash flow</th><th>Sales coverage</th></tr>{rows}</table>")
    if "obligations" in report:
        o = report["obligations"]
        parts.append(f"<h2>Obligations (totals)</h2><p>{o['due_in_period']} due in period · "
                     f"{o['fully_on_time_count']} fully on time · paid on time {format_tnd(o['paid_on_time_millimes'])}"
                     f" of {format_tnd(o['amount_due_millimes'])} due · unpaid {format_tnd(o['unpaid_millimes'])}</p>")
    parts.append(f"<h2>Review status</h2><p>{esc(report['review_status']['note'])} "
                 f"(open items: {report['review_status']['open_items']})</p>")
    parts.append("<h2>Limitations</h2><ul>" + "".join(f"<li>{esc(x)}</li>" for x in report["limitations"]) + "</ul>")
    parts.append(f"<p><i>{esc(report['notice'])}</i></p></body></html>")
    return "\n".join(parts)

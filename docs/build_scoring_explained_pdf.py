"""Build docs/Inclusion_Scoring_Explained.pdf: how the Inclusion scoring system works.

Standalone (not part of the app). Requires reportlab and the Windows Segoe UI / Consolas fonts:
    python -m pip install reportlab
    python docs/build_scoring_explained_pdf.py

Policy facts mirror backend/app/services/analytics/{policy,engine}.py and
backend/app/services/evidence/policy.py. The worked example figures are copied from Merchant A's
synthetic passport snapshot v3 (generated 2026-12-05T19:41:25Z, window 2025-12-01..2026-11-30,
as of 2026-12-05). Re-check both if the policy or the demo data change.
"""

from __future__ import annotations

from pathlib import Path
from statistics import mean, pstdev

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUT = Path(__file__).resolve().parent / "Inclusion_Scoring_Explained.pdf"
FONTS = Path("C:/Windows/Fonts")

# ------------------------------------------------------------------ fonts and colours
pdfmetrics.registerFont(TTFont("UI", str(FONTS / "segoeui.ttf")))
pdfmetrics.registerFont(TTFont("UI-B", str(FONTS / "segoeuib.ttf")))
pdfmetrics.registerFont(TTFont("UI-SB", str(FONTS / "seguisb.ttf")))
pdfmetrics.registerFont(TTFont("UI-I", str(FONTS / "segoeuii.ttf")))
pdfmetrics.registerFont(TTFont("UI-L", str(FONTS / "segoeuisl.ttf")))
pdfmetrics.registerFont(TTFont("Mono", str(FONTS / "consola.ttf")))
pdfmetrics.registerFontFamily("UI", normal="UI", bold="UI-B", italic="UI-I", boldItalic="UI-B")

BRAND = colors.HexColor("#065f46")      # emerald-800, the app's brand colour
BRAND_SOFT = colors.HexColor("#ecfdf5")
BRAND_LINE = colors.HexColor("#a7f3d0")
INK = colors.HexColor("#1f2937")
MUTED = colors.HexColor("#6b7280")
RULE = colors.HexColor("#d1d5db")
PANEL = colors.HexColor("#f3f6f9")
GRID = colors.HexColor("#e5e7eb")
SERIES = colors.HexColor("#257de0")     # app chart blue (validated: contrast >= 3:1 on white)
TRACK = colors.HexColor("#e8eef6")
AMBER_SOFT = colors.HexColor("#fffbeb")
AMBER_LINE = colors.HexColor("#fcd34d")

PAGE_W, PAGE_H = A4
LM = RM = 20 * mm
TM, BM = 22 * mm, 20 * mm
CONTENT_W = PAGE_W - LM - RM

# ------------------------------------------------------------------ styles
BODY = ParagraphStyle("body", fontName="UI", fontSize=9.6, leading=13.8, textColor=INK, spaceAfter=5)
BODY_TIGHT = ParagraphStyle("bodyt", parent=BODY, spaceAfter=2)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8.4, leading=11.5, textColor=MUTED, spaceAfter=3)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.6, leading=11.6, spaceAfter=0)
CELL_B = ParagraphStyle("cellb", parent=CELL, fontName="UI-SB")
CELL_R = ParagraphStyle("cellr", parent=CELL, alignment=2)
CELL_RB = ParagraphStyle("cellrb", parent=CELL_R, fontName="UI-SB")
H1 = ParagraphStyle("h1", fontName="UI-SB", fontSize=16.5, leading=21, textColor=BRAND, spaceBefore=10, spaceAfter=6)
H2 = ParagraphStyle("h2", fontName="UI-SB", fontSize=11.8, leading=15.5, textColor=INK, spaceBefore=9, spaceAfter=3)
H3 = ParagraphStyle("h3", fontName="UI-SB", fontSize=10, leading=13.5, textColor=INK, spaceBefore=4, spaceAfter=2)
FORMULA = ParagraphStyle("formula", fontName="UI-SB", fontSize=10.4, leading=15, textColor=INK)
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=11, bulletIndent=0, spaceAfter=2.5)


def P(text: str, style: ParagraphStyle = BODY) -> Paragraph:
    return Paragraph(text, style)


def bullets(items: list[str], style: ParagraphStyle = BULLET) -> list[Paragraph]:
    return [Paragraph(t, style, bulletText="•") for t in items]


def dt(millimes: float, decimals: int = 2) -> str:
    return f"{millimes / 1000:,.{decimals}f} DT"


def box(flowables: list, bg=PANEL, line=None, left_bar=None, pad=8) -> Table:
    t = Table([[flowables]], colWidths=[CONTENT_W])
    style = [("BACKGROUND", (0, 0), (-1, -1), bg),
             ("LEFTPADDING", (0, 0), (-1, -1), pad + (3 if left_bar else 0)),
             ("RIGHTPADDING", (0, 0), (-1, -1), pad),
             ("TOPPADDING", (0, 0), (-1, -1), pad - 1), ("BOTTOMPADDING", (0, 0), (-1, -1), pad - 1)]
    if line:
        style.append(("BOX", (0, 0), (-1, -1), 0.6, line))
    if left_bar:
        style.append(("LINEBEFORE", (0, 0), (0, -1), 3, left_bar))
    t.setStyle(TableStyle(style))
    return t


def formula(lines: list[str], note: str | None = None) -> Table:
    content = [P(x, FORMULA) for x in lines]
    if note:
        content.append(P(note, SMALL))
    return box(content, bg=PANEL, left_bar=BRAND)


def callout(title: str, text_items: list, tone: str = "green") -> Table:
    bg, line = (BRAND_SOFT, BRAND_LINE) if tone == "green" else (AMBER_SOFT, AMBER_LINE)
    content = [P(f"<b>{title}</b>", ParagraphStyle("ct", parent=BODY, spaceAfter=3))]
    for it in text_items:
        content.append(it if not isinstance(it, str) else P(it, BODY_TIGHT))
    return box(content, bg=bg, line=line)


def table(rows: list[list], widths: list[float], header: bool = True, align_right_cols: tuple = (),
          bold_last: bool = False) -> Table:
    data = []
    for r_i, row in enumerate(rows):
        out = []
        for c_i, cell in enumerate(row):
            if isinstance(cell, str):
                is_head = header and r_i == 0
                is_last = bold_last and r_i == len(rows) - 1
                right = c_i in align_right_cols
                st = (CELL_RB if right else CELL_B) if (is_head or is_last) else (CELL_R if right else CELL)
                out.append(Paragraph(cell, st))
            else:
                out.append(cell)
        data.append(out)
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), PANEL), ("LINEBELOW", (0, 0), (-1, 0), 0.8, MUTED)]
    if bold_last:
        style += [("LINEABOVE", (0, -1), (-1, -1), 0.8, MUTED)]
    t.setStyle(TableStyle(style))
    return t


# ------------------------------------------------------------------ worked example data (snapshot v3)
EX = {
    "receipts": 39_186_750, "outflows": 26_089_600,
    "rent": 350_000, "loan": 120_000, "declared": 5_640_000,
    "due": 26_032_600, "on_time": 22_824_600, "late": 3_208_000, "unpaid": 0,
    "obligations": 20, "fully_on_time": 17,
    "late_items": [("FST-202602-A015", 1_468_000), ("FST-202610-A023", 1_341_000), ("GES-2608-031", 399_000)],
    "monthly": [("2025-12", 4_566_000), ("2026-01", 2_552_000), ("2026-02", 3_288_000), ("2026-03", 3_611_000),
                ("2026-04", 3_862_000), ("2026-05", 3_164_000), ("2026-06", 3_367_000), ("2026-07", 2_944_000),
                ("2026-08", 3_585_000), ("2026-09", 4_626_000), ("2026-10", 3_526_750), ("2026-11", 3_359_000)],
    "subs": {"capacity": 76.1, "reliability": 87.7, "sustainability": 83.8, "continuity": 100.0},
    "score": 85.3,
    "evidence": {"income": (58, 54, 39_186_750, 94.58, 99.19), "expenses": (24, 15, 26_089_600, 92.30, 85.32),
                 "overall": (82, 69, 65_276_350, 93.67, 93.65)},
    "tiers": [("Partner connector record", 95, 68, 61_044_000, 93.52),
              ("Uploaded partner export", 75, 6, 2_097_000, 3.21),
              ("Ordinary invoice / receipt", 70, 1, 952_000, 1.46),
              ("Stamped document, checked and reviewed", 90, 1, 762_600, 1.17),
              ("Handwritten ledger, reviewed", 45, 4, 271_750, 0.42),
              ("Trusted app settled payment", 100, 1, 85_000, 0.13),
              ("Manual self-reported entry", 30, 1, 64_000, 0.10)],
}
WEIGHTS = {"capacity": 0.35, "reliability": 0.25, "sustainability": 0.20, "continuity": 0.20}

# Recompute the example from its inputs so the document cannot drift from its own arithmetic.
_free = EX["receipts"] - EX["outflows"] - EX["declared"]
_margin = _free / EX["receipts"]
assert round(min(100, max(0, 100 * _margin / 0.25)), 1) == EX["subs"]["capacity"]
assert round(100 * EX["on_time"] / EX["due"], 1) == EX["subs"]["reliability"]
_rev = [v for _, v in EX["monthly"]]
_mu, _sd = mean(_rev), pstdev(_rev)
_cv = _sd / _mu
assert round(min(100, max(0, 100 * (1 - _cv))), 1) == EX["subs"]["sustainability"]
assert round(sum(WEIGHTS[k] * EX["subs"][k] for k in WEIGHTS), 1) == EX["score"]
assert EX["rent"] * 12 + EX["loan"] * 12 == EX["declared"]
assert sum(a for _, a in EX["late_items"]) == EX["late"]


# ------------------------------------------------------------------ charts and diagrams
MONTH_ABBR = {"01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun",
              "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec"}


def _column(d: Drawing, x: float, y0: float, w: float, h: float, fill) -> None:
    """Column with a 3pt rounded data end and a square base."""
    if h <= 0:
        return
    r = min(3.0, h / 2)
    d.add(Rect(x, y0, w, h, rx=r, ry=r, fillColor=fill, strokeColor=None))
    d.add(Rect(x, y0, w, min(h, r + 0.5), fillColor=fill, strokeColor=None))


def revenue_chart() -> Drawing:
    width, height = CONTENT_W, 176
    d = Drawing(width, height)
    x0, y0, w, h, ymax = 34, 34, width - 44, 118, 5000
    d.add(String(0, height - 10, "Monthly gross documented revenue, DT (Dec 2025 to Nov 2026)",
                 fontName="UI-SB", fontSize=8.6, fillColor=INK))
    for v in range(0, ymax + 1, 1000):
        y = y0 + v / ymax * h
        d.add(Line(x0, y, x0 + w, y, strokeColor=GRID if v else colors.HexColor("#9ca3af"),
                   strokeWidth=0.5 if v else 0.75))
        d.add(String(x0 - 5, y - 2.6, f"{v:,}", fontName="UI", fontSize=7.2, fillColor=MUTED, textAnchor="end"))
    band = w / len(EX["monthly"])
    bw = min(18.0, band * 0.58)
    vals = [v / 1000 for _, v in EX["monthly"]]
    hi, lo = max(vals), min(vals)
    for i, (m, v) in enumerate(EX["monthly"]):
        xc = x0 + band * i + band / 2
        val = v / 1000
        _column(d, xc - bw / 2, y0, bw, val / ymax * h, SERIES)
        if val in (hi, lo):
            d.add(String(xc, y0 + val / ymax * h + 3.5, f"{val:,.0f}", fontName="UI-SB", fontSize=7.2,
                         fillColor=INK, textAnchor="middle"))
        yy, mm_ = m.split("-")
        d.add(String(xc, y0 - 11, MONTH_ABBR[mm_], fontName="UI", fontSize=7.2, fillColor=MUTED, textAnchor="middle"))
        if mm_ in ("12", "01"):
            d.add(String(xc, y0 - 21, yy, fontName="UI", fontSize=6.8, fillColor=MUTED, textAnchor="middle"))
    ym = y0 + (_mu / 1000) / ymax * h
    d.add(Line(x0, ym, x0 + w, ym, strokeColor=colors.HexColor("#374151"), strokeWidth=1))
    d.add(String(x0 + w, ym + 3.5, f"Mean {_mu / 1000:,.2f}", fontName="UI-SB", fontSize=7.2,
                 fillColor=INK, textAnchor="end"))
    return d


def contribution_chart() -> Drawing:
    rows = [("Capacity", "capacity"), ("Reliability", "reliability"),
            ("Sustainability", "sustainability"), ("Continuity", "continuity")]
    row_h, top_pad = 30, 18
    width, height = CONTENT_W, top_pad + row_h * len(rows) + 22
    d = Drawing(width, height)
    d.add(String(0, height - 10, "Points each dimension contributes to the overall score (light track = maximum possible)",
                 fontName="UI-SB", fontSize=8.6, fillColor=INK))
    lx, bx = 0, 150
    bw_full = width - bx - 40
    scale = bw_full / 35.0
    for i, (label, key) in enumerate(rows):
        y = height - top_pad - row_h * (i + 1) + 8
        sub, wt = EX["subs"][key], WEIGHTS[key]
        contrib = sub * wt
        d.add(String(lx, y + 7, label, fontName="UI-SB", fontSize=8.8, fillColor=INK))
        d.add(String(lx, y - 3.5, f"subscore {sub:g} × weight {wt:.2f} · max {wt * 100:g}", fontName="UI",
                     fontSize=7.3, fillColor=MUTED))
        d.add(Rect(bx, y - 2, wt * 100 * scale, 13, rx=3, ry=3, fillColor=TRACK, strokeColor=None))
        bar_w = contrib * scale
        d.add(Rect(bx, y - 2, bar_w, 13, rx=3, ry=3, fillColor=SERIES, strokeColor=None))
        d.add(Rect(bx, y - 2, min(bar_w, 4), 13, fillColor=SERIES, strokeColor=None))
        d.add(String(bx + wt * 100 * scale + 5, y + 1.5, f"{contrib:.1f}", fontName="UI-SB", fontSize=8.4,
                     fillColor=INK))
    total = sum(EX["subs"][k] * WEIGHTS[k] for k in WEIGHTS)
    d.add(Line(bx, 14, width, 14, strokeColor=RULE, strokeWidth=0.5))
    d.add(String(lx, 2, "Overall score", fontName="UI-SB", fontSize=8.8, fillColor=INK))
    d.add(String(bx, 2, f"{total:.2f}, rounded to {EX['score']}", fontName="UI-SB", fontSize=8.8, fillColor=INK))
    return d


def pipeline() -> Table:
    steps = [("1. Sources", "Partner connectors, uploaded exports, scanned documents, app payments, manual entries"),
             ("2. Evidence", "Each record gets a source tier and a confidence (rules, not AI)"),
             ("3. One event per fact", "Duplicates linked, not added; settlements matched to sales"),
             ("4. Review", "Conflicts quarantined; flags with reasons; authorised decisions"),
             ("5. Indicators", "Accepted events in the window feed the four dimensions")]
    cells, widths = [], []
    arrow_w = 5.5 * mm
    box_w = (CONTENT_W - arrow_w * (len(steps) - 1)) / len(steps)
    title_st = ParagraphStyle("pt", parent=CELL_B, fontSize=8.4, leading=10.5, textColor=BRAND)
    text_st = ParagraphStyle("px", parent=CELL, fontSize=7.6, leading=9.8)
    arrow_st = ParagraphStyle("pa", parent=CELL_B, fontSize=12, alignment=1, textColor=MUTED)
    for i, (t, x) in enumerate(steps):
        cells.append([Paragraph(t, title_st), Spacer(1, 2), Paragraph(x, text_st)])
        widths.append(box_w)
        if i < len(steps) - 1:
            cells.append(Paragraph("→", arrow_st))
            widths.append(arrow_w)
    tbl = Table([cells], colWidths=widths)
    style = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
             ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]
    for c in range(0, len(cells), 2):
        style += [("BACKGROUND", (c, 0), (c, 0), BRAND_SOFT), ("BOX", (c, 0), (c, 0), 0.6, BRAND_LINE),
                  ("VALIGN", (c, 0), (c, 0), "TOP")]
    for c in range(1, len(cells), 2):
        style += [("LEFTPADDING", (c, 0), (c, 0), 0), ("RIGHTPADDING", (c, 0), (c, 0), 0)]
    tbl.setStyle(TableStyle(style))
    return tbl


def hero() -> Table:
    big = ParagraphStyle("big", fontName="UI-SB", fontSize=34, leading=38, textColor=BRAND)
    lab = ParagraphStyle("lab", parent=SMALL, textColor=INK, fontSize=8.4)
    sub_v = ParagraphStyle("subv", fontName="UI-SB", fontSize=15, leading=18, textColor=INK, alignment=1)
    sub_l = ParagraphStyle("subl", parent=SMALL, alignment=1, spaceAfter=0)
    left = [P("Worked example:<br/>Boutique Yasmine (synthetic)", lab), P(f"{EX['score']}", big),
            P("out of 100 · status <b>complete</b>", lab)]
    tiles = []
    for name, key in (("Capacity", "capacity"), ("Reliability", "reliability"),
                      ("Sustainability", "sustainability"), ("Continuity", "continuity")):
        tiles.append([P(f"{EX['subs'][key]:g}", sub_v), P(f"{name}<br/>weight {int(WEIGHTS[key] * 100)}%", sub_l)])
    tw = (CONTENT_W - 62 * mm) / 4
    inner = Table([tiles], colWidths=[tw] * 4)
    inner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.white),
                               ("BOX", (0, 0), (-1, -1), 0.5, BRAND_LINE),
                               ("INNERGRID", (0, 0), (-1, -1), 0.5, BRAND_LINE),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    t = Table([[left, inner]], colWidths=[58 * mm, CONTENT_W - 58 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BRAND_SOFT),
                           ("BOX", (0, 0), (-1, -1), 0.6, BRAND_LINE),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                           ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))
    return t


# ------------------------------------------------------------------ page decoration
def first_page(c, doc) -> None:
    c.saveState()
    band_h = 62 * mm
    c.setFillColor(BRAND)
    c.rect(0, PAGE_H - band_h, PAGE_W, band_h, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#a7f3d0"))
    c.setFont("UI-SB", 9.5)
    c.drawString(LM, PAGE_H - 20 * mm, "INCLUSION · FINANCIAL PASSPORT")
    c.setFillColor(colors.white)
    c.setFont("UI-SB", 27)
    c.drawString(LM, PAGE_H - 33 * mm, "How the Inclusion score works")
    c.setFont("UI-L", 11.5)
    c.drawString(LM, PAGE_H - 42 * mm, "The complementary financial score, evidence confidence and verified coverage:")
    c.drawString(LM, PAGE_H - 48 * mm, "the logic, the exact formulas and a fully worked example.")
    c.setFont("UI", 8.2)
    c.setFillColor(colors.HexColor("#d1fae5"))
    c.drawString(LM, PAGE_H - 56 * mm, "Score policy complementary-score-policy-v1-demo · Evidence policy evidence-confidence-"
                 "policy-v1 · December 2026 · Synthetic demo data")
    _footer(c, doc)
    c.restoreState()


def later_pages(c, doc) -> None:
    c.saveState()
    c.setFont("UI", 7.8)
    c.setFillColor(MUTED)
    c.drawString(LM, PAGE_H - 12 * mm, "Inclusion · How the score works")
    c.setStrokeColor(RULE)
    c.setLineWidth(0.4)
    c.line(LM, PAGE_H - 13.8 * mm, PAGE_W - RM, PAGE_H - 13.8 * mm)
    _footer(c, doc)
    c.restoreState()


def _footer(c, doc) -> None:
    c.setFont("UI", 7.6)
    c.setFillColor(MUTED)
    c.drawString(LM, 11 * mm, "Synthetic demo · provisional, uncalibrated policy · supports an institution's own review, "
                 "not a credit decision")
    c.drawRightString(PAGE_W - RM, 11 * mm, str(doc.page))


# ------------------------------------------------------------------ content
def story() -> list:
    s: list = [Spacer(1, 46 * mm)]

    # ---- cover: at a glance
    s.append(P("At a glance", H2))
    s += bullets([
        "From a person's records, Inclusion produces <b>three separate measures</b>: <b>evidence confidence</b> (how "
        "trustworthy each record's source is), <b>verified coverage</b> (how much of the recorded money is independently "
        "confirmed) and the <b>complementary financial score</b> (0 to 100, what the documented activity looks like).",
        "The score combines four dimensions: <b>Capacity 35%</b>, <b>Reliability 25%</b>, <b>Sustainability 20%</b> and "
        "<b>Continuity 20%</b>.",
        "<b>Evidence quality never multiplies or lowers the score.</b> It only decides whether a full score can be shown.",
        "<b>Missing information is never treated as zero.</b> If a dimension cannot be computed, the overall score is "
        "withheld and the missing items are listed. Nothing is guessed and weights are never re-balanced to hide a gap.",
        "Everything is deterministic code that can be audited. AI only reads documents and the user reviews what it "
        "read; AI never scores. Points, missions, lessons and savings rewards never change the score.",
    ])
    s.append(Spacer(1, 6))
    s.append(hero())
    s.append(Spacer(1, 8))
    s.append(callout("What this score is, and is not", [
        "It is a <b>supplementary summary</b> of documented economic activity, made to help a financial institution "
        "review people and small businesses who have little formal credit history. It is <b>not</b> a probability of "
        "default, an approval or rejection rule, or a loan amount. The weights and thresholds are provisional demo "
        "values and have not been validated against real repayment outcomes.",
    ], tone="amber"))
    s.append(Spacer(1, 6))
    s.append(P("Contents: 1. Three numbers, kept apart · 2. From records to a clean history · 3. Evidence confidence and "
               "verified coverage · 4. The four dimensions · 5. Combining them, and when no score is shown · "
               "6. Worked example · 7. What changes the score and what never does · 8. Who sees what · "
               "9. Limits · Appendix: parameters and code map", SMALL))
    s.append(PageBreak())

    # ---- 1. three numbers
    s.append(P("1. Three numbers, kept apart", H1))
    s.append(P("A common shortcut is to blend \"how good is the business\" and \"how sure are we\" into one number. "
               "Inclusion deliberately does not. A shop with strong sales recorded mostly on paper should not look like a "
               "weak shop; it should look like a strong shop whose proof is less verified, and the report should ask for "
               "more proof. In the same way, perfectly verified records of a weak business should not look strong."))
    s.append(table([
        ["Measure", "Question it answers", "Scale", "How it is used"],
        ["Evidence confidence", "How trustworthy is the <i>source</i> of this record?",
         "0 to 100 per record; amount-weighted average for a period", "Shown next to the indicators. Never multiplies the score."],
        ["Verified coverage", "What share of the recorded money was independently confirmed?",
         "% of amounts", "Report-sufficiency check: at least 50% is needed for a full score."],
        ["Complementary financial score", "What does the documented financial activity look like?",
         "0 to 100, from four dimensions", "A supplementary input to the institution's own review."],
    ], [33 * mm, 47 * mm, 40 * mm, CONTENT_W - 120 * mm]))
    s.append(Spacer(1, 6))
    s.append(P("A fourth family of numbers, the rewards (points, badges, levels, mission completions, lessons, savings "
               "bonuses and sponsor matches), lives in a different part of the product and is <b>never</b> an input to any of "
               "the three measures above."))

    s.append(P("Design principles", H2))
    s += bullets([
        "<b>Unknown is not zero.</b> A month with no records is \"unknown\" unless the user's review and a source confirm "
        "there really was no activity. Pending, quarantined and rejected records are excluded, not counted as zero.",
        "<b>No silent re-weighting.</b> If one dimension cannot be computed, the overall score is withheld rather than "
        "computed from the other three.",
        "<b>One fact, one count.</b> The same sale seen by two sources is one event. Re-uploading a file adds nothing.",
        "<b>Explainable.</b> Every subscore comes with its inputs, a one-line explanation and the list of missing items.",
        "<b>No protected or proxy attributes.</b> Name, gender, ethnicity, religion, location proxies, social popularity "
        "and financial-education participation are not inputs.",
        "<b>Versioned.</b> Each result carries its policy versions, so a report can always be traced to the rules used.",
    ])

    # ---- 2. records to history
    s.append(P("2. From records to a clean history", H1))
    s.append(P("The score never looks at raw files. Records first go through a pipeline that turns them into one clean, "
               "deduplicated list of economic events, the <i>canonical history</i>. Only <b>accepted</b> events inside the "
               "assessment window are used."))
    s.append(pipeline())
    s.append(Spacer(1, 6))
    s.append(P("Rules that protect the numbers", H2))
    s += bullets([
        "<b>Corroboration, not addition.</b> When the same sale arrives from the courier connector and from an uploaded "
        "export, the second record is linked as supporting evidence. A byte-identical re-upload is detected by its "
        "SHA-256 fingerprint and never posted.",
        "<b>Conflicts are quarantined.</b> If two sources disagree on an amount, the event is held out of the score with a "
        "<font name='Mono'>CONFLICTING_AMOUNTS</font> flag. The larger figure is never chosen silently. The user may keep "
        "the existing value or exclude the record; only an authorised reviewer may accept a higher incoming figure, and "
        "every decision needs a reason and is logged.",
        "<b>Cash and accrual views stay separate.</b> A cash-on-delivery sale of 100 DT with an 8 DT courier fee and a 92 DT "
        "payout shows gross revenue 100, fee 8 and cash received 92, each counted once in its own view, never 100 + 92. A "
        "300 DT supplier invoice paid 200 DT is a 300 DT documented purchase (accrual) and a 200 DT cash outflow (cash), "
        "with 100 DT still payable. The invoice and the payment are never two expenses.",
        "<b>Assessment window.</b> By default, the 12 complete calendar months before the as-of month. As of "
        "5 December 2026 this is 1 December 2025 to 30 November 2026. Any other period can be chosen explicitly.",
        "<b>Known months.</b> A month's sales or expenses are \"known\" only when the user's completeness review covers "
        "that month <i>and</i> there is activity, or a source confirms complete coverage with no activity.",
    ])

    # ---- 3. evidence confidence
    s.append(P("3. Evidence confidence and verified coverage", H1))
    s.append(P("Every piece of evidence is placed in a <b>source tier</b> by deterministic checks. The tier sets a base "
               "confidence; a small set of fixed penalties can lower it. These values describe the quality of the source. "
               "They are not measured accuracy, a probability of truth or fraud, or a repayment probability."))
    s.append(table([
        ["Source tier", "Base", "When it applies", "Independently verified?"],
        ["Trusted app settled payment", "100", "Settled by Inclusion's own payment service (simulated in the demo)", "Yes"],
        ["Partner connector record", "95", "Retrieved with the user's consent from a partner connector (simulated)", "Yes"],
        ["Stamped document, checked and reviewed", "90",
         "All five checks pass: stamp or signature visible, issuer in the registry, structure checks (line sums, dates, "
         "reference), user reviewed the extracted values, no open flags", "No"],
        ["Uploaded partner export", "75", "CSV/XLSX export uploaded by the user; plausible but not authenticated", "No"],
        ["Ordinary invoice or receipt", "70", "Issuer identifiable, limited verification", "No"],
        ["Handwritten ledger, reviewed", "45", "Photo of a ledger page, values reviewed by the user", "No"],
        ["Manual self-reported entry", "30", "Typed in by the user, no independent proof", "No"],
        ["Excluded", "none", "Amount or date missing, unreadable, unknown source, or unresolved conflict", "n/a"],
    ], [44 * mm, 12 * mm, CONTENT_W - 86 * mm, 30 * mm], align_right_cols=(1,)))
    s.append(Spacer(1, 5))
    s.append(table([
        ["Penalty (applied once each, floor 0)", "Points"],
        ["A non-critical field is missing (for example, the issuer)", "−10"],
        ["The economic classification is unclear", "−15"],
        ["An unresolved low-severity review flag is attached", "−10"],
    ], [CONTENT_W - 25 * mm, 25 * mm], align_right_cols=(1,)))
    s.append(P("App-settled payments keep 100 when valid; classification doubts can still exclude them from an indicator.",
               SMALL))
    s.append(P("Rules that stop confidence from being gamed", H2))
    s += bullets([
        "<b>A visible stamp alone does not earn 90.</b> In the demo, a synthetic Atlas Textile invoice of 952 DT showed a "
        "stamp, but its issuer is not in the registry, so it was scored 70, with the failed check written into its record.",
        "<b>Corrections downgrade.</b> If the user corrects an amount or date that cannot be checked against the original, "
        "the record drops to the self-reported tier (30).",
        "<b>No imputation.</b> A record missing its amount or date is excluded and sent for review instead of being guessed.",
        "<b>Best, not average.</b> An event's confidence is the highest confidence among its accepted evidence. It is "
        "never averaged or summed, so repeating weaker copies cannot raise or dilute it.",
        "<b>AI cannot raise confidence.</b> Extraction quality is reported separately and never upgrades a source tier.",
    ])
    s.append(KeepTogether([
        P("Portfolio metrics for a period", H2),
        P("Both metrics use accepted, deduplicated, settled cash records in the window (cash receipts, operating outflows "
          "and loan repayments), reported separately for income, expenses and overall. They are empty (null) when there "
          "are no amounts."),
        formula(["weighted evidence confidence = Σ ( |amount| × confidence ) ÷ Σ |amount|",
                 "verified coverage = Σ |amount of independently verified records| ÷ Σ |amount| × 100"],
                "Independently verified means a trusted app settlement or a consented partner connector record."),
        Spacer(1, 4),
        P("<b>Example.</b> 1,000 DT app payment (100), 2,000 DT partner record (95), 1,500 DT stamped invoice (90) and "
          "500 DT ledger line (45). Weighted confidence = (100,000 + 190,000 + 135,000 + 22,500) ÷ 5,000 = <b>89.5%</b>. "
          "Only the first two are independently verified, so verified coverage = 3,000 ÷ 5,000 = <b>60%</b>. This does "
          "not mean 89.5% of the amounts are correct; it describes the mix of sources."),
    ]))

    # ---- 4. four dimensions
    s.append(P("4. The four dimensions", H1))
    s.append(P("Each dimension is a number from 0 to 100, or <b>null</b> when its inputs are incomplete. Null means "
               "\"we cannot say yet\", never \"bad\". Each one returns its inputs, an explanation and the missing items."))

    s.append(KeepTogether([
        P("Capacity (C) · weight 35%: is there money left after running the business?", H2),
        formula(["free cash = cash receipts − operating cash outflows − known recurring obligations",
                 "C = clamp( 100 × ( free cash ÷ cash receipts ) ÷ 0.25 , 0 , 100 )"],
                "A 25% free-cash margin maps to 100 in this demo policy; 12.5% maps to 50; zero or a negative margin maps "
                "to 0. This is not an affordability standard."),
        Spacer(1, 3),
        *bullets([
            "<b>Needs:</b> the user's review confirming that expenses are complete; reviewed recurring obligations; known "
            "sales and expense coverage for every month of the window; positive cash receipts.",
            "<b>Recurring obligations</b> are commitments that may not appear in the records, such as rent paid in cash or "
            "an existing loan instalment. Each is added for the months it covers, unless the user marks it as already "
            "included in recorded outflows, so it is never subtracted twice.",
            "<b>Null when</b> any requirement is missing: undocumented expenses are unknown, not zero.",
        ]),
    ]))

    s.append(KeepTogether([
        P("Reliability (R) · weight 25%: are bills paid on time?", H2),
        formula(["R = 100 × Σ ( paid on time ) ÷ Σ ( amount due )",
                 "paid on time = amount paid on or before the due date, capped at the amount due"],
                "Over obligations (supplier invoices with due dates) that fall due inside the window and on or before the "
                "as-of date."),
        Spacer(1, 3),
        *bullets([
            "Obligations not yet due are left out. A late payment counts as paid, but not as on time. An unpaid portion "
            "counts as zero. Partial payments use their own dates.",
            "<b>Needs:</b> at least 3 obligations due in the window, a reviewed obligation set, and no unresolved "
            "obligation records due in the period.",
            "<b>Null when</b> there is no supplier-credit or due-date data. Having no suppliers on credit is unknown, not "
            "unreliable.",
        ]),
    ]))

    s.append(KeepTogether([
        P("Sustainability (S) · weight 20%: is revenue steady from month to month?", H2),
        formula(["cv = population standard deviation of monthly gross revenue ÷ mean monthly gross revenue",
                 "S = clamp( 100 × ( 1 − cv ) , 0 , 100 )"],
                "Steady revenue gives close to 100; a coefficient of variation (cv) of 0.5 gives 50; a cv of 1 or more "
                "gives 0."),
        Spacer(1, 3),
        *bullets([
            "Complete months with zero revenue are real and are included. Unknown months are never filled in, so any "
            "unknown sales month makes S null.",
            "<b>Seasonal businesses</b> (for example an olive farm) are not scored with this formula. Their report shows "
            "the yearly pattern only, until a sector-specific policy exists.",
            "<b>Null when</b> a month's sales coverage is unknown, the profile is seasonal, or mean revenue is zero.",
        ]),
    ]))

    s.append(KeepTogether([
        P("Continuity (B) · weight 20%: how long has the activity run without a break?", H2),
        formula(["B = min( 100 , 100 × continuous documented months ÷ 24 )"],
                "Counted back from the last documented activity month; the first gap stops the count. 24 months maps to 100."),
        Spacer(1, 3),
        *bullets([
            "A month counts if it has business activity, or if both the user's review and a source confirm complete "
            "coverage for it.",
            "<b>Needs:</b> at least two activity months inside the continuous run, and activity inside the window. Two "
            "distant isolated records do not prove continuous operation.",
            "Duration is a supporting indicator, not a measure of repayment. It can disadvantage young businesses and "
            "must be checked for bias before any real use.",
        ]),
    ]))

    # ---- 5. combining
    s.append(P("5. Combining them, and when no score is shown", H1))
    s.append(formula(["Score = 0.35 × C + 0.25 × R + 0.20 × S + 0.20 × B"],
                     "Each subscore is rounded to one decimal first; the total is rounded to one decimal."))
    s.append(Spacer(1, 5))
    s.append(P("The overall score is shown only when the report passes every sufficiency check below. Otherwise the "
               "available subscores are still shown, together with every reason and the information to request. The first "
               "matching check gives the status."))
    s.append(table([
        ["Status", "When", "What the report says"],
        ["no_data", "No accepted evidence yet", "The score is unavailable (not zero)."],
        ["seasonal_profile_unsupported", "Seasonal sector profile",
         "The non-seasonal score is not applied; the yearly pattern is shown."],
        ["insufficient_information", "At least one dimension is null", "Lists the missing information to request."],
        ["partial_low_verification", "Verified coverage below 50%", "Asks for more verified sources or institutional checks."],
        ["partial_unresolved_flags", "An open review flag of high or blocking severity",
         "Potential concerns need clarification; the flags are listed."],
        ["complete", "All checks pass", "The score is shown with its subscores, inputs and limitations."],
    ], [47 * mm, 52 * mm, CONTENT_W - 99 * mm]))
    s.append(Spacer(1, 4))
    s += bullets([
        "The 50% verified-coverage rule is a <b>report-sufficiency</b> rule: it decides whether a full score is "
        "presented, not whether a person deserves credit.",
        "Low-severity flags (for example, a duplicate upload that was already ignored) do not block the score.",
        "There is no approve/reject threshold and no recommended loan amount. The institution keeps the decision.",
    ])

    # ---- 6. worked example
    s.append(PageBreak())
    s.append(P("6. Worked example: Boutique Yasmine", H1))
    s.append(P("Boutique Yasmine is a synthetic online shop in the demo, reference MRC-A-1001. Every figure below is taken "
               "from its passport snapshot (version 3, generated 5 December 2026). Window: 1 December 2025 to 30 November "
               "2026, as of 5 December 2026. Amounts are in Tunisian dinars (DT)."))

    s.append(P("Capacity: 76.1", H2))
    s.append(table([
        ["Input", "Amount"],
        ["Cash receipts (courier payouts, app and cash sales)", dt(EX["receipts"])],
        ["Operating cash outflows (supplier payments, operating expenses)", "− " + dt(EX["outflows"])],
        [f"Storage room rent, paid in cash and not in the records: {dt(EX['rent'])} × 12 months", "− " + dt(EX["rent"] * 12)],
        [f"Existing microloan instalment: {dt(EX['loan'])} × 12 months", "− " + dt(EX["loan"] * 12)],
        ["Free cash", dt(_free)],
    ], [CONTENT_W - 38 * mm, 38 * mm], align_right_cols=(1,), bold_last=True))
    s.append(P(f"Margin = {dt(_free)} ÷ {dt(EX['receipts'])} = <b>{_margin * 100:.2f}%</b>. "
               f"C = 100 × {_margin:.4f} ÷ 0.25 = {100 * _margin / 0.25:.2f}, shown as <b>{EX['subs']['capacity']}</b>. "
               "Without the two declared obligations the margin would look much better; declaring them makes the picture "
               "honest, and the completeness review is required before capacity is computed at all."))

    s.append(P("Reliability: 87.7", H2))
    s.append(P(f"{EX['obligations']} supplier invoices fell due in the window. {EX['fully_on_time']} were paid in full on "
               f"or before their due date. Three were paid, but part of the amount arrived late: "
               + ", ".join(f"{r} ({dt(a)} late)" for r, a in EX["late_items"])
               + f". Nothing is unpaid. R = 100 × {dt(EX['on_time'])} ÷ {dt(EX['due'])} = "
               f"<b>{EX['subs']['reliability']}</b>. The late amounts ({dt(EX['late'])}) count as paid, not as on time."))

    s.append(KeepTogether([
        P("Sustainability: 83.8", H2),
        revenue_chart(),
        P(f"Mean monthly gross revenue {dt(_mu)}; population standard deviation {dt(_sd)}; "
          f"cv = {_sd / 1000:,.2f} ÷ {_mu / 1000:,.2f} = <b>{_cv:.3f}</b>. S = 100 × (1 − {_cv:.3f}) = "
          f"<b>{EX['subs']['sustainability']}</b>. All 12 months have known sales coverage, so nothing is imputed.",
          BODY),
    ]))

    s.append(P("Continuity: 100", H2))
    s.append(P("Business activity is documented in every month from December 2024 to November 2026: 24 continuous months, "
               "with no gap. B = min(100, 100 × 24 ÷ 24) = <b>100</b>. Records before the window count here, because "
               "continuity measures how long the activity has run."))

    s.append(KeepTogether([
        P("Overall: 85.3", H2),
        contribution_chart(),
        Spacer(1, 10),
        table([
            ["Dimension", "Subscore", "Weight", "Contribution"],
            *[[n, f"{EX['subs'][k]:g}", f"{WEIGHTS[k]:.2f}", f"{EX['subs'][k] * WEIGHTS[k]:.3f}"]
              for n, k in (("Capacity", "capacity"), ("Reliability", "reliability"),
                           ("Sustainability", "sustainability"), ("Continuity", "continuity"))],
            ["Overall score", "", "", f"{EX['score']}"],
        ], [CONTENT_W - 96 * mm, 32 * mm, 30 * mm, 34 * mm], align_right_cols=(1, 2, 3), bold_last=True),
    ]))

    s.append(KeepTogether([
        P("Why the status is \"complete\"", H2),
        table([
            ["Check", "Result", "Pass"],
            ["Accepted evidence exists", "2,077 accepted events in the whole history; 1 excluded (a 120 DT app payment awaiting its "
             "settlement callback)", "Yes"],
            ["Not a seasonal profile", "Online merchant", "Yes"],
            ["All four dimensions computed", "76.1 · 87.7 · 83.8 · 100", "Yes"],
            ["Verified coverage of at least 50%", f"{EX['evidence']['overall'][4]}% of recorded cash amounts", "Yes"],
            ["No open high or blocking flags", "1 open flag, low severity: a byte-identical re-upload of the stamped "
             "invoice, which was not posted", "Yes"],
        ], [52 * mm, CONTENT_W - 70 * mm, 18 * mm]),
    ]))

    s.append(KeepTogether([
        P("Evidence behind the numbers", H2),
        table([
            ["Scope", "Cash records", "Verified records", "Amount", "Weighted confidence", "Verified coverage"],
            *[[label, str(v[0]), str(v[1]), dt(v[2]), f"{v[3]:.2f}%", f"{v[4]:.2f}%"]
              for label, v in (("Income", EX["evidence"]["income"]), ("Expenses", EX["evidence"]["expenses"]),
                               ("Overall", EX["evidence"]["overall"]))],
        ], [22 * mm, 22 * mm, 24 * mm, 36 * mm, 33 * mm, CONTENT_W - 137 * mm], align_right_cols=(1, 2, 3, 4, 5),
            bold_last=True),
        Spacer(1, 5),
        table([
            ["Source tier", "Confidence", "Records", "Amount", "Share"],
            *[[n, str(c), str(r), dt(a), f"{sh:.2f}%"] for n, c, r, a, sh in EX["tiers"]],
        ], [CONTENT_W - 104 * mm, 24 * mm, 20 * mm, 36 * mm, 24 * mm], align_right_cols=(1, 2, 3, 4)),
        P("Most of the money is confirmed by the (simulated) partner connectors, which is why verified coverage is high. "
          "The paper records (stamped invoice, ordinary invoice, ledger, manual entry) are kept and counted at their "
          "lower confidence; they do not lower the financial subscores.", SMALL),
    ]))

    # ---- 7. what changes the score
    s.append(P("7. What changes the score, and what never does", H1))
    can = [
        "More cash received, or lower operating costs relative to receipts (Capacity).",
        "Paying supplier invoices on or before their due date (Reliability).",
        "Steadier monthly revenue (Sustainability).",
        "More continuous documented months, up to 24 (Continuity).",
        "Completing the expense and obligation review, and confirming coverage of each month: this can turn a null "
        "dimension into a value.",
        "Resolving a conflict or a serious open flag: this can unlock the complete status.",
    ]
    never = [
        "Points, badges, levels, missions, lessons, savings bonuses or sponsor matches.",
        "Uploading the same document again, or more copies of weaker evidence.",
        "A higher evidence confidence on its own: confidence gates the report, it does not multiply the score.",
        "Name, gender, ethnicity, religion, location proxies or social popularity: these are not inputs.",
        "Taking part in financial education.",
        "AI output: AI extracts fields from documents for the user to review; deterministic rules do the rest.",
    ]
    can_cells = [P("<b>Can change it</b> (documented facts)", CELL_B)] + bullets(can, ParagraphStyle(
        "bc", parent=CELL, leftIndent=9, spaceAfter=2))
    never_cells = [P("<b>Never changes it</b>", CELL_B)] + bullets(never, ParagraphStyle(
        "bn", parent=CELL, leftIndent=9, spaceAfter=2))
    two = Table([[can_cells, never_cells]], colWidths=[CONTENT_W / 2] * 2)
    two.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("BACKGROUND", (0, 0), (0, 0), BRAND_SOFT), ("BOX", (0, 0), (0, 0), 0.6, BRAND_LINE),
                             ("BACKGROUND", (1, 0), (1, 0), PANEL), ("BOX", (1, 0), (1, 0), 0.6, RULE),
                             ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                             ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    s.append(two)
    s.append(Spacer(1, 5))
    s.append(P("Adding evidence can also <b>lower</b> a subscore. For example, documenting expenses that were previously "
               "unrecorded reduces the free-cash margin. The score describes the documented reality; it is not a reward for "
               "uploading."))

    # ---- 8. who sees what
    s.append(KeepTogether([P("8. Who sees what", H1), table([
        ["Who", "What they see", "Condition"],
        ["The person", "A plain status (for example \"Building your financial history\"), at most three simple "
         "indicators and one next step. No score or percentages by default. Their full detailed report is always "
         "available to them.", "Their own data only"],
        ["Financial analyst", "The complete breakdown: score, subscores, evidence confidence, coverage, monthly history, "
         "obligations, flags and audit trail.", "Inside a purpose-bound case, at most 8 hours, every access logged"],
        ["Partner institution", "Only the sections the person approved: score, evidence confidence, history summary, "
         "obligations. Internal flag details and documents are not shared.",
         "After the person approves a specific request; until expiry or revocation"],
        ["Sponsor", "Aggregate campaign metrics only.", "Never any individual assessment"],
    ], [30 * mm, CONTENT_W - 82 * mm, 52 * mm])]))
    s.append(P("Shared reports are immutable, dated snapshots with a SHA-256 fingerprint, so both sides can confirm "
               "they are looking at the same version. Revoking access stops future reads but cannot recall a copy "
               "already downloaded.", SMALL))

    # ---- 9. limits
    s.append(P("9. Limits and honest caveats", H1))
    s += bullets([
        "<b>Uncalibrated.</b> The weights (35/25/20/20), the 25% margin, 24 months, 3 obligations and the 50% rule are "
        "reasoned judgements, not values fitted to repayment data. Before real use they must be calibrated on lawful "
        "outcome data and tested for fairness, stability and predictive validity.",
        "<b>Not a decision.</b> No default probability, approval rule or loan amount is implied. The institution decides.",
        "<b>Confidence is a source-quality heuristic</b>, not measured accuracy.",
        "<b>Verified coverage covers recorded amounts only</b>, not a person's total lifetime activity.",
        "<b>Simulated verification.</b> In the demo, the partner connectors and app payments that count as \"verified\" "
        "are simulated.",
        "<b>Seasonal businesses</b> have no score until a sector-specific policy exists.",
        "<b>Continuity favours longer histories</b> and can disadvantage new businesses; this needs a bias review.",
        "<b>Fraud signals are review signals.</b> Spikes, unusual patterns or document appearance prompt review; they "
        "are not proof. Stamp authenticity is never claimed.",
    ])

    # ---- appendix
    s.append(KeepTogether([
        P("Appendix: parameters and code map", H1),
        table([
            ["Parameter", "Value", "Defined in"],
            ["Dimension weights", "C 0.35 · R 0.25 · S 0.20 · B 0.20", "analytics/policy.py · WEIGHTS"],
            ["Capacity target margin", "0.25 (25% maps to 100)", "analytics/policy.py · CAPACITY_TARGET_MARGIN"],
            ["Minimum due obligations for R", "3", "analytics/policy.py · RELIABILITY_MIN_DUE_OBLIGATIONS"],
            ["Months for full continuity", "24", "analytics/policy.py · CONTINUITY_FULL_MONTHS"],
            ["Default window", "12 complete calendar months", "ingestion/importer.py · default_window"],
            ["Minimum verified coverage", "50%", "analytics/policy.py · MIN_VERIFIED_COVERAGE_PCT"],
            ["Blocking flag severities", "high, blocking", "analytics/policy.py · BLOCKING_SEVERITIES"],
            ["Source tiers and penalties", "100 / 95 / 90 / 75 / 70 / 45 / 30; −10 / −15 / −10",
             "evidence/policy.py · TIERS, PENALTIES"],
            ["Event confidence", "Highest accepted evidence confidence", "evidence/posting.py · refresh_event_confidence"],
            ["Formulas and status", "C, R, S, B, overall, status checks",
             "analytics/engine.py · capacity, reliability, sustainability, continuity, score_assessment"],
        ], [44 * mm, 52 * mm, CONTENT_W - 96 * mm]),
        P("Paths are relative to backend/app/services/. Policy versions: complementary-score-policy-v1-demo and "
          "evidence-confidence-policy-v1. The engine is a set of pure functions with no database or AI access, covered by "
          "the backend test suite.", SMALL),
    ]))
    return s


def main() -> None:
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM,
                            title="How the Inclusion score works", author="Inclusion (synthetic demo)",
                            subject="Complementary financial score, evidence confidence and verified coverage")
    doc.build(story(), onFirstPage=first_page, onLaterPages=later_pages)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()

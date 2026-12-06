"""Phase 3 voice accounting acceptance tests (PHASE_3.md section 5, voice).

The model is replaced by a stub returning drafts shaped like the spec's transcript fixtures: these tests
prove the deterministic layers (audio checks, validation, review, posting, ownership, idempotency, wallet
untouched). They are NOT evidence of Tunisian speech recognition accuracy (see PROGRESS.md P3-1)."""

import struct

import pytest
from conftest import MERCHANT_A, MERCHANT_B, Api

Q = "/api/v1/analytics?from=2025-12-01&to=2026-12-31&as_of=2027-01-01"


def wav(seconds: float = 1.0, rate: int = 8000) -> bytes:
    data = b"\x00\x00" * int(seconds * rate)
    return (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt "
            + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(data)) + data)


def today() -> str:
    from app.services.voice.service import capture_date

    return capture_date().isoformat()


def act(description, kind, direction, amount=None, status="unknown", date=None, phrase=None, paid=None, owed=None,
        cp=None, questions=()):
    return {"description": description, "kind": kind, "direction": direction, "amount_millimes": amount,
            "payment_status": status, "event_date": date, "raw_amount_phrase": phrase, "paid_millimes": paid,
            "outstanding_millimes": owed, "counterparty": cp, "clarification": list(questions)}


@pytest.fixture()
def stub(monkeypatch):
    from app.api import routes_voice
    from app.services.voice.schema import VoiceExtraction

    calls = []

    class Stub:
        name = "stub"

        def __init__(self):
            self.result = {"transcript": None, "activities": [], "warnings": []}

        def extract_audio(self, content, mime_type, capture_date):
            calls.append((mime_type, capture_date))
            return VoiceExtraction.model_validate(self.result)

    s = Stub()
    monkeypatch.setattr(routes_voice, "get_voice_extractor", lambda: s)
    s.calls = calls
    return s


def record(a: Api, stub, transcript, activities, warnings=(), content=None):
    stub.result = {"transcript": transcript, "activities": activities, "warnings": list(warnings)}
    return a.post("/api/v1/voice/extract", files={"audio": ("clip.wav", content or wav(), "audio/wav")})


def confirm(a: Api, draft, key="k-" + "x" * 10, selected=None, edits=(), removed=()):
    sel = [e["entry_id"] for e in draft["entries"]] if selected is None else selected
    return a.post(f"/api/v1/voice/drafts/{draft['id']}/confirm",
                  {"idempotency_key": key, "selected": sel, "edits": list(edits), "removed": list(removed)})


def confirm_dates(draft):
    return [{"entry_id": e["entry_id"], "date_confirmed": True} for e in draft["entries"]]


def wallet(a: Api) -> int:
    return a.get("/api/v1/wallet/me").json()["spendable_millimes"]


def codes(entry):
    return [b["code"] for b in entry["blocking"]]


# ---------------------------------------------------------------- audio input
def test_audio_checks_refuse_bad_input_before_any_model_call(client, stub):
    a = Api(client, MERCHANT_A)
    up = lambda name, content: a.post("/api/v1/voice/extract", files={"audio": (name, content, "audio/webm")})  # noqa: E731
    assert up("x.webm", b"hello").json()["error"]["code"] == "empty_audio"
    assert up("x.webm", b"not audio at all " * 300).json()["error"]["code"] == "unsupported_audio"
    assert up("long.wav", wav(70)).json()["error"]["code"] == "audio_too_long"
    webm_no_duration = b"\x1aE\xdf\xa3" + b"\x00" * (2 * 1024 * 1024 + 10)
    assert up("long.webm", webm_no_duration).json()["error"]["code"] == "audio_too_long"
    assert up("short.wav", wav(0.2)).json()["error"]["code"] == "empty_audio"
    assert up("big.webm", b"\x1aE\xdf\xa3" + b"\x00" * (10 * 1024 * 1024 + 10)).status_code == 413
    assert stub.calls == []


def test_without_the_ai_provider_voice_is_reported_unavailable(client):
    a = Api(client, MERCHANT_A)  # tests run with EXTRACTION_PROVIDER=mock: nothing is fabricated
    r = a.post("/api/v1/voice/extract", files={"audio": ("clip.wav", wav(), "audio/wav")})
    assert r.status_code == 503 and r.json()["error"]["code"] == "provider_unavailable"


# ---------------------------------------------------------------- three events, review, confirm
def test_three_activities_confirm_into_history_as_self_reported_and_wallet_untouched(client, stub):
    a = Api(client, MERCHANT_A)
    w0 = wallet(a)
    rewards0 = len(a.get("/api/v1/rewards/history").json())
    r = record(a, stub, "اليوم بعت بثلاثمية دينار، شريت سلعة بمية وعشرين وخلصت عشرين دينار ترانسبور", [
        act("Ventes du jour", "sale", "in", 300_000, "paid", phrase="ثلاثمية دينار"),
        act("Achat de marchandise", "purchase", "out", 120_000, "paid", phrase="مية وعشرين"),
        act("Transport", "expense", "out", 20_000, "paid", phrase="عشرين دينار"),
    ])
    assert r.status_code == 201
    d = r.json()
    assert stub.calls[0][0] == "audio/wav" and len(d["entries"]) == 3
    # No date was spoken: today is suggested, visibly, and must be confirmed.
    assert all(e["event_date"] == today() and e["date_suggested"] for e in d["entries"])
    assert all("date_unconfirmed" in codes(e) for e in d["entries"])
    bad = confirm(a, d)
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "entries_incomplete"
    ok = confirm(a, d, edits=confirm_dates(d))
    assert ok.status_code == 200 and ok.json()["status"] == "confirmed" and ok.json()["pending"] == 0
    items = a.get(f"/api/v1/history?batch={ok.json()['batch_id']}").json()["items"]
    assert sorted((i["title"], i["direction"], i["amount_millimes"]) for i in items) == [
        ("Cash sale", "in", 300_000), ("Expense", "out", 20_000), ("Expense", "out", 120_000)]
    detail = a.get(f"/api/v1/history/{items[0]['event_id']}").json()
    assert detail["verification"]["code"] == "recorded" and detail["sources"][0]["kind"] == "voice"
    ev = a.get(f"/api/v1/transactions/{items[0]['event_id']}").json()
    assert ev["confidence"] == 30 and ev["independently_verified"] is False
    assert ev["evidence"][0]["tier_code"] == "VOICE_SELF_REPORTED"
    assert wallet(a) == w0 and len(a.get("/api/v1/rewards/history").json()) == rewards0


def test_duplicate_confirmation_is_idempotent_and_never_posts_twice(client, stub):
    a = Api(client, MERCHANT_A)
    d = record(a, stub, "بعت بخمسين دينار", [act("Vente", "sale", "in", 50_000, "paid", today(), "خمسين دينار")]).json()
    first = confirm(a, d, key="same-key-123").json()
    total = a.get("/api/v1/transactions").json()["total"]
    again = confirm(a, d, key="same-key-123").json()
    assert again["replayed"] is True and again["batch_id"] == first["batch_id"]
    assert confirm(a, d, key="other-key-456").json()["error"]["code"] == "entry_not_pending"
    assert a.get("/api/v1/transactions").json()["total"] == total


# ---------------------------------------------------------------- Tunisian money conventions and ambiguity
def test_colloquial_alf_and_million_need_explicit_confirmation(client, stub):
    a = Api(client, MERCHANT_A)
    d = record(a, stub, "شريت سلعة بخمسين ألف وخلصت كاش", [
        act("Achat de marchandise", "purchase", "out", 50_000, "paid", today(), "خمسين ألف")]).json()
    e = d["entries"][0]
    assert "amount_unit" in codes(e)
    assert confirm(a, d).status_code == 422
    assert confirm(a, d, edits=[{"entry_id": e["entry_id"], "amount_confirmed": True}]).status_code == 200
    d2 = record(a, stub, "بعت بمليون", [act("Vente", "sale", "in", 1_000_000, "unknown", today(), "مليون")]).json()
    assert {"amount_unit", "status_unknown"} <= set(codes(d2["entries"][0]))


def test_unsure_amount_blocks_until_the_user_types_it(client, stub):
    a = Api(client, MERCHANT_A)
    d = record(a, stub, "ميتين ولا ثلاثمية، مانيش متأكد", [
        act("Vente", "sale", "in", None, "paid", today(), "ميتين ولا ثلاثمية", questions=["Combien exactement ?"])]).json()
    e = d["entries"][0]
    assert "amount_missing" in codes(e) and e["model_questions"] == ["Combien exactement ?"]
    d2 = record(a, stub, "ميتين ولا ثلاثمية", [act("Vente", "sale", "in", 200_000, "paid", today(),
                                                   "ميتين ولا ثلاثمية")]).json()
    e2 = d2["entries"][0]
    assert "amount_doubt" in codes(e2)
    assert confirm(a, d2, key="doubt-key-1").status_code == 422
    ok = confirm(a, d2, key="doubt-key-2", edits=[{"entry_id": e2["entry_id"], "amount_millimes": 250_000}])
    assert ok.status_code == 200
    item = a.get(f"/api/v1/history?batch={ok.json()['batch_id']}").json()["items"][0]
    assert item["amount_millimes"] == 250_000
    row = a.get(f"/api/v1/imports/{ok.json()['batch_id']}").json()["rows"][0]
    assert "amount_millimes" in row["corrected_fields"]  # the user's correction is preserved


def test_missing_amount_and_plans_are_never_invented(client, stub):
    a = Api(client, MERCHANT_A)
    d = record(a, stub, "خلصت الفاتورة", [act("Facture payée", "supplier_payment", "out", None, date=today(),
                                                  questions=["Quel montant ?"])]).json()
    assert "amount_missing" in codes(d["entries"][0])
    plan = record(a, stub, "غدوة باش نشري سلعة بمية", [],
                  warnings=["Achat prévu demain : ce n'est pas une activité réalisée."]).json()
    assert plan["entries"] == [] and plan["warnings"]
    future = record(a, stub, "x", [act("Achat", "purchase", "out", 100_000, "paid", "2099-01-01")]).json()
    assert "date_future" in codes(future["entries"][0])


# ---------------------------------------------------------------- partial, unpaid, deposit, loan, savings
def test_partial_and_unpaid_purchases_are_bills_not_cash_out(client, stub):
    a = Api(client, MERCHANT_A)
    d = record(a, stub, "شريت بمية دينار خلصت أربعين والباقي بعد", [
        act("Achat", "purchase", "out", 100_000, "partial", today(), "مية دينار", paid=40_000, owed=60_000,
            cp="Fournisseur Ali")]).json()
    assert codes(d["entries"][0]) == []
    batch = confirm(a, d, key="partial-key-1").json()["batch_id"]
    items = a.get(f"/api/v1/history?batch={batch}").json()["items"]
    inv = next(i for i in items if i["type"] == "invoice")
    assert inv["status"]["code"] == "partly_paid" and inv["outstanding_millimes"] == 60_000
    assert [i["amount_millimes"] for i in items if i["direction"] == "out"] == [40_000]
    mism = record(a, stub, "x", [act("Achat", "purchase", "out", 100_000, "partial", today(), "مية دينار",
                                     paid=40_000, owed=50_000)]).json()
    assert "partial_mismatch" in codes(mism["entries"][0])
    d2 = record(a, stub, "facture متاعي بمئتين دينار وما خلصتهاش", [
        act("Facture fournisseur", "purchase", "out", 200_000, "unpaid", today(), "مئتين دينار")]).json()
    b2 = confirm(a, d2, key="unpaid-key-1").json()["batch_id"]
    items2 = a.get(f"/api/v1/history?batch={b2}").json()["items"]
    assert [(i["type"], i["status"]["code"]) for i in items2] == [("invoice", "unpaid")]


def test_deposit_loan_and_savings_are_not_revenue_and_do_not_touch_the_wallet(client, stub):
    a = Api(client, MERCHANT_A)
    before = a.get(Q).json()["totals"]
    w0 = wallet(a)
    d = record(a, stub, "عطاني عربون خمسين دينار. تسلفت ميتين دينار. حطيت خمسين دينار في compte épargne", [
        act("Acompte client", "deposit", "in", 50_000, date=today(), phrase="خمسين دينار"),
        act("Emprunt", "loan", "in", 200_000, date=today(), phrase="ميتين دينار"),
        act("Épargne", "savings", "out", 50_000, date=today(), phrase="خمسين دينار"),
    ]).json()
    assert all(codes(e) == [] for e in d["entries"])  # payment kinds need no paid/unpaid answer
    batch = confirm(a, d, key="nonrev-key-1").json()["batch_id"]
    titles = sorted(i["title"] for i in a.get(f"/api/v1/history?batch={batch}").json()["items"])
    assert titles == ["Customer deposit", "Money borrowed", "To a savings account"]
    after = a.get(Q).json()["totals"]
    assert after["gross_revenue_millimes"] == before["gross_revenue_millimes"]
    assert after["cash_receipts_millimes"] == before["cash_receipts_millimes"]
    assert wallet(a) == w0


def test_supplier_payment_links_to_an_open_bill_only_when_chosen(client, stub):
    a = Api(client, MERCHANT_A)
    bill = record(a, stub, "x", [act("Facture", "purchase", "out", 200_000, "unpaid", today(), "ميتين دينار",
                                     cp="Fournisseur Ali")]).json()
    confirm(a, bill, key="bill-key-0001")
    d = record(a, stub, "خلصت fournisseur متاعي ثمانين دينار", [
        act("Paiement fournisseur", "supplier_payment", "out", 80_000, date=today(), phrase="ثمانين دينار",
            cp="Fournisseur Ali")]).json()
    e = d["entries"][0]
    options = e["obligations"]
    assert options and options[0]["outstanding_millimes"] == 200_000
    ok = confirm(a, d, key="link-key-0001", edits=[{"entry_id": e["entry_id"],
                                                    "link_obligation_id": options[0]["obligation_id"]}])
    assert ok.status_code == 200
    inv = next(i for i in a.get("/api/v1/history?view=documents").json()["items"] if i["type"] == "invoice")
    assert inv["status"]["code"] == "partly_paid" and inv["outstanding_millimes"] == 120_000


# ---------------------------------------------------------------- cross-source match, partial selection
def test_possible_duplicates_are_shown_and_entries_can_be_confirmed_separately(client, stub):
    a = Api(client, MERCHANT_A)
    a.post("/api/v1/ledger/entries", {"entry_date": today(), "kind": "sale", "amount_millimes": 300_000,
                                      "description": "Market", "idempotency_key": "manual-dup-1"})
    d = record(a, stub, "x", [act("Vente", "sale", "in", 300_000, "paid", today(), "ثلاثمية دينار"),
                              act("Transport", "expense", "out", 20_000, "paid", today(), "عشرين دينار")]).json()
    sale, transport = d["entries"]
    assert sale["duplicates"] and sale["duplicates"][0]["amount_millimes"] == 300_000
    part = confirm(a, d, key="sep-key-0001", selected=[transport["entry_id"]]).json()
    assert part["status"] == "open" and part["pending"] == 1
    done = confirm(a, d, key="sep-key-0002", selected=[], removed=[sale["entry_id"]]).json()
    assert done["status"] == "confirmed" and done["batch_id"] is None
    assert [e["status"] for e in done["entries"]] == ["removed", "confirmed"]


# ---------------------------------------------------------------- ownership, roles, limits, cancel
def test_drafts_are_owner_only_and_cancel_drops_the_transcript(client, stub):
    a = Api(client, MERCHANT_A)
    b = Api(client, MERCHANT_B)
    d = record(a, stub, "بعت بعشرة دينار", [act("Vente", "sale", "in", 10_000, "paid", today(), "عشرة دينار")]).json()
    assert b.get(f"/api/v1/voice/drafts/{d['id']}").status_code == 404
    assert confirm(b, d).status_code == 404
    assert b.delete(f"/api/v1/voice/drafts/{d['id']}").status_code == 404
    assert a.get("/api/v1/voice/drafts").json()[0]["id"] == d["id"]
    assert a.delete(f"/api/v1/voice/drafts/{d['id']}").json()["status"] == "cancelled"
    after = a.get(f"/api/v1/voice/drafts/{d['id']}").json()
    assert after["transcript"] is None and after["entries"][0]["status"] == "removed"
    assert confirm(a, d, key="after-cancel").status_code == 409
    analyst = Api(client, "analyst@demo.inclusion.test")
    assert analyst.post("/api/v1/voice/extract", files={"audio": ("c.wav", wav(), "audio/wav")}).status_code == 403


def test_rate_limit_per_hour(client, stub):
    from app.core.config import get_settings

    a = Api(client, MERCHANT_A)
    s = get_settings()
    old = s.voice_rate_limit_per_hour
    s.voice_rate_limit_per_hour = 1
    try:
        assert record(a, stub, "x", []).status_code == 201
        assert record(a, stub, "x", []).status_code == 429
    finally:
        s.voice_rate_limit_per_hour = old

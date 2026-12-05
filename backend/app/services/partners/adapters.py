"""Partner provider interfaces and SIMULATED mock implementations.

FastAPI services call these adapters directly (no separate partner server, no
LLM tool calling). A future real integration implements the same abstract
interface with an ordinary REST client (authenticated, consented, read-only),
returns the same Pydantic page models, and is registered with environment="live".
Live adapters are disabled in Phase 1: no real partner API access is claimed.

Mock adapters serve synthetic fixture records filtered by the merchant reference
the *server* resolved from PartnerAccountLink; they never trust a client value.
"""

from __future__ import annotations

import base64
import json
from abc import ABC, abstractmethod
from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.core.errors import ProviderUnavailable, ValidationFailed
from app.services.partners.schemas import (
    DeliveryHistoryPage,
    DeliveryParcel,
    DeliverySettlement,
    DeliverySettlementPage,
    PartnerAttestation,
    PeriodCompleteness,
    RejectedRecord,
    SupplierInvoice,
    SupplierInvoicePage,
)

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "partners"
MAX_RANGE_DAYS = 731
MAX_PAGE = 500


def _check_range(date_from: date, date_to: date) -> None:
    if date_from > date_to:
        raise ValidationFailed("date_from must be on or before date_to")
    if (date_to - date_from).days > MAX_RANGE_DAYS:
        raise ValidationFailed(f"Date range exceeds {MAX_RANGE_DAYS} days")


def _encode_cursor(offset: int) -> str:
    return base64.urlsafe_b64encode(f"o:{offset}".encode()).decode()


def _decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        if not raw.startswith("o:"):
            raise ValueError
        offset = int(raw[2:])
        if offset < 0:
            raise ValueError
        return offset
    except (ValueError, UnicodeDecodeError):
        raise ValidationFailed("Invalid pagination cursor") from None


def _page(items: list, cursor: str | None, limit: int) -> tuple[list, str | None]:
    limit = max(1, min(limit, MAX_PAGE))
    start = _decode_cursor(cursor)
    chunk = items[start : start + limit]
    nxt = _encode_cursor(start + limit) if start + limit < len(items) else None
    return chunk, nxt


def _validate(model: type[BaseModel], raw: list[dict], ref_key: str):
    ok, rejected = [], []
    for i, rec in enumerate(raw):
        try:
            ok.append(model.model_validate(rec))
        except ValidationError as exc:
            rejected.append(RejectedRecord(index=i, reference=str(rec.get(ref_key)) if isinstance(rec, dict) else None,
                                           error=exc.errors(include_url=False)[0]["msg"]))
    return ok, rejected


class DeliveryPartnerAdapter(ABC):
    partner_id: str
    simulated: bool

    @abstractmethod
    def get_delivery_history(self, merchant_ref: str, date_from: date, date_to: date,
                             cursor: str | None = None, limit: int = 200) -> DeliveryHistoryPage: ...

    @abstractmethod
    def get_delivery_settlements(self, merchant_ref: str, date_from: date, date_to: date,
                                 cursor: str | None = None, limit: int = 200) -> DeliverySettlementPage: ...

    @abstractmethod
    def get_partner_attestation(self, merchant_ref: str, date_from: date, date_to: date) -> PartnerAttestation: ...


class SupplierPartnerAdapter(ABC):
    partner_id: str
    simulated: bool

    @abstractmethod
    def get_supplier_invoices(self, merchant_ref: str, date_from: date, date_to: date,
                              cursor: str | None = None, limit: int = 200) -> SupplierInvoicePage: ...


@lru_cache(maxsize=8)
def _load_fixture(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


class MockDeliveryAdapter(DeliveryPartnerAdapter):
    """SIMULATED courier (cash-on-delivery) backed by synthetic JSON fixtures."""

    simulated = True

    def __init__(self, partner_id: str, fixture: Path | None = None, available: bool = True):
        self.partner_id = partner_id
        self.fixture = fixture or FIXTURES / "mock_delivery_records.json"
        self.available = available

    def _data(self) -> dict:
        if not self.available:
            raise ProviderUnavailable(f"Simulated partner {self.partner_id} is unavailable; retry later")
        return _load_fixture(str(self.fixture))

    def _cutoff(self, data: dict) -> date:
        return date.fromisoformat(data["data_cutoff"])

    def get_delivery_history(self, merchant_ref, date_from, date_to, cursor=None, limit=200):
        _check_range(date_from, date_to)
        data = self._data()
        raw = [p for p in data["parcels"]
               if isinstance(p, dict) and p.get("merchant_ref") == merchant_ref
               and p.get("provider_id") == self.partner_id
               and date_from.isoformat() <= str(p.get("order_date")) <= date_to.isoformat()]
        chunk, nxt = _page(raw, cursor, limit)
        ok, rejected = _validate(DeliveryParcel, chunk, "parcel_id")
        cutoff = self._cutoff(data)
        return DeliveryHistoryPage(
            records=ok, rejected=rejected, next_cursor=nxt, simulated=True,
            period=PeriodCompleteness(
                date_from=date_from, date_to=min(date_to, cutoff),
                completeness="complete" if date_to <= cutoff else "partial",
                note="SIMULATED partner: all parcels for this merchant reference in the period"),
        )

    def get_delivery_settlements(self, merchant_ref, date_from, date_to, cursor=None, limit=200):
        _check_range(date_from, date_to)
        data = self._data()
        raw = [s for s in data["settlements"]
               if isinstance(s, dict) and s.get("merchant_ref") == merchant_ref
               and s.get("provider_id") == self.partner_id
               and date_from.isoformat() <= str(s.get("settlement_date")) <= date_to.isoformat()]
        chunk, nxt = _page(raw, cursor, limit)
        ok, rejected = _validate(DeliverySettlement, chunk, "settlement_ref")
        cutoff = self._cutoff(data)
        return DeliverySettlementPage(
            records=ok, rejected=rejected, next_cursor=nxt, simulated=True,
            period=PeriodCompleteness(date_from=date_from, date_to=min(date_to, cutoff),
                                      completeness="complete" if date_to <= cutoff else "partial",
                                      note="SIMULATED payout batches"),
        )

    def get_partner_attestation(self, merchant_ref, date_from, date_to):
        _check_range(date_from, date_to)
        data = self._data()
        parcels = [p for p in data["parcels"] if p.get("merchant_ref") == merchant_ref
                   and date_from.isoformat() <= str(p.get("order_date")) <= date_to.isoformat()]
        settlements = [s for s in data["settlements"] if s.get("merchant_ref") == merchant_ref
                       and date_from.isoformat() <= str(s.get("settlement_date")) <= date_to.isoformat()]
        delivered = [p for p in parcels if p.get("status") == "delivered"]
        return PartnerAttestation(
            provider_id=self.partner_id, merchant_ref=merchant_ref,
            issuer_name="Synthetic Delivery Express (SIMULATED)",
            statement_ref=f"ATT-{self.partner_id}-{merchant_ref}-{date_from:%Y%m%d}-{date_to:%Y%m%d}",
            period_from=date_from, period_to=date_to, simulated=True,
            metrics={
                "parcels": len(parcels),
                "delivered_parcels": len(delivered),
                "cod_delivered_millimes": sum(int(p["cod_millimes"]) for p in delivered),
                "payouts_millimes": sum(int(s["settlement_millimes"]) for s in settlements),
                "payout_batches": len(settlements),
            },
        )


class MockSupplierAdapter(SupplierPartnerAdapter):
    """SIMULATED supplier/distributor backed by synthetic JSON fixtures."""

    simulated = True

    def __init__(self, partner_id: str, fixture: Path | None = None, available: bool = True):
        self.partner_id = partner_id
        self.fixture = fixture or FIXTURES / "mock_supplier_records.json"
        self.available = available

    def get_supplier_invoices(self, merchant_ref, date_from, date_to, cursor=None, limit=200):
        _check_range(date_from, date_to)
        if not self.available:
            raise ProviderUnavailable(f"Simulated partner {self.partner_id} is unavailable; retry later")
        data = _load_fixture(str(self.fixture))
        raw = [i for i in data["invoices"]
               if isinstance(i, dict) and i.get("merchant_ref") == merchant_ref
               and i.get("provider_id") == self.partner_id
               and date_from.isoformat() <= str(i.get("invoice_date")) <= date_to.isoformat()]
        chunk, nxt = _page(raw, cursor, limit)
        ok, rejected = _validate(SupplierInvoice, chunk, "invoice_id")
        cutoff = date.fromisoformat(data["data_cutoff"])
        return SupplierInvoicePage(
            records=ok, rejected=rejected, next_cursor=nxt, simulated=True,
            period=PeriodCompleteness(date_from=date_from, date_to=min(date_to, cutoff),
                                      completeness="complete" if date_to <= cutoff else "partial",
                                      note="SIMULATED supplier: invoices and payment allocations"),
        )

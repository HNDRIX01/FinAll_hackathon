"""Strict Pydantic contracts for structured partner records.

The same models validate records from the mock adapters and, later, from real REST
adapters. Unknown fields are rejected; money is integer millimes only."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Millimes = Annotated[int, Field(strict=True, ge=0)]
Ref = Annotated[str, Field(min_length=1, max_length=120)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PeriodCompleteness(_Strict):
    date_from: date
    date_to: date
    completeness: Literal["complete", "partial", "unknown"]
    note: str = ""


class DeliveryParcel(_Strict):
    provider_id: Ref
    merchant_ref: Ref
    parcel_id: Ref
    order_date: date
    delivered_date: date | None = None
    status: Literal["delivered", "returned", "in_transit"]
    cod_millimes: Millimes
    fee_millimes: Millimes
    refund_millimes: Millimes = 0
    settlement_ref: str | None = None
    currency: Literal["TND"]

    @model_validator(mode="after")
    def _check(self):
        if self.status == "delivered" and self.delivered_date is None:
            raise ValueError("delivered parcel requires delivered_date")
        if self.status != "delivered" and self.delivered_date is not None:
            raise ValueError("only delivered parcels may have delivered_date")
        if self.delivered_date and self.delivered_date < self.order_date:
            raise ValueError("delivered_date precedes order_date")
        return self


class DeliverySettlement(_Strict):
    provider_id: Ref
    merchant_ref: Ref
    settlement_ref: Ref
    settlement_date: date
    settlement_millimes: Annotated[int, Field(strict=True)]  # can be negative if fees exceed COD
    parcel_ids: list[Ref]
    currency: Literal["TND"]


class SupplierPayment(_Strict):
    payment_ref: Ref
    paid_date: date
    amount_millimes: Annotated[int, Field(strict=True, gt=0)]


class SupplierInvoice(_Strict):
    provider_id: Ref
    merchant_ref: Ref
    invoice_id: Ref
    invoice_date: date
    due_date: date | None
    total_millimes: Annotated[int, Field(strict=True, gt=0)]
    currency: Literal["TND"]
    payments: list[SupplierPayment] = []
    status: Literal["open", "partial", "paid"]
    outstanding_millimes: Millimes

    @model_validator(mode="after")
    def _check(self):
        paid = sum(p.amount_millimes for p in self.payments)
        if self.outstanding_millimes != max(self.total_millimes - paid, 0):
            raise ValueError("outstanding_millimes inconsistent with payments")
        if self.due_date and self.due_date < self.invoice_date:
            raise ValueError("due_date precedes invoice_date")
        return self


class RejectedRecord(_Strict):
    index: int
    reference: str | None
    error: str


class DeliveryHistoryPage(_Strict):
    records: list[DeliveryParcel]
    rejected: list[RejectedRecord] = []
    next_cursor: str | None
    period: PeriodCompleteness
    simulated: bool


class DeliverySettlementPage(_Strict):
    records: list[DeliverySettlement]
    rejected: list[RejectedRecord] = []
    next_cursor: str | None
    period: PeriodCompleteness
    simulated: bool


class SupplierInvoicePage(_Strict):
    records: list[SupplierInvoice]
    rejected: list[RejectedRecord] = []
    next_cursor: str | None
    period: PeriodCompleteness
    simulated: bool


class PartnerAttestation(_Strict):
    """Aggregate statement: totals only, never expanded into transaction lines."""

    provider_id: str
    merchant_ref: str
    issuer_name: str
    statement_ref: str
    period_from: date
    period_to: date
    metrics: dict[str, int]
    simulated: bool

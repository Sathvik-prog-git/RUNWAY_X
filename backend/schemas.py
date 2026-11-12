"""Pydantic models for transactions. Field names match frontend/src/utils/transactionUtils.js."""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

TxType = Literal["Incoming", "Outgoing"]
TxStatus = Literal["Paid", "Pending", "Overdue"]


class TransactionIn(BaseModel):
    transactionId: str = Field(min_length=1, max_length=64)
    party: str = Field(min_length=1, max_length=200)
    type: TxType
    amount: float = Field(gt=0)
    invoiceDate: date
    dueDate: date
    paymentDate: Optional[date] = None
    status: Optional[TxStatus] = None

    @field_validator("transactionId", "party")
    @classmethod
    def strip_and_require(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be empty")
        return v

    @field_validator("amount")
    @classmethod
    def round_money(cls, v: float) -> float:
        return round(v, 2)

    @model_validator(mode="after")
    def check_dates_and_status(self):
        if self.dueDate < self.invoiceDate:
            raise ValueError("dueDate is before invoiceDate")
        if self.status == "Paid" and self.paymentDate is None:
            raise ValueError("status is Paid but paymentDate is empty")
        if self.status is not None and self.status != "Paid" and self.paymentDate is not None:
            raise ValueError(f"paymentDate is set but status is {self.status}")
        return self


class Transaction(TransactionIn):
    """Stored/returned transaction with a resolved status."""
    status: TxStatus


class ImportRequest(BaseModel):
    transactions: list[TransactionIn] = Field(min_length=1, max_length=5000)


class ImportResult(BaseModel):
    imported: int
    skipped: int


InterventionKind = Literal["collect_earlier", "partial_payment", "delay_supplier"]


class Intervention(BaseModel):
    """A simulated action. Nothing is applied to stored data."""
    kind: InterventionKind
    transactionId: str = Field(min_length=1)
    days: int = Field(ge=0, le=365)
    percent: Optional[float] = Field(default=None, gt=0, lt=100)

    @model_validator(mode="after")
    def check_fields(self):
        if self.kind == "partial_payment" and self.percent is None:
            raise ValueError("partial_payment needs percent (between 0 and 100)")
        if self.kind != "partial_payment" and self.percent is not None:
            raise ValueError("percent is only valid for partial_payment")
        if self.kind in ("collect_earlier", "delay_supplier") and self.days < 1:
            raise ValueError(f"{self.kind} needs days >= 1")
        return self


class SimulateRequest(BaseModel):
    days: int = Field(default=30, ge=1, le=365)
    interventions: list[Intervention] = Field(default_factory=list, max_length=10)


class OpeningBalanceIn(BaseModel):
    amount: float = Field(description="Cash on hand at the start of today, INR (may be negative)")


class OpeningBalance(BaseModel):
    amount: Optional[float]
    isSet: bool

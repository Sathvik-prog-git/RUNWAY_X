"""Pydantic request/response models shared across RUNWAY X backend modules.

Combines authentication/registration models (from origin/main) with financial transaction,
opening-balance, simulation, and dashboard models.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

import registration

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
TxType = Literal["Incoming", "Outgoing"]
TxStatus = Literal["Paid", "Pending", "Overdue"]
InterventionKind = Literal["collect_earlier", "partial_payment", "delay_supplier"]


def _round_money(value: float | Decimal) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def normalize_email(raw: str) -> str:
    """Trim, lower-case and validate an email address. Raises ValueError if it is not valid."""
    email = raw.strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise ValueError("Enter a valid email address.")
    return email


# ── Authentication & Registration ────────────────────────────────────────────

class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=1024)  # not trimmed: spaces may be part of a password
    remember: bool = False

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str) -> str:
        return normalize_email(value)


class RegisterRequest(BaseModel):
    """Public company registration. `extra="forbid"` blocks mass assignment (role, company_id, etc.)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(max_length=200)
    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)
    confirm_password: str = Field(max_length=1024)
    company_name: str = Field(max_length=300)
    phone: str = Field(max_length=40)
    gstin: str | None = Field(default=None, max_length=40)

    @field_validator("full_name")
    @classmethod
    def _full_name(cls, value: str) -> str:
        return registration.normalize_full_name(value)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("password")
    @classmethod
    def _password(cls, value: str, info: ValidationInfo) -> str:
        problem = registration.check_password(value, info.data.get("email", ""), info.data.get("full_name", ""))
        if problem:
            raise ValueError(problem)
        return value

    @field_validator("confirm_password")
    @classmethod
    def _confirm(cls, value: str, info: ValidationInfo) -> str:
        if "password" in info.data and value != info.data["password"]:
            raise ValueError("The two passwords do not match.")
        return value

    @field_validator("company_name")
    @classmethod
    def _company(cls, value: str) -> str:
        return registration.normalize_company_name(value)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return registration.normalize_indian_mobile(value)

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, value: str | None) -> str | None:
        return registration.normalize_gstin(value)


# ── Transactions & CSV Import ────────────────────────────────────────────────

class TransactionIn(BaseModel):
    transactionId: str = Field(min_length=1, max_length=64)
    party: str = Field(min_length=1, max_length=200)
    type: TxType
    amount: float = Field(gt=0, lt=1_000_000_000_000)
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
        return _round_money(v)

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


class TransactionPage(BaseModel):
    items: list[Transaction]
    total: int
    page: int
    pageSize: int
    totalPages: int


class ImportRequest(BaseModel):
    transactions: list[TransactionIn] = Field(min_length=1, max_length=5000)


class ImportResult(BaseModel):
    imported: int
    skipped: int


# ── Opening Balance & Simulation ─────────────────────────────────────────────

class Intervention(BaseModel):
    """A simulated action. Nothing is applied to stored data."""
    kind: InterventionKind
    transactionId: str = Field(min_length=1, max_length=64)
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
    usePredictions: bool = False


class OpeningBalanceIn(BaseModel):
    amount: float = Field(gt=-1_000_000_000_000, lt=1_000_000_000_000, description="Cash on hand at start of today, INR")

    @field_validator("amount")
    @classmethod
    def round_money(cls, v: float) -> float:
        return _round_money(v)


class OpeningBalance(BaseModel):
    amount: Optional[float]
    isSet: bool

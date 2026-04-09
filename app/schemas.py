from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str | None = None
    quantity: float | None = None
    unit_price: float | None = None
    line_total: float | None = None
    date: str | None = None


class IdentityExtraction(BaseModel):
    patient_name: str | None = None
    date_of_birth: str | None = None
    id_numbers: list[dict[str, str | None]] = Field(default_factory=list)
    policy_number: str | None = None
    member_id: str | None = None
    insurer_name: str | None = None
    bank_account_number: str | None = None
    ifsc_code: str | None = None
    source_pages: list[int] = Field(default_factory=list)


class DischargeExtraction(BaseModel):
    diagnoses: list[str] = Field(default_factory=list)
    admission_date: str | None = None
    discharge_date: str | None = None
    treating_physicians: list[str] = Field(default_factory=list)
    hospital_name: str | None = None
    source_pages: list[int] = Field(default_factory=list)


class ItemizedBillExtraction(BaseModel):
    currency: str = "INR"
    items: list[LineItem] = Field(default_factory=list)
    computed_total_amount: float = 0.0
    reported_total_amount: float | None = None
    source_pages: list[int] = Field(default_factory=list)


class SegregationSummary(BaseModel):
    page_classifications: list[dict[str, Any]] = Field(default_factory=list)
    routed_pages: dict[str, Any] = Field(default_factory=dict)
    doc_type_counts: dict[str, int] = Field(default_factory=dict)


class ProcessOutput(BaseModel):
    claim_id: str
    segregation: SegregationSummary
    extractions: dict[str, Any]
    meta: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: str = "ok"
    timestamp: datetime

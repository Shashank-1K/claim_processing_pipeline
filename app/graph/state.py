from __future__ import annotations

from typing import Any, TypedDict


class ClaimState(TypedDict, total=False):
    claim_id: str
    pdf_path: str
    pages: list[dict[str, Any]]

    page_classifications: list[dict[str, Any]]
    routed_pages: dict[str, Any]

    id_extraction: dict[str, Any]
    discharge_extraction: dict[str, Any]
    itemized_bill_extraction: dict[str, Any]

    final_output: dict[str, Any]
    errors: list[str]

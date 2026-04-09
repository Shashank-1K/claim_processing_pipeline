from __future__ import annotations

import asyncio
from typing import Any

from app.constants import AGENT_PAGE_ROUTING, DOC_TYPES
from app.llm.groq_client import RotatingGroqClient


_DOC_TYPE_ALIASES = {
    "claim_form": "claim_forms",
    "claim_forms": "claim_forms",
    "bank_details": "cheque_or_bank_details",
    "cheque_or_bank_details": "cheque_or_bank_details",
    "identity": "identity_document",
    "identity_document": "identity_document",
    "id_proof": "identity_document",
    "itemized_bill": "itemized_bill",
    "discharge_summary": "discharge_summary",
    "prescription": "prescription",
    "investigation_report": "investigation_report",
    "cash_receipt": "cash_receipt",
    "other": "other",
}

SYSTEM_PROMPT = """
You are a medical claims document page classifier.
You must classify each page into exactly one of the allowed document types.
Always return strict JSON only.
""".strip()

USER_PROMPT_TEMPLATE = """
Classify this page into one document type from:
- claim_forms
- cheque_or_bank_details
- identity_document
- itemized_bill
- discharge_summary
- prescription
- investigation_report
- cash_receipt
- other

Page number: {page_number}

Rules:
- Choose the best single label.
- If uncertain, return "other".
- Confidence must be a number between 0 and 1.

Return JSON with exactly:
{{
  "doc_type": "one_of_allowed_values",
  "confidence": 0.0,
  "reason": "short explanation"
}}
""".strip()


class SegregatorAgent:
    def __init__(
        self,
        llm: RotatingGroqClient,
        model: str,
        max_page_concurrency: int = 4,
    ) -> None:
        self._llm = llm
        self._model = model
        self._max_page_concurrency = max(max_page_concurrency, 1)

    async def run(self, pages: list[dict[str, Any]]) -> dict[str, Any]:
        semaphore = asyncio.Semaphore(self._max_page_concurrency)

        async def classify_page(page: dict[str, Any]) -> dict[str, Any]:
            async with semaphore:
                return await self._classify_page(page)

        classifications = await asyncio.gather(*(classify_page(page) for page in pages))
        classifications.sort(key=lambda row: row["page_number"])

        by_doc_type = {doc_type: [] for doc_type in DOC_TYPES}
        for row in classifications:
            by_doc_type[row["doc_type"]].append(row["page_number"])

        routed_pages = {
            "by_doc_type": by_doc_type,
            "id_agent_pages": sorted(
                {
                    page
                    for doc_type in AGENT_PAGE_ROUTING["id_agent"]
                    for page in by_doc_type.get(doc_type, [])
                }
            ),
            "discharge_summary_agent_pages": sorted(
                {
                    page
                    for doc_type in AGENT_PAGE_ROUTING["discharge_summary_agent"]
                    for page in by_doc_type.get(doc_type, [])
                }
            ),
            "itemized_bill_agent_pages": sorted(
                {
                    page
                    for doc_type in AGENT_PAGE_ROUTING["itemized_bill_agent"]
                    for page in by_doc_type.get(doc_type, [])
                }
            ),
        }

        return {
            "page_classifications": classifications,
            "routed_pages": routed_pages,
        }

    async def _classify_page(self, page: dict[str, Any]) -> dict[str, Any]:
        page_number = int(page["page_number"])
        prompt = USER_PROMPT_TEMPLATE.format(page_number=page_number)
        extracted_text_hint = str(page.get("extracted_text", "")).strip()

        try:
            messages = self._llm.build_vision_messages(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=prompt,
                image_paths=[str(page["image_path"])],
                extracted_text_hint=extracted_text_hint,
            )
            result = await self._llm.chat_json(
                model=self._model,
                messages=messages,
                max_tokens=300,
                temperature=0.0,
            )

            raw_doc_type = str(result.get("doc_type", "other")).strip().lower()
            doc_type = _DOC_TYPE_ALIASES.get(raw_doc_type, "other")
            if doc_type not in DOC_TYPES:
                doc_type = "other"

            confidence_raw = result.get("confidence", 0.0)
            try:
                confidence = max(0.0, min(float(confidence_raw), 1.0))
            except (TypeError, ValueError):
                confidence = 0.0

            reason = str(result.get("reason", "")).strip()[:300]
            return {
                "page_number": page_number,
                "doc_type": doc_type,
                "confidence": confidence,
                "reason": reason,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "page_number": page_number,
                "doc_type": "other",
                "confidence": 0.0,
                "reason": f"classification_failed: {exc.__class__.__name__}",
            }

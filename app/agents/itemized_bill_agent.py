from __future__ import annotations

from typing import Any

from app.constants import EMPTY_ITEMIZED_RESULT
from app.llm.groq_client import RotatingGroqClient
from app.utils.json_utils import to_float
from app.utils.pdf_utils import chunked

SYSTEM_PROMPT = """
You are an insurance claims itemized bill extractor.
Extract line items and totals strictly from the provided bill/receipt pages.
Return strict JSON only.
""".strip()

USER_PROMPT = """
Extract itemized billing details.

Return JSON with exactly:
{
  "currency": "INR",
  "reported_total_amount": null,
  "items": [
    {
      "description": null,
      "quantity": null,
      "unit_price": null,
      "line_total": null,
      "date": null
    }
  ]
}

Rules:
- Include each visible line item.
- Keep numeric fields as numbers if possible.
- Do not hallucinate missing values.
""".strip()


class ItemizedBillAgent:
    def __init__(self, llm: RotatingGroqClient, model: str, chunk_size: int = 2) -> None:
        self._llm = llm
        self._model = model
        self._chunk_size = max(1, chunk_size)

    async def run(self, pages: list[dict[str, Any]]) -> dict[str, Any]:
        if not pages:
            return dict(EMPTY_ITEMIZED_RESULT)

        partials: list[dict[str, Any]] = []
        for page_chunk in chunked(pages, self._chunk_size):
            image_paths = [str(page["image_path"]) for page in page_chunk]
            text_hint = "\n".join(
                f"Page {page['page_number']} OCR/Text: {str(page.get('extracted_text', ''))[:1200]}"
                for page in page_chunk
            )
            messages = self._llm.build_vision_messages(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=USER_PROMPT,
                image_paths=image_paths,
                extracted_text_hint=text_hint,
            )
            try:
                partial = await self._llm.chat_json(
                    model=self._model,
                    messages=messages,
                    max_tokens=1400,
                    temperature=0.0,
                )
                partials.append(partial)
            except Exception:
                continue

        merged = _merge_itemized_results(partials)
        merged["source_pages"] = sorted(int(page["page_number"]) for page in pages)
        return merged


def _merge_itemized_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    merged = dict(EMPTY_ITEMIZED_RESULT)
    all_items: list[dict[str, Any]] = []
    reported_total_amount: float | None = None

    for result in results:
        currency = str(result.get("currency") or "").strip()
        if currency and merged["currency"] == "INR":
            merged["currency"] = currency

        if reported_total_amount is None:
            reported_total_amount = to_float(result.get("reported_total_amount"))

        raw_items = result.get("items", [])
        if not isinstance(raw_items, list):
            continue
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            normalized = _normalize_item(item)
            if normalized["description"] or normalized["line_total"] is not None:
                all_items.append(normalized)

    seen = set()
    deduped: list[dict[str, Any]] = []
    for item in all_items:
        key = (
            item.get("description"),
            item.get("quantity"),
            item.get("unit_price"),
            item.get("line_total"),
            item.get("date"),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)

    computed_total = 0.0
    for item in deduped:
        line_total = item.get("line_total")
        if line_total is not None:
            computed_total += float(line_total)
            continue
        quantity = item.get("quantity")
        unit_price = item.get("unit_price")
        if quantity is not None and unit_price is not None:
            computed_total += float(quantity) * float(unit_price)

    merged["items"] = deduped
    merged["reported_total_amount"] = reported_total_amount
    merged["computed_total_amount"] = round(computed_total, 2)
    return merged


def _normalize_item(item: dict[str, Any]) -> dict[str, Any]:
    description = str(item.get("description") or "").strip() or None
    quantity = to_float(item.get("quantity"))
    unit_price = to_float(item.get("unit_price"))
    line_total = to_float(item.get("line_total"))
    date = str(item.get("date") or "").strip() or None

    return {
        "description": description,
        "quantity": quantity,
        "unit_price": unit_price,
        "line_total": line_total,
        "date": date,
    }

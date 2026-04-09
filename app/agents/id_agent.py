from __future__ import annotations

from typing import Any

from app.constants import EMPTY_ID_RESULT
from app.llm.groq_client import RotatingGroqClient
from app.utils.pdf_utils import chunked

SYSTEM_PROMPT = """
You are an insurance claims identity extractor.
Extract only information visible in the provided pages.
If a field is not present, return null for scalar fields and [] for array fields.
Return strict JSON only.
""".strip()

USER_PROMPT = """
Extract identity and policy information from these claim pages.

Return JSON with exactly:
{
  "patient_name": null,
  "date_of_birth": null,
  "id_numbers": [{"type": null, "value": null}],
  "policy_number": null,
  "member_id": null,
  "insurer_name": null,
  "bank_account_number": null,
  "ifsc_code": null
}

Rules:
- Keep original values as they appear.
- Do not invent or infer missing values.
""".strip()


class IDAgent:
    def __init__(self, llm: RotatingGroqClient, model: str, chunk_size: int = 2) -> None:
        self._llm = llm
        self._model = model
        self._chunk_size = max(1, chunk_size)

    async def run(self, pages: list[dict[str, Any]]) -> dict[str, Any]:
        if not pages:
            return dict(EMPTY_ID_RESULT)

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
                    max_tokens=900,
                    temperature=0.0,
                )
                partials.append(partial)
            except Exception:
                # Continue processing remaining chunks even if one chunk fails.
                continue

        merged = _merge_identity_results(partials)
        merged["source_pages"] = sorted(int(page["page_number"]) for page in pages)
        return merged


def _merge_identity_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    merged = dict(EMPTY_ID_RESULT)
    id_numbers: list[dict[str, str | None]] = []

    def first_non_empty(current: Any, incoming: Any) -> Any:
        if current not in (None, "", []):
            return current
        if incoming in ("", [], {}):
            return None
        return incoming

    for result in results:
        merged["patient_name"] = first_non_empty(merged["patient_name"], result.get("patient_name"))
        merged["date_of_birth"] = first_non_empty(merged["date_of_birth"], result.get("date_of_birth"))
        merged["policy_number"] = first_non_empty(merged["policy_number"], result.get("policy_number"))
        merged["member_id"] = first_non_empty(merged["member_id"], result.get("member_id"))
        merged["insurer_name"] = first_non_empty(merged["insurer_name"], result.get("insurer_name"))
        merged["bank_account_number"] = first_non_empty(
            merged["bank_account_number"],
            result.get("bank_account_number"),
        )
        merged["ifsc_code"] = first_non_empty(merged["ifsc_code"], result.get("ifsc_code"))

        raw_numbers = result.get("id_numbers", [])
        if isinstance(raw_numbers, list):
            for entry in raw_numbers:
                if not isinstance(entry, dict):
                    continue
                id_type = str(entry.get("type") or "").strip() or None
                value = str(entry.get("value") or "").strip() or None
                if not value:
                    continue
                id_numbers.append({"type": id_type, "value": value})

    seen = set()
    deduped: list[dict[str, str | None]] = []
    for entry in id_numbers:
        key = (entry.get("type"), entry.get("value"))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(entry)

    merged["id_numbers"] = deduped
    return merged

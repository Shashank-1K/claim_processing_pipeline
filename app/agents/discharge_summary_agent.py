from __future__ import annotations

from typing import Any

from app.constants import EMPTY_DISCHARGE_RESULT
from app.llm.groq_client import RotatingGroqClient
from app.utils.pdf_utils import chunked

SYSTEM_PROMPT = """
You are an insurance claims discharge-summary extractor.
Extract only details explicitly visible in the provided pages.
Return strict JSON only.
""".strip()

USER_PROMPT = """
Extract discharge-related data from these pages.

Return JSON with exactly:
{
  "diagnoses": [],
  "admission_date": null,
  "discharge_date": null,
  "treating_physicians": [],
  "hospital_name": null
}

Rules:
- diagnosis list can contain multiple entries.
- If not available, keep null/empty values.
- Do not infer missing dates.
""".strip()


class DischargeSummaryAgent:
    def __init__(self, llm: RotatingGroqClient, model: str, chunk_size: int = 3) -> None:
        self._llm = llm
        self._model = model
        self._chunk_size = max(1, chunk_size)

    async def run(self, pages: list[dict[str, Any]]) -> dict[str, Any]:
        if not pages:
            return dict(EMPTY_DISCHARGE_RESULT)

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
                continue

        merged = _merge_discharge_results(partials)
        merged["source_pages"] = sorted(int(page["page_number"]) for page in pages)
        return merged


def _merge_discharge_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    merged = dict(EMPTY_DISCHARGE_RESULT)
    diagnoses: list[str] = []
    physicians: list[str] = []

    def first_non_empty(current: Any, incoming: Any) -> Any:
        if current not in (None, "", []):
            return current
        if incoming in ("", [], {}):
            return None
        return incoming

    for result in results:
        merged["admission_date"] = first_non_empty(merged["admission_date"], result.get("admission_date"))
        merged["discharge_date"] = first_non_empty(merged["discharge_date"], result.get("discharge_date"))
        merged["hospital_name"] = first_non_empty(merged["hospital_name"], result.get("hospital_name"))

        raw_diagnoses = result.get("diagnoses", [])
        if isinstance(raw_diagnoses, list):
            diagnoses.extend(str(item).strip() for item in raw_diagnoses if str(item).strip())

        raw_physicians = result.get("treating_physicians", [])
        if isinstance(raw_physicians, list):
            physicians.extend(str(item).strip() for item in raw_physicians if str(item).strip())

    merged["diagnoses"] = sorted(set(diagnoses))
    merged["treating_physicians"] = sorted(set(physicians))
    return merged

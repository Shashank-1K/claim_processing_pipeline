from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from app.agents.discharge_summary_agent import DischargeSummaryAgent
from app.agents.id_agent import IDAgent
from app.agents.itemized_bill_agent import ItemizedBillAgent
from app.agents.segregator import SegregatorAgent
from app.config import Settings
from app.graph.state import ClaimState
from app.graph.workflow import build_claim_graph
from app.llm.groq_client import RotatingGroqClient
from app.utils.pdf_utils import render_pdf_pages


class ClaimPipelineService:
    def __init__(self, settings: Settings) -> None:
        if not settings.resolved_api_keys:
            raise ValueError("Missing Groq API key(s). Set GROQ_API_KEYS or GROQ_API_KEY.")

        self._settings = settings
        self._llm = RotatingGroqClient(
            api_keys=settings.resolved_api_keys,
            base_url=settings.groq_base_url,
            max_retries=settings.max_llm_retries,
        )

        self._segregator = SegregatorAgent(
            llm=self._llm,
            model=settings.groq_segregator_model,
            max_page_concurrency=settings.max_page_concurrency,
        )
        self._id_agent = IDAgent(
            llm=self._llm,
            model=settings.groq_extraction_model,
            chunk_size=settings.chunk_size_id_agent,
        )
        self._discharge_agent = DischargeSummaryAgent(
            llm=self._llm,
            model=settings.groq_extraction_model,
            chunk_size=settings.chunk_size_discharge_agent,
        )
        self._itemized_agent = ItemizedBillAgent(
            llm=self._llm,
            model=settings.groq_extraction_model,
            chunk_size=settings.chunk_size_itemized_agent,
        )

        self._graph = build_claim_graph(self)

    async def process_claim(self, claim_id: str, pdf_path: str | Path) -> dict[str, Any]:
        path = Path(pdf_path)
        if not path.exists():
            raise FileNotFoundError(f"File does not exist: {path}")

        with TemporaryDirectory(prefix=f"claim_{claim_id}_") as tmp_dir:
            page_image_dir = Path(tmp_dir) / "pages"
            pages = render_pdf_pages(path, page_image_dir, dpi=self._settings.page_render_dpi)

            initial_state: ClaimState = {
                "claim_id": claim_id,
                "pdf_path": str(path),
                "pages": pages,
                "errors": [],
            }
            final_state = await self._graph.ainvoke(initial_state)
            return dict(final_state.get("final_output", {}))

    async def segregator_node(self, state: ClaimState) -> ClaimState:
        pages = state.get("pages", [])
        result = await self._segregator.run(pages)
        return {
            "page_classifications": result["page_classifications"],
            "routed_pages": result["routed_pages"],
        }

    async def id_agent_node(self, state: ClaimState) -> ClaimState:
        selected_pages = _select_pages_for_agent(state, "id_agent_pages")
        result = await self._id_agent.run(selected_pages)
        return {"id_extraction": result}

    async def discharge_summary_agent_node(self, state: ClaimState) -> ClaimState:
        selected_pages = _select_pages_for_agent(state, "discharge_summary_agent_pages")
        result = await self._discharge_agent.run(selected_pages)
        return {"discharge_extraction": result}

    async def itemized_bill_agent_node(self, state: ClaimState) -> ClaimState:
        selected_pages = _select_pages_for_agent(state, "itemized_bill_agent_pages")
        result = await self._itemized_agent.run(selected_pages)
        return {"itemized_bill_extraction": result}

    async def aggregator_node(self, state: ClaimState) -> ClaimState:
        classifications = state.get("page_classifications", [])
        counts = Counter(item.get("doc_type", "other") for item in classifications)

        final_output = {
            "claim_id": state.get("claim_id"),
            "segregation": {
                "page_classifications": classifications,
                "routed_pages": state.get("routed_pages", {}),
                "doc_type_counts": dict(counts),
            },
            "extractions": {
                "identity": state.get("id_extraction", {}),
                "discharge_summary": state.get("discharge_extraction", {}),
                "itemized_bill": state.get("itemized_bill_extraction", {}),
            },
            "meta": {
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "workflow": "START -> segregator -> [id_agent, discharge_summary_agent, itemized_bill_agent] -> aggregator -> END",
                "total_pages": len(state.get("pages", [])),
                "models": {
                    "segregator_model": self._settings.groq_segregator_model,
                    "extraction_model": self._settings.groq_extraction_model,
                },
            },
        }
        return {"final_output": final_output}


def _select_pages_for_agent(state: ClaimState, route_key: str) -> list[dict[str, Any]]:
    pages = state.get("pages", [])
    page_map = {int(page["page_number"]): page for page in pages}
    routed_pages = state.get("routed_pages", {})
    selected_numbers = routed_pages.get(route_key, [])

    selected: list[dict[str, Any]] = []
    for number in selected_numbers:
        page = page_map.get(int(number))
        if page:
            selected.append(page)
    return selected

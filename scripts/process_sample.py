from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.config import get_settings
from app.services.claim_pipeline import ClaimPipelineService


async def main() -> None:
    settings = get_settings()
    service = ClaimPipelineService(settings)

    pdf_path = Path("final_image_protected.pdf")
    if not pdf_path.exists():
        raise FileNotFoundError(f"Sample file not found: {pdf_path}")

    output = await service.process_claim(claim_id="SAMPLE-CLAIM-001", pdf_path=pdf_path)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

from __future__ import annotations

import shutil
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from app.config import get_settings
from app.schemas import HealthResponse, ProcessOutput
from app.services.claim_pipeline import ClaimPipelineService


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not settings.resolved_api_keys:
        raise RuntimeError("Missing Groq API key(s). Set GROQ_API_KEYS or GROQ_API_KEY before starting.")

    app.state.settings = settings
    app.state.pipeline = ClaimPipelineService(settings)
    yield


app = FastAPI(
    title="Claim Processing Pipeline",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", timestamp=datetime.now(timezone.utc))


@app.post("/api/process", response_model=ProcessOutput)
async def process_claim(
    claim_id: str = Form(..., min_length=1),
    file: UploadFile = File(...),
) -> ProcessOutput:
    filename = file.filename or "claim.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    with TemporaryDirectory(prefix="claim_upload_") as temp_dir:
        upload_path = Path(temp_dir) / "uploaded_claim.pdf"
        with upload_path.open("wb") as output:
            shutil.copyfileobj(file.file, output)

        try:
            result = await app.state.pipeline.process_claim(claim_id=claim_id, pdf_path=upload_path)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=f"Claim processing failed: {exc}") from exc

    return ProcessOutput.model_validate(result)

# Claim Processing Pipeline (FastAPI + LangGraph)

This project implements a full claims-document processing API with an AI Segregator and 3 extraction agents using **LangGraph**.

## Implemented Workflow

`START -> Segregator Agent -> [ID Agent, Discharge Summary Agent, Itemized Bill Agent] -> Aggregator -> END`

The Segregator classifies each page into one of these 9 document types:

- `claim_forms`
- `cheque_or_bank_details`
- `identity_document`
- `itemized_bill`
- `discharge_summary`
- `prescription`
- `investigation_report`
- `cash_receipt`
- `other`

Only routed pages are passed to each extraction agent (no whole-PDF handoff to extraction nodes).

## Tech Stack

- FastAPI
- LangGraph
- Groq (OpenAI-compatible API)
- PyMuPDF (PDF page rendering)

## Project Structure

```text
app/
  agents/
    segregator.py
    id_agent.py
    discharge_summary_agent.py
    itemized_bill_agent.py
  graph/
    state.py
    workflow.py
  llm/
    groq_client.py
  services/
    claim_pipeline.py
  utils/
    pdf_utils.py
    json_utils.py
  config.py
  constants.py
  main.py
run.py
requirements.txt
.env.example
```

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create `.env` from `.env.example`.
4. Set your Groq key(s):

```env
GROQ_API_KEYS=key_1,key_2,key_3
```

The app supports key rotation across multiple Groq API keys for better resilience against rate limits.

## Run

```bash
python run.py
```

Server starts at `http://localhost:8000`.

## API

### POST `/api/process`

**Form-data**
- `claim_id` (string)
- `file` (PDF)

Example:

```bash
curl -X POST "http://localhost:8000/api/process" \
  -F "claim_id=CLAIM-001" \
  -F "file=@final_image_protected.pdf"
```

Response: JSON with segregation output, 3 agent extraction outputs, and metadata.

## Sample Output Shape

```json
{
  "claim_id": "CLAIM-001",
  "segregation": {
    "page_classifications": [],
    "routed_pages": {
      "by_doc_type": {},
      "id_agent_pages": [],
      "discharge_summary_agent_pages": [],
      "itemized_bill_agent_pages": []
    },
    "doc_type_counts": {}
  },
  "extractions": {
    "identity": {},
    "discharge_summary": {},
    "itemized_bill": {}
  },
  "meta": {
    "processed_at": "2026-01-01T00:00:00+00:00",
    "workflow": "START -> segregator -> [id_agent, discharge_summary_agent, itemized_bill_agent] -> aggregator -> END",
    "total_pages": 18,
    "models": {
      "segregator_model": "meta-llama/llama-4-scout-17b-16e-instruct",
      "extraction_model": "meta-llama/llama-4-scout-17b-16e-instruct"
    }
  }
}
```

## Notes on Scanned PDFs

Your sample `final_image_protected.pdf` appears image-only (no embedded text), so this implementation uses vision prompts (page images) to classify and extract data.

## Assignment Mapping

- `POST /api/process`: implemented
- Segregator AI node: implemented (9 doc types)
- 3 extraction nodes: implemented
- Aggregator: implemented
- Page-level routing (no full-PDF extraction input): implemented

## Optional Deployment

You can deploy to Render/Railway/Fly.io. Ensure `.env` variables are set in the platform secrets dashboard.

## Docker

Build:

```bash
docker build -t claim-pipeline .
```

Run:

```bash
docker run -p 8000:8000 --env-file .env claim-pipeline
```

## Final Submission Pack

Use:
- [docs/FINAL_SUBMISSION_PACK.md](./docs/FINAL_SUBMISSION_PACK.md)
- [docs/LOOM_SCRIPT.md](./docs/LOOM_SCRIPT.md)
- [docs/SUBMISSION_EMAIL_TEMPLATE.md](./docs/SUBMISSION_EMAIL_TEMPLATE.md)
- [docs/SUBMISSION_CHECKLIST.md](./docs/SUBMISSION_CHECKLIST.md)

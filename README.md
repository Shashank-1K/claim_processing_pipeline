
# Claim Processing Pipeline (FastAPI + LangGraph)

This project implements a full claims-document processing API with an AI Segregator and 3 extraction agents using **LangGraph**.


## Implemented Workflow

`START -> Segregator Agent -> [ID Agent, Discharge Summary Agent, Itemized Bill Agent] -> Aggregator -> END`


## Data Flow Architecture 

```mermaid
graph LR
    A["🚀 PDF Upload"] --> B["⚙️ PDF Renderer"]
    B --> C["📄 Page 1"]
    B --> D["📄 Page 2"]
    B --> E["📄 Page N"]
    
    C --> F["🤖 AI Segregator"]
    D --> F
    E --> F
    
    F --> G{"🎯 Classification"}
    
    G -->|Identity| H["👤 ID Agent"]
    G -->|Medical| I["🏥 Discharge Agent"]
    G -->|Billing| J["💰 Bill Agent"]
    G -->|Other| K["⏭️ Skip"]
    
    H --> L["⚡ Process"]
    I --> M["⚡ Process"]
    J --> N["⚡ Process"]
    
    L --> O["🔗 Merge"]
    M --> O
    N --> O
    
    O --> P["📦 Aggregator"]
    P --> Q["✨ JSON Output"]
    
    style A fill:#1a237e,stroke:#0d47a1,stroke-width:4px,color:#fff
    style B fill:#e65100,stroke:#bf360c,stroke-width:4px,color:#fff
    style C fill:#1976d2,stroke:#0d47a1,stroke-width:2px,color:#fff
    style D fill:#1976d2,stroke:#0d47a1,stroke-width:2px,color:#fff
    style E fill:#1976d2,stroke:#0d47a1,stroke-width:2px,color:#fff
    style F fill:#f9a825,stroke:#f57f17,stroke-width:4px,color:#000
    style G fill:#ff6f00,stroke:#e65100,stroke-width:4px,color:#fff
    style H fill:#2e7d32,stroke:#1b5e20,stroke-width:4px,color:#fff
    style I fill:#2e7d32,stroke:#1b5e20,stroke-width:4px,color:#fff
    style J fill:#2e7d32,stroke:#1b5e20,stroke-width:4px,color:#fff
    style K fill:#757575,stroke:#424242,stroke-width:2px,color:#fff
    style L fill:#66bb6a,stroke:#43a047,stroke-width:2px,color:#000
    style M fill:#66bb6a,stroke:#43a047,stroke-width:2px,color:#000
    style N fill:#66bb6a,stroke:#43a047,stroke-width:2px,color:#000
    style O fill:#6a1b9a,stroke:#4a148c,stroke-width:4px,color:#fff
    style P fill:#ad1457,stroke:#880e4f,stroke-width:4px,color:#fff
    style Q fill:#00695c,stroke:#004d40,stroke-width:4px,color:#fff
```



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





## 🔄 Complete Workflow

### **Step 1: Upload PDF**
```
POST /api/process
- Accepts: multipart/form-data
- Fields: claim_id (str), file (PDF)
```

### **Step 2: PDF Rendering**
- Uses **PyMuPDF (fitz)** to:
  - Convert each page to PNG (144 DPI)
  - Extract embedded text (OCR hint)
  - Store in temporary directory

### **Step 3: Segregator Node**
- **Concurrent classification** (4 pages at a time)
- Each page classified into:
  ```
  - claim_forms
  - cheque_or_bank_details
  - identity_document
  - itemized_bill
  - discharge_summary
  - prescription
  - investigation_report
  - cash_receipt
  - other
  ```
- **Routing logic** (from `constants.py`):
  ```python
  id_agent: [identity_document, claim_forms, cheque_or_bank_details]
  discharge_agent: [discharge_summary, prescription, investigation_report]
  itemized_agent: [itemized_bill, cash_receipt]
  ```

### **Step 4: Parallel Agent Execution**
All three agents run simultaneously:

#### **ID Agent**
- Processes 2 pages per chunk
- Extracts:
  - Patient name, DOB
  - ID numbers (Aadhaar, PAN, etc.)
  - Policy/Member ID
  - Bank account, IFSC
- **Merge strategy**: First non-empty value wins

#### **Discharge Summary Agent**
- Processes 3 pages per chunk
- Extracts:
  - Diagnoses (list)
  - Admission/discharge dates
  - Treating physicians
  - Hospital name
- **Merge strategy**: Union of lists, deduplicated

#### **Itemized Bill Agent**
- Processes 2 pages per chunk
- Extracts:
  - Line items (description, qty, price, total)
  - Currency
  - Reported vs computed totals
- **Merge strategy**: Deduplicate items, sum totals

### **Step 5: Aggregator Node**
- Collects results from all agents
- Builds final output with:
  - Segregation summary
  - Extracted data per agent
  - Metadata (timestamp, models used)

### **Step 6: Return JSON Response**

---

## 🔧 Configuration

### **Environment Variables**

```bash
# Required
GROQ_API_KEYS=gsk_xxx,gsk_yyy,gsk_zzz  # Comma-separated keys for rotation

# Optional (with defaults)
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_SEGREGATOR_MODEL=meta-llama/llama-4-scout-17b-16e-instruct
GROQ_EXTRACTION_MODEL=meta-llama/llama-4-scout-17b-16e-instruct
MAX_LLM_RETRIES=8
MAX_PAGE_CONCURRENCY=4
PAGE_RENDER_DPI=144
CHUNK_SIZE_ID_AGENT=2
CHUNK_SIZE_DISCHARGE_AGENT=3
CHUNK_SIZE_ITEMIZED_AGENT=2
```

---

## 🚀 Installation & Usage

### **Local Development**

```bash
# 1. Clone repository
git clone <repo-url>
cd claim_processing_pipeline

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create .env file
cat > .env << EOF
GROQ_API_KEYS=your_api_key_here
EOF

# 5. Run server
python run.py
# OR
uvicorn app.main:app --reload

# Server runs at http://localhost:8000
```

### **Docker Deployment**

```bash
# Build image
docker build -t claim-pipeline .

# Run container
docker run -p 8000:8000 \
  -e GROQ_API_KEYS=your_key \
  claim-pipeline
```

### **Cloud Deployment**

#### **Fly.io**
```bash
fly launch
fly deploy
```

#### **Render.com**
- Push code to GitHub
- Connect repository in Render dashboard
- Set `GROQ_API_KEYS` in environment variables

---

## 📡 API Endpoints

### **Health Check**
```bash
GET /health

Response:
{
  "status": "ok",
  "timestamp": "2025-06-15T10:30:00Z"
}
```

### **Process Claim**
```bash
POST /api/process

Form Data:
- claim_id: "CLAIM-12345"
- file: claim_document.pdf

Response (200 OK):
{
  "claim_id": "CLAIM-12345",
  "segregation": {
    "page_classifications": [
      {"page_number": 1, "doc_type": "identity_document", "confidence": 0.95, ...}
    ],
    "routed_pages": {
      "id_agent_pages": [1, 2],
      "discharge_summary_agent_pages": [3, 4],
      ...
    },
    "doc_type_counts": {"identity_document": 2, "discharge_summary": 2}
  },
  "extractions": {
    "identity": {
      "patient_name": "John Doe",
      "date_of_birth": "1985-03-15",
      "policy_number": "POL-999",
      ...
    },
    "discharge_summary": {
      "diagnoses": ["Type 2 Diabetes", "Hypertension"],
      "admission_date": "2025-05-01",
      ...
    },
    "itemized_bill": {
      "items": [
        {"description": "Room Charges", "line_total": 5000.0, ...}
      ],
      "computed_total_amount": 25000.0,
      ...
    }
  },
  "meta": {
    "processed_at": "2025-06-15T10:35:00Z",
    "total_pages": 8,
    ...
  }
}
```

---

## 🧪 Testing

```bash
# Run unit tests
pytest tests/

# Test with sample PDF
python scripts/process_sample.py
```

---

## 🔑 Key Design Patterns

### **1. Rotating API Keys**
- Prevents rate limiting
- Round-robin selection
- Automatic retry with exponential backoff

### **2. Chunked Processing**
- Reduces token usage
- Parallel processing within chunks
- Configurable chunk sizes per agent

### **3. Merge Strategies**
Each agent implements custom merging:
- **ID Agent**: First non-empty value
- **Discharge Agent**: Union of lists
- **Itemized Agent**: Deduplication + summation

### **4. Error Resilience**
- Agents continue on chunk failures
- Retryable exceptions auto-retry
- Fallback to "other" classification


---

## 🐛 Troubleshooting

| Issue | Solution |
|-------|----------|
| `Missing Groq API key(s)` | Set `GROQ_API_KEYS` in environment |
| PDF rendering fails | Ensure PyMuPDF installed correctly |
| 429 Rate Limit | Add more API keys to rotation |
| JSON parsing errors | Check LLM output format in logs |

---

## 📝 Sample `.env` File

```bash
GROQ_API_KEYS=gsk_abc123,gsk_def456
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_SEGREGATOR_MODEL=meta-llama/llama-4-scout-17b-16e-instruct
GROQ_EXTRACTION_MODEL=meta-llama/llama-4-scout-17b-16e-instruct
MAX_LLM_RETRIES=8
MAX_PAGE_CONCURRENCY=4
PAGE_RENDER_DPI=144
```
---


**Author**: Shashank Kathuroju  
**Last Updated**: June 2025







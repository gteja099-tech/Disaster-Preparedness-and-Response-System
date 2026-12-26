# Saathi AI Engine (`saathi-ai`)

Importable, source-grounded Python AI package for **Saathi**, a disaster preparedness and response assistant. Designed for direct integration by the FastAPI backend via:

```python
from saathi_ai import build_engine

engine = build_engine(settings)
```

No second API server is included in this package.

---

## 1. Directory Structure

```text
ai-features/
  saathi_ai/
    __init__.py           # Public entry point: build_engine, SaathiEngine, Settings
    engine.py             # 8 required methods (answer, organize, check_claim, coach, simplify, scan, health, close)
    settings.py           # Env + dict configuration via Pydantic
    audit.py              # CLI: python -m saathi_ai.audit
    build_index.py        # CLI: python -m saathi_ai.build_index
    evaluate.py           # CLI: python -m saathi_ai.evaluate
    catalog/              # Pydantic models, loader, fallback resolver, audit checks
    embeddings/           # Unicode normalization, section-aware chunking, Sentence Transformers (CPU)
    retrieval/            # Reproducible FAISS IndexFlatIP, manifest validation, lexical BM25 fallback
    providers/            # Official Groq Cloud SDK wrapper with timeout/rate-limit/JSON validation
    generation/           # Strict system prompt, claim/sourceId validator, en/hi/te templates
    safety/               # Sanitizer, prompt-injection detection, PII redaction, routing classifier
    media/                # Local PDF simplifier (8 MiB / 12 pages) + optional local kit scanner
    monitoring/           # Optional Langfuse observability (strict metadata allow-list, no raw capture)
  content/
    sources/registry.json            # Full authoritative source metadata (16 verified sources)
    drafts/translations_draft.json   # Unreviewed hi/te draft translations (separated from release)
    drafts/pending_hazards_draft.json
    release/catalog.v1.json          # Approved release catalog (revision: 2026.12.24-v1)
  evaluation/
    questions.json        # 42 labeled evaluation cases
    README.md
  tests/                  # Pytest unit and backend-contract tests
  pyproject.toml
  .env.example
```

---

## 2. Setup Commands (Windows PowerShell, Python 3.11)

```powershell
cd ai-features

# 1. Create and activate a Python 3.11 virtual environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install editable package (core: Pydantic, NumPy, FAISS CPU, Groq, Langfuse, pypdf)
pip install -e ".[dev]"

# Optional extras:
# pip install -e ".[embeddings]"   # Hugging Face Sentence Transformers (CPU)
# pip install -e ".[ocr]"          # Optional local OCR (pytesseract + pdf2image + pillow)
# pip install -e ".[vision]"       # Optional local image classification model

# 3. Audit verified knowledge base & source registry
python -m saathi_ai.audit

# 4. Build reproducible FAISS index (explicit model download on first setup)
python -m saathi_ai.build_index --download-model
# Without embeddings installed, builds a lexical_only manifest safely:
# python -m saathi_ai.build_index

# 5. Run evaluation suite (42 labeled questions)
python -m saathi_ai.evaluate --output evaluation/results.local.json

# 6. Run test suite
pytest
```

---

## 3. Environment Variables

Copy `.env.example` to `.env` locally (never commit secrets):

| Variable | Default | Purpose |
| --- | --- | --- |
| `SAATHI_CATALOG_PATH` | `content/release/catalog.v1.json` | Release catalog JSON path |
| `SAATHI_SOURCE_REGISTRY_PATH` | `content/sources/registry.json` | Authoritative source registry path |
| `SAATHI_INDEX_DIR` | `index_store` | Directory for reproducible FAISS index & manifest |
| `SAATHI_EMBEDDING_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Multilingual CPU embedding model ID |
| `SAATHI_EMBEDDING_REVISION` | `main` | Pinned embedding model revision |
| `SAATHI_ENABLE_EMBEDDINGS` | `true` | Enable Sentence Transformers + FAISS |
| `SAATHI_TOP_K` | `5` | Default retrieval Top-K |
| `SAATHI_PREPROCESSING_VERSION` | `1.0.0` | Preprocessing version tracked in manifest |
| `ENABLE_GROQ` | `false` | Master switch for Groq Cloud generation |
| `GROQ_API_KEY` | *(empty)* | Groq Cloud API key (never hardcoded) |
| `GROQ_MODEL` | `llama-3.1-8b-instant` | Verify availability in your Groq account before use |
| `GROQ_TIMEOUT_SECONDS` | `15.0` | Request timeout |
| `GROQ_MAX_TOKENS` | `600` | Output token cap |
| `GROQ_TEMPERATURE` | `0.1` | Low temperature for grounded responses |
| `LANGFUSE_ENABLED` | `false` | Enable optional metadata-only Langfuse traces |
| `LANGFUSE_PUBLIC_KEY` | *(empty)* | Langfuse public key |
| `LANGFUSE_SECRET_KEY` | *(empty)* | Langfuse secret key |
| `LANGFUSE_BASE_URL` | `https://cloud.langfuse.com` | Langfuse host URL |
| `SAATHI_ENABLE_OCR` | `false` | Enable optional local OCR for scanned PDF pages |
| `SAATHI_MAX_PDF_BYTES` | `8388608` | 8 MiB upload limit |
| `SAATHI_MAX_PDF_PAGES` | `12` | 12-page PDF limit |
| `SAATHI_ENABLE_VISION` | `false` | Enable optional local kit scanner |
| `SAATHI_VISION_MODEL` | *(empty)* | Local Hugging Face image-classification model ID |

---

## 4. Backend Integration Examples

```python
from pathlib import Path
from saathi_ai import build_engine

engine = build_engine({
    "ENABLE_GROQ": False,
    "LANGFUSE_ENABLED": False,
})

# 1. Grounded disaster preparedness Q&A
ans = engine.answer({
    "question": "How can my family prepare for floods?",
    "hazard": "flood",
    "locationId": "IN-AP-VSKP",
    "lang": "en",
    "allowCloud": False,
})

# 2. Personalized checklist organization (never removes essentials)
plan = engine.organize({
    "hazard": "cyclone",
    "lang": "en",
    "householdCounts": {"adults": 2, "children": 1, "olderAdults": 1, "pets": 0},
    "needsFlags": ["medication", "mobility"],
    "catalogRevision": "2026.12.24-v1",
    "allowCloud": False,
})

# 3. Disaster misinformation checker (never opens URLs or confirms live events)
check = engine.check_claim({
    "claim": "Rubber shoes protect you completely from lightning strikes.",
    "lang": "en",
})

# 4. Family practice coach (gap codes + language ONLY; rejects PII keys)
coaching = engine.coach({
    "gapCodes": ["MISSING_BACKUP_CONTACT", "MISSING_DOCUMENT_COPY"],
    "lang": "en",
})

# 5. Emergency PDF simplifier (local only, <= 8 MiB, <= 12 pages)
pdf_summary = engine.simplify(Path("notice.pdf").read_bytes(), lang="en")

# 6. Emergency kit scanner (local only; returns VISION_UNAVAILABLE if no model)
scan_result = engine.scan(
    Path("kit.jpg").read_bytes(),
    allowed_items=["sup-water", "sup-torch-batteries", "sup-first-aid"],
    lang="en",
)

# 7. Diagnostics & clean shutdown
status = engine.health()
engine.close()
```

---

## 5. Knowledge Base Scope & Transparency

- **Catalog revision:** `2026.12.24-v1`
- **Hazards covered:** `flood`, `cyclone`, `earthquake`, `fire`, `landslide`, `severe_storm`
- **Locations:** `IN-GENERAL` (all 6 hazards), `IN-AP-VSKP` (cyclone & flood regionalized + national fallback for others), `IN-TS-HYD` (flood & fire regionalized + national fallback for others)
- **Emergency directories:** `IN-GENERAL`, `IN-AP-VSKP`, `IN-TS-HYD` (only verified official portals & helplines checked on `2026-12-24`; unverified phone numbers and legacy COVID-era numbers intentionally omitted)
- **Multilingual status:** Verified release facts in `catalog.v1.json` are currently approved in **English (`en`)**. Hindi (`hi`) and Telugu (`te`) requests return approved English safety facts paired with clear localized fallback notices, plus localized UI templates for urgent routing, `organize()`, and `coach()`. Unreviewed draft translations remain strictly isolated in `content/drafts/translations_draft.json`.
- **Groq & Langfuse privacy:** Raw prompts, answers, documents, photos, contacts, and personal meeting locations are never sent to Langfuse. When `allowCloud=True` and Groq is configured, only PII-redacted questions and bounded approved catalog chunks are transmitted.

---

## 6. Known Limitations (Honest Status)

- **Not yet executed in this workspace:** Python 3.11 was not installed on PATH when this package was authored, so `audit`, `build_index`, `evaluate`, and `pytest` have **not** yet been run and **no evaluation metrics are reported**. Run the commands in Section 2 locally to obtain real measured results.
- **Embedding model selection:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` is configured as the default CPU baseline; run `python -m saathi_ai.evaluate` with embeddings enabled to benchmark `en`/`hi`/`te` Hit@5 before swapping models if needed.
- **Groq model availability:** `GROQ_MODEL` defaults to `llama-3.1-8b-instant`; verify availability against your active Groq account via `engine.groq.check_availability(verify_model=True)` once `GROQ_API_KEY` is configured.
- **Local OCR & vision models:** Disabled by default (`VISION_UNAVAILABLE` until an authorized local image-classification model is installed and configured).

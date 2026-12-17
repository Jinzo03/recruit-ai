# Recruit AI — Evidence-Grounded Recruitment Decision Support

## Built By : Iyed Douggaz 3DAD 

## Demo video



https://github.com/user-attachments/assets/d68a336e-1bd6-4300-b10a-0d50ea7680d9



## 1. Project description and objectives

Recruit AI is an individual Advanced AI module project. This Streamlit prototype helps a human reviewer compare multiple candidate CVs against one job offer. It extracts structured information, checks requirements against candidate evidence, ranks submitted candidates, and presents quotes and follow-up questions.

This is **decision support, not an automated hiring decision**. A reviewer checks extracted requirements and candidate skills before matching. Scores summarize submitted evidence and prototype weighting rules; they are not a measure of a candidate's overall value or suitability. Missing evidence does not establish that a candidate lacks a skill.

### Objectives

- Accept one job offer and multiple CVs in PDF, DOCX, TXT, or Markdown format.
- Extract candidate and job profiles with Pydantic schemas and Gemini structured output.
- Ground extracted claims in source quotes and validate them against document text.
- Allow a human to review and edit extracted requirements and skills before matching.
- Retrieve evidence using Gemini embeddings and ChromaDB; assess all requirements in one structured Gemini call per candidate.
- Rank candidates with explicit must-have/nice-to-have weighting and experience scaling.
- Show evidence, gaps, suggested interview questions, and per-stage workflow timings.
- Generate Markdown and PDF shortlist reports.

## 2. Architecture and technologies

### Workflow

```text
Job offer + CVs -> PDF/DOCX/TXT/MD parsing
 -> Gemini job extraction and CV extraction per candidate
 -> Pydantic validation and source-quote checks
 -> Human review/edit checkpoint
 -> Best-effort profile anonymization
 -> Gemini embeddings + Chroma retrieval per candidate
 -> Batched structured Gemini assessment per candidate
 -> Evidence checks + weighted scoring
 -> Ranking, gaps, trace, Markdown/PDF reports
```

### Components

| File/component | Responsibility |
| --- | --- |
| `app.py` | Streamlit upload, review/edit UI, approval flow, results, and downloads. |
| `src/recruit/parsing.py` | PyMuPDF PDF text extraction plus DOCX, TXT, and Markdown reading. |
| `src/recruit/schemas.py` | Pydantic candidate, skill, project, experience, education, job, and requirement models. |
| `src/recruit/extraction.py` | LangGraph extraction, structured Gemini calls, retries, and validation. |
| `src/recruit/validators.py` | Checks skill/project evidence and job quotes/summaries against source text. |
| `src/recruit/anonymization.py` | Best-effort redaction of direct identifiers and common PII patterns. |
| `src/recruit/matching.py` | Chroma indexing/retrieval, batched assessment, quote validation, and scoring. |
| `src/recruit/ranking.py` | Stable ranking and comparison table. |
| `src/recruit/gaps.py` | Non-presumptive evidence gaps and suggested interview prompts. |
| `src/recruit/workflow.py` | LangGraph orchestration, human checkpoint, timings, and Chroma cleanup. |
| `src/recruit/reporting.py` | Markdown report and fpdf2 PDF export. |
| `Dockerfile`, `docker-compose.yml` | Container build, Streamlit service, and Chroma volume. |

### Technology stack

- Python 3.11 in Docker; Python 3.11/3.12 recommended locally.
- Streamlit and pandas for the UI.
- LangGraph and LangChain Google GenAI integration for workflow and Gemini calls.
- Gemini primary `gemini-4-hydrogen`; configured fallbacks `gemini-3.8-flash`, `gemini-3.5-flash-lite`.
- `gemini-embedding-001`, ChromaDB, and `langchain-chroma` for vector retrieval.
- Pydantic, PyMuPDF, python-docx, fpdf2, pytest, Docker Compose.

Model access, free-tier availability, and quotas depend on the Google AI Studio project and may change. Model settings are in `.env`.

## 3. Implementation steps

1. Added document readers and typed candidate/job data models.
2. Added Gemini structured extraction, source quote validation, and bounded retries.
3. Added human review/edit approval before matching.
4. Added evidence chunks, Gemini embeddings, Chroma retrieval, and structured matching. Requirements are assessed in one call per candidate to reduce sequential request overhead.
5. Added must-have/nice-to-have weights, evidence-source multiplier, experience factor, ranking, gap guidance, and interview prompts.
6. Added Markdown/PDF reports and per-stage duration tracing.
7. Packaged the interface with Docker Compose.

## 4. Installation and execution

### Prerequisites and API configuration

Use Docker Desktop with Compose, or Python 3.11/3.12 locally. Gemini extraction, embeddings, and matching require an API key and internet access.

Create `.env` from the template and edit it with your private key:

```powershell
Copy-Item .env.example .env
```

Never commit `.env`, API keys, real CVs/offers, or screenshots with personal data. `.env` and uploaded sample documents are gitignored.

| Variable | Default | Purpose |
| --- | --- | --- |
| `GOOGLE_API_KEY` | empty | Required Gemini API key. |
| `GEMINI_MODEL` | `gemini-4-hydrogen` | Primary generation model. |
| `GEMINI_FALLBACK_MODELS` | `gemini-3.8-flash,gemini-3.5-flash-lite` | Fallback order. |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Embedding model. |
| `MAX_EXTRACTION_ATTEMPTS` | `3` | Extraction/validation attempt limit. |

### Docker Compose (recommended)

```powershell
docker compose up --build
```

Open [http://localhost:8501](http://localhost:8501). Upload one offer and one or more CVs, review/edit extracted fields, then select **Approve and continue**. The results include ranking, verdicts, quotes, gaps, trace, and report downloads. Stream logs with `docker compose logs -f recruit-ai`. Stop with `Ctrl+C` in the foreground or `docker compose down`. Chroma data is mounted at `./chroma_db`; temporary candidate collections are deleted after matching.

### Local run

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # edit .env and set GOOGLE_API_KEY
streamlit run app.py
```

### Command line and tests

```powershell
python scripts/extract.py cv "data/cvs/example.pdf"
python scripts/extract.py job "data/offers/example.pdf"
python -m pytest -v
```

The offline unit suite does not require live Gemini requests. Live calls may consume quota.

## 5. Difficulties encountered and solutions

### Python/native dependency compatibility

The original local environment used Python 3.15, where compatible wheels for dependencies such as `onnxruntime` were unavailable and pip attempted native source builds. Python 3.12 was used successfully for local dependency installation; Docker uses Python 3.11. Use a supported interpreter when creating the venv.

### Matching latency

Initially the matcher made one sequential Gemini judgment call per requirement. With 14 requirements this dominated runtime. It now sends all requirements and retrieved evidence in one structured assessment call per candidate. An observed three-CV run spent about 10 minutes in matching; an earlier single-CV run took about 20 minutes. Batching reduces calls, but retrieval/assessment is still per candidate and remains a latency/quota limitation.

### Invalid model evidence quotes

Gemini may paraphrase a quote or associate one with the wrong requirement. Non-`not_met` quotes are checked against candidate evidence. An unverifiable quote now fails closed for that requirement as `not_met`, with a manual-review rationale, instead of aborting the entire shortlist.

### PDF parsing

PyMuPDF reads selectable PDF text but does not OCR scans. Convert scanned PDFs to searchable PDFs before upload. The UI accepts PDF, DOCX, TXT, and Markdown, with a 10 MB per-file limit.

### PDF report layout

Long table rows triggered fpdf2's “Not enough horizontal space to render a single character” error. The renderer was changed to use measured character wrapping. **This change has not yet been confirmed in the running Docker image.** Rebuild and verify PDF download; Markdown export remains available if it still fails.

### Anonymization

The helper blanks extracted name/email fields and redacts common email, phone, age, and labelled identity patterns. Arbitrary CV de-identification is difficult; it may miss indirect identifiers or redact legitimate text. This is not a privacy guarantee.

## 6. Limitations and responsible use

- Human review is required. Do not use the ranking as the sole basis for hiring or rejection.
- Gemini can omit requirements, misclassify evidence, or return incomplete output. Quote validation reduces but cannot eliminate this risk.
- Parsing depends on source layout; scanned PDFs and complex layouts may omit relevant information.
- CV text is sent to the configured Gemini API for extraction, embeddings, and matching. Process only documents you are authorized to send; review provider data terms/settings.
- Free-tier eligibility and quotas vary by project and model. Calls can be delayed, rate-limited, or unavailable.
- CV extraction and matching run sequentially across candidates. Requirement batching reduces calls within a candidate but total work grows with candidate count.
- Scoring is a prototype heuristic, not validated hiring science: must-have requirements weigh more, project/experience evidence gets a multiplier, and experience scales against the stated minimum.
- Workflow checkpoints are in memory, not durable production storage. No authentication or multi-tenant access control is configured; use in a trusted local environment.
- PDF wrapping was changed, but Docker PDF export still needs an end-to-end check.

## 7. Screenshots and demonstration

Add screenshots from a synthetic-data run. Remove personal data and API keys first.

### Upload job offer and multiple CVs

The upload screen accepts one job offer and multiple candidate CVs in a single run.

![Recruit AI upload screen with one job offer and three candidate CVs](docs/screenshots/upload-multiple-cvs.jpg)

### Review extracted information

Review and edit the extracted requirements and candidate profiles before approving the matching stage.

![Human review screen showing extracted job requirements and candidate profile](docs/screenshots/review-extracted-information.jpg)

### Ranked shortlist

The shortlist compares requirement verdicts and scores across candidates; candidate detail panels contain evidence and gaps.

![Shortlist results for multiple candidates](docs/screenshots/shortlist-results.jpg)

### Agent trace and report downloads

The trace shows the duration of each workflow stage. Markdown export is available; the screenshot also records the PDF warning observed in that run.

![Agent trace, Markdown report download, and PDF export warning](docs/screenshots/agent-trace-and-report.jpg)


## Repository layout

```text
app.py                    Streamlit interface
src/recruit/              Parsing, schemas, extraction, workflow, matching, reports
scripts/extract.py        Single-document extraction CLI
tests/                    Offline unit tests
data/cvs/                 Local CV input (sample files gitignored)
data/offers/              Local offer input (sample files gitignored)
requirements.txt          Python dependencies
Dockerfile                Streamlit image definition
docker-compose.yml        Local container orchestration
.env.example              Environment configuration template
```

## License

This project is open-source and available under the MIT License.

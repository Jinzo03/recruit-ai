# Recruit AI — evidence-grounded recruitment decision support

Course project for the Advanced AI module. This prototype helps a reviewer compare synthetic candidate CVs against one job offer. It is **decision support, not an automated hiring decision**: extracted claims are reviewed by a human, and matching results include source evidence.

## Objectives

- Extract structured candidate and job profiles from PDF (PyMuPDF), DOCX, TXT, and Markdown documents. PDF extraction uses PyMuPDF's native text extraction; scanned/image-only PDFs require OCR or a searchable-text version.
- Compare candidates to job requirements using Gemini embeddings, Chroma retrieval, and structured LLM assessments.
- Ground every met/partial match claim in a CV quote and display the corresponding offer quote.
- Rank candidates, explain evidence gaps, and provide follow-up interview questions.
- Keep direct identifiers out of matching as far as best-effort profile text redaction permits.

Use synthetic CVs for development and demos. Do not commit real CVs, offers, API keys, Chroma data, or screenshots containing personal data.

## Architecture and technologies

- **Extraction:** Pydantic schemas and LangGraph extraction/validation/retry graph.
- **Retrieval and assessment:** Gemini embeddings, ChromaDB, and structured Gemini judgments with a verbatim evidence check.
- **Orchestration:** LangGraph coordinator with a human-review interrupt/resume checkpoint and per-node trace.
- **Scoring:** weighted must-have/nice-to-have requirements, an evidence-source boost, and a minimum-experience factor.
- **Transparency:** anonymization helper, ranked comparison table, evidence-gap guidance, and Markdown/PDF reports.
- **Interface and packaging:** Streamlit, Docker Compose, and a persistent Chroma volume.

## Run with Docker Compose

1. Create a Gemini API key in the provider's console.
2. Copy `.env.example` to `.env` and set `GOOGLE_API_KEY`. Ensure the configured model IDs are available to your account.
3. Build and start the app:

   ```bash
   docker compose up --build
   ```

4. Open `http://localhost:8501`.
5. Upload one job offer and one or more synthetic CVs. Review and edit extracted requirements/skills, then approve to run matching. Results include scores, evidence, gaps, trace, and Markdown/PDF downloads.

To stop the app, press Ctrl+C and run `docker compose down`. Chroma persistence is stored in `./chroma_db` and is gitignored.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env      # set GOOGLE_API_KEY and available model IDs
streamlit run app.py
```

The Streamlit interface sends document content to the configured Gemini API for extraction, embeddings, and matching. Use only material you are authorized to process. The anonymizer is best-effort and does not guarantee de-identification.

## Tests

Offline tests mock extraction, embeddings, and matching where appropriate:

```bash
python -m pytest -v
```

Live Gemini API checks are not part of the offline test suite and may consume quota.

## Implementation steps

- **Day 1:** repository scaffolding, structured extraction, parsing, evidence validation.
- **Day 1.5:** hardened evidence and retry failure handling.
- **Day 2:** Chroma indexing, retrieval, requirement judgment, and scoring.
- **Day 3:** ranking, anonymization helper, gap guidance, and report generation.
- **Day 4:** LangGraph workflow, reviewer checkpoint, and agent trace.
- **Day 5:** Streamlit interface, PDF export, Docker packaging.

## Screenshots / demo

_To be added after a synthetic-data end-to-end run._

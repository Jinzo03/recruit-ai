# Recruit AI: multi-agent recruitment system

Course project, Advanced AI module. Individual work.

## 1. Description and objectives
_To write._

## 2. Architecture and technologies
_To write._ Stack: LangGraph, LangChain, Gemini (cloud API), ChromaDB, Pydantic, Streamlit, Docker Compose.

## 3. Implementation steps
_To write, day by day._

## 4. Installation and execution
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # paste your Google AI Studio Gemini API key into GOOGLE_API_KEY
python scripts/extract.py cv data/cvs/your_cv.pdf
pytest
```

Gemini extraction uses `gemini-4-hydrogen` by default. If a request fails, it
tries the free-tier `gemini-3.8-flash` and then `gemini-3.5-flash-lite` models.
Configure the primary model with `GEMINI_MODEL` and the comma-separated
fallback order with `GEMINI_FALLBACK_MODELS` in `.env`. Free-tier availability
and quotas depend on the Google AI Studio project.

## 5. Screenshots / demo video
_To add._

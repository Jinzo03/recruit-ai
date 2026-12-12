from langchain_google_genai import ChatGoogleGenerativeAI

from .config import settings


def get_llm(temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    if not settings.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set. Copy .env.example to .env and fill it in.")
    if not settings.gemini_model:
        raise RuntimeError("GEMINI_MODEL is not set. Put the exact Gemini model id in .env.")
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key,
        temperature=temperature,
    )

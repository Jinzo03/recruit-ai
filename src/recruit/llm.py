from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel

from .config import settings


def get_llm(temperature: float = 0.0, model: str | None = None) -> ChatGoogleGenerativeAI:
    if not settings.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set. Add your Gemini API key to the project .env file.")
    return ChatGoogleGenerativeAI(
        model=model or settings.gemini_model,
        google_api_key=settings.google_api_key,
        temperature=temperature,
    )


def get_structured_llm(schema: type[BaseModel], temperature: float = 0.0):
    """Return structured-output Gemini with configured model fallbacks."""
    primary = get_llm(temperature).with_structured_output(schema)
    fallbacks = [
        get_llm(temperature, model=model).with_structured_output(schema)
        for model in settings.gemini_fallback_models
        if model != settings.gemini_model
    ]
    return primary.with_fallbacks(fallbacks) if fallbacks else primary

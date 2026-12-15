"""Best-effort removal of direct identifiers before candidate matching."""

from __future__ import annotations

import re
from copy import deepcopy

from pydantic import BaseModel

from .schemas import CandidateProfile

_EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")
_AGE_RE = re.compile(r"\b(?:age[d]?\s*[:,-]?\s*\d{1,3}|\d{1,2}\s*(?:years?\s*old|yo))\b", re.IGNORECASE)
_LABELLED_ID_RE = re.compile(
    r"\b(?:name|email|phone|mobile|address|date of birth|dob|nationality|gender)\s*[:=-]\s*[^\n,;]+",
    re.IGNORECASE,
)


def anonymize_candidate(profile: CandidateProfile) -> CandidateProfile:
    """Return a copy with direct identity fields blanked and common PII patterns redacted.

    The caller/UI must keep any identity-to-alias mapping separately. This is a best-effort
    text sanitizer, not a guarantee of de-identification; review redacted text before use.
    """
    private = {value.strip() for value in (profile.full_name, profile.email) if value.strip()}
    result = deepcopy(profile)
    result.full_name = ""
    result.email = ""

    def sanitize(value):
        if isinstance(value, str):
            for identifier in sorted(private, key=len, reverse=True):
                value = re.sub(re.escape(identifier), "[REDACTED]", value, flags=re.IGNORECASE)
            value = _EMAIL_RE.sub("[REDACTED EMAIL]", value)
            value = _PHONE_RE.sub("[REDACTED PHONE]", value)
            value = _AGE_RE.sub("[REDACTED AGE]", value)
            value = _LABELLED_ID_RE.sub(
                lambda match: f"{match.group(0).split(':')[0].split('=')[0]}: [REDACTED]", value
            )
            return value
        if isinstance(value, list):
            return [sanitize(item) for item in value]
        if isinstance(value, BaseModel):
            for field in type(value).model_fields:
                setattr(value, field, sanitize(getattr(value, field)))
            return value
        return value

    return sanitize(result)

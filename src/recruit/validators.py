import re
from typing import List

from .schemas import CandidateProfile, JobProfile


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _in_source(quote: str, source_norm: str) -> bool:
    q = _norm(quote)
    return bool(q) and q in source_norm


def validate_candidate(profile: CandidateProfile, source_text: str) -> List[str]:
    issues: List[str] = []
    source = _norm(source_text)
    if not profile.skills:
        issues.append("No skills were extracted; the document contains skills.")
    ungrounded = [s.name for s in profile.skills if not _in_source(s.evidence, source)]
    if ungrounded:
        issues.append(
            "These skills have evidence that is not an exact quote from the document: "
            + ", ".join(ungrounded[:8])
            + ". Copy the evidence verbatim or remove the skill."
        )
    bad_projects = [p.name for p in profile.projects if not _in_source(p.evidence, source)]
    if bad_projects:
        issues.append("These projects have evidence that is not verbatim from the CV: " + ", ".join(bad_projects))
    return issues


def validate_job(profile: JobProfile, source_text: str) -> List[str]:
    issues: List[str] = []
    source = _norm(source_text)
    if not profile.requirements:
        issues.append("No requirements were extracted; the offer contains requirements.")
    bad = [r.text for r in profile.requirements if not _in_source(r.source_quote, source)]
    if bad:
        issues.append(
            "These requirements have a source_quote that is not verbatim from the offer: "
            + "; ".join(bad[:6])
            + ". Copy the quote exactly or remove the requirement."
        )
    return issues

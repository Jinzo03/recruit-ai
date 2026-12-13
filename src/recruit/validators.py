import re
from typing import List

from .schemas import CandidateProfile, JobProfile


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def _in_source(quote: str, source_norm: str) -> bool:
    q = _norm(quote)
    return bool(q) and q in source_norm


def validate_candidate(profile: CandidateProfile, source_text: str) -> List[str]:
    issues: List[str] = []
    source = _norm(source_text)
    if not profile.skills:
        issues.append("No skills were extracted; verify whether the document contains skills.")

    ungrounded = [s.name for s in profile.skills if not _in_source(s.evidence, source)]
    if ungrounded:
        issues.append(
            "These skills have evidence that is not a source quote: "
            + ", ".join(ungrounded[:8])
            + ". Copy evidence verbatim or remove the skill."
        )

    unsupported = [s.name for s in profile.skills if not _in_source(s.name, _norm(s.evidence))]
    if unsupported:
        issues.append(
            "These skill names do not appear in their own evidence: "
            + ", ".join(unsupported[:8])
            + ". Use a name explicitly supported by the quoted text or remove the skill."
        )

    bad_projects = [p.name or "(unnamed project)" for p in profile.projects if not _in_source(p.evidence, source)]
    if bad_projects:
        issues.append(
            "These projects have evidence that is not a source quote: "
            + ", ".join(bad_projects[:8])
            + ". Copy the project evidence verbatim or remove the project."
        )
    bad_projects = [p.name for p in profile.projects if not _in_source(p.evidence, source)]
    if bad_projects:
        issues.append("These projects have evidence that is not verbatim from the CV: " + ", ".join(bad_projects))
    return issues


def validate_job(profile: JobProfile, source_text: str) -> List[str]:
    issues: List[str] = []
    source = _norm(source_text)
    if not profile.requirements:
        issues.append("No requirements were extracted; verify whether the offer contains requirements.")

    bad_quotes = [r.text for r in profile.requirements if not _in_source(r.source_quote, source)]
    if bad_quotes:
        issues.append(
            "These requirements have a source_quote that is not present in the offer: "
            + "; ".join(bad_quotes[:6])
            + ". Copy the quote exactly or remove the requirement."
        )

    unsupported = [r.text for r in profile.requirements if not _in_source(r.text, _norm(r.source_quote))]
    if unsupported:
        issues.append(
            "These requirement summaries are not stated in their source_quote: "
            + "; ".join(unsupported[:6])
            + ". Keep the requirement wording within the quoted text or revise the quote."
        )
    for requirement in profile.requirements:
        unsupported_skills = [skill for skill in requirement.skills if not _in_source(skill, _norm(requirement.source_quote))]
        if unsupported_skills:
            issues.append(
                f"Skills for requirement '{requirement.text}' are not explicit in its source_quote: "
                + ", ".join(unsupported_skills[:8])
            )
    return issues

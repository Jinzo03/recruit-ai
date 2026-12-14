"""Transparent, non-presumptive follow-up guidance for partial and unmet criteria."""

from __future__ import annotations

from pydantic import BaseModel

from .matching import CandidateMatch


class RequirementGap(BaseModel):
    requirement: str
    verdict: str
    gap: str
    suggested_improvement: str
    interview_questions: list[str]


def analyze_gaps(match: CandidateMatch) -> list[RequirementGap]:
    """Describe evidence gaps; do not assume an unmet requirement means missing ability."""
    gaps: list[RequirementGap] = []
    for item in match.requirements:
        verdict = item.assessment.verdict
        if verdict == "met":
            continue
        requirement = item.requirement.text
        gaps.append(
            RequirementGap(
                requirement=requirement,
                verdict=verdict,
                gap=(
                    "The submitted profile provides partial evidence for this criterion."
                    if verdict == "partial"
                    else "No supporting evidence was found in the submitted profile. This does not establish that the candidate lacks the ability."
                ),
                suggested_improvement=(
                    "If the candidate has relevant experience, add a specific example describing their role, actions, and outcome, with supporting context."
                ),
                interview_questions=[
                    f"Can you describe a specific example where you applied {requirement}?",
                    f"What was your role and what measurable outcome did you achieve related to {requirement}?",
                    f"What challenges did you encounter, and how did you address them while working with {requirement}?",
                ],
            )
        )
    return gaps

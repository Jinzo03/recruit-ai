"""Stable multi-candidate ranking and comparison-table helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .matching import CandidateMatch


@dataclass(frozen=True)
class RankedCandidate:
    rank: int
    candidate_id: str
    score: float
    requirement_score: float
    experience_factor: float


def rank_candidates(matches: Sequence[CandidateMatch]) -> list[RankedCandidate]:
    """Sort descending by score with candidate_id as a deterministic tie-breaker."""
    ids = [match.candidate_id for match in matches]
    if len(ids) != len(set(ids)):
        raise ValueError("Candidate IDs must be unique when ranking")
    ordered = sorted(matches, key=lambda match: (-match.score, match.candidate_id.casefold()))
    return [
        RankedCandidate(
            rank=index,
            candidate_id=match.candidate_id,
            score=match.score,
            requirement_score=match.requirement_score,
            experience_factor=match.experience_factor,
        )
        for index, match in enumerate(ordered, start=1)
    ]


def comparison_table(matches: Sequence[CandidateMatch]) -> dict:
    """Return a serializable shortlist table with one verdict cell per requirement."""
    ranking = rank_candidates(matches)
    by_id = {match.candidate_id: match for match in matches}
    requirements = []
    if matches:
        requirements = [item.requirement for item in matches[0].requirements]
    labels = [f"R{index}: {req.text}" for index, req in enumerate(requirements, start=1)]
    rows = []
    reference_signature = [(req.text, req.kind, req.source_quote) for req in requirements]
    for ranked in ranking:
        candidate = by_id[ranked.candidate_id]
        signature = [(item.requirement.text, item.requirement.kind, item.requirement.source_quote) for item in candidate.requirements]
        if signature != reference_signature:
            raise ValueError("All candidates must be assessed against the same requirement set in the same order")
        cells = {
            labels[index]: item.assessment.verdict
            for index, item in enumerate(candidate.requirements)
        }
        rows.append(
            {
                "rank": ranked.rank,
                "candidate_id": ranked.candidate_id,
                "requirements": cells,
                "requirement_score": ranked.requirement_score,
                "experience_factor": ranked.experience_factor,
                "score": ranked.score,
            }
        )
    return {"columns": ["rank", "candidate_id", *labels, "requirement_score", "experience_factor", "score"], "rows": rows}

"""Markdown report builders; PDF export can wrap these later."""

from __future__ import annotations

from .gaps import RequirementGap, analyze_gaps
from .matching import CandidateMatch
from .ranking import comparison_table, rank_candidates


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" for line in text.splitlines()) or "> (none)"


def build_candidate_report(match: CandidateMatch, gaps: list[RequirementGap] | None = None) -> str:
    gaps = analyze_gaps(match) if gaps is None else gaps
    lines = [
        f"# Match report — {match.candidate_id}",
        "",
        f"**Overall score:** {match.score:.2f}/100  ",
        f"**Requirement score:** {match.requirement_score:.2f}/100  ",
        f"**Experience factor:** {match.experience_factor:.2f}",
        "",
        "## Requirement assessment",
    ]
    for index, item in enumerate(match.requirements, start=1):
        requirement = item.requirement
        assessment = item.assessment
        lines.extend(
            [
                "",
                f"### {index}. {requirement.text} — **{assessment.verdict}**",
                f"Offer evidence: {requirement.source_quote}",
            ]
        )
        if assessment.verdict == "not_met":
            lines.append("CV evidence: No supporting quote retrieved.")
        else:
            lines.extend(["CV evidence:", _quote(assessment.evidence_quote)])
        lines.append(f"Rationale: {assessment.rationale}")
    lines.extend(["", "## Evidence gaps and follow-up"])
    if not gaps:
        lines.extend(["", "No partial or unmet requirements were identified."])
    for gap in gaps:
        lines.extend(
            [
                "",
                f"### {gap.requirement} — {gap.verdict}",
                gap.gap,
                f"Suggested next step: {gap.suggested_improvement}",
                "Interview questions:",
                *[f"- {question}" for question in gap.interview_questions],
            ]
        )
    lines.extend(
        [
            "",
            "---",
            "This report summarizes submitted evidence and is decision support, not an automated hiring decision. "
            "A missing quote means evidence was not found in the submitted profile; it is not proof that a candidate lacks a skill.",
            "",
        ]
    )
    return "\n".join(lines)


def build_shortlist_report(matches: list[CandidateMatch]) -> str:
    table = comparison_table(matches)
    ranking = rank_candidates(matches)
    lines = ["# Candidate shortlist", "", "## Comparison"]
    if not ranking:
        lines.extend(["", "No candidates were assessed."])
    else:
        lines.extend(["", "| " + " | ".join(table["columns"]) + " |", "|" + "|".join(["---"] * len(table["columns"])) + "|"])
        for row in table["rows"]:
            values = [row["rank"], row["candidate_id"]]
            values.extend(row["requirements"].values())
            values.extend([f"{row['requirement_score']:.2f}", f"{row['experience_factor']:.2f}", f"{row['score']:.2f}"])
            lines.append("| " + " | ".join(str(value).replace("|", "\\|") for value in values) + " |")
    lines.extend(["", "## Candidate detail"])
    for match in sorted(matches, key=lambda item: (-item.score, item.candidate_id.casefold())):
        lines.extend(["", build_candidate_report(match).replace("# Match report — ", "### ", 1)])
    return "\n".join(lines)

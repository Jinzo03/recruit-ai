"""Markdown report builders; PDF export can wrap these later."""

from __future__ import annotations

import textwrap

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


def markdown_to_pdf(markdown: str) -> bytes:
    """Render a plain, black-and-white PDF from report Markdown using fpdf2."""
    from fpdf import FPDF

    pdf = FPDF(format="A4")
    pdf.core_fonts_encoding = "cp1252"
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=9)
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if line.startswith("# "):
            pdf.ln(2)
            pdf.set_font("Helvetica", style="B", size=16)
            text = line[2:]
        elif line.startswith("## "):
            pdf.ln(2)
            pdf.set_font("Helvetica", style="B", size=12)
            text = line[3:]
        elif line.startswith("### "):
            pdf.ln(1)
            pdf.set_font("Helvetica", style="B", size=10)
            text = line[4:]
        else:
            pdf.set_font("Helvetica", size=9)
            text = line
            if text.startswith("> "):
                text = "  " + text[2:]
            text = text.replace("**", "").replace("`", "")
        # Core Helvetica uses a limited encoding; replace unsupported glyphs rather than fail.
        text = text.encode("cp1252", errors="replace").decode("cp1252")
        if text:
            # fpdf2 raises when a long unbroken token (often a Markdown table cell,
            # URL, or generated identifier) is wider than the page. Break such tokens
            # into printable-width chunks before handing them to multi_cell.
            available_width = pdf.w - pdf.l_margin - pdf.r_margin
            wrapped_lines = []
            for paragraph in text.splitlines() or [text]:
                wrapped_lines.extend(
                    textwrap.wrap(
                        paragraph,
                        width=100,
                        break_long_words=True,
                        break_on_hyphens=True,
                        replace_whitespace=True,
                        drop_whitespace=True,
                    ) or [""]
                )
            for wrapped_line in wrapped_lines:
                # Character wrapping is deliberately conservative for core Helvetica;
                # if a glyph is still too wide, shrink this line to fit.
                while wrapped_line and pdf.get_string_width(wrapped_line) > available_width:
                    wrapped_line = wrapped_line[:-1]
                pdf.multi_cell(0, 5, wrapped_line)
        else:
            pdf.ln(3)
    output = pdf.output()
    return bytes(output)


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

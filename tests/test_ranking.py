import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from recruit.anonymization import anonymize_candidate  # noqa: E402
from recruit.gaps import analyze_gaps  # noqa: E402
from recruit.matching import CandidateMatch, MatchAssessment, RequirementMatch  # noqa: E402
from recruit.ranking import comparison_table, rank_candidates  # noqa: E402
from recruit.reporting import build_candidate_report, build_shortlist_report, markdown_to_pdf  # noqa: E402
from recruit.schemas import CandidateProfile, JobRequirement, Project  # noqa: E402


def _match(candidate_id: str, score: float, verdict: str = "met") -> CandidateMatch:
    requirement = JobRequirement(
        text="Build APIs with Python",
        kind="must_have",
        skills=["Python"],
        source_quote="Build APIs with Python",
    )
    evidence = "Built APIs with Python" if verdict != "not_met" else ""
    return CandidateMatch(
        candidate_id=candidate_id,
        requirements=[
            RequirementMatch(
                requirement=requirement,
                assessment=MatchAssessment(
                    verdict=verdict,
                    evidence_quote=evidence,
                    rationale="Assessment based on supplied profile evidence.",
                ),
                demonstrated=True,
            )
        ],
        requirement_score=score,
        experience_factor=1.0,
        score=score,
    )


def test_anonymization_redacts_identity_in_nested_evidence_without_mutating_original():
    profile = CandidateProfile(
        full_name="Ada Example",
        email="ada@example.com",
        summary="Ada Example | Phone: +1 415 555 0123 | Age: 29",
        projects=[Project(name="API", evidence="Ada Example built APIs; contact ada@example.com")],
    )
    clean = anonymize_candidate(profile)
    assert clean.full_name == ""
    assert clean.email == ""
    assert "Ada Example" not in clean.summary
    assert "ada@example.com" not in clean.projects[0].evidence
    assert "Phone: [REDACTED]" in clean.summary
    assert "415 555 0123" not in clean.summary
    assert profile.full_name == "Ada Example"


def test_ranking_is_descending_and_stable_for_ties():
    ranked = rank_candidates([_match("Candidate B", 75), _match("Candidate A", 90), _match("Candidate C", 75)])
    assert [(item.rank, item.candidate_id) for item in ranked] == [
        (1, "Candidate A"), (2, "Candidate B"), (3, "Candidate C")
    ]


def test_duplicate_candidate_ids_rejected():
    try:
        rank_candidates([_match("Candidate A", 75), _match("Candidate A", 70)])
    except ValueError as exc:
        assert "unique" in str(exc)
    else:
        raise AssertionError("duplicate IDs should be rejected")


def test_comparison_table_and_gaps_and_report_include_evidence():
    good = _match("Candidate A", 100)
    partial = _match("Candidate B", 50, verdict="partial")
    table = comparison_table([good, partial])
    assert table["rows"][0]["candidate_id"] == "Candidate A"
    assert table["rows"][1]["requirements"]["R1: Build APIs with Python"] == "partial"

    gaps = analyze_gaps(partial)
    assert len(gaps) == 1
    assert len(gaps[0].interview_questions) == 3
    report = build_candidate_report(partial, gaps)
    assert "Offer evidence: Build APIs with Python" in report
    assert "Built APIs with Python" in report
    assert "No supporting quote" not in report
    assert "This does not establish that the candidate lacks the ability" not in report
    shortlist = build_shortlist_report([good, partial])
    assert "Candidate shortlist" in shortlist
    assert "Candidate A" in shortlist


def test_not_met_report_states_absence_is_not_proof_of_no_ability():
    report = build_candidate_report(_match("Candidate A", 0, verdict="not_met"))
    assert "No supporting quote retrieved" in report
    assert "not proof that a candidate lacks a skill" in report


def test_markdown_report_exports_as_pdf():
    data = markdown_to_pdf("# Shortlist\n\nCandidate A — score 80\n")
    assert data.startswith(b"%PDF-")

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from langgraph.types import Command  # noqa: E402

from recruit.matching import CandidateMatch, MatchAssessment, RequirementMatch  # noqa: E402
from recruit.schemas import CandidateProfile, JobProfile, JobRequirement, Skill  # noqa: E402
from recruit.workflow import build_recruitment_graph  # noqa: E402

JOB_TEXT = "Build Python APIs for internal services."
CV_TEXT = "Built Python APIs for internal services."


def _job():
    return JobProfile(
        title="Backend Engineer",
        requirements=[JobRequirement(text="Build Python APIs", source_quote="Build Python APIs")],
    )


def _candidate():
    return CandidateProfile(skills=[Skill(name="Python", evidence=CV_TEXT)])


def _fake_match(candidate_id, profile, job, _store):
    requirement = job.requirements[0]
    return CandidateMatch(
        candidate_id=candidate_id,
        requirements=[
            RequirementMatch(
                requirement=requirement,
                assessment=MatchAssessment(
                    verdict="met", evidence_quote=CV_TEXT, rationale="The CV quote supports this."
                ),
                demonstrated=False,
            )
        ],
        requirement_score=100.0,
        experience_factor=1.0,
        score=100.0,
    )


def _app():
    return build_recruitment_graph(
        job_analyzer=lambda _text: (_job(), 1),
        cv_analyzer=lambda _text: (_candidate(), 2),
        index_builder=lambda _profile, _candidate_id: object(),
        matcher=_fake_match,
        chroma_directory=None,
    )


def test_human_review_interrupt_resume_runs_complete_workflow_and_trace():
    app = _app()
    config = {"configurable": {"thread_id": "review-approve"}}
    interrupted = app.invoke(
        {"job_text": JOB_TEXT, "cv_texts": {"Candidate A": CV_TEXT}, "human_review": True},
        config=config,
    )
    assert interrupted["__interrupt__"]
    payload = interrupted["__interrupt__"][0].value
    assert "candidate_profiles" in payload

    result = app.invoke(Command(resume={"approved": True}), config=config)
    assert result["review_status"] == "approved"
    assert result["ranking"][0]["candidate_id"] == "Candidate A"
    assert "Candidate A" in result["report"]
    assert result["gaps"]["Candidate A"] == []
    assert result["candidate_profiles"] == {}
    assert result["cv_texts"] == {}
    assert [event["node"] for event in result["trace"]] == [
        "parse", "job_analyzer", "cv_analyzer", "review_checkpoint", "anonymizer",
        "skill_matcher", "ranker", "gap_advisor", "report_generator",
    ]
    assert result["trace"][2]["retry_count"] == 1
    assert all(event["duration_ms"] >= 0 for event in result["trace"])


def test_rejecting_human_review_stops_before_matching():
    app = _app()
    config = {"configurable": {"thread_id": "review-reject"}}
    app.invoke(
        {"job_text": JOB_TEXT, "cv_texts": {"Candidate A": CV_TEXT}},
        config=config,
    )
    result = app.invoke(Command(resume={"approved": False}), config=config)
    assert result["review_status"] == "rejected"
    assert "matches" not in result


def test_review_edits_are_revalidated_before_resume():
    app = _app()
    config = {"configurable": {"thread_id": "review-invalid"}}
    app.invoke(
        {"job_text": JOB_TEXT, "cv_texts": {"Candidate A": CV_TEXT}},
        config=config,
    )
    edited = _candidate()
    edited.skills[0].evidence = "Made-up evidence"
    try:
        app.invoke(
            Command(resume={"approved": True, "candidate_profiles": {"Candidate A": edited.model_dump()}}),
            config=config,
        )
    except ValueError as exc:
        assert "failed evidence validation" in str(exc)
    else:
        raise AssertionError("invalid reviewer edit should fail closed")

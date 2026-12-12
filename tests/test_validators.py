import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from recruit.schemas import CandidateProfile, JobProfile, JobRequirement, Skill  # noqa: E402
from recruit.validators import validate_candidate, validate_job  # noqa: E402

CV = "Built REST APIs with FastAPI.\nDeployed services using Docker and Kubernetes."


def test_candidate_grounded_skill_passes():
    p = CandidateProfile(skills=[Skill(name="FastAPI", evidence="Built REST APIs with FastAPI")])
    assert validate_candidate(p, CV) == []


def test_candidate_ungrounded_skill_flagged():
    p = CandidateProfile(skills=[Skill(name="Rust", evidence="Expert in Rust")])
    assert any("Rust" in i for i in validate_candidate(p, CV))


def test_candidate_empty_flagged():
    assert validate_candidate(CandidateProfile(), CV)


def test_job_requirement_quote_checked():
    offer = "We require 3 years of Python experience."
    ok = JobProfile(title="Dev", requirements=[JobRequirement(text="Python", source_quote="3 years of Python")])
    bad = JobProfile(title="Dev", requirements=[JobRequirement(text="Go", source_quote="expert in Go")])
    assert validate_job(ok, offer) == []
    assert validate_job(bad, offer)

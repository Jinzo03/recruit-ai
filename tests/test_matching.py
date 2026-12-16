import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from recruit.matching import _chunks, _evidence_source, build_candidate_index, score_assessments  # noqa: E402
from recruit.schemas import CandidateProfile, Experience, JobRequirement, Project, Skill  # noqa: E402
from recruit.matching import MatchAssessment  # noqa: E402


def test_chunks_keep_skill_and_project_evidence_and_sources():
    profile = CandidateProfile(
        skills=[Skill(name="FastAPI", source="experience", evidence="Built REST APIs with FastAPI")],
        projects=[Project(name="Hiring API", technologies=["FastAPI"], evidence="Built REST APIs with FastAPI")],
    )
    chunks = _chunks(profile)
    assert ("experience", "Skill: FastAPI\nEvidence: Built REST APIs with FastAPI") in chunks
    assert any(source == "project" and "Built REST APIs with FastAPI" in text for source, text in chunks)


def test_generated_experience_summary_is_not_indexed_as_cv_evidence():
    profile = CandidateProfile(
        experiences=[Experience(title="Engineer", summary="Led a team of ten", evidence="Worked as engineer at Acme")]
    )
    chunks = _chunks(profile)
    assert len(chunks) == 1
    assert "Worked as engineer at Acme" in chunks[0][1]
    assert "Led a team of ten" not in _evidence_source(profile)


def test_candidate_display_id_with_space_indexes_and_filters_in_chroma():
    class DeterministicEmbeddings:
        def embed_documents(self, texts):
            return [[float(len(text)), 1.0] for text in texts]

        def embed_query(self, text):
            return [float(len(text)), 1.0]

    profile = CandidateProfile(
        skills=[Skill(name="Python", evidence="Built Python APIs")]
    )
    store = build_candidate_index(profile, "Candidate A", embeddings=DeterministicEmbeddings())
    try:
        assert store._collection.name.startswith("candidate_candidate_a_")
        docs = store.similarity_search("Python APIs", k=1, filter={"candidate_id": "Candidate A"})
        assert docs
        assert docs[0].metadata["candidate_id"] == "Candidate A"
    finally:
        store.delete_collection()


def test_weighted_score_honors_verdict_and_requirement_kind():
    must = JobRequirement(text="Python experience", kind="must_have", source_quote="Python experience")
    nice = JobRequirement(text="Docker", kind="nice_to_have", source_quote="Docker")
    assessments = [
        (must, MatchAssessment(verdict="met", evidence_quote="Python experience", rationale="Evidence"), False),
        (nice, MatchAssessment(verdict="not_met", rationale="No evidence"), False),
    ]
    req_score, exp_factor, score = score_assessments(assessments)
    assert req_score == 75.0
    assert exp_factor == 1.0
    assert score == 75.0


def test_demonstrated_evidence_gets_more_weight():
    requirement = JobRequirement(text="Python", source_quote="Python")
    met = MatchAssessment(verdict="met", evidence_quote="Python", rationale="Evidence")
    not_met = MatchAssessment(verdict="not_met", rationale="No evidence")
    plain, _, _ = score_assessments([(requirement, met, False), (requirement, not_met, False)])
    demonstrated, _, _ = score_assessments([(requirement, met, True), (requirement, not_met, False)])
    assert demonstrated > plain


def test_experience_factor_caps_at_minimum_and_scales_below_it():
    requirement = JobRequirement(text="Python", source_quote="Python")
    met = MatchAssessment(verdict="met", evidence_quote="Python", rationale="Evidence")
    items = [(requirement, met, False)]
    assert score_assessments(items, total_years_experience=2, min_years_experience=4) == (100.0, 0.5, 50.0)
    assert score_assessments(items, total_years_experience=7, min_years_experience=4) == (100.0, 1.0, 100.0)


def test_empty_requirements_have_zero_requirement_score():
    assert score_assessments([]) == (0.0, 1.0, 0.0)

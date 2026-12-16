"""LangGraph coordinator for end-to-end multi-candidate analysis."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from time import perf_counter
from typing import Callable, NotRequired, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel

from .anonymization import anonymize_candidate
from .extraction import analyze_cv_detailed, analyze_job_detailed
from .gaps import analyze_gaps
from .matching import CandidateMatch, build_candidate_index, match_candidate
from .parsing import read_document
from .ranking import comparison_table, rank_candidates
from .reporting import build_shortlist_report
from .schemas import CandidateProfile, JobProfile
from .validators import validate_candidate, validate_job


class RecruitmentState(TypedDict, total=False):
    # Supply either parsed text or document paths. IDs should be UI aliases (e.g. Candidate A).
    job_text: str
    cv_texts: dict[str, str]
    job_path: str
    cv_paths: dict[str, str]
    human_review: bool
    review_status: str
    job_profile: JobProfile
    candidate_profiles: dict[str, CandidateProfile]
    anonymized_profiles: dict[str, CandidateProfile]
    matches: dict[str, CandidateMatch]
    scores: dict[str, float]
    ranking: list[dict]
    comparison: dict
    gaps: dict[str, list]
    report: str
    trace: list[dict]


def _default_checkpointer():
    # LangGraph checkpoints Pydantic values used by the extraction/review states. Explicitly
    # whitelist only the project models we intentionally serialize; avoid future strict-msgpack failures.
    schema_types = ("Skill", "Project", "Experience", "Education", "CandidateProfile", "JobRequirement", "JobProfile")
    matching_types = ("MatchAssessment", "RequirementMatch", "CandidateMatch")
    allowed_types = [
        (module, name)
        for module, names in (
            ("src.recruit.schemas", schema_types),
            ("recruit.schemas", schema_types),
            ("src.recruit.matching", matching_types),
            ("recruit.matching", matching_types),
        )
        for name in names
    ] + [(module, "RequirementGap") for module in ("src.recruit.gaps", "recruit.gaps")]
    serde = JsonPlusSerializer(allowed_msgpack_modules=allowed_types)
    return MemorySaver(serde=serde)


def _model(value, model_type):
    if isinstance(value, model_type):
        return value
    if isinstance(value, BaseModel):
        value = value.model_dump()
    return model_type.model_validate(value)


def build_recruitment_graph(
    *,
    job_analyzer: Callable | None = None,
    cv_analyzer: Callable | None = None,
    index_builder: Callable | None = None,
    matcher: Callable | None = None,
    checkpointer=None,
    chroma_directory: str | None = "chroma_db",
):
    """Build a reviewable recruitment workflow; dependencies can be stubbed in offline tests.

    Each CV and offer must already be stripped of uploaded-file security hazards before parsing.
    The UI owns any alias-to-identity mapping; no such mapping enters graph state.
    """
    job_analyzer = job_analyzer or (lambda text: analyze_job_detailed(text))
    cv_analyzer = cv_analyzer or (lambda text: analyze_cv_detailed(text))
    index_builder = index_builder or (
        lambda profile, candidate_id: build_candidate_index(
            profile, candidate_id, persist_directory=chroma_directory
        )
    )
    matcher = matcher or match_candidate

    def traced(name: str, input_summary: Callable, output_summary: Callable, fn: Callable):
        def run(state: RecruitmentState):
            started = perf_counter()
            updates = fn(state)
            event = {
                "node": name,
                "duration_ms": round((perf_counter() - started) * 1000, 2),
                "input_summary": input_summary(state),
                "output_summary": output_summary(updates),
                "retry_count": updates.pop("_retry_count", None),
            }
            return {**updates, "trace": [*state.get("trace", []), event]}

        return run

    def parse_fn(state: RecruitmentState):
        job_text = state.get("job_text", "")
        if not job_text and state.get("job_path"):
            job_text = read_document(state["job_path"])
        cv_texts = dict(state.get("cv_texts", {}))
        for candidate_id, path in state.get("cv_paths", {}).items():
            cv_texts[candidate_id] = read_document(path)
        if not job_text.strip():
            raise ValueError("Provide job_text or a readable job_path")
        if not cv_texts:
            raise ValueError("Provide at least one CV in cv_texts or cv_paths")
        if any(not text.strip() for text in cv_texts.values()):
            raise ValueError("CV text cannot be empty")
        if any(not candidate_id.strip() for candidate_id in cv_texts):
            raise ValueError("Candidate IDs must be non-empty UI aliases")
        return {"job_text": job_text, "cv_texts": cv_texts}

    def job_fn(state: RecruitmentState):
        result = job_analyzer(state["job_text"])
        profile, attempts = result if isinstance(result, tuple) else (result, None)
        retries = max(0, attempts - 1) if attempts is not None else None
        return {"job_profile": _model(profile, JobProfile), "_retry_count": retries}

    def cv_fn(state: RecruitmentState):
        profiles: dict[str, CandidateProfile] = {}
        retry_total = 0
        attempts_known = True
        for candidate_id, text in state["cv_texts"].items():
            result = cv_analyzer(text)
            profile, attempts = result if isinstance(result, tuple) else (result, None)
            profiles[candidate_id] = _model(profile, CandidateProfile)
            if attempts is None:
                attempts_known = False
            else:
                retry_total += max(0, attempts - 1)
        return {
            "candidate_profiles": profiles,
            "_retry_count": retry_total if attempts_known else None,
        }

    def review_fn(state: RecruitmentState):
        if not state.get("human_review", True):
            return {"review_status": "skipped"}
        payload = {
            "job_profile": state["job_profile"].model_dump(mode="json"),
            "candidate_profiles": {
                candidate_id: profile.model_dump(mode="json")
                for candidate_id, profile in state["candidate_profiles"].items()
            },
            "message": "Review/edit extracted data. Resume with approved=true and optional edited profiles, or approved=false.",
        }
        decision = interrupt(payload)
        if not isinstance(decision, dict) or not isinstance(decision.get("approved"), bool):
            raise ValueError("Review resume payload must contain a boolean 'approved'")
        if not decision["approved"]:
            return {"review_status": "rejected"}

        job_profile = _model(decision.get("job_profile", state["job_profile"]), JobProfile)
        candidate_profiles = {
            candidate_id: _model(
                decision.get("candidate_profiles", {}).get(candidate_id, profile), CandidateProfile
            )
            for candidate_id, profile in state["candidate_profiles"].items()
        }
        job_issues = validate_job(job_profile, state["job_text"])
        if job_issues:
            raise ValueError(f"Edited job profile failed evidence validation: {job_issues}")
        for candidate_id, profile in candidate_profiles.items():
            issues = validate_candidate(profile, state["cv_texts"][candidate_id])
            if issues:
                raise ValueError(f"Edited profile for {candidate_id} failed evidence validation: {issues}")
        return {
            "job_profile": job_profile,
            "candidate_profiles": candidate_profiles,
            "review_status": "approved",
        }

    def anonymize_fn(state: RecruitmentState):
        return {
            "anonymized_profiles": {
                candidate_id: anonymize_candidate(profile)
                for candidate_id, profile in state["candidate_profiles"].items()
            },
            # Drop raw CV text and identity-bearing extracted profiles from subsequent graph state.
            "candidate_profiles": {},
            "cv_texts": {},
        }

    def match_fn(state: RecruitmentState):
        matches = {}
        for candidate_id, profile in state["anonymized_profiles"].items():
            store = index_builder(profile, candidate_id)
            try:
                matches[candidate_id] = matcher(candidate_id, profile, state["job_profile"], store)
            finally:
                # Each index is run-scoped; avoid stale CV chunks carrying into a later run.
                cleanup = getattr(store, "delete_collection", None)
                if callable(cleanup):
                    cleanup()
        return {"matches": matches}

    def rank_fn(state: RecruitmentState):
        values = list(state["matches"].values())
        ranked = rank_candidates(values)
        return {
            "ranking": [item.__dict__ for item in ranked],
            "comparison": comparison_table(values),
            "scores": {item.candidate_id: item.score for item in ranked},
        }

    def gaps_fn(state: RecruitmentState):
        return {"gaps": {candidate_id: analyze_gaps(match) for candidate_id, match in state["matches"].items()}}

    def report_fn(state: RecruitmentState):
        return {"report": build_shortlist_report(list(state["matches"].values()))}

    graph = StateGraph(RecruitmentState)
    graph.add_node(
        "parse",
        traced("parse", lambda s: {"paths": bool(s.get("job_path") or s.get("cv_paths")), "cv_count": len(s.get("cv_texts", {})) + len(s.get("cv_paths", {}))}, lambda u: {"cv_count": len(u["cv_texts"])}, parse_fn),
    )
    graph.add_node(
        "job_analyzer",
        traced("job_analyzer", lambda s: {"characters": len(s["job_text"])}, lambda u: {"requirements": len(u["job_profile"].requirements)}, job_fn),
    )
    graph.add_node(
        "cv_analyzer",
        traced("cv_analyzer", lambda s: {"cv_count": len(s["cv_texts"])}, lambda u: {"profiles": len(u["candidate_profiles"])}, cv_fn),
    )
    graph.add_node(
        "review_checkpoint",
        traced("review_checkpoint", lambda s: {"profiles": len(s["candidate_profiles"])}, lambda u: {"status": u["review_status"]}, review_fn),
    )
    graph.add_node(
        "anonymizer",
        traced("anonymizer", lambda s: {"profiles": len(s["candidate_profiles"])}, lambda u: {"profiles": len(u["anonymized_profiles"])}, anonymize_fn),
    )
    graph.add_node(
        "skill_matcher",
        traced("skill_matcher", lambda s: {"candidate_count": len(s["anonymized_profiles"]), "requirements": len(s["job_profile"].requirements)}, lambda u: {"matched_candidates": len(u["matches"])}, match_fn),
    )
    graph.add_node(
        "ranker",
        traced("ranker", lambda s: {"matched_candidates": len(s["matches"])}, lambda u: {"ranked_candidates": len(u["ranking"])}, rank_fn),
    )
    graph.add_node(
        "gap_advisor",
        traced("gap_advisor", lambda s: {"matched_candidates": len(s["matches"])}, lambda u: {"candidates_with_gaps": sum(bool(v) for v in u["gaps"].values())}, gaps_fn),
    )
    graph.add_node(
        "report_generator",
        traced("report_generator", lambda s: {"matched_candidates": len(s["matches"])}, lambda u: {"characters": len(u["report"])}, report_fn),
    )
    graph.add_edge(START, "parse")
    graph.add_edge("parse", "job_analyzer")
    graph.add_edge("job_analyzer", "cv_analyzer")
    graph.add_edge("cv_analyzer", "review_checkpoint")
    graph.add_conditional_edges(
        "review_checkpoint",
        lambda state: "continue" if state.get("review_status") != "rejected" else "stop",
        {"continue": "anonymizer", "stop": END},
    )
    graph.add_edge("anonymizer", "skill_matcher")
    graph.add_edge("skill_matcher", "ranker")
    graph.add_edge("ranker", "gap_advisor")
    graph.add_edge("gap_advisor", "report_generator")
    graph.add_edge("report_generator", END)
    return graph.compile(checkpointer=checkpointer or _default_checkpointer())


def run_recruitment(
    inputs: RecruitmentState,
    *,
    thread_id: str,
    graph=None,
    resume: dict | None = None,
):
    """Invoke or resume a workflow thread. Pass resume decision after a review interrupt."""
    app = graph or build_recruitment_graph()
    config = {"configurable": {"thread_id": thread_id}}
    if resume is not None:
        from langgraph.types import Command

        return app.invoke(Command(resume=resume), config=config)
    return app.invoke(inputs, config=config)

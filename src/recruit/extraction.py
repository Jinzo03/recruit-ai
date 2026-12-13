from typing import Callable, List, Optional, Type, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from .config import settings
from .llm import get_structured_llm
from .schemas import CandidateProfile, JobProfile
from .validators import validate_candidate, validate_job


class ExtractState(TypedDict):
    source_text: str
    result: Optional[BaseModel]
    issues: List[str]
    attempts: int


def build_extraction_graph(
    schema: Type[BaseModel],
    system_prompt: str,
    validator: Callable[[BaseModel, str], List[str]],
):
    """Extract -> validate -> (retry with feedback | finish)."""
    llm = get_structured_llm(schema)

    def extract(state: ExtractState):
        feedback = ""
        if state["issues"]:
            feedback = "\n\nYour previous answer had these problems, fix them:\n- " + "\n- ".join(state["issues"])
        messages = [
            ("system", system_prompt),
            ("human", f'Document:\n"""\n{state["source_text"]}\n"""{feedback}'),
        ]
        try:
            result = llm.invoke(messages)
            return {"result": result, "attempts": state["attempts"] + 1, "issues": []}
        except Exception as exc:  # schema mismatch, API hiccup
            return {"result": None, "attempts": state["attempts"] + 1, "issues": [f"Output did not match the schema: {exc}"]}

    def validate(state: ExtractState):
        if state["result"] is None:
            return {"issues": state["issues"] or ["The model returned no structured output."]}
        return {"issues": validator(state["result"], state["source_text"])}

    def route(state: ExtractState):
        if state["issues"] and state["attempts"] < settings.max_extraction_attempts:
            return "extract"
        return END

    graph = StateGraph(ExtractState)
    graph.add_node("extract", extract)
    graph.add_node("validate", validate)
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "validate")
    graph.add_conditional_edges("validate", route, {"extract": "extract", END: END})
    return graph.compile()


CV_PROMPT = (
    "You are a CV analysis agent. Extract a structured candidate profile. "
    "Extract every project listed as a Project, with its technologies and period. "
    "For each skill, if it appears both in a skills list and in a project or experience line, "
    "use the project or experience line as evidence and set source accordingly, because it proves use. "
    "Use source='skills_list' only when the skill appears nowhere else. "
    "All evidence must be copied verbatim from the CV. Do not invent anything. "
    "total_years_experience counts only paid or internship work, not academic projects."
)

JOB_PROMPT = (
    "You are a job-offer analysis agent. Extract a structured job profile. Split requirements into "
    "must_have and nice_to_have. For every requirement, 'source_quote' must be an exact phrase copied "
    "from the offer. Do not invent requirements."
)


def analyze_cv(text: str) -> CandidateProfile:
    app = build_extraction_graph(CandidateProfile, CV_PROMPT, validate_candidate)
    out = app.invoke({"source_text": text, "result": None, "issues": [], "attempts": 0})
    if out["result"] is None:
        raise RuntimeError(f"CV extraction failed: {out['issues']}")
    return out["result"]


def analyze_job(text: str) -> JobProfile:
    app = build_extraction_graph(JobProfile, JOB_PROMPT, validate_job)
    out = app.invoke({"source_text": text, "result": None, "issues": [], "attempts": 0})
    if out["result"] is None:
        raise RuntimeError(f"Job extraction failed: {out['issues']}")
    return out["result"]

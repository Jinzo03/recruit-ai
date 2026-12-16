"""Plain Streamlit interface for the Recruit AI prototype."""

from __future__ import annotations

import string
import tempfile
import uuid
from pathlib import Path

import pandas as pd
import streamlit as st
from langgraph.types import Command

from src.recruit.matching import CandidateMatch
from src.recruit.reporting import build_shortlist_report, markdown_to_pdf
from src.recruit.schemas import CandidateProfile, JobProfile, JobRequirement, Project, Skill
from src.recruit.workflow import build_recruitment_graph

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}


def _upload_text(uploaded) -> str:
    suffix = Path(uploaded.name).suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Unsupported file type: {suffix or '(no extension)'}")
    if uploaded.size > 10 * 1024 * 1024:
        raise ValueError("File exceeds the 10 MB upload limit")
    with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
        tmp.write(uploaded.getvalue())
        tmp.flush()
        from src.recruit.parsing import read_document

        text = read_document(tmp.name)
    if not text.strip():
        raise ValueError(f"No extractable text found in {uploaded.name}")
    return text


def _get_app():
    if "workflow_app" not in st.session_state:
        st.session_state.workflow_app = build_recruitment_graph()
    return st.session_state.workflow_app


def _requirements_table(job: JobProfile) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "text": item.text,
                "kind": item.kind,
                "skills": "; ".join(item.skills),
                "source_quote": item.source_quote,
            }
            for item in job.requirements
        ],
        columns=["text", "kind", "skills", "source_quote"],
    )


def _skills_table(profile: CandidateProfile) -> pd.DataFrame:
    return pd.DataFrame(
        [skill.model_dump() for skill in profile.skills],
        columns=["name", "category", "source", "evidence"],
    )


def _build_edited_job(original: JobProfile, rows: pd.DataFrame) -> JobProfile:
    requirements = []
    for row in rows.fillna("").to_dict(orient="records"):
        requirements.append(
            JobRequirement(
                text=str(row["text"]).strip(),
                kind=str(row["kind"]).strip(),
                skills=[part.strip() for part in str(row["skills"]).split(";") if part.strip()],
                source_quote=str(row["source_quote"]).strip(),
            )
        )
    return original.model_copy(update={"requirements": requirements})


def _build_edited_candidate(original: CandidateProfile, rows: pd.DataFrame) -> CandidateProfile:
    skills = [Skill.model_validate(row) for row in rows.fillna("").to_dict(orient="records")]
    return original.model_copy(update={"skills": skills})


def _show_review(app, snapshot, config):
    state = snapshot.values
    st.header("Review extracted information")
    st.caption("Edit the structured fields below. Quotes are checked against the original documents before proceeding.")
    edited_job_rows = st.data_editor(
        _requirements_table(state["job_profile"]),
        num_rows="dynamic",
        use_container_width=True,
        key="job_requirements_editor",
        column_config={"kind": st.column_config.SelectboxColumn(options=["must_have", "nice_to_have"])},
    )
    edited_profiles = {}
    for candidate_id, profile in state["candidate_profiles"].items():
        with st.expander(candidate_id, expanded=True):
            edited_rows = st.data_editor(
                _skills_table(profile),
                num_rows="dynamic",
                use_container_width=True,
                key=f"skills_{candidate_id}",
                column_config={
                    "category": st.column_config.SelectboxColumn(
                        options=["technical", "tool", "soft", "language", "domain"]
                    ),
                    "source": st.column_config.SelectboxColumn(
                        options=["skills_list", "project", "experience", "education", "other"]
                    ),
                },
            )
            edited_profiles[candidate_id] = _build_edited_candidate(profile, edited_rows)
            st.write(f"Projects extracted: {len(profile.projects)}")
            if profile.projects:
                st.dataframe(
                    pd.DataFrame([project.model_dump() for project in profile.projects]),
                    use_container_width=True,
                    hide_index=True,
                )

    col_approve, col_reject = st.columns(2)
    with col_approve:
        if st.button("Approve and continue", type="primary", use_container_width=True):
            try:
                job = _build_edited_job(state["job_profile"], edited_job_rows)
                resume = {
                    "approved": True,
                    "job_profile": job.model_dump(),
                    "candidate_profiles": {
                        key: profile.model_dump() for key, profile in edited_profiles.items()
                    },
                }
                st.session_state.workflow_result = app.invoke(Command(resume=resume), config=config)
                st.session_state.review_pending = False
                st.rerun()
            except Exception as exc:
                st.error(f"Approval failed: {exc}")
    with col_reject:
        if st.button("Reject and stop", use_container_width=True):
            st.session_state.workflow_result = app.invoke(
                Command(resume={"approved": False}), config=config
            )
            st.session_state.review_pending = False
            st.rerun()


def _show_results(result):
    if result.get("review_status") == "rejected":
        st.warning("Review was rejected. Matching did not run.")
        return
    if "ranking" not in result:
        return
    st.header("Shortlist results")
    rows = []
    for row in result.get("comparison", {}).get("rows", []):
        rows.append(
            {
                "Rank": row["rank"],
                "Candidate": row["candidate_id"],
                **row["requirements"],
                "Requirements score": row["requirement_score"],
                "Experience factor": row["experience_factor"],
                "Overall score": row["score"],
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.subheader("Candidate evidence and gaps")
    for candidate_id in [row["candidate_id"] for row in result["ranking"]]:
        match: CandidateMatch = result["matches"][candidate_id]
        with st.expander(f"{candidate_id} — {match.score:.2f}/100"):
            for item in match.requirements:
                st.markdown(f"**{item.requirement.text}: {item.assessment.verdict}**")
                st.caption(f"Offer evidence: {item.requirement.source_quote}")
                if item.assessment.evidence_quote:
                    st.markdown(f"> {item.assessment.evidence_quote}")
                else:
                    st.caption("No supporting CV quote was retrieved.")
                st.write(item.assessment.rationale)
            gaps = result.get("gaps", {}).get(candidate_id, [])
            for gap in gaps:
                st.markdown(f"**Evidence gap — {gap.requirement} ({gap.verdict})**")
                st.write(gap.gap)
                st.write(gap.suggested_improvement)
                for question in gap.interview_questions:
                    st.write(f"- {question}")

    st.subheader("Agent trace")
    st.dataframe(pd.DataFrame(result.get("trace", [])), use_container_width=True, hide_index=True)
    report = result.get("report", build_shortlist_report(list(result["matches"].values())))
    col_md, col_pdf = st.columns(2)
    with col_md:
        st.download_button(
            "Download Markdown report",
            data=report.encode("utf-8"),
            file_name="recruit-ai-shortlist.md",
            mime="text/markdown",
            use_container_width=True,
        )
    with col_pdf:
        try:
            pdf = markdown_to_pdf(report)
            st.download_button(
                "Download PDF report",
                data=pdf,
                file_name="recruit-ai-shortlist.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        except Exception as exc:
            st.warning(f"PDF generation is unavailable: {exc}")


def main():
    st.set_page_config(page_title="Recruit AI", layout="wide")
    st.title("Recruit AI")
    st.caption("Evidence-grounded candidate screening support. Final decisions remain with human reviewers.")

    app = _get_app()
    if "workflow_result" not in st.session_state:
        st.session_state.workflow_result = None
    if "review_pending" not in st.session_state:
        st.session_state.review_pending = False

    if st.session_state.review_pending:
        config = {"configurable": {"thread_id": st.session_state.workflow_thread_id}}
        _show_review(app, app.get_state(config), config)
        return

    with st.form("upload_form"):
        job_file = st.file_uploader("Job offer", type=["pdf", "docx", "txt", "md"], key="job_upload")
        cv_files = st.file_uploader(
            "Candidate CVs (multiple)",
            type=["pdf", "docx", "txt", "md"],
            accept_multiple_files=True,
            key="cv_uploads",
        )
        run = st.form_submit_button("Extract and review", type="primary")

    if run:
        if not job_file or not cv_files:
            st.error("Upload one job offer and at least one CV.")
        else:
            try:
                with st.spinner("Parsing documents and extracting profiles…"):
                    job_text = _upload_text(job_file)
                    candidate_texts = {}
                    for index, uploaded in enumerate(cv_files):
                        candidate_alias = f"Candidate {string.ascii_uppercase[index]}"
                        candidate_texts[candidate_alias] = _upload_text(uploaded)
                    thread_id = str(uuid.uuid4())
                    config = {"configurable": {"thread_id": thread_id}}
                    st.session_state.workflow_thread_id = thread_id
                    result = app.invoke(
                        {"job_text": job_text, "cv_texts": candidate_texts, "human_review": True},
                        config=config,
                    )
                    st.session_state.review_pending = bool(result.get("__interrupt__"))
                    st.session_state.workflow_result = result
                    st.rerun()
            except Exception as exc:
                st.error(f"Workflow failed: {exc}")

    if st.session_state.review_pending:
        config = {"configurable": {"thread_id": st.session_state.workflow_thread_id}}
        _show_review(app, app.get_state(config), config)
    elif st.session_state.workflow_result:
        _show_results(st.session_state.workflow_result)


if __name__ == "__main__":
    main()

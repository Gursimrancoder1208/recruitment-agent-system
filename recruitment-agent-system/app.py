from __future__ import annotations

import os
import sys
from pathlib import Path
from io import BytesIO

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from recruitment_agents.data_loader import CourseCatalog
from recruitment_agents.document_reader import read_document_text
from recruitment_agents.crew_pipeline import CrewAIRecruitmentPipeline, CrewAIUnavailableError
from recruitment_agents.openai_runtime import (
    OpenAIValidationError,
    configure_openai_environment,
    disable_broken_localhost_proxy,
    normalize_openai_api_key,
    validate_openai_connection,
)


DEFAULT_COURSE_PATHS = [
    ROOT / "data" / "Course Master List.xlsx",
    ROOT / "sample_documents" / "Course Master List.xlsx",
    Path(r"C:\Users\326957\Documents\GitHub\Data- Sample Data\Course Master List.xlsx"),
]
DEFAULT_OPENAI_MODEL = "gpt-4.1-mini"


def read_uploaded_text(uploaded_file) -> str:
    if uploaded_file is None:
        return ""
    return read_document_text(uploaded_file.getvalue(), uploaded_file.name)


@st.cache_data(show_spinner=False)
def load_catalog(path: str) -> CourseCatalog:
    return CourseCatalog.from_excel(path)


@st.cache_data(show_spinner=False)
def load_catalog_from_bytes(file_bytes: bytes) -> CourseCatalog:
    return CourseCatalog.from_excel_file(BytesIO(file_bytes))


def first_existing_course_path() -> Path | None:
    for path in DEFAULT_COURSE_PATHS:
        if path.exists():
            return path
    return None


def streamlit_secret(name: str) -> str:
    try:
        return str(st.secrets.get(name, ""))
    except Exception:
        return ""


def build_resume_map(uploaded_files, pasted_candidates: str) -> dict[str, str]:
    resumes: dict[str, str] = {}
    for uploaded in uploaded_files or []:
        name = Path(uploaded.name).stem
        text = read_uploaded_text(uploaded)
        if text.strip():
            resumes[name] = text

    for block in pasted_candidates.split("\n---\n"):
        block = block.strip()
        if not block:
            continue
        lines = [line for line in block.splitlines() if line.strip()]
        name = lines[0].strip() if lines else f"Candidate {len(resumes) + 1}"
        body = "\n".join(lines[1:]).strip() or block
        resumes[name] = body
    return resumes


def report_to_rows(report) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for match in report.matches:
        rows.append(
            {
                "Candidate": match.candidate_name,
                "Score": match.score,
                "Recommendation": match.recommendation,
                "Matched Skills": ", ".join(match.matched_skills),
                "Missing Skills": ", ".join(match.missing_skills),
            }
        )
    return rows


def mask_api_key(api_key: str) -> str:
    if len(api_key) <= 18:
        return "OpenAI key set" if api_key.startswith("sk-") else "..."
    return f"{api_key[:10]}...{api_key[-6:]}"


def main() -> None:
    load_dotenv()
    disable_broken_localhost_proxy()
    st.set_page_config(page_title="Recruitment Multi-Agent Assistant", layout="wide")
    st.markdown(
        """
        <style>
        .main .block-container {padding-top: 1.25rem; max-width: 1440px;}
        .agent-card {
            border: 1px solid #e6e8ef;
            border-radius: 10px;
            padding: 14px 16px;
            background: #ffffff;
            box-shadow: 0 1px 2px rgba(16,24,40,.04);
            min-height: 92px;
        }
        .small-muted {color: #667085; font-size: .9rem;}
        .skill-pill {
            display: inline-block;
            padding: 4px 9px;
            margin: 3px 4px 3px 0;
            border-radius: 999px;
            background: #eef4ff;
            color: #173b7a;
            border: 1px solid #d8e6ff;
            font-size: .85rem;
        }
        .gap-pill {
            display: inline-block;
            padding: 4px 9px;
            margin: 3px 4px 3px 0;
            border-radius: 999px;
            background: #fff4ed;
            color: #9a3412;
            border: 1px solid #fed7aa;
            font-size: .85rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("Recruitment Multi-Agent Assistant")
    st.caption("JD to candidate ranking, skill-gap questions, answer evaluation, and learning-plan recommendations.")

    with st.sidebar:
        st.header("Course Catalog")
        default_course_path = first_existing_course_path()
        course_upload = st.file_uploader(
            "Upload Course Master List.xlsx",
            type=["xlsx"],
            key="course_catalog_upload",
            help="Required on Streamlit Cloud unless the file is included in the repository under data/.",
        )
        course_path = st.text_input(
            "Or Course Master List.xlsx path",
            value=str(default_course_path or ""),
            help="Local paths only work on your laptop. On Streamlit Cloud, upload the file or include it in the repo.",
        )
        st.caption("Used by the Learning Plan Agent for missing skill recommendations.")
        st.divider()
        st.header("Agents")
        st.write("1. Fit & Gap Agent")
        st.write("2. Question Generation Agent")
        st.write("3. Answer Evaluation Agent")
        st.write("4. Learning Plan Agent")
        st.divider()
        st.header("Execution")
        st.success("CrewAI + OpenAI")
        st.caption("Runs live LLM orchestration with four CrewAI agents.")
        openai_api_key = st.text_input(
            "OpenAI API key",
            type="password",
            placeholder="Paste your OpenAI key here",
            help="The key is used only for this running app session and is not saved to the project.",
        )
        model = st.selectbox(
            "OpenAI model",
            ["gpt-4.1-mini", "gpt-4o-mini"],
            index=0,
            help="gpt-4.1-mini is the default for reliable CrewAI text reasoning.",
        )
        secret_api_key = streamlit_secret("OPENAI_API_KEY")
        env_api_key = os.getenv("OPENAI_API_KEY", "")
        if (secret_api_key or env_api_key) and not openai_api_key:
            st.caption("OpenAI key found from Streamlit secrets or environment.")
        cleaned_sidebar_key = normalize_openai_api_key(openai_api_key or secret_api_key or env_api_key)
        if cleaned_sidebar_key:
            st.caption(f"Key passed to OpenAI: {mask_api_key(cleaned_sidebar_key)}")
        if st.button("Test OpenAI Key", use_container_width=True):
            try:
                with st.spinner("Testing OpenAI key..."):
                    validate_openai_connection(cleaned_sidebar_key, model=model)
                st.success("OpenAI key and connection are working.")
            except OpenAIValidationError as exc:
                st.error(str(exc))

    agent_cols = st.columns(4)
    cards = [
        ("1", "Fit & Gap", "CrewAI agent ranks resumes and explains JD gaps."),
        ("2", "Questions", "CrewAI agent creates JD-based interview questions."),
        ("3", "Evaluate", "CrewAI agent reviews candidate answers."),
        ("4", "Learn", "CrewAI agent recommends skill-gap learning plans."),
    ]
    for col, (number, title, body) in zip(agent_cols, cards):
        col.markdown(
            f"<div class='agent-card'><b>Agent {number}: {title}</b><br><span class='small-muted'>{body}</span></div>",
            unsafe_allow_html=True,
        )

    jd_col, resume_col = st.columns([1, 1])
    with jd_col:
        st.subheader("Job Description")
        jd_upload = st.file_uploader("Upload JD document", type=["txt", "md", "pdf", "docx"], key="jd_upload")
        jd_text = st.text_area(
            "Paste JD",
            value=read_uploaded_text(jd_upload),
            height=280,
            placeholder="Paste the role title, required skills, responsibilities, and experience requirements.",
        )

    with resume_col:
        st.subheader("Candidate Resumes")
        resume_uploads = st.file_uploader(
            "Upload resume documents",
            type=["txt", "md", "pdf", "docx"],
            accept_multiple_files=True,
            key="resume_uploads",
        )
        pasted_resumes = st.text_area(
            "Or paste candidates. Put candidate name on first line. Separate candidates with a line containing ---",
            height=280,
            placeholder="Priya Sharma\nPython developer with FastAPI, Docker...\n---\nRahul Mehta\nJava developer with AWS...",
        )

    st.subheader("Candidate Answers")
    st.caption("Optional. Use one skill per line, e.g. `Priya Sharma | aws | I would use ECS, IAM, CloudWatch...`")
    answers_text = st.text_area("Answers", height=100)
    st.info("This app now runs only CrewAI + OpenAI mode. JD and resume text are sent to OpenAI for live agent reasoning.")

    run = st.button("Run Recruitment Agents", type="primary")
    if not run:
        return

    cleaned_api_key = normalize_openai_api_key(
        openai_api_key or streamlit_secret("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    )
    if cleaned_api_key:
        try:
            configure_openai_environment(cleaned_api_key)
        except OpenAIValidationError as exc:
            st.error(str(exc))
            return

    if not os.getenv("OPENAI_API_KEY"):
        st.error("Enter the OpenAI API key in the sidebar, then click Run Recruitment Agents again.")
        return

    if not jd_text.strip():
        st.error("Add a job description first.")
        return

    resumes = build_resume_map(resume_uploads, pasted_resumes)
    if not resumes:
        st.error("Add at least one resume by upload or paste.")
        return

    try:
        if course_upload is not None:
            catalog = load_catalog_from_bytes(course_upload.getvalue())
        elif course_path.strip():
            catalog = load_catalog(course_path)
        else:
            st.error("Upload Course Master List.xlsx in the sidebar, or include it in the repo under data/.")
            return
    except Exception as exc:
        st.error(f"Could not load course catalog. Confirm the Excel file has a sheet named Data with Course ID, Course Full Name, and summary columns. Details: {exc}")
        return

    candidate_answers: dict[str, dict[str, str]] = {}
    for line in answers_text.splitlines():
        parts = [part.strip() for part in line.split("|", 2)]
        if len(parts) == 3:
            candidate, skill, answer = parts
            candidate_answers.setdefault(candidate, {})[skill.lower()] = answer

    try:
        with st.spinner("Checking OpenAI connection..."):
            validate_openai_connection(cleaned_api_key, model=model)
    except OpenAIValidationError as exc:
        st.error(str(exc))
        st.info("Paste only the key value, for example sk-..., without OPENAI_API_KEY= and without quotes.")
        return

    try:
        with st.spinner("Running CrewAI + OpenAI recruitment agents..."):
            pipeline = CrewAIRecruitmentPipeline(catalog, model=model)
            report = pipeline.run_with_crewai(
                jd_text=jd_text,
                resumes=resumes,
                candidate_answers=candidate_answers,
            )
            st.success("Executed using CrewAI + OpenAI.")
    except CrewAIUnavailableError as exc:
        st.error(f"CrewAI + OpenAI is not available: {exc}")
        st.stop()
    except Exception as exc:
        st.error(f"CrewAI + OpenAI run failed: {exc}")
        st.info("OpenAI connection already passed, so this was handled as a CrewAI runtime error instead of crashing the page.")
        st.stop()

    tabs = st.tabs(["Overview", "Candidate Details", "Questions & Answers", "Learning Plans"])

    with tabs[0]:
        st.info(f"Execution: {getattr(report, 'execution_mode', 'CrewAI + OpenAI')}")
        crew_summary = getattr(report, "crew_summary", "")
        if crew_summary:
            with st.expander("CrewAI final output", expanded=False):
                st.write(crew_summary)
        st.subheader("JD Analysis")
        jd_metrics = st.columns(3)
        jd_metrics[0].metric("Role", report.jd.role_title)
        jd_metrics[1].metric("Required Skills", len(report.jd.required_skills))
        jd_metrics[2].metric("Minimum Years", report.jd.minimum_years_experience or "N/A")
        st.markdown(
            " ".join(f"<span class='skill-pill'>{skill}</span>" for skill in report.jd.required_skills)
            or "No skills detected",
            unsafe_allow_html=True,
        )

        st.subheader("Candidate Ranking")
        summary_df = pd.DataFrame(report_to_rows(report))
        st.dataframe(summary_df, use_container_width=True, hide_index=True)
        st.download_button(
            "Download ranking CSV",
            summary_df.to_csv(index=False).encode("utf-8"),
            file_name="candidate_ranking.csv",
            mime="text/csv",
        )

    with tabs[1]:
        for match in report.matches:
            with st.expander(f"{match.candidate_name} - {match.score}/100 - {match.recommendation}", expanded=True):
                metric_cols = st.columns(3)
                metric_cols[0].metric("Fit Score", f"{match.score}/100")
                metric_cols[1].metric("Matched", len(match.matched_skills))
                metric_cols[2].metric("Gaps", len(match.missing_skills))
                st.progress(match.score / 100)
                left, right = st.columns(2)
                with left:
                    st.markdown("**Matched Skills**")
                    st.markdown(
                        " ".join(f"<span class='skill-pill'>{skill}</span>" for skill in match.matched_skills)
                        or "None",
                        unsafe_allow_html=True,
                    )
                with right:
                    st.markdown("**Skill Gaps**")
                    st.markdown(
                        " ".join(f"<span class='gap-pill'>{skill}</span>" for skill in match.missing_skills)
                        or "None",
                        unsafe_allow_html=True,
                    )
                st.markdown("**Evidence**")
                for item in match.evidence:
                    st.write(f"- {item}")

    with tabs[2]:
        for match in report.matches:
            st.markdown(f"### {match.candidate_name}")
            question_rows = []
            for question in report.questions[match.candidate_name]:
                question_rows.append(
                    {
                        "Skill": question.skill,
                        "Question": question.question,
                        "Expected Concepts": ", ".join(question.expected_keywords),
                    }
                )
            st.dataframe(pd.DataFrame(question_rows), use_container_width=True, hide_index=True)

            evaluations = report.answer_evaluations.get(match.candidate_name, [])
            if evaluations:
                st.markdown("**Answer Evaluations**")
                eval_rows = [
                    {
                        "Skill": evaluation.skill,
                        "Score": evaluation.score,
                        "Strengths": ", ".join(evaluation.strengths),
                        "Gaps": ", ".join(evaluation.gaps),
                        "Feedback": evaluation.feedback,
                    }
                    for evaluation in evaluations
                ]
                st.dataframe(pd.DataFrame(eval_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No candidate answers provided yet. Add answers in the input section as: Candidate | skill | answer")

    with tabs[3]:
        st.caption(
            "If a skill appeared multiple times before, it meant multiple internal courses were being shown for that same skill. "
            "This view groups courses under each skill so Kubernetes, Java, etc. appear once as a gap with several learning options."
        )
        for match in report.matches:
            st.markdown(f"### {match.candidate_name}")
            plan = report.learning_plans[match.candidate_name]
            if not plan.recommendations:
                st.success("No learning-plan gaps for this candidate.")
                continue
            by_skill: dict[str, list] = {}
            for recommendation in plan.recommendations:
                by_skill.setdefault(recommendation.skill, []).append(recommendation)
            for skill, recommendations in by_skill.items():
                with st.container(border=True):
                    st.markdown(f"#### {skill.title()}")
                    top = recommendations[0]
                    link_cols = st.columns(4)
                    for col, site in zip(link_cols, ["Coursera", "Udemy", "YouTube", "Google"]):
                        col.link_button(site, top.external_links[site], use_container_width=True)
                    rows = [
                        {
                            "Course ID": item.course_id,
                            "Internal Course": item.course_name,
                            "Match": item.match_score,
                            "Reason": item.reason,
                        }
                        for item in recommendations
                    ]
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()

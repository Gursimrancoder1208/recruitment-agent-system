from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import asdict
from pathlib import Path
from typing import Any

from recruitment_agents.data_loader import CourseCatalog
from recruitment_agents.models import RecruitmentReport
from recruitment_agents.openai_runtime import disable_broken_localhost_proxy, enable_windows_certificate_store
from recruitment_agents.pipeline import RecruitmentPipeline


class CrewAIUnavailableError(RuntimeError):
    pass


class CrewAIRecruitmentPipeline:
    """CrewAI orchestration for the four recruitment agents.

    This is the live LLM/CrewAI path used by the Streamlit app. The internal
    structured report builder keeps the UI tables consistent after the crew run.
    """

    def __init__(self, course_catalog: CourseCatalog, model: str = "gpt-4.1-mini"):
        self.course_catalog = course_catalog
        self.model = model
        self.report_builder = RecruitmentPipeline(course_catalog)

    @property
    def is_available(self) -> bool:
        try:
            self._patch_crewai_storage_paths()
            import crewai  # noqa: F401
        except Exception:
            return False
        return True

    def agent_definitions(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "Fit & Gap Agent",
                "role": "Recruitment fit and gap analyst",
                "goal": "Compare the job description with candidate resumes, rank best-fit candidates, and list gaps.",
                "llm_required": True,
            },
            {
                "name": "Question Generation Agent",
                "role": "Interview question designer",
                "goal": "Create focused questions from JD requirements and resume skill gaps.",
                "llm_required": True,
            },
            {
                "name": "Answer Evaluation Agent",
                "role": "Technical answer evaluator",
                "goal": "Evaluate candidate answers for correctness, completeness, and missing concepts.",
                "llm_required": True,
            },
            {
                "name": "Learning Plan Agent",
                "role": "Skill-gap learning advisor",
                "goal": "Recommend internal and external learning options for missing skills.",
                "llm_required": True,
            },
        ]

    def run_with_crewai(
        self,
        jd_text: str,
        resumes: dict[str, str],
        candidate_answers: dict[str, dict[str, str]] | None = None,
    ) -> RecruitmentReport:
        if not self.is_available:
            raise CrewAIUnavailableError("CrewAI is not installed in this Python environment.")
        if not os.getenv("OPENAI_API_KEY"):
            raise CrewAIUnavailableError("OPENAI_API_KEY is required for live CrewAI execution.")

        structured_report = self.report_builder.run(jd_text, resumes, candidate_answers)
        crew_summary = self._run_crew(jd_text, resumes, candidate_answers or {}, structured_report)
        return self._attach_crew_trace(structured_report, crew_summary)

    def _run_crew(
        self,
        jd_text: str,
        resumes: dict[str, str],
        candidate_answers: dict[str, dict[str, str]],
        structured_report: RecruitmentReport,
    ) -> str:
        self._patch_crewai_storage_paths()
        from crewai import Agent, Crew, Process, Task

        agents = {
            "fit": Agent(
                role="Recruitment fit and gap analyst",
                goal="Find the best candidate fit and identify JD-vs-resume gaps with evidence.",
                backstory="You are a senior technical recruiter and integration hiring specialist.",
                llm=self.model,
                verbose=False,
                max_iter=1,
                max_retry_limit=1,
                max_execution_time=60,
            ),
            "questions": Agent(
                role="Interview question designer",
                goal="Create precise skill-validation questions based on JD requirements and candidate gaps.",
                backstory="You design practical technical interviews that expose real project experience.",
                llm=self.model,
                verbose=False,
                max_iter=1,
                max_retry_limit=1,
                max_execution_time=60,
            ),
            "answers": Agent(
                role="Technical answer evaluator",
                goal="Evaluate candidate answers for correctness, depth, missing concepts, and risk.",
                backstory="You are a technical panelist who scores answers using evidence and expected concepts.",
                llm=self.model,
                verbose=False,
                max_iter=1,
                max_retry_limit=1,
                max_execution_time=60,
            ),
            "learning": Agent(
                role="Skill-gap learning advisor",
                goal="Recommend learning plans for missing skills using available course catalog matches.",
                backstory="You build focused learning plans that help candidates close role-specific gaps.",
                llm=self.model,
                verbose=False,
                max_iter=1,
                max_retry_limit=1,
                max_execution_time=60,
            ),
        }

        course_sample = self.course_catalog.courses[["Course ID", "Course Full Name", "summary"]].head(25).to_dict("records")
        context = {
            "jd_text": jd_text[:6000],
            "resumes": {name: text[:5000] for name, text in resumes.items()},
            "candidate_answers": candidate_answers,
            "structured_agent_outputs": asdict(structured_report),
            "course_catalog_sample": course_sample,
        }

        fit_task = Task(
            description=(
                "Analyze the JD and resumes. Rank candidates, list matched skills, missing skills, "
                "and evidence. Use the structured agent outputs as context and improve them with reasoning.\n"
                f"Context JSON:\n{json.dumps(context, default=str)}"
            ),
            expected_output="Candidate ranking with evidence and gaps.",
            agent=agents["fit"],
        )
        question_task = Task(
            description="Create interview questions for each candidate using JD skills and gaps from the fit analysis.",
            expected_output="Candidate-specific interview questions mapped to skills.",
            agent=agents["questions"],
            context=[fit_task],
        )
        answer_task = Task(
            description="Evaluate provided candidate answers for correctness and identify missing concepts.",
            expected_output="Answer scores, strengths, gaps, and feedback.",
            agent=agents["answers"],
            context=[question_task],
        )
        learning_task = Task(
            description="Recommend a learning plan for each candidate's missing skills using course matches and external learning paths.",
            expected_output="Skill-by-skill learning plan with internal courses and external suggestions.",
            agent=agents["learning"],
            context=[fit_task, answer_task],
        )

        crew = Crew(
            agents=list(agents.values()),
            tasks=[fit_task, question_task, answer_task, learning_task],
            process=Process.sequential,
            verbose=False,
            tracing=False,
        )
        result = crew.kickoff()
        return str(result)

    def _attach_crew_trace(self, report: RecruitmentReport, crew_summary: str) -> RecruitmentReport:
        object.__setattr__(report, "crew_summary", crew_summary)
        object.__setattr__(report, "execution_mode", "CrewAI + OpenAI")
        return report

    def _prepare_crewai_storage_env(self) -> Path:
        disable_broken_localhost_proxy()
        enable_windows_certificate_store()
        storage_root = Path(__file__).resolve().parents[2] / ".crewai_appdata"
        db_root = storage_root / "CrewAI" / "recruitment-agent-system"
        db_root.mkdir(parents=True, exist_ok=True)
        os.environ["LOCALAPPDATA"] = str(storage_root)
        os.environ["APPDATA"] = str(storage_root)
        os.environ["CREWAI_STORAGE_DIR"] = "recruitment-agent-system"
        os.environ["CREWAI_TRACING_ENABLED"] = "false"
        os.environ["OTEL_SDK_DISABLED"] = "true"
        with sqlite3.connect(db_root / ".write_test.db") as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS write_test (id INTEGER)")
        return db_root

    def _patch_crewai_storage_paths(self) -> Path:
        db_root = self._prepare_crewai_storage_env()

        def project_db_storage_path() -> str:
            return str(db_root)

        try:
            import crewai.utilities.paths as crewai_paths

            crewai_paths.db_storage_path = project_db_storage_path
        except Exception:
            pass

        try:
            import crewai.memory.storage.kickoff_task_outputs_storage as kickoff_storage

            kickoff_storage.db_storage_path = project_db_storage_path
        except Exception:
            pass

        try:
            import crewai.events.listeners.tracing.utils as trace_utils

            trace_utils.db_storage_path = project_db_storage_path
        except Exception:
            pass

        return db_root

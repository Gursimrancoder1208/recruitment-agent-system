import unittest
from pathlib import Path

import pandas as pd
from docx import Document

from recruitment_agents.agents import (
    AnswerEvaluationAgent,
    InterviewQuestionAgent,
    JDAnalyzerAgent,
    LearningPlanAgent,
    ResumeMatchAgent,
)
from recruitment_agents.data_loader import CourseCatalog
from recruitment_agents.document_reader import read_document_text
from recruitment_agents.openai_runtime import normalize_openai_api_key, validate_openai_api_key_format
from recruitment_agents.pipeline import RecruitmentPipeline
from recruitment_agents.crew_pipeline import CrewAIRecruitmentPipeline, CrewAIUnavailableError


class RecruitmentAgentTests(unittest.TestCase):
    def setUp(self):
        self.jd_text = """
        Senior Python Developer
        We need 5+ years of experience building APIs with Python and FastAPI.
        The candidate must know SQL, Docker, AWS, REST APIs, data pipelines,
        unit testing, and stakeholder communication.
        """
        self.resume_text = """
        Priya Sharma
        Python backend engineer with 6 years of experience. Built REST APIs
        using FastAPI, PostgreSQL, Docker, pytest, and CI/CD. Worked with
        Azure cloud and batch data processing. Strong communication with
        product stakeholders.
        """

    def test_jd_agent_extracts_role_skills_and_experience(self):
        jd = JDAnalyzerAgent().analyze(self.jd_text)

        self.assertEqual(jd.role_title, "Senior Python Developer")
        self.assertEqual(jd.minimum_years_experience, 5)
        self.assertIn("python", jd.required_skills)
        self.assertIn("fastapi", jd.required_skills)
        self.assertIn("aws", jd.required_skills)
        self.assertIn("communication", jd.required_skills)

    def test_resume_match_agent_scores_matches_and_gaps(self):
        jd = JDAnalyzerAgent().analyze(self.jd_text)
        result = ResumeMatchAgent().match("Priya Sharma", self.resume_text, jd)

        self.assertEqual(result.candidate_name, "Priya Sharma")
        self.assertGreaterEqual(result.score, 70)
        self.assertIn("python", result.matched_skills)
        self.assertIn("fastapi", result.matched_skills)
        self.assertIn("aws", result.missing_skills)
        self.assertIn("Cloud experience is present but AWS is not explicit.", result.evidence)

    def test_question_agent_targets_missing_skills(self):
        jd = JDAnalyzerAgent().analyze(self.jd_text)
        match = ResumeMatchAgent().match("Priya Sharma", self.resume_text, jd)
        questions = InterviewQuestionAgent().generate(match, question_count=4)

        self.assertEqual(len(questions), 4)
        self.assertTrue(any(q.skill == "aws" for q in questions))
        self.assertTrue(all(q.question.endswith("?") for q in questions))

    def test_answer_evaluator_scores_correctness_and_feedback(self):
        question = InterviewQuestionAgent().generate_for_skill("aws")
        answer = "I would deploy the FastAPI service on ECS, store secrets securely, add CloudWatch logs, and use autoscaling."

        evaluation = AnswerEvaluationAgent().evaluate(question, answer)

        self.assertGreaterEqual(evaluation.score, 70)
        self.assertIn("ecs", evaluation.strengths)
        self.assertEqual(evaluation.skill, "aws")

    def test_learning_agent_recommends_courses_for_missing_skills(self):
        courses = pd.DataFrame(
            [
                {"Course ID": 1, "Course Full Name": "AWS Cloud Practitioner", "summary": "Learn AWS EC2 S3 IAM cloud basics."},
                {"Course ID": 2, "Course Full Name": "Advanced SQL", "summary": "SQL joins indexes query optimization."},
                {"Course ID": 3, "Course Full Name": "Communication Essentials", "summary": "Stakeholder communication presentation."},
            ]
        )
        catalog = CourseCatalog(courses)

        plan = LearningPlanAgent(catalog).recommend(["aws", "communication"], max_courses_per_skill=1)

        self.assertEqual(len(plan.recommendations), 2)
        self.assertEqual(plan.recommendations[0].skill, "aws")
        self.assertEqual(plan.recommendations[0].course_name, "AWS Cloud Practitioner")
        self.assertIn("Coursera", plan.recommendations[0].external_links)
        self.assertIn("YouTube", plan.recommendations[0].external_links)

    def test_docx_document_reader_extracts_text(self):
        doc = Document()
        doc.add_heading("Senior Java Developer", level=1)
        doc.add_paragraph("Requires Java, Kubernetes, unit testing, and communication.")
        temp_path = Path("tests") / "temp_resume.docx"
        try:
            doc.save(temp_path)
            text = read_document_text(temp_path.read_bytes(), "temp_resume.docx")
        finally:
            if temp_path.exists():
                temp_path.unlink()

        self.assertIn("Senior Java Developer", text)
        self.assertIn("Kubernetes", text)

    def test_text_document_reader_extracts_text(self):
        text = read_document_text(b"Candidate knows Python and AWS.", "resume.txt")

        self.assertEqual(text, "Candidate knows Python and AWS.")

    def test_openai_key_input_is_cleaned_from_common_paste_formats(self):
        key = "".join(["sk", "-proj-", "abcdefghijklmnopqrstuvwxyz1234567890"])

        self.assertEqual(normalize_openai_api_key(f'OPENAI_API_KEY="{key}"'), key)
        self.assertEqual(normalize_openai_api_key(f'"{key}"'), key)
        self.assertEqual(normalize_openai_api_key(f"Bearer {key}"), key)
        validate_openai_api_key_format(key)

    def test_pipeline_produces_ranked_candidates_questions_and_learning_plan(self):
        courses = pd.DataFrame(
            [
                {"Course ID": 1, "Course Full Name": "AWS Cloud Practitioner", "summary": "AWS EC2 S3 IAM cloud."},
                {"Course ID": 2, "Course Full Name": "Docker for Developers", "summary": "Docker containers images compose."},
            ]
        )
        pipeline = RecruitmentPipeline(CourseCatalog(courses))

        report = pipeline.run(
            jd_text=self.jd_text,
            resumes={"Priya Sharma": self.resume_text},
            candidate_answers={"Priya Sharma": {"aws": "Use ECS, IAM, CloudWatch, autoscaling, and S3."}},
        )

        self.assertEqual(report.jd.role_title, "Senior Python Developer")
        self.assertEqual(report.matches[0].candidate_name, "Priya Sharma")
        self.assertGreater(report.matches[0].score, 60)
        self.assertTrue(report.questions["Priya Sharma"])
        self.assertIn("Priya Sharma", report.answer_evaluations)

    def test_crewai_pipeline_declares_four_specialized_agents(self):
        courses = pd.DataFrame(
            [
                {"Course ID": 1, "Course Full Name": "AWS Cloud Practitioner", "summary": "AWS EC2 S3 IAM cloud."},
            ]
        )
        pipeline = CrewAIRecruitmentPipeline(CourseCatalog(courses), model="gpt-4.1-mini")

        definitions = pipeline.agent_definitions()

        self.assertEqual([item["name"] for item in definitions], [
            "Fit & Gap Agent",
            "Question Generation Agent",
            "Answer Evaluation Agent",
            "Learning Plan Agent",
        ])
        self.assertTrue(all(item["llm_required"] for item in definitions))

    def test_crewai_pipeline_requires_crewai_dependency_for_live_run(self):
        courses = pd.DataFrame(
            [
                {"Course ID": 1, "Course Full Name": "AWS Cloud Practitioner", "summary": "AWS EC2 S3 IAM cloud."},
            ]
        )
        pipeline = CrewAIRecruitmentPipeline(CourseCatalog(courses))

        if pipeline.is_available:
            self.skipTest("CrewAI is installed in this interpreter")

        with self.assertRaises(CrewAIUnavailableError):
            pipeline.run_with_crewai("Need Python and AWS.", {"Priya": "Python engineer."})

    def test_sample_dataset_can_be_loaded_when_available(self):
        sample_dir = Path(r"C:\Users\326957\Documents\GitHub\Data- Sample Data")
        if not sample_dir.exists():
            self.skipTest("Sample dataset folder not available")

        catalog = CourseCatalog.from_excel(sample_dir / "Course Master List.xlsx")

        self.assertGreater(len(catalog.courses), 100)
        self.assertIn("Course Full Name", catalog.courses.columns)


if __name__ == "__main__":
    unittest.main()

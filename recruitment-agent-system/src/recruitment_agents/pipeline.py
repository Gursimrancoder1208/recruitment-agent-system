from recruitment_agents.agents import (
    AnswerEvaluationAgent,
    InterviewQuestionAgent,
    JDAnalyzerAgent,
    LearningPlanAgent,
    ResumeMatchAgent,
)
from recruitment_agents.data_loader import CourseCatalog
from recruitment_agents.models import AnswerEvaluation, InterviewQuestion, LearningPlan, RecruitmentReport


class RecruitmentPipeline:
    def __init__(self, course_catalog: CourseCatalog):
        self.jd_agent = JDAnalyzerAgent()
        self.match_agent = ResumeMatchAgent()
        self.question_agent = InterviewQuestionAgent()
        self.answer_agent = AnswerEvaluationAgent()
        self.learning_agent = LearningPlanAgent(course_catalog)

    def run(
        self,
        jd_text: str,
        resumes: dict[str, str],
        candidate_answers: dict[str, dict[str, str]] | None = None,
    ) -> RecruitmentReport:
        candidate_answers = candidate_answers or {}
        jd = self.jd_agent.analyze(jd_text)
        matches = [
            self.match_agent.match(candidate_name, resume_text, jd)
            for candidate_name, resume_text in resumes.items()
        ]
        matches.sort(key=lambda item: item.score, reverse=True)

        questions: dict[str, list[InterviewQuestion]] = {}
        evaluations: dict[str, list[AnswerEvaluation]] = {}
        learning_plans: dict[str, LearningPlan] = {}

        for match in matches:
            candidate_questions = self.question_agent.generate(match)
            questions[match.candidate_name] = candidate_questions
            learning_plans[match.candidate_name] = self.learning_agent.recommend(match.missing_skills)
            evaluations[match.candidate_name] = []
            answers_for_candidate = candidate_answers.get(match.candidate_name, {})
            for question in candidate_questions:
                answer = answers_for_candidate.get(question.skill)
                if answer:
                    evaluations[match.candidate_name].append(self.answer_agent.evaluate(question, answer))

        return RecruitmentReport(
            jd=jd,
            matches=matches,
            questions=questions,
            answer_evaluations=evaluations,
            learning_plans=learning_plans,
        )

from recruitment_agents.data_loader import CourseCatalog
from recruitment_agents.models import (
    AnswerEvaluation,
    CourseRecommendation,
    InterviewQuestion,
    JobDescription,
    LearningPlan,
    ResumeMatch,
)
from recruitment_agents.text_utils import (
    RELATED_SKILLS,
    extract_skills,
    extract_years_experience,
    normalize_text,
    skill_match_score,
    title_from_text,
)


def external_learning_links(skill: str, course_name: str) -> dict[str, str]:
    from urllib.parse import quote_plus

    query = quote_plus(f"{skill} {course_name}".strip())
    skill_query = quote_plus(skill)
    return {
        "Coursera": f"https://www.coursera.org/search?query={query}",
        "Udemy": f"https://www.udemy.com/courses/search/?q={query}",
        "YouTube": f"https://www.youtube.com/results?search_query={query}+course",
        "Google": f"https://www.google.com/search?q={skill_query}+best+course",
    }


class JDAnalyzerAgent:
    def analyze(self, jd_text: str) -> JobDescription:
        skills = extract_skills(jd_text)
        responsibilities = self._extract_responsibilities(jd_text)
        return JobDescription(
            role_title=title_from_text(jd_text),
            required_skills=skills,
            responsibilities=responsibilities,
            minimum_years_experience=extract_years_experience(jd_text),
        )

    def _extract_responsibilities(self, text: str) -> list[str]:
        lines = [line.strip(" -*\t") for line in text.splitlines() if line.strip()]
        responsibility_words = ("build", "develop", "design", "manage", "lead", "communicat", "deploy", "test")
        selected = [line for line in lines if any(word in line.lower() for word in responsibility_words)]
        return selected[:8]


class ResumeMatchAgent:
    def match(self, candidate_name: str, resume_text: str, jd: JobDescription) -> ResumeMatch:
        resume_skills = set(extract_skills(resume_text))
        matched = [skill for skill in jd.required_skills if skill in resume_skills]
        missing = [skill for skill in jd.required_skills if skill not in resume_skills]
        evidence = self._build_evidence(matched, missing, resume_text)
        score = self._score(jd, resume_text, matched, missing)
        recommendation = self._recommendation(score)
        return ResumeMatch(
            candidate_name=candidate_name,
            score=score,
            matched_skills=matched,
            missing_skills=missing,
            evidence=evidence,
            recommendation=recommendation,
        )

    def _score(self, jd: JobDescription, resume_text: str, matched: list[str], missing: list[str]) -> int:
        if not jd.required_skills:
            return 0
        skill_ratio = len(matched) / len(jd.required_skills)
        related_credit = sum(0.35 for skill in missing if skill_match_score(skill, resume_text) >= 40)
        years_required = jd.minimum_years_experience or 0
        years_found = extract_years_experience(resume_text) or 0
        experience_credit = 1.0 if years_required == 0 or years_found >= years_required else years_found / years_required
        score = (skill_ratio * 75) + min(15, related_credit * 10) + (experience_credit * 10)
        return max(0, min(100, round(score)))

    def _build_evidence(self, matched: list[str], missing: list[str], resume_text: str) -> list[str]:
        evidence = [f"Matched skill: {skill}." for skill in matched]
        resume_skills = set(extract_skills(resume_text))
        for skill in missing:
            related = RELATED_SKILLS.get(skill, set()).intersection(resume_skills)
            if skill == "aws" and related:
                evidence.append("Cloud experience is present but AWS is not explicit.")
            elif related:
                evidence.append(f"Related experience found for {skill}: {', '.join(sorted(related))}.")
            else:
                evidence.append(f"Missing explicit evidence for {skill}.")
        return evidence

    def _recommendation(self, score: int) -> str:
        if score >= 80:
            return "Strong fit"
        if score >= 60:
            return "Potential fit with targeted interview validation"
        if score >= 40:
            return "Borderline fit; validate gaps carefully"
        return "Not recommended for this role"


class InterviewQuestionAgent:
    QUESTION_BANK: dict[str, tuple[str, list[str]]] = {
        "aws": (
            "How would you deploy and operate a production API on AWS?",
            ["ecs", "iam", "cloudwatch", "autoscaling", "s3", "lambda", "ec2"],
        ),
        "sql": (
            "How would you optimize a slow SQL query in a production database?",
            ["index", "explain", "join", "partition", "query"],
        ),
        "docker": (
            "How do you create a secure and repeatable Docker image for an API service?",
            ["dockerfile", "image", "container", "tag", "scan"],
        ),
        "communication": (
            "Tell me about a time you explained a technical risk to non-technical stakeholders?",
            ["stakeholder", "risk", "clarity", "tradeoff", "decision"],
        ),
        "fastapi": (
            "How would you structure a FastAPI service for validation, routing, and error handling?",
            ["pydantic", "router", "dependency", "exception", "async"],
        ),
        "unit testing": (
            "How do you decide what to unit test in a backend API?",
            ["mock", "fixture", "edge", "coverage", "pytest"],
        ),
    }

    def generate(self, match: ResumeMatch, question_count: int = 5) -> list[InterviewQuestion]:
        skills = match.missing_skills + match.matched_skills
        unique: list[str] = []
        for skill in skills:
            if skill not in unique:
                unique.append(skill)
        return [self.generate_for_skill(skill) for skill in unique[:question_count]]

    def generate_for_skill(self, skill: str) -> InterviewQuestion:
        question, keywords = self.QUESTION_BANK.get(
            skill,
            (
                f"Can you describe a practical project where you used {skill} and the tradeoffs you handled?",
                [skill],
            ),
        )
        return InterviewQuestion(skill=skill, question=question, expected_keywords=keywords)


class AnswerEvaluationAgent:
    def evaluate(self, question: InterviewQuestion, answer: str) -> AnswerEvaluation:
        normalized = normalize_text(answer)
        strengths = [keyword for keyword in question.expected_keywords if keyword in normalized]
        gaps = [keyword for keyword in question.expected_keywords if keyword not in normalized]
        if not question.expected_keywords:
            score = 0
        else:
            target_keyword_count = min(4, len(question.expected_keywords))
            score = round((min(len(strengths), target_keyword_count) / target_keyword_count) * 90)
        if len(normalized.split()) >= 12:
            score = min(100, score + 10)
        feedback = self._feedback(score, strengths, gaps)
        return AnswerEvaluation(
            skill=question.skill,
            score=score,
            strengths=strengths,
            gaps=gaps,
            feedback=feedback,
        )

    def _feedback(self, score: int, strengths: list[str], gaps: list[str]) -> str:
        if score >= 80:
            return f"Strong answer covering {', '.join(strengths)}."
        if score >= 50:
            return f"Partial answer. Probe further on {', '.join(gaps[:3])}."
        return f"Weak answer. Missing expected concepts: {', '.join(gaps[:4])}."


class LearningPlanAgent:
    def __init__(self, catalog: CourseCatalog):
        self.catalog = catalog

    def recommend(self, missing_skills: list[str], max_courses_per_skill: int = 2) -> LearningPlan:
        recommendations: list[CourseRecommendation] = []
        for skill in missing_skills:
            for course in self.catalog.search(skill, limit=max_courses_per_skill):
                recommendations.append(
                    CourseRecommendation(
                        skill=skill,
                        course_id=str(course["course_id"]),
                        course_name=str(course["course_name"]),
                        reason=f"Recommended because the course content matches missing skill '{skill}'.",
                        match_score=int(course["score"]),
                        external_links=external_learning_links(skill, str(course["course_name"])),
                    )
                )
        return LearningPlan(recommendations=recommendations)

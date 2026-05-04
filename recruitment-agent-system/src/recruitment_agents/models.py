from dataclasses import dataclass, field


@dataclass(frozen=True)
class JobDescription:
    role_title: str
    required_skills: list[str]
    responsibilities: list[str]
    minimum_years_experience: int | None = None


@dataclass(frozen=True)
class ResumeMatch:
    candidate_name: str
    score: int
    matched_skills: list[str]
    missing_skills: list[str]
    evidence: list[str]
    recommendation: str


@dataclass(frozen=True)
class InterviewQuestion:
    skill: str
    question: str
    expected_keywords: list[str]


@dataclass(frozen=True)
class AnswerEvaluation:
    skill: str
    score: int
    strengths: list[str]
    gaps: list[str]
    feedback: str


@dataclass(frozen=True)
class CourseRecommendation:
    skill: str
    course_id: str
    course_name: str
    reason: str
    match_score: int
    external_links: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class LearningPlan:
    recommendations: list[CourseRecommendation] = field(default_factory=list)


@dataclass(frozen=True)
class RecruitmentReport:
    jd: JobDescription
    matches: list[ResumeMatch]
    questions: dict[str, list[InterviewQuestion]]
    answer_evaluations: dict[str, list[AnswerEvaluation]]
    learning_plans: dict[str, LearningPlan]

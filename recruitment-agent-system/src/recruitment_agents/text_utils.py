import re
from html import unescape


SKILL_ALIASES: dict[str, set[str]] = {
    "python": {"python", "py"},
    "java": {"java", "j2ee"},
    "fastapi": {"fastapi", "fast api"},
    "rest api": {"rest api", "restful", "api"},
    "sql": {"sql", "postgres", "postgresql", "mysql", "oracle", "query"},
    "docker": {"docker", "container", "containers"},
    "kubernetes": {"kubernetes", "k8s"},
    "aws": {"aws", "amazon web services", "ec2", "s3", "iam", "ecs", "lambda", "cloudwatch"},
    "azure": {"azure"},
    "gcp": {"gcp", "google cloud"},
    "data pipelines": {"data pipeline", "data pipelines", "etl", "batch data"},
    "unit testing": {"unit testing", "pytest", "junit", "testng", "unittest"},
    "ci/cd": {"ci/cd", "cicd", "jenkins", "github actions", "pipeline"},
    "communication": {"communication", "stakeholder", "presentation", "collaboration"},
    "machine learning": {"machine learning", "ml", "scikit-learn", "sklearn"},
    "rag": {"rag", "retrieval augmented generation", "vector store", "embedding"},
    "openai": {"openai", "gpt", "llm"},
}

RELATED_SKILLS: dict[str, set[str]] = {
    "aws": {"azure", "gcp"},
    "azure": {"aws", "gcp"},
    "gcp": {"aws", "azure"},
    "unit testing": {"ci/cd"},
    "data pipelines": {"sql"},
}


def normalize_text(value: str) -> str:
    text = unescape(value or "")
    text = text.lower()
    return re.sub(r"\s+", " ", text).strip()


def tokenize(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9+#.]+", normalize_text(value)))


def contains_phrase(text: str, phrase: str) -> bool:
    normalized = normalize_text(text)
    escaped = re.escape(phrase.lower()).replace(r"\ ", r"\s+")
    return re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", normalized) is not None


def extract_skills(text: str) -> list[str]:
    found: list[str] = []
    normalized = normalize_text(text)
    for skill, aliases in SKILL_ALIASES.items():
        if any(contains_phrase(normalized, alias) for alias in aliases):
            found.append(skill)
    return sorted(found)


def extract_years_experience(text: str) -> int | None:
    normalized = normalize_text(text)
    patterns = [
        r"(\d+)\s*\+\s*years?",
        r"(\d+)\s+years?\s+of\s+experience",
        r"experience\s+of\s+(\d+)\s+years?",
    ]
    values: list[int] = []
    for pattern in patterns:
        values.extend(int(value) for value in re.findall(pattern, normalized))
    return max(values) if values else None


def title_from_text(text: str) -> str:
    for line in text.splitlines():
        clean = line.strip(" -:\t")
        if clean:
            return clean[:80]
    return "Untitled Role"


def skill_match_score(skill: str, text: str) -> int:
    aliases = SKILL_ALIASES.get(skill, {skill})
    normalized = normalize_text(text)
    direct_hits = sum(1 for alias in aliases if contains_phrase(normalized, alias))
    if direct_hits:
        return min(100, 70 + direct_hits * 10)
    related = RELATED_SKILLS.get(skill, set())
    related_hits = sum(1 for item in related if item in extract_skills(text))
    return 45 if related_hits else 0

from pathlib import Path
from typing import BinaryIO

import pandas as pd

from recruitment_agents.text_utils import normalize_text, skill_match_score


class CourseCatalog:
    def __init__(self, courses: pd.DataFrame):
        required = {"Course ID", "Course Full Name", "summary"}
        missing = required.difference(courses.columns)
        if missing:
            raise ValueError(f"Course catalog missing columns: {', '.join(sorted(missing))}")
        self.courses = courses.copy()
        self.courses["Course ID"] = self.courses["Course ID"].astype(str)
        self.courses["Course Full Name"] = self.courses["Course Full Name"].fillna("").astype(str)
        self.courses["summary"] = self.courses["summary"].fillna("").astype(str)
        self.courses["_search_text"] = (
            self.courses["Course Full Name"] + " " + self.courses["summary"]
        ).map(normalize_text)

    @classmethod
    def from_excel(cls, path: str | Path) -> "CourseCatalog":
        courses = pd.read_excel(path, sheet_name="Data")
        return cls(courses)

    @classmethod
    def from_excel_file(cls, file: BinaryIO) -> "CourseCatalog":
        courses = pd.read_excel(file, sheet_name="Data")
        return cls(courses)

    def search(self, skill: str, limit: int = 3) -> list[dict[str, str | int]]:
        scored: list[tuple[int, int, pd.Series]] = []
        for index, row in self.courses.iterrows():
            score = skill_match_score(skill, row["_search_text"])
            if skill in row["_search_text"]:
                score = max(score, 85)
            if score:
                scored.append((score, -index, row))
        scored.sort(reverse=True, key=lambda item: (item[0], item[1]))
        return [
            {
                "course_id": row["Course ID"],
                "course_name": row["Course Full Name"],
                "summary": row["summary"],
                "score": score,
            }
            for score, _index, row in scored[:limit]
        ]

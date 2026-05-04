# Recruitment Multi-Agent Assistant Design

## Goal

Build the fourth capstone idea from the recording: a set of agents for the recruitment process.

## Scope

The attached Excel files contain learning/course data, not job descriptions or resumes. The app therefore accepts JD and resume text from the user and uses the Excel course catalog to recommend learning plans for candidate skill gaps.

## Agents

1. **Fit & Gap Agent** extracts JD requirements, compares each resume with the JD, ranks candidates, and returns score, matched skills, missing skills, evidence, and recommendation.
2. **Question Generation Agent** creates questions from JD-required skills and candidate gaps.
3. **Answer Evaluation Agent** evaluates candidate answers against expected concepts.
4. **Learning Plan Agent** recommends courses from `Course Master List.xlsx` for missing skills.

## Validation

The core logic is deterministic and covered by local unit tests. Live OpenAI calls are intentionally not required for validation because resumes and HR data can be sensitive.

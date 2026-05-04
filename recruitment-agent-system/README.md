# Recruitment Multi-Agent Assistant

Capstone project for the recruitment-process use case from the screen recording.

## What It Does

- **Agent 1: Fit & Gap Agent** analyzes the JD and resumes, finds best-fit candidates, and lists resume gaps against the JD.
- **Agent 2: Question Generation Agent** creates interview questions based on JD-required skills and candidate gaps.
- **Agent 3: Answer Evaluation Agent** evaluates candidate answers for correctness against expected concepts.
- **Agent 4: Learning Plan Agent** recommends a learning plan for missing skills using the supplied course dataset.
- Accepts JD/resume uploads in `.txt`, `.md`, `.pdf`, and `.docx`.
- Groups learning recommendations by missing skill, then shows matching internal courses plus Coursera, Udemy, YouTube, and Google learning links.

## Data Used

The supplied dataset is learning/course data, so it is used for the learning-plan agent. Job descriptions and resumes are entered in the app by upload or paste.

On Streamlit Cloud, upload `Course Master List.xlsx` in the sidebar, or include it in the repository as:

```text
data/Course Master List.xlsx
```

## Run

The app runs only the live **CrewAI + OpenAI** workflow. CrewAI currently requires Python `>=3.10` and `<3.14`, so run it from a Python 3.12 or 3.13 virtual environment:

Easiest start:

```powershell
cd C:\Users\326957\Documents\GitHub\recruitment-agent-system
.\start_app.ps1
```

You can also double-click `start_app.cmd` from this project folder.

Manual start:

```powershell
cd C:\Users\326957\Documents\GitHub\recruitment-agent-system
py -3.12 -m venv .venv-crewai
.\.venv-crewai\Scripts\python.exe -m pip install -r requirements-crewai.txt
$env:PYTHONPATH="C:\Users\326957\Documents\GitHub\recruitment-agent-system\src"
.\.venv-crewai\Scripts\python.exe -m streamlit run app.py --server.port 8501
```

After the app opens, paste the OpenAI API key in the sidebar and click **Run Recruitment Agents**. The app accepts the raw key value, quoted key value, or `OPENAI_API_KEY="your_key_here"` format and cleans the value before calling OpenAI.

## CrewAI + OpenAI Mode

The app creates and runs four CrewAI agents: Fit & Gap, Question Generation, Answer Evaluation, and Learning Plan. This is the only execution path in the Streamlit UI. The app validates OpenAI connectivity before starting CrewAI so key, VPN, proxy, or firewall problems fail quickly.

Use the app when you are comfortable sending the JD/resume text to OpenAI for live LLM reasoning.

## Test

```powershell
cd C:\Users\326957\Documents\GitHub\recruitment-agent-system
$env:PYTHONPATH="C:\Users\326957\Documents\GitHub\recruitment-agent-system\src"
.\.venv-crewai\Scripts\python.exe -m unittest discover -s tests -v
```

## OpenAI Key

Do not store API keys in source code. The easiest option is to paste the key in the app sidebar. You can also set it in PowerShell before starting Streamlit:

```powershell
$env:OPENAI_API_KEY="paste_your_openai_key_here"
```

## Deploy On Streamlit Community Cloud

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io).
3. Click **Create app**.
4. Choose repository `Gursimrancoder1208/recruitment-agent-system`.
5. Choose branch `main` or your active branch.
6. Set main file path to:

```text
app.py
```

7. In **Advanced settings**, choose Python `3.12`.
8. In **Secrets**, add:

```toml
OPENAI_API_KEY = "paste_your_openai_key_here"
```

9. Click **Deploy**.
10. After the app opens, upload `Course Master List.xlsx` in the sidebar unless it is included in `data/`.

## Why A Skill Can Show Multiple Courses

If a skill such as Kubernetes has multiple internal course matches, the app groups them under one skill heading and lists the courses below it. External learning buttons point to live search pages on Coursera, Udemy, YouTube, and Google for that skill/course query.

# 📄 AI Resume Screener & Interview Coach

An intelligent resume analysis tool that parses resumes, matches candidates to job roles, scores ATS compatibility, and provides AI-powered interview preparation — all in a Streamlit web app.

---

## ✨ Features

| Feature | Description |
|---|---|
| 📋 Resume Parsing | Extracts name, email, phone, and skills from any PDF resume |
| 🎯 Role Matching | Matches candidate skills to 1000+ job roles with a percentage score |
| 📊 ATS Scoring | Scores resume across 5 dimensions (keyword match, formatting, readability, etc.) |
| 🤖 Interview Prep | AI-generated interview questions tailored to your role and skill gaps |
| 🎤 Mock Interview | Text + voice-based mock interview with answer evaluation and feedback |
| ✏️ Bullet Rewriter | Rewrites weak resume bullets into strong, ATS-friendly versions |
| 🌐 Live Job Search | Searches real job listings via JSearch API (LinkedIn, Indeed, Naukri) |
| 📥 PDF Report | Downloads a full career report with ATS score, roles, and recommendations |
| 👔 Recruiter Dashboard | PIN-protected dashboard to screen multiple resumes against a job description |

---

## 🗂️ Project Structure

```
├── resume_parser_grok.py   # Main Streamlit app (frontend + step flow)
├── resume_logic.py         # Backend: PDF parsing, skill extraction, role ranking
├── ats_scorer.py           # ATS scoring engine (5 dimensions, 100-point scale)
├── grok_llm.py             # All LLM calls via Groq (interview prep, rewriting, evaluation)
├── job_search.py           # Live job search via JSearch / RapidAPI
├── voice_interview.py      # Voice mock interview (AssemblyAI transcription)
├── recruiter_dashboard.py  # Recruiter-facing multi-resume screening dashboard
├── config.py               # Central config loader (reads from .env)
├── .env                    # Secret keys — never commit this (see setup below)
├── .gitignore
└── csv/                    # Skills and job roles datasets
    ├── skills_en.csv
    ├── digitalSkillsCollection_en.csv
    ├── technical_skills.csv
    ├── hr_business_skills.csv
    ├── all_job_post.csv
    └── tech_job_roles.csv
```

---

## 🚀 Getting Started

### 1. Clone the repository

```bash
git clone 
cd ai-resume-screener
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate           # Windows
```

### 3. Install dependencies

```bash
pip install streamlit pymupdf spacy groq assemblyai fpdf2 pandas \
            streamlit-lottie streamlit-pills streamlit-extras python-dotenv \
            requests

python -m spacy download en_core_web_sm
```

### 4. Set up your `.env` file

Create a `.env` file in the project root (copy from the template below). **Never commit this file.**

```env
GROQ_API_KEY=your_groq_api_key
RAPIDAPI_KEY=your_rapidapi_key
ASSEMBLYAI_KEY=your_assemblyai_key
RECRUITER_PIN=your_chosen_pin
CSV_FOLDER=csv
```

#### Where to get the API keys

| Key | Where to get it | Free tier |
|---|---|---|
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com) | Free, generous limits |
| `RAPIDAPI_KEY` | [rapidapi.com](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch) | 200 requests/month free |
| `ASSEMBLYAI_KEY` | [assemblyai.com](https://www.assemblyai.com) | 100 hours/month free |

> **Note:** `ASSEMBLYAI_KEY` is only needed for voice transcription. The app runs in text-only mode without it.

### 5. Add the CSV datasets

Place the following files in the `csv/` folder (or whatever folder you set in `CSV_FOLDER`):

- `skills_en.csv` — ESCO skills dataset (column: `preferredLabel`)
- `digitalSkillsCollection_en.csv` — ESCO digital skills (column: `preferredLabel`)
- `technical_skills.csv` — Technical skills list (column: `Skill Name`)
- `hr_business_skills.csv` — HR/business skills (column: `Skill Name`)
- `all_job_post.csv` — Job postings with skill sets (columns: `job_title`, `job_skill_set`)
- `tech_job_roles.csv` — Tech role-to-skill mapping (columns: `job_title`, `skill`)

### 6. Run the app

```bash
# Main candidate app
streamlit run resume_parser_grok.py

# Recruiter dashboard (separate page)
streamlit run recruiter_dashboard.py
```

---

## 🖥️ How to Use

### Candidate Flow

1. **Upload** — Select your experience level, area of interest, and upload your PDF resume
2. **Extract** — The app parses your resume and detects your skills automatically
3. **Match** — Browse your top 5 recommended roles as clickable cards with match scores
4. **Explore** — Dive into any role to access:
   - ATS score with a breakdown bar chart
   - AI-generated "Why this role?" explanation
   - Interview questions and learning plan
   - Mock interview (text or voice)
   - Resume bullet rewriter
   - Live job listings
5. **Download** — Export a full PDF career report

### Recruiter Flow

1. Open `recruiter_dashboard.py` and enter the recruiter PIN
2. Paste or upload a job description — the AI extracts required and nice-to-have skills
3. Upload multiple candidate resumes (up to 100 PDFs)
4. View ranked candidates with fit %, shortlist status, and skill breakdown
5. Export results as CSV

---

## 📊 ATS Scoring Breakdown

The ATS score is out of 100 and covers five dimensions:

| Dimension | Max Score | What It Checks |
|---|---|---|
| Keyword Match | 30 | Job-specific skills found in resume |
| Section Completeness | 25 | Presence of key sections (Experience, Skills, Education, etc.) |
| Formatting & ATS Compatibility | 20 | Special characters, contact info, word count |
| Readability | 15 | Sentence length, passive voice, vocabulary complexity |
| Keyword Density | 10 | Skill mentions as a percentage of total word count (ideal: 2–8%) |

---

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| PDF Parsing | PyMuPDF (`fitz`) |
| NLP / Skill Extraction | spaCy (`en_core_web_sm`) |
| LLM (Interview & Rewriting) | Groq API — Llama 3.3 70B |
| Voice Transcription | AssemblyAI |
| Job Search | JSearch via RapidAPI |
| Frontend | Streamlit |
| PDF Report Generation | fpdf2 |

> **Note on LLM choice:** The original plan specified GPT-2. GPT-2 is a text-completion model (2019) and cannot reliably follow instructions or generate structured interview content. Groq's Llama 3.3 70B is an instruction-tuned model that produces significantly better results for this use case, with a free API tier.

---

## ⚠️ Common Issues

**`spaCy model not found`**
```bash
python -m spacy download en_core_web_sm
```

**`Missing required environment variable: GROQ_API_KEY`**
Make sure your `.env` file exists in the project root and contains all required keys.

**`CSV Loading Error`**
Ensure the `csv/` folder exists and contains all six required dataset files. Check `CSV_FOLDER` in your `.env` if you renamed the folder.

**Job search returns no results**
The free RapidAPI tier allows 200 requests/month. If you exceed this, searches will silently return empty. Try a broader role name or different location.

**Voice interview not working**
Add your `ASSEMBLYAI_KEY` to `.env`. Without it, the app automatically falls back to text-only mode — you can still type your answers.

---

## 📝 Documentation

All modules are individually documented with docstrings and inline comments:

- `config.py` — How to add/change environment variables
- `ats_scorer.py` — How each scoring dimension is calculated
- `grok_llm.py` — Prompt templates for all LLM features
- `resume_logic.py` — Skill extraction and role ranking logic

---

## 👤 Author

**Kamaleshwar**  
AI Resume Screener & Interview Prep — Academic Project  
Built with Streamlit · Groq · spaCy · PyMuPDF

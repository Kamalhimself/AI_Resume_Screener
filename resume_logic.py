# =====================================================================
# resume_logic.py  —  PURE BACKEND: data loading, extraction, ranking
# No Streamlit UI calls here. Import this into resume_parser_grok.py.
# =====================================================================

from grok_llm import (
    generate_why_this_role, generate_interview_prep, generate_learning_plan,
    generate_mock_interview_question, evaluate_answer, rewrite_resume_bullets,
)
from ats_scorer      import compute_ats_score
from job_search      import render_job_search_tab
from voice_interview import render_voice_interview_tab
from config          import BASE_PATH   # ← was a hardcoded D:\OneDrive\... path

import fitz
import re
import ast
import spacy
import pandas as pd
import streamlit as st   # only used for @st.cache_data and UI-facing error display
import tempfile
import os


# ── spaCy ─────────────────────────────────────────────────────────
try:
    nlp = spacy.load("en_core_web_sm")
except Exception:
    raise RuntimeError(
        "spaCy model not found. Run: python -m spacy download en_core_web_sm"
    )

# ── Special short skills that need exact regex ─────────────────────
SPECIAL_SKILLS = {
    "c++": r"\bc\+\+\b",
    "c#":  r"\bc#\b",
    "r":   r"\br\b",
    "sql": r"\bsql\b",
}


# ── CSV loaders ───────────────────────────────────────────────────
@st.cache_data
def load_skills_db():
    try:
        df         = pd.read_csv(BASE_PATH / "skills_en.csv")
        df_digital = pd.read_csv(BASE_PATH / "digitalSkillsCollection_en.csv")
        df_tech    = pd.read_csv(BASE_PATH / "technical_skills.csv")
        df_hr      = pd.read_csv(BASE_PATH / "hr_business_skills.csv")
    except Exception as e:
        raise RuntimeError(f"CSV Loading Error: {e}\nCheck that BASE_PATH in config.py points to your csv folder.")

    skills_db = []
    skills_db += df.get("preferredLabel",        pd.Series(dtype=str)).dropna().astype(str).str.lower().tolist()
    skills_db += df_digital.get("preferredLabel", pd.Series(dtype=str)).dropna().astype(str).str.lower().tolist()
    skills_db += df_tech.get("Skill Name",        pd.Series(dtype=str)).dropna().astype(str).str.lower().tolist()
    skills_db += df_hr.get("Skill Name",          pd.Series(dtype=str)).dropna().astype(str).str.lower().tolist()

    return sorted(set(skill.strip() for skill in skills_db if len(skill.strip()) > 3))


@st.cache_data
def load_job_roles():
    job_roles = {}

    try:
        df_jobs = pd.read_csv(BASE_PATH / "all_job_post.csv")
        for _, row in df_jobs.iterrows():
            title = str(row["job_title"]).strip()
            title = re.sub(r"[\(\[].*?[\)\]]", "", title)
            title = title.split(" - ")[0].strip()
            title = re.sub(r"\d+", "", title).strip()
            title = re.sub(r"\s+", " ", title).title()
            if not title:
                continue
            try:
                skills_list = ast.literal_eval(row["job_skill_set"])
                if not isinstance(skills_list, list):
                    skills_list = []
            except Exception:
                skills_list = []
            cleaned = [str(s).strip().lower() for s in skills_list if len(str(s).strip()) > 2]
            if title not in job_roles:
                job_roles[title] = []
            job_roles[title].extend(cleaned)
    except Exception:
        pass

    try:
        df_tech_roles = pd.read_csv(BASE_PATH / "tech_job_roles.csv")
        for _, row in df_tech_roles.iterrows():
            title = str(row["job_title"]).strip().title()
            skill = str(row["skill"]).strip().lower()
            if not title or not skill or len(skill) < 2:
                continue
            if title not in job_roles:
                job_roles[title] = []
            job_roles[title].append(skill)
    except Exception as e:
        st.warning(f"tech_job_roles.csv not found or unreadable: {e}")

    return {
        role: sorted(set(skills))
        for role, skills in job_roles.items()
        if len(skills) >= 3
    }


# ── Ranking ────────────────────────────────────────────────────────
def rank_job_roles(candidate_skills, job_roles_dict, top_n=5):
    candidate_set = set(s.lower().strip() for s in candidate_skills)
    ranked = []
    for role, required_skills in job_roles_dict.items():
        required_set = set(s.lower().strip() for s in required_skills if s.strip())
        if not required_set:
            continue
        matched = candidate_set.intersection(required_set)
        score   = round(len(matched) / len(required_set) * 100)
        ranked.append({
            "role":    role,
            "score":   score,
            "matched": sorted(matched),
            "missing": sorted(required_set - candidate_set),
        })
    ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked[:top_n]


# ── Text extractors ────────────────────────────────────────────────
def extract_text(pdf_path) -> str:
    try:
        doc  = fitz.open(pdf_path)
        text = "".join(page.get_text() for page in doc)
        doc.close()
        return text
    except Exception as e:
        raise RuntimeError(f"PDF read error: {e}")


def clean_text(text: str) -> str:
    return " ".join(text.split())


def extract_email(text: str) -> str:
    m = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return m[0] if m else "Not Found"


def extract_phone(text: str) -> str:
    digits = re.sub(r"\D", "", text)
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return digits[2:]
    if len(digits) == 10 and digits[0] in "6789":
        return digits
    m = re.findall(r"(?:91)?([6-9]\d{9})", digits)
    return m[0] if m else "Not Found"


def extract_name(text: str) -> str:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if lines:
        return " ".join(lines[0].split()[:2])
    return "Not Found"


def extract_skills(text: str, skills_db: list) -> list:
    text_lower    = text.lower()
    found         = set()
    skills_db_set = set(skills_db)

    for skill in skills_db:
        if re.search(r"\b" + re.escape(skill) + r"\b", text_lower):
            found.add(skill)

    for skill, pattern in SPECIAL_SKILLS.items():
        if re.search(pattern, text_lower):
            found.add(skill)

    doc = nlp(text[:10000])
    for chunk in doc.noun_chunks:
        phrase = chunk.text.lower().strip()
        if phrase in skills_db_set:
            found.add(phrase)

    for ent in doc.ents:
        phrase = ent.text.lower().strip()
        if phrase in skills_db_set:
            found.add(phrase)

    return sorted(found)


# ── Init (called once by the UI file) ─────────────────────────────
def init_dbs():
    """Returns (SKILLS_DB, JOB_ROLES)"""
    return load_skills_db(), load_job_roles()

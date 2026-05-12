# =====================================================================
# resume_parser_grok.py  —  UPGRADED FRONTEND
# All 10 enhancements:
#   1. Step-based flow (Upload → Extract → Match → Explore)
#   2. Progress bar during processing
#   3. Clickable role cards (replace dropdown)
#   4. Skill icons/emojis
#   5. ATS score bar chart
#   6. Timer in mock interview
#   7. "Why this job matches" in Live Jobs tab
#   8. Recommended next step suggestion box
#   9. Improved loading states (spinners everywhere)
#  10. Download Report (PDF) feature
#
# pip install streamlit streamlit-lottie streamlit-pills
#             streamlit-extras fpdf2
# =====================================================================

import streamlit as st
import tempfile, os, time, requests
from datetime import datetime

from streamlit_lottie import st_lottie
from streamlit_pills  import pills
from streamlit_extras.stylable_container import stylable_container

from resume_logic import (
    init_dbs, extract_text, clean_text,
    extract_email, extract_phone, extract_name, extract_skills,
    rank_job_roles,
)
from grok_llm import (
    generate_why_this_role, generate_interview_prep,
    generate_learning_plan, generate_mock_interview_question,
    evaluate_answer, rewrite_resume_bullets,
    compare_resume_to_jd,
)
from ats_scorer      import compute_ats_score
from job_search      import render_job_search_tab
from voice_interview import render_voice_interview_tab
from fpdf import FPDF

# ── Recruiter dashboard imports ────────────────────────────────────
import re as _re, json as _json
import fitz as _fitz
import pandas as _pd
from grok_llm import get_client as _get_client, call_groq as _call_groq
from config   import BASE_PATH as _BASE_PATH, RECRUITER_PIN as _RECRUITER_PIN

# ──────────────────────────────────────────────────────────────────
# PAGE CONFIG
# ──────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AI Resume Screener",
    page_icon="📄",
    layout="wide",
)

# ──────────────────────────────────────────────────────────────────
# CSS
# ──────────────────────────────────────────────────────────────────
st.markdown("""
<style>


.stApp { background: linear-gradient(135deg, #f8fbff 0%, #eef4ff 100%); }

/* ── Hero ── */
.hero {
    background: linear-gradient(135deg, #1f4fd8, #6c63ff);
    padding: 32px 36px; border-radius: 22px; color: white;
    margin-bottom: 28px; box-shadow: 0 10px 30px rgba(0,0,0,0.12);
}
.hero h1 { font-size: 38px; margin-bottom: 8px; }
.hero p  { font-size: 17px; opacity: 0.92; }

/* ── Step bar ── */
.step-bar {
    display: flex; align-items: center; justify-content: center;
    gap: 0; background: white; border-radius: 18px;
    padding: 18px 28px; box-shadow: 0 4px 16px rgba(0,0,0,0.07);
    border: 1px solid #e5e7eb; margin-bottom: 24px;
}
.step-item {
    display: flex; flex-direction: column; align-items: center;
    gap: 6px; flex: 1; position: relative;
}
.step-item:not(:last-child)::after {
    content: ''; position: absolute; top: 18px;
    left: calc(50% + 20px); right: calc(-50% + 20px);
    height: 2px; background: #e5e7eb;
}
.step-item.done:not(:last-child)::after { background: #4f46e5; }
.step-dot {
    width: 36px; height: 36px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 15px; font-weight: 700; border: 2px solid #e5e7eb;
    background: white; color: #9ca3af; z-index: 1;
}
.step-item.active .step-dot { border-color: #4f46e5; color: #4f46e5; background: #eef2ff; }
.step-item.done   .step-dot { border-color: #4f46e5; background: #4f46e5; color: white; }
.step-label { font-size: 12px; color: #9ca3af; font-weight: 600; }
.step-item.active .step-label { color: #4f46e5; }
.step-item.done   .step-label { color: #374151; }

/* ── Cards ── */
.card {
    background: white; padding: 22px; border-radius: 18px;
    box-shadow: 0 6px 20px rgba(0,0,0,0.07); border: 1px solid #eef1f6;
    margin-bottom: 18px;
}
.metric-card {
    background: white; padding: 20px; border-radius: 16px;
    text-align: center; box-shadow: 0 5px 18px rgba(0,0,0,0.07);
}

/* ── Buttons ── */
.stButton > button {
    background: linear-gradient(135deg, #4f46e5, #7c3aed);
    color: white; border: none; border-radius: 14px;
    padding: 0.75rem 1.2rem; font-weight: 700;
    box-shadow: 0 8px 20px rgba(79,70,229,0.25);
    transition: all 0.2s ease;
}
.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 10px 26px rgba(79,70,229,0.35);
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    gap: 10px; background: #f3f4f6; padding: 8px; border-radius: 18px;
}
.stTabs [data-baseweb="tab"] {
    background: white; border-radius: 14px;
    padding: 10px 18px; border: 1px solid #e5e7eb; font-weight: 600;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, #4f46e5, #7c3aed) !important;
    color: white !important;
}

/* ── Role card ── */
.role-card-btn {
    width: 100%; background: white; border: 1.5px solid #e5e7eb;
    border-radius: 14px; padding: 14px 18px; cursor: pointer;
    transition: all 0.18s; text-align: left; margin-bottom: 8px;
    display: flex; align-items: center; justify-content: space-between;
}
.role-card-btn:hover, .role-card-btn.selected {
    border-color: #4f46e5; background: #eef2ff;
    box-shadow: 0 4px 14px rgba(79,70,229,0.12);
}

/* ── Next step box ── */
.next-step-box {
    background: linear-gradient(135deg, #eef2ff, #fdf4ff);
    border: 1.5px solid #c7d2fe; border-radius: 16px;
    padding: 18px 20px; margin-bottom: 18px;
    display: flex; align-items: flex-start; gap: 14px;
}
.ns-icon { font-size: 26px; flex-shrink: 0; }
.ns-title { font-size: 16px; font-weight: 700; color: #4f46e5; }
.ns-body  { font-size: 14px; color: #6b7280; margin-top: 4px; line-height: 1.5; }

/* ── ATS bar ── */
.ats-row { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.ats-label { width: 140px; font-size: 13px; color: #374151; flex-shrink: 0; text-align: right; }
.ats-track {
    flex: 1; height: 10px; background: #f3f4f6;
    border-radius: 99px; overflow: hidden;
}
.ats-fill { height: 100%; border-radius: 99px; }
.ats-val { font-size: 13px; font-weight: 700; width: 44px; }

/* ── Timer ── */
.timer-wrap {
    display: flex; align-items: center; gap: 16px;
    background: #f9fafb; border-radius: 14px;
    padding: 14px 18px; margin-bottom: 14px; border: 1px solid #e5e7eb;
}
.timer-circle {
    width: 64px; height: 64px; border-radius: 50%;
    border: 5px solid #4f46e5; display: flex; align-items: center;
    justify-content: center; font-size: 18px; font-weight: 800;
    color: #4f46e5; flex-shrink: 0; transition: border-color 0.5s, color 0.5s;
}

/* ── Download ── */
.dl-wrap { text-align: center; padding: 20px; }

/* ── Misc ── */
.small-muted { color: #6b7280; font-size: 15px; }
.section-title {
    font-size: 22px; font-weight: 700; color: #1f2937;
    margin-top: 20px; margin-bottom: 12px;
}
.stProgress > div > div > div > div { background-color: #4f46e5; }
.tag-green  { background: #dcfce7; color: #166534; padding: 3px 10px; border-radius: 99px; font-size: 12px; font-weight: 600; }
.tag-amber  { background: #fef3c7; color: #92400e; padding: 3px 10px; border-radius: 99px; font-size: 12px; font-weight: 600; }
.tag-red    { background: #fee2e2; color: #991b1b; padding: 3px 10px; border-radius: 99px; font-size: 12px; font-weight: 600; }
</style>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────────────
SKILL_ICONS = {
    "python":"🐍","sql":"🗄️","machine learning":"🤖","deep learning":"🧬",
    "tensorflow":"🔬","pytorch":"🔥","r":"📉","statistics":"📐",
    "data visualization":"📊","nlp":"💬","computer vision":"👁️",
    "react":"⚛️","javascript":"📜","node.js":"🟢","docker":"🐳",
    "kubernetes":"⚓","aws":"☁️","gcp":"🌐","azure":"🔵","git":"🔀",
    "java":"☕","c++":"⚡","c#":"🔷","typescript":"💎",
    "mongodb":"🍃","postgresql":"🐘","excel":"📗","tableau":"📈",
    "power bi":"📊","spark":"✨","hadoop":"🐘","scala":"⚡",
}

ROLE_ICONS = {
    "Data Scientist":"🧠","ML Engineer":"🤖","Software Engineer":"💻",
    "Backend Developer":"⚙️","Frontend Developer":"🎨",
    "Full Stack Developer":"🔗","Data Analyst":"📊","DevOps Engineer":"☁️",
    "Product Manager":"📋","Business Analyst":"📈",
}

def skill_with_icon(skill: str) -> str:
    icon = SKILL_ICONS.get(skill.lower(), "🔧")
    return f"{icon} {skill}"

def score_color(score):
    if score >= 70: return "#16a34a"
    if score >= 40: return "#d97706"
    return "#dc2626"

def score_label(score):
    if score >= 70: return "Strong Match 🔥"
    if score >= 40: return "Moderate Match ✅"
    return "Low Match ⚠️"

def score_tag_class(score):
    if score >= 70: return "tag-green"
    if score >= 40: return "tag-amber"
    return "tag-red"

@st.cache_data(show_spinner=False)
def load_lottie(url):
    try:
        r = requests.get(url, timeout=5)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None

def render_step_bar(current_step: int):
    steps = ["📂 Upload", "🔍 Extract", "🎯 Match", "🚀 Explore"]
    html = '<div class="step-bar">'
    for i, label in enumerate(steps, 1):
        if i < current_step:
            cls = "step-item done"
            dot = "✓"
        elif i == current_step:
            cls = "step-item active"
            dot = str(i)
        else:
            cls = "step-item"
            dot = str(i)
        html += f'''
        <div class="{cls}">
            <div class="step-dot">{dot}</div>
            <div class="step-label">{label}</div>
        </div>'''
    html += "</div>"
    st.markdown(html, unsafe_allow_html=True)

def render_ats_bar_chart(ats: dict):
    """Render horizontal bar chart for ATS score breakdown."""
    st.markdown("#### 📊 Score Breakdown")
    breakdown = ats.get("breakdown", {})
    html = ""
    for category, data in breakdown.items():
        pct   = int(data["score"] / data["max"] * 100)
        score = data["score"]
        mx    = data["max"]
        if pct >= 70:
            bar_color, val_color = "#16a34a", "#166534"
        elif pct >= 40:
            bar_color, val_color = "#d97706", "#92400e"
        else:
            bar_color, val_color = "#dc2626", "#991b1b"
        html += f"""
        <div class="ats-row">
            <div class="ats-label">{category}</div>
            <div class="ats-track">
                <div class="ats-fill" style="width:{pct}%; background:{bar_color};"></div>
            </div>
            <div class="ats-val" style="color:{val_color}">{score}/{mx}</div>
        </div>"""
    st.markdown(html, unsafe_allow_html=True)

def render_next_step(score: int, role: str, missing: list):
    """Contextual next-step suggestion based on match score."""
    if score >= 70:
        icon  = "🎯"
        title = "Recommended next step: Start Interview Prep"
        body  = (f"You're a strong match for <b>{role}</b>! Head to the "
                 "Interview Prep tab to generate personalised questions and "
                 "practise with the mock interview feature.")
    elif score >= 40:
        top_missing = ", ".join(missing[:3]) if missing else "key skills"
        icon  = "📚"
        title = "Recommended next step: Fill Skill Gaps"
        body  = (f"Your match score can jump significantly once you add "
                 f"<b>{top_missing}</b>. Check the Learning Plan tab for a "
                 "personalised roadmap.")
    else:
        icon  = "🔄"
        title = "Recommended next step: Explore Other Roles"
        body  = (f"Your current match for <b>{role}</b> is low. Consider "
                 "roles like Data Analyst or Business Analyst where your "
                 "existing skills transfer better.")
    st.markdown(f"""
    <div class="next-step-box">
        <div class="ns-icon">{icon}</div>
        <div>
            <div class="ns-title">{title}</div>
            <div class="ns-body">{body}</div>
        </div>
    </div>""", unsafe_allow_html=True)



def _pdf_safe(text: str) -> str:
    import unicodedata
    replacements = {
        "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u2022": "-", "\u2026": "...",
        "\u00b7": "-", "\u2192": "->", "\u2713": "OK", "\u2714": "OK",
        "\u2715": "X", "\u2716": "X", "\u00a0": " ",
    }
    result = []
    for ch in str(text):
        ch = replacements.get(ch, ch)
        try:
            ch.encode("cp1252")
            result.append(ch)
        except (UnicodeEncodeError, UnicodeDecodeError):
            if unicodedata.category(ch).startswith("L"):
                result.append("?")
    return "".join(result)

def generate_pdf_report(name, email, phone, skills, roles, selected_role,
                         selected_item, ats, experience) -> bytes:
    """Generate a PDF report and return as bytes."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_margins(20, 20, 20)

    # Title
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_fill_color(31, 79, 216)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 14, "AI Resume Screener - Career Report", fill=True, ln=True, align="C")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 8, f"Generated: {datetime.now().strftime('%d %b %Y, %H:%M')}", ln=True, align="C")
    pdf.ln(6)

    # Profile
    pdf.set_text_color(31, 41, 55)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, "Candidate Profile", ln=True)
    pdf.set_font("Helvetica", "", 11)
    for label, val in [("Name", name), ("Email", email), ("Phone", phone), ("Experience", experience)]:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(40, 8, _pdf_safe(label + ":"), ln=False)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 8, _pdf_safe(str(val)), ln=True)
    pdf.ln(4)

    # Skills
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, "Detected Skills", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(20)
    pdf.multi_cell(170, 7, _pdf_safe(", ".join(skills) if skills else "None"))
    pdf.ln(4)

    # Role matches
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, "Top Role Matches", ln=True)
    pdf.set_font("Helvetica", "", 10)
    for item in roles:
        pdf.cell(0, 7, _pdf_safe(f"   {item['role']}: {item['score']}%"), ln=True)
    pdf.ln(4)

    # Selected role detail
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, _pdf_safe(f"Selected Role: {selected_role}"), ln=True)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 7, "Matched Skills:", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(20)
    matched = selected_item.get("matched", [])
    pdf.multi_cell(170, 7, _pdf_safe(", ".join(matched) if matched else "None"))
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 7, "Missing Skills:", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(20)
    missing = selected_item.get("missing", [])
    pdf.multi_cell(170, 7, _pdf_safe(", ".join(missing) if missing else "None"))
    pdf.ln(4)

    # ATS
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, _pdf_safe(f"ATS Score: {ats['total_score']}/100 - {ats['grade']}"), ln=True)
    pdf.set_font("Helvetica", "", 10)
    for cat, data in ats.get("breakdown", {}).items():
        pdf.cell(0, 7, _pdf_safe(f"  {cat}: {data['score']}/{data['max']}"), ln=True)
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 7, "Recommendations:", ln=True)
    pdf.set_font("Helvetica", "", 10)
    for i, rec in enumerate(ats.get("recommendations", []), 1):
        pdf.set_x(20)
        pdf.multi_cell(170, 7, _pdf_safe(f"{i}. {rec}"))
    pdf.ln(4)

    # Footer
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 8, "Generated by AI Resume Screener", ln=True, align="C")

    return bytes(pdf.output(dest="S"))

# ──────────────────────────────────────────────────────────────────
# INIT
# ──────────────────────────────────────────────────────────────────
SKILLS_DB, JOB_ROLES = init_dbs()

LOTTIE_UPLOAD = load_lottie("https://assets9.lottiefiles.com/packages/lf20_ABViugg18Y.json")
LOTTIE_DONE   = load_lottie("https://assets4.lottiefiles.com/packages/lf20_jR229r.json")

INTEREST_OPTIONS = [
    "AI / Machine Learning","Web Development","Data Analytics",
    "Mobile Development","Cloud / DevOps","Finance / Business",
    "HR / Management","Cybersecurity",
]

# Session state defaults
for k, v in [
    ("page", "candidate"),
    ("step", 1), ("raw_text", None), ("clean", None),
    ("name", ""), ("email", ""), ("phone", ""), ("skills", []),
    ("recommended_roles", []), ("selected_role", None),
    ("mock_started", False), ("question_number", 1),
    ("current_question", None), ("chat_history", []),
    ("mock_timer_end", None),
    ("jd_compare_result", None),
]:
    if k not in st.session_state:
        st.session_state[k] = v

# ──────────────────────────────────────────────────────────────────
# SIDEBAR — Navigation
# ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #1f4fd8, #6c63ff);
        padding: 18px 16px; border-radius: 16px; color: white;
        margin-bottom: 20px; text-align: center;
    ">
        <div style="font-size: 32px;">📄</div>
        <div style="font-weight: 700; font-size: 16px; margin-top: 6px;">AI Resume Screener</div>
        <div style="font-size: 12px; opacity: 0.85; margin-top: 4px;">Your career co-pilot</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### 🧭 Navigation")

    current_page = st.session_state.get("page", "candidate")

    if st.button("👤 Candidate App", use_container_width=True,
                 type="primary" if current_page == "candidate" else "secondary"):
        st.session_state.page = "candidate"
        st.rerun()

    if st.button("👔 Recruiter Dashboard", use_container_width=True,
                 type="primary" if current_page == "recruiter" else "secondary"):
        st.session_state.page = "recruiter"
        st.rerun()

    st.divider()

    if current_page == "candidate":
        st.markdown("### 📍 Current Step")
        step_names = {1: "📂 Upload Resume", 2: "🔍 Extracting", 3: "🎯 Role Match", 4: "🚀 Explore"}
        current_step_label = step_names.get(st.session_state.get("step", 1), "📂 Upload Resume")
        st.markdown(f"""
        <div style="
            background: linear-gradient(135deg, #eef2ff, #fdf4ff);
            border: 1.5px solid #c7d2fe; border-radius: 12px;
            padding: 12px 16px; font-weight: 600; color: #4f46e5;
        ">{current_step_label}</div>
        """, unsafe_allow_html=True)

        if st.session_state.get("step", 1) > 1:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("🔄 Start Over", use_container_width=True):
                for k in list(st.session_state.keys()):
                    del st.session_state[k]
                st.rerun()

    st.divider()
    st.caption("Built with Streamlit · Groq · spaCy · PyMuPDF")

# ──────────────────────────────────────────────────────────────────
# RECRUITER DASHBOARD FUNCTION (embedded — one terminal only)
# ──────────────────────────────────────────────────────────────────
_REC_SPECIAL_SKILLS = {
    "c++": r"\bc\+\+\b", "c#": r"\bc#\b",
    "r":   r"\br\b",     "sql": r"\bsql\b",
}
_REC_BLACKLIST = {
    "tamil","hindi","english","telugu","kannada","malayalam",
    "computer science","information technology","fraud detection",
    "operations","apache","amazon","google","microsoft",
    "anna university","india","bangalore","chennai","mumbai",
    "bachelor","master","degree","engineering","science",
    "present","current","summary","objective","profile",
}

@st.cache_data
def _load_skills_db_rec():
    skills_db = []
    for path, col in [
        (_BASE_PATH / "skills_en.csv",                  "preferredLabel"),
        (_BASE_PATH / "digitalSkillsCollection_en.csv", "preferredLabel"),
        (_BASE_PATH / "technical_skills.csv",           "Skill Name"),
        (_BASE_PATH / "hr_business_skills.csv",         "Skill Name"),
    ]:
        try:
            df = _pd.read_csv(path)
            skills_db += df.get(col, _pd.Series(dtype=str)).dropna().astype(str).str.lower().tolist()
        except Exception:
            pass
    return sorted(set(s.strip() for s in skills_db if len(s.strip()) > 3))

def _extract_skills_from_jd(jd_text):
    client = _get_client()
    prompt = f"""You are an expert technical recruiter.
Extract structured information from this job description.
Return ONLY a JSON object (no markdown, no preamble):
{{
  "role_title": "Job title as written in the JD",
  "required_skills": ["skill1", "skill2"],
  "nice_to_have": ["skill1", "skill2"],
  "experience_years": "e.g. 3-5 years",
  "summary": "1 sentence describing the role"
}}
Rules: required_skills 10-20 technical skills; nice_to_have 5-10; lowercase only.
Job Description:\n{jd_text[:4000]}"""
    try:
        raw = _call_groq(client, prompt).strip().replace("```json","").replace("```","").strip()
        m = _re.search(r"\{.*\}", raw, _re.DOTALL)
        return _json.loads(m.group(0) if m else raw)
    except Exception as e:
        return {"role_title":"Unknown","required_skills":[],"nice_to_have":[],
                "experience_years":"N/A","summary":f"Parse error: {e}"}

def _pdf_to_text(pdf_bytes):
    import tempfile as _tf, os as _os
    with _tf.NamedTemporaryFile(delete=False, suffix=".pdf") as f:
        f.write(pdf_bytes); tmp = f.name
    try:
        doc = _fitz.open(tmp)
        text = "".join(p.get_text() for p in doc); doc.close(); return text
    except Exception: return ""
    finally: _os.remove(tmp)

def _rec_extract_skills(text, skills_db):
    tl = text.lower(); found = set()
    for s in skills_db:
        if s in _REC_BLACKLIST: continue
        if _re.search(r"\b" + _re.escape(s) + r"\b", tl): found.add(s)
    for s, pat in _REC_SPECIAL_SKILLS.items():
        if _re.search(pat, tl): found.add(s)
    return sorted(found)

def _rec_score(candidate_skills, required, nice):
    cs = set(s.lower() for s in candidate_skills)
    rs = set(s.lower() for s in required)
    ns = set(s.lower() for s in nice)
    if not rs: return {"score":0,"matched":[],"missing":[],"bonus":[]}
    matched = sorted(cs & rs); missing = sorted(rs - cs); bonus = sorted(cs & ns)
    base  = round(len(matched)/len(rs)*90)
    extra = round(len(bonus)/max(len(ns),1)*10) if ns else 0
    return {"score":min(base+extra,100),"matched":matched,"missing":missing,"bonus":bonus}

def _render_recruiter_dashboard():
    st.title("👔 Recruiter Dashboard")
    st.caption("Upload a Job Description + candidate resumes — AI ranks and shortlists automatically")

    # PIN guard
    if "rec_auth" not in st.session_state:
        st.session_state.rec_auth = False
    if not st.session_state.rec_auth:
        st.markdown("---")
        pin = st.text_input("Enter recruiter PIN", type="password", key="rec_pin_input")
        if st.button("🔐 Login", key="rec_login_btn"):
            if pin == _RECRUITER_PIN:
                st.session_state.rec_auth = True
                st.rerun()
            else:
                st.error("Incorrect PIN")
        return

    # Recruiter settings in sidebar
    with st.sidebar:
        st.divider()
        st.subheader("⚙️ Recruiter Settings")
        min_score = st.slider("Min fit % to shortlist", 0, 100, 50, key="rec_minscore")
        st.slider("Show top N candidates", 3, 50, 10, key="rec_topn")
        if st.button("🚪 Logout", key="rec_logout", use_container_width=True):
            st.session_state.rec_auth = False
            st.rerun()

    min_score = st.session_state.get("rec_minscore", 50)
    SKILLS_DB_REC = _load_skills_db_rec()

    # Step 1: JD input
    st.subheader("Step 1 — Provide Job Description")
    jd_tab1, jd_tab2 = st.tabs(["📋 Paste JD", "📄 Upload JD as PDF"])
    jd_text = ""
    with jd_tab1:
        jd_input = st.text_area("Paste the full job description:", height=180,
                                 placeholder="We are looking for a Senior Data Engineer...",
                                 key="rec_jd_paste")
        if jd_input.strip(): jd_text = jd_input.strip()
    with jd_tab2:
        jd_pdf = st.file_uploader("Upload JD as PDF", type=["pdf"], key="rec_jd_pdf")
        if jd_pdf:
            jd_text = _pdf_to_text(jd_pdf.read())
            st.success("JD extracted from PDF")
            with st.expander("Preview"): st.write(jd_text[:800] + "...")

    if jd_text and st.button("🤖 Analyse JD", type="primary", key="rec_analyse_jd"):
        with st.spinner("Extracting skills from JD..."):
            st.session_state["rec_jd_info"] = _extract_skills_from_jd(jd_text)
            st.session_state.pop("rec_results", None)

    jd_info = st.session_state.get("rec_jd_info")
    if not jd_info:
        return

    st.success(f"**Role:** {jd_info['role_title']}  |  **Experience:** {jd_info['experience_years']}")
    st.caption(jd_info.get("summary",""))
    c1, c2 = st.columns(2)
    with c1:
        st.write("**Required Skills:**")
        st.write(", ".join(jd_info.get("required_skills",[])) or "None")
    with c2:
        st.write("**Nice-to-have:**")
        st.write(", ".join(jd_info.get("nice_to_have",[])) or "None")
    st.divider()

    # Step 2: upload resumes
    st.subheader("Step 2 — Upload Candidate Resumes")
    uploaded_files = st.file_uploader("Upload PDF resumes (up to 100)", type=["pdf"],
                                       accept_multiple_files=True, key="rec_uploads")
    if uploaded_files:
        if st.button(f"🔍 Screen {len(uploaded_files)} Resumes for {jd_info['role_title']}",
                     type="primary", key="rec_screen_btn"):
            required = jd_info.get("required_skills",[])
            nice     = jd_info.get("nice_to_have",[])
            results  = []
            prog = st.progress(0, text="Screening resumes...")
            for i, uf in enumerate(uploaded_files):
                text   = _pdf_to_text(uf.read())
                skills = _rec_extract_skills(text, SKILLS_DB_REC)
                rank   = _rec_score(skills, required, nice)
                lines  = [l.strip() for l in text.split("\n") if l.strip()]
                name   = " ".join(lines[0].split()[:3]) if lines else "Unknown"
                em     = _re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
                email  = em.group() if em else "—"
                digits = _re.sub(r"\D","",text)
                phone  = digits[2:] if len(digits)==12 and digits.startswith("91") else \
                         (digits if len(digits)==10 and digits[0] in "6789" else "—")
                results.append({
                    "Rank":i+1,"Name":name,"Email":email,"Phone":phone,
                    "Fit %":rank["score"],"Matched":len(rank["matched"]),
                    "Missing":len(rank["missing"]),"Bonus":len(rank["bonus"]),
                    "Shortlist":"✅ Yes" if rank["score"]>=min_score else "❌ No",
                    "_matched":rank["matched"],"_missing":rank["missing"],"_bonus":rank["bonus"],
                })
                prog.progress((i+1)/len(uploaded_files), text=f"Processed {i+1}/{len(uploaded_files)}: {name}")
            prog.empty()
            results = sorted(results, key=lambda x: x["Fit %"], reverse=True)
            for i,r in enumerate(results): r["Rank"] = i+1
            st.session_state["rec_results"] = results

    if "rec_results" not in st.session_state:
        return

    results     = st.session_state["rec_results"]
    shortlisted = [r for r in results if r["Shortlist"]=="✅ Yes"]
    st.divider()
    st.subheader("📊 Screening Results")
    m1,m2,m3,m4,m5 = st.columns(5)
    m1.metric("Total Screened", len(results))
    m2.metric("Shortlisted", len(shortlisted))
    m3.metric("Rejection Rate", f"{round((1-len(shortlisted)/max(len(results),1))*100)}%")
    m4.metric("Avg Fit %", f"{round(sum(r['Fit %'] for r in results)/max(len(results),1))}%")
    m5.metric("Top Fit %", f"{results[0]['Fit %']}%" if results else "—")
    st.divider()

    def _render_table(data, key_suffix):
        import pandas as pd2
        cols = ["Rank","Name","Email","Phone","Fit %","Matched","Missing","Bonus","Shortlist"]
        df = pd2.DataFrame(data)[cols]
        def _col(v):
            if v>=70: return "background-color:#d4edda"
            if v>=50: return "background-color:#fff3cd"
            return "background-color:#f8d7da"
        st.dataframe(df.style.map(_col, subset=["Fit %"]), use_container_width=True, hide_index=True)
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇ Export CSV", csv, f"candidates_{key_suffix}.csv",
                           "text/csv", key=f"rec_dl_{key_suffix}")

    t1, t2 = st.tabs([f"✅ Shortlisted ({len(shortlisted)})", f"📋 All Candidates ({len(results)})"])
    with t1:
        if shortlisted: _render_table(shortlisted, "shortlisted")
        else: st.info(f"No candidates met the {min_score}% threshold — lower it in the sidebar.")
    with t2:
        _render_table(results, "all")

    st.divider()
    st.subheader("🔍 Candidate Deep Dive")
    names  = [f"#{r['Rank']} {r['Name']}" for r in results]
    chosen = st.selectbox("Select candidate", names, key="rec_detail_sel")
    idx    = int(chosen.split("#")[1].split(" ")[0]) - 1
    cand   = results[idx] if 0<=idx<len(results) else None
    if cand:
        sc1,sc2,sc3,sc4 = st.columns(4)
        sc1.metric("Fit %", f"{cand['Fit %']}%")
        sc2.metric("Required Matched", cand["Matched"])
        sc3.metric("Skills Missing", cand["Missing"])
        sc4.metric("Bonus Skills", cand["Bonus"])
        d1,d2,d3 = st.columns(3)
        with d1:
            st.write("✅ **Matched**")
            for s in cand["_matched"]: st.write(f"- {s}")
            if not cand["_matched"]: st.write("None")
        with d2:
            st.write("❌ **Missing**")
            for s in cand["_missing"]: st.write(f"- {s}")
            if not cand["_missing"]: st.write("None")
        with d3:
            st.write("⭐ **Bonus**")
            for s in cand["_bonus"]: st.write(f"- {s}")
            if not cand["_bonus"]: st.write("None")
        st.divider()
        if cand["Fit %"] >= min_score:
            st.success(f"✅ **{cand['Name']}** meets the {min_score}% threshold — recommended for interview.")
        else:
            st.warning(f"⚠️ **{cand['Name']}** is below the {min_score}% threshold ({cand['Fit %']}% fit).")

# ══════════════════════════════════════════════════════════════════
# PAGE ROUTER — show recruiter dashboard and stop, otherwise continue
# ══════════════════════════════════════════════════════════════════
if st.session_state.get("page", "candidate") == "recruiter":
    _render_recruiter_dashboard()
    st.stop()

# ──────────────────────────────────────────────────────────────────
# HERO
# ──────────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero">
    <h1>📄 AI Resume Screener &amp; Interview Coach</h1>
    <p>Upload your resume, discover best-fit roles, get ATS feedback,
       prepare for interviews, and download your career report.</p>
</div>
""", unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns(4)
for col, icon, title, sub in [
    (c1, "📋", "Resume Parsing",    "Extract profile details"),
    (c2, "🎯", "Role Matching",     "Clickable role cards"),
    (c3, "🤖", "AI Interview Prep", "Timer + mock interview"),
    (c4, "📥", "PDF Report",        "Download full report"),
]:
    with col:
        st.markdown(
            f'<div class="metric-card">{icon}<br><b>{title}</b>'
            f'<br><span class="small-muted">{sub}</span></div>',
            unsafe_allow_html=True,
        )

st.markdown("<br>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────
# STEP BAR
# ──────────────────────────────────────────────────────────────────
render_step_bar(st.session_state.step)

# ══════════════════════════════════════════════════════════════════
# STEP 1 — UPLOAD
# ══════════════════════════════════════════════════════════════════
if st.session_state.step == 1:
    left_col, right_col = st.columns([2, 1])

    with left_col:
        with stylable_container("upload_box", css_styles="""{
            background: white; border-radius: 20px;
            border: 2px dashed #c7d2fe; padding: 26px;
            box-shadow: 0 4px 16px rgba(79,70,229,0.07);
        }"""):
            st.subheader("🧾 Tell us about yourself")

            experience = st.selectbox(
                "Years of Experience",
                ["Student / Fresher","Junior (1-3 years)",
                 "Mid-level (3-6 years)","Senior (6+ years)"],
            )
            st.session_state["experience"] = experience

            selected_interest = pills(
                "Areas of Interest", INTEREST_OPTIONS,
                index=None, key="interest_pills",
            )
            st.session_state["interests"] = [selected_interest] if selected_interest else []

            uploaded_file = st.file_uploader(
                "Drop your resume (PDF only)", type=["pdf"]
            )

    with right_col:
        if LOTTIE_UPLOAD:
            st_lottie(LOTTIE_UPLOAD, height=230, key="lottie_upload")
        else:
            st.markdown('<div style="text-align:center;font-size:80px;margin-top:40px">📄</div>',
                        unsafe_allow_html=True)

    if not uploaded_file:
        with stylable_container("hint_box", css_styles="""{
            background: linear-gradient(135deg,#f0f4ff,#fdf4ff);
            border-radius: 18px; border: 1px solid #e0e7ff; padding: 22px; margin-top:16px;
        }"""):
            st.markdown("""
            #### 🎯 What you'll get:
            - Your **top 5 recommended job roles** based on your skills
            - A **match score** for each role with clickable role cards
            - A **skill gap analysis** with icons
            - **ATS score bar chart** and recommendations
            - **Mock interview** with a live countdown timer
            - **PDF report** you can download and share
            """)

    if uploaded_file:
        st.session_state["uploaded_file_bytes"] = uploaded_file.read()
        st.session_state["uploaded_file_name"]  = uploaded_file.name
        if st.button("🚀 Analyse My Resume"):
            st.session_state.step = 2
            st.rerun()

# ══════════════════════════════════════════════════════════════════
# STEP 2 — EXTRACT
# ══════════════════════════════════════════════════════════════════
elif st.session_state.step == 2:
    temp_path = None
    try:
        # --- Write temp file ---
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(st.session_state["uploaded_file_bytes"])
            temp_path = tmp.name

        # --- Animated progress bar ---
        st.markdown('<div class="section-title">🔍 Extracting your profile…</div>',
                    unsafe_allow_html=True)
        progress_bar = st.progress(0)
        status       = st.empty()

        for pct, msg in [
            (15, "📖 Reading PDF…"),
            (35, "🔤 Parsing raw text…"),
            (55, "📧 Detecting contact info…"),
            (75, "🛠 Identifying skills…"),
            (90, "🧹 Cleaning data…"),
            (100,"✅ Done!"),
        ]:
            status.markdown(f"**{msg}**")
            progress_bar.progress(pct)
            time.sleep(0.4)

        # --- Actual extraction ---
        raw_text = extract_text(temp_path)
        clean    = clean_text(raw_text)

        st.session_state.raw_text = raw_text
        st.session_state.clean    = clean
        st.session_state.name     = extract_name(raw_text)
        st.session_state.email    = extract_email(clean)
        st.session_state.phone    = extract_phone(clean)
        st.session_state.skills   = extract_skills(clean, SKILLS_DB)

        status.empty()
        progress_bar.empty()

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

    # --- Profile display ---
    st.markdown('<div class="section-title">✅ Extracted Profile</div>', unsafe_allow_html=True)
    p1, p2, p3 = st.columns(3)
    for col, icon, label, value in [
        (p1, "👤", "Name",  st.session_state.name),
        (p2, "📧", "Email", st.session_state.email),
        (p3, "📱", "Phone", st.session_state.phone),
    ]:
        with col:
            with stylable_container(f"profile_{label}", css_styles="""{
                background: white; border-radius: 16px;
                border: 1px solid #e5e7eb; padding: 18px 22px;
                box-shadow: 0 4px 14px rgba(0,0,0,0.06);
            }"""):
                st.markdown(f"**{icon} {label}**")
                st.markdown(f'<span class="small-muted">{value or "Not found"}</span>',
                            unsafe_allow_html=True)

    # --- Skills with icons ---
    with stylable_container("skills_box", css_styles="""{
        background: white; border-radius: 18px;
        border: 1px solid #e5e7eb; padding: 20px 24px;
        margin-top: 12px; box-shadow: 0 4px 14px rgba(0,0,0,0.05);
    }"""):
        st.markdown("**🛠 Detected Skills**")
        if st.session_state.skills:
            pills("", [skill_with_icon(s) for s in st.session_state.skills[:40]],
                  index=None, key="skills_display")
        else:
            st.warning("No skills detected. Check that your PDF contains selectable text.")

    col_back, col_next = st.columns([1, 5])
    with col_back:
        if st.button("← Back"):
            st.session_state.step = 1
            st.rerun()
    with col_next:
        if st.button("Find Matching Roles →"):
            st.session_state.step = 3
            st.rerun()

# ══════════════════════════════════════════════════════════════════
# STEP 3 — MATCH
# ══════════════════════════════════════════════════════════════════
elif st.session_state.step == 3:
    st.markdown('<div class="section-title">🤖 Ranking Best-Fit Roles…</div>',
                unsafe_allow_html=True)

    if not st.session_state.recommended_roles:
        pb  = st.progress(0)
        msg = st.empty()
        for pct, m in [(30,"🔎 Scanning job database…"),(60,"⚖️ Scoring skill matches…"),(100,"🎯 Ranking roles…")]:
            msg.markdown(f"**{m}**")
            pb.progress(pct)
            time.sleep(0.5)
        pb.empty(); msg.empty()
        st.session_state.recommended_roles = rank_job_roles(
            st.session_state.skills, JOB_ROLES,top_n=5
        )

    st.markdown('<div class="section-title">🎯 Click a Role to Explore</div>',
                unsafe_allow_html=True)

    if st.session_state.recommended_roles:
        for item in st.session_state.recommended_roles:
            role_icon = ROLE_ICONS.get(item["role"], "💼")
            tag_cls   = score_tag_class(item["score"])
            color     = score_color(item["score"])

            with stylable_container(f"rc_{item['role'].replace(' ','_')}", css_styles=f"""{{
                background: white; border-radius: 14px;
                border-left: 5px solid {color};
                border-top: 1px solid #f3f4f6;
                border-right: 1px solid #f3f4f6;
                border-bottom: 1px solid #f3f4f6;
                padding: 14px 20px; margin-bottom: 8px;
                box-shadow: 0 3px 12px rgba(0,0,0,0.05);
            }}"""):
                rc1, rc2, rc3 = st.columns([1, 5, 2])
                with rc1:
                    st.markdown(f"<span style='font-size:26px'>{role_icon}</span>",
                                unsafe_allow_html=True)
                with rc2:
                    st.markdown(f"**{item['role']}**")
                    matched_n = len(item.get("matched", []))
                    missing_n = len(item.get("missing", []))
                    st.markdown(
                        f'<span style="font-size:12px;color:#6b7280">'
                        f'✅ {matched_n} matched &nbsp;|&nbsp; ❌ {missing_n} missing</span>',
                        unsafe_allow_html=True,
                    )
                with rc3:
                    st.markdown(
                        f'<span style="color:{color};font-weight:800;font-size:20px">'
                        f'{item["score"]}%</span>',
                        unsafe_allow_html=True,
                    )
                    if st.button(f"Explore →", key=f"pick_{item['role']}"):
                        st.session_state.selected_role = item["role"]
                        st.session_state.step = 4
                        st.rerun()
    else:
        st.warning("No matching roles found. Try uploading a more detailed resume.")

    if st.button("← Back"):
        st.session_state.step = 2
        st.rerun()

# ══════════════════════════════════════════════════════════════════
# STEP 4 — EXPLORE
# ══════════════════════════════════════════════════════════════════
elif st.session_state.step == 4:
    job_role = st.session_state.selected_role
    selected = next(
        (item for item in st.session_state.recommended_roles if item["role"] == job_role),
        st.session_state.recommended_roles[0] if st.session_state.recommended_roles else {},
    )
    score       = selected.get("score", 0)
    experience  = st.session_state.get("experience", "")
    interests   = st.session_state.get("interests", [])

    # ── Role header ──
    role_icon = ROLE_ICONS.get(job_role, "💼")
    with stylable_container("role_header", css_styles="""{
        background: white; border-radius: 18px;
        border: 1px solid #e5e7eb; padding: 22px 26px;
        box-shadow: 0 6px 20px rgba(0,0,0,0.07); margin-bottom: 16px;
    }"""):
        h1, h2, h3 = st.columns([1, 5, 2])
        with h1:
            st.markdown(f"<span style='font-size:40px'>{role_icon}</span>",
                        unsafe_allow_html=True)
        with h2:
            st.markdown(f"## {job_role}")
            st.markdown(
                f'<span style="font-size:14px;color:#6b7280">'
                f'Experience: {experience} &nbsp;|&nbsp; '
                f'Interest: {", ".join(interests) or "Not specified"}</span>',
                unsafe_allow_html=True,
            )
        with h3:
            st.markdown(
                f'<div style="text-align:right">'
                f'<p style="font-size:36px;font-weight:800;color:{score_color(score)};margin:0">{score}%</p>'
                f'<p style="font-size:14px;color:#6b7280;margin:0">{score_label(score)}</p></div>',
                unsafe_allow_html=True,
            )
        st.progress(score / 100)

    # ── Next step recommendation ──
    render_next_step(score, job_role, selected.get("missing", []))

    # ── Tabs ──
    tab_why, tab_match,tab_jd, tab_ats, tab_prep, tab_learn, tab_mock, tab_rw, tab_jobs, tab_voice = st.tabs([
        "🧠 Why This Role",
        "🎯 Match Breakdown",
        "📋 Resume vs JD",
        "📊 ATS Score",
        "💬 Interview Prep",
        "📚 Learning Plan",
        "🎤 Mock Interview",
        "✍ Resume Rewrite",
        "🌍 Live Jobs",
        "🔊 Voice Interview",
    ])

    # ── Tab: Why This Role ──────────────────────────────────────────
    with tab_why:
        st.write("### 🧠 Why This Role Fits You")
        st.write(f"**Experience:** {experience} &nbsp;|&nbsp; **Interests:** {', '.join(interests) or 'None'}")
        if st.button("Generate Explanation", key="why_btn"):
            with st.spinner("Analysing your fit for this role…"):
                try:
                    explanation = generate_why_this_role(
                        selected_role=selected["role"],
                        match_score=selected["score"],
                        matched_skills=selected["matched"],
                        missing_skills=selected["missing"],
                        top_5_roles=[i["role"] for i in st.session_state.recommended_roles],
                        experience=experience, interests=interests,
                    )
                    st.write(explanation)
                except Exception as e:
                    st.error(f"LLM Error: {e}")

    # ── Tab: Match Breakdown ────────────────────────────────────────
    with tab_match:
        st.write("### 🎯 Skill Match Breakdown")
        sc1, sc2, sc3 = st.columns([3, 1, 1])
        with sc1:
            st.progress(score / 100)
            st.markdown(
                f'<p style="font-size:20px;font-weight:800;color:{score_color(score)}">'
                f'{score_label(score)} - {score}%</p>',
                unsafe_allow_html=True,
            )
        with sc2:
            st.metric("✅ Matched", len(selected.get("matched", [])))
        with sc3:
            st.metric("❌ Missing", len(selected.get("missing", [])))

        col_m, col_x = st.columns(2)
        with col_m:
            with stylable_container("matched_box", css_styles="""{
                background: #f0fdf4; border-radius: 16px;
                border: 1px solid #bbf7d0; padding: 16px 20px;
            }"""):
                st.markdown("**✅ Matched Skills**")
                if selected.get("matched"):
                    pills("", [skill_with_icon(s) for s in selected["matched"]],
                          index=None, key="matched_pills")
                else:
                    st.write("None")
        with col_x:
            with stylable_container("missing_box", css_styles="""{
                background: #fff7ed; border-radius: 16px;
                border: 1px solid #fed7aa; padding: 16px 20px;
            }"""):
                st.markdown("**❌ Missing Skills**")
                if selected.get("missing"):
                    pills("", [skill_with_icon(s) for s in selected["missing"]],
                          index=None, key="missing_pills")
                else:
                    st.write("None")

    # ── Tab: ATS Score ──────────────────────────────────────────────
    with tab_ats:
        st.write("### 📊 ATS Resume Score")
        st.caption("How well does your resume score with automated ATS parsers?")

        with st.spinner("Computing ATS score…"):
            ats = compute_ats_score(
                text=st.session_state.raw_text,
                candidate_skills=st.session_state.skills,
                job_required_skills=selected.get("matched", []) + selected.get("missing", []),
                role_name=job_role,
            )

        total = ats["total_score"]
        grade = ats["grade"]

        with stylable_container("ats_score_box", css_styles=f"""{{
            background: white; border-radius: 20px;
            border: 2px solid {score_color(total)};
            padding: 24px; text-align: center; margin-bottom: 16px;
        }}"""):
            st.markdown(
                f'<p style="font-size:52px;font-weight:900;color:{score_color(total)};margin:0">'
                f'{total}<span style="font-size:24px">/100</span></p>'
                f'<p style="font-size:18px;font-weight:700;color:#374151;margin:4px 0">{grade}</p>',
                unsafe_allow_html=True,
            )
            st.progress(total / 100)

        # Bar chart
        render_ats_bar_chart(ats)

        if ats.get("missing_sections"):
            st.write("#### ❌ Missing Sections")
            pills("", ats["missing_sections"], index=None, key="ats_missing_pills")

        if ats.get("recommendations"):
            st.write("#### 💡 Recommendations")
            for i, rec in enumerate(ats["recommendations"], 1):
                st.write(f"{i}. {rec}")

        st.write("#### 📈 Quick Stats")
        qs1, qs2, qs3 = st.columns(3)
        qs1.metric("Word count",       ats.get("word_count", "–"))
        qs2.metric("Keyword density",  f"{ats.get('keyword_density', '–')}%")
        qs3.metric("Missing sections", len(ats.get("missing_sections", [])))

    # ── Tab: Resume vs Job Description ─────────────────────────────
    with tab_jd:
        st.write("### 📋 Resume vs Job Description Comparison")
        st.caption(
            "Paste any job description below. The AI will compare it against your resume "
            "and give you a targeted improvement plan."
        )

        jd_input = st.text_area(
            "Paste the Job Description here:",
            placeholder=(
                "Example:\n"
                "We are looking for a Software Developer with experience in Python, Java, "
                "React, SQL, Spring Boot, REST APIs, Docker, and cloud deployment..."
            ),
            height=220,
            key="jd_paste_input",
        )

        if st.button("🔍 Compare Resume vs JD", key="jd_compare_btn"):
            if not jd_input.strip():
                st.warning("Please paste a job description first.")
            else:
                with st.spinner("Analysing your resume against the job description…"):
                    try:
                        result = compare_resume_to_jd(
                            resume_text=st.session_state.raw_text or "",
                            jd_text=jd_input.strip(),
                            candidate_skills=st.session_state.skills,
                            role=job_role,
                        )
                        st.session_state["jd_compare_result"] = result
                    except Exception as e:
                        st.error(f"LLM Error: {e}")

        result = st.session_state.get("jd_compare_result")

        if result:
            ms = result.get("match_score", 0)
            verdict = result.get("verdict", "")

            with stylable_container("jd_score_box", css_styles=f"""{{
                background: white;
                border-radius: 18px;
                border: 2px solid {score_color(ms)};
                padding: 20px 26px;
                text-align: center;
                margin-bottom: 14px;
            }}"""):
                st.markdown(
                    f'<p style="font-size:48px;font-weight:900;color:{score_color(ms)};margin:0">'
                    f'{ms}<span style="font-size:22px">/100</span></p>'
                    f'<p style="font-size:15px;color:#374151;margin:6px 0 0 0">{verdict}</p>',
                    unsafe_allow_html=True,
                )
                st.progress(ms / 100)

            col1, col2 = st.columns(2)

            with col1:
                st.markdown("#### ✅ Keywords Found")
                matched_kw = result.get("matched_keywords", [])
                if matched_kw:
                    pills("", [skill_with_icon(k) for k in matched_kw], index=None, key="jd_matched_kw_pills")
                else:
                    st.write("None detected")

            with col2:
                st.markdown("#### ❌ Missing Keywords")
                missing_kw = result.get("missing_keywords", [])
                if missing_kw:
                    pills("", [skill_with_icon(k) for k in missing_kw], index=None, key="jd_missing_kw_pills")
                else:
                    st.write("None — great coverage!")

            st.markdown("#### 💪 Strengths")
            for s in result.get("strengths", []):
                st.write(f"✅ {s}")

            st.markdown("#### ⚠️ Gaps")
            for g in result.get("gaps", []):
                st.write(f"❌ {g}")

            st.markdown("#### 🎯 Tailoring Suggestions")
            for i, tip in enumerate(result.get("tailoring_suggestions", []), 1):
                st.write(f"{i}. {tip}")

    # ── Tab: Interview Prep ─────────────────────────────────────────
    with tab_prep:
        st.write("### 💬 Interview Prep")
        if st.button("Generate Interview Questions", key="interview_btn"):
            with st.spinner("Generating personalised questions…"):
                try:
                    result = generate_interview_prep(
                        selected_role=selected["role"],
                        matched_skills=selected["matched"],
                        missing_skills=selected["missing"],
                        experience=experience, interests=interests,
                    )
                    st.write(result or "LLM unavailable - showing fallback.")
                    if not result:
                        for s in selected["matched"][:3]: st.write(f"- Explain your use of {s}.")
                        for s in selected["missing"][:3]: st.write(f"- What do you know about {s}?")
                except Exception as e:
                    st.error(f"LLM Error: {e}")

    # ── Tab: Learning Plan ──────────────────────────────────────────
    with tab_learn:
        st.write("### 📚 Personalised Learning Plan")
        st.write(f"**Experience:** {experience} &nbsp;|&nbsp; **Interests:** {', '.join(interests) or 'None'}")
        if st.button("Generate Learning Plan", key="learning_btn"):
            with st.spinner("Building your learning roadmap…"):
                try:
                    plan = generate_learning_plan(
                        selected_role=selected["role"],
                        missing_skills=selected["missing"],
                        experience=experience, interests=interests,
                    )
                    st.write(plan or "LLM unavailable.")
                    if not plan:
                        for s in selected["missing"][:5]: st.write(f"- Learn {s}")
                except Exception as e:
                    st.error(f"LLM Error: {e}")

    # ── Tab: Mock Interview (with Timer) ────────────────────────────
    with tab_mock:
        st.write("### 🎤 Mock Interview")
        st.write(f"You'll answer **5 questions** for: **{selected['role']}**")
        st.caption("A 90-second timer runs per question - answer in text, then submit.")

        for key, val in [
            ("mock_started", False), ("question_number", 1),
            ("current_question", None), ("chat_history", []),
            ("mock_timer_end", None),
        ]:
            if key not in st.session_state:
                st.session_state[key] = val

        if not st.session_state.mock_started:
            if st.button("▶ Start Mock Interview", key="start_mock"):
                st.session_state.mock_started    = True
                st.session_state.question_number = 1
                st.session_state.chat_history    = []
                with st.spinner("Generating first question…"):
                    st.session_state.current_question = generate_mock_interview_question(
                        selected_role=selected["role"],
                        matched_skills=selected["matched"],
                        missing_skills=selected["missing"],
                        question_number=1, experience=experience,
                    )
                st.session_state.mock_timer_end = time.time() + 90
                st.rerun()

        if st.session_state.mock_started:
            # History
            for chat in st.session_state.chat_history:
                with st.expander(f"Q{st.session_state.chat_history.index(chat)+1}: {chat['question'][:60]}…"):
                    st.markdown(f"**Your answer:** {chat['answer']}")
                    st.info(f"💬 Feedback: {chat['feedback']}")

            if st.session_state.question_number <= 5:
                # Timer
                seconds_left = max(0, int((st.session_state.mock_timer_end or 0) - time.time()))
                mock_interview_timer(seconds_left)

                st.markdown(
                    f"**🤖 Question {st.session_state.question_number}/5:** "
                    f"{st.session_state.current_question}"
                )
                answer = st.text_area(
                    "Your Answer:",
                    key=f"answer_{st.session_state.question_number}",
                )
                if st.button("Submit Answer ✓", key=f"submit_{st.session_state.question_number}"):
                    if answer.strip():
                        with st.spinner("Evaluating your answer…"):
                            feedback = evaluate_answer(
                                question=st.session_state.current_question,
                                answer=answer,
                                selected_role=selected["role"],
                                experience=experience,
                            )
                        st.session_state.chat_history.append({
                            "question": st.session_state.current_question,
                            "answer":   answer,
                            "feedback": feedback,
                        })
                        st.session_state.question_number += 1
                        if st.session_state.question_number <= 5:
                            with st.spinner("Generating next question…"):
                                st.session_state.current_question = generate_mock_interview_question(
                                    selected_role=selected["role"],
                                    matched_skills=selected["matched"],
                                    missing_skills=selected["missing"],
                                    question_number=st.session_state.question_number,
                                    experience=experience,
                                )
                            st.session_state.mock_timer_end = time.time() + 90
                        st.rerun()
                    else:
                        st.warning("Please type your answer before submitting.")
            else:
                if LOTTIE_DONE:
                    st_lottie(LOTTIE_DONE, height=160, key="lottie_done")
                st.success(f"🎉 Mock Interview Complete! You answered all 5 questions for **{selected['role']}**.")
                if st.button("🔄 Restart Interview", key="restart_mock"):
                    for k, v in [
                        ("mock_started", False), ("question_number", 1),
                        ("current_question", None), ("chat_history", []),
                        ("mock_timer_end", None),
                    ]:
                        st.session_state[k] = v
                    st.rerun()

    # ── Tab: Resume Rewrite ─────────────────────────────────────────
    with tab_rw:
        st.write("### ✏️ AI Resume Bullet Rewriter")
        st.caption("Paste weak bullets → get stronger ATS-friendly versions.")

        raw_input = st.text_area(
            "Paste your bullet points (one per line):",
            placeholder="Built ML model for prediction\nWorked on database optimization",
            height=180, key="rewrite_input",
        )
        if st.button("✨ Rewrite with AI", key="rewrite_btn"):
            bullets = [b.strip().lstrip("-*").strip()
                       for b in raw_input.strip().splitlines() if b.strip()]
            if not bullets:
                st.warning("Please paste at least one bullet point.")
            else:
                bullets = bullets[:10]
                with st.spinner(f"Rewriting {len(bullets)} bullet(s) for {selected['role']}…"):
                    try:
                        rewritten = rewrite_resume_bullets(bullets, selected["role"])
                    except Exception as e:
                        st.error(f"Error: {e}")
                        rewritten = []

                if rewritten:
                    st.write("#### Before → After")
                    for orig, new in zip(bullets, rewritten):
                        col_a, col_b = st.columns(2)
                        with col_a:
                            with stylable_container(f"before_{hash(orig)}", css_styles="""{
                                background:#fff7ed; border-radius:12px;
                                border:1px solid #fed7aa; padding:12px 16px;
                            }"""):
                                st.markdown(f"**Before:** {orig}")
                        with col_b:
                            with stylable_container(f"after_{hash(orig)}", css_styles="""{
                                background:#f0fdf4; border-radius:12px;
                                border:1px solid #bbf7d0; padding:12px 16px;
                            }"""):
                                st.markdown(f"**After:** {new}")

                    st.write("#### 📋 Copy-ready bullets")
                    output = "\n".join(f" {b}" for b in rewritten)
                    st.text_area("Select all and copy:", value=output,
                                 height=200, key="rewrite_output")

    # ── Tab: Live Jobs ──────────────────────────────────────────────
    with tab_jobs:
        st.write("### 🌍 Live Job Listings")
        st.caption("Jobs matched to your role, skills, and experience level.")
        render_job_search_tab(
            role=selected["role"],
            matched_skills=selected["matched"],
            experience=experience,
        )
        # "Why this job matches" note — shown above job results
        st.markdown("---")
        st.markdown(
            f'<div class="next-step-box" style="margin-top:12px">'
            f'<div class="ns-icon">🎯</div>'
            f'<div><div class="ns-title">Why these jobs match you</div>'
            f'<div class="ns-body">These listings were filtered for <b>{selected["role"]}</b> roles '
            f'requiring skills you already have: <b>{", ".join(selected["matched"][:4]) or "your core skills"}</b>. '
            f'Your {experience} experience level was also used to filter seniority.</div></div></div>',
            unsafe_allow_html=True,
        )

    # ── Tab: Voice Interview ────────────────────────────────────────
    with tab_voice:
        render_voice_interview_tab(
           selected_role=selected["role"],
           matched_skills=selected["matched"],
           missing_skills=selected["missing"],
           experience=experience,
        )

    # ── Download PDF Report ─────────────────────────────────────────
    st.markdown("---")
    st.markdown('<div class="section-title">📥 Download Your Career Report</div>',
                unsafe_allow_html=True)

    with st.spinner("Preparing PDF…"):
        ats_for_report = compute_ats_score(
            text=st.session_state.raw_text,
            candidate_skills=st.session_state.skills,
            job_required_skills=selected.get("matched", []) + selected.get("missing", []),
            role_name=job_role,
        )

    pdf_bytes = generate_pdf_report(
        name=st.session_state.name,
        email=st.session_state.email,
        phone=st.session_state.phone,
        skills=st.session_state.skills,
        roles=st.session_state.recommended_roles,
        selected_role=job_role,
        selected_item=selected,
        ats=ats_for_report,
        experience=experience,
    )

    dl1, dl2 = st.columns([1, 3])
    with dl1:
        st.download_button(
            label="📥 Download PDF Report",
            data=pdf_bytes,
            file_name=f"resume_report_{st.session_state.name.replace(' ','_') or 'candidate'}.pdf",
            mime="application/pdf",
        )
    with dl2:
        st.caption(
            f"Includes: profile, top {len(st.session_state.recommended_roles)} roles, "
            f"ATS score ({ats_for_report['total_score']}/100), skill gaps, and recommendations."
        )

    if st.button("← Back to Role List"):
        st.session_state.step = 3
        st.rerun()
# =====================================================================
# pages/recruiter_dashboard.py  —  Recruiter Dashboard
# =====================================================================

import streamlit as st
import pandas as pd
import tempfile, os, re, json
import fitz
from grok_llm import get_client, call_groq
from config   import BASE_PATH, RECRUITER_PIN   # ← both were hardcoded before

st.set_page_config(page_title="Recruiter Dashboard", page_icon="👔", layout="wide")

# ── PIN guard ──────────────────────────────────────────────────────
if "recruiter_auth" not in st.session_state:
    st.session_state.recruiter_auth = False

if not st.session_state.recruiter_auth:
    st.title("👔 Recruiter Login")
    st.caption("Demo mode — PIN-based access")
    pin = st.text_input("Enter recruiter PIN", type="password")
    if st.button("Login"):
        if pin == RECRUITER_PIN:
            st.session_state.recruiter_auth = True
            st.rerun()
        else:
            st.error("Incorrect PIN")
    st.stop()

# ── Constants ──────────────────────────────────────────────────────
SPECIAL_SKILLS = {
    "c++": r"\bc\+\+\b",
    "c#":  r"\bc#\b",
    "r":   r"\br\b",
    "sql": r"\bsql\b",
}

SKILL_BLACKLIST = {
    "tamil", "hindi", "english", "telugu", "kannada", "malayalam",
    "computer science", "information technology", "fraud detection",
    "operations", "apache", "amazon", "google", "microsoft",
    "anna university", "india", "bangalore", "chennai", "mumbai",
    "bachelor", "master", "degree", "engineering", "science",
    "present", "current", "summary", "objective", "profile",
}

@st.cache_data
def load_skills_db_rec():
    skills_db = []
    for path, col in [
        (BASE_PATH / "skills_en.csv",                  "preferredLabel"),
        (BASE_PATH / "digitalSkillsCollection_en.csv", "preferredLabel"),
        (BASE_PATH / "technical_skills.csv",           "Skill Name"),
        (BASE_PATH / "hr_business_skills.csv",         "Skill Name"),
    ]:
        try:
            df = pd.read_csv(path)
            skills_db += df.get(col, pd.Series(dtype=str)).dropna().astype(str).str.lower().tolist()
        except Exception:
            pass
    return sorted(set(s.strip() for s in skills_db if len(s.strip()) > 3))

SKILLS_DB = load_skills_db_rec()


# ── LLM: extract skills from JD ───────────────────────────────────
def extract_skills_from_jd(jd_text: str) -> dict:
    client = get_client()
    prompt = f"""
You are an expert technical recruiter.
Extract structured information from this job description.

Return ONLY a JSON object (no markdown, no preamble):
{{
  "role_title": "Job title as written in the JD",
  "required_skills": ["skill1", "skill2", ...],
  "nice_to_have": ["skill1", "skill2", ...],
  "experience_years": "e.g. 3-5 years",
  "summary": "1 sentence describing the role"
}}

Rules:
- required_skills: 10-20 specific technical skills, tools, frameworks
- nice_to_have: 5-10 optional/bonus skills
- Lowercase, concise skill names only
- No generic words like communication, teamwork

Job Description:
{jd_text[:4000]}
"""
    try:
        raw = call_groq(client, prompt).strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            raw = match.group(0)
        return json.loads(raw)
    except Exception as e:
        return {
            "role_title": "Unknown Role",
            "required_skills": [],
            "nice_to_have": [],
            "experience_years": "Not specified",
            "summary": f"Could not parse JD: {e}",
        }


# ── Helpers ────────────────────────────────────────────────────────
def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as f:
        f.write(pdf_bytes)
        tmp = f.name
    try:
        doc  = fitz.open(tmp)
        text = "".join(page.get_text() for page in doc)
        doc.close()
        return text
    except Exception:
        return ""
    finally:
        os.remove(tmp)


def extract_skills_from_resume(text: str) -> list:
    text_lower = text.lower()
    found = set()
    for skill in SKILLS_DB:
        if skill in SKILL_BLACKLIST:
            continue
        if re.search(r"\b" + re.escape(skill) + r"\b", text_lower):
            found.add(skill)
    for skill, pattern in SPECIAL_SKILLS.items():
        if re.search(pattern, text_lower):
            found.add(skill)
    return sorted(found)


def extract_name(text: str) -> str:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    return " ".join(lines[0].split()[:3]) if lines else "Unknown"

def extract_email(text: str) -> str:
    m = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return m.group() if m else "—"

def extract_phone(text: str) -> str:
    digits = re.sub(r"\D", "", text)
    if len(digits) == 10 and digits[0] in "6789":
        return digits
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    return "—"


def score_candidate(candidate_skills: list, required_skills: list, nice_to_have: list) -> dict:
    cs = set(s.lower() for s in candidate_skills)
    rs = set(s.lower() for s in required_skills)
    ns = set(s.lower() for s in nice_to_have)
    if not rs:
        return {"score": 0, "matched": [], "missing": [], "bonus": []}
    matched     = sorted(cs & rs)
    missing     = sorted(rs - cs)
    bonus       = sorted(cs & ns)
    base_score  = round((len(matched) / len(rs)) * 90)
    bonus_score = round((len(bonus) / max(len(ns), 1)) * 10) if ns else 0
    return {
        "score":   min(base_score + bonus_score, 100),
        "matched": matched,
        "missing": missing,
        "bonus":   bonus,
    }


# ── Dashboard UI ───────────────────────────────────────────────────
st.title("👔 Recruiter Dashboard")
st.caption("Upload a Job Description + candidate resumes — AI ranks and shortlists automatically")

with st.sidebar:
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #1f4fd8, #6c63ff);
        padding: 18px 16px; border-radius: 16px; color: white;
        margin-bottom: 20px; text-align: center;
    ">
        <div style="font-size: 32px;">👔</div>
        <div style="font-weight: 700; font-size: 16px; margin-top: 6px;">Recruiter Dashboard</div>
        <div style="font-size: 12px; opacity: 0.85; margin-top: 4px;">Screen &amp; shortlist candidates</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### 🧭 Navigation")
    st.link_button(
    "👤 Open Candidate App →",
    url="http://localhost:8501",
    use_container_width=True,
    )
    st.markdown("""
    <div style="
        background: #f9fafb; border: 1px solid #e5e7eb;
        border-radius: 12px; padding: 10px 14px; margin-bottom: 12px; margin-top: 4px;
    ">
        <div style="color: #6b7280; font-size: 12px;">
            Upload resume · Match roles · Interview prep
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()
    st.subheader("⚙️ Settings")
    min_score = st.slider("Min fit % to shortlist", 0, 100, 50, key="rec_minscore")
    top_n     = st.slider("Show top N candidates",  3, 50,  10, key="rec_topn")
    st.divider()
    if st.button("🚪 Logout", use_container_width=True):
        st.session_state.recruiter_auth = False
        st.rerun()


# ── Step 1: JD Input ──────────────────────────────────────────────
st.subheader("Step 1 — Provide Job Description")
jd_tab1, jd_tab2 = st.tabs(["📋 Paste JD", "📄 Upload JD as PDF"])

jd_text = ""
with jd_tab1:
    jd_input = st.text_area(
        "Paste the full job description:", height=200,
        placeholder="We are looking for a Senior Data Engineer with 5+ years experience in Python, Spark, Kafka...",
        key="jd_paste"
    )
    if jd_input.strip():
        jd_text = jd_input.strip()

with jd_tab2:
    jd_pdf = st.file_uploader("Upload JD as PDF", type=["pdf"], key="jd_pdf_upload")
    if jd_pdf:
        jd_text = extract_text_from_pdf(jd_pdf.read())
        st.success("JD extracted from PDF")
        with st.expander("Preview extracted text"):
            st.write(jd_text[:800] + "...")

if jd_text and st.button("🤖 Analyse JD", type="primary", key="analyse_jd_btn"):
    with st.spinner("Extracting skills and requirements from JD..."):
        jd_info = extract_skills_from_jd(jd_text)
        st.session_state["jd_info"] = jd_info
        st.session_state["jd_text"] = jd_text
        st.session_state.pop("rec_results", None)

jd_info = st.session_state.get("jd_info")

if jd_info:
    st.success(f"**Role:** {jd_info['role_title']}  |  **Experience:** {jd_info['experience_years']}")
    st.caption(jd_info.get("summary", ""))

    c1, c2 = st.columns(2)
    with c1:
        st.write("**Required Skills:**")
        st.write(", ".join(jd_info.get("required_skills", [])) or "None")
    with c2:
        st.write("**Nice-to-have Skills:**")
        st.write(", ".join(jd_info.get("nice_to_have", [])) or "None")

    st.divider()

    # ── Step 2: Upload Resumes ────────────────────────────────────
    st.subheader("Step 2 — Upload Candidate Resumes")
    uploaded_files = st.file_uploader(
        "Upload PDF resumes (up to 100)", type=["pdf"],
        accept_multiple_files=True, key="rec_uploads"
    )

    if uploaded_files:
        if st.button(f"🔍 Screen {len(uploaded_files)} Resumes for {jd_info['role_title']}",
                     type="primary", key="screen_btn"):
            required = jd_info.get("required_skills", [])
            nice     = jd_info.get("nice_to_have", [])
            results  = []

            prog = st.progress(0, text="Screening resumes...")
            for i, uf in enumerate(uploaded_files):
                text   = extract_text_from_pdf(uf.read())
                skills = extract_skills_from_resume(text)
                rank   = score_candidate(skills, required, nice)
                results.append({
                    "Rank":      i + 1,
                    "Name":      extract_name(text),
                    "Email":     extract_email(text),
                    "Phone":     extract_phone(text),
                    "Fit %":     rank["score"],
                    "Matched":   len(rank["matched"]),
                    "Missing":   len(rank["missing"]),
                    "Bonus":     len(rank["bonus"]),
                    "Shortlist": "✅ Yes" if rank["score"] >= min_score else "❌ No",
                    "_skills":   skills,
                    "_matched":  rank["matched"],
                    "_missing":  rank["missing"],
                    "_bonus":    rank["bonus"],
                })
                prog.progress((i + 1) / len(uploaded_files),
                              text=f"Processed {i+1}/{len(uploaded_files)}: {extract_name(text)}")

            prog.empty()
            results = sorted(results, key=lambda x: x["Fit %"], reverse=True)
            for i, r in enumerate(results):
                r["Rank"] = i + 1
            st.session_state["rec_results"] = results


# ── Results ───────────────────────────────────────────────────────
if "rec_results" in st.session_state:
    results     = st.session_state["rec_results"]
    shortlisted = [r for r in results if r["Shortlist"] == "✅ Yes"]

    st.divider()
    st.subheader("📊 Screening Results")

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Screened",  len(results))
    m2.metric("Shortlisted",     len(shortlisted))
    m3.metric("Rejection Rate",  f"{round((1 - len(shortlisted)/max(len(results),1))*100)}%")
    m4.metric("Avg Fit %",       f"{round(sum(r['Fit %'] for r in results)/max(len(results),1))}%")
    m5.metric("Top Fit %",       f"{results[0]['Fit %']}%" if results else "—")

    st.divider()

    def render_table(data, key_suffix):
        cols = ["Rank", "Name", "Email", "Phone", "Fit %", "Matched", "Missing", "Bonus", "Shortlist"]
        df   = pd.DataFrame(data)[cols]
        def color_score(val):
            if val >= 70: return "background-color: #d4edda"
            if val >= 50: return "background-color: #fff3cd"
            return "background-color: #f8d7da"
        st.dataframe(df.style.map(color_score, subset=["Fit %"]),
                     use_container_width=True, hide_index=True)
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇ Export CSV", csv, f"candidates_{key_suffix}.csv",
                           "text/csv", key=f"dl_{key_suffix}")

    tab1, tab2 = st.tabs([
        f"✅ Shortlisted ({len(shortlisted)})",
        f"📋 All Candidates ({len(results)})"
    ])
    with tab1:
        if shortlisted:
            render_table(shortlisted, "shortlisted")
        else:
            st.info(f"No candidates met the {min_score}% threshold — try lowering the minimum fit % in the sidebar.")
    with tab2:
        render_table(results, "all")

    st.divider()
    st.subheader("🔍 Candidate Deep Dive")
    names  = [f"#{r['Rank']} {r['Name']}" for r in results]
    chosen = st.selectbox("Select candidate", names, key="rec_detail_sel")
    idx    = int(chosen.split("#")[1].split(" ")[0]) - 1
    cand   = results[idx] if 0 <= idx < len(results) else None

    if cand:
        sc1, sc2, sc3, sc4 = st.columns(4)
        sc1.metric("Fit %",            f"{cand['Fit %']}%")
        sc2.metric("Required Matched", cand["Matched"])
        sc3.metric("Skills Missing",   cand["Missing"])
        sc4.metric("Bonus Skills",     cand["Bonus"])

        d1, d2, d3 = st.columns(3)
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
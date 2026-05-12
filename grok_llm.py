# =====================================================================
# grok_llm.py  —  All Groq / LLM calls
# =====================================================================

from groq import Groq
from config import GROQ_API_KEY   # ← was hardcoded before

MODEL_NAME = "llama-3.3-70b-versatile"


def get_client():
    return Groq(api_key=GROQ_API_KEY)


def call_groq(client, prompt):
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content


# ── rest of the file stays exactly the same from here ─────────────
def build_why_role_prompt(selected_role, match_score, matched_skills, missing_skills, top_5_roles, experience, interests):
    return f"""
You are helping explain a job recommendation from a resume screener.

Candidate profile:
- Experience level: {experience}
- Areas of interest: {", ".join(interests) if interests else "None"}

Candidate was recommended this selected role:
- Role: {selected_role}
- Match score: {match_score}%

Matched skills:
{", ".join(matched_skills) if matched_skills else "None"}

Missing skills:
{", ".join(missing_skills) if missing_skills else "None"}

Top 5 recommended roles:
{", ".join(top_5_roles) if top_5_roles else "None"}

Task:
Explain in simple, professional language:
1. Why this selected role was recommended
2. Which matched skills contributed most
3. Why the score is not higher
4. How the role fits the candidate's experience and interests
5. How the other recommended roles are related

Rules:
- Keep it concise
- Use 4 short bullet points
- Keep the tone professional and encouraging
- Do not invent skills
- Base everything only on the provided data
"""

def generate_why_this_role(selected_role, match_score, matched_skills, missing_skills, top_5_roles, experience, interests):
    client = get_client()
    prompt = build_why_role_prompt(
        selected_role=selected_role,
        match_score=match_score,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        top_5_roles=top_5_roles,
        experience=experience,
        interests=interests
    )
    try:
        return call_groq(client, prompt)
    except Exception as e:
        raise Exception(f"Groq error: {e}")


def build_interview_prompt(selected_role, matched_skills, missing_skills, experience, interests):
    return f"""
You are an AI interview coach.

Candidate profile:
- Experience level: {experience}
- Areas of interest: {", ".join(interests) if interests else "None"}

Candidate is preparing for the role:
{selected_role}

Skills the candidate already has:
{", ".join(matched_skills) if matched_skills else "None"}

Skills the candidate is missing:
{", ".join(missing_skills) if missing_skills else "None"}

Task:
Generate interview preparation content in 3 sections:

1. Questions on candidate's existing skills (to verify knowledge)
2. Questions on missing skills (to help preparation)
3. Role-based interview questions

Rules:
- Keep questions clear and practical
- Avoid repetition
- Limit to 2 questions per section
- Keep difficulty suitable for the candidate's experience level
- Align examples with the candidate's stated interests when relevant
- Keep it concise and structured
- Use headings and bullet points
"""

def generate_interview_prep(selected_role, matched_skills, missing_skills, experience, interests):
    client = get_client()
    prompt = build_interview_prompt(
        selected_role=selected_role,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        experience=experience,
        interests=interests
    )
    try:
        return call_groq(client, prompt)
    except Exception:
        return None


def build_learning_plan_prompt(selected_role, missing_skills, experience, interests):
    return f"""
You are an AI career mentor.

Candidate profile:
- Target Role: {selected_role}
- Experience Level: {experience}
- Areas of Interest: {", ".join(interests) if interests else "None"}

Skills the candidate is missing:
{", ".join(missing_skills) if missing_skills else "None"}

Task:
Create a structured learning roadmap to help the candidate improve for this role.

Output format:

### 1. Priority Skills to Learn
- List 4-6 important missing skills (from above)

### 2. Learning Roadmap (Step-by-step)
- Step 1: Basics
- Step 2: Intermediate
- Step 3: Advanced

### 3. Suggested Resources
- Mention platforms (YouTube, Coursera, etc.)
- Keep generic (no links)

### 4. Project Ideas
- Give 2 practical project ideas related to the role

Rules:
- Keep it beginner-friendly if the candidate is a fresher
- Be practical and realistic
- Avoid unnecessary theory
- Keep it concise and structured
"""

def generate_learning_plan(selected_role, missing_skills, experience, interests):
    client = get_client()
    prompt = build_learning_plan_prompt(
        selected_role=selected_role,
        missing_skills=missing_skills,
        experience=experience,
        interests=interests
    )
    try:
        return call_groq(client, prompt)
    except Exception as e:
        raise Exception(f"Groq error: {e}")


def generate_mock_interview_question(selected_role, matched_skills, missing_skills, question_number, experience):
    client = get_client()
    prompt = f"""
You are an AI interviewer conducting a mock interview.

Role: {selected_role}
Experience Level: {experience}
Candidate Skills: {", ".join(matched_skills) if matched_skills else "None"}
Missing Skills: {", ".join(missing_skills) if missing_skills else "None"}
Question Number: {question_number} of 5

Generate ONE interview question for question number {question_number}.
- Questions 1-2: Based on existing skills
- Questions 3-4: Based on missing skills
- Question 5: A behavioral/situational question for the role

Return ONLY the question, nothing else.
"""
    try:
        return call_groq(client, prompt).strip()
    except Exception as e:
        raise Exception(f"Groq error: {e}")


def evaluate_answer(question, answer, selected_role, experience):
    client = get_client()
    prompt = f"""
You are an AI interview evaluator.

Role: {selected_role}
Experience Level: {experience}

Question asked: {question}
Candidate's answer: {answer}

Evaluate the answer and provide:
1. Score: X/10
2. What was good about the answer
3. What was missing or could be improved
4. A model answer in 2-3 sentences

Keep it concise and encouraging.
"""
    try:
        return call_groq(client, prompt).strip()
    except Exception as e:
        raise Exception(f"Groq error: {e}")


def build_resume_rewrite_prompt(bullets: list[str], role: str) -> str:
    bullets_text = "\n".join(f"- {b}" for b in bullets)
    return f"""
You are an expert resume writer.

The candidate is applying for: {role}

Rewrite each of the following resume bullet points to be:
1. Strong and action-verb-led (Developed, Engineered, Automated, etc.)
2. Quantified with plausible metrics where possible (%, time saved, users, etc.)
3. Specific about tools/tech mentioned (add Python, SQL, etc. if implied)
4. ATS-friendly — include relevant keywords for the role

Input bullets:
{bullets_text}

Output format (strict):
Return ONLY a JSON array of rewritten bullets, one string per bullet.
Example: ["Engineered a Python-based ETL pipeline reducing data processing time by 40%", "..."]
No explanation, no markdown, no preamble. Just the JSON array.
"""

def rewrite_resume_bullets(bullets: list[str], role: str) -> list[str]:
    import json
    client = get_client()
    prompt = build_resume_rewrite_prompt(bullets, role)
    try:
        raw = call_groq(client, prompt).strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)
        if isinstance(result, list):
            return result
        return bullets
    except Exception as e:
        raise Exception(f"Groq rewrite error: {e}")


def evaluate_voice_answer(question: str, transcribed_answer: str, selected_role: str, experience: str) -> dict:
    import json
    client = get_client()
    filler_words = ["um", "uh", "like", "you know", "basically", "actually",
                    "literally", "so", "right", "okay", "hmm", "er"]
    answer_lower = transcribed_answer.lower()
    filler_count = sum(answer_lower.split().count(w) for w in filler_words)

    prompt = f"""
You are an AI interview evaluator assessing a spoken answer.

Role: {selected_role}
Experience Level: {experience}
Question: {question}
Transcribed answer: {transcribed_answer}
Detected filler words: {filler_count}

Evaluate and respond ONLY with a JSON object (no markdown, no preamble):
{{
  "score": <integer 1-10>,
  "content_feedback": "<2-3 sentences on what was good and what was missing>",
  "communication_note": "<1 sentence on clarity and delivery>",
  "model_answer": "<ideal answer in 2-3 sentences>"
}}
"""
    try:
        raw = call_groq(client, prompt).strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)
        result["filler_count"] = filler_count
        return result
    except Exception as e:
        return {
            "score": 0,
            "content_feedback": f"Evaluation error: {e}",
            "communication_note": "",
            "model_answer": "",
            "filler_count": filler_count
        }


def compare_resume_to_jd(resume_text, jd_text, candidate_skills=None, role=""):
    import json, re
    candidate_skills = candidate_skills or []
    client = get_client()

    prompt = f"""
You are an expert ATS resume evaluator.

Compare the candidate resume with the given job description.

Return ONLY valid JSON in this exact format:
{{
  "match_score": 0,
  "verdict": "short verdict",
  "matched_keywords": ["keyword1", "keyword2"],
  "missing_keywords": ["keyword1", "keyword2"],
  "strengths": ["strength1", "strength2"],
  "gaps": ["gap1", "gap2"],
  "tailoring_suggestions": ["suggestion1", "suggestion2"]
}}

Rules:
- match_score must be between 0 and 100
- Focus mainly on TECHNICAL skills, tools, frameworks, and responsibilities
- Avoid generic words like communication, teamwork, etc.
- Keep output strictly JSON only

Role: {role}

Candidate Skills:
{", ".join(candidate_skills)}

Resume:
{resume_text[:4000]}

Job Description:
{jd_text[:3000]}
"""
    try:
        raw = call_groq(client, prompt).strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            raw = match.group(0)
        result = json.loads(raw)
        return {
            "match_score":          int(result.get("match_score", 0)),
            "verdict":              result.get("verdict", ""),
            "matched_keywords":     result.get("matched_keywords", []),
            "missing_keywords":     result.get("missing_keywords", []),
            "strengths":            result.get("strengths", []),
            "gaps":                 result.get("gaps", []),
            "tailoring_suggestions":result.get("tailoring_suggestions", []),
        }
    except Exception as e:
        return {
            "match_score": 0,
            "verdict": f"Error in JD comparison: {e}",
            "matched_keywords": [], "missing_keywords": [],
            "strengths": [], "gaps": [], "tailoring_suggestions": [],
        }

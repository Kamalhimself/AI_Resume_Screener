# =====================================================================
# ats_scorer.py  —  Feature 1: ATS Resume Score
# Drop this file next to resume_parser_grok.py and import it.
# =====================================================================

import re
import math
from collections import Counter


# ── Section detection ──────────────────────────────────────────────
SECTION_PATTERNS = {
    "Contact Info":    r"(email|phone|linkedin|github|location|address)",
    "Summary":         r"(summary|objective|profile|about me)",
    "Experience":      r"(experience|work history|employment|internship)",
    "Education":       r"(education|degree|university|college|b\.tech|b\.e|mba)",
    "Skills":          r"(skills|technologies|tech stack|competencies)",
    "Projects":        r"(projects|personal projects|academic projects)",
    "Certifications":  r"(certif|credential|license|course)",
    "Achievements":    r"(achievement|award|honor|recognition)",
}

# ATS red flags — patterns that break parsing bots
GRAPHIC_PATTERNS = [
    r"[│┃┆┇┊┋╎╏║]",          # box-drawing chars (copy from Word tables)
    r"[►▶■□▪▫◆◇★☆✓✔✗✘]",  # decorative bullets
    r"[←→↑↓↔↕]",             # arrow chars
]

CONTACT_FIELDS = {
    "email":   r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    "phone":   r"(\+?91[\s\-]?)?[6-9]\d{9}",
    "linkedin": r"linkedin\.com/in/",
}

# Readability helpers
def _avg_words_per_sentence(text: str) -> float:
    sentences = re.split(r"[.!?]+", text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    if not sentences:
        return 0
    return sum(len(s.split()) for s in sentences) / len(sentences)

def _avg_word_length(text: str) -> float:
    words = re.findall(r"\b\w+\b", text)
    if not words:
        return 0
    return sum(len(w) for w in words) / len(words)

def _passive_voice_ratio(text: str) -> float:
    """Rough passive voice detection."""
    passive = re.findall(r"\b(was|were|is|are|been|being)\s+\w+ed\b", text.lower())
    sentences = re.split(r"[.!?]+", text)
    total = max(len(sentences), 1)
    return len(passive) / total


# ── Main scorer ────────────────────────────────────────────────────
def compute_ats_score(text: str, candidate_skills: list[str], job_required_skills: list[str],role_name: str = "") -> dict:
    """
    Returns a dict with:
      total_score  (0–100)
      breakdown    {category: {"score": x, "max": y, "notes": [...]}}
      missing_sections
      recommendations
    """
    text_lower = text.lower()
    breakdown = {}
    recommendations = []
    missing_sections = []

    # ── 1. Keyword Score (30 pts) ──────────────────────────────────
    kw_score = 0
    kw_notes = []
    if job_required_skills:
        matched = [s for s in job_required_skills if s.lower() in text_lower]
        ratio = len(matched) / len(job_required_skills)
        kw_score = round(ratio * 30)
        kw_notes.append(f"{len(matched)}/{len(job_required_skills)} job keywords found")
        if ratio < 0.4:
            recommendations.append("Add more role-specific keywords from the job description.")
        if ratio < 0.6:
            recommendations.append(f"Missing key skills: {', '.join([s for s in job_required_skills if s.lower() not in text_lower][:5])}")
    else:
        kw_score = 20  # no target role selected
        kw_notes.append("No target role selected — score estimated from extracted skills")

    # Keyword density
    word_count = len(text.split())
    skill_hits = sum(text_lower.count(s.lower()) for s in candidate_skills)
    density = (skill_hits / word_count * 100) if word_count else 0
    kw_notes.append(f"Keyword density: {density:.1f}% (ideal: 2–8%)")
    if density > 10:
        recommendations.append("Keyword stuffing detected — reduce repeated skill mentions.")
        kw_score = max(0, kw_score - 5)
    elif density < 1.5:
        recommendations.append("Keyword density is too low — mention your skills more naturally throughout the resume.")

    breakdown["Keyword Match"] = {"score": kw_score, "max": 30, "notes": kw_notes}

    # ── 2. Section Completeness (25 pts) ──────────────────────────
    section_hits = {}
    for section, pattern in SECTION_PATTERNS.items():
        found = bool(re.search(pattern, text_lower))
        section_hits[section] = found
        if not found:
            missing_sections.append(section)

    # Weight sections differently
    critical = ["Contact Info", "Experience", "Skills", "Education"]
    bonus    = ["Summary", "Projects", "Certifications", "Achievements"]

    critical_found = sum(1 for s in critical if section_hits.get(s, False))
    bonus_found    = sum(1 for s in bonus    if section_hits.get(s, False))

    section_score = round((critical_found / len(critical)) * 18) + round((bonus_found / len(bonus)) * 7)
    section_notes = [f"Critical sections: {critical_found}/{len(critical)}", f"Bonus sections: {bonus_found}/{len(bonus)}"]

    if missing_sections:
        recommendations.append(f"Add missing sections: {', '.join(missing_sections[:3])}")

    breakdown["Section Completeness"] = {"score": section_score, "max": 25, "notes": section_notes}

    # ── 3. Formatting / ATS Compatibility (20 pts) ────────────────
    fmt_score = 20
    fmt_notes = []

    graphic_hits = sum(len(re.findall(p, text)) for p in GRAPHIC_PATTERNS)
    if graphic_hits > 5:
        fmt_score -= 8
        fmt_notes.append(f"Detected {graphic_hits} special/graphic characters — ATS bots may misread these")
        recommendations.append("Remove decorative symbols, table borders, and icons — use plain text bullets.")
    elif graphic_hits > 0:
        fmt_score -= 3
        fmt_notes.append(f"{graphic_hits} special characters detected — minor risk")

    # Check for contact info
    missing_contact = []
    for field, pattern in CONTACT_FIELDS.items():
        if not re.search(pattern, text_lower):
            missing_contact.append(field)
    if missing_contact:
        fmt_score -= len(missing_contact) * 3
        fmt_notes.append(f"Missing contact fields: {', '.join(missing_contact)}")
        recommendations.append(f"Add your {', '.join(missing_contact)} to the contact section.")

    # Page length heuristic
    if word_count < 200:
        fmt_score -= 5
        fmt_notes.append("Resume seems very short (<200 words)")
        recommendations.append("Expand your resume with more project details and responsibilities.")
    elif word_count > 1200:
        fmt_score -= 3
        fmt_notes.append("Resume may be too long (>1200 words) — keep to 1–2 pages")
        recommendations.append("Trim resume to 1–2 pages — focus on the most relevant experience.")
    else:
        fmt_notes.append(f"Word count: {word_count} (good range)")

    fmt_score = max(0, fmt_score)
    breakdown["Formatting & ATS Compatibility"] = {"score": fmt_score, "max": 20, "notes": fmt_notes}

    # ── 4. Readability Score (15 pts) ─────────────────────────────
    read_score = 15
    read_notes = []

    avg_sentence_len = _avg_words_per_sentence(text)
    passive_ratio = _passive_voice_ratio(text)
    avg_word_len = _avg_word_length(text)

    if avg_sentence_len > 25:
        read_score -= 4
        read_notes.append(f"Long sentences avg {avg_sentence_len:.0f} words — aim for under 20")
        recommendations.append("Break long sentences into shorter, punchy bullet points.")
    elif avg_sentence_len < 5:
        read_score -= 2
        read_notes.append("Sentences are very short — add more context to bullets")
    else:
        read_notes.append(f"Sentence length: {avg_sentence_len:.0f} words (good)")

    if passive_ratio > 0.3:
        read_score -= 3
        read_notes.append(f"High passive voice usage ({passive_ratio:.0%}) — use active verbs")
        recommendations.append("Replace passive phrases like 'was responsible for' with action verbs like 'Led', 'Built', 'Designed'.")

    if avg_word_len > 7:
        read_score -= 2
        read_notes.append("Complex vocabulary — simplify where possible")

    read_score = max(0, read_score)
    breakdown["Readability"] = {"score": read_score, "max": 15, "notes": read_notes}

    # ── 5. Keyword Density Detail (10 pts) ────────────────────────
    density_score = 10
    density_notes = []

    if 2.0 <= density <= 8.0:
        density_notes.append(f"Density {density:.1f}% is in the ideal range (2–8%)")
    elif density < 2.0:
        density_score -= 5
        density_notes.append(f"Density {density:.1f}% is too low — add more skill mentions")
    else:
        density_score -= 4
        density_notes.append(f"Density {density:.1f}% may trigger spam filters — reduce repetition")

    # Top repeated words (excluding stopwords)
    stopwords = {"and", "the", "to", "of", "in", "a", "for", "with", "on", "is", "at", "by", "an", "or", "be", "as"}
    words = [w.lower() for w in re.findall(r"\b[a-zA-Z]{4,}\b", text) if w.lower() not in stopwords]
    top_words = Counter(words).most_common(5)
    density_notes.append("Top keywords: " + ", ".join(f"{w}({c})" for w, c in top_words))

    breakdown["Keyword Density"] = {"score": density_score, "max": 10, "notes": density_notes}

    # ── Total ──────────────────────────────────────────────────────
    total = sum(v["score"] for v in breakdown.values())

    # Grade
    if total >= 85:
        grade, color = "Excellent", "success"
    elif total >= 70:
        grade, color = "Good", "success"
    elif total >= 50:
        grade, color = "Needs Work", "warning"
    else:
        grade, color = "Poor", "error"

    # Deduplicate recommendations
    seen = set()
    unique_recs = []
    for r in recommendations:
        if r not in seen:
            seen.add(r)
            unique_recs.append(r)

    return {
        "total_score": total,
        "max_score": 100,
        "grade": grade,
        "color": color,
        "role_name": role_name,        # ← add
        "breakdown": breakdown,
        "missing_sections": missing_sections,
        "recommendations": unique_recs,
        "word_count": word_count,
        "keyword_density": round(density, 1),
        "role_keyword_match": {         # ← add
            "matched": [s for s in job_required_skills if s.lower() in text_lower],
            "missing": [s for s in job_required_skills if s.lower() not in text_lower],
            "total":   len(job_required_skills),
        } if job_required_skills else None,
    }

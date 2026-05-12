# =====================================================================
# job_search.py  —  Live job search via JSearch / RapidAPI
# =====================================================================

import http.client
import json
import urllib.parse
import streamlit as st
from config import RAPIDAPI_KEY   # ← was hardcoded before

JSEARCH_HOST = "jsearch.p.rapidapi.com"

JSEARCH_HEADERS = {
    "x-rapidapi-key":  RAPIDAPI_KEY,
    "x-rapidapi-host": JSEARCH_HOST,
    "Content-Type":    "application/json",
}

INDIA_CITIES = [
    "India", "Bangalore, India", "Mumbai, India", "Hyderabad, India",
    "Chennai, India", "Pune, India", "Delhi NCR, India", "Kolkata, India",
]

OTHER_LOCATIONS = {
    "United States":      ("us", "United States"),
    "United Kingdom":     ("gb", "United Kingdom"),
    "Remote (Worldwide)": (None, "remote"),
}

DATE_POSTED_OPTIONS = {
    "Any time":   "all",
    "Past month": "month",
    "Past week":  "week",
    "Past 3 days": "3days",
    "Today":      "today",
}

EXP_LEVEL_MAP = {
    "Fresher / Intern": "no_experience",
    "Junior (1–3 yrs)": "under_3_years_experience",
    "Mid (3–6 yrs)":    "more_than_3_years_experience",
    "Senior (6+ yrs)":  "more_than_3_years_experience",
}


def _call_jsearch(params: dict) -> dict:
    query_string = urllib.parse.urlencode(params)
    endpoint     = f"/search?{query_string}"
    conn = http.client.HTTPSConnection(JSEARCH_HOST)
    conn.request("GET", endpoint, headers=JSEARCH_HEADERS)
    res  = conn.getresponse()
    raw  = res.read().decode("utf-8")
    conn.close()
    if res.status != 200:
        try:
            body = json.loads(raw)
            msg  = body.get("message") or body.get("error") or raw[:300]
        except Exception:
            msg = raw[:300]
        raise RuntimeError(f"HTTP {res.status}: {msg}")
    return json.loads(raw)


def search_jobs(role, skills, experience="Fresher / Intern",
                location_query="India", country_code="in",
                date_posted="all", num_results=10) -> list:
    skill_prefix = f"{skills[0]} " if skills else ""
    query = f"{skill_prefix}{role} jobs in {location_query}"
    params = {
        "query":            query,
        "page":             "1",
        "num_pages":        "1",
        "date_posted":      date_posted,
        "job_requirements": EXP_LEVEL_MAP.get(experience, "no_experience"),
        "employment_types": "FULLTIME,PARTTIME,INTERN,CONTRACTOR",
    }
    if country_code:
        params["country"] = country_code
    try:
        data = _call_jsearch(params)
        jobs = data.get("data", [])
        if not jobs:
            st.info(f"No results for: `{query}` — try a broader role name or different location.")
            return []
        return _format_jobs(jobs[:num_results])
    except RuntimeError as e:
        if "429" in str(e):
            st.warning("Rate limit hit — free tier is 200 requests/month. Try again next month.")
        else:
            st.warning(f"Job search API error: {e}")
        return []
    except http.client.HTTPException as e:
        st.warning(f"Connection error: {e} — check your internet and try again.")
        return []
    except Exception as e:
        st.warning(f"Unexpected error: {e}")
        return []


def _format_jobs(raw_jobs: list) -> list:
    formatted = []
    for job in raw_jobs:
        sal_min  = job.get("job_min_salary")
        sal_max  = job.get("job_max_salary")
        sal_curr = job.get("job_salary_currency", "INR")
        sal_per  = job.get("job_salary_period") or ""
        if sal_min and sal_max:
            salary = f"{sal_curr} {sal_min:,.0f} – {sal_max:,.0f}" + (f" / {sal_per}" if sal_per else "")
        elif sal_min:
            salary = f"{sal_curr} {sal_min:,.0f}+" + (f" / {sal_per}" if sal_per else "")
        else:
            salary = "Not disclosed"

        city    = job.get("job_city")    or ""
        state   = job.get("job_state")   or ""
        country = job.get("job_country") or ""
        parts   = [p for p in [city, state, country] if p]
        location = ", ".join(parts) if parts else "Location N/A"
        if job.get("job_is_remote"):
            location = "Remote" + (f" ({location})" if parts else "")

        raw_date = job.get("job_posted_at_datetime_utc") or ""
        posted   = raw_date[:10] if raw_date else "Recent"

        formatted.append({
            "title":       job.get("job_title", "N/A"),
            "company":     job.get("employer_name", "N/A"),
            "logo":        job.get("employer_logo"),
            "location":    location,
            "remote":      bool(job.get("job_is_remote")),
            "type":        (job.get("job_employment_type") or "").replace("_", " ").title(),
            "salary":      salary,
            "posted":      posted,
            "apply_url":   job.get("job_apply_link") or job.get("job_google_link") or "#",
            "source":      job.get("job_publisher") or "",
            "description": (job.get("job_description") or "")[:350].strip() + "…",
            "highlights":  (job.get("job_highlights") or {}).get("Qualifications", [])[:4],
        })
    return formatted


def render_job_search_tab(role: str, matched_skills: list, experience: str):
    st.write("### 🌐 Live Job Openings")
    st.caption(f"**{role}** · via JSearch (LinkedIn · Indeed · Glassdoor · Naukri)")

    col1, col2, col3, col4 = st.columns([2, 2, 2, 1])
    with col1:
        all_locs = INDIA_CITIES + list(OTHER_LOCATIONS.keys())
        location_choice = st.selectbox("Location", all_locs, index=0, key="job_location")
    with col2:
        date_filter = st.selectbox("Posted", list(DATE_POSTED_OPTIONS.keys()), key="job_date")
    with col3:
        num_results = st.slider("Max results", 5, 20, 10, key="job_count")
    with col4:
        st.write(""); st.write("")
        search_btn = st.button("🔍 Search", key="job_search_btn", use_container_width=True)

    if not search_btn:
        st.info("Set filters and click **Search** to find live openings.")
        return

    if location_choice in INDIA_CITIES:
        country_code   = "in"
        location_query = location_choice
    else:
        country_code, location_query = OTHER_LOCATIONS.get(location_choice, ("us", location_choice))

    with st.spinner(f"Searching {role} jobs in {location_choice}…"):
        jobs = search_jobs(
            role=role, skills=matched_skills, experience=experience,
            location_query=location_query, country_code=country_code,
            date_posted=DATE_POSTED_OPTIONS[date_filter], num_results=num_results,
        )

    if not jobs:
        return

    st.success(f"Found {len(jobs)} openings  ·  {location_choice}  ·  {date_filter}")
    st.divider()

    for i, job in enumerate(jobs, 1):
        badge  = " 🟢 Remote" if job["remote"] else ""
        header = f"**{i}. {job['title']}** @ {job['company']}{badge}"
        with st.expander(header, expanded=(i == 1)):
            left, right = st.columns([3, 1])
            with left:
                st.write(f"📍 {job['location']}   |   🕐 {job['type']}   |   📅 {job['posted']}")
                st.write(f"💰 **Salary:** {job['salary']}")
                st.write(f"🏢 **Source:** {job['source']}")
                st.write("")
                st.write("**About the role:**")
                st.write(job["description"])
                if job["highlights"]:
                    st.write("**Key requirements:**")
                    for req in job["highlights"]:
                        st.write(f"• {req}")
            with right:
                if job["logo"]:
                    st.image(job["logo"], width=80)
                st.write("")
                st.link_button("Apply Now →", job["apply_url"], use_container_width=True)

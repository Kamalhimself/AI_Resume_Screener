# =====================================================================
# voice_interview.py  —  Feature 5: Voice-Based Mock Interview
# =====================================================================

import streamlit as st
import tempfile, os
from grok_llm import generate_mock_interview_question, evaluate_voice_answer
from config import ASSEMBLYAI_KEY   # ← was hardcoded before

FILLER_WORDS = [
    "um", "uh", "like", "you know", "basically", "actually",
    "literally", "so yeah", "right", "hmm", "er"
]

_API_READY = bool(ASSEMBLYAI_KEY)


def transcribe_audio(audio_bytes: bytes, file_ext: str = "wav") -> str:
    if not _API_READY:
        return ""
    try:
        import assemblyai as aai
        aai.settings.api_key = ASSEMBLYAI_KEY
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{file_ext}") as f:
            f.write(audio_bytes)
            tmp = f.name
        try:
            cfg = aai.TranscriptionConfig(language_code="en", punctuate=True, format_text=True)
            transcript = aai.Transcriber(config=cfg).transcribe(tmp)
            return transcript.text or ""
        finally:
            os.remove(tmp)
    except Exception as e:
        st.error(f"Transcription error: {e}")
        return ""


def analyze_speech(text: str, duration_sec: float) -> dict:
    words = text.split()
    wpm = round(len(words) / (duration_sec / 60)) if duration_sec > 0 else 0
    text_lower = text.lower()
    hits = {fw: text_lower.count(fw) for fw in FILLER_WORDS if text_lower.count(fw) > 0}
    total_fillers = sum(hits.values())
    filler_penalty = min(total_fillers * 5, 40)
    speed_penalty = 15 if wpm < 80 else (10 if wpm > 180 else 0)
    confidence = max(0, min(100, 100 - filler_penalty - speed_penalty))
    return {"wpm": wpm, "filler_hits": hits, "total_fillers": total_fillers, "confidence_score": confidence}


def render_voice_interview_tab(selected_role: str, matched_skills: list,
                                missing_skills: list, experience: str):
    st.write("### Voice Mock Interview")

    if not _API_READY:
        st.info(
            "**Voice transcription not configured.**\n\n"
            "Get a free key at [assemblyai.com](https://www.assemblyai.com/) (100 hrs/month), "
            "add `ASSEMBLYAI_KEY=your_key` to your `.env` file, and restart.\n\n"
            "Running in **text mode** for now."
        )

    st.write(f"5 questions for the role: **{selected_role}**")

    for key, val in [("vm_started", False), ("vm_qnum", 1), ("vm_question", None), ("vm_history", [])]:
        if key not in st.session_state:
            st.session_state[key] = val

    if not st.session_state.vm_started:
        label = "Start Voice Interview" if _API_READY else "Start Interview (text mode)"
        if st.button(f"🎤 {label}", key="vm_start_btn"):
            st.session_state.vm_started = True
            st.session_state.vm_qnum    = 1
            st.session_state.vm_history = []
            with st.spinner("Generating first question..."):
                st.session_state.vm_question = generate_mock_interview_question(
                    selected_role=selected_role, matched_skills=matched_skills,
                    missing_skills=missing_skills, question_number=1, experience=experience)
            st.rerun()
        return

    for entry in st.session_state.vm_history:
        st.markdown(f"**Q{entry['qnum']}:** {entry['question']}")
        st.markdown(f"**You:** _{entry['transcript']}_")
        sp = entry.get("speech", {})
        if sp and sp.get("wpm", 0) > 0:
            c1, c2, c3 = st.columns(3)
            c1.metric("Speed", f"{sp['wpm']} WPM")
            c2.metric("Filler words", sp["total_fillers"])
            c3.metric("Confidence", f"{sp['confidence_score']}/100")
            if sp["filler_hits"]:
                st.caption("Fillers: " + ", ".join(f'"{w}"×{c}' for w, c in sp["filler_hits"].items()))
        st.info(entry["feedback"])
        st.divider()

    if st.session_state.vm_qnum <= 5:
        qn = st.session_state.vm_qnum
        st.markdown(f"**Q{qn}/5:** {st.session_state.vm_question}")

        transcript = ""
        duration   = 60.0

        if _API_READY:
            audio_file = st.file_uploader(
                "Upload your recorded answer (WAV, MP3, M4A, WebM)",
                type=["wav", "mp3", "m4a", "webm", "ogg"],
                key=f"vm_audio_{qn}"
            )
            duration = float(st.number_input(
                "Recording duration (seconds)", 5, 300, 60, 5, key=f"vm_dur_{qn}"))

            if audio_file and st.button("🎙 Transcribe & Submit", key=f"vm_sub_v_{qn}"):
                with st.spinner("Transcribing..."):
                    ext = audio_file.name.rsplit(".", 1)[-1]
                    transcript = transcribe_audio(audio_file.read(), ext)
                if transcript:
                    st.success(f"Heard: _{transcript}_")
                else:
                    st.error("Transcription failed — use text mode below.")

        text_ans = st.text_area("Or type your answer:", key=f"vm_text_{qn}", height=100)

        if st.button("📝 Submit Text Answer", key=f"vm_sub_t_{qn}") and text_ans.strip():
            transcript = text_ans.strip()
            duration   = len(transcript.split()) / 2.5

        if transcript:
            sp_stats = analyze_speech(transcript, duration)
            with st.spinner("Evaluating..."):
                ev = evaluate_voice_answer(
                    question=st.session_state.vm_question,
                    transcribed_answer=transcript,
                    selected_role=selected_role,
                    experience=experience,
                )
            fb = (f"**Score: {ev.get('score', '?')}/10**\n\n"
                  f"{ev.get('content_feedback', '')}\n\n"
                  f"*Communication:* {ev.get('communication_note', '')}\n\n"
                  f"**Model answer:** {ev.get('model_answer', '')}")
            st.session_state.vm_history.append({
                "qnum": qn, "question": st.session_state.vm_question,
                "transcript": transcript, "speech": sp_stats, "feedback": fb
            })
            st.session_state.vm_qnum += 1
            if st.session_state.vm_qnum <= 5:
                with st.spinner("Next question..."):
                    st.session_state.vm_question = generate_mock_interview_question(
                        selected_role=selected_role, matched_skills=matched_skills,
                        missing_skills=missing_skills,
                        question_number=st.session_state.vm_qnum, experience=experience)
            st.rerun()
    else:
        st.success("🎉 Voice Interview Complete!")
        hist = st.session_state.vm_history
        scores = []
        for e in hist:
            try:
                s = int(e["feedback"].split("/10")[0].split("**Score: ")[-1])
                scores.append(s)
            except Exception:
                pass
        wpms    = [e["speech"]["wpm"] for e in hist if e.get("speech", {}).get("wpm", 0) > 0]
        fillers = sum(e.get("speech", {}).get("total_fillers", 0) for e in hist)

        c1, c2, c3 = st.columns(3)
        c1.metric("Avg Score",    f"{round(sum(scores)/len(scores))}/10" if scores else "N/A")
        c2.metric("Avg Speed",    f"{round(sum(wpms)/len(wpms))} WPM"    if wpms   else "N/A")
        c3.metric("Total Fillers", fillers)

        if st.button("Restart", key="vm_restart"):
            for k in ["vm_started", "vm_qnum", "vm_question", "vm_history"]:
                st.session_state.pop(k, None)
            st.rerun()

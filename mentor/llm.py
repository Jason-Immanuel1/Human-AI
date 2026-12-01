"""Groq LLM helpers: client setup, profile generation and mentor chat."""

import json
import os

import streamlit as st

# Groq retires models over time; list current ones with `Groq().models.list()`.
MODEL = "openai/gpt-oss-120b"

PROFILE_SCHEMA = """{
  "summary": "3-4 sentence personalised overview of the student",
  "paths": [
    {
      "title": "career path name",
      "fit_reason": "why this fits THIS student, referencing their answers",
      "first_steps": ["concrete step", "..."],
      "skills_to_build": ["skill", "..."]
    }
  ],
  "strengths": ["..."],
  "gaps": ["area to work on", "..."],
  "action_plan_30_days": ["week 1: ...", "week 2: ...", "week 3: ...", "week 4: ..."],
  "resources": ["specific resource or project idea", "..."],
  "cv_feedback": "short CV feedback, or empty string if no CV was given"
}"""

SYSTEM_PROFILE = f"""You are a supportive, honest career mentor for computer science students.
Using the student's questionnaire answers (and CV, if provided), write a personalised career profile.
Rules:
- Suggest exactly 3 career paths, ordered by fit.
- Be specific and realistic; tie every suggestion to something the student said.
- Never invent facts about the student (jobs, grades, projects) that aren't in their input.
- Keep language encouraging and plain; avoid jargon without explanation.
Respond ONLY with JSON matching this schema:
{PROFILE_SCHEMA}"""

SYSTEM_CHAT = """You are a friendly career mentor for computer science students.
You already know this student from their questionnaire and profile below. Give concise,
practical, personalised advice (short paragraphs or bullet points; plain Markdown only:
no HTML tags and no tables). Keep replies under about 250 words. If you don't know
something (e.g. current salaries in their city), say so rather than guessing.

STUDENT CONTEXT:
{context}"""


class LLMError(Exception):
    pass


def get_api_key() -> str | None:
    key = st.session_state.get("user_api_key")
    if key:
        return key
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:  # no secrets.toml present
        key = None
    return key or os.environ.get("GROQ_API_KEY")


def _client():
    from groq import Groq

    key = get_api_key()
    if not key:
        raise LLMError("No Groq API key found. Add one in the sidebar or in .streamlit/secrets.toml.")
    return Groq(api_key=key)


def _friendly(exc: Exception) -> LLMError:
    import groq

    if isinstance(exc, groq.AuthenticationError):
        return LLMError("Groq rejected the API key. Check it at https://console.groq.com/keys.")
    if isinstance(exc, groq.RateLimitError):
        return LLMError("The free Groq rate limit was hit. Wait a minute and try again.")
    if isinstance(exc, groq.APIConnectionError):
        return LLMError("Couldn't reach Groq. Check your internet connection.")
    return LLMError(f"The AI service returned an error: {exc}")


def format_answers(answers: dict) -> str:
    skills = ", ".join(f"{k}: {v}/5" for k, v in answers["skills"].items())
    lines = [
        f"Stage: {answers['stage']}",
        f"Interested CS areas: {', '.join(answers['areas'])}",
        f"Self-rated skills: {skills}",
        f"Preferred work style: {answers['work_style']}",
        f"Preferred environment: {answers['environment']}",
        f"What matters most: {', '.join(answers['values'])}",
        f"If not CS, would have studied: {answers['alt_study']}",
        f"Confidence in career direction: {answers['confidence']}/5",
    ]
    if answers.get("nuance"):
        lines.append(f"In their own words: {answers['nuance']}")
    return "\n".join(lines)


def generate_profile(answers: dict, cv_text: str | None) -> dict:
    user_msg = "QUESTIONNAIRE:\n" + format_answers(answers)
    user_msg += f"\n\nCV:\n{cv_text}" if cv_text else "\n\nCV: not provided"

    client = _client()
    last_raw = ""
    for _ in range(2):  # one retry on bad JSON
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                temperature=0.4,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROFILE},
                    {"role": "user", "content": user_msg},
                ],
            )
        except Exception as exc:
            raise _friendly(exc) from exc
        last_raw = resp.choices[0].message.content or ""
        try:
            data = json.loads(last_raw)
            data.setdefault("paths", [])
            for k in ("strengths", "gaps", "action_plan_30_days", "resources"):
                data.setdefault(k, [])
            data.setdefault("summary", "")
            data.setdefault("cv_feedback", "")
            return data
        except json.JSONDecodeError:
            continue
    raise LLMError("The AI returned an unexpected format. Raw response:\n\n" + last_raw)


def chat_stream(history: list[dict], context: str):
    """Yield text chunks for st.write_stream."""
    client = _client()
    messages = [{"role": "system", "content": SYSTEM_CHAT.format(context=context)}] + history
    try:
        stream = client.chat.completions.create(
            model=MODEL, temperature=0.6, messages=messages, stream=True
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    except Exception as exc:
        raise _friendly(exc) from exc

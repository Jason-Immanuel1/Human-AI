"""Groq LLM helpers: profile generation, collaborative chat, and chat-driven updates."""

import json
import logging
import os

import streamlit as st

from mentor.questions import format_answers

log = logging.getLogger("mentor.llm")
UNAVAILABLE = "Your mentor is unavailable right now. Please try again later."

# Groq retires models over time; list current ones with `Groq().models.list()`.
MODEL = "openai/gpt-oss-120b"

PROFILE_SCHEMA = """{
  "summary": "3-4 sentence personalised overview of the student",
  "paths": [
    {
      "title": "career path name",
      "fit_reason": "WHY this fits this student, in 1-2 sentences, referencing their answers",
      "based_on": ["short quote/paraphrase of an answer that led here", "..."],
      "first_steps": ["concrete step", "..."],
      "skills_to_build": ["skill", "..."]
    }
  ],
  "strengths": ["..."],
  "gaps": ["area to work on", "..."],
  "action_plan": [
    {"task": "specific, doable task", "priority": "High|Medium|Low", "due_day": 1-30, "why": "one sentence on why this task matters for them"}
  ],
  "resources": ["specific resource or project idea", "..."],
  "cv_feedback": "short CV feedback, or empty string if no CV was given",
  "questions_for_you": ["open question to help the student reflect", "..."]
}"""

SYSTEM_PROFILE = f"""You are a supportive, honest career mentor for computer science students.
Using the student's questionnaire answers (and CV, if provided), draft a personalised career profile
that the student will review and refine WITH you. It's a first draft, not a verdict.
Rules:
- Suggest exactly 3 career paths, ordered by fit.
- Always explain WHY: every path's fit_reason and based_on must point to specific things the student said.
- Look at their interests outside CS and, where it makes sense, suggest paths that combine them with CS
  (e.g. health → health tech, music → audio software, climate → climate data).
- action_plan: 6-10 tasks spread over 30 days, realistic for the time they said they have each week
  (assume ~3 hours/week if unknown). Mix quick wins and bigger steps. Each needs a one-sentence why.
- questions_for_you: 2-3 open questions that would help you advise them better.
- Never invent facts about the student (jobs, grades, projects) that aren't in their input.
- If the student gave feedback on a previous draft, respect it: keep paths they said fit,
  replace ones they said are not for them, and take their notes into account.
- Plain, encouraging language; explain jargon.
Respond ONLY with JSON matching this schema:
{PROFILE_SCHEMA}"""

SYSTEM_CHAT = """You are a friendly career mentor for computer science students, working WITH the
student rather than lecturing them.
How to reply:
- Explain the "why" behind every suggestion, linked to what you know about them.
- When there's a real choice, offer 2-3 options with trade-offs and ask which they prefer.
- Ask at most one follow-up question per reply, when it would genuinely help.
- Plain Markdown only (short paragraphs or bullet points; no HTML, no tables). Under about 250 words.
- If you don't know something (e.g. current salaries in their city), say so instead of guessing.
- If they mention finishing a task, a new interest, or a change of plans, mention they can press
  "Update my profile & plan" below the chat to save it (you can't change it yourself).

STUDENT CONTEXT:
{context}"""

SYSTEM_UPDATE = """You maintain a CS student's career profile and 30-day to-do list. Read the student
context and the recent mentor conversation, and propose SMALL, well-justified updates based ONLY on
what the student actually said in the conversation. Propose nothing if nothing new came up.
Respond ONLY with JSON:
{
  "explanation": "1-3 sentences to the student: what you'd change and why",
  "summary": "revised profile summary if their situation/goals changed, else empty string",
  "learned": ["new fact about the student worth remembering", "..."],
  "new_tasks": [{"task": "...", "priority": "High|Medium|Low", "due_day": 1-30, "why": "..."}],
  "complete_task_ids": ["id of a task the student said they finished"]
}"""


class LLMError(Exception):
    pass


def get_api_key() -> str | None:
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:  # no secrets.toml present
        key = None
    return key or os.environ.get("GROQ_API_KEY")


def _client():
    from groq import Groq

    key = get_api_key()
    if not key:
        log.error("GROQ_API_KEY is not set (add it to .streamlit/secrets.toml or app secrets).")
        raise LLMError(UNAVAILABLE)
    return Groq(api_key=key)


def _friendly(exc: Exception) -> LLMError:
    """User-facing message; technical details go to the server log only."""
    import groq

    log.error("Groq call failed: %r", exc)
    if isinstance(exc, groq.RateLimitError):
        return LLMError("Your mentor is a bit busy right now. Wait a minute and try again.")
    if isinstance(exc, groq.APIConnectionError):
        return LLMError("Couldn't reach your mentor. Check your internet connection and try again.")
    return LLMError(UNAVAILABLE)


def _json_call(system: str, user: str, temperature: float = 0.4) -> dict:
    client = _client()
    last_raw = ""
    for _ in range(2):  # one retry on bad JSON
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                temperature=temperature,
                response_format={"type": "json_object"},
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            )
        except Exception as exc:
            raise _friendly(exc) from exc
        last_raw = resp.choices[0].message.content or ""
        try:
            data = json.loads(last_raw)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    log.error("Unparseable JSON from model: %s", last_raw[:2000])
    raise LLMError("Your mentor got a bit muddled. Please try again.")


def _list(value) -> list:
    return value if isinstance(value, list) else []


def generate_profile(answers: dict, cv_text: str | None, feedback: str | None = None) -> dict:
    user_msg = "QUESTIONNAIRE:\n" + format_answers(answers)
    user_msg += f"\n\nCV:\n{cv_text}" if cv_text else "\n\nCV: not provided"
    if feedback:
        user_msg += f"\n\nSTUDENT FEEDBACK ON YOUR PREVIOUS DRAFT:\n{feedback}"

    data = _json_call(SYSTEM_PROFILE, user_msg)
    data["summary"] = str(data.get("summary", ""))
    data["cv_feedback"] = str(data.get("cv_feedback", "") or "")
    for key in ("paths", "strengths", "gaps", "action_plan", "resources", "questions_for_you"):
        data[key] = _list(data.get(key))
    data["paths"] = [p for p in data["paths"] if isinstance(p, dict)]
    for p in data["paths"]:
        for key in ("based_on", "first_steps", "skills_to_build"):
            p[key] = _list(p.get(key))
    return data


def suggest_updates(context: str, chat: list[dict]) -> dict:
    convo = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in chat[-12:])
    data = _json_call(SYSTEM_UPDATE, f"STUDENT CONTEXT:\n{context}\n\nRECENT CONVERSATION:\n{convo}", 0.2)
    return {
        "explanation": str(data.get("explanation", "")),
        "summary": str(data.get("summary", "") or ""),
        "learned": [str(x) for x in _list(data.get("learned")) if x],
        "new_tasks": [t for t in _list(data.get("new_tasks")) if isinstance(t, dict) and t.get("task")],
        "complete_task_ids": [str(x) for x in _list(data.get("complete_task_ids"))],
    }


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

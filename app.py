"""CS Career Mentor — a Streamlit app that helps CS students find a career path."""

import streamlit as st

from mentor import questions as Q
from mentor.cv_parser import CVParseError, extract_text
from mentor.llm import LLMError, chat_stream, format_answers, generate_profile, get_api_key

st.set_page_config(page_title="CS Career Mentor", page_icon="🧭", layout="centered")

STEPS = ["home", "quiz", "cv", "profile", "chat"]
STEP_LABELS = {
    "home": "🏠 Home",
    "quiz": "📝 Quiz",
    "cv": "📄 CV (optional)",
    "profile": "🧭 Your profile",
    "chat": "💬 Mentor chat",
}

DEFAULTS = {
    "step": "home",
    "answers": None,
    "cv_text": None,
    "cv_name": None,
    "profile": None,
    "profile_error": None,
    "chat": [],
}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)

S = st.session_state


def go(step: str):
    S.step = step


def reset_all():
    for k, v in DEFAULTS.items():
        S[k] = v if not isinstance(v, list) else []


def reachable(step: str) -> bool:
    if step in ("home", "quiz"):
        return True
    if step == "cv":
        return S.answers is not None
    return S.profile is not None


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### 🧭 CS Career Mentor")
    for step in STEPS:
        st.button(
            STEP_LABELS[step],
            key=f"nav_{step}",
            on_click=go,
            args=(step,),
            disabled=not reachable(step),
            width="stretch",
            type="primary" if S.step == step else "secondary",
        )
    st.divider()
    if get_api_key():
        st.success("AI connected (Groq)", icon="✅")
    else:
        st.warning("No Groq API key set", icon="🔑")
        st.text_input(
            "Paste a free Groq API key",
            type="password",
            key="user_api_key",
            help="Get one free at https://console.groq.com/keys",
        )
    st.caption("🔒 Nothing is saved. Your answers and CV stay in this browser session only.")
    st.button("↺ Start over", on_click=reset_all, width="stretch")


# ---------------------------------------------------------------- pages
def page_home():
    st.title("🧭 Find your path in computer science")
    st.write(
        "Answer a few quick questions, optionally add your CV, and get a personalised "
        "career profile from an AI mentor — then talk it through."
    )

    c1, c2, c3 = st.columns(3)
    with c1, st.container(border=True):
        st.markdown("**Not sure which CS path fits you?**")
        st.caption("8 quick questions about what you enjoy and value.")
        st.button("Take the 2-min quiz →", on_click=go, args=("quiz",), type="primary", key="cta_quiz")
    with c2, st.container(border=True):
        st.markdown("**Already have a CV?**")
        st.caption("Add it after the quiz for sharper, evidence-based advice.")
        st.button("Start & add my CV →", on_click=go, args=("quiz",), key="cta_cv")
    with c3, st.container(border=True):
        st.markdown("**Want to talk it through?**")
        has_profile = S.profile is not None
        st.caption("Chat with a mentor who knows your profile." if has_profile
                   else "Unlocks after your profile — so the mentor knows you.")
        st.button("Chat with my mentor →", on_click=go, args=("chat",), disabled=not has_profile, key="cta_chat")

    st.subheader("What you'll get")
    with st.container(border=True):
        st.markdown(
            "**Example profile preview**\n\n"
            "> *You're a 2nd-year student who lights up when building things people use, "
            "with strong programming and growing design skills…*\n\n"
            "**Top paths:** 1. Frontend engineer · 2. UX engineer · 3. Product engineer\n\n"
            "**Plus:** strengths, gaps to work on, a 30-day action plan, project ideas, and CV feedback."
        )


def page_quiz():
    st.title("📝 Career quiz")
    st.info(
        f"**{Q.NUM_QUESTIONS} questions** (+ optional CV) → **your personalised career profile** "
        "with 3 suggested paths and a 30-day plan. Takes about 2 minutes.",
        icon="🎯",
    )
    prev = S.answers or {}

    def idx(options, value):
        return options.index(value) if value in options else None

    with st.form("quiz"):
        st.markdown("**1. Where are you in your studies?**")
        stage = st.selectbox("Stage", Q.STAGES, index=idx(Q.STAGES, prev.get("stage")),
                             placeholder="Choose one", label_visibility="collapsed")

        st.markdown("**2. Which areas of CS excite you?** (pick any)")
        areas = st.multiselect("Areas", Q.CS_AREAS, default=prev.get("areas", []),
                               label_visibility="collapsed")

        st.markdown("**3. How would you rate yourself?** (1 = beginner, 5 = strong)")
        skills = {}
        cols = st.columns(len(Q.SKILLS))
        for col, skill in zip(cols, Q.SKILLS):
            with col:
                skills[skill] = st.slider(skill, 1, 5, prev.get("skills", {}).get(skill, 3))

        st.markdown("**4. Which kind of work sounds most like you?**")
        work_style = st.radio("Work style", Q.WORK_STYLES, index=idx(Q.WORK_STYLES, prev.get("work_style")),
                              label_visibility="collapsed")

        st.markdown("**5. Where would you like to work?**")
        environment = st.radio("Environment", Q.ENVIRONMENTS, index=idx(Q.ENVIRONMENTS, prev.get("environment")),
                               horizontal=True, label_visibility="collapsed")

        st.markdown("**6. What matters most to you in a job?** (pick up to 3)")
        values = st.multiselect("Values", Q.VALUES, default=prev.get("values", []), max_selections=3,
                                label_visibility="collapsed")

        st.markdown("**7. If you hadn't studied CS, what would you have studied?**")
        alt_study = st.text_input("Alt study", value=prev.get("alt_study", ""), max_chars=80,
                                  placeholder="e.g. Psychology, Music, Physics…", label_visibility="collapsed")

        st.markdown("**8. How sure are you about your career direction?**")
        confidence = st.select_slider("Confidence", options=list(Q.CONFIDENCE_LABELS),
                                      value=prev.get("confidence", 2),
                                      format_func=Q.CONFIDENCE_LABELS.get, label_visibility="collapsed")
        nuance = st.text_area(
            "Optional: anything specific you're passionate or worried about?",
            value=prev.get("nuance", ""),
            max_chars=Q.NUANCE_MAX_CHARS,
            placeholder="e.g. I love accessibility but worry I'm not good enough at maths for ML…",
        )

        submitted = st.form_submit_button("Continue →", type="primary")

    if submitted:
        missing = [name for name, val in [
            ("1. stage", stage), ("2. CS areas", areas), ("4. work style", work_style),
            ("5. environment", environment), ("6. what matters", values),
            ("7. alternative subject", alt_study.strip()),
        ] if not val]
        if missing:
            st.error("Please answer: " + ", ".join(missing))
            return
        S.answers = dict(stage=stage, areas=areas, skills=skills, work_style=work_style,
                         environment=environment, values=values, alt_study=alt_study.strip(),
                         confidence=confidence, nuance=nuance.strip())
        S.profile = None  # answers changed → regenerate
        go("cv")
        st.rerun()


def page_cv():
    st.title("📄 Add your CV (optional)")
    st.write("A CV lets the mentor ground advice in your actual experience and give CV feedback. "
             "It's only used for this session.")
    st.caption("🔐 Your CV text is sent to Groq's AI service to generate your profile. This app doesn't store it. "
               "Remove anything you'd rather not share, such as your phone number or address.")
    up = st.file_uploader("Upload CV", type=["pdf", "docx", "txt"], label_visibility="collapsed")
    if up is not None:
        if up.size > 2 * 1024 * 1024:
            st.error("That file is over 2 MB — please upload a smaller one.")
        elif up.name != S.cv_name:
            try:
                S.cv_text = extract_text(up)
                S.cv_name = up.name
                S.profile = None
            except CVParseError as e:
                S.cv_text, S.cv_name = None, None
                st.error(str(e))
    if S.cv_text:
        st.success(f"Read **{S.cv_name}** ({len(S.cv_text):,} characters).")
        with st.expander("Preview extracted text"):
            st.text(S.cv_text[:2000] + ("…" if len(S.cv_text) > 2000 else ""))
        if st.button("Remove CV"):
            S.cv_text, S.cv_name, S.profile = None, None, None
            st.rerun()

    c1, c2 = st.columns(2)
    c1.button("← Back to quiz", on_click=go, args=("quiz",), width="stretch")
    label = "Generate my profile →" if S.cv_text else "Skip & generate my profile →"
    c2.button(label, on_click=go, args=("profile",), type="primary", width="stretch")


def profile_markdown(p: dict) -> str:
    out = ["# My CS Career Profile", "", p["summary"], "", "## Suggested paths"]
    for i, path in enumerate(p["paths"], 1):
        out += [f"### {i}. {path.get('title', '')}", path.get("fit_reason", ""), "",
                "**First steps:**", *[f"- {s}" for s in path.get("first_steps", [])],
                "", "**Skills to build:** " + ", ".join(path.get("skills_to_build", [])), ""]
    for title, key in [("Strengths", "strengths"), ("Areas to work on", "gaps"),
                       ("30-day action plan", "action_plan_30_days"), ("Resources & project ideas", "resources")]:
        out += [f"## {title}", *[f"- {x}" for x in p[key]], ""]
    if p.get("cv_feedback"):
        out += ["## CV feedback", p["cv_feedback"], ""]
    if p.get("my_notes"):
        out += ["## My notes", p["my_notes"], ""]
    return "\n".join(out)


def page_profile():
    st.title("🧭 Your career profile")
    if S.answers is None:
        st.info("Take the quiz first.")
        st.button("Take the quiz →", on_click=go, args=("quiz",), type="primary")
        return

    if S.profile is None:
        if not get_api_key():
            st.error("Add a free Groq API key in the sidebar (get one at https://console.groq.com/keys), "
                     "then press Generate.")
            st.button("Generate my profile", type="primary")
            return
        with st.spinner("Your mentor is reading your answers…"):
            try:
                S.profile = generate_profile(S.answers, S.cv_text)
                S.profile["my_notes"] = ""
                S.chat = []
            except LLMError as e:
                st.error(str(e))
                st.button("Try again", type="primary")
                return
        st.rerun()  # refresh sidebar so Profile/Chat nav unlock

    p = S.profile
    st.caption("Drafted by your AI mentor — you can edit anything below so it reflects you.")
    st.markdown(p["summary"])

    st.subheader("Top career paths")
    for i, path in enumerate(p["paths"]):
        with st.expander(f"**{i + 1}. {path.get('title', 'Path')}**", expanded=i == 0):
            st.markdown(f"**Why it fits you:** {path.get('fit_reason', '')}")
            st.markdown("**First steps**")
            st.markdown("\n".join(f"- {s}" for s in path.get("first_steps", [])))
            if path.get("skills_to_build"):
                st.markdown("**Skills to build:** " + " · ".join(path["skills_to_build"]))

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("💪 Strengths")
        st.markdown("\n".join(f"- {x}" for x in p["strengths"]))
    with c2:
        st.subheader("🌱 To work on")
        st.markdown("\n".join(f"- {x}" for x in p["gaps"]))

    st.subheader("🗓️ 30-day action plan")
    st.markdown("\n".join(f"{i}. {x}" for i, x in enumerate(p["action_plan_30_days"], 1)))

    st.subheader("📚 Resources & project ideas")
    st.markdown("\n".join(f"- {x}" for x in p["resources"]))

    if S.cv_text and p.get("cv_feedback"):
        st.subheader("📄 CV feedback")
        st.markdown(p["cv_feedback"])

    if p.get("my_notes"):
        st.subheader("📝 My notes")
        st.markdown(p["my_notes"])

    with st.expander("✏️ Edit your profile"):
        with st.form("edit_profile"):
            summary = st.text_area("Summary", p["summary"], height=120)
            titles = [st.text_input(f"Path {i + 1} title", path.get("title", ""), key=f"edit_title_{i}")
                      for i, path in enumerate(p["paths"])]
            lists = {}
            for label, key in [("Strengths", "strengths"), ("To work on", "gaps"),
                               ("30-day plan", "action_plan_30_days"), ("Resources", "resources")]:
                lists[key] = st.text_area(f"{label} (one per line)", "\n".join(p[key]), height=120)
            notes = st.text_area("My notes — anything the mentor got wrong or missed",
                                 p.get("my_notes", ""), max_chars=Q.NUANCE_MAX_CHARS)
            if st.form_submit_button("Save changes", type="primary"):
                p["summary"] = summary.strip()
                for path, t in zip(p["paths"], titles):
                    path["title"] = t.strip()
                for key, text in lists.items():
                    p[key] = [line.strip() for line in text.splitlines() if line.strip()]
                p["my_notes"] = notes.strip()
                st.rerun()

    st.divider()
    c1, c2, c3 = st.columns(3)
    c1.download_button("⬇️ Download (.md)", profile_markdown(p), file_name="career_profile.md",
                       mime="text/markdown", width="stretch")

    def retake():
        S.profile, S.chat = None, []
        go("quiz")

    c2.button("↺ Retake quiz", on_click=retake, width="stretch")
    c3.button("💬 Chat with mentor", on_click=go, args=("chat",), type="primary", width="stretch")


def page_chat():
    st.title("💬 Talk to your mentor")
    if S.profile is None:
        st.info("Your mentor needs your profile first.")
        st.button("Take the quiz →", on_click=go, args=("quiz",), type="primary")
        return

    context = format_answers(S.answers) + "\n\nPROFILE:\n" + profile_markdown(S.profile)
    if S.cv_text:
        context += "\n\nCV (excerpt):\n" + S.cv_text[:3000]

    prompt = st.chat_input("Ask about careers, skills, internships…") or S.pop("pending_prompt", None)

    if not S.chat and not prompt:
        st.caption("Try asking:")
        cols = st.columns(3)
        starters = [
            "Which path should I prioritise this year?",
            "What portfolio project would impress employers?",
            "How do I get my first internship?",
        ]
        for col, q in zip(cols, starters):
            if col.button(q, width="stretch"):
                S.pending_prompt = q
                st.rerun()

    for msg in S.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt:
        S.chat.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            try:
                reply = st.write_stream(chat_stream(S.chat, context))
                S.chat.append({"role": "assistant", "content": reply})
            except LLMError as e:
                S.chat.pop()
                st.error(str(e))

    if S.chat:
        st.button("Clear chat", on_click=lambda: S.update(chat=[]))


PAGES = {"home": page_home, "quiz": page_quiz, "cv": page_cv, "profile": page_profile, "chat": page_chat}
PAGES[S.step]()

"""CS Career Mentor: a Streamlit app that helps CS students find a career path."""

import datetime as dt
import uuid

import streamlit as st

from mentor import auth
from mentor import plan as P
from mentor import questions as Q
from mentor.cv_parser import CVParseError, extract_text
from mentor.llm import LLMError, chat_stream, generate_profile, get_api_key, suggest_updates

st.set_page_config(page_title="CS Career Mentor", page_icon="🧭", layout="centered")

# ------------------------------------------------------------------ state
PROCESS = [  # the explicit, numbered journey shown at the top of every page
    ("account", "Sign up"),
    ("quiz", "Quiz"),
    ("cv", "CV"),
    ("profile", "Profile"),
    ("plan", "30-day plan"),
    ("chat", "Mentor chat"),
]
NAV = [("home", "🏠 Home")] + [(k, f"{i}. {label}") for i, (k, label) in enumerate(PROCESS, 1)]

PERSIST_KEYS = ["quiz_id", "draft", "answers", "cv_name", "cv_text", "profile", "todos", "chat", "plan_start"]
DEFAULTS = {
    "step": "home",
    "user": None,  # username when signed in
    "guest": False,
    "quiz_id": None,
    "q_idx": 0,
    "draft": {},
    "answers": None,
    "cv_name": None,
    "cv_text": None,
    "profile": None,
    "regen": False,
    "regen_feedback": None,
    "todos": [],
    "plan_start": None,
    "chat": [],
    "proposal": None,
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v.copy() if isinstance(v, (dict, list)) else v

S = st.session_state


def go(step: str):
    S.step = step


def authed() -> bool:
    return bool(S.user) or S.guest


def reset_progress():
    for k in PERSIST_KEYS + ["q_idx", "regen", "regen_feedback", "proposal"]:
        v = DEFAULTS[k]
        S[k] = v.copy() if isinstance(v, (dict, list)) else v
    S.step = "quiz" if authed() else "home"


def sign_out():
    for k, v in DEFAULTS.items():
        S[k] = v.copy() if isinstance(v, (dict, list)) else v


def sign_in(username: str):
    S.user, S.guest = username, False
    for k, v in auth.load_data(username).items():
        if k in PERSIST_KEYS:
            S[k] = v
    S.step = "profile" if S.profile else "quiz"


def reachable(step: str) -> bool:
    if step in ("home", "account"):
        return True
    if step == "quiz":
        return authed()
    if step == "cv":
        return S.answers is not None
    return S.profile is not None


def completed(step: str) -> bool:
    return {
        "account": authed(),
        "quiz": S.answers is not None,
        "cv": bool(S.cv_text) or S.profile is not None,
        "profile": S.profile is not None,
        "plan": bool(S.todos) and all(t["done"] for t in S.todos),
        "chat": bool(S.chat),
    }.get(step, False)


def stepper():
    parts = []
    for i, (key, label) in enumerate(PROCESS, 1):
        if key == S.step:
            parts.append(f":primary[**{i}. {label}**]")
        elif completed(key):
            parts.append(f":green[✓ {label}]")
        else:
            parts.append(f":gray[{i}. {label}]")
    st.markdown(" → ".join(parts))


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("### 🧭 CS Career Mentor")
    if S.user:
        st.caption(f"Signed in as **{S.user}** · progress saves automatically")
    elif S.guest:
        st.caption("Guest mode · nothing is saved after you close the tab")
    for key, label in NAV:
        st.button(label, key=f"nav_{key}", on_click=go, args=(key,), disabled=not reachable(key),
                  width="stretch", type="primary" if S.step == key else "secondary")
    st.divider()
    if get_api_key():
        st.success("AI connected (Groq)", icon="✅")
    else:
        st.warning("No Groq API key set", icon="🔑")
        st.text_input("Paste a free Groq API key", type="password", key="user_api_key",
                      help="Get one free at https://console.groq.com/keys")
    if authed():
        st.button("↺ Start over", on_click=reset_progress, width="stretch",
                  help="Clears your quiz, profile, plan and chat")
        st.button("Sign out" if S.user else "Leave guest mode", on_click=sign_out, width="stretch")


# ------------------------------------------------------------------ pages
def page_home():
    st.title("🧭 Find your path in computer science")
    st.write("A mentor that gets to know you: your interests, your skills, what you care about. "
             "It works out career paths with you, then helps you act on them.")

    c1, c2, c3 = st.columns(3)
    with c1, st.container(border=True):
        st.markdown("**Not sure which CS path fits you?**")
        st.caption("Start with a quick quiz. One question at a time.")
        st.button("Get started →", on_click=go, args=("quiz" if authed() else "account",),
                  type="primary", key="cta_start")
    with c2, st.container(border=True):
        st.markdown("**Been here before?**")
        st.caption("Sign in to pick up your profile, plan and chat.")
        st.button("Sign in →", on_click=go, args=("account",), key="cta_signin", disabled=bool(S.user))
    with c3, st.container(border=True):
        st.markdown("**Want to talk it through?**")
        has_profile = S.profile is not None
        st.caption("Chat with a mentor who knows your profile." if has_profile
                   else "Unlocks after your profile, so the mentor knows you.")
        st.button("Chat with my mentor →", on_click=go, args=("chat",), disabled=not has_profile, key="cta_chat")

    st.subheader("How it works")
    steps = [
        ("Sign up", "or continue as a guest. An account saves your progress, so the mentor gets more personal each visit."),
        ("Quiz", "pick a 1-minute quick start or a 3-minute deep dive. We'll tell you why we ask each question."),
        ("CV (optional)", "upload it for advice grounded in your real experience."),
        ("Profile", "3 career paths and why each fits you. Tell the mentor what fits and it refines them."),
        ("30-day plan", "a to-do list with priorities and due dates. Tick things off, edit, add your own."),
        ("Mentor chat", "ask anything. Then turn what you talked about into updates to your profile and plan."),
    ]
    for i, (title, desc) in enumerate(steps, 1):
        st.markdown(f"**{i}. {title}**: {desc}")


def page_account():
    stepper()
    st.title("👤 Sign up")
    if S.user:
        st.success(f"You're signed in as **{S.user}**.")
        st.button("Continue →", on_click=go, args=("profile" if S.profile else "quiz",), type="primary")
        return

    st.write("**Why sign up?** Your quiz, profile, plan and chats are saved. Each time you come back, "
             "your mentor already knows you and the advice gets more personal.")
    st.caption("Demo accounts are stored on this server only and may be reset. Don't reuse a real password.")

    tab_new, tab_in, tab_guest = st.tabs(["Create account", "Sign in", "Continue as guest"])
    with tab_new, st.form("signup"):
        username = st.text_input("Username", max_chars=30)
        pw = st.text_input("Password (6+ characters)", type="password")
        pw2 = st.text_input("Confirm password", type="password")
        if st.form_submit_button("Create account", type="primary"):
            if pw != pw2:
                st.error("Passwords don't match.")
            else:
                try:
                    user = auth.create_user(username, pw)
                    sign_in(user)
                    st.rerun()
                except auth.AuthError as e:
                    st.error(str(e))
    with tab_in, st.form("signin"):
        username = st.text_input("Username", key="si_user")
        pw = st.text_input("Password", type="password", key="si_pw")
        if st.form_submit_button("Sign in", type="primary"):
            try:
                sign_in(auth.verify(username, pw))
                st.rerun()
            except auth.AuthError as e:
                st.error(str(e))
    with tab_guest:
        st.write("Try everything without an account. Nothing is saved after you close the tab.")
        if st.button("Continue as guest"):
            S.guest = True
            go("quiz")
            st.rerun()


def choose_quiz():
    st.title("📝 Choose your quiz")
    st.write("Both give you a personalised profile and a 30-day plan. "
             "You can swap later and keep any answers you've already given.")
    for qid, quiz in Q.QUIZZES.items():
        with st.container(border=True):
            st.markdown(f"**{quiz['name']}** · {quiz['blurb']}")
            st.caption(quiz["description"])
            if st.button(f"Start {quiz['name'].lower()} →", key=f"pick_{qid}", type="primary" if qid == "quick" else "secondary"):
                S.quiz_id, S.q_idx = qid, 0
                st.rerun()


def render_question(q: dict, qid: str):
    prev = S.draft.get(qid)
    key = f"q_{qid}"
    st.subheader(q["prompt"])
    if q.get("hint"):
        st.caption(q["hint"])
    opts = q.get("options", [])
    idx = opts.index(prev) if prev in opts else None
    t = q["type"]
    if t == "select":
        val = st.selectbox(q["prompt"], opts, index=idx, placeholder="Choose one",
                           label_visibility="collapsed", key=key)
    elif t == "radio":
        val = st.radio(q["prompt"], opts, index=idx, horizontal=q.get("horizontal", False),
                       label_visibility="collapsed", key=key)
    elif t == "multiselect":
        val = st.multiselect(q["prompt"], opts, default=[p for p in (prev or []) if p in opts],
                             max_selections=q.get("max"), label_visibility="collapsed", key=key)
    elif t == "sliders":
        val = {s: st.slider(s, 1, 5, (prev or {}).get(s, 3), key=f"{key}_{s}") for s in opts}
    elif t == "text":
        val = st.text_input(q["prompt"], value=prev or "", max_chars=80, placeholder=q.get("placeholder"),
                            label_visibility="collapsed", key=key).strip()
    elif t == "scale":
        val = st.select_slider(q["prompt"], options=list(q["labels"]), value=prev or q.get("default", 3),
                               format_func=q["labels"].get, label_visibility="collapsed", key=key)
    else:
        raise ValueError(t)
    note = None
    if q.get("note_label"):
        note = st.text_area(q["note_label"], value=S.draft.get(f"{qid}_note", ""), max_chars=Q.NOTE_MAX_CHARS,
                            placeholder=q.get("note_placeholder"), key=f"{key}_note").strip()
    st.caption(f"💡 **Why we ask:** {q['why']}")
    return val, note


def page_quiz():
    stepper()
    if not authed():
        st.info("First, sign up or continue as a guest.")
        st.button("Go to sign up →", on_click=go, args=("account",), type="primary")
        return
    if S.quiz_id is None:
        choose_quiz()
        return

    quiz = Q.QUIZZES[S.quiz_id]
    ids = quiz["questions"]
    i = min(S.q_idx, len(ids) - 1)
    n = len(ids)

    top_l, top_r = st.columns([3, 1])
    top_l.markdown(f"**{quiz['name']}** · Question {i + 1} of {n}")
    other = "deep" if S.quiz_id == "quick" else "quick"
    if top_r.button(f"Swap to {Q.QUIZZES[other]['name'].lower()}", help="Your answers so far are kept"):
        S.quiz_id, S.q_idx = other, 0
        st.rerun()
    st.progress((i + 1) / n)
    if i == 0:
        st.info(f"**{n} questions** (+ optional CV) → **your personalised profile** with 3 career paths, "
                "the reasons behind them, and a 30-day plan.", icon="🎯")

    qid = ids[i]
    q = Q.QUESTIONS[qid]
    with st.container(border=True):
        val, note = render_question(q, qid)

    def save_current():
        S.draft[qid] = val
        if note is not None:
            S.draft[f"{qid}_note"] = note

    b1, _, b3 = st.columns([1, 2, 1])
    if b1.button("← Back", disabled=i == 0, width="stretch"):
        save_current()
        S.q_idx = i - 1
        st.rerun()
    last = i == n - 1
    if b3.button("Finish →" if last else "Next →", type="primary", width="stretch"):
        if q.get("required") and Q.is_empty(val):
            st.error("Please answer this one before moving on.")
            return
        save_current()
        if not last:
            S.q_idx = i + 1
        else:
            S.answers = {k: v for k, v in S.draft.items() if k.split("_note")[0] in ids}
            S.q_idx = 0
            go("cv")
        st.rerun()


def page_cv():
    stepper()
    st.title("📄 Add your CV (optional)")
    st.write("A CV lets the mentor ground its advice in your actual experience and give you CV feedback.")
    st.caption("🔐 Your CV text is sent to Groq's AI service to generate your profile"
               + (" and saved with your account." if S.user else ". In guest mode it isn't stored.")
               + " Remove anything you'd rather not share, such as your phone number or address.")
    up = st.file_uploader("Upload CV", type=["pdf", "docx", "txt"], label_visibility="collapsed")
    if up is not None and up.name != S.cv_name:
        try:
            S.cv_text = extract_text(up)
            S.cv_name = up.name
        except CVParseError as e:
            st.error(str(e))
    if S.cv_text:
        st.success(f"Read **{S.cv_name}** ({len(S.cv_text):,} characters).")
        with st.expander("Preview extracted text"):
            st.text(S.cv_text[:2000] + ("…" if len(S.cv_text) > 2000 else ""))
        if st.button("Remove CV"):
            S.cv_text, S.cv_name = None, None
            st.rerun()

    def generate():
        S.regen, S.regen_feedback = True, None
        go("profile")

    c1, c2 = st.columns(2)
    c1.button("← Back to quiz", on_click=go, args=("quiz",), width="stretch")
    label = ("Regenerate my profile →" if S.profile else "Generate my profile →") if S.cv_text \
        else ("Skip & regenerate my profile →" if S.profile else "Skip & generate my profile →")
    c2.button(label, on_click=generate, type="primary", width="stretch")
    if S.profile:
        st.caption("Regenerating keeps the tasks you've finished or added yourself.")


def profile_markdown(p: dict, todos: list[dict]) -> str:
    out = ["# My CS Career Profile", "", p["summary"], "", "## Suggested paths"]
    for i, path in enumerate(p["paths"], 1):
        out += [f"### {i}. {path.get('title', '')}" + (f" ({path['fit']})" if path.get("fit") else ""),
                f"**Why it fits:** {path.get('fit_reason', '')}", "",
                "**First steps:**", *[f"- {s}" for s in path.get("first_steps", [])], "",
                "**Skills to build:** " + ", ".join(path.get("skills_to_build", [])), ""]
    for title, key in [("Strengths", "strengths"), ("Areas to work on", "gaps"),
                       ("Resources & project ideas", "resources"), ("What my mentor has learned", "learned")]:
        if p.get(key):
            out += [f"## {title}", *[f"- {x}" for x in p[key]], ""]
    if todos:
        out += ["## 30-day plan"]
        out += [f"- [{'x' if t['done'] else ' '}] {t['task']} ({t['priority']}, due {t['due']})"
                for t in P.sort_tasks(todos, "Due date")]
        out += [""]
    if p.get("cv_feedback"):
        out += ["## CV feedback", p["cv_feedback"], ""]
    if p.get("my_notes"):
        out += ["## My notes", p["my_notes"], ""]
    return "\n".join(out)


def build_feedback(p: dict) -> str:
    lines = [f"- Path '{path.get('title')}': {path['fit']}" for path in p["paths"] if path.get("fit")]
    if p.get("my_notes"):
        lines.append(f"- Student's notes: {p['my_notes']}")
    if p.get("learned"):
        lines.append("- Learned in chat: " + "; ".join(p["learned"]))
    return "\n".join(lines)


def run_generation():
    if not get_api_key():
        st.error("Add a free Groq API key in the sidebar (get one at https://console.groq.com/keys), then try again.")
        st.button("Try again", type="primary")
        return False
    msg = "Your mentor is reworking your profile with your feedback…" if S.regen_feedback \
        else "Your mentor is reading your answers…"
    with st.spinner(msg):
        try:
            new = generate_profile(S.answers, S.cv_text, S.regen_feedback)
        except LLMError as e:
            st.error(str(e))
            st.button("Try again", type="primary")
            return False
    old = S.profile or {}
    new["_gen"] = uuid.uuid4().hex[:6]
    new["my_notes"] = old.get("my_notes", "")
    new["learned"] = old.get("learned", [])
    start = dt.date.today()
    S.plan_start = start.isoformat()
    S.todos = P.merge_regenerated(S.todos, P.from_ai(new.pop("action_plan", []), start))
    S.profile = new
    S.regen, S.regen_feedback = False, None
    return True


def page_profile():
    stepper()
    st.title("🧭 Your career profile")
    if S.answers is None:
        st.info("Take the quiz first.")
        st.button("Take the quiz →", on_click=go, args=("quiz",), type="primary")
        return
    if S.profile is None or S.regen:
        if run_generation():
            st.rerun()  # refresh sidebar/stepper now that the profile exists
        return

    p = S.profile
    st.info("This is a **first draft** your mentor made from your answers. Tell it which paths fit you "
            "and add notes, and it'll rework them. You can also edit anything yourself.", icon="🤝")
    st.markdown(p["summary"])

    st.subheader("Top career paths")
    fit_options = ["👍 Fits me", "🤔 Not sure", "👎 Not for me"]
    for i, path in enumerate(p["paths"]):
        with st.expander(f"**{i + 1}. {path.get('title', 'Path')}**" + (f" · {path['fit']}" if path.get("fit") else ""),
                         expanded=i == 0):
            st.markdown(f"**Why this fits you:** {path.get('fit_reason', '')}")
            if path.get("based_on"):
                st.caption("Based on what you told us: " + " · ".join(f"“{b}”" for b in path["based_on"]))
            st.markdown("**First steps**")
            st.markdown("\n".join(f"- {s}" for s in path.get("first_steps", [])))
            if path.get("skills_to_build"):
                st.markdown("**Skills to build:** " + " · ".join(path["skills_to_build"]))
            fit = st.pills("Does this path fit you?", fit_options, default=path.get("fit"),
                           key=f"fit_{p['_gen']}_{i}")
            path["fit"] = fit

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("💪 Strengths")
        st.markdown("\n".join(f"- {x}" for x in p["strengths"]))
    with c2:
        st.subheader("🌱 To work on")
        st.markdown("\n".join(f"- {x}" for x in p["gaps"]))

    if p.get("questions_for_you"):
        st.subheader("❓ Your mentor's questions for you")
        st.caption("Answering these helps your mentor advise you better.")
        for j, question in enumerate(p["questions_for_you"]):
            qc1, qc2 = st.columns([4, 1])
            qc1.markdown(f"- {question}")
            if qc2.button("Answer in chat", key=f"ask_{p['_gen']}_{j}"):
                S.chat.append({"role": "assistant", "content": question})
                go("chat")
                st.rerun()

    st.subheader("📚 Resources & project ideas")
    st.markdown("\n".join(f"- {x}" for x in p["resources"]))

    if S.cv_text and p.get("cv_feedback"):
        st.subheader("📄 CV feedback")
        st.markdown(p["cv_feedback"])

    if p.get("learned"):
        st.subheader("🧠 What your mentor has learned from your chats")
        st.markdown("\n".join(f"- {x}" for x in p["learned"]))

    with st.expander("✏️ Edit your profile and add notes"):
        with st.form("edit_profile"):
            summary = st.text_area("Summary", p["summary"], height=120)
            titles = [st.text_input(f"Path {i + 1} title", path.get("title", ""), key=f"edit_title_{p['_gen']}_{i}")
                      for i, path in enumerate(p["paths"])]
            lists = {}
            for label, key in [("Strengths", "strengths"), ("To work on", "gaps"), ("Resources", "resources")]:
                lists[key] = st.text_area(f"{label} (one per line)", "\n".join(p[key]), height=110)
            notes = st.text_area("Notes for your mentor: what did it get wrong or miss?", p.get("my_notes", ""),
                                 max_chars=Q.NOTE_MAX_CHARS)
            if st.form_submit_button("Save changes", type="primary"):
                p["summary"] = summary.strip()
                for path, t in zip(p["paths"], titles):
                    path["title"] = t.strip()
                for key, text in lists.items():
                    p[key] = [line.strip() for line in text.splitlines() if line.strip()]
                p["my_notes"] = notes.strip()
                st.toast("Profile saved")
                st.rerun()

    feedback = build_feedback(p)
    with st.container(border=True):
        st.markdown("**🔁 Refine together**")
        if feedback:
            st.caption("Your mentor will rework the profile using your 👍/👎, notes and chat insights. "
                       "Finished tasks and tasks you added are kept.")
        else:
            st.caption("Rate the paths above or add notes, then ask your mentor to rework the profile.")
        if st.button("Refine my profile with my feedback", disabled=not feedback):
            S.regen, S.regen_feedback = True, feedback
            st.rerun()

    st.divider()
    c1, c2, c3 = st.columns(3)
    c1.download_button("⬇️ Download (.md)", profile_markdown(p, S.todos), file_name="career_profile.md",
                       mime="text/markdown", width="stretch")
    c2.button("↺ Retake quiz", on_click=go, args=("quiz",), width="stretch")
    c3.button("🗓️ My 30-day plan →", on_click=go, args=("plan",), type="primary", width="stretch")


def toggle_task(task_id: str):
    for t in S.todos:
        if t["id"] == task_id:
            t["done"] = S[f"done_{task_id}"]


def delete_task(task_id: str):
    S.todos = [t for t in S.todos if t["id"] != task_id]


def page_plan():
    stepper()
    st.title("🗓️ Your 30-day action plan")
    if S.profile is None:
        st.info("Your plan is created with your profile.")
        st.button("Go to profile →", on_click=go, args=("profile",), type="primary")
        return

    start = dt.date.fromisoformat(S.plan_start) if S.plan_start else dt.date.today()
    st.caption(f"Started {start.strftime('%d %b %Y')} · ends {(start + dt.timedelta(days=30)).strftime('%d %b')}. "
               "Tick tasks off, change priorities and dates, add your own. Or ask your mentor to adjust it in chat.")

    total, done = len(S.todos), sum(t["done"] for t in S.todos)
    st.progress(done / total if total else 0.0, text=f"{done} of {total} tasks done")

    f1, f2 = st.columns(2)
    show = f1.segmented_control("Show", ["To do", "Done", "All"], default="To do", key="plan_show")
    sort_by = f2.segmented_control("Sort by", ["Due date", "Priority"], default="Due date", key="plan_sort")
    tasks = P.sort_tasks(S.todos, sort_by or "Due date")
    if show == "To do":
        tasks = [t for t in tasks if not t["done"]]
    elif show == "Done":
        tasks = [t for t in tasks if t["done"]]

    if not tasks:
        st.success("Nothing here. 🎉" if show == "To do" and total else "No tasks yet. Add one below.")
    badge_colour = {"High": "red", "Medium": "orange", "Low": "blue"}
    source_label = {"mentor": "Suggested by your mentor", "chat": "Added from your chat", "you": "Added by you"}
    for t in tasks:
        with st.container(border=True):
            c0, c1, c2, c3, c4 = st.columns([0.5, 5.5, 1.3, 1.8, 1.2], vertical_alignment="center")
            c0.checkbox(t["task"], value=t["done"], key=f"done_{t['id']}", label_visibility="collapsed",
                        on_change=toggle_task, args=(t["id"],))
            c1.markdown(f"~~{t['task']}~~" if t["done"] else t["task"])
            c2.badge(t["priority"], color=badge_colour.get(t["priority"], "gray"))
            text, colour = P.due_label(t["due"], t["done"])
            c3.markdown(f":{colour}[{text}]")
            with c4.popover(":material/info:", help="Why this task matters · edit · delete"):
                if t.get("why"):
                    st.markdown(f"**Why:** {t['why']}")
                st.caption(source_label.get(t["source"], ""))
                with st.form(f"edit_{t['id']}"):
                    new_task = st.text_input("Task", t["task"])
                    new_pri = st.selectbox("Priority", P.PRIORITIES, index=P.PRIORITY_RANK.get(t["priority"], 1))
                    new_due = st.date_input("Due", dt.date.fromisoformat(t["due"]))
                    if st.form_submit_button("Save"):
                        t.update(task=new_task.strip() or t["task"], priority=new_pri, due=new_due.isoformat())
                        st.rerun()
                st.button("Delete task", key=f"del_{t['id']}", on_click=delete_task, args=(t["id"],))

    with st.expander("➕ Add your own task"):
        with st.form("add_task", clear_on_submit=True):
            text = st.text_input("Task", placeholder="e.g. Message a senior who did a frontend internship")
            a1, a2 = st.columns(2)
            pri = a1.selectbox("Priority", P.PRIORITIES, index=1)
            due = a2.date_input("Due", dt.date.today() + dt.timedelta(days=7))
            why = st.text_input("Why (optional)", placeholder="What will this help with?")
            if st.form_submit_button("Add task", type="primary"):
                if text.strip():
                    S.todos.append(P.make_task(text, pri, due, why, source="you"))
                    st.rerun()
                else:
                    st.error("Write the task first.")

    st.divider()
    c1, c2 = st.columns(2)
    c1.button("← Back to profile", on_click=go, args=("profile",), width="stretch")
    c2.button("💬 Talk it through with your mentor →", on_click=go, args=("chat",), type="primary", width="stretch")


def chat_context() -> str:
    ctx = Q.format_answers(S.answers or {}) + "\n\nPROFILE:\n" + profile_markdown(S.profile, [])
    ctx += "\n\nTO-DO LIST:\n" + P.as_text(S.todos) + f"\n(today is {dt.date.today().isoformat()})"
    if S.cv_text:
        ctx += "\n\nCV (excerpt):\n" + S.cv_text[:3000]
    return ctx


def apply_proposal(selected: dict):
    prop, p = S.proposal, S.profile
    if selected.get("summary") and prop["summary"]:
        p["summary"] = prop["summary"]
    p["learned"] = p.get("learned", []) + [x for i, x in enumerate(prop["learned"]) if selected.get(f"learned_{i}")]
    new = [x for i, x in enumerate(prop["new_tasks"]) if selected.get(f"task_{i}")]
    S.todos.extend(P.from_ai(new, dt.date.today(), source="chat"))
    done_ids = {x for i, x in enumerate(prop["complete_task_ids"]) if selected.get(f"done_{i}")}
    for t in S.todos:
        if t["id"] in done_ids:
            t["done"] = True
    S.proposal = None


def show_proposal():
    prop = S.proposal
    tasks_by_id = {t["id"]: t for t in S.todos}
    with st.container(border=True):
        st.markdown("**🔄 Suggested updates. You decide what to keep.**")
        if prop["explanation"]:
            st.markdown(prop["explanation"])
        any_change = False
        selected = {}
        with st.form("proposal_form"):
            if prop["summary"]:
                any_change = True
                selected["summary"] = st.checkbox("Update my profile summary", value=True)
                st.caption(prop["summary"])
            for i, fact in enumerate(prop["learned"]):
                any_change = True
                selected[f"learned_{i}"] = st.checkbox(f"Remember: {fact}", value=True, key=f"pl_{i}")
            for i, task in enumerate(prop["new_tasks"]):
                any_change = True
                selected[f"task_{i}"] = st.checkbox(
                    f"Add task: **{task['task']}** ({task.get('priority', 'Medium')}, in {task.get('due_day', 7)} days)",
                    value=True, key=f"pt_{i}")
                if task.get("why"):
                    st.caption(f"Why: {task['why']}")
            for i, tid in enumerate(prop["complete_task_ids"]):
                if tid in tasks_by_id and not tasks_by_id[tid]["done"]:
                    any_change = True
                    selected[f"done_{i}"] = st.checkbox(f"Mark done: {tasks_by_id[tid]['task']}", value=True,
                                                        key=f"pd_{i}")
            if not any_change:
                st.caption("Nothing new to save from this conversation yet.")
            a1, a2 = st.columns(2)
            apply = a1.form_submit_button("Apply selected", type="primary", disabled=not any_change)
            dismiss = a2.form_submit_button("Dismiss")
        if apply:
            apply_proposal(selected)
            st.toast("Profile and plan updated ✅")
            st.rerun()
        if dismiss:
            S.proposal = None
            st.rerun()


def clear_chat():
    S.chat, S.proposal = [], None


def page_chat():
    stepper()
    st.title("💬 Talk to your mentor")
    if S.profile is None:
        st.info("Your mentor needs your profile first.")
        st.button("Take the quiz →", on_click=go, args=("quiz",), type="primary")
        return
    st.caption("Your mentor explains its reasoning and will ask you questions too. When you've talked something "
               "through, press **Update my profile & plan** and choose which changes to keep.")

    prompt = st.chat_input("Ask about careers, skills, internships… or tell it what you've done") \
        or S.pop("pending_prompt", None)

    if not S.chat and not prompt:
        st.caption("Try asking:")
        cols = st.columns(3)
        starters = [
            "Which path should I prioritise this year?",
            "Can you explain why you suggested my top path?",
            "My plan feels like too much. Can we trim it?",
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
        S.proposal = None
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            try:
                reply = st.write_stream(chat_stream(S.chat, chat_context()))
                S.chat.append({"role": "assistant", "content": reply})
            except LLMError as e:
                S.chat.pop()
                st.error(str(e))

    if any(m["role"] == "user" for m in S.chat):
        if S.proposal:
            show_proposal()
        else:
            c1, c2 = st.columns([3, 1])
            if c1.button("🔄 Update my profile & plan from this chat", type="primary"):
                with st.spinner("Looking for things worth saving…"):
                    try:
                        S.proposal = suggest_updates(chat_context(), S.chat)
                    except LLMError as e:
                        st.error(str(e))
                st.rerun()
            c2.button("Clear chat", on_click=clear_chat, width="stretch")


PAGES = {"home": page_home, "account": page_account, "quiz": page_quiz, "cv": page_cv,
         "profile": page_profile, "plan": page_plan, "chat": page_chat}
PAGES[S.step]()

# Save progress for signed-in users at the end of every run.
if S.user:
    auth.save_data(S.user, {k: S[k] for k in PERSIST_KEYS})

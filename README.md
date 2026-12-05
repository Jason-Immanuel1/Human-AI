# 🧭 CS Career Mentor

A Streamlit app that helps computer science students find a career path, working *with* the student rather than just telling them what to do.

**The journey** (shown as a stepper at the top of every page):

1. **Sign up**: a demo account (or continue as a guest) so your profile, plan and chats are saved and the mentor gets more personal each visit.
2. **Quiz**: one question at a time with a progress bar and a "why we ask" note on each. Choose a *Quick start* (6 questions) or *Deep dive* (11). You can swap at any point and keep your answers. Covers interests outside CS too.
3. **CV (optional)**: PDF, DOCX or TXT, up to 2 MB.
4. **Profile**: 3 career paths, each with *why it fits you* and the answers it's based on. Rate each path (👍 / 🤔 / 👎), edit anything, add notes, then **Refine** to have the mentor rework it. The mentor also asks you questions back.
5. **30-day plan**: a to-do list with checkboxes, priorities, due dates and a "why" for each task. Filter, sort, edit, delete, or add your own.
6. **Mentor chat**: explains its reasoning and offers options. **Update my profile & plan** turns the conversation into suggested changes (new tasks, tasks marked done, profile updates) that you approve one by one.

AI responses come from Groq's free API (model set in `mentor/llm.py`).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Get a free API key at https://console.groq.com/keys, then either:
- copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste the key, or
- set the `GROQ_API_KEY` environment variable.

If the key is missing or the AI call fails, users only see a short "mentor unavailable" message. The details go to the server log (the terminal locally, or **Manage app → logs** on Streamlit Cloud). `.streamlit/config.toml` also hides Streamlit's developer toolbar and error tracebacks.

## Run

```powershell
streamlit run app.py
```

## Accounts (demo only)

Accounts live in `data/users.db` (SQLite, salted PBKDF2 password hashes). This is a demo: on Streamlit Community Cloud the file is wiped whenever the app restarts or redeploys. Use a hosted database for anything real.

## Structure

- `app.py`: pages and flow (home → sign up → quiz → CV → profile → plan → chat)
- `mentor/questions.py`: question bank, the two swappable quizzes, answer formatting
- `mentor/llm.py`: Groq prompts (profile JSON, collaborative chat, chat-to-update suggestions)
- `mentor/plan.py`: 30-day to-do helpers
- `mentor/auth.py`: demo accounts and saved progress
- `mentor/cv_parser.py`: PDF/DOCX/TXT text extraction

# 🧭 CS Career Mentor

A Streamlit app that helps computer science students find a career path:
a short quiz → optional CV upload → an AI-generated career profile (via Groq's free API) → a mentor chat that knows your profile.

Nothing is stored: everything lives in the browser session.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Get a free API key at https://console.groq.com/keys, then either:
- copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste the key, or
- set the `GROQ_API_KEY` environment variable, or
- paste it into the app's sidebar.

## Run

```powershell
streamlit run app.py
```

## Structure

- `app.py` – UI and page flow (home → quiz → CV → profile → chat)
- `mentor/questions.py` – quiz options
- `mentor/cv_parser.py` – PDF/DOCX/TXT text extraction
- `mentor/llm.py` – Groq prompts, JSON profile generation, streamed chat (model set in `MODEL`)

"""Question bank, swappable quizzes, and answer formatting (data only, no Streamlit)."""

NOTE_MAX_CHARS = 500

CONFIDENCE_LABELS = {
    1: "No idea yet",
    2: "A few vague ideas",
    3: "Some direction",
    4: "Fairly sure",
    5: "Very sure",
}

QUESTIONS = {
    "stage": {
        "type": "select",
        "short": "Stage",
        "prompt": "Where are you in your studies?",
        "options": [
            "1st year undergrad", "2nd year undergrad", "3rd year undergrad", "Final year undergrad",
            "Masters / postgrad", "Recent graduate", "Career switcher into CS",
        ],
        "required": True,
        "why": "Advice for a first-year (explore widely) is very different from a final-year (apply now).",
    },
    "areas": {
        "type": "multiselect",
        "short": "CS areas that excite them",
        "prompt": "Which areas of computer science excite you?",
        "hint": "Pick as many as you like.",
        "options": [
            "Web development", "Mobile apps", "AI / Machine learning", "Data science & analytics",
            "Cybersecurity", "Systems, cloud & infrastructure", "Game development", "HCI / UX design",
            "Research & theory", "Embedded & hardware", "Product management",
        ],
        "required": True,
        "why": "These are the starting points for the career paths your mentor suggests.",
    },
    "interests": {
        "type": "multiselect",
        "short": "Interests outside CS",
        "prompt": "What are you into outside of computer science?",
        "hint": "Hobbies, causes, subjects: anything that grabs you.",
        "options": [
            "Music", "Sport & fitness", "Art & design", "Gaming", "Health & medicine",
            "Finance & business", "Environment & climate", "Education & teaching", "Writing & media",
            "Science", "Social causes", "Travel & languages", "Film & photography",
        ],
        "note_label": "Anything else? (optional)",
        "note_placeholder": "e.g. rock climbing, volunteering at a food bank, Formula 1…",
        "required": True,
        "why": "Many great CS careers sit where tech meets another field, like health tech, climate data or music software.",
    },
    "skills": {
        "type": "sliders",
        "short": "Self-rated skills (1-5)",
        "prompt": "How would you rate yourself right now?",
        "hint": "1 = beginner, 5 = strong. Be honest. This isn't a test!",
        "options": ["Programming", "Maths & algorithms", "Design / UX", "Communication", "Teamwork"],
        "required": True,
        "why": "Helps your mentor spot strengths to build on and gaps to plan for.",
    },
    "work_style": {
        "type": "radio",
        "short": "Preferred kind of work",
        "prompt": "Which kind of work sounds most like you?",
        "options": [
            "Building products people use", "Analysing data to find answers", "Researching new ideas",
            "Helping and teaching people", "Leading and organising teams",
        ],
        "required": True,
        "why": "Two people who both like AI might want totally different jobs: one building, one researching.",
    },
    "environment": {
        "type": "radio",
        "short": "Preferred environment",
        "prompt": "Where would you like to work?",
        "options": [
            "Startup", "Big tech company", "Research lab / academia", "Public sector / non-profit",
            "Freelance / own business", "Not sure yet",
        ],
        "required": True,
        "why": "Shapes which roles and companies are suggested, and how to get in.",
    },
    "values": {
        "type": "multiselect",
        "short": "What matters most",
        "prompt": "What matters most to you in a job?",
        "hint": "Pick up to 3.",
        "options": ["Salary", "Social impact", "Stability", "Creativity", "Flexibility / remote", "Constant learning"],
        "max": 3,
        "required": True,
        "why": "Your values decide which paths will actually feel good long-term, not just look good.",
    },
    "alt_study": {
        "type": "text",
        "short": "Would have studied instead of CS",
        "prompt": "If you hadn't studied CS, what would you have studied?",
        "placeholder": "e.g. Psychology, Music, Physics…",
        "required": True,
        "why": "A surprisingly good clue about what motivates you beyond code.",
    },
    "goal": {
        "type": "radio",
        "short": "12-month goal",
        "prompt": "What would you most like to have in 12 months?",
        "options": [
            "An internship or placement", "A graduate job offer", "A place on a Masters / PhD",
            "My own project or startup", "Just a clearer idea of what I want",
        ],
        "required": True,
        "why": "Sets the target your 30-day plan works towards.",
    },
    "time_per_week": {
        "type": "radio",
        "short": "Time available per week for career prep",
        "prompt": "How much time can you spend on career prep each week?",
        "options": ["Under 2 hours", "2-5 hours", "5-10 hours", "10+ hours"],
        "horizontal": True,
        "required": True,
        "why": "So your 30-day plan is realistic for your actual week, not someone else's.",
    },
    "confidence": {
        "type": "scale",
        "short": "Confidence in career direction (1-5)",
        "prompt": "How sure are you about your career direction?",
        "labels": CONFIDENCE_LABELS,
        "default": 2,
        "note_label": "Optional: anything you're passionate or worried about?",
        "note_placeholder": "e.g. I love accessibility but worry I'm not good enough at maths for ML…",
        "required": True,
        "why": "If you're unsure, your mentor focuses on exploring. If you're sure, it focuses on getting there.",
    },
}

QUIZZES = {
    "quick": {
        "name": "Quick start",
        "blurb": "6 questions · about 1 minute",
        "description": "The essentials. Good for a first look. You can switch to the deep dive later and keep your answers.",
        "questions": ["stage", "areas", "interests", "work_style", "values", "confidence"],
    },
    "deep": {
        "name": "Deep dive",
        "blurb": "11 questions · about 3 minutes",
        "description": "Adds skills, goals, environment and the time you have, for a sharper profile and a more realistic plan.",
        "questions": [
            "stage", "areas", "interests", "skills", "work_style", "environment",
            "values", "alt_study", "goal", "time_per_week", "confidence",
        ],
    },
}

ALL_IDS = list(QUESTIONS)


def is_empty(value) -> bool:
    return value is None or value == "" or value == [] or value == {}


def format_answers(answers: dict) -> str:
    """Turn stored answers into plain text for the LLM, in a stable order."""
    lines = []
    for qid in ALL_IDS:
        if qid not in answers or is_empty(answers[qid]):
            continue
        q, val = QUESTIONS[qid], answers[qid]
        if q["type"] == "sliders":
            val = ", ".join(f"{k}: {v}/5" for k, v in val.items())
        elif q["type"] == "scale":
            val = f"{val}/5 ({q['labels'].get(val, '')})"
        elif isinstance(val, list):
            val = ", ".join(val)
        lines.append(f"{q['short']}: {val}")
        note = answers.get(f"{qid}_note")
        if note:
            lines.append(f"  (in their own words: {note})")
    return "\n".join(lines)

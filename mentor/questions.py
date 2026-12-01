"""Questionnaire definition (data only)."""

STAGES = [
    "1st year undergrad",
    "2nd year undergrad",
    "3rd year undergrad",
    "Final year undergrad",
    "Masters / postgrad",
    "Recent graduate",
    "Career switcher into CS",
]

CS_AREAS = [
    "Web development",
    "Mobile apps",
    "AI / Machine learning",
    "Data science & analytics",
    "Cybersecurity",
    "Systems, cloud & infrastructure",
    "Game development",
    "HCI / UX design",
    "Research & theory",
    "Embedded & hardware",
    "Product management",
]

SKILLS = ["Programming", "Maths & algorithms", "Design / UX", "Communication", "Teamwork"]

WORK_STYLES = [
    "Building products people use",
    "Analysing data to find answers",
    "Researching new ideas",
    "Helping and teaching people",
    "Leading and organising teams",
]

ENVIRONMENTS = [
    "Startup",
    "Big tech company",
    "Research lab / academia",
    "Public sector / non-profit",
    "Freelance / own business",
    "Not sure yet",
]

VALUES = ["Salary", "Social impact", "Stability", "Creativity", "Flexibility / remote", "Constant learning"]

CONFIDENCE_LABELS = {
    1: "No idea yet",
    2: "A few vague ideas",
    3: "Some direction",
    4: "Fairly sure",
    5: "Very sure",
}

NUANCE_MAX_CHARS = 500
NUM_QUESTIONS = 8

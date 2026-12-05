"""Generate a Figma-importable SVG of the CS Career Mentor infrastructure.

Usage: python docs/make_architecture_svg.py docs/architecture.svg

Figma-friendly: inline attributes only (no CSS classes), Inter font, every element
wrapped in a <g id="..."> so layers get readable names after import.
"""
import sys
from xml.sax.saxutils import escape

OUT = sys.argv[1]
W, H = 1440, 940
FONT = "Inter, Arial, sans-serif"

C = {  # fill, stroke, title, subtitle
    "ui": ("#EEEDFE", "#534AB7", "#26215C", "#534AB7"),
    "mod": ("#E1F5EE", "#0F6E56", "#04342C", "#0F6E56"),
    "store": ("#FAEEDA", "#854F0B", "#412402", "#854F0B"),
    "ext": ("#FAECE7", "#993C1D", "#4A1B0C", "#993C1D"),
    "neutral": ("#F1EFE8", "#5F5E5A", "#2C2C2A", "#5F5E5A"),
}
parts = []


def sid(s):
    return "".join(ch if ch.isalnum() else "-" for ch in s).strip("-").lower()


def text(x, y, s, size=14, weight=400, fill="#2C2C2A", anchor="middle"):
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" dominant-baseline="middle">{escape(s)}</text>')


def box(x, y, w, h, title, sub=None, kind="ui", sub2=None):
    f, s, t, st = C[kind]
    g = [f'<g id="{sid(title)}">',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{f}" stroke="{s}" stroke-width="1"/>']
    lines = [l for l in (sub, sub2) if l]
    cy = y + h / 2 - 9 * len(lines)
    g.append(text(x + w / 2, cy, title, 14, 600, t))
    for i, l in enumerate(lines):
        g.append(text(x + w / 2, cy + 20 + 17 * i, l, 12, 400, st))
    g.append("</g>")
    parts.append("\n".join(g))


def container(x, y, w, h, label, note=None, dashed=True, fill="#FAFAFB"):
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    g = [f'<g id="{sid(label)}-container">',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{fill}" stroke="#B4B2A9" stroke-width="1"{dash}/>',
         text(x + 20, y + 24, label, 15, 600, "#2C2C2A", "start")]
    if note:
        g.append(text(x + w - 20, y + 24, note, 12, 400, "#888780", "end"))
    g.append("</g>")
    parts.append("\n".join(g))


def arrow(d, label=None, lx=None, ly=None, color="#5F5E5A", both=False, anchor="middle"):
    ms = ' marker-start="url(#arrowhead)"' if both else ""
    g = [f'<g id="arrow-{sid(label or d)[:40]}">',
         f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.5"{ms} marker-end="url(#arrowhead)"/>']
    if label:
        g.append(text(lx, ly, label, 12, 500, "#5F5E5A", anchor))
    g.append("</g>")
    parts.append("\n".join(g))


# ---------------------------------------------------------------- frame + title
parts.append(f'<rect id="background" width="{W}" height="{H}" fill="#FFFFFF"/>')
parts.append(f'<g id="title">{text(40, 44, "CS Career Mentor · core infrastructure", 24, 700, "#2C2C2A", "start")}'
             f'{text(40, 74, "Streamlit app on Streamlit Community Cloud, deployed from GitHub, using Groq for AI", 14, 400, "#5F5E5A", "start")}</g>')

# ---------------------------------------------------------------- left: client
box(40, 250, 190, 76, "Student's browser", "Streamlit web UI", "neutral", "desktop or mobile")

# ---------------------------------------------------------------- cloud container
CX, CY, CW, CH = 290, 120, 840, 770
container(CX, CY, CW, CH, "Streamlit Community Cloud", "runs app.py once per visitor session", dashed=False, fill="#FAFAFB")

# UI layer
container(310, 170, 800, 170, "app.py · UI and page flow", "stepper: 1 → 6")
pages = [("1. Sign up", "account or guest"), ("2. Quiz", "1 question / screen"), ("3. CV", "optional upload"),
         ("4. Profile", "paths + why"), ("5. 30-day plan", "to-do list"), ("6. Mentor chat", "collaborative")]
pw, gap, px = 118, 12, 326
for i, (t, s) in enumerate(pages):
    box(px + i * (pw + gap), 230, pw, 64, t, s, "ui")
    if i < len(pages) - 1:
        x1 = px + i * (pw + gap) + pw
        arrow(f"M {x1 + 1} 262 L {x1 + gap - 1} 262")

# modules layer
container(310, 380, 800, 170, "mentor/ · Python modules")
mods = [("auth.py", "accounts, saved", "progress (PBKDF2)"), ("questions.py", "quiz bank, 2 quizzes,", "answer formatting"),
        ("cv_parser.py", "PDF / DOCX / TXT", "→ plain text"), ("plan.py", "30-day to-do", "logic + sorting"),
        ("llm.py", "prompts, JSON parsing,", "streaming, errors")]
mw, mg, mx = 144, 13, 327
for i, (t, s, s2) in enumerate(mods):
    box(mx + i * (mw + mg), 432, mw, 84, t, s, "mod", s2)
LLM_X = mx + 4 * (mw + mg)  # llm.py left edge

# state layer
container(310, 590, 800, 170, "State, storage and config")
stores = [("Session state", "per visitor, in memory", "answers, profile, chat"),
          ("SQLite · users.db", "demo accounts", "wiped on redeploy"),
          ("App secrets", "GROQ_API_KEY", "never shown in UI"),
          ("Server logs", "errors + AI failures", "Manage app → logs")]
sw, sg, sx = 185, 13, 327
for i, (t, s, s2) in enumerate(stores):
    box(sx + i * (sw + sg), 642, sw, 84, t, s, "store", s2)

box(310, 790, 800, 70, "config.toml", "2 MB upload limit · minimal toolbar · no tracebacks shown to users", "neutral")

# ---------------------------------------------------------------- right: external services
box(1200, 120, 200, 76, "GitHub repository", "Jason-Immanuel1/Human-AI", "neutral", "branch: main")
box(1200, 420, 200, 110, "Groq API", "openai/gpt-oss-120b", "ext", "free tier, rate limited")

calls = [("① Profile draft", "JSON mode"), ("② Mentor chat", "streamed text"), ("③ Update suggestions", "JSON mode")]
for i, (t, s) in enumerate(calls):
    box(1200, 570 + i * 78, 200, 62, t, s, "ext")
parts.append(f'<g id="groq-calls-bracket"><path d="M 1196 570 L 1186 570 L 1186 788 L 1196 788" fill="none" stroke="#993C1D" stroke-width="1"/></g>')
arrow("M 1300 532 L 1300 566", color="#993C1D")

# ---------------------------------------------------------------- arrows
arrow("M 232 288 L 322 288", "HTTPS", 277, 274, both=True)
arrow("M 1198 158 L 1134 158", "deploys", 1166, 142)
arrow("M 710 342 L 710 378", "calls", 722, 360, anchor="start")
arrow("M 710 552 L 710 588", "reads / writes", 722, 570, anchor="start")
llm_mid = LLM_X + mw / 2
arrow(f"M {LLM_X + mw + 2} 474 L 1196 474", None, None, None, both=True, color="#993C1D")
key_x = sx + 2 * (sw + sg) + sw / 2
arrow(f"M {key_x + 40} 640 L {key_x + 40} 570 L {llm_mid} 570 L {llm_mid} 519", "API key", key_x + 48, 604, anchor="start")

# ---------------------------------------------------------------- legend
lg = ['<g id="legend">', text(40, 600, "Legend", 14, 600, "#2C2C2A", "start")]
for i, (k, label) in enumerate([("ui", "UI pages"), ("mod", "Python modules"), ("store", "State & storage"),
                                ("ext", "External AI service"), ("neutral", "Client, repo, config")]):
    f, s, _, _ = C[k]
    y = 626 + i * 30
    lg.append(f'<rect x="40" y="{y}" width="22" height="18" rx="4" fill="{f}" stroke="{s}"/>')
    lg.append(text(72, y + 9, label, 12, 400, "#444441", "start"))
lg.append("</g>")
parts.append("\n".join(lg))

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<title>CS Career Mentor core infrastructure</title>
<defs><marker id="arrowhead" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M1 1 L9 5 L1 9 Z" fill="#5F5E5A"/></marker></defs>
{chr(10).join(parts)}
</svg>
'''
open(OUT, "w", encoding="utf-8").write(svg)
print("wrote", OUT)

"""30-day action plan: to-do helpers (no Streamlit)."""

import datetime as dt
import uuid

PRIORITIES = ["High", "Medium", "Low"]
PRIORITY_RANK = {p: i for i, p in enumerate(PRIORITIES)}


def make_task(task: str, priority: str, due: dt.date, why: str = "", source: str = "you") -> dict:
    return {
        "id": uuid.uuid4().hex[:8],
        "task": task.strip(),
        "priority": priority if priority in PRIORITIES else "Medium",
        "due": due.isoformat(),
        "why": why.strip(),
        "source": source,  # "mentor", "chat" or "you"
        "done": False,
    }


def from_ai(items: list[dict], start: dt.date, source: str = "mentor") -> list[dict]:
    tasks = []
    for item in items:
        if not isinstance(item, dict) or not item.get("task"):
            continue
        try:
            day = min(max(int(item.get("due_day", 7)), 1), 30)
        except (TypeError, ValueError):
            day = 7
        tasks.append(make_task(str(item["task"]), str(item.get("priority", "Medium")).title(),
                               start + dt.timedelta(days=day), str(item.get("why", "")), source))
    return tasks


def merge_regenerated(old: list[dict], new: list[dict]) -> list[dict]:
    """On profile regeneration keep finished tasks and the student's own; replace open mentor tasks."""
    keep = [t for t in old if t["done"] or t["source"] != "mentor"]
    return keep + new


def sort_tasks(tasks: list[dict], by: str) -> list[dict]:
    if by == "Priority":
        key = lambda t: (t["done"], PRIORITY_RANK.get(t["priority"], 1), t["due"])
    else:
        key = lambda t: (t["done"], t["due"], PRIORITY_RANK.get(t["priority"], 1))
    return sorted(tasks, key=key)


def due_label(due_iso: str, done: bool, today: dt.date | None = None) -> tuple[str, str]:
    """Return (text, colour) for a due date."""
    today = today or dt.date.today()
    due = dt.date.fromisoformat(due_iso)
    days = (due - today).days
    text = due.strftime("%d %b")
    if done:
        return f"Due {text}", "gray"
    if days < 0:
        return f"Overdue · {text}", "red"
    if days == 0:
        return "Due today", "orange"
    if days <= 3:
        return f"Due {text} · in {days}d", "orange"
    return f"Due {text}", "gray"


def as_text(tasks: list[dict]) -> str:
    if not tasks:
        return "(no tasks yet)"
    return "\n".join(
        f"- [{t['id']}] {'DONE' if t['done'] else 'todo'} | {t['priority']} | due {t['due']} | {t['task']}"
        for t in sort_tasks(tasks, "Due date")
    )

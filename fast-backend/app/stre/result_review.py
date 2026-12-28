"""Candidate's answer key after results: every question as they saw it, their answer, the
correct answer, and section-wise counts. Pure Python, shared by Django and FastAPI."""

from decimal import Decimal

OBJECTION_PREFIX = "Answer key objection: Q"


def _fmt(value):
    return format(Decimal(value).normalize(), "f") if value else "0"


def objection_number(subject):
    """'Answer key objection: Q12 (…)' -> 12, else None."""
    text = str(subject or "")
    if not text.startswith(OBJECTION_PREFIX):
        return None
    digits = ""
    for ch in text[len(OBJECTION_PREFIX):]:
        if not ch.isdigit():
            break
        digits += ch
    return int(digits) if digits else None


def build_review(questions, correct_ids, negative_marking, objected=()):
    """questions: the exam payload (candidate order, options as shown, selected_option_id).
    correct_ids: ids (str) of correct options."""
    negative = Decimal(str(negative_marking or 0))
    correct_ids = {str(i) for i in correct_ids}
    objected = set(objected)
    rows, sections = [], {}
    for number, q in enumerate(questions, start=1):
        picked = str(q["selected_option_id"]) if q.get("selected_option_id") is not None else None
        letters = {str(o["id"]): chr(65 + i) for i, o in enumerate(q["options"])}
        correct_letter = next((letter for oid, letter in letters.items() if oid in correct_ids), "")
        status = "unanswered" if not picked else ("correct" if picked in correct_ids else "wrong")
        marks = Decimal(str(q["marks"]))
        gained = marks if status == "correct" else (-negative if status == "wrong" else Decimal("0"))
        label = (q.get("section") or "General").strip() or "General"
        sec = sections.setdefault(label, {"label": label, "correct": 0, "wrong": 0, "unanswered": 0, "total": 0, "marks": Decimal("0"), "out_of": Decimal("0")})
        sec[status] += 1
        sec["total"] += 1
        sec["marks"] += gained
        sec["out_of"] += marks
        rows.append({
            "number": number, "section": label, "text": q["text"],
            "options": [{"letter": letters[str(o["id"])], "text": o["text"]} for o in q["options"]],
            "your_answer": letters.get(picked, "") if picked else "", "correct_answer": correct_letter,
            "status": status, "marks": _fmt(gained), "objected": number in objected,
        })
    return {
        "sections": [{**s, "marks": _fmt(s["marks"]), "out_of": _fmt(s["out_of"])} for s in sections.values()],
        "questions": rows,
    }

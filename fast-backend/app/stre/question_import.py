"""Port of backend/apps/stre/question_import.py — STRE online exam question bank:
bulk Excel/CSV upload. Mirrors results_router.py's own _read_table()/upload-view
pattern (openpyxl + csv, synchronous, all-or-nothing) — question banks are
realistically tens of rows, so no background job is needed."""
import csv
import io
import re
import uuid
from decimal import Decimal, InvalidOperation

from fastapi import status

from app.core.errors import ApiError
from app.stre.models import StreExam, StreQuestion, StreQuestionOption

REQUIRED_HEADERS = ("question", "optiona", "optionb", "optionc", "optiond", "correctoption")
OPTION_LETTERS = ("A", "B", "C", "D")


def _normalize(cell) -> str:
    return re.sub(r"[^a-z]", "", str(cell or "").lower())


def _read_table(filename: str, raw: bytes) -> list[list]:
    name = (filename or "").lower()
    if len(raw) > 5 * 1024 * 1024:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"file": ["File is too large (max 5 MB)."]})
    if name.endswith(".xlsx"):
        try:
            from openpyxl import load_workbook

            sheet = load_workbook(io.BytesIO(raw), read_only=True, data_only=True).worksheets[0]
            return [list(r) for r in sheet.iter_rows(values_only=True)]
        except Exception as exc:  # noqa: BLE001 — any openpyxl parse failure is a bad file, not a server error
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"file": ["This Excel file could not be read. Save it as .xlsx and try again."]}) from exc
    if name.endswith(".csv"):
        for enc in ("utf-8-sig", "cp1252"):
            try:
                return list(csv.reader(io.StringIO(raw.decode(enc))))
            except UnicodeDecodeError:
                continue
    raise ApiError(status.HTTP_400_BAD_REQUEST, {"file": ["Upload the Excel (.xlsx) or CSV question file."]})


def parse_rows(filename: str, raw: bytes) -> tuple[list[dict], str | None]:
    """Returns (rows, header_error). rows: list of {line, question, options: [A,B,C,D], correct, marks}."""
    table = _read_table(filename, raw)
    header_idx = next((i for i, r in enumerate(table[:10]) if all(h in {_normalize(c) for c in r} for h in REQUIRED_HEADERS)), None)
    if header_idx is None:
        return [], "Header row with “Question”, “Option A”–“Option D” and “Correct Option” columns not found. Use the template."
    header = [_normalize(c) for c in table[header_idx]]

    def col(name: str) -> int | None:
        return header.index(name) if name in header else None

    q_i, correct_i, marks_i = col("question"), col("correctoption"), col("marks")
    subject_i, band_i, section_i = col("subject"), col("classband"), col("section")
    opt_i = [col(f"option{letter.lower()}") for letter in OPTION_LETTERS]

    def get(r: list, i: int | None):
        return r[i] if i is not None and i < len(r) else ""

    rows = []
    for line, r in enumerate(table[header_idx + 1:], start=header_idx + 2):
        if not any(str(c or "").strip() for c in r):
            continue
        rows.append({
            "line": line,
            "subject": str(get(r, subject_i) or "").strip(),
            "class_band": str(get(r, band_i) or "all").strip().lower() or "all",
            "section": str(get(r, section_i) or "General").strip() or "General",
            "question": str(get(r, q_i) or "").strip(),
            "options": [str(get(r, i) or "").strip() for i in opt_i],
            "correct": str(get(r, correct_i) or "").strip().upper(),
            "marks": get(r, marks_i),
        })
    return rows, None


def validate_rows(rows: list[dict]) -> tuple[list[dict], list[str]]:
    """rows -> (valid_rows, error_strings). All-or-nothing: any error blocks import."""
    errors: list[str] = []
    valid: list[dict] = []
    for row in rows:
        line = row["line"]
        if not row["question"]:
            errors.append(f"Row {line}: question text is required.")
            continue
        if len(row.get("subject", "")) > 100 or len(row.get("section", "")) > 100:
            errors.append(f"Row {line}: subject and section must be 100 characters or fewer.")
            continue
        if row.get("class_band", "all") not in {"all", "3-5", "6-8", "9-12", "higher"}:
            errors.append(f"Row {line}: Class Band must be all, 3-5, 6-8, 9-12 or higher.")
            continue
        if any(not opt for opt in row["options"]):
            errors.append(f"Row {line}: all four options (A–D) are required.")
            continue
        if row["correct"] not in OPTION_LETTERS:
            errors.append(f"Row {line}: “Correct Option” must be A, B, C or D.")
            continue
        marks_raw = str(row["marks"] if row["marks"] is not None else "").strip()
        if marks_raw == "":
            marks = Decimal("1")
        else:
            try:
                marks = Decimal(marks_raw)
            except InvalidOperation:
                errors.append(f"Row {line}: “Marks” must be a number.")
                continue
            if marks <= 0:
                errors.append(f"Row {line}: “Marks” must be greater than 0.")
                continue
        valid.append({**row, "marks": marks})
    return valid, errors


async def import_rows(db, exam: StreExam, rows: list[dict]) -> int:
    """Bulk-insert StreQuestion + StreQuestionOption rows. order = file row position."""
    from sqlalchemy import func, select

    base_order = await db.scalar(select(func.count()).select_from(StreQuestion).where(StreQuestion.exam_id == exam.id)) or 0
    questions = []
    for i, row in enumerate(rows, start=1):
        question = StreQuestion(id=uuid.uuid4(), exam_id=exam.id, subject=row.get("subject", ""), class_band=row.get("class_band", "all"), section=row.get("section") or "General", text=row["question"], marks=row["marks"], order=base_order + i)
        db.add(question)
        questions.append(question)
    await db.flush()
    for question, row in zip(questions, rows):
        for order, letter in enumerate(OPTION_LETTERS, start=1):
            db.add(StreQuestionOption(
                id=uuid.uuid4(), question_id=question.id, text=row["options"][order - 1],
                is_correct=(letter == row["correct"]), order=order,
            ))
    await db.flush()
    return len(questions)


def template_file() -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Questions"
    ws.append(["Subject", "Class Band", "Section", "Question", "Option A", "Option B", "Option C", "Option D", "Correct Option", "Marks"])
    from openpyxl.comments import Comment
    ws["A1"].comment = Comment("Leave blank to share this question with all subjects.", "Oshitech")
    ws["B1"].comment = Comment("Use all, 3-5, 6-8, 9-12 or higher. Blank means all classes.", "Oshitech")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4F46E5")
    ws.append(["", "3-5", "Section A — Mathematics", "2 + 2 = ?", "3", "4", "5", "6", "B", 1])
    ws.append(["", "6-8", "Section B — Science", "Which planet is known as the Red Planet?", "Venus", "Jupiter", "Mars", "Saturn", "C", 1])
    ws.append(["", "9-12", "Section C — English", "Choose the synonym of ‘happy’.", "Glad", "Angry", "Tired", "Afraid", "A", 1])
    ws.append(["", "higher", "Section D — General Knowledge & Reasoning", "What is the capital of India?", "Mumbai", "New Delhi", "Kolkata", "Chennai", "B", 1])
    for letter, width in zip("ABCDEFGHIJ", (22, 14, 32, 42, 16, 16, 16, 16, 14, 10)):
        ws.column_dimensions[letter].width = width
    for row in ws.iter_rows(min_row=2):
        row[9].number_format = "@"
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def apply_overrides(rows, section="", class_band=""):
    """Bulk upload into one section / class band: the admin's choice replaces the file's column."""
    section = str(section or "").strip()
    class_band = str(class_band or "").strip().lower()
    for row in rows:
        if section:
            row["section"] = section
        if class_band:
            row["class_band"] = class_band
    return rows

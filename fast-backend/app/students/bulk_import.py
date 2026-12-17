"""Port of apps/students/bulk_import.py — Excel (.xlsx) / CSV file -> check
(dry run) -> background me accounts banana. Uses FastAPI's own BackgroundTasks
instead of Django's Celery task (see router.py's comment on that tradeoff):
simpler, not crash-durable — acceptable for this scope."""
import csv
import io
import re
import secrets
import uuid as uuid_module
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import AcademicYear, ClassRoom, Course
from app.accounts.models import User
from app.core.errors import ApiError
from app.core.security.password_validation import validate_password_strength
from app.core.security.passwords import hash_password
from app.core.validators import normalize_mobile, validate_birth_date, validate_person_name
from app.students.models import Student, StudentImportJob
from app.students.service import issue_id_card

MAX_ROWS = 2000
MAX_MB = 5
CREDENTIAL_HOURS = 24

# (field, header in template, required, example 1, example 2, help)
COLUMNS = [
    ("first_name", "First name", True, "Aarav", "Diya", "Student's first name"),
    ("last_name", "Last name", False, "Sharma", "Verma", ""),
    ("admission_no", "Admission no", True, "2026001", "2026002", "Unique in your school"),
    ("class_level", "Class", True, "5", "10", "1 to 12 (also: Class 5, V)"),
    ("section", "Section", False, "A", "", "Must exist as a classroom in the current session (optional)"),
    ("roll_no", "Roll no", False, "1", "", ""),
    ("date_of_birth", "Date of birth", False, "15-08-2015", "02-01-2010", "DD-MM-YYYY"),
    ("gender", "Gender", False, "M", "F", "M / F / O (or Male / Female / Other)"),
    ("father_name", "Father name", True, "Rakesh Sharma", "Anil Verma", ""),
    ("mother_name", "Mother name", True, "Sunita Sharma", "Pooja Verma", ""),
    ("guardian_phone", "Parent phone", False, "9876543210", "9123456780", "10-digit mobile"),
    ("email", "Email", False, "aarav.sharma@example.com", "", "Login email. Leave empty to auto-create a login ID"),
    ("password", "Password", False, "", "", "Leave empty to auto-generate (you get a download)"),
    ("blood_group", "Blood group", False, "B+", "", "A+ A- B+ B- AB+ AB- O+ O-"),
    ("address", "Address", False, "12 MG Road, Varanasi", "", ""),
]
FIELDS = [c[0] for c in COLUMNS]
ALIASES = {
    "firstname": "first_name", "name": "first_name", "student_name": "first_name", "lastname": "last_name", "surname": "last_name",
    "admission_number": "admission_no", "admission": "admission_no", "adm_no": "admission_no", "admno": "admission_no", "sr_no": "admission_no",
    "class": "class_level", "std": "class_level", "standard": "class_level", "grade": "class_level",
    "sec": "section", "roll": "roll_no", "roll_number": "roll_no",
    "dob": "date_of_birth", "birth_date": "date_of_birth", "father": "father_name", "fathers_name": "father_name", "father_s_name": "father_name",
    "mother": "mother_name", "mothers_name": "mother_name", "mother_s_name": "mother_name",
    "phone": "guardian_phone", "parent_phone": "guardian_phone", "guardian_phone_no": "guardian_phone", "mobile": "guardian_phone", "parent_mobile": "guardian_phone", "guardian_mobile": "guardian_phone", "contact": "guardian_phone",
    "email_id": "email", "e_mail": "email", "blood": "blood_group",
}
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10, "xi": 11, "xii": 12}
GENDERS = {"m": "M", "male": "M", "boy": "M", "f": "F", "female": "F", "girl": "F", "o": "O", "other": "O"}


def _key(header) -> str:
    k = re.sub(r"[^a-z0-9]+", "_", str(header or "").strip().lower().replace("*", "")).strip("_")
    return k if k in FIELDS else ALIASES.get(k, ALIASES.get(k.replace("_", ""), k))


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # Excel: 2026001.0 -> 2026001
    return " ".join(str(value).split())


def read_rows(file_name: str, raw: bytes) -> list[tuple[int, dict]]:
    """File bytes -> list of (row_number, dict). .xlsx aur .csv dono."""
    name = (file_name or "").lower()
    if len(raw) > MAX_MB * 1024 * 1024:
        raise ApiError(400, {"file": [f"File is too large. Keep it under {MAX_MB} MB (about {MAX_ROWS} students)."]})

    if name.endswith((".xlsx", ".xlsm")):
        try:
            from openpyxl import load_workbook
            sheet = load_workbook(io.BytesIO(raw), read_only=True, data_only=True).worksheets[0]
            table = [list(r) for r in sheet.iter_rows(values_only=True)]
        except Exception as exc:  # noqa: BLE001 — kharab file
            raise ApiError(400, {"file": ["This Excel file could not be read. Save it as .xlsx and try again."]}) from exc
    elif name.endswith(".csv"):
        text = None
        for enc in ("utf-8-sig", "cp1252"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ApiError(400, {"file": ["This CSV file could not be read."]})
        table = list(csv.reader(io.StringIO(text)))
    elif name.endswith(".xls"):
        raise ApiError(400, {"file": ["Old .xls files are not supported. In Excel use File → Save As → Excel Workbook (.xlsx)."]})
    else:
        raise ApiError(400, {"file": ["Upload an Excel (.xlsx) or CSV file."]})

    header_idx = next((i for i, r in enumerate(table[:10]) if {"first_name", "admission_no"} <= {_key(c) for c in r}), None)
    if header_idx is None:
        raise ApiError(400, {"file": ["Header row not found. Use the template — it needs at least “First name” and “Admission no” columns."]})
    keys = [_key(c) for c in table[header_idx]]
    rows = []
    for offset, r in enumerate(table[header_idx + 1:], start=header_idx + 2):
        values = {k: r[i] for i, k in enumerate(keys) if k in FIELDS and i < len(r)}
        if not any(_text(v) for v in values.values()):
            continue  # khali row
        rows.append((offset, values))
    if not rows:
        raise ApiError(400, {"file": ["No student rows found below the header."]})
    if len(rows) > MAX_ROWS:
        raise ApiError(400, {"file": [f"{len(rows)} rows found. Upload at most {MAX_ROWS} students per file."]})
    return rows


def _parse_date(value) -> tuple[str | None, str | None]:
    if value in (None, ""):
        return None, None
    if isinstance(value, datetime):
        return value.date().isoformat(), None
    if isinstance(value, date):
        return value.isoformat(), None
    if isinstance(value, (int, float)) and 1000 < value < 80000:  # Excel serial date
        return (date(1899, 12, 30) + timedelta(days=int(value))).isoformat(), None
    text = _text(value)
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d-%m-%y", "%d/%m/%y", "%d %b %Y", "%d %B %Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).date().isoformat(), None
        except ValueError:
            continue
    return None, "Use DD-MM-YYYY, e.g. 15-08-2015."


def _parse_class(value) -> str | None:
    text = _text(value).lower().replace("class", "").replace("std", "").strip(" .-")
    if text.isdigit() and 1 <= int(text) <= 12:
        return str(int(text))
    if text in ROMAN:
        return str(ROMAN[text])
    return None


def _generate_password() -> str:
    words = ["Lotus", "Tiger", "River", "Mango", "Cloud", "Star", "Peacock", "Neem", "Ganga", "Kite"]
    return f"{secrets.choice(words)}@{secrets.randbelow(900000) + 100000}"


def _login_id(admission_no: str, school_code: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "", admission_no.lower()) or secrets.token_hex(3)
    return f"{slug}.{re.sub(r'[^a-z0-9]+', '', school_code.lower())}@student.local"


async def validate_rows(db: AsyncSession, school_id: UUID, school_code: str, rows: list[tuple[int, dict]]) -> tuple[list[dict], list[dict]]:
    """Har row check: return (valid list, errors list). Database me kuch nahi likhta."""
    classroom_rows = (await db.execute(
        select(ClassRoom, Course)
        .join(Course, Course.id == ClassRoom.course_id)
        .join(AcademicYear, AcademicYear.id == ClassRoom.academic_year_id)
        .where(ClassRoom.school_id == school_id, AcademicYear.is_current.is_(True))
    )).all()
    rooms: dict[tuple[str, str], ClassRoom] = {}
    for room, course in classroom_rows:
        level = course.name.lower().replace("class", "").strip()
        rooms[(level, room.section.strip().lower())] = room
    classroom_ids = [room.id for room in rooms.values()]
    classroom_counts: dict[UUID, int] = {}
    if classroom_ids:
        count_rows = (await db.execute(
            select(Student.classroom_id, func.count(Student.id)).where(Student.classroom_id.in_(classroom_ids)).group_by(Student.classroom_id)
        )).all()
        classroom_counts = dict(count_rows)

    existing_adm = set((await db.execute(select(Student.admission_no).where(Student.school_id == school_id))).scalars().all())
    adm_count = Counter(_text(v.get("admission_no")) for _, v in rows)
    email_count = Counter(_text(v.get("email")).lower() for _, v in rows if _text(v.get("email")))
    candidate_emails = {
        (_text(values.get("email")) or _login_id(_text(values.get("admission_no")), school_code)).lower()
        for _, values in rows
    }
    existing_emails = set()
    if candidate_emails:
        existing_emails = set((await db.execute(select(func.lower(User.email)).where(func.lower(User.email).in_(candidate_emails)))).scalars().all())

    valid, errors = [], []
    seats = dict(classroom_counts)
    for line, values in rows:
        problems: dict[str, str] = {}
        data = {f: _text(values.get(f)) for f in FIELDS if f not in ("date_of_birth", "class_level", "gender", "section")}
        adm = data["admission_no"]
        level = _parse_class(values.get("class_level"))
        if not level:
            problems["class_level"] = "Class must be 1 to 12."
        else:
            data["class_level"] = level
        dob_iso, dob_err = _parse_date(values.get("date_of_birth"))
        if dob_err:
            problems["date_of_birth"] = dob_err
        elif dob_iso:
            data["date_of_birth"] = dob_iso
        g = _text(values.get("gender")).lower()
        if g:
            if g not in GENDERS:
                problems["gender"] = "Use M, F or O."
            else:
                data["gender"] = GENDERS[g]
        data["blood_group"] = data["blood_group"].upper().replace(" ", "").replace("VE", "")
        if adm and adm in existing_adm:
            problems["admission_no"] = "This admission number already exists in your school."
        elif adm and adm_count[adm] > 1:
            problems["admission_no"] = "Repeated in this file."
        if data["email"] and email_count[data["email"].lower()] > 1:
            problems["email"] = "Repeated in this file."
        if not data["email"] and adm:
            data["email"] = _login_id(adm, school_code)
        elif data["email"] and data["email"].lower() in existing_emails:
            problems["email"] = "An account with this email already exists."
        generated = not data["password"]
        if generated:
            data["password"] = _generate_password()
        else:
            password_errors = validate_password_strength(data["password"])
            if password_errors:
                problems["password"] = password_errors[0]
        section = _text(values.get("section")).lower()
        room = None
        if section and level:
            room = rooms.get((level, section))
            if room is None:
                problems["section"] = f"No Class {level} - {section.upper()} classroom in the current session."
            else:
                seats[room.id] = seats.get(room.id, 0) + 1
                if room.capacity and seats[room.id] > room.capacity:
                    problems["section"] = f"Class {level} - {section.upper()} is full ({room.capacity} seats)."
                data["classroom"] = str(room.id)
        if not data.get("father_name"):
            problems.setdefault("father_name", "This field is required.")
        else:
            try:
                data["father_name"] = validate_person_name(data["father_name"])
            except ValueError as exc:
                problems["father_name"] = str(exc)
        if not data.get("mother_name"):
            problems.setdefault("mother_name", "This field is required.")
        else:
            try:
                data["mother_name"] = validate_person_name(data["mother_name"])
            except ValueError as exc:
                problems["mother_name"] = str(exc)
        if data.get("guardian_phone"):
            try:
                data["guardian_phone"] = normalize_mobile(data["guardian_phone"])
            except ValueError as exc:
                problems["guardian_phone"] = str(exc)
        if "date_of_birth" in data:
            try:
                validate_birth_date(date.fromisoformat(data["date_of_birth"]))
            except ValueError as exc:
                problems["date_of_birth"] = str(exc)

        data = {k: v for k, v in data.items() if v != ""}
        if problems:
            errors.append({"row": line, "admission_no": adm, "name": f"{data.get('first_name', '')} {data.get('last_name', '')}".strip(), "errors": problems})
        else:
            valid.append({"row": line, "data": data, "password": data["password"], "generated": generated, "room_id": str(room.id) if room else None, "room_section": room.section if room else ""})
    return valid, errors


def preview(valid: list[dict], errors: list[dict], total: int) -> dict:
    sample = [
        {"row": v["row"], "admission_no": v["data"]["admission_no"], "name": f"{v['data'].get('first_name', '')} {v['data'].get('last_name', '')}".strip(),
         "class_level": v["data"].get("class_level", ""), "section": v["room_section"], "email": v["data"].get("email", "")}
        for v in valid[:15]
    ]
    return {"total": total, "valid": len(valid), "invalid": len(errors), "errors": errors[:300], "preview": sample}


async def create_all(job_id: UUID, school_id: UUID, valid: list[dict]) -> None:
    """Runs in a FastAPI BackgroundTasks context — its own DB session (the request's
    session is closed by the time this runs)."""
    from app.db.base import async_session_maker

    async with async_session_maker() as db:
        try:
            job = (await db.execute(select(StudentImportJob).where(StudentImportJob.id == job_id))).scalar_one_or_none()
            if job is None or job.status == "done":
                return
            credentials = []
            for index, item in enumerate(valid):
                data = dict(item["data"])
                password = data.pop("password")
                data.pop("profile_photo", None)
                classroom_id = data.pop("classroom", None)
                date_of_birth = data.pop("date_of_birth", None)

                email = data.pop("email").lower()
                first_name = data.pop("first_name")
                last_name = data.pop("last_name", "") or ""
                user = User(
                    id=uuid_module.uuid4(), email=email, first_name=first_name, last_name=last_name,
                    password=hash_password(password), role="student", school_id=school_id,
                    date_joined=datetime.now(timezone.utc),
                )
                db.add(user)
                await db.flush()

                student = Student(
                    id=uuid_module.uuid4(), school_id=school_id, user_id=user.id,
                    classroom_id=UUID(classroom_id) if classroom_id else None,
                    date_of_birth=date.fromisoformat(date_of_birth) if date_of_birth else None,
                    **{k: v for k, v in data.items() if k in {
                        "admission_no", "roll_no", "class_level", "gender", "father_name", "mother_name",
                        "guardian_phone", "blood_group", "address",
                    }},
                )
                db.add(student)
                await db.flush()
                await issue_id_card(db, school_id=school_id, student_id=student.id)

                credentials.append({
                    "admission_no": student.admission_no, "name": f"{user.first_name} {user.last_name}".strip(),
                    "class_level": student.class_level, "section": item["room_section"], "email": user.email,
                    "password": item["password"] if item["generated"] else "(as given in file)",
                })
                job.done = index + 1
                if (index + 1) % 50 == 0:
                    await db.flush()

            job.credentials = credentials
            job.status = "done"
            job.done = len(valid)
            await db.commit()
        except Exception:  # noqa: BLE001 — job fail dikhana hai, server crash nahi
            await db.rollback()
            job = (await db.execute(select(StudentImportJob).where(StudentImportJob.id == job_id))).scalar_one_or_none()
            if job is not None and job.status != "done":
                job.status = "failed"
                job.error = "Import failed and nothing was saved. Please review the file and try again."
                await db.commit()


def job_payload(job: StudentImportJob) -> dict:
    expired = job.created_at < datetime.now(timezone.utc) - timedelta(hours=CREDENTIAL_HOURS)
    credentials = [] if expired else job.credentials
    return {
        "id": str(job.id), "status": job.status, "total": job.total, "done": job.done, "error": job.error,
        "file_name": job.file_name, "created_at": job.created_at, "credentials_available": bool(credentials),
        "created": len(credentials) if job.status == "done" else 0,
    }


def credentials_csv(job: StudentImportJob) -> str:
    out = io.StringIO()
    out.write("﻿")  # Excel me Hindi/Rs sahi dikhe
    writer = csv.writer(out)
    writer.writerow(["Admission no", "Name", "Class", "Section", "Login email", "Temporary password"])
    for c in job.credentials:
        writer.writerow([c["admission_no"], c["name"], c["class_level"], c["section"], c["email"], c["password"]])
    return out.getvalue()


def template_file(kind: str) -> tuple[bytes, str, str]:
    headers = [f"{c[1]}{' *' if c[2] else ''}" for c in COLUMNS]
    ex1, ex2 = [c[3] for c in COLUMNS], [c[4] for c in COLUMNS]
    if kind == "csv":
        out = io.StringIO()
        out.write("﻿")
        writer = csv.writer(out)
        writer.writerows([headers, ex1, ex2])
        return out.getvalue().encode("utf-8"), "text/csv", "students-import-template.csv"

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Students"
    ws.append(headers)
    ws.append(ex1)
    ws.append(ex2)
    for i, col in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4F46E5" if col[2] else "64748B")
        ws.column_dimensions[cell.column_letter].width = max(14, len(col[1]) + 6)
        for r in range(2, 2002):
            ws.cell(row=r, column=i).number_format = "@"  # sab text: 0 / date auto-badalna band
    ws.freeze_panes = "A2"
    info = wb.create_sheet("How to fill")
    info.append(["Column", "Required", "How to fill"])
    for c in COLUMNS:
        info.append([c[1], "Yes" if c[2] else "No", c[5]])
    info.append([])
    info.append(["Tips", "", "Delete the 2 example rows before uploading. Up to 2000 students per file. Blue columns are required."])
    for cell in info[1]:
        cell.font = Font(bold=True)
    info.column_dimensions["A"].width = 18
    info.column_dimensions["C"].width = 80
    for row in info.iter_rows(min_row=2):
        row[2].alignment = Alignment(wrap_text=True)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "students-import-template.xlsx"

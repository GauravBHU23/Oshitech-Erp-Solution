"""Port of backend/apps/stre/results.py's module-level business logic: marks
entry (table/Excel), competition ranking, and the result payload shape shared
by the admin result-list view and the public result/certificate-verify views.
The routes themselves (admin + public) live in app/stre/results_router.py."""
import re
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.stre.models import StreExam, StreRegistration, StreResult

ABSENT_WORDS = {"ab", "absent", "a", "abs"}


async def candidates(db: AsyncSession, exam: StreExam) -> list[StreRegistration]:
    """Jinke admit card issue hue, ya jinhone online exam diya — wahi exam me baithe."""
    from sqlalchemy import or_

    from app.stre.models import StreExamSession

    took_online = select(StreExamSession.registration_id).where(StreExamSession.registration_id == StreRegistration.id).exists()
    return (await db.execute(
        select(StreRegistration).where(
            StreRegistration.exam_id == exam.id,
            or_(StreRegistration.status == StreRegistration.Status.ADMIT_CARD_ISSUED, took_online),
            StreRegistration.roll_no != "",
        ).order_by(StreRegistration.roll_no)
    )).scalars().all()


async def recompute_ranks(db: AsyncSession, exam: StreExam) -> None:
    """Competition ranking: 95, 90, 90, 85 -> 1, 2, 2, 4. Absent / bina marks = rank nahi.
    Percentile = jitne % candidates is candidate ke marks ke barabar ya usse kam score kiye
    (ties ko aadha-aadha baant kar) — standard competitive-exam definition (JEE/CAT style)."""
    from app.stre.exam_engine import class_band_for_level

    results = (await db.execute(select(StreResult).where(StreResult.exam_id == exam.id))).scalars().all()
    levels = dict((await db.execute(select(StreRegistration.id, StreRegistration.class_level).where(StreRegistration.exam_id == exam.id))).all())
    # Each class band writes a different paper, so ranks and percentiles are counted per band.
    bands: dict = {}
    for r in results:
        if not r.is_absent and r.marks is not None:
            bands.setdefault(class_band_for_level(levels.get(r.registration_id, "")), []).append(r)
    ranks: dict = {}
    percentiles: dict = {}
    for group in bands.values():
        scored = sorted(group, key=lambda r: r.marks, reverse=True)
        total = len(scored)
        prev, rank = None, 0
        for position, r in enumerate(scored, start=1):
            if r.marks != prev:
                rank, prev = position, r.marks
            ranks[r.id] = rank
        for r in scored:
            below = sum(1 for other in scored if other.marks < r.marks)
            equal = sum(1 for other in scored if other.marks == r.marks)
            percentiles[r.id] = round((below + Decimal(equal) / 2) / total * 100, 2) if total else None
    for r in results:
        new_rank = ranks.get(r.id)
        new_percentile = percentiles.get(r.id)
        if r.rank != new_rank:
            r.rank = new_rank
        if r.percentile != new_percentile:
            r.percentile = new_percentile
    await db.flush()


def _parse_marks(raw, total: int) -> tuple[Decimal | None, bool, str | None]:
    """'78' / '78.5' / 'AB' -> (marks, absent, error)."""
    text = str(raw if raw is not None else "").strip()
    if text == "":
        return None, False, None
    if text.lower() in ABSENT_WORDS:
        return None, True, None
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None, False, "Marks must be a number, or AB for absent."
    if value < 0 or value > total:
        return None, False, f"Marks must be between 0 and {total}."
    return value.quantize(Decimal("0.01")), False, None


async def apply_rows(db: AsyncSession, exam: StreExam, rows: list[dict]) -> tuple[int, list[dict]]:
    """rows: [{roll_no, marks, absent}] -> (saved_count, errors). Sab sahi ho tabhi save."""
    by_roll = {reg.roll_no.upper(): reg for reg in await candidates(db, exam)}
    errors: list[dict] = []
    clean: list[tuple[StreRegistration, Decimal | None, bool]] = []
    seen: set[str] = set()
    for i, row in enumerate(rows, start=1):
        line = row.get("line")
        if line is None:
            line = i
        roll = str(row.get("roll_no", "")).strip().upper()
        if roll.endswith(".0"):
            roll = roll[:-2]
        reg = by_roll.get(roll)
        if not roll:
            continue
        if reg is None:
            errors.append({"line": line, "roll_no": roll, "error": "Roll number not found among candidates with an admit card."})
            continue
        if roll in seen:
            errors.append({"line": line, "roll_no": roll, "error": "Repeated roll number."})
            continue
        seen.add(roll)
        marks, absent, err = _parse_marks(row.get("marks"), exam.total_marks)
        if str(row.get("absent", "")).strip().lower() in ("1", "true", "yes", "y", "ab", "absent"):
            marks, absent, err = None, True, None
        if err:
            errors.append({"line": line, "roll_no": roll, "error": err})
            continue
        clean.append((reg, marks, absent))
    if errors:
        return 0, errors

    existing = {r.registration_id: r for r in (await db.execute(select(StreResult).where(StreResult.exam_id == exam.id))).scalars().all()}
    for reg, marks, absent in clean:
        result = existing.get(reg.id)
        if result is None:
            db.add(StreResult(registration_id=reg.id, exam_id=exam.id, marks=marks, is_absent=absent))
        else:
            result.marks = marks
            result.is_absent = absent
    await db.flush()
    await recompute_ranks(db, exam)
    await db.commit()
    return len(clean), []


BAND_LABELS = {"3-5": "Classes 3–5", "6-8": "Classes 6–8", "9-12": "Classes 9–12", "higher": "Graduation / PG"}


def band_label(class_level) -> str:
    from app.stre.exam_engine import class_band_for_level

    return BAND_LABELS.get(class_band_for_level(class_level), "")


def result_payload(result: StreResult, reg: StreRegistration, exam: StreExam, candidate_count: int, *, full: bool = True) -> dict:
    data = {
        "roll_no": reg.roll_no, "registration_no": reg.registration_no, "full_name": reg.full_name,
        "exam_title": exam.title, "exam_date": exam.exam_date, "total_marks": exam.total_marks,
        "marks": None if result.marks is None else float(result.marks), "is_absent": result.is_absent,
        "rank": result.rank, "percentile": None if result.percentile is None else float(result.percentile),
        "percentage": result.percentage(exam), "award": result.award(exam),
        "correct_answers": result.correct_answers, "wrong_answers": result.wrong_answers,
        "unanswered_answers": result.unanswered_answers,
        "accuracy": None if result.accuracy is None else float(result.accuracy),
        "candidates": candidate_count,
        "class_band": band_label(reg.class_level),
    }
    if full:
        award = result.award(exam)
        data.update({
            "father_name": reg.father_name, "school_name": reg.school_name, "class_level": reg.class_level, "subject": reg.subject,
            "certificate_code": result.certificate_code if award else "",
            "published_at": exam.results_published_at,
        })
    return data


def normalize_header(cell) -> str:
    return re.sub(r"[^a-z]", "", str(cell or "").lower())

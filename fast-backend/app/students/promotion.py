"""Port of apps/students/promotion.py — session change (promote/detain/pass-out)
business logic, kept separate from router.py the same way Django keeps it in its
own module."""
import uuid
from collections import Counter

from sqlalchemy import Integer, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import AcademicYear, ClassRoom, Course
from app.accounts.models import User
from app.core.errors import ApiError
from app.students.models import IDCard, Student, StudentPromotion, StudentWithdrawal

ACTIONS = {"promote": "promoted", "detain": "detained", "pass_out": "passed_out"}
LEVELS = [str(n) for n in range(1, 13)]


def _as_bool(value, default: bool) -> bool:
    if value is None or value == "":
        return default
    return str(value).lower() in ("1", "true", "yes", "on")


async def _get_classroom(db: AsyncSession, school_id: uuid.UUID, value, year: AcademicYear, field: str) -> ClassRoom | None:
    if not value:
        return None
    try:
        room_id = uuid.UUID(str(value))
    except ValueError:
        raise ApiError(400, {field: ["Classroom not found in this school."]}) from None
    room = (await db.execute(
        select(ClassRoom).where(ClassRoom.id == room_id, ClassRoom.school_id == school_id)
    )).scalar_one_or_none()
    if room is None:
        raise ApiError(400, {field: ["Classroom not found in this school."]})
    if room.academic_year_id != year.id:
        raise ApiError(400, {field: [f"Choose a classroom of the new session ({year.name})."]})
    return room


async def _free_seats(db: AsyncSession, room: ClassRoom) -> int:
    taken = await db.scalar(select(func.count()).select_from(Student).where(Student.classroom_id == room.id, Student.is_active.is_(True)))
    return room.capacity - (taken or 0)


async def run_promotion(db: AsyncSession, school_id: uuid.UUID, performed_by_id: uuid.UUID, data: dict) -> dict:
    level = str(data.get("from_class_level", "")).strip()
    if level not in LEVELS:
        raise ApiError(400, {"from_class_level": ["Select the current class (1–12)."]})

    year_id = data.get("target_year")
    year = None
    if year_id:
        try:
            year = (await db.execute(select(AcademicYear).where(AcademicYear.id == uuid.UUID(str(year_id)), AcademicYear.school_id == school_id))).scalar_one_or_none()
        except ValueError:
            year = None
    if year is None:
        raise ApiError(400, {"target_year": ["Select the new academic year (session)."]})

    to_room = await _get_classroom(db, school_id, data.get("to_classroom"), year, "to_classroom")
    detain_room = await _get_classroom(db, school_id, data.get("detain_classroom"), year, "detain_classroom")

    decisions = data.get("decisions")
    if not isinstance(decisions, list) or not decisions:
        raise ApiError(400, {"decisions": ["Select at least one student."]})
    wanted: dict[str, str] = {}
    for item in decisions:
        if not isinstance(item, dict) or item.get("action") not in ACTIONS:
            raise ApiError(400, {"decisions": ["Each student needs an action: promote, detain or pass out."]})
        wanted[str(item.get("student"))] = item["action"]

    if level == "12" and "promote" in wanted.values():
        raise ApiError(400, {"decisions": ["Class 12 students cannot be promoted. Mark them as passed out (or detain)."]})

    try:
        student_ids = [uuid.UUID(sid) for sid in wanted]
    except ValueError:
        raise ApiError(400, {"decisions": ["Invalid student list."]}) from None
    students_stmt = select(Student).where(Student.school_id == school_id, Student.is_active.is_(True), Student.class_level == level, Student.id.in_(student_ids))
    if data.get("from_classroom"):
        try:
            students_stmt = students_stmt.where(Student.classroom_id == uuid.UUID(str(data["from_classroom"])))
        except ValueError:
            pass
    students = (await db.execute(students_stmt)).scalars().all()
    if len(students) != len(wanted):
        raise ApiError(400, {"decisions": ["Some selected students are not active students of this class. Reload and try again."]})

    already_stmt = (
        select(Student.admission_no)
        .join(StudentPromotion, StudentPromotion.student_id == Student.id)
        .where(StudentPromotion.student_id.in_(student_ids), StudentPromotion.academic_year_id == year.id, StudentPromotion.undone.is_(False))
    )
    already = sorted((await db.execute(already_stmt)).scalars().all())
    if already:
        raise ApiError(400, {"decisions": [f"{len(already)} student(s) were already moved to {year.name} (e.g. {', '.join(already[:5])}). Undo that promotion first."]})

    counts = Counter(wanted.values())
    next_level = str(int(level) + 1)
    if to_room and counts["promote"]:
        course = (await db.execute(select(Course).where(Course.id == to_room.course_id))).scalar_one()
        room_level = course.name.lower().replace("class", "").strip()
        if room_level.isdigit() and room_level != next_level:
            raise ApiError(400, {"to_classroom": [f"Promoted students go to Class {next_level}; this classroom is {course.name}."]})
        free = await _free_seats(db, to_room)
        if counts["promote"] > free:
            raise ApiError(400, {"to_classroom": [f"This section has only {max(free, 0)} seats left for {counts['promote']} students. Increase capacity or choose another section."]})
    if detain_room and counts["detain"]:
        free = await _free_seats(db, detain_room)
        if counts["detain"] > free:
            raise ApiError(400, {"detain_classroom": [f"This section has only {max(free, 0)} seats left for {counts['detain']} students."]})

    reset_roll = _as_bool(data.get("reset_roll_no"), True)
    renew_cards = _as_bool(data.get("renew_id_cards"), True)
    make_current = _as_bool(data.get("make_year_current"), False)
    batch = uuid.uuid4()

    cards_by_student = {
        card.student_id: card
        for card in (await db.execute(select(IDCard).where(IDCard.student_id.in_(student_ids)))).scalars().all()
    }

    for student in students:
        act = wanted[str(student.id)]
        card = cards_by_student.get(student.id)
        record = StudentPromotion(
            id=uuid.uuid4(), school_id=school_id, batch=batch, student_id=student.id, action=ACTIONS[act], academic_year_id=year.id,
            from_class_level=student.class_level, from_classroom_id=student.classroom_id, from_roll_no=student.roll_no,
            from_valid_until=card.valid_until if card else None, performed_by_id=performed_by_id,
        )
        if act == "promote":
            student.class_level = next_level
            student.classroom_id = to_room.id if to_room else None
        elif act == "detain":
            student.classroom_id = detain_room.id if detain_room else None
        else:
            student.is_active = False  # pass out: record rehta hai, ID card apne aap invalid
        if reset_roll and act != "pass_out":
            student.roll_no = ""
        record.to_class_level = student.class_level
        record.to_classroom_id = student.classroom_id
        db.add(record)
        if card and renew_cards and act != "pass_out" and not card.is_revoked:
            card.valid_until = year.end_date

    if make_current:
        await db.execute(AcademicYear.__table__.update().where(AcademicYear.school_id == school_id, AcademicYear.id != year.id).values(is_current=False))
        await db.execute(AcademicYear.__table__.update().where(AcademicYear.id == year.id).values(is_current=True))

    await db.commit()

    parts = []
    if counts["promote"]:
        parts.append(f"{counts['promote']} promoted to Class {next_level}")
    if counts["detain"]:
        parts.append(f"{counts['detain']} detained in Class {level}")
    if counts["pass_out"]:
        parts.append(f"{counts['pass_out']} passed out")
    return {
        "batch": str(batch), "year": year.name,
        "promoted": counts["promote"], "detained": counts["detain"], "passed_out": counts["pass_out"],
        "detail": f"Session {year.name}: " + ", ".join(parts) + ".",
    }


async def undo_batch(db: AsyncSession, school_id: uuid.UUID, batch) -> dict:
    try:
        batch_id = uuid.UUID(str(batch))
    except ValueError:
        raise ApiError(400, {"batch": ["Invalid promotion."]}) from None

    records = (await db.execute(
        select(StudentPromotion).where(StudentPromotion.school_id == school_id, StudentPromotion.batch == batch_id, StudentPromotion.undone.is_(False))
    )).scalars().all()
    if not records:
        raise ApiError(400, {"batch": ["This promotion was not found or is already undone."]})

    student_ids = [r.student_id for r in records]
    earliest_created_at = min(r.created_at for r in records)
    newer_exists = await db.scalar(
        select(StudentPromotion.id).where(
            StudentPromotion.student_id.in_(student_ids), StudentPromotion.undone.is_(False),
            StudentPromotion.created_at > earliest_created_at, StudentPromotion.batch != batch_id,
        )
    )
    if newer_exists:
        raise ApiError(400, {"batch": ["Some of these students were moved again later. Undo the newer promotion first."]})

    withdrawn = await db.scalar(select(StudentWithdrawal.id).where(StudentWithdrawal.student_id.in_(student_ids)))
    if withdrawn:
        raise ApiError(400, {"batch": ["A student in this promotion has since withdrawn."]})

    students_by_id = {
        s.id: s for s in (await db.execute(select(Student).where(Student.id.in_(student_ids)))).scalars().all()
    }
    for record in records:
        student = students_by_id[record.student_id]
        student.class_level = record.from_class_level
        student.classroom_id = record.from_classroom_id
        student.roll_no = record.from_roll_no
        student.is_active = True
        if record.from_valid_until:
            card = (await db.execute(select(IDCard).where(IDCard.student_id == student.id))).scalar_one_or_none()
            if card:
                card.valid_until = record.from_valid_until
        record.undone = True

    await db.commit()
    return {"restored": len(records), "detail": f"Promotion undone. {len(records)} student(s) are back in their previous class."}


async def recent_batches(db: AsyncSession, school_id: uuid.UUID | None) -> list[dict]:
    stmt = (
        select(
            StudentPromotion.batch, AcademicYear.name, StudentPromotion.from_class_level, StudentPromotion.undone,
            func.count(StudentPromotion.id), func.max(StudentPromotion.created_at), func.max(User.email),
            func.sum((StudentPromotion.action == "promoted").cast(Integer)),
            func.sum((StudentPromotion.action == "detained").cast(Integer)),
            func.sum((StudentPromotion.action == "passed_out").cast(Integer)),
        )
        .join(AcademicYear, AcademicYear.id == StudentPromotion.academic_year_id)
        .outerjoin(User, User.id == StudentPromotion.performed_by_id)
    )
    if school_id:
        stmt = stmt.where(StudentPromotion.school_id == school_id)
    stmt = (
        stmt.group_by(StudentPromotion.batch, AcademicYear.name, StudentPromotion.from_class_level, StudentPromotion.undone)
        .order_by(func.max(StudentPromotion.created_at).desc())
        .limit(20)
    )

    rows = (await db.execute(stmt)).all()
    return [
        {
            "batch": str(batch), "year": year_name, "from_class_level": from_level, "undone": undone,
            "total": total, "promoted": promoted or 0, "detained": detained or 0, "passed_out": passed_out or 0,
            "at": at, "by": by or "",
        }
        for batch, year_name, from_level, undone, total, at, by, promoted, detained, passed_out in rows
    ]

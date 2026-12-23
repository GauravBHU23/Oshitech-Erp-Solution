"""Port of backend/apps/stre/exam_engine.py — STRE online exam-taking: session
start, state, answer auto-save, submit/grade. Server-side time is the only
authority for the exam deadline (`ends_at` is computed once at start and stored
— never recomputed from a client-sent elapsed time). Question and option order
are shuffled once at start and frozen in `question_order`/`StreExamAnswer.option_order`
so a reconnecting candidate sees the exact same order.

Scoring logic must match the Django port bit-for-bit (same comparison: correct
option -> sum marks), since the same Postgres rows are visible from either API.
"""
import random
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.stre.models import StreExam, StreExamAnswer, StreExamAttendance, StreExamSession, StreQuestion, StreQuestionOption, StreRegistration, StreResult

IST = ZoneInfo("Asia/Kolkata")


def class_band_for_level(level: str | None) -> str:
    value = str(level or "").strip().lower()
    if value in {"3", "4", "5"}:
        return "3-5"
    if value in {"6", "7", "8"}:
        return "6-8"
    if value in {str(n) for n in range(9, 13)}:
        return "9-12"
    if value in {"grad", "pg"}:
        return "higher"
    return ""


def _section_key(subject: str | None, section: str | None) -> str:
    return f"{(subject or '').strip().casefold()}::{(section or 'General').strip().casefold()}"


def _active_section(session: StreExamSession, now: datetime | None = None):
    now = now or datetime.now(IST)
    plan = session.section_plan or []
    for index, section in enumerate(plan):
        if now < datetime.fromisoformat(section["ends_at"]):
            return index, section
    return (len(plan) - 1, plan[-1]) if plan else (None, None)


def _window_bounds(exam: StreExam, day: date) -> tuple[datetime, datetime] | tuple[None, None]:
    if not (exam.online_window_start and exam.online_window_end):
        return None, None
    start = datetime.combine(day, exam.online_window_start, tzinfo=IST)
    end = datetime.combine(day, exam.online_window_end, tzinfo=IST)
    return start, end


def ensure_eligible(reg: StreRegistration, exam: StreExam) -> None:
    if reg.exam_mode != "online":
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This registration is for the offline exam, not the online exam.")
    if not reg.is_paid:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Fee is not paid yet.")
    if not (exam.online_window_start and exam.online_window_end):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Online exam is not enabled for this exam.")
    if not exam.online_exam_open:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The exam cell has not opened the online exam yet. You can sign in, but the exam starts only after the exam cell opens it.")
    now = datetime.now(IST)
    if now.date() != exam.exam_date:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The online exam is only available on the exam date.")
    start, end = _window_bounds(exam, exam.exam_date)
    if not (start <= now <= end):
        raise ApiError(status.HTTP_400_BAD_REQUEST, f"The online exam window is {exam.online_window_start.strftime('%I:%M %p')} - {exam.online_window_end.strftime('%I:%M %p')}.")


async def record_system_check(db: AsyncSession, reg: StreRegistration, exam: StreExam) -> StreExamSession:
    ensure_eligible(reg, exam)
    # Serialize concurrent first checks before the unique session exists.
    await db.execute(select(StreRegistration.id).where(StreRegistration.id == reg.id).with_for_update())
    session = (await db.execute(select(StreExamSession).where(
        StreExamSession.registration_id == reg.id
    ).with_for_update())).scalar_one_or_none()
    if session is None:
        session = StreExamSession(id=uuid.uuid4(), registration_id=reg.id)
        db.add(session)
    elif session.status != StreExamSession.Status.NOT_STARTED:
        raise ApiError(400, "This exam has already started.")
    session.system_check_passed_at = datetime.now(IST)
    session.last_seen_at = datetime.now(IST)
    await db.flush()
    return session


async def record_exam_ping(db: AsyncSession, reg: StreRegistration) -> StreExamSession:
    if reg.exam_mode != "online" or reg.status == StreRegistration.Status.CANCELLED:
        raise ApiError(400, "This registration is not active for an online exam.")
    await db.execute(select(StreRegistration.id).where(StreRegistration.id == reg.id).with_for_update())
    session = (await db.execute(select(StreExamSession).where(StreExamSession.registration_id == reg.id).with_for_update())).scalar_one_or_none()
    if session is None:
        session = StreExamSession(id=uuid.uuid4(), registration_id=reg.id)
        db.add(session)
    if session.status not in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
        session.last_seen_at = datetime.now(IST)
    await db.flush()
    return session


async def report_exam_issue(db: AsyncSession, reg: StreRegistration, note: str) -> StreExamSession:
    if reg.exam_mode != "online" or reg.status == StreRegistration.Status.CANCELLED:
        raise ApiError(400, "This registration is not active for an online exam.")
    clean = note.strip()
    if len(clean) < 3:
        raise ApiError(400, "Describe the problem in at least 3 characters.")
    await db.execute(select(StreRegistration.id).where(StreRegistration.id == reg.id).with_for_update())
    session = (await db.execute(select(StreExamSession).where(StreExamSession.registration_id == reg.id).with_for_update())).scalar_one_or_none()
    if session is None:
        session = StreExamSession(id=uuid.uuid4(), registration_id=reg.id)
        db.add(session)
    if session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
        raise ApiError(400, "The exam has already been submitted.")
    session.issue_note = clean[:500]
    session.issue_reported_at = datetime.now(IST)
    session.issue_resolved_at = None
    session.last_seen_at = datetime.now(IST)
    await db.flush()
    return session


async def start_session(db: AsyncSession, reg: StreRegistration, exam: StreExam) -> StreExamSession:
    """Idempotent: returns the existing session if already started, else creates + starts one."""
    ensure_eligible(reg, exam)
    session = (await db.execute(select(StreExamSession).where(
        StreExamSession.registration_id == reg.id
    ).with_for_update())).scalar_one_or_none()
    if session is not None and session.status != StreExamSession.Status.NOT_STARTED:
        return session
    checked = session.system_check_passed_at if session else None
    if checked is None or not timedelta(0) <= datetime.now(IST) - checked <= timedelta(minutes=10):
        raise ApiError(400, "Please complete the system check first.")

    from sqlalchemy import or_
    band = class_band_for_level(getattr(reg, "class_level", ""))
    questions = (await db.execute(select(StreQuestion).where(
        StreQuestion.exam_id == exam.id, StreQuestion.is_active.is_(True),
        or_(StreQuestion.subject == "", StreQuestion.subject.ilike((reg.subject or "").strip())),
        or_(StreQuestion.class_band == "all", StreQuestion.class_band == band),
    ).order_by(StreQuestion.order, StreQuestion.created_at))).scalars().all()
    if not questions:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This exam has no questions yet. Contact the exam admin.")

    sections: dict[tuple[str, str], list[StreQuestion]] = {}
    for question in questions:
        key = ((getattr(question, "subject", "") or "").strip().casefold(), (getattr(question, "section", "General") or "General").strip().casefold())
        sections.setdefault(key, []).append(question)
    order = []
    for section_questions in sections.values():
        random.shuffle(section_questions)
        order.extend(str(q.id) for q in section_questions)
    now = datetime.now(IST)
    section_plan = []
    configured_limits = getattr(exam, "section_time_limits", None) or {}
    if configured_limits:
        cleaned_limits = {str(label).strip(): int(minutes) for label, minutes in configured_limits.items()}
        cursor = now
        for (subject_key, section_key), section_questions in sections.items():
            label = (getattr(section_questions[0], "section", "General") or "General").strip()
            minutes = cleaned_limits.get(label)
            if minutes is None or minutes < 1:
                raise ApiError(400, f"The exam admin has not set a valid time for section {label}. Please contact the exam cell.")
            section_end = cursor + timedelta(minutes=minutes)
            section_plan.append({
                "key": f"{subject_key}::{section_key}",
                "label": label,
                "minutes": minutes,
                "starts_at": cursor.isoformat(),
                "ends_at": section_end.isoformat(),
                "question_ids": [str(question.id) for question in section_questions],
            })
            cursor = section_end
        if cursor > now + timedelta(minutes=exam.online_duration_minutes):
            raise ApiError(400, "Section time limits exceed the total exam duration. Please contact the exam cell.")
    session.question_order = order
    session.section_plan = section_plan
    session.started_at = now
    session.ends_at = cursor if section_plan else now + timedelta(minutes=exam.online_duration_minutes)
    session.status = StreExamSession.Status.IN_PROGRESS
    session.last_seen_at = now
    await db.flush()
    attendance = (await db.execute(select(StreExamAttendance).where(StreExamAttendance.registration_id == reg.id).with_for_update())).scalar_one_or_none()
    if attendance is None:
        attendance = StreExamAttendance(id=uuid.uuid4(), registration_id=reg.id, status="present", source="online", marked_at=now, note="Online exam started")
        db.add(attendance)
    else:
        attendance.status, attendance.source, attendance.marked_at, attendance.note = "present", "online", now, "Online exam started"
    await db.flush()

    question_ids = [q.id for q in questions]
    options_by_question: dict[uuid.UUID, list[uuid.UUID]] = {qid: [] for qid in question_ids}
    for opt in (await db.execute(select(StreQuestionOption).where(StreQuestionOption.question_id.in_(question_ids)))).scalars().all():
        options_by_question[opt.question_id].append(opt.id)
    for q in questions:
        option_ids = [str(oid) for oid in options_by_question.get(q.id, [])]
        random.shuffle(option_ids)
        db.add(StreExamAnswer(id=uuid.uuid4(), session_id=session.id, question_id=q.id, option_order=option_ids))
    await db.flush()
    return session


async def _question_payload(db: AsyncSession, session: StreExamSession) -> list[dict]:
    answers = (await db.execute(select(StreExamAnswer).where(StreExamAnswer.session_id == session.id))).scalars().all()
    answers_by_question = {str(a.question_id): a for a in answers}
    question_ids = [uuid.UUID(qid) for qid in session.question_order]
    questions_by_id = {str(q.id): q for q in (await db.execute(select(StreQuestion).where(StreQuestion.id.in_(question_ids)))).scalars().all()}
    all_options = (await db.execute(select(StreQuestionOption).where(StreQuestionOption.question_id.in_(question_ids)))).scalars().all()
    options_by_question_id: dict[str, dict[str, StreQuestionOption]] = {}
    for opt in all_options:
        options_by_question_id.setdefault(str(opt.question_id), {})[str(opt.id)] = opt

    out = []
    for qid in session.question_order:
        q = questions_by_id.get(str(qid))
        if q is None:
            continue
        answer = answers_by_question.get(str(q.id))
        options_by_id = options_by_question_id.get(str(q.id), {})
        option_order = answer.option_order if answer and answer.option_order else list(options_by_id.keys())
        out.append({
            "id": q.id,
            "subject": q.subject,
            "section": q.section,
            "section_key": _section_key(q.subject, q.section),
            "text": q.text,
            "marks": q.marks,
            "options": [{"id": options_by_id[oid].id, "text": options_by_id[oid].text} for oid in option_order if oid in options_by_id],
            "selected_option_id": answer.selected_option_id if answer else None,
        })
    return out


async def session_state(db: AsyncSession, session: StreExamSession, exam: StreExam) -> dict:
    remaining = None
    now = datetime.now(IST)
    if session.status == StreExamSession.Status.IN_PROGRESS and session.ends_at:
        remaining = max(0, int((session.ends_at - now).total_seconds()))
    section_index, active_section = _active_section(session, now)
    section_remaining = None
    if session.status == StreExamSession.Status.IN_PROGRESS and active_section:
        section_remaining = max(0, int((datetime.fromisoformat(active_section["ends_at"]) - now).total_seconds()))
    summary = {}
    if session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
        answers = (await db.execute(select(StreExamAnswer).where(StreExamAnswer.session_id == session.id))).scalars().all()
        selected_ids = [a.selected_option_id for a in answers if a.selected_option_id]
        correct_ids: set[uuid.UUID] = set()
        if selected_ids:
            correct_ids = set((await db.execute(select(StreQuestionOption.id).where(StreQuestionOption.id.in_(selected_ids), StreQuestionOption.is_correct.is_(True)))).scalars().all())
        correct = sum(1 for a in answers if a.selected_option_id in correct_ids)
        wrong = sum(1 for a in answers if a.selected_option_id and a.selected_option_id not in correct_ids)
        attempted = correct + wrong
        summary = {"correct_answers": correct, "wrong_answers": wrong,
                   "unanswered_answers": max(0, len(answers) - attempted),
                   "accuracy": round(correct * 100 / attempted, 2) if attempted else 0.0}
    return {
        "status": session.status,
        "started_at": session.started_at,
        "ends_at": session.ends_at,
        "remaining_seconds": remaining,
        "active_section_key": active_section["key"] if active_section else None,
        "active_section_label": active_section["label"] if active_section else None,
        "section_remaining_seconds": section_remaining,
        "section_number": section_index + 1 if section_index is not None else None,
        "section_count": len(session.section_plan or []),
        "section_time_limits": getattr(exam, "section_time_limits", None) or {},
        "questions": await _question_payload(db, session) if session.started_at else [],
        "score": session.score,
        "total_marks": getattr(exam, "total_marks", None),
        "negative_marking": exam.negative_marking,
        **summary,
    }


async def save_answer(db: AsyncSession, session: StreExamSession, question_id: uuid.UUID, selected_option_id: uuid.UUID | None) -> StreExamAnswer:
    session = (await db.execute(select(StreExamSession).where(StreExamSession.id == session.id).with_for_update().execution_options(populate_existing=True))).scalar_one()
    if session.status != StreExamSession.Status.IN_PROGRESS:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This exam session is not in progress.")
    if session.ends_at and datetime.now(IST) > session.ends_at:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Time is over for this exam. It will be submitted automatically.")
    _, active_section = _active_section(session)
    if active_section and str(question_id) not in active_section["question_ids"]:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This section's time is over. Your exam has moved to the next section; refresh the exam to continue.")
    answer = (await db.execute(select(StreExamAnswer).where(StreExamAnswer.session_id == session.id, StreExamAnswer.question_id == question_id))).scalar_one_or_none()
    if answer is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This question does not belong to this exam session.")
    if selected_option_id:
        valid_ids = {oid for (oid,) in (await db.execute(select(StreQuestionOption.id).where(StreQuestionOption.question_id == question_id))).all()}
        if selected_option_id not in valid_ids:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "Invalid option for this question.")
    answer.selected_option_id = selected_option_id
    session.last_seen_at = datetime.now(IST)
    await db.flush()
    return answer


async def advance_section(db: AsyncSession, session: StreExamSession) -> StreExamSession:
    session = (await db.execute(select(StreExamSession).where(StreExamSession.id == session.id).with_for_update().execution_options(populate_existing=True))).scalar_one()
    if session.status != StreExamSession.Status.IN_PROGRESS:
        raise ApiError(400, "This exam session is not in progress.")
    plan = list(session.section_plan or [])
    index, active = _active_section(session)
    if not active or index is None or index >= len(plan) - 1:
        raise ApiError(400, "There is no next timed section.")
    now = datetime.now(IST)
    old_end = datetime.fromisoformat(active["ends_at"])
    if now < old_end:
        shift = now - old_end
        plan[index]["ends_at"] = now.isoformat()
        for next_section in plan[index + 1:]:
            next_section["starts_at"] = (datetime.fromisoformat(next_section["starts_at"]) + shift).isoformat()
            next_section["ends_at"] = (datetime.fromisoformat(next_section["ends_at"]) + shift).isoformat()
        session.section_plan = plan
        session.ends_at = datetime.fromisoformat(plan[-1]["ends_at"])
        session.last_seen_at = now
        await db.flush()
    return session


async def grade_and_submit(db: AsyncSession, session: StreExamSession, reg: StreRegistration, *, auto: bool = False) -> StreExamSession:
    """Grades every answered MCQ, stores the score, syncs it into StreResult, and
    marks the session submitted/auto_submitted. Idempotent — calling twice on an
    already-submitted session is a no-op."""
    session = (await db.execute(select(StreExamSession).where(StreExamSession.id == session.id).with_for_update().execution_options(populate_existing=True))).scalar_one()
    if session.status == StreExamSession.Status.NOT_STARTED:
        raise ApiError(400, "Exam has not been started yet.")
    if session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
        return session

    answers = (await db.execute(select(StreExamAnswer).where(StreExamAnswer.session_id == session.id))).scalars().all()
    selected_ids = [a.selected_option_id for a in answers if a.selected_option_id]
    options_by_id: dict[uuid.UUID, StreQuestionOption] = {}
    if selected_ids:
        for opt in (await db.execute(select(StreQuestionOption).where(StreQuestionOption.id.in_(selected_ids)))).scalars().all():
            options_by_id[opt.id] = opt
    question_ids = [a.question_id for a in answers]
    questions_by_id: dict[uuid.UUID, StreQuestion] = {}
    if question_ids:
        for q in (await db.execute(select(StreQuestion).where(StreQuestion.id.in_(question_ids)))).scalars().all():
            questions_by_id[q.id] = q

    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    score = Decimal("0")
    correct = wrong = unanswered = 0
    for answer in answers:
        if not answer.selected_option_id:
            unanswered += 1
            continue  # unanswered: no credit, no penalty
        opt = options_by_id.get(answer.selected_option_id)
        if opt and opt.is_correct:
            correct += 1
            score += questions_by_id[answer.question_id].marks
        else:
            wrong += 1
            score -= exam.negative_marking
    score = max(score, Decimal("0"))  # never a negative total

    session.score = score
    session.submitted_at = datetime.now(IST)
    session.last_seen_at = session.submitted_at
    session.status = StreExamSession.Status.AUTO_SUBMITTED if auto else StreExamSession.Status.SUBMITTED
    await db.flush()

    result = (await db.execute(select(StreResult).where(StreResult.registration_id == reg.id))).scalar_one_or_none()
    if result is None:
        db.add(StreResult(id=uuid.uuid4(), registration_id=reg.id, exam_id=reg.exam_id, marks=score, is_absent=False,
                          correct_answers=correct, wrong_answers=wrong, unanswered_answers=unanswered,
                          accuracy=Decimal(str(round(correct * 100 / (correct + wrong), 2))) if correct + wrong else Decimal("0")))
    else:
        result.marks = score
        result.is_absent = False
        result.correct_answers = correct
        result.wrong_answers = wrong
        result.unanswered_answers = unanswered
        result.accuracy = Decimal(str(round(correct * 100 / (correct + wrong), 2))) if correct + wrong else Decimal("0")
    await db.flush()

    from app.core.emails import send_feedback_request  # lazy: avoids import cycle

    await send_feedback_request(db, reg, exam)
    return session


async def auto_submit_expired(db: AsyncSession) -> int:
    """Sweep: close out any in-progress session whose time is already up. Returns count closed."""
    now = datetime.now(IST)
    expired = (await db.execute(
        select(StreExamSession).where(StreExamSession.status == StreExamSession.Status.IN_PROGRESS, StreExamSession.ends_at < now)
    )).scalars().all()
    count = 0
    for session in expired:
        reg = (await db.execute(select(StreRegistration).where(StreRegistration.id == session.registration_id))).scalar_one()
        await grade_and_submit(db, session, reg, auto=True)
        count += 1
    if count:
        await db.commit()
    return count

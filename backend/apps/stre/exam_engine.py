"""STRE online exam-taking: session start, state, answer auto-save, submit/grade.

Server-side time is the only authority for the exam deadline (`ends_at` is computed
once at start and stored — never recomputed from a client-sent elapsed time). Question
and option order are shuffled once at start and frozen in `question_order`/
`StreExamAnswer.option_order` so a reconnecting candidate sees the exact same order.
"""
import random
import logging
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import StreExamAnswer, StreExamAttendance, StreExamSession, StreQuestion, StreRegistration, StreResult


def class_band_for_level(level):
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


def _section_key(subject, section):
    return f"{(subject or '').strip().casefold()}::{(section or 'General').strip().casefold()}"


def _active_section(session, now=None):
    now = now or timezone.now()
    plan = session.section_plan or []
    for index, section in enumerate(plan):
        if now < datetime.fromisoformat(section["ends_at"]):
            return index, section
    return (len(plan) - 1, plan[-1]) if plan else (None, None)


def extend_time(session, minutes, now=None):
    """Give a candidate extra minutes (power cut, internet loss). The running section and every
    later section move by the same amount, so section timers and the total timer stay in step."""
    if session.status != StreExamSession.Status.IN_PROGRESS:
        raise ValidationError({"detail": "Extra time can be given only while the candidate's exam is in progress."})
    if not isinstance(minutes, int) or not 1 <= minutes <= 60:
        raise ValidationError({"minutes": "Enter between 1 and 60 minutes."})
    now = now or timezone.now()
    delta = timedelta(minutes=minutes)
    index, _ = _active_section(session, now)
    plan = [dict(section) for section in (session.section_plan or [])]
    for i, section in enumerate(plan):
        if index is not None and i >= index:
            if i > index:
                section["starts_at"] = (datetime.fromisoformat(section["starts_at"]) + delta).isoformat()
            section["ends_at"] = (datetime.fromisoformat(section["ends_at"]) + delta).isoformat()
    session.section_plan = plan
    session.ends_at = session.ends_at + delta
    session.save(update_fields=["section_plan", "ends_at"])
    return session


def _window_bounds(exam, day):
    """Exam ke online_window_start/end ko aaj ke date ke saath jod kar datetime range deta hai."""
    if not (exam.online_window_start and exam.online_window_end):
        return None, None
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(day, exam.online_window_start), tz)
    end = timezone.make_aware(datetime.combine(day, exam.online_window_end), tz)
    return start, end


def exam_readiness(exam, now=None):
    """Exam-level checks behind ensure_eligible, for the admin monitor: which condition blocks the start."""
    now = timezone.localtime(now or timezone.now())
    window_set = bool(exam.online_window_start and exam.online_window_end)
    fmt = lambda t: t.strftime("%I:%M %p") if t else "not set"  # noqa: E731
    checks = [
        {"key": "window_set", "label": "Online exam time window is set", "ok": window_set,
         "detail": f"{fmt(exam.online_window_start)} – {fmt(exam.online_window_end)}" if window_set else "Set the online window start and end time in Exams & Fees."},
        {"key": "opened", "label": "Exam cell has opened the online exam", "ok": bool(exam.online_exam_open),
         "detail": "Open" if exam.online_exam_open else "Turn on “online exam open” in Exams & Fees."},
        {"key": "date", "label": "Today is the exam date", "ok": now.date() == exam.exam_date,
         "detail": f"Today is {now:%d %b %Y}; exam date is {exam.exam_date:%d %b %Y}." if exam.exam_date else "Exam date is not set."},
    ]
    in_window = False
    if window_set and exam.exam_date:
        start, end = _window_bounds(exam, exam.exam_date)
        in_window = start <= now <= end
        if now < start:
            detail = f"Opens at {timezone.localtime(start):%d %b %Y, %I:%M %p}."
        elif now > end:
            detail = f"Closed at {timezone.localtime(end):%d %b %Y, %I:%M %p}."
        else:
            detail = f"Open until {timezone.localtime(end):%I:%M %p}."
    else:
        detail = "Needs the exam date and window."
    checks.append({"key": "in_window", "label": "Current time is inside the window", "ok": in_window,
                   "detail": f"Now {now:%d %b %Y, %I:%M %p}. {detail}"})
    # Before the exam day the date/time checks are simply "not yet" — not a fault to fix.
    upcoming = bool(window_set and exam.exam_date and now < start)
    over = bool(window_set and exam.exam_date and now > end)
    for c in checks:
        c["waiting"] = upcoming and not c["ok"] and c["key"] in ("date", "in_window")
    can_start = all(c["ok"] for c in checks)
    setup_ok = all(c["ok"] for c in checks if c["key"] in ("window_set", "opened"))
    stage = "ready" if can_start else "over" if over else "upcoming" if upcoming and setup_ok else "blocked"
    return {"exam_id": str(exam.pk), "code": exam.code, "title": exam.title, "server_time": now.isoformat(),
            "can_start": can_start, "stage": stage, "starts_at": timezone.localtime(start).isoformat() if window_set and exam.exam_date else None,
            "checks": checks}


def ensure_eligible(reg):
    """Raises ValidationError/PermissionDenied if this registration can't take the online exam right now."""
    exam = reg.exam
    if reg.exam_mode != "online":
        raise ValidationError({"detail": "This registration is for the offline exam, not the online exam."})
    if not reg.is_paid:
        raise ValidationError({"detail": "Fee is not paid yet."})
    if not (exam.online_window_start and exam.online_window_end):
        raise ValidationError({"detail": "Online exam is not enabled for this exam."})
    if not exam.online_exam_open:
        raise ValidationError({"detail": "The exam cell has not opened the online exam yet. You can sign in, but the exam starts only after the exam cell opens it."})
    now = timezone.localtime()
    if now.date() != exam.exam_date:
        raise ValidationError({"detail": "The online exam is only available on the exam date."})
    start, end = _window_bounds(exam, exam.exam_date)
    if not (start <= now <= end):
        raise ValidationError({"detail": f"The online exam window is {exam.online_window_start.strftime('%I:%M %p')} – {exam.online_window_end.strftime('%I:%M %p')}."})


@transaction.atomic
def record_system_check(reg):
    ensure_eligible(reg)
    session, _ = StreExamSession.objects.select_for_update().get_or_create(registration=reg)
    if session.status != StreExamSession.Status.NOT_STARTED:
        raise ValidationError({"detail": "This exam has already started."})
    session.system_check_passed_at = timezone.now()
    session.last_seen_at = timezone.now()
    session.save(update_fields=["system_check_passed_at", "last_seen_at", "updated_at"])
    return session


@transaction.atomic
def record_exam_ping(reg):
    if reg.exam_mode != "online" or reg.status == reg.Status.CANCELLED:
        raise ValidationError({"detail": "This registration is not active for an online exam."})
    StreRegistration.objects.select_for_update().only("pk").get(pk=reg.pk)
    session, _ = StreExamSession.objects.select_for_update().get_or_create(registration=reg)
    if session.status not in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
        session.last_seen_at = timezone.now()
        session.save(update_fields=["last_seen_at", "updated_at"])
    return session


@transaction.atomic
def report_exam_issue(reg, note):
    if reg.exam_mode != "online" or reg.status == reg.Status.CANCELLED:
        raise ValidationError({"detail": "This registration is not active for an online exam."})
    if not note or len(note.strip()) < 3:
        raise ValidationError({"detail": "Describe the problem in at least 3 characters."})
    StreRegistration.objects.select_for_update().only("pk").get(pk=reg.pk)
    session, _ = StreExamSession.objects.select_for_update().get_or_create(registration=reg)
    if session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
        raise ValidationError({"detail": "The exam has already been submitted."})
    session.issue_note = note.strip()[:500]
    session.issue_reported_at = timezone.now()
    session.issue_resolved_at = None
    session.last_seen_at = timezone.now()
    session.save(update_fields=["issue_note", "issue_reported_at", "issue_resolved_at", "last_seen_at", "updated_at"])
    return session


MAX_WARNINGS = 5
WARNING_KINDS = {
    "no_face": "Your face was not visible to the camera.",
    "multiple_faces": "More than one face was seen on the camera.",
    "tab_switch": "You left the exam window.",
    "fullscreen_exit": "You left full screen.",
    "camera_off": "The camera stopped sending video.",
}
# One real event can fire several browser signals (blur + hidden); count it once.
WARNING_DEDUPE = timedelta(seconds=4)


def record_warning(reg, kind):
    """Counts one suspicious-activity warning. After MAX_WARNINGS warnings the next one
    submits the exam automatically. Returns (session, counted)."""
    if kind not in WARNING_KINDS:
        raise ValidationError({"detail": "Unknown warning."})
    with transaction.atomic():
        StreRegistration.objects.select_for_update().only("pk").get(pk=reg.pk)
        session = StreExamSession.objects.select_for_update().filter(registration=reg).first()
        if session is None or session.status != StreExamSession.Status.IN_PROGRESS:
            raise ValidationError({"detail": "The exam is not in progress."})
        now = timezone.now()
        if session.ends_at and session.ends_at <= now:
            return session, False
        last = (session.warnings or [])[-1:] or None
        if last and now - datetime.fromisoformat(last[0]["at"]) < WARNING_DEDUPE:
            return session, False
        session.warnings = [*(session.warnings or []), {"kind": kind, "at": now.isoformat()}]
        session.warning_count = len(session.warnings)
        session.last_seen_at = now
        fields = ["warnings", "warning_count", "last_seen_at", "updated_at"]
        over = session.warning_count > MAX_WARNINGS
        if over:
            session.auto_submit_reason = f"More than {MAX_WARNINGS} suspicious-activity warnings"
            fields.append("auto_submit_reason")
        session.save(update_fields=fields)
    if over:
        session = grade_and_submit(session, auto=True)
    return session, True


def start_session(reg):
    """Idempotent: returns the existing session if already started, else creates + starts one."""
    ensure_eligible(reg)
    with transaction.atomic():
        session, created = StreExamSession.objects.select_for_update().get_or_create(registration=reg)
        if session.status != StreExamSession.Status.NOT_STARTED:
            return session
        checked = session.system_check_passed_at
        if checked is None or not timedelta(0) <= timezone.now() - checked <= timedelta(minutes=10):
            raise ValidationError({"detail": "Please complete the system check first."})
        from django.db.models import Q
        band = class_band_for_level(reg.class_level)
        questions = list(reg.exam.questions.filter(is_active=True).filter(
            Q(subject="") | Q(subject__iexact=reg.subject.strip())
        ).filter(Q(class_band="all") | Q(class_band=band)).prefetch_related("options"))
        if not questions:
            raise ValidationError({"detail": "This exam has no questions yet. Contact the exam admin."})
        sections = {}
        for question in questions:
            sections.setdefault((question.subject.strip().casefold(), question.section.strip().casefold()), []).append(question)
        order = []
        for section_questions in sections.values():
            random.shuffle(section_questions)
            order.extend(str(q.id) for q in section_questions)
        now = timezone.now()
        section_plan = []
        configured_limits = reg.exam.section_time_limits or {}
        if configured_limits:
            cleaned_limits = {str(label).strip(): int(minutes) for label, minutes in configured_limits.items()}
            cursor = now
            for (subject_key, section_key), section_questions in sections.items():
                label = section_questions[0].section.strip() or "General"
                minutes = cleaned_limits.get(label)
                if minutes is None or minutes < 1:
                    raise ValidationError({"detail": f"The exam admin has not set a valid time for section {label}. Please contact the exam cell."})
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
            if cursor > now + timedelta(minutes=reg.exam.online_duration_minutes):
                raise ValidationError({"detail": "Section time limits exceed the total exam duration. Please contact the exam cell."})
        session.question_order = order
        session.section_plan = section_plan
        session.started_at = now
        session.ends_at = (cursor if section_plan else now + timedelta(minutes=reg.exam.online_duration_minutes))
        session.status = StreExamSession.Status.IN_PROGRESS
        session.last_seen_at = now
        session.save(update_fields=["question_order", "section_plan", "started_at", "ends_at", "status", "last_seen_at", "updated_at"])
        StreExamAttendance.objects.update_or_create(
            registration=reg,
            defaults={"status": StreExamAttendance.Status.PRESENT, "source": StreExamAttendance.Source.ONLINE,
                      "marked_at": now, "note": "Online exam started"},
        )
        answers = []
        for q in questions:
            option_ids = [str(o.id) for o in q.options.all()]
            random.shuffle(option_ids)
            answers.append(StreExamAnswer(session=session, question=q, option_order=option_ids))
        StreExamAnswer.objects.bulk_create(answers, ignore_conflicts=True)
    return session


def _question_payload(session):
    answers_by_question = {str(a.question_id): a for a in session.answers.select_related("selected_option")}
    questions_by_id = {str(q.id): q for q in StreQuestion.objects.filter(id__in=session.question_order).prefetch_related("options")}
    out = []
    for qid in session.question_order:
        q = questions_by_id.get(str(qid))
        if q is None:
            continue
        answer = answers_by_question.get(str(q.id))
        options_by_id = {str(o.id): o for o in q.options.all()}
        option_order = answer.option_order if answer and answer.option_order else [str(o.id) for o in q.options.all()]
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


def answer_sheet(questions):
    """Admin view of one attempt: every question in the candidate's order, and which option
    (as the candidate saw it: A, B, C...) was picked. Built from the same payload as the exam."""
    rows = []
    for number, q in enumerate(questions, start=1):
        picked = q["selected_option_id"]
        letter, text = "", ""
        for index, opt in enumerate(q["options"]):
            if picked is not None and str(opt["id"]) == str(picked):
                letter, text = chr(65 + index), opt["text"]
        rows.append({"number": number, "id": str(q["id"]), "subject": q["subject"], "section": q["section"],
                     "text": q["text"], "answered": picked is not None, "selected_letter": letter, "selected_text": text})
    return rows


def exam_pattern(reg):
    """What this candidate's paper will contain, shown before the exam starts: the same
    question filter start_session uses (active, subject and class band), summed per section."""
    from django.db.models import Q
    band = class_band_for_level(reg.class_level)
    questions = reg.exam.questions.filter(is_active=True).filter(
        Q(subject="") | Q(subject__iexact=(reg.subject or "").strip())
    ).filter(Q(class_band="all") | Q(class_band=band))
    limits = {str(k).strip(): int(v) for k, v in (reg.exam.section_time_limits or {}).items()}
    sections = {}
    for q in questions.only("subject", "section", "marks"):
        label = q.section.strip() or "General"
        key = (q.subject.strip().casefold(), label.casefold())
        row = sections.setdefault(key, {"label": label, "questions": 0, "marks": Decimal("0"), "minutes": limits.get(label)})
        row["questions"] += 1
        row["marks"] += Decimal(q.marks)
    rows = list(sections.values())
    minutes = [r["minutes"] for r in rows]
    return {
        "question_count": sum(r["questions"] for r in rows),
        "total_marks": sum((r["marks"] for r in rows), Decimal("0")),
        "negative_marking": reg.exam.negative_marking,
        "duration_minutes": sum(minutes) if rows and all(m for m in minutes) else None,
        "sections": [{**r, "marks": format(r["marks"].normalize(), "f")} for r in rows],
    }


def session_state(session):
    now = timezone.now()
    remaining = None
    if session.status == StreExamSession.Status.IN_PROGRESS and session.ends_at:
        remaining = max(0, int((session.ends_at - now).total_seconds()))
    section_index, active_section = _active_section(session, now)
    section_remaining = None
    if session.status == StreExamSession.Status.IN_PROGRESS and active_section:
        section_remaining = max(0, int((datetime.fromisoformat(active_section["ends_at"]) - now).total_seconds()))
    summary = _answer_summary(session) if session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED) else None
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
        "section_time_limits": session.registration.exam.section_time_limits or {},
        "questions": _question_payload(session) if session.started_at else [],
        "score": session.score,
        "total_marks": session.registration.exam.total_marks,
        "negative_marking": session.registration.exam.negative_marking,
        "warning_count": session.warning_count,
        "max_warnings": MAX_WARNINGS,
        "auto_submit_reason": session.auto_submit_reason,
        **(summary or {}),
    }


def _answer_summary(session):
    answers = list(session.answers.select_related("selected_option").all())
    correct = sum(1 for a in answers if a.selected_option_id and a.selected_option and a.selected_option.is_correct)
    wrong = sum(1 for a in answers if a.selected_option_id and (not a.selected_option or not a.selected_option.is_correct))
    attempted = correct + wrong
    return {"correct_answers": correct, "wrong_answers": wrong,
            "unanswered_answers": max(0, len(answers) - attempted),
            "accuracy": round(correct * 100 / attempted, 2) if attempted else 0.0}


@transaction.atomic
def save_answer(session, question_id, selected_option_id):
    session = StreExamSession.objects.select_for_update().get(pk=session.pk)
    if session.status != StreExamSession.Status.IN_PROGRESS:
        raise ValidationError({"detail": "This exam session is not in progress."})
    if session.ends_at and timezone.now() > session.ends_at:
        raise ValidationError({"detail": "Time is over for this exam. It will be submitted automatically."})
    _, active_section = _active_section(session)
    if active_section and str(question_id) not in active_section["question_ids"]:
        raise ValidationError({"detail": "This section's time is over. Your exam has moved to the next section; refresh the exam to continue."})
    try:
        answer = session.answers.get(question_id=question_id)
    except StreExamAnswer.DoesNotExist:
        raise ValidationError({"detail": "This question does not belong to this exam session."})
    if selected_option_id:
        valid_ids = {str(o.id) for o in answer.question.options.all()}
        if str(selected_option_id) not in valid_ids:
            raise ValidationError({"detail": "Invalid option for this question."})
    answer.selected_option_id = selected_option_id or None
    answer.save(update_fields=["selected_option", "answered_at"])
    session.last_seen_at = timezone.now()
    session.save(update_fields=["last_seen_at", "updated_at"])
    return answer


@transaction.atomic
def advance_section(session):
    session = StreExamSession.objects.select_for_update().get(pk=session.pk)
    if session.status != StreExamSession.Status.IN_PROGRESS:
        raise ValidationError({"detail": "This exam session is not in progress."})
    plan = list(session.section_plan or [])
    index, active = _active_section(session)
    if not active or index is None or index >= len(plan) - 1:
        raise ValidationError({"detail": "There is no next timed section."})
    now = timezone.now()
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
        session.save(update_fields=["section_plan", "ends_at", "last_seen_at", "updated_at"])
    return session


def _tally(session, exam):
    """(score, correct, wrong, unanswered) from the saved answers and the current answer key."""
    score = Decimal("0")
    correct = wrong = unanswered = 0
    for answer in session.answers.select_related("selected_option", "question").all():
        if not answer.selected_option_id:
            unanswered += 1
            continue  # unanswered: no credit, no penalty
        if answer.selected_option.is_correct:
            correct += 1
            score += answer.question.marks
        else:
            wrong += 1
            score -= exam.negative_marking
    return max(score, Decimal("0")), correct, wrong, unanswered  # never a negative total


def _store_result(session, score, correct, wrong, unanswered):
    StreResult.objects.update_or_create(
        registration=session.registration, exam=session.registration.exam,
        defaults={"marks": score, "is_absent": False,
                  "correct_answers": correct, "wrong_answers": wrong,
                  "unanswered_answers": unanswered,
                  "accuracy": Decimal(str(round(correct * 100 / (correct + wrong), 2))) if correct + wrong else Decimal("0")},
    )


def regrade_exam(exam):
    """Re-score every submitted online attempt with the current answer key (after an answer-key
    objection is accepted and a question's correct option is changed). Returns attempts re-scored."""
    done = (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED)
    count = 0
    with transaction.atomic():
        for session in StreExamSession.objects.select_for_update().filter(registration__exam=exam, status__in=done).select_related("registration"):
            score, correct, wrong, unanswered = _tally(session, exam)
            session.score = score
            session.save(update_fields=["score", "updated_at"])
            _store_result(session, score, correct, wrong, unanswered)
            count += 1
    return count


def result_review(reg, objected=()):
    """Answer key for one candidate's submitted online attempt, or None (offline / not taken)."""
    from .models import StreQuestionOption
    from .result_review import build_review

    done = (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED)
    session = StreExamSession.objects.filter(registration=reg, status__in=done).first()
    if session is None:
        return None
    questions = _question_payload(session)
    ids = [q["id"] for q in questions]
    correct = StreQuestionOption.objects.filter(question_id__in=ids, is_correct=True).values_list("id", flat=True)
    return build_review(questions, correct, reg.exam.negative_marking, objected)


def grade_and_submit(session, auto=False):
    """Grades every answered MCQ, stores the score, syncs it into StreResult, and
    marks the session submitted/auto_submitted. Idempotent — calling twice on an
    already-submitted session is a no-op and just returns it unchanged."""
    with transaction.atomic():
        session = StreExamSession.objects.select_for_update().get(pk=session.pk)
        if session.status == StreExamSession.Status.NOT_STARTED:
            raise ValidationError({"detail": "Exam has not been started yet."})
        if session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
            return session
        exam = session.registration.exam
        score, correct, wrong, unanswered = _tally(session, exam)
        session.score = score
        session.submitted_at = timezone.now()
        session.status = StreExamSession.Status.AUTO_SUBMITTED if auto else StreExamSession.Status.SUBMITTED
        session.last_seen_at = session.submitted_at
        session.save(update_fields=["score", "submitted_at", "status", "last_seen_at", "updated_at"])
        _store_result(session, score, correct, wrong, unanswered)
    # No feedback email: the feedback form is shown on screen right after submitting.
    return session


def auto_submit_expired():
    """Sweep: close out any in-progress session whose time is already up. Returns count closed."""
    expired = StreExamSession.objects.filter(status=StreExamSession.Status.IN_PROGRESS, ends_at__lt=timezone.now())
    count = 0
    for session in expired.iterator(chunk_size=100):
        try:
            grade_and_submit(session, auto=True)
            count += 1
        except Exception:
            # Leave a failed session eligible for the next sweep, while grading
            # the other expired sessions in this batch.
            logging.getLogger(__name__).exception("Failed to auto-submit session %s", session.pk)
    return count

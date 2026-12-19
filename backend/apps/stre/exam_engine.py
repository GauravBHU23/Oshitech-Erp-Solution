"""STRE online exam-taking: session start, state, answer auto-save, submit/grade.

Server-side time is the only authority for the exam deadline (`ends_at` is computed
once at start and stored — never recomputed from a client-sent elapsed time). Question
and option order are shuffled once at start and frozen in `question_order`/
`StreExamAnswer.option_order` so a reconnecting candidate sees the exact same order.
"""
import random
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import StreExamAnswer, StreExamSession, StreQuestion, StreResult


def _window_bounds(exam, day):
    """Exam ke online_window_start/end ko aaj ke date ke saath jod kar datetime range deta hai."""
    if not (exam.online_window_start and exam.online_window_end):
        return None, None
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(day, exam.online_window_start), tz)
    end = timezone.make_aware(datetime.combine(day, exam.online_window_end), tz)
    return start, end


def ensure_eligible(reg):
    """Raises ValidationError/PermissionDenied if this registration can't take the online exam right now."""
    exam = reg.exam
    if reg.exam_mode != "online":
        raise ValidationError({"detail": "This registration is for the offline exam, not the online exam."})
    if not reg.is_paid:
        raise ValidationError({"detail": "Fee is not paid yet."})
    if not (exam.online_window_start and exam.online_window_end):
        raise ValidationError({"detail": "Online exam is not enabled for this exam."})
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
    session.save(update_fields=["system_check_passed_at", "updated_at"])
    return session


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
        questions = list(reg.exam.questions.filter(is_active=True).prefetch_related("options"))
        if not questions:
            raise ValidationError({"detail": "This exam has no questions yet. Contact the exam admin."})
        order = [str(q.id) for q in questions]
        random.shuffle(order)
        now = timezone.now()
        session.question_order = order
        session.started_at = now
        session.ends_at = now + timedelta(minutes=reg.exam.online_duration_minutes)
        session.status = StreExamSession.Status.IN_PROGRESS
        session.save(update_fields=["question_order", "started_at", "ends_at", "status", "updated_at"])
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
            "text": q.text,
            "marks": q.marks,
            "options": [{"id": options_by_id[oid].id, "text": options_by_id[oid].text} for oid in option_order if oid in options_by_id],
            "selected_option_id": answer.selected_option_id if answer else None,
        })
    return out


def session_state(session):
    now = timezone.now()
    remaining = None
    if session.status == StreExamSession.Status.IN_PROGRESS and session.ends_at:
        remaining = max(0, int((session.ends_at - now).total_seconds()))
    return {
        "status": session.status,
        "started_at": session.started_at,
        "ends_at": session.ends_at,
        "remaining_seconds": remaining,
        "questions": _question_payload(session) if session.started_at else [],
        "score": session.score,
        "negative_marking": session.registration.exam.negative_marking,
    }


def save_answer(session, question_id, selected_option_id):
    if session.status != StreExamSession.Status.IN_PROGRESS:
        raise ValidationError({"detail": "This exam session is not in progress."})
    if session.ends_at and timezone.now() > session.ends_at:
        raise ValidationError({"detail": "Time is over for this exam. It will be submitted automatically."})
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
    return answer


def grade_and_submit(session, auto=False):
    """Grades every answered MCQ, stores the score, syncs it into StreResult, and
    marks the session submitted/auto_submitted. Idempotent — calling twice on an
    already-submitted session is a no-op and just returns it unchanged."""
    if session.status == StreExamSession.Status.NOT_STARTED:
        raise ValidationError({"detail": "Exam has not been started yet."})
    if session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
        return session
    with transaction.atomic():
        answers = session.answers.select_related("selected_option", "question").all()
        exam = session.registration.exam
        score = Decimal("0")
        for answer in answers:
            if not answer.selected_option_id:
                continue  # unanswered: no credit, no penalty
            if answer.selected_option.is_correct:
                score += answer.question.marks
            else:
                score -= exam.negative_marking
        score = max(score, Decimal("0"))  # never a negative total
        session.score = score
        session.submitted_at = timezone.now()
        session.status = StreExamSession.Status.AUTO_SUBMITTED if auto else StreExamSession.Status.SUBMITTED
        session.save(update_fields=["score", "submitted_at", "status", "updated_at"])
        StreResult.objects.update_or_create(
            registration=session.registration, exam=session.registration.exam,
            defaults={"marks": score, "is_absent": False},
        )
    from . import emails  # lazy: avoids import cycle, matches emails.py's own lazy StreResult import

    emails.send_feedback_request(session.registration)
    return session


def auto_submit_expired():
    """Sweep: close out any in-progress session whose time is already up. Returns count closed."""
    expired = StreExamSession.objects.filter(status=StreExamSession.Status.IN_PROGRESS, ends_at__lt=timezone.now())
    count = 0
    for session in expired:
        grade_and_submit(session, auto=True)
        count += 1
    return count

"""Port of backend/apps/stre/views.py's ExamSessionStartView/ExamSessionStateView/
ExamAnswerSaveView/ExamSubmitView — candidate-facing (token-authenticated, like the
rest of public_router.py; STRE has no login, candidates authenticate via their
registration's access_token)."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db_session
from app.core.errors import ApiError
from app.core.security.rate_limit import shared_ip_rate_limit, shared_school_limit
from app.stre import exam_engine
from app.stre.files import delete_registration_file, save_registration_file, validate_snapshot
from app.stre.models import StreExam, StreExamSession, StreFeedback, StreProctorSnapshot, StreRegistration
from app.stre.schemas import StreExamAnswerIn, StreExamCandidateOut, StreExamStateOut, StreExamTokenIn, StreFeedbackIn, StreFeedbackStatusOut

router = APIRouter(prefix="/exam", tags=["stre-exam"])


async def _by_token(db: AsyncSession, token: str) -> StreRegistration:
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.access_token == str(token)))).scalar_one_or_none()
    if reg is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "This link is no longer valid. Contact the STRE exam cell if you think this is a mistake.")
    return reg


async def _exam_for(db: AsyncSession, reg: StreRegistration) -> StreExam:
    return (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()


async def _session_for(db: AsyncSession, reg: StreRegistration) -> StreExamSession:
    session = (await db.execute(select(StreExamSession).where(StreExamSession.registration_id == reg.id))).scalar_one_or_none()
    if session is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Exam has not been started yet.")
    return session


@router.post("/system-check/", response_model=StreExamStateOut, dependencies=[Depends(shared_school_limit("stre_exam", "token", 60, 6000))])
async def system_check(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    exam = await _exam_for(db, reg)
    session = await exam_engine.record_system_check(db, reg, exam)
    await db.commit()
    return await exam_engine.session_state(db, session, exam)


@router.post("/ping/", dependencies=[Depends(shared_school_limit("stre_exam", "token", 60, 6000))])
async def exam_ping(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    session = await exam_engine.record_exam_ping(db, reg)
    await db.commit()
    return {"status": session.status, "last_seen_at": session.last_seen_at}


@router.post("/report-issue/", dependencies=[Depends(shared_school_limit("stre_exam", "token", 10, 6000))])
async def report_exam_issue(body: dict, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, str(body.get("token", "")))
    session = await exam_engine.report_exam_issue(db, reg, str(body.get("note", "")))
    await db.commit()
    return {"detail": "Your issue was sent to the exam cell.", "reported_at": session.issue_reported_at}


@router.post("/warning/", dependencies=[Depends(shared_school_limit("stre_exam", "token", 60, 6000))])
async def exam_warning(body: dict, db: AsyncSession = Depends(get_db_session)):
    """Port of Django ExamWarningView: the server keeps the suspicious-activity count."""
    reg = await _by_token(db, str(body.get("token", "")))
    exam = await _exam_for(db, reg)
    kind = str(body.get("kind", ""))
    session, counted = await exam_engine.record_warning(db, reg, kind)
    await db.commit()
    state = StreExamStateOut.model_validate(await exam_engine.session_state(db, session, exam)).model_dump(mode="json")
    return {**state, "counted": counted, "message": exam_engine.WARNING_KINDS[kind]}


# Keep 120 uploads per candidate/hour separate from saves and submissions on shared school IPs.
@router.post("/snapshot/", dependencies=[Depends(shared_ip_rate_limit(scope="stre:snapshot", limit=75000, window_seconds=3600))])
async def upload_snapshot(token: str = Form(...), image: UploadFile = File(...), db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, token)
    if not reg.is_paid or reg.exam_mode != "online":
        raise ApiError(404, "Not found.")
    content = await validate_snapshot(image)
    now = datetime.now(timezone.utc)
    session = (await db.execute(select(StreExamSession).where(
        StreExamSession.registration_id == reg.id,
        StreExamSession.status == StreExamSession.Status.IN_PROGRESS,
        StreExamSession.ends_at > now,
    ).with_for_update())).scalar_one_or_none()
    if session is None:
        raise ApiError(404, "Not found.")
    recent = (await db.execute(select(StreProctorSnapshot.id).where(
        StreProctorSnapshot.session_id == session.id,
        StreProctorSnapshot.captured_at > now - timedelta(seconds=20),
    ).limit(1))).scalar_one_or_none()
    if recent:
        raise ApiError(429, "Snapshot already received.")
    name = save_registration_file(reg.exam_id, "proctor-snapshot", content)
    try:
        db.add(StreProctorSnapshot(session_id=session.id, image=name))
        await db.commit()
    except Exception:
        delete_registration_file(name)
        raise
    return {"detail": "ok"}


@router.post("/candidate/", response_model=StreExamCandidateOut, dependencies=[Depends(shared_school_limit("stre_exam", "token", 60, 6000))])
async def candidate_profile(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    """Candidate data-confirmation step: name, roll no., photo/signature, resolved from
    the same access_token as the exam itself — no session needs to exist yet. Reuses the
    existing token+kind file route (public_router.candidate_file) for photo/signature bytes."""
    reg = await _by_token(db, body.token)
    exam = await _exam_for(db, reg)
    not_ready_reason = None
    try:
        exam_engine.ensure_eligible(reg, exam)
    except ApiError as exc:
        detail = exc.errors
        not_ready_reason = str(detail.get("detail", detail) if isinstance(detail, dict) else detail)
    return StreExamCandidateOut(
        full_name=reg.full_name, roll_no=reg.roll_no or "", registration_no=reg.registration_no,
        exam_title=exam.title,
        photo_url=f"/api/v1/stre/files/{reg.access_token}/photo/" if reg.photo else None,
        signature_url=f"/api/v1/stre/files/{reg.access_token}/signature/" if reg.signature else None,
        not_ready_reason=not_ready_reason,
        pattern=await exam_engine.exam_pattern(db, reg, exam),
    )


@router.post("/start/", response_model=StreExamStateOut, dependencies=[Depends(shared_school_limit("stre_exam", "token", 60, 6000))])
async def start_exam(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    exam = await _exam_for(db, reg)
    session = await exam_engine.start_session(db, reg, exam)
    await db.commit()
    return await exam_engine.session_state(db, session, exam)


@router.post("/state/", response_model=StreExamStateOut, dependencies=[Depends(shared_school_limit("stre_exam", "token", 60, 6000))])
async def exam_state(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    exam = await _exam_for(db, reg)
    session = await _session_for(db, reg)
    return await exam_engine.session_state(db, session, exam)


@router.post("/answer/", response_model=StreExamStateOut, dependencies=[Depends(shared_school_limit("stre_exam", "token", 60, 6000))])
async def save_answer(body: StreExamAnswerIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    exam = await _exam_for(db, reg)
    session = await _session_for(db, reg)
    await exam_engine.save_answer(db, session, body.question_id, body.selected_option_id)
    await db.commit()
    return await exam_engine.session_state(db, session, exam)


@router.post("/advance-section/", response_model=StreExamStateOut, dependencies=[Depends(shared_school_limit("stre_exam", "token", 60, 6000))])
async def advance_section(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    exam = await _exam_for(db, reg)
    session = await _session_for(db, reg)
    session = await exam_engine.advance_section(db, session)
    await db.commit()
    return await exam_engine.session_state(db, session, exam)


@router.post("/submit/", response_model=StreExamStateOut, dependencies=[Depends(shared_school_limit("stre_submit", "token", 10, 1000))])
async def submit_exam(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    exam = await _exam_for(db, reg)
    session = await _session_for(db, reg)
    # Port of Django ExamSubmitView: no early submit; the page calls this when time is over.
    if (session.status == StreExamSession.Status.IN_PROGRESS and session.ends_at
            and datetime.now(timezone.utc) + timedelta(seconds=3) < session.ends_at):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The exam submits automatically when the time is over. You cannot submit it early.")
    session = await exam_engine.grade_and_submit(db, session, reg, auto=False)
    await db.commit()
    return await exam_engine.session_state(db, session, exam)


@router.get("/feedback/", response_model=StreFeedbackStatusOut, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def feedback_status(token: str, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, token)
    existing = (await db.execute(select(StreFeedback).where(StreFeedback.registration_id == reg.id))).scalar_one_or_none()
    return StreFeedbackStatusOut(already_submitted=existing is not None)


@router.post("/feedback/", status_code=status.HTTP_201_CREATED, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def submit_feedback(body: StreFeedbackIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    session = await _session_for(db, reg)
    if session.status not in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Feedback can only be given after the exam is submitted.")
    if (await db.execute(select(StreFeedback).where(StreFeedback.registration_id == reg.id))).scalar_one_or_none() is not None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "You have already submitted feedback.")
    import uuid

    db.add(StreFeedback(id=uuid.uuid4(), registration_id=reg.id, rating=body.rating, design_rating=body.design_rating, comments=body.comments))
    await db.commit()
    return {"detail": "Thank you for your feedback!"}

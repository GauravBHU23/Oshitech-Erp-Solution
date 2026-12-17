"""Port of backend/apps/stre/views.py's ExamSessionStartView/ExamSessionStateView/
ExamAnswerSaveView/ExamSubmitView — candidate-facing (token-authenticated, like the
rest of public_router.py; STRE has no login, candidates authenticate via their
registration's access_token)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db_session
from app.core.errors import ApiError
from app.core.security.rate_limit import shared_ip_rate_limit
from app.stre import exam_engine
from app.stre.models import StreExam, StreExamSession, StreRegistration
from app.stre.schemas import StreExamAnswerIn, StreExamStateOut, StreExamTokenIn

router = APIRouter(prefix="/exam", tags=["stre-exam"])


async def _by_token(db: AsyncSession, token: str) -> StreRegistration:
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.access_token == str(token)))).scalar_one_or_none()
    if reg is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return reg


async def _exam_for(db: AsyncSession, reg: StreRegistration) -> StreExam:
    return (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()


async def _session_for(db: AsyncSession, reg: StreRegistration) -> StreExamSession:
    session = (await db.execute(select(StreExamSession).where(StreExamSession.registration_id == reg.id))).scalar_one_or_none()
    if session is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Exam has not been started yet.")
    return session


@router.post("/start/", response_model=StreExamStateOut, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def start_exam(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    exam = await _exam_for(db, reg)
    session = await exam_engine.start_session(db, reg, exam)
    await db.commit()
    return await exam_engine.session_state(db, session)


@router.post("/state/", response_model=StreExamStateOut, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def exam_state(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    session = await _session_for(db, reg)
    return await exam_engine.session_state(db, session)


@router.post("/answer/", response_model=StreExamStateOut, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def save_answer(body: StreExamAnswerIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    session = await _session_for(db, reg)
    await exam_engine.save_answer(db, session, body.question_id, body.selected_option_id)
    await db.commit()
    return await exam_engine.session_state(db, session)


@router.post("/submit/", response_model=StreExamStateOut, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def submit_exam(body: StreExamTokenIn, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.token)
    session = await _session_for(db, reg)
    session = await exam_engine.grade_and_submit(db, session, reg, auto=False)
    await db.commit()
    return await exam_engine.session_state(db, session)

"""Port of backend/apps/stre/results.py's view classes: ResultListView,
ResultSaveView, ResultUploadView, ResultTemplateView, ResultPublishView,
ResultExportView (admin, under /admin/results/) and PublicResultView,
CertificateVerifyView (candidate-facing, AllowAny)."""
import csv
import io
import re
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Request, UploadFile, status
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_action
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.emails import deliver
from app.core.errors import ApiError
from app.core.security.rate_limit import shared_ip_rate_limit
from app.stre import exam_engine
from app.stre.admin_router import _get_exam_or_404, _require_admin
from app.stre.models import StreEmailLog, StreExam, StreRegistration, StreResult, class_level_label
from app.stre.public_router import _check_captcha_and_turnstile, _pydantic_errors_to_dict
from app.stre.results import apply_rows, candidates, normalize_header, recompute_ranks, result_payload
from app.stre.schemas import (
    StreCertificateVerifyOut,
    StrePublicResultOut,
    StreResultExamOut,
    StreResultListOut,
    StreResultRow,
    StreResultSaveIn,
    StreResultSummaryOut,
)

router = APIRouter(tags=["stre-results"])


async def _exam_from_query(db: AsyncSession, exam_id: str | uuid.UUID | None) -> StreExam:
    if not exam_id:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam": ["Select an exam."]})
    try:
        exam_uuid = uuid.UUID(str(exam_id))
    except ValueError:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam": ["Select an exam."]}) from None
    return await _get_exam_or_404(db, exam_uuid)


async def _candidate_count(db: AsyncSession, exam: StreExam, reg: StreRegistration) -> int:
    """Candidates with marks in the same class band: ranks are counted within the band."""
    from app.stre.exam_engine import class_band_for_level

    band = class_band_for_level(reg.class_level)
    levels = (await db.execute(
        select(StreRegistration.class_level).join(StreResult, StreResult.registration_id == StreRegistration.id).where(
            StreResult.exam_id == exam.id, StreResult.is_absent.is_(False), StreResult.marks.is_not(None))
    )).scalars().all()
    return sum(1 for level in levels if class_band_for_level(level) == band)


# ---------------------------------------------------------------- admin


@router.get("/admin/results/", response_model=StreResultListOut)
async def result_list(exam: str, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    exam_row = await _exam_from_query(db, exam)
    regs = await candidates(db, exam_row)
    results = {r.registration_id: r for r in (await db.execute(select(StreResult).where(StreResult.exam_id == exam_row.id))).scalars().all()}

    rows = []
    for reg in regs:
        r = results.get(reg.id)
        rows.append(StreResultRow(
            registration=reg.id, roll_no=reg.roll_no, full_name=reg.full_name, class_level=reg.class_level,
            school_name=reg.school_name, subject=reg.subject,
            marks=None if not r or r.marks is None else float(r.marks), is_absent=bool(r and r.is_absent),
            rank=r.rank if r else None, percentile=None if not r or r.percentile is None else float(r.percentile),
            award=r.award(exam_row) if r else "",
        ))
    entered = sum(1 for x in rows if x.marks is not None or x.is_absent)
    return StreResultListOut(
        exam=StreResultExamOut(
            id=exam_row.id, title=exam_row.title, total_marks=exam_row.total_marks, merit_count=exam_row.merit_count,
            results_published=exam_row.results_published, results_published_at=exam_row.results_published_at,
        ),
        summary=StreResultSummaryOut(candidates=len(rows), entered=entered, pending=len(rows) - entered, absent=sum(1 for x in rows if x.is_absent)),
        rows=rows,
    )


@router.post("/admin/results/save/")
async def result_save(request: Request, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    body = await request.json()
    try:
        data = StreResultSaveIn(**body)
    except PydanticValidationError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, _pydantic_errors_to_dict(exc)) from None
    exam = await _get_exam_or_404(db, data.exam)
    rows = [row.model_dump() for row in data.rows]
    saved, errors = await apply_rows(db, exam, rows)
    if errors:
        return JSONResponse(status_code=400, content={"detail": f"{len(errors)} row(s) have problems. Nothing was saved.", "errors": errors})
    await log_action(db, request, "stre_results_saved", user_id=current.user.id, model_name="StreExam", object_id=exam.id, changes={"exam": exam.code, "rows": saved})
    return {"saved": saved, "detail": f"Marks saved for {saved} candidate(s)."}


@router.delete("/admin/results/{registration_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def result_delete(request: Request, registration_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    result = (await db.execute(select(StreResult).where(StreResult.registration_id == registration_id))).scalar_one_or_none()
    if result is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    reg = await db.get(StreRegistration, registration_id)
    exam = await db.get(StreExam, result.exam_id)
    await log_action(db, request, "stre_result_deleted", user_id=current.user.id, model_name="StreRegistration", object_id=registration_id,
                     changes={"exam": exam.code if exam else "", "registration_no": reg.registration_no if reg else ""})
    await db.delete(result)
    await db.flush()
    if exam is not None:
        await recompute_ranks(db, exam)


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
    raise ApiError(status.HTTP_400_BAD_REQUEST, {"file": ["Upload the Excel (.xlsx) or CSV marks file."]})


@router.post("/admin/results/upload/")
async def result_upload(
    request: Request, exam: str, file: UploadFile,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    exam_row = await _exam_from_query(db, exam)
    raw = await file.read()
    table = _read_table(file.filename or "", raw)

    header_idx = next((i for i, r in enumerate(table[:10]) if any(normalize_header(c) in ("rollno", "roll", "rollnumber") for c in r)), None)
    if header_idx is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"file": ["Header row with “Roll no” and “Marks” columns not found. Use the template."]})
    header = [normalize_header(c) for c in table[header_idx]]

    def col(*names: str) -> int | None:
        return next((i for i, h in enumerate(header) if any(h == n or h.startswith(n) for n in names)), None)

    roll_i, marks_i, absent_i = col("rollno", "roll", "rollnumber"), col("marks", "marksobtained", "score"), col("absent")
    if marks_i is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"file": ["“Marks” column not found."]})

    def get(r: list, i: int | None):
        return r[i] if i is not None and i < len(r) else ""

    rows = []
    for line, r in enumerate(table[header_idx + 1:], start=header_idx + 2):
        if not any(str(c or "").strip() for c in r):
            continue
        value = get(r, roll_i)
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        rows.append({"line": line, "roll_no": value, "marks": get(r, marks_i), "absent": get(r, absent_i)})

    saved, errors = await apply_rows(db, exam_row, rows)
    if errors:
        return JSONResponse(status_code=400, content={"detail": f"{len(errors)} row(s) have problems. Nothing was saved.", "errors": errors[:300]})
    await log_action(db, request, "stre_results_uploaded", user_id=current.user.id, model_name="StreExam", object_id=exam_row.id, changes={"exam": exam_row.code, "rows": saved, "file": file.filename})
    return {"saved": saved, "detail": f"Marks uploaded for {saved} candidate(s)."}


@router.get("/admin/results/template/")
async def result_template(exam: str, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    exam_row = await _exam_from_query(db, exam)
    existing = {r.registration_id: r for r in (await db.execute(select(StreResult).where(StreResult.exam_id == exam_row.id))).scalars().all()}
    wb = Workbook()
    ws = wb.active
    ws.title = "Marks"
    ws.append(["Roll no", "Name", "Class", "School", f"Marks (out of {exam_row.total_marks})", "Absent (write AB)"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4F46E5")
    for reg in await candidates(db, exam_row):
        r = existing.get(reg.id)
        ws.append([
            reg.roll_no, reg.full_name, class_level_label(reg.class_level), reg.school_name,
            None if not r or r.marks is None else float(r.marks), "AB" if r and r.is_absent else "",
        ])
    for letter, width in zip("ABCDEF", (14, 28, 8, 32, 20, 18)):
        ws.column_dimensions[letter].width = width
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return Response(
        content=buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{exam_row.code}-marks.xlsx"'},
    )


@router.post("/admin/results/publish/")
async def result_publish(request: Request, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Publish / unpublish. Publish par rank dobara + (chaho to) sabko result email."""
    _require_admin(current)
    body = await request.json()
    exam = await _exam_from_query(db, body.get("exam"))
    publish = str(body.get("publish", "true")).lower() in ("1", "true", "yes")
    if publish:
        from sqlalchemy import func

        from sqlalchemy import or_

        pool_ids = [r.id for r in await candidates(db, exam)]
        total = len(pool_ids)
        if total == 0:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": "Enter marks before publishing the result."})
        done = await db.scalar(select(func.count()).select_from(StreResult).where(
            StreResult.exam_id == exam.id, StreResult.registration_id.in_(pool_ids),
            or_(StreResult.is_absent.is_(True), StreResult.marks.is_not(None)))) or 0
        if done < total:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": f"Marks are missing for {total - done} of {total} candidates. Enter marks (or mark absent) for every candidate, then publish the result."})
        await recompute_ranks(db, exam)

    exam.results_published = publish
    exam.results_published_at = datetime.now(timezone.utc) if publish else None
    await db.flush()

    queued = 0
    if publish and str(body.get("email", "true")).lower() in ("1", "true", "yes"):
        batch = uuid.uuid4()
        all_results = (await db.execute(select(StreResult).where(StreResult.exam_id == exam.id))).scalars().all()
        regs = {reg.id: reg for reg in (await db.execute(select(StreRegistration).where(StreRegistration.id.in_([r.registration_id for r in all_results])))).scalars().all()} if all_results else {}
        results = [r for r in all_results if r.registration_id in regs]
        logs = [
            StreEmailLog(id=uuid.uuid4(), registration_id=r.registration_id, kind=StreEmailLog.Kind.RESULT, to_email=regs[r.registration_id].email, batch=batch, created_at=datetime.now(timezone.utc))
            for r in results
        ]
        db.add_all(logs)
        await db.flush()
        for entry, result in zip(logs, results):
            await deliver(db, regs[result.registration_id], exam, StreEmailLog.Kind.RESULT, result=result, log_entry=entry, batch=batch)
        queued = len(logs)

    await log_action(
        db, request, "stre_results_published" if publish else "stre_results_unpublished",
        user_id=current.user.id, model_name="StreExam", object_id=exam.id, changes={"exam": exam.code, "emails": queued},
    )
    await db.commit()
    if not publish:
        return {"detail": "Result hidden from candidates.", "results_published": False}
    return {
        "detail": f"Result published.{f' Result email is being sent to {queued} candidate(s).' if queued else ''}",
        "results_published": True, "emails": queued,
    }


@router.get("/admin/results/export/")
async def result_export(exam: str, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    exam_row = await _exam_from_query(db, exam)
    results = (await db.execute(select(StreResult).where(StreResult.exam_id == exam_row.id))).scalars().all()
    regs = {reg.id: reg for reg in (await db.execute(select(StreRegistration).where(StreRegistration.id.in_([r.registration_id for r in results])))).scalars().all()} if results else {}

    out = io.StringIO()
    out.write("﻿")
    writer = csv.writer(out)
    writer.writerow(["Rank", "Roll no", "Name", "Father's name", "Class", "School", "Subject", f"Marks / {exam_row.total_marks}", "Percentage", "Certificate", "Mobile", "Email"])
    ordered = sorted(results, key=lambda x: (x.rank is None, x.rank or 0, regs[x.registration_id].roll_no if x.registration_id in regs else ""))
    for r in ordered:
        reg = regs.get(r.registration_id)
        if reg is None:
            continue
        writer.writerow([
            r.rank or ("AB" if r.is_absent else "—"), reg.roll_no, reg.full_name, reg.father_name,
            class_level_label(reg.class_level), reg.school_name, reg.subject,
            "AB" if r.is_absent else (r.marks if r.marks is not None else ""), r.percentage(exam_row) or "", r.award(exam_row),
            reg.mobile, reg.email,
        ])
    return Response(
        content=out.getvalue(), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{exam_row.code}-merit-list.csv"'},
    )


# ---------------------------------------------------------------- public (candidate)


async def _published_result(db: AsyncSession, reg: StreRegistration, exam: StreExam) -> StreResult:
    if not exam.results_published:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": "Results have not been declared yet. You will get an email when they are out."})
    result = (await db.execute(select(StreResult).where(StreResult.registration_id == reg.id))).scalar_one_or_none()
    if result is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": "No result found for this roll number. Contact the exam cell if you appeared in the exam."})
    return result


@router.post("/result/", response_model=StrePublicResultOut, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def public_result(request: Request, db: AsyncSession = Depends(get_db_session)):
    """Roll no + date of birth + captcha se, ya POST body token se result."""
    body = await request.json()
    token = str(body.get("token", ""))
    if token:
        reg = (await db.execute(select(StreRegistration).where(StreRegistration.access_token == token))).scalar_one_or_none()
        if reg is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    else:
        await _check_captcha_and_turnstile(db, request, body.get("captcha_id"), body.get("captcha"), body.get("turnstile_token"))
        roll = str(body.get("roll_no", "")).strip().upper()
        try:
            dob = date.fromisoformat(str(body.get("date_of_birth", "")).strip())
        except ValueError:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"date_of_birth": ["Enter your date of birth."]})
        reg = (await db.execute(select(StreRegistration).where(StreRegistration.roll_no == roll, StreRegistration.date_of_birth == dob))).scalar_one_or_none()
        if reg is None:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "No candidate found with this roll number and date of birth.")

    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    result = await _published_result(db, reg, exam)
    count = await _candidate_count(db, exam, reg)
    payload = result_payload(result, reg, exam, count)
    payload["review"] = await exam_engine.result_review(db, reg, exam, await _objected(db, reg))
    return StrePublicResultOut(**payload)


async def _objected(db: AsyncSession, reg: StreRegistration) -> set[int]:
    from app.stre.models import StreSupportTicket
    from app.stre.result_review import objection_number

    subjects = (await db.execute(select(StreSupportTicket.subject).where(StreSupportTicket.registration_id == reg.id))).scalars().all()
    return {objection_number(t) for t in subjects} - {None}


@router.post("/result/objection/", status_code=201, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def result_objection(request: Request, db: AsyncSession = Depends(get_db_session)):
    """After results: the candidate disputes the answer key for one question (saved as a support ticket)."""
    from app.stre.models import StreSupportTicket
    from app.stre.public_router import _next_ticket_no
    from app.stre.result_review import OBJECTION_PREFIX

    body = await request.json()
    token = str(body.get("token", "")).strip()
    if token:
        reg = (await db.execute(select(StreRegistration).where(StreRegistration.access_token == token))).scalar_one_or_none()
        if reg is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    else:
        roll = str(body.get("roll_no", "")).strip().upper()
        try:
            dob = date.fromisoformat(str(body.get("date_of_birth", "")).strip())
        except ValueError:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"date_of_birth": ["Enter your date of birth."]})
        reg = (await db.execute(select(StreRegistration).where(StreRegistration.roll_no == roll, StreRegistration.date_of_birth == dob))).scalar_one_or_none()
        if reg is None:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "No candidate found with this roll number and date of birth.")
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    await _published_result(db, reg, exam)
    try:
        number = int(body.get("question_number"))
    except (TypeError, ValueError):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"question_number": ["Choose the question."]})
    reason = str(body.get("reason", "")).strip()
    if len(reason) < 10:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"reason": ["Write at least 10 characters: why do you think the answer is wrong?"]})
    review = await exam_engine.result_review(db, reg, exam)
    if review is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Answer-key objections are only for the online exam.")
    if not 1 <= number <= len(review["questions"]):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"question_number": ["Choose a question from your paper."]})
    existing = await _objected(db, reg)
    if number in existing:
        raise ApiError(status.HTTP_400_BAD_REQUEST, f"You have already sent an objection for question {number}.")
    if len(existing) >= 10:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "You can send up to 10 answer-key objections.")
    q = review["questions"][number - 1]
    options = "\n".join(f"{o['letter']}. {o['text']}" for o in q["options"])
    ticket = StreSupportTicket(
        id=uuid.uuid4(), registration_id=reg.id, registration_no=reg.registration_no, name=reg.full_name, email=reg.email, mobile=reg.mobile,
        category=StreSupportTicket.Category.OTHER, subject=f"{OBJECTION_PREFIX}{number} ({q['section']})"[:160],
        message=(f"Roll no: {reg.roll_no}\nQuestion {number}: {q['text']}\n{options}\n"
                 f"Answer key: {q['correct_answer'] or '-'} · Candidate's answer: {q['your_answer'] or 'not answered'}\n\n"
                 f"Candidate's reason:\n{reason[:1500]}")[:3000],
    )
    ticket.ticket_no = await _next_ticket_no(db)
    db.add(ticket)
    await db.commit()
    return {"ticket_no": ticket.ticket_no, "detail": f"Objection {ticket.ticket_no} received. The exam cell will review it and reply on {reg.email}."}


@router.post("/admin/results/regrade/")
async def results_regrade(request: Request, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Re-score all online attempts with the current answer key, then recompute ranks."""
    _require_admin(current)
    body = await request.json()
    exam = await _exam_from_query(db, body.get("exam"))
    count = await exam_engine.regrade_exam(db, exam)
    await recompute_ranks(db, exam)
    await log_action(db, request, "stre_results_regraded", user_id=current.user.id, model_name="StreExam", object_id=exam.id, changes={"exam": exam.code, "attempts": count})
    await db.commit()
    return {"regraded": count, "detail": f"{count} online attempt(s) re-scored with the current answer key. Ranks updated."}


@router.get("/certificate/verify/{code}/", response_model=StreCertificateVerifyOut, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def certificate_verify(code: str, db: AsyncSession = Depends(get_db_session)):
    """Certificate ke QR se: asli hai ya nahi (sirf naam, exam, award, rank)."""
    result = (await db.execute(
        select(StreResult).join(StreExam, StreResult.exam_id == StreExam.id).where(
            StreResult.certificate_code == code.upper(), StreExam.results_published.is_(True),
        )
    )).scalar_one_or_none()
    if result is None:
        return StreCertificateVerifyOut(valid=False)
    exam = (await db.execute(select(StreExam).where(StreExam.id == result.exam_id))).scalar_one()
    if not result.award(exam):
        return StreCertificateVerifyOut(valid=False)
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.id == result.registration_id))).scalar_one()
    count = await _candidate_count(db, exam, reg)
    payload = result_payload(result, reg, exam, count, full=False)
    return StreCertificateVerifyOut(valid=True, certificate_code=result.certificate_code, **payload)

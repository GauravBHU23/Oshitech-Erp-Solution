"""Port of backend/apps/students/parent_portal.py's ParentPortalView."""
import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import AcademicYear, ClassRoom, Course, Subject
from app.accounts.models import User
from app.attendance.models import Attendance
from app.campus.fee_checkout import merchant_account
from app.campus.fee_collection import MODE_LABELS
from app.campus.models import FeeAdjustment, FeeInvoice, FeePayment, Homework, LeaveRequest, Notice, TimetableEntry
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.roles import Role
from app.exams.models import AdmitCard, Exam, ExamSchedule, Result
from app.students.models import ParentStudentLink, Student
from app.students.schemas_parent import (
    AdmitCardItemOut,
    AttendanceHistoryItemOut,
    AttendanceSummaryOut,
    ChildPortalOut,
    ChildProfileOut,
    ExamScheduleItemOut,
    FeeInvoiceItemOut,
    FeePaymentItemOut,
    FeesSummaryOut,
    HomeworkItemOut,
    LeaveRequestItemOut,
    NoticeItemOut,
    ParentPortalOut,
    ResultItemOut,
    TimetableItemOut,
)
from app.teachers.models import Teacher

router = APIRouter(tags=["parent-portal"])

_ATTENDANCE_LABELS = {"present": "Present", "absent": "Absent", "late": "Late", "leave": "On leave"}
_LEAVE_STATUS_LABELS = {"pending": "Pending", "approved": "Approved", "rejected": "Rejected"}
_NOTICE_CATEGORY_LABELS = {"notice": "Notice", "circular": "Circular", "holiday": "Holiday", "event": "Event", "exam": "Exam"}
_DAY_LABELS = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday"}


@router.get("/parent-portal/", response_model=ParentPortalOut)
async def parent_portal(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    if current.user.role != Role.PARENT.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Parent portal access is required.")

    today = date.today()
    attendance_start = today - timedelta(days=30)

    links = (
        await db.execute(
            select(ParentStudentLink, Student, User, ClassRoom, Course, AcademicYear)
            .join(Student, Student.id == ParentStudentLink.student_id)
            .join(User, User.id == Student.user_id)
            .outerjoin(ClassRoom, ClassRoom.id == Student.classroom_id)
            .outerjoin(Course, Course.id == ClassRoom.course_id)
            .outerjoin(AcademicYear, AcademicYear.id == ClassRoom.academic_year_id)
            .where(
                ParentStudentLink.parent_id == current.user.id,
                ParentStudentLink.school_id == current.user.school_id,
                ParentStudentLink.is_active.is_(True),
                Student.is_active.is_(True),
                User.is_active.is_(True),
            )
        )
    ).all()

    if not links:
        return ParentPortalOut(children=[])

    from app.schools.models import School

    school = (await db.execute(select(School).where(School.id == current.user.school_id))).scalar_one()
    online_payment_enabled = merchant_account(current.user.school_id) is not None

    children = []
    for link, student, student_user, classroom, course, academic_year in links:
        children.append(await _child_payload(
            db, link, student, student_user, classroom, course, academic_year, school, online_payment_enabled, today, attendance_start,
        ))
    return ParentPortalOut(children=children)


async def _child_payload(db, link, student, student_user, classroom, course, academic_year, school, online_payment_enabled, today, attendance_start):
    attendance_rows = (
        await db.execute(
            select(Attendance.status).where(
                Attendance.student_id == student.id, Attendance.date >= attendance_start, Attendance.date <= today, Attendance.status != "leave",
            )
        )
    ).scalars().all()
    attendance_total = len(attendance_rows)
    present_count = sum(1 for s in attendance_rows if s in ("present", "late"))

    attendance_history_rows = (
        await db.execute(
            select(Attendance).where(Attendance.student_id == student.id, Attendance.school_id == link.school_id, Attendance.date <= today)
            .order_by(Attendance.date.desc()).limit(20)
        )
    ).scalars().all()

    result_rows = (
        await db.execute(
            select(Result, Exam, Subject)
            .join(Exam, Exam.id == Result.exam_id)
            .join(Subject, Subject.id == Result.subject_id)
            .where(Result.student_id == student.id, Result.school_id == link.school_id, Exam.results_published.is_(True))
            .limit(20)
        )
    ).all()
    exam_ids = {exam.id for _, exam, _ in result_rows}
    schedule_max_marks: dict[tuple, int] = {}
    if exam_ids:
        schedule_rows = (await db.execute(select(ExamSchedule).where(ExamSchedule.exam_id.in_(exam_ids)))).scalars().all()
        schedule_max_marks = {(s.exam_id, s.subject_id): s.max_marks for s in schedule_rows}

    timetable_rows = []
    homework_rows = []
    if classroom:
        timetable_rows = (
            await db.execute(
                select(TimetableEntry, Subject, Teacher, User)
                .join(Subject, Subject.id == TimetableEntry.subject_id)
                .outerjoin(Teacher, Teacher.id == TimetableEntry.teacher_id)
                .outerjoin(User, User.id == Teacher.user_id)
                .where(TimetableEntry.school_id == link.school_id, TimetableEntry.classroom_id == classroom.id)
            )
        ).all()
        homework_rows = (
            await db.execute(
                select(Homework, Subject)
                .join(Subject, Subject.id == Homework.subject_id)
                .where(Homework.school_id == link.school_id, Homework.classroom_id == classroom.id, Homework.due_date >= today - timedelta(days=30))
                .order_by(Homework.due_date, Homework.assigned_on.desc())
                .limit(20)
            )
        ).all()

    leave_rows = (
        await db.execute(
            select(LeaveRequest).where(LeaveRequest.school_id == link.school_id, LeaveRequest.student_id == student.id)
            .order_by(LeaveRequest.created_at.desc()).limit(20)
        )
    ).scalars().all()

    invoice_rows = (
        await db.execute(
            select(FeeInvoice).where(FeeInvoice.school_id == link.school_id, FeeInvoice.student_id == student.id)
            .order_by(FeeInvoice.due_date, FeeInvoice.created_at.desc()).limit(50)
        )
    ).scalars().all()
    invoice_ids = [inv.id for inv in invoice_rows]
    payments_by_invoice: dict[uuid.UUID, list[FeePayment]] = {}
    adjustments_by_payment: dict[uuid.UUID, Decimal] = {}
    if invoice_ids:
        payment_rows = (await db.execute(select(FeePayment).where(FeePayment.invoice_id.in_(invoice_ids)))).scalars().all()
        for payment in payment_rows:
            payments_by_invoice.setdefault(payment.invoice_id, []).append(payment)
        payment_ids = [p.id for p in payment_rows]
        if payment_ids:
            adjustment_rows = (
                await db.execute(select(FeeAdjustment.payment_id, FeeAdjustment.amount).where(FeeAdjustment.payment_id.in_(payment_ids)))
            ).all()
            for payment_id, amount in adjustment_rows:
                adjustments_by_payment[payment_id] = adjustments_by_payment.get(payment_id, Decimal("0")) + amount

    fee_total = Decimal("0")
    fee_paid = Decimal("0")
    fee_overdue = 0
    invoice_data = []
    for invoice in invoice_rows:
        total = invoice.amount - invoice.discount + invoice.fine
        payments = payments_by_invoice.get(invoice.id, [])
        paid = sum((p.amount for p in payments), Decimal("0"))
        fee_total += total
        fee_paid += paid
        invoice_status = "paid" if paid >= total else "partial" if paid > 0 else ("overdue" if invoice.due_date < today else "unpaid")
        fee_overdue += int(invoice_status == "overdue")
        invoice_data.append(FeeInvoiceItemOut(
            id=str(invoice.id), invoice_no=invoice.invoice_no, title=invoice.title, amount=str(total), paid=str(paid),
            balance=str(total - paid), due_date=invoice.due_date, status=invoice_status,
            payments=[
                FeePaymentItemOut(
                    id=str(p.id), receipt_no=p.receipt_no, paid_on=p.paid_on, amount=str(p.amount),
                    adjustment_total=str(adjustments_by_payment.get(p.id, Decimal("0.00"))), mode=MODE_LABELS.get(p.mode, p.mode),
                ) for p in payments
            ],
        ))

    notice_rows = (
        await db.execute(
            select(Notice).where(
                Notice.school_id == link.school_id,
                Notice.audience.in_(["all", "students"]),
                Notice.publish_on <= today,
                or_(Notice.expires_on.is_(None), Notice.expires_on >= today),
                or_(Notice.class_level == "", Notice.class_level == student.class_level),
            ).limit(10)
        )
    ).scalars().all()

    exam_schedule_rows = []
    if classroom:
        exam_schedule_rows = (
            await db.execute(
                select(ExamSchedule, Exam, Subject)
                .join(Exam, Exam.id == ExamSchedule.exam_id)
                .join(Subject, Subject.id == ExamSchedule.subject_id)
                .where(
                    ExamSchedule.school_id == link.school_id, Exam.course_id == classroom.course_id, Exam.academic_year_id == classroom.academic_year_id,
                    Exam.status.in_(["scheduled", "ongoing"]), ExamSchedule.date >= today,
                ).order_by(ExamSchedule.date, ExamSchedule.start_time).limit(30)
            )
        ).all()

    admit_card_rows = (
        await db.execute(
            select(AdmitCard, Exam).join(Exam, Exam.id == AdmitCard.exam_id)
            .where(AdmitCard.school_id == link.school_id, AdmitCard.student_id == student.id, AdmitCard.is_revoked.is_(False))
            .order_by(AdmitCard.created_at.desc()).limit(20)
        )
    ).all()

    classroom_label = str(classroom.section) if classroom else ""
    return ChildPortalOut(
        id=str(student.id), name=f"{student_user.first_name} {student_user.last_name}".strip() or student_user.email,
        roll_no=student.roll_no, admission_no=student.admission_no, class_level=student.class_level, classroom=classroom_label,
        school_name=school.name,
        profile=ChildProfileOut(
            photo_url=f"/api/v1/auth/profile-photos/{student.user_id}/" if student_user.profile_photo else None,
            date_of_birth=student.date_of_birth, gender={"M": "Male", "F": "Female", "O": "Other"}.get(student.gender, ""),
            blood_group=student.blood_group, father_name=student.father_name, mother_name=student.mother_name,
            guardian_phone=student.guardian_phone, student_phone=student_user.phone,
            course=course.name if course else "", academic_year=academic_year.name if academic_year else "",
            section=classroom.section if classroom else "",
        ),
        attendance=AttendanceSummaryOut(
            period_days=30, total=attendance_total, present=present_count,
            percentage=round((present_count / attendance_total) * 100) if attendance_total else None,
        ),
        attendance_history=[
            AttendanceHistoryItemOut(date=a.date, status=_ATTENDANCE_LABELS.get(a.status, a.status), status_code=a.status) for a in attendance_history_rows
        ],
        results=[
            ResultItemOut(
                exam=exam.name, subject=subject.name, marks=str(result.marks_obtained) if result.marks_obtained is not None else None,
                absent=result.is_absent, max_marks=schedule_max_marks.get((exam.id, subject.id)), remarks=result.remarks,
            ) for result, exam, subject in result_rows
        ],
        timetable=[
            TimetableItemOut(
                day=_DAY_LABELS.get(entry.day, str(entry.day)), period=entry.period, start_time=entry.start_time.isoformat(),
                end_time=entry.end_time.isoformat(), subject=subject.name,
                teacher=(f"{teacher_user.first_name} {teacher_user.last_name}".strip() or teacher_user.email) if teacher_user else "",
                room=entry.room,
            ) for entry, subject, teacher, teacher_user in timetable_rows
        ],
        homework=[
            HomeworkItemOut(title=hw.title, description=hw.description, subject=subject.name, assigned_on=hw.assigned_on, due_date=hw.due_date)
            for hw, subject in homework_rows
        ],
        leave_requests=[
            LeaveRequestItemOut(
                from_date=lr.from_date, to_date=lr.to_date, status=_LEAVE_STATUS_LABELS.get(lr.status, lr.status), status_code=lr.status,
                reason=lr.reason, review_note=lr.review_note,
            ) for lr in leave_rows
        ],
        fees=FeesSummaryOut(
            total=str(fee_total), paid=str(fee_paid), balance=str(fee_total - fee_paid), overdue_invoices=fee_overdue,
            online_payment_enabled=online_payment_enabled, invoices=invoice_data,
        ),
        exam_schedule=[
            ExamScheduleItemOut(
                exam=exam.name, date=schedule.date, start_time=schedule.start_time.isoformat(), end_time=schedule.end_time.isoformat(),
                subject=subject.name, venue=schedule.venue,
            ) for schedule, exam, subject in exam_schedule_rows
        ],
        admit_cards=[
            AdmitCardItemOut(exam=exam.name, exam_start_date=exam.start_date, exam_end_date=exam.end_date, issued_at=card.created_at.isoformat())
            for card, exam in admit_card_rows
        ],
        notices=[
            NoticeItemOut(
                title=n.title, body=n.body, category=_NOTICE_CATEGORY_LABELS.get(n.category, n.category), publish_on=n.publish_on, event_date=n.event_date,
            ) for n in notice_rows
        ],
    )

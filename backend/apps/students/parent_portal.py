from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model, password_validation
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.attendance.models import Attendance
from apps.campus.fee_checkout import merchant_account
from apps.campus.models import FeeInvoice, Homework, LeaveRequest, Notice, TimetableEntry, with_fee_invoice_totals
from apps.core.audit import log_action
from apps.core.permissions import RoleAccess
from apps.core.roles import Role
from apps.exams.models import AdmitCard, Exam, ExamSchedule, Result
from apps.core.validators import normalize_mobile

from .models import ParentStudentLink, Student

User = get_user_model()


def _link_data(link):
    student = link.student
    parent = link.parent
    return {
        "id": str(link.pk),
        "is_active": link.is_active,
        "parent": {"id": str(parent.pk), "name": parent.get_full_name(), "email": parent.email, "phone": parent.phone},
        "student": {
            "id": str(student.pk),
            "name": student.user.get_full_name(),
            "roll_no": student.roll_no,
            "admission_no": student.admission_no,
            "class_level": student.class_level,
            "classroom": str(student.classroom) if student.classroom_id else "",
        },
    }


class ParentStudentLinkCollectionView(APIView):
    permission_classes = [IsAuthenticated, RoleAccess]

    def get_allowed_roles(self, request):
        return [Role.SCHOOL_ADMIN]

    def _school_admin(self, request):
        if request.user.role != Role.SCHOOL_ADMIN or not request.user.school_id:
            raise PermissionDenied("Only a school admin can manage parent access.")

    def get(self, request):
        self._school_admin(request)
        links = ParentStudentLink.objects.filter(school_id=request.user.school_id).select_related(
            "parent", "student__user", "student__classroom__course", "student__classroom__academic_year"
        )
        return Response([_link_data(link) for link in links])

    @transaction.atomic
    def post(self, request):
        self._school_admin(request)
        student_id = request.data.get("student")
        email = str(request.data.get("email", "")).strip().lower()
        first_name = str(request.data.get("first_name", "")).strip()
        last_name = str(request.data.get("last_name", "")).strip()
        phone = str(request.data.get("phone", "")).strip()
        password = str(request.data.get("password", ""))
        if not student_id or not email or not first_name:
            raise ValidationError({"detail": "Student, parent email, and first name are required."})
        try:
            validate_email(email)
            phone = normalize_mobile(phone)
        except Exception as exc:
            raise ValidationError({"contact": "Enter a valid email and phone number."}) from exc

        student = get_object_or_404(
            Student.objects.select_related("user"),
            pk=student_id,
            school_id=request.user.school_id,
            is_active=True,
        )
        parent = User.objects.filter(email__iexact=email).first()
        if parent:
            if parent.role != Role.PARENT or parent.school_id != request.user.school_id:
                raise ValidationError({"email": "This email is already used by another account."})
        else:
            if not password:
                raise ValidationError({"password": "Set a temporary password for the new parent account."})
            password_validation.validate_password(password)
            parent = User.objects.create_user(
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                role=Role.PARENT,
                school=request.user.school,
            )

        link, created = ParentStudentLink.objects.get_or_create(
            school=request.user.school,
            parent=parent,
            student=student,
            defaults={"linked_by": request.user, "is_active": True},
        )
        if not created:
            if link.is_active:
                raise ValidationError({"student": "This parent is already linked to this student."})
            link.is_active = True
            link.linked_by = request.user
            link.save(update_fields=["is_active", "linked_by", "updated_at"])
        log_action(request, "parent_student_link_created", student, {"parent_user_id": str(parent.pk)})
        return Response(_link_data(link), status=status.HTTP_201_CREATED)


class ParentStudentLinkDetailView(APIView):
    permission_classes = [IsAuthenticated, RoleAccess]

    def get_allowed_roles(self, request):
        return [Role.SCHOOL_ADMIN]

    def delete(self, request, link_id):
        if request.user.role != Role.SCHOOL_ADMIN or not request.user.school_id:
            raise PermissionDenied("Only a school admin can manage parent access.")
        link = get_object_or_404(ParentStudentLink, pk=link_id, school_id=request.user.school_id)
        if link.is_active:
            link.is_active = False
            link.save(update_fields=["is_active", "updated_at"])
            log_action(request, "parent_student_link_revoked", link.student, {"parent_user_id": str(link.parent_id)})
        return Response(status=status.HTTP_204_NO_CONTENT)


class ParentPortalView(APIView):
    permission_classes = [IsAuthenticated, RoleAccess]

    def get_allowed_roles(self, request):
        return [Role.PARENT]

    def get(self, request):
        if request.user.role != Role.PARENT:
            raise PermissionDenied("Parent portal access is required.")
        today = timezone.localdate()
        attendance_start = today - timedelta(days=30)
        links = ParentStudentLink.objects.filter(
            parent=request.user,
            school_id=request.user.school_id,
            is_active=True,
            student__is_active=True,
            student__user__is_active=True,
        ).select_related("school", "student__user", "student__classroom__course", "student__classroom__academic_year")
        children = []
        for link in links:
            student = link.student
            classroom = student.classroom
            attendance = Attendance.objects.filter(
                student=student,
                date__gte=attendance_start,
                date__lte=today,
            ).exclude(status=Attendance.Status.LEAVE)
            attendance_total = attendance.count()
            present_count = attendance.filter(status__in=[Attendance.Status.PRESENT, Attendance.Status.LATE]).count()
            attendance_history = Attendance.objects.filter(
                student=student, school_id=link.school_id, date__lte=today
            ).order_by("-date")[:20]
            results = Result.objects.filter(
                student=student,
                school_id=link.school_id,
                exam__results_published=True,
            ).select_related("exam", "subject").prefetch_related("exam__schedules")[:20]
            timetable = TimetableEntry.objects.filter(
                school_id=link.school_id, classroom=classroom
            ).select_related("subject", "teacher__user") if classroom else TimetableEntry.objects.none()
            homework = Homework.objects.filter(
                school_id=link.school_id, classroom=classroom, due_date__gte=today - timedelta(days=30)
            ).select_related("subject").order_by("due_date", "-assigned_on")[:20] if classroom else Homework.objects.none()
            leave_requests = LeaveRequest.objects.filter(
                school_id=link.school_id, student=student
            ).order_by("-created_at")[:20]
            invoices = with_fee_invoice_totals(FeeInvoice.objects.filter(
                school_id=link.school_id, student=student
            )).prefetch_related("payments__adjustments").order_by("due_date", "-created_at")[:50]
            fee_total = Decimal("0")
            fee_paid = Decimal("0")
            fee_overdue = 0
            invoice_data = []
            for invoice in invoices:
                paid = invoice.paid or Decimal("0")
                fee_total += invoice.total
                fee_paid += paid
                fee_overdue += int(invoice.status == "overdue")
                invoice_data.append({
                    "id": str(invoice.pk),
                    "invoice_no": invoice.invoice_no,
                    "title": invoice.title,
                    "amount": str(invoice.total),
                    "paid": str(paid),
                    "balance": str(invoice.total - paid),
                    "due_date": invoice.due_date,
                    "status": invoice.status,
                    "payments": [{
                        "id": str(payment.pk),
                        "receipt_no": payment.receipt_no,
                        "paid_on": payment.paid_on,
                        "amount": str(payment.amount),
                        "adjustment_total": str(sum((entry.amount for entry in payment.adjustments.all()), Decimal("0.00"))),
                        "mode": payment.get_mode_display(),
                    } for payment in invoice.payments.all()],
                })
            notices = Notice.objects.filter(
                school_id=link.school_id,
                audience__in=[Notice.Audience.ALL, Notice.Audience.STUDENTS],
                publish_on__lte=today,
            ).filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today)).filter(
                Q(class_level="") | Q(class_level=student.class_level)
            )[:10]
            children.append({
                **_link_data(link)["student"],
                "school_name": link.school.name,
                "profile": {
                    "photo_url": f"/api/v1/auth/profile-photos/{student.user_id}/" if student.user.profile_photo else None,
                    "date_of_birth": student.date_of_birth,
                    "gender": student.get_gender_display() if student.gender else "",
                    "blood_group": student.blood_group,
                    "father_name": student.father_name,
                    "mother_name": student.mother_name,
                    "guardian_phone": student.guardian_phone,
                    "student_phone": student.user.phone,
                    "course": classroom.course.name if classroom else "",
                    "academic_year": classroom.academic_year.name if classroom else "",
                    "section": classroom.section if classroom else "",
                },
                "attendance": {
                    "period_days": 30,
                    "total": attendance_total,
                    "present": present_count,
                    "percentage": round((present_count / attendance_total) * 100) if attendance_total else None,
                },
                "attendance_history": [{
                    "date": item.date,
                    "status": item.get_status_display(),
                    "status_code": item.status,
                } for item in attendance_history],
                "results": [{
                    "exam": result.exam.name,
                    "subject": result.subject.name,
                    "marks": str(result.marks_obtained) if result.marks_obtained is not None else None,
                    "absent": result.is_absent,
                    "max_marks": next((item.max_marks for item in result.exam.schedules.all() if item.subject_id == result.subject_id), None),
                    "remarks": result.remarks,
                } for result in results],
                "timetable": [{
                    "day": entry.get_day_display(),
                    "period": entry.period,
                    "start_time": entry.start_time,
                    "end_time": entry.end_time,
                    "subject": entry.subject.name,
                    "teacher": entry.teacher.user.get_full_name() if entry.teacher_id else "",
                    "room": entry.room,
                } for entry in timetable],
                "homework": [{
                    "title": item.title,
                    "description": item.description,
                    "subject": item.subject.name,
                    "assigned_on": item.assigned_on,
                    "due_date": item.due_date,
                } for item in homework],
                "leave_requests": [{
                    "from_date": item.from_date,
                    "to_date": item.to_date,
                    "status": item.get_status_display(),
                    "status_code": item.status,
                    "reason": item.reason,
                    "review_note": item.review_note,
                } for item in leave_requests],
                "fees": {
                    "total": str(fee_total),
                    "paid": str(fee_paid),
                    "balance": str(fee_total - fee_paid),
                    "overdue_invoices": fee_overdue,
                    "online_payment_enabled": merchant_account(link.school_id) is not None,
                    "invoices": invoice_data,
                },
                "exam_schedule": [{
                    "exam": item.exam.name,
                    "date": item.date,
                    "start_time": item.start_time,
                    "end_time": item.end_time,
                    "subject": item.subject.name,
                    "venue": item.venue,
                } for item in ExamSchedule.objects.filter(
                    school_id=link.school_id,
                    exam__course_id=classroom.course_id if classroom else None,
                    exam__academic_year_id=classroom.academic_year_id if classroom else None,
                    exam__status__in=[Exam.Status.SCHEDULED, Exam.Status.ONGOING],
                    date__gte=today,
                ).select_related("exam", "subject").order_by("date", "start_time")[:30]],
                "admit_cards": [{
                    "exam": card.exam.name,
                    "exam_start_date": card.exam.start_date,
                    "exam_end_date": card.exam.end_date,
                    "issued_at": card.created_at,
                } for card in AdmitCard.objects.filter(
                    school_id=link.school_id, student=student, is_revoked=False
                ).select_related("exam").order_by("-created_at")[:20]],
                "notices": [{
                    "title": notice.title,
                    "body": notice.body,
                    "category": notice.get_category_display(),
                    "publish_on": notice.publish_on,
                    "event_date": notice.event_date,
                } for notice in notices],
            })
        return Response({"children": children})

from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, DecimalField, ExpressionWrapper, F, OuterRef, Prefetch, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import OptionalCookieJWTAuthentication

from apps.academics.models import ClassRoom
from apps.core.audit import log_action
from apps.core.csv_export import csv_download
from apps.core.roles import ADMIN_ONLY, ALL_SCHOOL_ROLES, FEE_STAFF, Role
from apps.core.student_parent_alerts import notify_student_parent_group
from apps.core.models import StudentParentNotification
from apps.core.throttles import AtomicAnonRateThrottle, PublicNoticesThrottle
from apps.core.viewsets import TenantModelViewSet
from apps.students.models import Student

from .fee_adjustments import CashfreeRefundInput, OfflineAdjustmentInput, record_adjustment, verify_cashfree_refund
from .fee_checkout import check_no_pending_checkout
from .fee_checkout_views import parent_invoices
from .fee_collection import CollectionDates, export_collection
from .models import FeeAdjustment, FeeCheckout, FeeInvoice, FeePayment, FeeStructure, Homework, LeaveRequest, LibraryBook, LibraryLoan, Notice, ParentTeacherAppointment, TimetableEntry, TransportRoute, TransportStop, TransportVehicle, StudentTransportAssignment, InventoryItem, InventoryTransaction, SalaryStructure, PayrollRun, Payslip, with_fee_invoice_totals
from .serializers import (
    FeeInvoiceSerializer,
    FeePaymentSerializer,
    FeeStructureSerializer,
    HomeworkSerializer,
    LeaveRequestSerializer,
    LibraryBookSerializer,
    LibraryLoanSerializer,
    NoticeSerializer,
    ParentTeacherAppointmentSerializer,
    TimetableEntrySerializer,
    TransportRouteSerializer, TransportStopSerializer, TransportVehicleSerializer, StudentTransportAssignmentSerializer,
    InventoryItemSerializer, InventoryTransactionSerializer,
    SalaryStructureSerializer, PayrollRunSerializer, PayslipSerializer,
)

ADMIN_STUDENT = [Role.SCHOOL_ADMIN, Role.STUDENT]
FEE_READERS = FEE_STAFF + [Role.STUDENT, Role.PARENT]
TEACHING = [Role.SCHOOL_ADMIN, Role.TEACHER]
ADMINS = (Role.SUPER_ADMIN, Role.SCHOOL_ADMIN)


def teacher_classrooms(user):
    return ClassRoom.objects.filter(Q(class_teacher__user=user) | Q(assignments__teacher__user=user)).distinct()


def student_of(user):
    return Student.objects.filter(user=user).select_related("classroom").first()


class NoticeViewSet(TenantModelViewSet):
    queryset = Notice.objects.select_related("published_by")
    serializer_class = NoticeSerializer
    read_roles = ALL_SCHOOL_ROLES
    write_roles = [Role.SCHOOL_ADMIN, Role.EXAM_CONTROLLER]
    filterset_fields = ["category", "audience", "is_pinned"]
    search_fields = ["title", "body"]

    def get_create_extra(self):
        return {"published_by": self.request.user}

    def perform_create(self, serializer):
        super().perform_create(serializer)
        notice = serializer.instance
        today = timezone.localdate()
        if notice.audience not in (Notice.Audience.ALL, Notice.Audience.STUDENTS) or notice.publish_on > today:
            return
        if notice.expires_on and notice.expires_on < today:
            return
        students = Student.objects.filter(school_id=notice.school_id, is_active=True)
        if notice.class_level:
            students = students.filter(class_level=notice.class_level)
        body = notice.body.strip() or f"A new {notice.get_category_display().lower()} has been published."
        notify_student_parent_group(
            school_id=notice.school_id,
            student_ids=students.values_list("pk", flat=True),
            event_key=f"notice:{notice.pk}",
            kind="notice",
            title=notice.title,
            body=body,
        )

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in ADMINS:
            return qs
        today = timezone.localdate()
        qs = qs.filter(publish_on__lte=today).filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))
        if user.role == Role.STUDENT:
            student = student_of(user)
            level = student.class_level if student else ""
            return qs.filter(audience__in=["all", "students"]).filter(Q(class_level="") | Q(class_level=level))
        if user.role == Role.TEACHER:
            return qs.filter(audience__in=["all", "teachers", "staff"])
        return qs.filter(audience__in=["all", "staff"])

    def perform_update(self, serializer):
        user = self.request.user
        if user.role == Role.EXAM_CONTROLLER and serializer.instance.published_by_id != user.pk:
            raise PermissionDenied("You can only edit notices you published.")
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        user = self.request.user
        if user.role == Role.EXAM_CONTROLLER and instance.published_by_id != user.pk:
            raise PermissionDenied("You can only delete notices you published.")
        super().perform_destroy(instance)


class ParentTeacherAppointmentViewSet(TenantModelViewSet):
    queryset = ParentTeacherAppointment.objects.select_related("parent", "teacher")
    serializer_class = ParentTeacherAppointmentSerializer
    read_roles = [Role.PARENT, Role.TEACHER, Role.SCHOOL_ADMIN]
    write_roles = [Role.SCHOOL_ADMIN, Role.TEACHER]
    action_roles = {"create": [Role.PARENT, Role.SCHOOL_ADMIN], "partial_update": [Role.PARENT, Role.TEACHER, Role.SCHOOL_ADMIN], "update": [Role.TEACHER, Role.SCHOOL_ADMIN]}
    filterset_fields = ["status", "teacher", "parent", "starts_at"]

    def perform_create(self, serializer):
        super().perform_create(serializer)
        appointment = serializer.instance
        StudentParentNotification.objects.get_or_create(
            user=appointment.teacher, school=appointment.school,
            event_key=f"appointment:requested:{appointment.pk}", kind="appointment",
            title="New parent–teacher appointment request",
            body=f"A parent requested a meeting for {appointment.starts_at:%d %b %Y %H:%M}.",
            href="/appointments",
        )

    def perform_update(self, serializer):
        changed = set(serializer.validated_data) - {"parent"}
        if self.request.user.role == Role.TEACHER and serializer.instance.teacher_id != self.request.user.pk:
            raise PermissionDenied("You can only update your own appointments.")
        if self.request.user.role == Role.PARENT and serializer.instance.parent_id != self.request.user.pk:
            raise PermissionDenied("You can only update your own appointments.")
        if self.request.user.role == Role.PARENT:
            if changed - {"status"} or serializer.validated_data.get("status") not in {None, ParentTeacherAppointment.Status.CANCELLED}:
                raise PermissionDenied("Parents can only cancel their appointment requests.")
        if self.request.user.role == Role.TEACHER and changed - {"status", "response_note"}:
            raise PermissionDenied("Teachers can only review status and response notes.")
        if self.request.user.role == Role.TEACHER and serializer.validated_data.get("status") not in {None, ParentTeacherAppointment.Status.APPROVED, ParentTeacherAppointment.Status.REJECTED}:
            raise PermissionDenied("Teachers can approve or reject requested appointments.")
        super().perform_update(serializer)
        appointment = serializer.instance
        if "status" in serializer.validated_data:
            StudentParentNotification.objects.get_or_create(
                user=appointment.parent, school=appointment.school,
                event_key=f"appointment:{appointment.status}:{appointment.pk}", kind="appointment",
                title=f"Appointment {appointment.status}",
                body=f"Your parent–teacher appointment is {appointment.status}.", href="/appointments",
            )


class LibraryBookViewSet(TenantModelViewSet):
    queryset = LibraryBook.objects.all()
    serializer_class = LibraryBookSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER, Role.STUDENT]
    write_roles = [Role.SCHOOL_ADMIN]
    search_fields = ["title", "author", "isbn", "barcode", "category"]


class LibraryLoanViewSet(TenantModelViewSet):
    queryset = LibraryLoan.objects.select_related("book", "student__user", "issued_by")
    serializer_class = LibraryLoanSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER, Role.STUDENT]
    write_roles = [Role.SCHOOL_ADMIN, Role.TEACHER]
    filterset_fields = ["book", "student", "returned_on"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == Role.STUDENT:
            return qs.filter(student__user=self.request.user)
        return qs

    def perform_create(self, serializer):
        book = serializer.validated_data["book"]
        if book.available_copies < 1:
            raise ValidationError({"book": "No available copies of this book."})
        if LibraryLoan.objects.filter(book=book, student=serializer.validated_data["student"], returned_on__isnull=True).exists():
            raise ValidationError({"student": "This student already has this book."})
        with transaction.atomic():
            LibraryBook.objects.filter(pk=book.pk, available_copies__gt=0).update(available_copies=F("available_copies") - 1)
            super().perform_create(serializer)

    @action(detail=True, methods=["post"])
    def return_book(self, request, pk=None):
        loan = self.get_object()
        if loan.returned_on:
            return Response(LibraryLoanSerializer(loan, context={"request": request}).data)
        today = timezone.localdate()
        late_days = max((today - loan.due_on).days, 0)
        with transaction.atomic():
            loan.returned_on = today
            loan.fine_amount = Decimal(late_days)
            loan.save(update_fields=["returned_on", "fine_amount", "updated_at"])
            LibraryBook.objects.filter(pk=loan.book_id).update(available_copies=F("available_copies") + 1)
        return Response(LibraryLoanSerializer(loan, context={"request": request}).data)


class TransportVehicleViewSet(TenantModelViewSet):
    queryset = TransportVehicle.objects.all()
    serializer_class = TransportVehicleSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER, Role.PARENT, Role.STUDENT]
    write_roles = [Role.SCHOOL_ADMIN]
    search_fields = ["registration_no", "driver_name", "driver_phone"]


class TransportRouteViewSet(TenantModelViewSet):
    queryset = TransportRoute.objects.select_related("vehicle").prefetch_related("stops")
    serializer_class = TransportRouteSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER, Role.PARENT, Role.STUDENT]
    write_roles = [Role.SCHOOL_ADMIN]
    search_fields = ["name"]


class TransportStopViewSet(TenantModelViewSet):
    queryset = TransportStop.objects.select_related("route")
    serializer_class = TransportStopSerializer
    read_roles = [Role.SCHOOL_ADMIN]
    write_roles = [Role.SCHOOL_ADMIN]
    filterset_fields = ["route"]


class StudentTransportAssignmentViewSet(TenantModelViewSet):
    queryset = StudentTransportAssignment.objects.select_related("student__user", "route", "stop")
    serializer_class = StudentTransportAssignmentSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER, Role.PARENT, Role.STUDENT]
    write_roles = [Role.SCHOOL_ADMIN]
    filterset_fields = ["student", "route", "is_active"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == Role.STUDENT:
            return qs.filter(student__user=self.request.user)
        if self.request.user.role == Role.PARENT:
            return qs.filter(student__parent_links__parent=self.request.user, student__parent_links__is_active=True)
        return qs


class InventoryItemViewSet(TenantModelViewSet):
    queryset = InventoryItem.objects.all()
    serializer_class = InventoryItemSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER]
    write_roles = [Role.SCHOOL_ADMIN]
    search_fields = ["name", "category", "sku", "location"]


class InventoryTransactionViewSet(TenantModelViewSet):
    queryset = InventoryTransaction.objects.select_related("item", "recorded_by")
    serializer_class = InventoryTransactionSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER]
    write_roles = [Role.SCHOOL_ADMIN]
    filterset_fields = ["item", "kind"]

    @transaction.atomic
    def perform_create(self, serializer):
        item = InventoryItem.objects.select_for_update().get(pk=serializer.validated_data["item"].pk)
        kind = serializer.validated_data["kind"]
        qty = serializer.validated_data["quantity"]
        if kind == InventoryTransaction.Kind.IN:
            item.quantity += qty
        elif kind == InventoryTransaction.Kind.OUT:
            if qty > item.quantity:
                raise ValidationError({"quantity": "Stock out cannot exceed available quantity."})
            item.quantity -= qty
        else:
            item.quantity = qty
        item.save(update_fields=["quantity", "updated_at"])
        super().perform_create(serializer)


class SalaryStructureViewSet(TenantModelViewSet):
    queryset = SalaryStructure.objects.select_related("employee")
    serializer_class = SalaryStructureSerializer
    read_roles = [Role.SCHOOL_ADMIN]
    write_roles = [Role.SCHOOL_ADMIN]
    filterset_fields = ["employee", "is_active"]


class PayrollRunViewSet(TenantModelViewSet):
    queryset = PayrollRun.objects.all()
    serializer_class = PayrollRunSerializer
    read_roles = [Role.SCHOOL_ADMIN]
    write_roles = [Role.SCHOOL_ADMIN]
    filterset_fields = ["month", "status"]

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def process(self, request, pk=None):
        run = self.get_object()
        if run.status != "draft":
            return Response(PayrollRunSerializer(run).data)
        structures = SalaryStructure.objects.filter(school=run.school, is_active=True).select_related("employee")
        for structure in structures:
            Payslip.objects.update_or_create(run=run, employee=structure.employee, defaults={"school": run.school, "basic": structure.monthly_basic, "allowances": structure.allowances, "deductions": structure.deductions, "net_pay": structure.monthly_basic + structure.allowances - structure.deductions})
        run.status = "processed"
        run.processed_at = timezone.now()
        run.save(update_fields=["status", "processed_at", "updated_at"])
        return Response(PayrollRunSerializer(run).data)


class PayslipViewSet(TenantModelViewSet):
    queryset = Payslip.objects.select_related("employee", "run")
    serializer_class = PayslipSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER]
    write_roles = []
    filterset_fields = ["run", "employee"]


class TimetableViewSet(TenantModelViewSet):
    queryset = TimetableEntry.objects.select_related("classroom__course", "classroom__academic_year", "subject", "teacher__user")
    serializer_class = TimetableEntrySerializer
    read_roles = ALL_SCHOOL_ROLES
    write_roles = ADMIN_ONLY
    filterset_fields = ["classroom", "teacher", "day"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == Role.STUDENT:
            student = student_of(user)
            return qs.filter(classroom_id=student.classroom_id) if student and student.classroom_id else qs.none()
        if user.role == Role.TEACHER:
            if self.request.query_params.get("mine"):
                return qs.filter(teacher__user=user)
            if self.request.query_params.get("classroom"):
                return qs.filter(classroom__in=teacher_classrooms(user))
            return qs.filter(Q(teacher__user=user) | Q(classroom__in=teacher_classrooms(user))).distinct()
        return qs


class HomeworkViewSet(TenantModelViewSet):
    queryset = Homework.objects.select_related("classroom__course", "classroom__academic_year", "subject", "assigned_by")
    serializer_class = HomeworkSerializer
    read_roles = [Role.SCHOOL_ADMIN, Role.TEACHER, Role.STUDENT]
    write_roles = TEACHING
    filterset_fields = ["classroom", "subject", "due_date"]
    search_fields = ["title", "description"]

    def get_create_extra(self):
        return {"assigned_by": self.request.user}

    def perform_create(self, serializer):
        super().perform_create(serializer)
        homework = serializer.instance
        if homework.assigned_on > timezone.localdate():
            return
        student_ids = Student.objects.filter(
            school_id=homework.school_id,
            classroom_id=homework.classroom_id,
            is_active=True,
        ).values_list("pk", flat=True)
        notify_student_parent_group(
            school_id=homework.school_id,
            student_ids=student_ids,
            event_key=f"homework:{homework.pk}",
            kind="homework",
            title="New homework assigned",
            body=f"{homework.title} · {homework.subject.name} · due {homework.due_date:%d %b %Y}.",
        )

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == Role.STUDENT:
            student = student_of(user)
            return qs.filter(classroom_id=student.classroom_id) if student and student.classroom_id else qs.none()
        if user.role == Role.TEACHER:
            return qs.filter(classroom__in=teacher_classrooms(user))
        return qs

    def _own_check(self, instance):
        user = self.request.user
        if user.role == Role.TEACHER and instance.assigned_by_id != user.pk:
            raise PermissionDenied("You can only change homework you assigned.")

    def perform_update(self, serializer):
        self._own_check(serializer.instance)
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        self._own_check(instance)
        super().perform_destroy(instance)


class LeaveRequestViewSet(TenantModelViewSet):
    queryset = LeaveRequest.objects.select_related("applicant", "student__classroom__course", "student__classroom__academic_year", "reviewed_by")
    serializer_class = LeaveRequestSerializer
    read_roles = ALL_SCHOOL_ROLES
    write_roles = [Role.TEACHER, Role.STUDENT, Role.EXAM_CONTROLLER, Role.SCHOOL_ADMIN]
    action_roles = {"approve": TEACHING, "reject": TEACHING}
    filterset_fields = ["status", "applicant_role"]

    def get_create_extra(self):
        user = self.request.user
        if user.role == Role.SUPER_ADMIN:
            raise PermissionDenied("Platform administrators do not apply for leave.")
        return {"applicant": user, "applicant_role": user.role, "student": student_of(user) if user.role == Role.STUDENT else None}

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in ADMINS:
            return qs
        if user.role == Role.TEACHER:
            return qs.filter(Q(applicant=user) | Q(student__classroom__class_teacher__user=user)).distinct()
        return qs.filter(applicant=user)

    def _editable(self, instance):
        if instance.applicant_id != self.request.user.pk:
            raise PermissionDenied("You can only change your own leave request.")
        if instance.status != LeaveRequest.Status.PENDING:
            raise ValidationError("A reviewed leave request cannot be changed.")

    def perform_update(self, serializer):
        self._editable(serializer.instance)
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        self._editable(instance)
        super().perform_destroy(instance)

    def _review(self, request, status):
        leave = self.get_object()
        user = request.user
        if leave.applicant_id == user.pk:
            raise PermissionDenied("You cannot review your own leave request.")
        if user.role == Role.TEACHER and not (leave.student_id and leave.student.classroom and leave.student.classroom.class_teacher and leave.student.classroom.class_teacher.user_id == user.pk):
            raise PermissionDenied("Only the class teacher or an administrator can review this request.")
        if leave.status != LeaveRequest.Status.PENDING:
            raise ValidationError("This leave request has already been reviewed.")
        leave.status = status
        leave.reviewed_by = user
        leave.reviewed_at = timezone.now()
        leave.review_note = str(request.data.get("review_note", ""))[:300]
        leave.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])
        log_action(request, f"leave_{status}", leave)
        return Response(self.get_serializer(leave).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._review(request, LeaveRequest.Status.APPROVED)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._review(request, LeaveRequest.Status.REJECTED)


class FeeStructureViewSet(TenantModelViewSet):
    queryset = FeeStructure.objects.select_related("academic_year")
    serializer_class = FeeStructureSerializer
    read_roles = FEE_STAFF
    write_roles = ADMIN_ONLY
    action_roles = {"generate_invoices": ADMIN_ONLY}
    filterset_fields = ["class_level", "academic_year", "is_active"]
    search_fields = ["name"]

    @action(detail=True, methods=["post"], url_path="generate-invoices")
    def generate_invoices(self, request, pk=None):
        structure = self.get_object()
        if not structure.is_active:
            raise ValidationError("Activate this fee before generating invoices.")
        with transaction.atomic():
            structure = FeeStructure.objects.select_for_update().get(pk=structure.pk)
            students = Student.objects.filter(school=structure.school, is_active=True)
            if structure.class_level:
                students = students.filter(class_level=structure.class_level)
            student_ids = list(students.values_list("pk", flat=True))
            existing_ids = set(FeeInvoice.objects.filter(
                fee_structure=structure, student_id__in=student_ids
            ).values_list("student_id", flat=True))
            invoices = [
                FeeInvoice(
                    school=structure.school,
                    student_id=student_id,
                    fee_structure=structure,
                    title=structure.name,
                    amount=structure.amount,
                    due_date=structure.due_date,
                )
                for student_id in student_ids if student_id not in existing_ids
            ]
            FeeInvoice.objects.bulk_create(invoices, ignore_conflicts=True, batch_size=500)
            created = len(invoices)
        log_action(request, "fee_invoices_generated", structure, {"created": created})
        return Response({"created": created, "detail": f"{created} invoices created for {len(student_ids)} students."})


class FeeInvoiceViewSet(TenantModelViewSet):
    _money = DecimalField(max_digits=10, decimal_places=2)
    queryset = with_fee_invoice_totals(FeeInvoice.objects.select_related("student__user")).annotate(
        pending_checkout_id=Subquery(
            FeeCheckout.objects.filter(invoice_id=OuterRef("pk"), closed=False).values("pk")[:1],
        ),
    )
    serializer_class = FeeInvoiceSerializer
    read_roles = FEE_READERS
    write_roles = ADMIN_ONLY
    action_roles = {"summary": FEE_STAFF + [Role.STUDENT], "pending_csv": FEE_STAFF}
    filterset_fields = ["student", "fee_structure", "student__class_level"]
    search_fields = ["invoice_no", "title", "student__admission_no", "student__user__first_name", "student__user__last_name"]

    def perform_create(self, serializer):
        super().perform_create(serializer)
        invoice = serializer.instance
        balance = (invoice.amount or Decimal("0")) - (invoice.discount or Decimal("0")) + (invoice.fine or Decimal("0"))
        if balance <= 0:
            return
        notify_student_parent_group(
            school_id=invoice.school_id,
            student_ids=[invoice.student_id],
            event_key=f"fee:{invoice.pk}",
            kind="fee",
            title="New fee invoice",
            body=f"{invoice.invoice_no} · {invoice.title} is due {invoice.due_date:%d %b %Y}. Check the family portal for the current balance.",
            include_students=False,
        )

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == Role.STUDENT:
            return qs.filter(student__user=self.request.user)
        if self.request.user.role == Role.PARENT:
            return parent_invoices(qs, self.request.user)
        status = self.request.query_params.get("status")
        total = ExpressionWrapper(F("amount") - F("discount") + F("fine"), output_field=self._money)
        if status in ("paid", "partial", "unpaid", "overdue"):
            if status == "paid":
                return qs.filter(_paid_total__gte=total)
            if status == "partial":
                return qs.filter(_paid_total__gt=0, _paid_total__lt=total)
            if status == "overdue":
                return qs.filter(_paid_total=0, _paid_total__lt=total, due_date__lt=timezone.localdate())
            return qs.filter(_paid_total=0, _paid_total__lt=total, due_date__gte=timezone.localdate())
        return qs

    @transaction.atomic
    def perform_update(self, serializer):
        invoice = FeeInvoice.objects.select_for_update().get(pk=serializer.instance.pk)
        check_no_pending_checkout(invoice)
        financial_fields = ("student", "amount", "discount", "fine")
        if any(field in serializer.validated_data and serializer.validated_data[field] != getattr(invoice, field) for field in financial_fields):
            if invoice.online_checkouts.filter(payment__isnull=False).exists():
                raise ValidationError("The student and amounts are fixed after an online payment has been recorded.")
        serializer.instance = invoice
        super().perform_update(serializer)

    @transaction.atomic
    def perform_destroy(self, instance):
        invoice = FeeInvoice.objects.select_for_update().get(pk=instance.pk)
        if invoice.online_checkouts.exists():
            raise ValidationError("This invoice has an online payment history and cannot be deleted.")
        if invoice.payments.exists():
            raise ValidationError("This invoice has payments. Delete the payments first.")
        super().perform_destroy(invoice)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        total = ExpressionWrapper(F("amount") - F("discount") + F("fine"), output_field=self._money)
        summary = self.get_queryset().aggregate(
            invoices=Count("pk"),
            total=Coalesce(Sum(total), Value(Decimal("0.00"), output_field=self._money), output_field=self._money),
            collected=Coalesce(Sum("_paid_total"), Value(Decimal("0.00"), output_field=self._money), output_field=self._money),
            overdue=Count(
                "pk",
                filter=Q(_paid_total=0, _paid_total__lt=total, due_date__lt=timezone.localdate()),
            ),
        )
        return Response({
            "invoices": summary["invoices"],
            "total": summary["total"],
            "collected": summary["collected"],
            "due": summary["total"] - summary["collected"],
            "overdue": summary["overdue"],
        })

    @action(detail=False, methods=["get"], url_path="pending-csv")
    def pending_csv(self, request):
        total = ExpressionWrapper(F("amount") - F("discount") + F("fine"), output_field=self._money)
        invoices = self.filter_queryset(self.get_queryset()).filter(_paid_total__lt=total).select_related("school")
        rows = (
            (invoice.school.name, invoice.student.class_level, invoice.student.admission_no,
             invoice.student.user.get_full_name(), invoice.invoice_no, invoice.title, invoice.due_date.isoformat(),
             invoice.total, invoice.paid, invoice.balance)
            for invoice in invoices.order_by("school__name", "student__class_level", "student__admission_no", "due_date").iterator(chunk_size=500)
        )
        return csv_download("pending-school-fees.csv", ("School", "Class", "Admission no.", "Student", "Invoice", "Fee", "Due date", "Billed (INR)", "Net paid (INR)", "Balance (INR)"), rows)


class FeePaymentViewSet(TenantModelViewSet):
    queryset = FeePayment.objects.select_related("invoice__student__user", "received_by", "school", "online_checkout").prefetch_related(
        Prefetch("adjustments", queryset=FeeAdjustment.objects.order_by("effective_date", "created_at", "pk")),
    )
    serializer_class = FeePaymentSerializer
    read_roles = FEE_READERS
    write_roles = ADMIN_ONLY
    action_roles = {"create": FEE_STAFF, "collection": FEE_STAFF, "collection_csv": FEE_STAFF}
    http_method_names = ["get", "post", "delete", "head", "options"]
    filterset_fields = ["invoice", "mode", "paid_on"]
    search_fields = ["receipt_no", "reference", "invoice__invoice_no", "invoice__student__admission_no", "invoice__student__user__first_name"]

    def get_create_extra(self):
        return {"received_by": self.request.user}

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == Role.STUDENT:
            return qs.filter(invoice__student__user=self.request.user)
        if self.request.user.role == Role.PARENT:
            return parent_invoices(qs, self.request.user, prefix="invoice__")
        return qs

    @transaction.atomic
    def perform_create(self, serializer):
        invoice = FeeInvoice.objects.select_for_update().get(pk=serializer.validated_data["invoice"].pk)
        check_no_pending_checkout(invoice)
        balance = invoice.balance
        if serializer.validated_data["amount"] > balance:
            raise ValidationError({"amount": f"Amount is more than the balance due ({balance})."})
        super().perform_create(serializer)

    @transaction.atomic
    def perform_destroy(self, instance):
        invoice = FeeInvoice.objects.select_for_update().get(pk=instance.invoice_id)
        check_no_pending_checkout(invoice)
        if invoice.online_checkouts.filter(payment=instance).exists():
            raise ValidationError("Verified online payments cannot be deleted.")
        if FeeAdjustment.objects.filter(payment=instance).exists():
            raise ValidationError("A receipt with an adjustment cannot be deleted.")
        super().perform_destroy(instance)

    @action(detail=True, methods=["get"], url_path="receipt-pdf")
    def receipt_pdf(self, request, pk=None):
        from django.http import HttpResponse
        from .fee_receipt_layout import render_fee_receipt_pdf

        payment = self.get_object()
        invoice = payment.invoice
        school = payment.school
        student = invoice.student
        student_user = student.user
        adjustments = list(payment.adjustments.all())
        kind_labels = {
            "cashfree_refund": "Cashfree refund",
            "offline_refund": "Refund recorded by school",
            "correction": "Payment correction",
        }
        adj_total = sum((a.amount for a in adjustments), 0)
        received_by_name = ""
        if payment.received_by:
            received_by_name = payment.received_by.get_full_name() or payment.received_by.email
        pdf_bytes = render_fee_receipt_pdf({
            "receipt_no": payment.receipt_no,
            "paid_on": payment.paid_on.isoformat() if payment.paid_on else "-",
            "invoice_no": invoice.invoice_no,
            "invoice_title": invoice.title,
            "invoice_amount": invoice.amount,
            "invoice_discount": invoice.discount,
            "invoice_fine": invoice.fine,
            "invoice_balance": invoice.balance,
            "mode": payment.mode,
            "reference": payment.reference,
            "amount": payment.amount,
            "adjustment_total": adj_total,
            "adjustments": [
                {
                    "label": kind_labels.get(a.kind, a.kind),
                    "amount": a.amount,
                    "effective_date": a.effective_date.isoformat() if a.effective_date else "",
                    "reference": a.reference,
                }
                for a in adjustments
            ],
            "student_name": student_user.get_full_name() or student_user.email,
            "admission_no": student.admission_no,
            "class_level": student.class_level,
            "received_by_name": received_by_name,
            "school_name": school.name,
            "school_address": school.address,
            "school_city": school.city,
            "school_state": school.state,
            "school_pincode": school.pincode,
            "school_phone": school.phone,
        })
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="Fee-Receipt-{payment.receipt_no}.pdf"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @action(detail=True, methods=["post"], url_path="record-adjustment")
    def record_adjustment(self, request, pk=None):
        payment = self.get_object()
        checkout = getattr(payment, "online_checkout", None)
        form = CashfreeRefundInput(data=request.data) if checkout else OfflineAdjustmentInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        if checkout:
            data = {"reason": data["reason"], **verify_cashfree_refund(payment, checkout, data["refund_id"])}
        entry, created = record_adjustment(payment, request, **data)
        return Response({"id": entry.pk, "recorded": created}, status=201 if created else 200)

    @action(detail=False, methods=["get"], url_path="collection-csv")
    def collection_csv(self, request):
        dates = CollectionDates(data=request.query_params)
        dates.is_valid(raise_exception=True)
        payments = self.get_queryset().prefetch_related(None)
        return export_collection(payments, **dates.validated_data)

    @action(detail=False, methods=["get"], url_path="collection")
    def collection(self, request):
        qs = self.get_queryset()
        adjustments = FeeAdjustment.objects.filter(payment_id__in=qs.order_by().values("pk"))
        today = timezone.localdate()
        month_start = today.replace(day=1)

        def net_since(start):
            received = qs.filter(paid_on__range=(start, today)).aggregate(t=Sum("amount", default=Decimal("0")))["t"]
            reversed_amount = adjustments.filter(effective_date__range=(start, today)).aggregate(t=Sum("amount", default=Decimal("0")))["t"]
            return received - reversed_amount

        return Response({"today": net_since(today), "this_month": net_since(month_start)})



class PublicNoticesView(APIView):
    """Website homepage ke liye: sirf woh notices jinhe admin ne 'public' kiya hai + STRE ki khabar."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PublicNoticesThrottle]

    def get(self, request):
        today = timezone.localdate()
        notices = (
            Notice.objects.select_related("school")
            .filter(is_public=True, school__is_active=True, publish_on__lte=today)
            .filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))
            .order_by("-is_pinned", "-publish_on", "-created_at")[:12]
        )
        data = [
            {
                "id": str(n.pk), "title": n.title, "body": n.body[:400], "category": n.category,
                "event_date": n.event_date, "end_date": n.end_date, "publish_on": n.publish_on,
                "is_pinned": n.is_pinned, "school": n.school.name,
                "attachment_url": f"/api/v1/notice-files/{n.pk}/" if n.attachment else None,
            }
            for n in notices
        ]
        stre = None
        stre_result = None
        try:
            from apps.stre.views import current_exam

            from apps.stre.models import StreExam

            exam = current_exam()
            if exam:
                stre = {"title": exam.title, "code": exam.code, "exam_date": exam.exam_date, "exam_date_note": exam.exam_date_note, "last_date": exam.last_date, "fee": exam.fee}
            declared = StreExam.objects.filter(results_published=True).order_by("-results_published_at").first()
            stre_result = declared.title if declared else None
        except Exception:  # noqa: BLE001 — STRE module optional
            stre = stre_result = None
        stre_notices = []
        try:
            from apps.stre.models import StreExam
            from apps.stre.placeholders import exam_values, fill
            from apps.stre.views import active_stre_notices, current_exam

            values = exam_values(current_exam() or StreExam.objects.order_by("-exam_date").first())
            stre_notices = [
                {"id": str(n.pk), "title": fill(n.title, values), "body": fill(n.body, values)[:400], "is_pinned": n.is_pinned, "publish_on": n.publish_on,
                 "attachment_url": f"/api/v1/stre/notice-files/{n.pk}/" if n.attachment else None}
                for n in active_stre_notices()[:8]
            ]
        except Exception:  # noqa: BLE001
            stre_notices = []
        return Response({"notices": data, "stre": stre, "stre_result": stre_result, "stre_notices": stre_notices})


class NoticeFileView(APIView):
    """Notice ki PDF: website (public) notice ho to koi bhi dekhe; warna usi school ke logged-in log."""

    authentication_classes = [OptionalCookieJWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [AtomicAnonRateThrottle]

    def get(self, request, notice_id):
        from django.http import FileResponse, Http404

        try:
            notice = Notice.objects.filter(pk=notice_id).first()
        except (ValueError, DjangoValidationError):
            notice = None
        if notice is None or not notice.attachment:
            raise Http404
        user = request.user
        allowed = notice.is_public or (
            user.is_authenticated and (user.role == Role.SUPER_ADMIN or user.school_id == notice.school_id)
        )
        if not allowed:
            raise Http404
        try:
            handle = notice.attachment.open("rb")
        except FileNotFoundError as exc:
            raise Http404 from exc
        name = notice.attachment.name.rsplit("/", 1)[-1]
        response = FileResponse(handle, content_type="application/pdf", as_attachment=request.query_params.get("download") == "1", filename=name)
        response["Cache-Control"] = "private, max-age=300"
        return response

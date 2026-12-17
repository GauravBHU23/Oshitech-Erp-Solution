from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import MethodNotAllowed, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.sessions import revoke_user_sessions
from apps.core.audit import log_action
from apps.core.permissions import RoleAccess
from apps.core.roles import ADMIN_ONLY, Role

from .models import AdmissionDocument, IDCard, ParentStudentLink, Student, StudentCertificate, StudentWithdrawal


class DocumentInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=AdmissionDocument.Kind.choices)
    reference = serializers.CharField(max_length=140)
    verified = serializers.BooleanField()


class WithdrawalInput(serializers.Serializer):
    left_on = serializers.DateField()
    reason = serializers.CharField(max_length=250)


class CertificateInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=StudentCertificate.Kind.choices)


def record_data(student):
    withdrawal = getattr(student, "withdrawal", None)
    return {
        "student_name": student.user.get_full_name(),
        "admission_no": student.admission_no,
        "documents": list(student.admission_documents.order_by("kind").values("kind", "reference", "verified")),
        "withdrawal": {"left_on": withdrawal.left_on, "reason": withdrawal.reason} if withdrawal else None,
        "certificates": list(student.certificates.order_by("-created_at").values("id", "number", "kind", "issued_on", "snapshot")),
    }


class StudentLifecycleView(APIView):
    permission_classes = [IsAuthenticated, RoleAccess]

    def get_allowed_roles(self, request):
        return ADMIN_ONLY

    def _students(self, request):
        students = Student.objects.all()
        if request.user.role != Role.SUPER_ADMIN:
            students = students.filter(school_id=request.user.school_id)
        return students

    def get(self, request, student_id, operation=None):
        if operation:
            raise MethodNotAllowed("GET")
        student = get_object_or_404(self._students(request).select_related("user", "withdrawal"), pk=student_id)
        return Response(record_data(student))

    @transaction.atomic
    def post(self, request, student_id, operation=None):
        if not operation:
            raise MethodNotAllowed("POST")
        student = get_object_or_404(self._students(request).select_for_update(), pk=student_id)
        if operation == "document":
            form = DocumentInput(data=request.data)
            form.is_valid(raise_exception=True)
            values = form.validated_data
            document, _ = AdmissionDocument.objects.update_or_create(student=student, kind=values["kind"], defaults={
                "school_id": student.school_id, "reference": values["reference"], "verified": values["verified"], "reviewed_by": request.user,
            })
            log_action(request, "admission_document_reviewed", document, {"kind": document.kind, "verified": document.verified})
        elif operation == "withdrawal":
            form = WithdrawalInput(data=request.data)
            form.is_valid(raise_exception=True)
            values = form.validated_data
            if values["left_on"] > timezone.localdate():
                raise ValidationError({"left_on": "Withdrawal date cannot be in the future."})
            if StudentWithdrawal.objects.filter(student=student).exists():
                raise ValidationError("This student already has a withdrawal record.")
            withdrawal = StudentWithdrawal.objects.create(student=student, school_id=student.school_id, recorded_by=request.user, **values)
            Student.objects.filter(pk=student.pk).update(is_active=False)
            type(student.user).objects.filter(pk=student.user_id).update(is_active=False)
            IDCard.objects.filter(student=student).update(is_revoked=True)
            ParentStudentLink.objects.filter(student=student).update(is_active=False)
            transaction.on_commit(lambda: revoke_user_sessions(student.user_id))
            log_action(request, "student_withdrawn", withdrawal, {"left_on": values["left_on"].isoformat()})
        elif operation == "certificate":
            form = CertificateInput(data=request.data)
            form.is_valid(raise_exception=True)
            kind = form.validated_data["kind"]
            withdrawal = StudentWithdrawal.objects.filter(student=student).first()
            if kind == StudentCertificate.Kind.TRANSFER and not withdrawal:
                raise ValidationError("Record the withdrawal before issuing a Transfer Certificate.")
            if kind == StudentCertificate.Kind.BONAFIDE and (withdrawal or not student.is_active):
                raise ValidationError("Bonafide certificates require an active student record.")
            if kind == StudentCertificate.Kind.TRANSFER and student.certificates.filter(kind=kind).exists():
                raise ValidationError("A Transfer Certificate has already been issued for this withdrawal.")
            today = timezone.localdate()
            certificate = StudentCertificate(
                student=student, school_id=student.school_id, kind=kind, issued_by=request.user, issued_on=today,
                snapshot={
                    "school": student.school.name, "school_address": student.school.address,
                    "student": student.user.get_full_name(), "admission_no": student.admission_no,
                    "class_level": student.class_level, "left_on": withdrawal.left_on.isoformat() if withdrawal else None,
                },
            )
            prefix = "TC" if kind == StudentCertificate.Kind.TRANSFER else "BC"
            certificate.number = f"{prefix}-{today.year}-{certificate.pk.hex[:20].upper()}"
            certificate.save()
            log_action(request, "student_certificate_issued", certificate, {"number": certificate.number, "kind": kind})
        else:
            raise ValidationError("Unknown student record operation.")
        student.refresh_from_db()
        return Response(record_data(student))

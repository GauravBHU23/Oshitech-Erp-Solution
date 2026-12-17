from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.academics.models import ClassRoom
from apps.core.audit import log_action
from apps.core.csv_export import csv_download
from apps.core.roles import ADMIN_ONLY, Role
from apps.core.student_parent_alerts import notify_absence_batch
from apps.core.viewsets import TenantModelViewSet
from apps.students.models import Student

from .models import Attendance
from .serializers import AttendanceMarkSerializer, AttendanceSerializer

READ_ROLES = [Role.SCHOOL_ADMIN, Role.TEACHER, Role.STUDENT]
MARK_ROLES = [Role.SCHOOL_ADMIN, Role.TEACHER]


def teacher_classrooms(user):
    return ClassRoom.objects.filter(
        Q(class_teacher__user=user) | Q(assignments__teacher__user=user)
    ).distinct()


class AttendanceViewSet(TenantModelViewSet):
    queryset = Attendance.objects.select_related("student__user", "classroom__course", "classroom__academic_year")
    serializer_class = AttendanceSerializer
    read_roles = READ_ROLES
    write_roles = ADMIN_ONLY
    action_roles = {"mark": MARK_ROLES, "summary": READ_ROLES, "monthly_csv": MARK_ROLES}
    http_method_names = ["get", "post", "delete", "head", "options"]
    filterset_fields = ["classroom", "student", "date", "status"]

    def create(self, request, *args, **kwargs):
        raise ValidationError("Use the mark action to record attendance for a class.")

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == Role.STUDENT:
            qs = qs.filter(student__user=user)
        elif user.role == Role.TEACHER:
            qs = qs.filter(classroom__in=teacher_classrooms(user))
        start, end = self._report_dates()
        if start:
            qs = qs.filter(date__gte=start)
        if end:
            qs = qs.filter(date__lte=end)
        return qs

    def _report_dates(self):
        try:
            return tuple(parse_date(self.request.query_params.get(field, "")) for field in ("from", "to"))
        except ValueError as exc:
            raise ValidationError("Use valid calendar dates.") from exc

    def _classroom_for(self, request, classroom_id):
        user = request.user
        qs = ClassRoom.objects.all()
        if user.role != Role.SUPER_ADMIN:
            qs = qs.filter(school_id=user.school_id)
        if user.role == Role.TEACHER:
            qs = teacher_classrooms(user).filter(school_id=user.school_id)
        return get_object_or_404(qs, pk=classroom_id)

    @action(detail=False, methods=["post"])
    def mark(self, request):
        serializer = AttendanceMarkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["date"] > timezone.localdate():
            raise ValidationError({"date": "Attendance cannot be marked for a future date."})
        classroom = self._classroom_for(request, data["classroom"])
        # If a client repeats a student in one payload, preserve the old
        # sequential behavior: the last entry wins, but write it only once.
        entries = {entry["student"]: entry for entry in data["entries"]}
        students = {
            s.pk: s for s in Student.objects.filter(classroom=classroom, pk__in=entries).select_related("user")
        }
        invalid = [str(student_id) for student_id in entries if student_id not in students]
        if invalid:
            raise ValidationError({"entries": "Some students are not placed in this classroom."})
        previous_statuses = dict(Attendance.objects.filter(
            student_id__in=entries, date=data["date"],
        ).values_list("student_id", "status"))
        rows = [
            Attendance(
                school_id=classroom.school_id,
                student=students[student_id],
                classroom=classroom,
                date=data["date"],
                status=entry["status"],
                remarks=entry.get("remarks", ""),
                marked_by=request.user,
            )
            for student_id, entry in entries.items()
        ]
        with transaction.atomic():
            Attendance.objects.bulk_create(
                rows,
                update_conflicts=True,
                unique_fields=["student", "date"],
                update_fields=["school", "classroom", "status", "remarks", "marked_by"],
            )
            notify_absence_batch([
                (students[student_id], data["date"])
                for student_id, entry in entries.items()
                if entry["status"] == Attendance.Status.ABSENT
                and previous_statuses.get(student_id) != Attendance.Status.ABSENT
            ])
        saved = len(rows)
        log_action(request, "attendance_marked", classroom, {"date": data["date"].isoformat(), "count": saved})
        return Response({"saved": saved, "detail": f"Attendance saved for {saved} students."})

    @action(detail=False, methods=["get"])
    def summary(self, request):
        return Response(self._summary_rows(request))

    @action(detail=False, methods=["get"], url_path="monthly-csv")
    def monthly_csv(self, request):
        start, end = self._report_dates()
        if not start or not end or start > end or (start.year, start.month) != (end.year, end.month):
            raise ValidationError("Select a valid date range within one month.")
        keys = ("admission_no", "roll_no", "student_name", "present", "absent", "late", "leave", "total", "percentage")
        rows = ([entry[key] for key in keys] for entry in self._summary_rows(request))
        return csv_download(f"attendance-{start:%Y-%m}.csv", ("Admission no.", "Roll no.", "Student", "Present", "Absent", "Late", "Leave", "Recorded days", "Attendance (%)"), rows)

    def _summary_rows(self, request):
        user = request.user
        qs = self.get_queryset()
        classroom_id = request.query_params.get("classroom")
        if user.role != Role.STUDENT:
            if not classroom_id:
                raise ValidationError({"classroom": "Select a classroom."})
            classroom = self._classroom_for(request, classroom_id)
            qs = qs.filter(classroom=classroom)
            students = Student.objects.filter(classroom=classroom).select_related("user")
        else:
            students = Student.objects.filter(user=user).select_related("user")
        counts = {
            row["student_id"]: row
            for row in qs.values("student_id").annotate(
                present=Count("pk", filter=Q(status=Attendance.Status.PRESENT)),
                absent=Count("pk", filter=Q(status=Attendance.Status.ABSENT)),
                late=Count("pk", filter=Q(status=Attendance.Status.LATE)),
                leave=Count("pk", filter=Q(status=Attendance.Status.LEAVE)),
            )
        }
        results = []
        for student in students:
            c = counts.get(student.pk, {})
            present, absent = c.get("present", 0), c.get("absent", 0)
            late, leave = c.get("late", 0), c.get("leave", 0)
            total = present + absent + late + leave
            attended = present + late
            results.append({
                "student": str(student.pk),
                "student_name": student.user.get_full_name(),
                "admission_no": student.admission_no,
                "roll_no": student.roll_no,
                "present": present,
                "absent": absent,
                "late": late,
                "leave": leave,
                "total": total,
                "percentage": round(attended * 100 / total, 1) if total else None,
            })
        return results

    def perform_destroy(self, instance):
        if self.request.user.role not in (Role.SUPER_ADMIN, Role.SCHOOL_ADMIN):
            raise PermissionDenied("Only an administrator can delete attendance records.")
        super().perform_destroy(instance)

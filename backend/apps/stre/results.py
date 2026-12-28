"""STRE result: marks entry (table / Excel), rank, publish, result email, merit certificate + QR verify."""
import csv
import datetime
import io
import re
import uuid
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import get_client_ip, log_action
from apps.core.throttles import AtomicAnonRateThrottle

from . import exam_engine, security
from .models import StreEmailLog, StreExam, StreRegistration, StreResult, class_level_label
from .views import IsStreAdmin

ABSENT_WORDS = {"ab", "absent", "a", "abs"}


def candidates(exam):
    """Jinke admit card issue hue, ya jinhone online exam diya — wahi exam me baithe."""
    return StreRegistration.objects.filter(exam=exam).filter(
        Q(status=StreRegistration.Status.ADMIT_CARD_ISSUED) | Q(exam_session__isnull=False)
    ).exclude(roll_no="").distinct().order_by("roll_no")


def recompute_ranks(exam):
    """Competition ranking: 95, 90, 90, 85 -> 1, 2, 2, 4. Absent / bina marks = rank nahi.
    Percentile = jitne % candidates is candidate ke marks ke barabar ya usse kam score kiye
    (ties ko aadha-aadha baant kar) — standard competitive-exam definition (JEE/CAT style)."""
    from .exam_engine import class_band_for_level
    results = list(StreResult.objects.filter(exam=exam).select_related("registration"))
    # Each class band writes a different paper, so ranks and percentiles are counted per band.
    bands = {}
    for r in results:
        if not r.is_absent and r.marks is not None:
            bands.setdefault(class_band_for_level(r.registration.class_level), []).append(r)
    ranks = {}
    percentiles = {}
    for group in bands.values():
        scored = sorted(group, key=lambda r: r.marks, reverse=True)
        total = len(scored)
        prev, rank = None, 0
        for position, r in enumerate(scored, start=1):
            if r.marks != prev:
                rank, prev = position, r.marks
            ranks[r.pk] = rank
        for r in scored:
            below = sum(1 for other in scored if other.marks < r.marks)
            equal = sum(1 for other in scored if other.marks == r.marks)
            percentiles[r.pk] = round((below + Decimal(equal) / 2) / total * 100, 2) if total else None
    changed = []
    for r in results:
        new_rank = ranks.get(r.pk)
        new_percentile = percentiles.get(r.pk)
        if r.rank != new_rank or r.percentile != new_percentile:
            r.rank = new_rank
            r.percentile = new_percentile
            changed.append(r)
    StreResult.objects.bulk_update(changed, ["rank", "percentile"])


def _parse_marks(raw, total):
    """'78' / '78.5' / 'AB' -> (marks, absent, error)."""
    text = str(raw if raw is not None else "").strip()
    if text == "":
        return None, False, None
    if text.lower() in ABSENT_WORDS:
        return None, True, None
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None, False, "Marks must be a number, or AB for absent."
    if value < 0 or value > total:
        return None, False, f"Marks must be between 0 and {total}."
    return value.quantize(Decimal("0.01")), False, None


def apply_rows(exam, rows):
    """rows: [{roll_no, marks, absent}] -> (saved_count, errors). Sab sahi ho tabhi save."""
    by_roll = {r.roll_no.upper(): r for r in candidates(exam)}
    errors, clean, seen = [], [], set()
    for i, row in enumerate(rows, start=1):
        line = row.get("line", i)
        roll = str(row.get("roll_no", "")).strip().upper()
        if roll.endswith(".0"):
            roll = roll[:-2]
        reg = by_roll.get(roll)
        if not roll:
            continue
        if reg is None:
            errors.append({"line": line, "roll_no": roll, "error": "Roll number not found among candidates with an admit card."})
            continue
        if roll in seen:
            errors.append({"line": line, "roll_no": roll, "error": "Repeated roll number."})
            continue
        seen.add(roll)
        marks, absent, err = _parse_marks(row.get("marks"), exam.total_marks)
        if str(row.get("absent", "")).strip().lower() in ("1", "true", "yes", "y", "ab", "absent"):
            marks, absent, err = None, True, None
        if err:
            errors.append({"line": line, "roll_no": roll, "error": err})
            continue
        clean.append((reg, marks, absent))
    if errors:
        return 0, errors
    with transaction.atomic():
        for reg, marks, absent in clean:
            StreResult.objects.update_or_create(registration=reg, defaults={"exam": exam, "marks": marks, "is_absent": absent})
        recompute_ranks(exam)
    return len(clean), []


BAND_LABELS = {"3-5": "Classes 3–5", "6-8": "Classes 6–8", "9-12": "Classes 9–12", "higher": "Graduation / PG"}


def band_label(class_level):
    from .exam_engine import class_band_for_level
    return BAND_LABELS.get(class_band_for_level(class_level), "")


def _band_candidates(res):
    """Candidates with marks in the same class band: ranks are counted within the band."""
    from .exam_engine import class_band_for_level
    band = class_band_for_level(res.registration.class_level)
    levels = StreResult.objects.filter(exam=res.exam, is_absent=False, marks__isnull=False).values_list("registration__class_level", flat=True)
    return sum(1 for level in levels if class_band_for_level(level) == band)


def result_payload(res, full=True):
    reg, exam = res.registration, res.exam
    data = {
        "roll_no": reg.roll_no, "registration_no": reg.registration_no, "full_name": reg.full_name,
        "exam_title": exam.title, "exam_date": exam.exam_date, "total_marks": exam.total_marks,
        "marks": None if res.marks is None else float(res.marks), "is_absent": res.is_absent,
        "rank": res.rank, "percentile": None if res.percentile is None else float(res.percentile), "percentage": res.percentage, "award": res.award,
        "correct_answers": res.correct_answers, "wrong_answers": res.wrong_answers,
        "unanswered_answers": res.unanswered_answers,
        "accuracy": None if res.accuracy is None else float(res.accuracy),
        "candidates": _band_candidates(res),
        "class_band": band_label(reg.class_level),
    }
    if full:
        from . import exam_engine
        from .result_review import objection_number

        objected = {objection_number(t) for t in reg.support_tickets.values_list("subject", flat=True)} - {None}
        data.update({
            "father_name": reg.father_name, "school_name": reg.school_name, "class_level": reg.class_level, "subject": reg.subject,
            "certificate_code": res.certificate_code if res.award else "",
            "published_at": exam.results_published_at,
            "review": exam_engine.result_review(reg, objected),
        })
    return data


# ---------------------------------------------------------------- admin


class _ExamMixin:
    def exam(self, request):
        exam_id = request.query_params.get("exam") or request.data.get("exam")
        try:
            return get_object_or_404(StreExam, pk=exam_id)
        except (ValueError, Exception) as exc:  # noqa: BLE001 — galat UUID
            if hasattr(exc, "status_code"):
                raise
            raise ValidationError({"exam": "Select an exam."}) from exc


class ResultListView(_ExamMixin, APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]

    def get(self, request):
        exam = self.exam(request)
        results = {r.registration_id: r for r in StreResult.objects.filter(exam=exam)}
        rows = []
        for reg in candidates(exam):
            r = results.get(reg.pk)
            rows.append({
                "registration": str(reg.pk), "roll_no": reg.roll_no, "full_name": reg.full_name, "class_level": reg.class_level,
                "school_name": reg.school_name, "subject": reg.subject,
                "marks": None if not r or r.marks is None else float(r.marks), "is_absent": bool(r and r.is_absent),
                "rank": r.rank if r else None, "percentile": None if not r or r.percentile is None else float(r.percentile), "award": r.award if r else "",
            })
        entered = sum(1 for x in rows if x["marks"] is not None or x["is_absent"])
        return Response({
            "exam": {"id": str(exam.pk), "title": exam.title, "total_marks": exam.total_marks, "merit_count": exam.merit_count,
                     "results_published": exam.results_published, "results_published_at": exam.results_published_at},
            "summary": {"candidates": len(rows), "entered": entered, "pending": len(rows) - entered,
                        "absent": sum(1 for x in rows if x["is_absent"])},
            "rows": rows,
        })


class ResultSaveView(_ExamMixin, APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]

    def post(self, request):
        exam = self.exam(request)
        rows = request.data.get("rows")
        if not isinstance(rows, list):
            raise ValidationError({"rows": "Send the marks list."})
        saved, errors = apply_rows(exam, rows)
        if errors:
            return Response({"detail": f"{len(errors)} row(s) have problems. Nothing was saved.", "errors": errors}, status=400)
        log_action(request, "stre_results_saved", request.user, {"exam": exam.code, "rows": saved})
        return Response({"saved": saved, "detail": f"Marks saved for {saved} candidate(s)."})


class ResultDeleteView(APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]

    def delete(self, request, registration_id):
        result = get_object_or_404(StreResult.objects.select_related("registration", "exam"), registration_id=registration_id)
        log_action(request, "stre_result_deleted", result.registration, {"exam": result.exam.code, "registration_no": result.registration.registration_no})
        exam = result.exam
        with transaction.atomic():
            result.delete()
            recompute_ranks(exam)
        return Response(status=204)


def _read_table(upload):
    name = (upload.name or "").lower()
    raw = upload.read()
    if upload.size > 5 * 1024 * 1024:
        raise ValidationError({"file": "File is too large (max 5 MB)."})
    if name.endswith(".xlsx"):
        try:
            from openpyxl import load_workbook
            sheet = load_workbook(io.BytesIO(raw), read_only=True, data_only=True).worksheets[0]
            return [list(r) for r in sheet.iter_rows(values_only=True)]
        except Exception as exc:  # noqa: BLE001
            raise ValidationError({"file": "This Excel file could not be read. Save it as .xlsx and try again."}) from exc
    if name.endswith(".csv"):
        for enc in ("utf-8-sig", "cp1252"):
            try:
                return list(csv.reader(io.StringIO(raw.decode(enc))))
            except UnicodeDecodeError:
                continue
    raise ValidationError({"file": "Upload the Excel (.xlsx) or CSV marks file."})


class ResultUploadView(_ExamMixin, APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]

    def post(self, request):
        exam = self.exam(request)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Choose the marks file."})
        table = _read_table(upload)
        norm = lambda c: re.sub(r"[^a-z]", "", str(c or "").lower())  # noqa: E731
        header_idx = next((i for i, r in enumerate(table[:10]) if any(norm(c) in ("rollno", "roll", "rollnumber") for c in r)), None)
        if header_idx is None:
            raise ValidationError({"file": "Header row with “Roll no” and “Marks” columns not found. Use the template."})
        header = [norm(c) for c in table[header_idx]]
        col = lambda *names: next((i for i, h in enumerate(header) if any(h == n or h.startswith(n) for n in names)), None)  # noqa: E731
        roll_i, marks_i, absent_i = col("rollno", "roll", "rollnumber"), col("marks", "marksobtained", "score"), col("absent")
        if marks_i is None:
            raise ValidationError({"file": "“Marks” column not found."})
        rows = []
        for line, r in enumerate(table[header_idx + 1:], start=header_idx + 2):
            get = lambda i: (r[i] if i is not None and i < len(r) else "")  # noqa: E731
            if not any(str(c or "").strip() for c in r):
                continue
            value = get(roll_i)
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            rows.append({"line": line, "roll_no": value, "marks": get(marks_i), "absent": get(absent_i)})
        saved, errors = apply_rows(exam, rows)
        if errors:
            return Response({"detail": f"{len(errors)} row(s) have problems. Nothing was saved.", "errors": errors[:300]}, status=400)
        log_action(request, "stre_results_uploaded", request.user, {"exam": exam.code, "rows": saved, "file": upload.name})
        return Response({"saved": saved, "detail": f"Marks uploaded for {saved} candidate(s)."})


class ResultTemplateView(_ExamMixin, APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]

    def get(self, request):
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        exam = self.exam(request)
        existing = {r.registration_id: r for r in StreResult.objects.filter(exam=exam)}
        wb = Workbook()
        ws = wb.active
        ws.title = "Marks"
        ws.append(["Roll no", "Name", "Class", "School", f"Marks (out of {exam.total_marks})", "Absent (write AB)"])
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="4F46E5")
        for reg in candidates(exam):
            r = existing.get(reg.pk)
            ws.append([reg.roll_no, reg.full_name, class_level_label(reg.class_level), reg.school_name,
                       None if not r or r.marks is None else float(r.marks), "AB" if r and r.is_absent else ""])
        for letter, width in zip("ABCDEF", (14, 28, 8, 32, 20, 18)):
            ws.column_dimensions[letter].width = width
        ws.freeze_panes = "A2"
        buf = io.BytesIO()
        wb.save(buf)
        response = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = f'attachment; filename="{exam.code}-marks.xlsx"'
        return response


class ResultPublishView(_ExamMixin, APIView):
    """Publish / unpublish. Publish par rank dobara + (chaho to) sabko result email."""

    permission_classes = [IsAuthenticated, IsStreAdmin]

    def post(self, request):
        from .views import run_email_job

        exam = self.exam(request)
        publish = str(request.data.get("publish", "true")).lower() in ("1", "true", "yes")
        if publish:
            pool = candidates(exam)
            total = pool.count()
            done = StreResult.objects.filter(exam=exam, registration__in=pool).filter(Q(is_absent=True) | Q(marks__isnull=False)).count()
            if total == 0:
                raise ValidationError({"detail": "Enter marks before publishing the result."})
            if done < total:
                raise ValidationError({"detail": f"Marks are missing for {total - done} of {total} candidates. Enter marks (or mark absent) for every candidate, then publish the result."})
            recompute_ranks(exam)
        exam.results_published = publish
        exam.results_published_at = timezone.now() if publish else None
        exam.save(update_fields=["results_published", "results_published_at", "updated_at"])
        queued = 0
        if publish and str(request.data.get("email", "true")).lower() in ("1", "true", "yes"):
            batch = uuid.uuid4()
            regs = [r.registration for r in StreResult.objects.select_related("registration").filter(exam=exam)]
            logs = StreEmailLog.objects.bulk_create([
                StreEmailLog(registration=reg, kind=StreEmailLog.Kind.RESULT, to_email=reg.email, batch=batch) for reg in regs
            ])
            run_email_job([log.pk for log in logs])
            queued = len(logs)
        log_action(request, "stre_results_published" if publish else "stre_results_unpublished", request.user, {"exam": exam.code, "emails": queued})
        if not publish:
            return Response({"detail": "Result hidden from candidates.", "results_published": False})
        return Response({"detail": f"Result published.{f' Result email is being sent to {queued} candidate(s).' if queued else ''}", "results_published": True, "emails": queued})


class ResultExportView(_ExamMixin, APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]

    def get(self, request):
        exam = self.exam(request)
        out = io.StringIO()
        out.write("﻿")
        w = csv.writer(out)
        w.writerow(["Rank", "Roll no", "Name", "Father's name", "Class", "School", "Subject", f"Marks / {exam.total_marks}", "Percentage", "Certificate", "Mobile", "Email"])
        rows = StreResult.objects.select_related("registration", "exam").filter(exam=exam)
        for r in sorted(rows, key=lambda x: (x.rank is None, x.rank or 0, x.registration.roll_no)):
            reg = r.registration
            w.writerow([r.rank or ("AB" if r.is_absent else "—"), reg.roll_no, reg.full_name, reg.father_name, class_level_label(reg.class_level), reg.school_name, reg.subject,
                        "AB" if r.is_absent else (r.marks if r.marks is not None else ""), r.percentage or "", r.award, reg.mobile, reg.email])
        response = HttpResponse(out.getvalue(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{exam.code}-merit-list.csv"'
        return response


# ---------------------------------------------------------------- public (candidate)


class ResultThrottle(AtomicAnonRateThrottle):
    scope = "stre"


def _published_result(reg):
    if not reg.exam.results_published:
        raise ValidationError({"detail": "Results have not been declared yet. You will get an email when they are out."})
    res = StreResult.objects.select_related("registration", "exam").filter(registration=reg).first()
    if res is None:
        raise ValidationError({"detail": "No result found for this roll number. Contact the exam cell if you appeared in the exam."})
    return res


class PublicResultView(APIView):
    """Roll no + date of birth + captcha se, ya POST body token se result."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ResultThrottle]

    def post(self, request):
        token = str(request.data.get("token", ""))
        if token:
            reg = get_object_or_404(StreRegistration.objects.select_related("exam"), access_token=token)
            return Response(result_payload(_published_result(reg)))
        security.check_captcha_and_turnstile(
            request.data.get("captcha_id"), request.data.get("captcha"),
            request.data.get("turnstile_token"), get_client_ip(request),
        )
        roll = str(request.data.get("roll_no", "")).strip().upper()
        try:
            dob = datetime.date.fromisoformat(str(request.data.get("date_of_birth", "")).strip())
        except ValueError:
            raise ValidationError({"date_of_birth": "Enter your date of birth."})
        reg = StreRegistration.objects.select_related("exam").filter(roll_no=roll, date_of_birth=dob).first()
        if reg is None:
            raise ValidationError({"detail": "No candidate found with this roll number and date of birth."})
        return Response(result_payload(_published_result(reg)))


class ResultObjectionView(APIView):
    """After results: the candidate disputes the answer key for one question. Saved as a support
    ticket for the exam cell; if accepted, the admin fixes the question and re-grades."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ResultThrottle]

    def post(self, request):
        from .models import StreSupportTicket
        from .result_review import OBJECTION_PREFIX, objection_number

        token = str(request.data.get("token", "")).strip()
        if token:
            reg = get_object_or_404(StreRegistration.objects.select_related("exam"), access_token=token)
        else:
            roll = str(request.data.get("roll_no", "")).strip().upper()
            try:
                dob = datetime.date.fromisoformat(str(request.data.get("date_of_birth", "")).strip())
            except ValueError:
                raise ValidationError({"date_of_birth": "Enter your date of birth."})
            reg = StreRegistration.objects.select_related("exam").filter(roll_no=roll, date_of_birth=dob).first()
            if reg is None:
                raise ValidationError({"detail": "No candidate found with this roll number and date of birth."})
        _published_result(reg)
        try:
            number = int(request.data.get("question_number"))
        except (TypeError, ValueError):
            raise ValidationError({"question_number": "Choose the question."})
        reason = str(request.data.get("reason", "")).strip()
        if len(reason) < 10:
            raise ValidationError({"reason": "Write at least 10 characters: why do you think the answer is wrong?"})
        review = exam_engine.result_review(reg)
        if review is None:
            raise ValidationError({"detail": "Answer-key objections are only for the online exam."})
        if not 1 <= number <= len(review["questions"]):
            raise ValidationError({"question_number": "Choose a question from your paper."})
        existing = [objection_number(t) for t in reg.support_tickets.values_list("subject", flat=True)]
        if number in existing:
            raise ValidationError({"detail": f"You have already sent an objection for question {number}."})
        if sum(1 for n in existing if n is not None) >= 10:
            raise ValidationError({"detail": "You can send up to 10 answer-key objections."})
        q = review["questions"][number - 1]
        options = "\n".join(f"{o['letter']}. {o['text']}" for o in q["options"])
        ticket = StreSupportTicket.objects.create(
            registration=reg, registration_no=reg.registration_no, name=reg.full_name, email=reg.email, mobile=reg.mobile,
            category=StreSupportTicket.Category.OTHER,
            subject=f"{OBJECTION_PREFIX}{number} ({q['section']})"[:160],
            message=(f"Roll no: {reg.roll_no}\nQuestion {number}: {q['text']}\n{options}\n"
                     f"Answer key: {q['correct_answer'] or '-'} · Candidate's answer: {q['your_answer'] or 'not answered'}\n\n"
                     f"Candidate's reason:\n{reason[:1500]}")[:3000],
        )
        return Response({"ticket_no": ticket.ticket_no, "detail": f"Objection {ticket.ticket_no} received. The exam cell will review it and reply on {reg.email}."}, status=201)


class ResultRegradeView(_ExamMixin, APIView):
    """Re-score all online attempts with the current answer key, then recompute ranks."""

    permission_classes = [IsAuthenticated, IsStreAdmin]

    def post(self, request):
        exam = self.exam(request)
        count = exam_engine.regrade_exam(exam)
        recompute_ranks(exam)
        log_action(request, "stre_results_regraded", request.user, {"exam": exam.code, "attempts": count})
        return Response({"regraded": count, "detail": f"{count} online attempt(s) re-scored with the current answer key. Ranks updated."})


class CertificateVerifyView(APIView):
    """Certificate ke QR se: asli hai ya nahi (sirf naam, exam, award, rank)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ResultThrottle]

    def get(self, request, code):
        res = StreResult.objects.select_related("registration", "exam").filter(certificate_code=str(code).upper(), exam__results_published=True).first()
        if res is None or not res.award:
            return Response({"valid": False}, status=404)
        return Response({"valid": True, **result_payload(res, full=False), "certificate_code": res.certificate_code, "award": res.award})

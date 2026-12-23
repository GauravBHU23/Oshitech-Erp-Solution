"""PDF documents for STRE candidates."""
from datetime import datetime as _datetime
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF
from reportlab.pdfbase.pdfmetrics import stringWidth

from .models import class_level_label


INDIGO = colors.HexColor("#312e81")
VIOLET = colors.HexColor("#4f46e5")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748b")
LINE = colors.HexColor("#cbd5e1")
PALE = colors.HexColor("#f1f5f9")

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo-oshitech.png"


def _draw_logo(pdf, cx, cy, radius):
    """OSHITECH round seal on a white disc, used in every PDF header."""
    pdf.setFillColor(colors.white)
    pdf.circle(cx, cy, radius + 2, fill=1, stroke=0)
    if LOGO_PATH.is_file():
        pdf.drawImage(str(LOGO_PATH), cx - radius, cy - radius, 2 * radius, 2 * radius, mask="auto")


def _text(value):
    """Keep built-in PDF font encoding safe for candidate-entered text."""
    return str(value or "").encode("cp1252", "replace").decode("cp1252")


def _wrap(value, font, size, width):
    words = _text(value).split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and stringWidth(candidate, font, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _draw_wrapped(pdf, value, x, y, width, *, font="Helvetica", size=9, leading=12, max_lines=3):
    pdf.setFont(font, size)
    for line in _wrap(value, font, size, width)[:max_lines]:
        pdf.drawString(x, y, line)
        y -= leading
    return y


def _draw_image(pdf, field, x, y, width, height):
    if not field:
        return
    with field.open("rb") as image_file:
        pdf.drawImage(ImageReader(image_file), x, y, width, height, preserveAspectRatio=True, anchor="c", mask="auto")


def create_admit_card_pdf(registration, site_url):
    """Render a one-page, downloadable STRE admit card PDF."""
    exam = registration.exam
    buffer = BytesIO()
    page_width, page_height = A4
    pdf = canvas.Canvas(buffer, pagesize=A4, pageCompression=1)
    pdf.setTitle(f"STRE Admit Card - {registration.roll_no}")
    pdf.setAuthor("STRE Exam Cell")

    margin = 38
    content_width = page_width - 2 * margin

    pdf.setFillColor(INDIGO)
    pdf.rect(0, page_height - 105, page_width, 105, fill=1, stroke=0)
    _draw_logo(pdf, margin + 30, page_height - 52, 30)
    pdf.setFillColor(colors.HexColor("#c7d2fe"))
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawCentredString(page_width / 2, page_height - 32, "STUDENT TALENT RECOGNITION EXAM")
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 19)
    pdf.drawCentredString(page_width / 2, page_height - 58, _text(exam.title).upper())
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(page_width / 2, page_height - 77, f"ADMIT CARD  |  {_text(exam.code)}")
    pdf.setStrokeColor(colors.HexColor("#f59e0b"))
    pdf.setLineWidth(3)
    pdf.line(0, page_height - 105, page_width, page_height - 105)

    y = page_height - 132
    pdf.setFillColor(PALE)
    pdf.setStrokeColor(LINE)
    pdf.roundRect(margin, y - 54, content_width, 54, 9, fill=1, stroke=1)
    pdf.setFillColor(VIOLET)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margin + 14, y - 18, "ROLL NUMBER")
    pdf.setFillColor(INDIGO)
    pdf.setFont("Helvetica-Bold", 21)
    pdf.drawString(margin + 14, y - 43, _text(registration.roll_no))
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawRightString(page_width - margin - 14, y - 18, "REGISTRATION NUMBER")
    pdf.setFillColor(SLATE)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawRightString(page_width - margin - 14, y - 40, _text(registration.registration_no))
    y -= 70

    pdf.setFillColor(VIOLET)
    pdf.rect(margin, y - 18, 3, 18, fill=1, stroke=0)
    pdf.setFillColor(INDIGO)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(margin + 9, y - 13, "CANDIDATE DETAILS")

    photo_width, photo_height = 78, 100
    photo_x, photo_y = page_width - margin - photo_width, y - 132
    pdf.setStrokeColor(LINE)
    pdf.setFillColor(colors.white)
    pdf.roundRect(photo_x, photo_y, photo_width, photo_height, 4, fill=1, stroke=1)
    _draw_image(pdf, registration.photo, photo_x + 3, photo_y + 3, photo_width - 6, photo_height - 6)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7)
    pdf.drawCentredString(photo_x + photo_width / 2, photo_y - 10, "CANDIDATE PHOTO")

    fields = [
        ("Candidate name", registration.full_name),
        ("Father's name", registration.father_name),
        ("Subject", registration.subject),
        ("Class / Qualification", class_level_label(registration.class_level) or "—"),
        ("School / College", registration.school_name or "—"),
        ("Aadhaar", f"XXXX XXXX {registration.aadhaar_last4}" if registration.aadhaar_last4 else "—"),
        ("Mobile", registration.mobile),
        ("Email", registration.email),
    ]
    details_x = margin
    details_width = content_width - photo_width - 16
    col_gap = 12
    col_width = (details_width - col_gap) / 2
    field_height = 31
    for index, (label, value) in enumerate(fields):
        row, col = divmod(index, 2)
        x = details_x + col * (col_width + col_gap)
        top = y - 25 - row * field_height
        pdf.setStrokeColor(LINE)
        pdf.line(x, top - 22, x + col_width, top - 22)
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(x, top - 8, _text(label).upper())
        pdf.setFillColor(SLATE)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(x, top - 19, _text(value)[:55])

    y -= 154
    pdf.setFillColor(VIOLET)
    pdf.rect(margin, y - 18, 3, 18, fill=1, stroke=0)
    pdf.setFillColor(INDIGO)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(margin + 9, y - 13, "EXAM SCHEDULE")
    y -= 28

    slot = registration.slot
    exam_date = exam.exam_date.strftime("%d %b %Y")
    reporting_time = (slot.reporting_time if slot else None) or exam.reporting_time
    reporting = reporting_time.strftime("%I:%M %p") if reporting_time else "—"
    schedule = [
        ("EXAM DATE", exam_date),
        ("EXAM TIME", (slot.slot_time if slot else "") or exam.exam_time or "—"),
        ("REPORTING TIME", reporting),
        ("EXAM CODE", f"{exam.code} ({slot.label})" if slot else exam.code),
    ]
    cell_gap = 8
    cell_width = (content_width - 3 * cell_gap) / 4
    for index, (label, value) in enumerate(schedule):
        x = margin + index * (cell_width + cell_gap)
        pdf.setFillColor(PALE)
        pdf.setStrokeColor(LINE)
        pdf.roundRect(x, y - 43, cell_width, 43, 5, fill=1, stroke=1)
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(x + 8, y - 15, label)
        pdf.setFillColor(SLATE)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(x + 8, y - 31, _text(value)[:24])
    y -= 56

    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margin, y, "EXAM CENTRE / VENUE")
    y -= 8
    y = _draw_wrapped(pdf, exam.venue or "Will be announced", margin, y, content_width, font="Helvetica-Bold", size=10, leading=13, max_lines=2) - 8
    pdf.setStrokeColor(LINE)
    pdf.line(margin, y, page_width - margin, y)
    y -= 18

    pdf.setFillColor(INDIGO)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(margin, y, "IMPORTANT INSTRUCTIONS")
    y -= 14
    instructions = exam.instructions.splitlines() if exam.instructions else [
        "Bring this admit card and a photo ID (Aadhaar / school ID).",
        "Reach the centre before the reporting time.",
        "Mobile phones, calculators and smart watches are not allowed.",
    ]
    for index, instruction in enumerate(instructions[:5], start=1):
        pdf.setFillColor(VIOLET)
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(margin + 2, y, f"{index}.")
        pdf.setFillColor(SLATE)
        y = _draw_wrapped(pdf, instruction, margin + 18, y, content_width - 18, size=8, leading=10, max_lines=2) - 2

    sig_y = 72
    sig_width = 88
    _draw_image(pdf, registration.signature, margin + 15, sig_y + 10, sig_width, 24)
    pdf.setStrokeColor(SLATE)
    pdf.line(margin, sig_y + 8, margin + 120, sig_y + 8)
    pdf.line(page_width - margin - 120, sig_y + 8, page_width - margin, sig_y + 8)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 8)
    pdf.drawCentredString(margin + 60, sig_y - 4, "Candidate signature")
    pdf.drawCentredString(page_width - margin - 60, sig_y - 4, "Invigilator signature")

    qr = QrCodeWidget(f"{site_url.rstrip('/')}/stre/verify/{registration.roll_no}")
    bounds = qr.getBounds()
    qr_size = 58
    drawing = Drawing(qr_size, qr_size, transform=[
        qr_size / (bounds[2] - bounds[0]), 0, 0,
        qr_size / (bounds[3] - bounds[1]), 0, 0,
    ])
    drawing.add(qr)
    renderPDF.draw(drawing, pdf, page_width - margin - qr_size, 30)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6)
    pdf.drawCentredString(page_width - margin - qr_size / 2, 22, "SCAN TO VERIFY")
    pdf.setStrokeColor(LINE)
    pdf.line(margin, 28, page_width - margin - qr_size - 10, 28)
    pdf.setFont("Helvetica", 7)
    pdf.drawString(margin, 16, f"Issued {(registration.admit_card_issued_at or _datetime.now()):%d %b %Y} | Computer-generated admit card")

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def create_attendance_sheet_pdf(exam, rows, counts, mode="all"):
    """Create a printable exam-day register in landscape A4 format."""
    buffer = BytesIO()
    page_width, page_height = landscape(A4)
    pdf = canvas.Canvas(buffer, pagesize=(page_width, page_height), pageCompression=1)
    title = "Offline Attendance Register" if mode == "offline" else "STRE Exam Attendance Register"
    pdf.setTitle(f"{exam.code} - {title}")
    pdf.setAuthor("STRE Exam Cell")
    margin = 24
    widths = [28, 78, 58, 120, 130, 70, 82, 50, 78, 100]
    headers = ["#", "Reg. no.", "Roll no.", "Candidate", "School / college", "Class / slot", "Subject", "Mode", "Attendance", "Signature"]

    def start_page(page_no):
        pdf.setFillColor(INDIGO)
        pdf.rect(0, page_height - 86, page_width, 86, fill=1, stroke=0)
        _draw_logo(pdf, margin + 26, page_height - 43, 26)
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 20)
        pdf.drawString(margin + 62, page_height - 34, _text(exam.title))
        pdf.setFillColor(colors.HexColor("#c7d2fe"))
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(margin + 62, page_height - 57, f"{title.upper()}  |  {_text(exam.code)}  |  EXAM DATE {exam.exam_date:%d %b %Y}")

        metrics = [("APPLICATIONS", counts.get("total", 0), INDIGO), ("ELIGIBLE", counts.get("eligible", 0), VIOLET),
                   ("ONLINE", counts.get("online", 0), colors.HexColor("#0369a1")), ("OFFLINE", counts.get("offline", 0), colors.HexColor("#b45309")),
                   ("PRESENT", counts.get("present", 0), colors.HexColor("#047857")), ("ABSENT", counts.get("absent", 0), colors.HexColor("#b91c1c")),
                   ("NOT MARKED", counts.get("pending", 0), MUTED)]
        gap = 5
        card_width = (sum(widths) - gap * (len(metrics) - 1)) / len(metrics)
        card_y = page_height - 142
        for metric_index, (caption, value, accent) in enumerate(metrics):
            x = margin + metric_index * (card_width + gap)
            pdf.setFillColor(colors.HexColor("#f8fafc"))
            pdf.setStrokeColor(LINE)
            pdf.roundRect(x, card_y, card_width, 40, 6, fill=1, stroke=1)
            pdf.setFillColor(accent)
            pdf.roundRect(x, card_y, 3, 40, 1, fill=1, stroke=0)
            pdf.setFont("Helvetica-Bold", 7)
            pdf.drawString(x + 9, card_y + 26, caption)
            pdf.setFont("Helvetica-Bold", 14)
            pdf.drawString(x + 9, card_y + 8, str(value))

        detail_y = page_height - 173
        pdf.setFillColor(colors.HexColor("#eef2ff"))
        pdf.roundRect(margin, detail_y, sum(widths), 25, 5, fill=1, stroke=0)
        pdf.setFillColor(INDIGO)
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(margin + 9, detail_y + 15, "VENUE")
        pdf.setFillColor(SLATE)
        pdf.setFont("Helvetica", 8)
        venue = _text(exam.venue or "As mentioned on the admit card")
        while venue and stringWidth(venue, "Helvetica", 8) > sum(widths) * .68:
            venue = venue[:-2] + "..."
        pdf.drawString(margin + 9, detail_y + 5, venue)
        pdf.setFillColor(INDIGO)
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawRightString(margin + sum(widths) - 115, detail_y + 15, "REPORTING")
        pdf.setFillColor(SLATE)
        pdf.setFont("Helvetica", 8)
        reporting = exam.reporting_time.strftime("%I:%M %p") if exam.reporting_time else (exam.exam_time or "See admit card")
        pdf.drawRightString(margin + sum(widths) - 9, detail_y + 5, _text(reporting))
        y = page_height - 198
        x = margin
        pdf.setFillColor(PALE)
        pdf.roundRect(margin, y - 17, sum(widths), 20, 4, fill=1, stroke=0)
        pdf.setFillColor(INDIGO)
        pdf.setFont("Helvetica-Bold", 8)
        for label, width in zip(headers, widths):
            font_size = 7 if stringWidth(label, "Helvetica-Bold", 7) <= width - 7 else 6
            pdf.setFont("Helvetica-Bold", font_size)
            pdf.drawString(x + 4, y - 10, _text(label))
            pdf.setStrokeColor(colors.HexColor("#dbe3ef"))
            pdf.line(x, y - 17, x, y + 3)
            x += width
        pdf.setFont("Helvetica", 8)
        return y - 24

    y = start_page(1)
    row_height = 32
    for index, row in enumerate(rows, start=1):
        if y - row_height < 34:
            pdf.setFillColor(MUTED)
            pdf.setFont("Helvetica", 7)
            pdf.drawRightString(page_width - margin, 17, "STRE Exam Cell")
            pdf.showPage()
            y = start_page(index)
        if index % 2 == 0:
            pdf.setFillColor(colors.HexColor("#f8fafc"))
            pdf.rect(margin, y - 5, sum(widths), row_height, fill=1, stroke=0)
        class_slot = " / ".join(value for value in (str(row.get("class_level") or ""), str(row.get("slot") or "")) if value) or "-"
        values = [index, row.get("registration_no"), row.get("roll_no") or "-", row.get("name"), row.get("school_name") or "-", class_slot, row.get("subject"), str(row.get("exam_mode", "")).upper(), str(row.get("attendance", "pending")).upper(), ""]
        x = margin
        for col, (value, width) in enumerate(zip(values, widths)):
            text = _text(value)
            max_width = width - 7
            while text and stringWidth(text, "Helvetica", 7) > max_width:
                text = text[:-2] + "…"
            status_color = {"PRESENT": colors.HexColor("#047857"), "ABSENT": colors.HexColor("#b91c1c")}.get(str(row.get("attendance", "pending")).upper(), SLATE)
            pdf.setFillColor(status_color if col == 8 else SLATE)
            pdf.setFont("Helvetica-Bold" if col in (0, 3, 8) else "Helvetica", 8)
            pdf.drawString(x + 5, y - 13, text)
            if col == 9:
                pdf.setStrokeColor(colors.HexColor("#94a3b8"))
                pdf.line(x + 5, y - 25, x + width - 8, y - 25)
            x += width
        pdf.setStrokeColor(LINE)
        x = margin
        for width in widths[:-1]:
            x += width
            pdf.setStrokeColor(colors.HexColor("#e2e8f0"))
            pdf.line(x, y - row_height + 2, x, y - 5)
        pdf.setStrokeColor(LINE)
        pdf.line(margin, y - row_height + 2, margin + sum(widths), y - row_height + 2)
        y -= row_height
    if not rows:
        pdf.setFillColor(MUTED)
        pdf.drawString(margin + 3, y + 4, "No candidates in this attendance sheet.")
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7)
    pdf.drawString(margin, 17, f"Generated by STRE Exam Cell | {len(rows)} candidate(s)")
    pdf.drawRightString(page_width - margin, 17, f"Page {pdf.getPageNumber()}  |  Candidate signature confirms attendance")
    pdf.save()
    return buffer.getvalue()


def create_question_paper_pdf(exam, questions):
    """Offline candidates' question-paper preview PDF — same question bank the online
    exam serves, text + options only (never is_correct), for study/practice before the
    physical exam-centre paper. questions is an iterable of StreQuestion with
    .options prefetched in display order."""
    buffer = BytesIO()
    page_width, page_height = A4
    pdf = canvas.Canvas(buffer, pagesize=A4, pageCompression=1)
    pdf.setTitle(f"STRE Question Paper - {exam.code}")
    pdf.setAuthor("STRE Exam Cell")

    margin = 42
    content_width = page_width - 2 * margin
    option_labels = ["A", "B", "C", "D", "E", "F"]

    def draw_header():
        pdf.setFillColor(INDIGO)
        pdf.rect(0, page_height - 80, page_width, 80, fill=1, stroke=0)
        _draw_logo(pdf, margin + 4, page_height - 40, 24)
        pdf.setFillColor(colors.HexColor("#c7d2fe"))
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawCentredString(page_width / 2, page_height - 26, "STUDENT TALENT RECOGNITION EXAM")
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawCentredString(page_width / 2, page_height - 46, _text(exam.title).upper())
        pdf.setFont("Helvetica", 9)
        pdf.drawCentredString(page_width / 2, page_height - 62, f"QUESTION PAPER (STUDY COPY)  |  {_text(exam.code)}")
        pdf.setStrokeColor(colors.HexColor("#f59e0b"))
        pdf.setLineWidth(2.5)
        pdf.line(0, page_height - 80, page_width, page_height - 80)
        return page_height - 100

    y = draw_header()
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Oblique", 8)
    y = _draw_wrapped(
        pdf,
        "This is a study copy for candidates registered offline, listing the same questions the "
        "online exam uses. It is not an answer sheet — the exam itself is conducted on paper at "
        "the exam centre as usual.",
        margin, y, content_width, font="Helvetica-Oblique", size=8, leading=11, max_lines=3,
    )
    y -= 14

    bottom_limit = 60
    for index, question in enumerate(questions, start=1):
        options = list(question.options.all())
        block_lines = len(_wrap(question.text, "Helvetica-Bold", 10, content_width - 20))
        block_height = 16 + block_lines * 13 + sum(
            len(_wrap(opt.text, "Helvetica", 9, content_width - 40)) * 12 + 3 for opt in options
        ) + 10
        if y - block_height < bottom_limit:
            pdf.showPage()
            y = draw_header()

        pdf.setFillColor(VIOLET)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(margin, y, f"Q{index}.")
        pdf.setFillColor(SLATE)
        y = _draw_wrapped(
            pdf, question.text, margin + 22, y, content_width - 20,
            font="Helvetica-Bold", size=10, leading=13, max_lines=8,
        )
        y -= 3

        for opt_index, option in enumerate(options):
            label = option_labels[opt_index] if opt_index < len(option_labels) else str(opt_index + 1)
            pdf.setFillColor(MUTED)
            pdf.setFont("Helvetica-Bold", 9)
            pdf.drawString(margin + 24, y, f"{label}.")
            pdf.setFillColor(SLATE)
            y = _draw_wrapped(
                pdf, option.text, margin + 40, y, content_width - 40,
                font="Helvetica", size=9, leading=12, max_lines=4,
            )
            y -= 3
        y -= 12

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def create_registration_pdf(registration, site_url):
    """Registration confirmation PDF — available as soon as payment succeeds (paid or
    admit_card_issued), independent of the admit card itself (which is issued later by
    the exam cell and carries a roll number this document never has)."""
    exam = registration.exam
    buffer = BytesIO()
    page_width, page_height = A4
    pdf = canvas.Canvas(buffer, pagesize=A4, pageCompression=1)
    pdf.setTitle(f"STRE Registration - {registration.registration_no}")
    pdf.setAuthor("STRE Exam Cell")

    margin = 38
    content_width = page_width - 2 * margin

    pdf.setFillColor(INDIGO)
    pdf.rect(0, page_height - 105, page_width, 105, fill=1, stroke=0)
    _draw_logo(pdf, margin + 30, page_height - 52, 30)
    pdf.setFillColor(colors.HexColor("#c7d2fe"))
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawCentredString(page_width / 2, page_height - 32, "STUDENT TALENT RECOGNITION EXAM")
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 19)
    pdf.drawCentredString(page_width / 2, page_height - 58, _text(exam.title).upper())
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(page_width / 2, page_height - 77, f"REGISTRATION CONFIRMATION  |  {_text(exam.code)}")
    pdf.setStrokeColor(colors.HexColor("#22c55e"))
    pdf.setLineWidth(3)
    pdf.line(0, page_height - 105, page_width, page_height - 105)

    y = page_height - 132
    pdf.setFillColor(PALE)
    pdf.setStrokeColor(LINE)
    pdf.roundRect(margin, y - 54, content_width, 54, 9, fill=1, stroke=1)
    pdf.setFillColor(VIOLET)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margin + 14, y - 18, "REGISTRATION NUMBER")
    pdf.setFillColor(INDIGO)
    pdf.setFont("Helvetica-Bold", 21)
    pdf.drawString(margin + 14, y - 43, _text(registration.registration_no))
    pdf.setFillColor(colors.HexColor("#15803d"))
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawRightString(page_width - margin - 14, y - 18, "PAYMENT STATUS")
    pdf.setFillColor(colors.HexColor("#15803d"))
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawRightString(page_width - margin - 14, y - 40, "PAID" if registration.amount else "NO FEE DUE")
    y -= 70

    pdf.setFillColor(VIOLET)
    pdf.rect(margin, y - 18, 3, 18, fill=1, stroke=0)
    pdf.setFillColor(INDIGO)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(margin + 9, y - 13, "CANDIDATE DETAILS")

    photo_width, photo_height = 78, 100
    photo_x, photo_y = page_width - margin - photo_width, y - 132
    pdf.setStrokeColor(LINE)
    pdf.setFillColor(colors.white)
    pdf.roundRect(photo_x, photo_y, photo_width, photo_height, 4, fill=1, stroke=1)
    _draw_image(pdf, registration.photo, photo_x + 3, photo_y + 3, photo_width - 6, photo_height - 6)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7)
    pdf.drawCentredString(photo_x + photo_width / 2, photo_y - 10, "CANDIDATE PHOTO")

    fields = [
        ("Candidate name", registration.full_name),
        ("Father's name", registration.father_name),
        ("Subject", registration.subject),
        ("Class / Qualification", class_level_label(registration.class_level) or "—"),
        ("School / College", registration.school_name or "—"),
        ("Mobile", registration.mobile),
        ("Email", registration.email),
        ("Registered on", registration.created_at.strftime("%d %b %Y")),
    ]
    details_x = margin
    details_width = content_width - photo_width - 16
    col_gap = 12
    col_width = (details_width - col_gap) / 2
    field_height = 31
    for index, (label, value) in enumerate(fields):
        row, col = divmod(index, 2)
        x = details_x + col * (col_width + col_gap)
        top = y - 25 - row * field_height
        pdf.setStrokeColor(LINE)
        pdf.line(x, top - 22, x + col_width, top - 22)
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(x, top - 8, _text(label).upper())
        pdf.setFillColor(SLATE)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(x, top - 19, _text(value)[:55])

    y -= 4 * field_height + 32

    pdf.setFillColor(VIOLET)
    pdf.rect(margin, y - 18, 3, 18, fill=1, stroke=0)
    pdf.setFillColor(INDIGO)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(margin + 9, y - 13, "PAYMENT DETAILS")
    y -= 28

    payment_cells = [
        ("AMOUNT PAID", f"Rs. {registration.amount:,.2f}" if registration.amount else "No fee due"),
        ("PAYMENT METHOD", (registration.payment_method or "—").upper()),
        ("PAYMENT REFERENCE", registration.payment_reference or "—"),
    ]
    cell_gap = 8
    cell_width = (content_width - 2 * cell_gap) / 3
    for index, (label, value) in enumerate(payment_cells):
        x = margin + index * (cell_width + cell_gap)
        pdf.setFillColor(PALE)
        pdf.setStrokeColor(LINE)
        pdf.roundRect(x, y - 43, cell_width, 43, 5, fill=1, stroke=1)
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(x + 8, y - 15, label)
        pdf.setFillColor(SLATE)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(x + 8, y - 31, _text(value)[:28])
    y -= 60

    pdf.setFillColor(INDIGO)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(margin, y, "WHAT HAPPENS NEXT")
    y -= 14
    next_steps = [
        "Keep this confirmation safe — it is proof of a successful registration and payment.",
        "The exam cell will issue your admit card closer to the exam date.",
        "Check your registration status anytime with your registration number and mobile number.",
    ]
    for index, step in enumerate(next_steps, start=1):
        pdf.setFillColor(VIOLET)
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(margin + 2, y, f"{index}.")
        pdf.setFillColor(SLATE)
        y = _draw_wrapped(pdf, step, margin + 18, y, content_width - 18, size=8, leading=10, max_lines=2) - 2

    qr = QrCodeWidget(f"{site_url.rstrip('/')}/stre/status#token={registration.access_token}")
    bounds = qr.getBounds()
    qr_size = 58
    drawing = Drawing(qr_size, qr_size, transform=[
        qr_size / (bounds[2] - bounds[0]), 0, 0,
        qr_size / (bounds[3] - bounds[1]), 0, 0,
    ])
    drawing.add(qr)
    renderPDF.draw(drawing, pdf, page_width - margin - qr_size, 30)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6)
    pdf.drawCentredString(page_width - margin - qr_size / 2, 22, "SCAN FOR STATUS")
    pdf.setStrokeColor(LINE)
    pdf.line(margin, 28, page_width - margin - qr_size - 10, 28)
    pdf.setFont("Helvetica", 7)
    pdf.drawString(margin, 16, f"Generated {registration.updated_at:%d %b %Y} | Computer-generated registration confirmation")

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()

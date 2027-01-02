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
# Controller of Examination's signature, printed on every admit card.
AUTHORITY_SIGNATURE_PATH = Path(__file__).resolve().parent / "assets" / "controller-signature.png"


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
    """One-page STRE admit card (layout shared with FastAPI in admit_card_layout.py)."""
    from .admit_card_layout import admit_card_data, render_admit_card

    def reader(field):
        if not field:
            return None
        try:
            with field.open("rb") as fh:
                return ImageReader(BytesIO(fh.read()))
        except Exception:  # noqa: BLE001
            return None

    data = admit_card_data(registration, registration.exam, registration.slot, site_url,
                           gender_label=registration.get_gender_display() if registration.gender else "",
                           category_label=registration.get_caste_category_display() if registration.caste_category else "",
                           class_label=class_level_label(registration.class_level) or "")
    return render_admit_card(data, photo=reader(registration.photo), signature=reader(registration.signature),
                             logo_path=LOGO_PATH if LOGO_PATH.is_file() else None,
                             authority_signature_path=AUTHORITY_SIGNATURE_PATH if AUTHORITY_SIGNATURE_PATH.is_file() else None)


def create_attendance_sheet_pdf(exam, rows, counts, mode="all"):
    """Printable exam-day register, landscape A4 (layout shared in documents_layout.py)."""
    from .documents_layout import render_attendance_sheet

    reporting = exam.reporting_time.strftime("%I:%M %p").lstrip("0") if exam.reporting_time else (exam.exam_time or "")
    data = {"exam_title": exam.title, "exam_code": exam.code, "venue": exam.venue, "reporting": reporting,
            "exam_date": exam.exam_date.strftime("%d %b %Y") if exam.exam_date else ""}
    return render_attendance_sheet(data, rows, counts, mode=mode, logo_path=LOGO_PATH if LOGO_PATH.is_file() else None,
        authority_signature_path=AUTHORITY_SIGNATURE_PATH if AUTHORITY_SIGNATURE_PATH.is_file() else None)


def create_question_paper_pdf(exam, questions):
    """Offline candidates' study copy of the question bank: text + options only, never the
    answers. questions: StreQuestion with .options prefetched in display order."""
    from .documents_layout import render_question_paper

    data = {"exam_title": exam.title, "exam_code": exam.code, "negative_marking": exam.negative_marking,
            "exam_date": exam.exam_date.strftime("%d %b %Y") if exam.exam_date else ""}
    items = [(q.text, q.marks, [o.text for o in q.options.all()]) for q in questions]
    return render_question_paper(data, items, logo_path=LOGO_PATH if LOGO_PATH.is_file() else None,
        authority_signature_path=AUTHORITY_SIGNATURE_PATH if AUTHORITY_SIGNATURE_PATH.is_file() else None)


def create_registration_pdf(registration, site_url):
    """Registration slip (fee pending) or confirmation (paid) — layout shared with FastAPI in
    registration_slip_layout.py."""
    from .registration_slip_layout import registration_slip_data, render_registration_slip

    def reader(field):
        if not field:
            return None
        try:
            with field.open("rb") as fh:
                return ImageReader(BytesIO(fh.read()))
        except Exception:  # noqa: BLE001
            return None

    data = registration_slip_data(registration, registration.exam, registration.slot, site_url,
                                  gender_label=registration.get_gender_display() if registration.gender else "",
                                  category_label=registration.get_caste_category_display() if registration.caste_category else "",
                                  class_label=class_level_label(registration.class_level) or "")
    return render_registration_slip(data, photo=reader(registration.photo), signature=reader(registration.signature),
                                    logo_path=LOGO_PATH if LOGO_PATH.is_file() else None,
        authority_signature_path=AUTHORITY_SIGNATURE_PATH if AUTHORITY_SIGNATURE_PATH.is_file() else None)


def create_payment_receipt_pdf(registration, site_url):
    """Dedicated fee payment receipt PDF — layout shared with FastAPI in receipt_layout.py."""
    from .receipt_layout import payment_receipt_data, render_payment_receipt

    data = payment_receipt_data(
        registration,
        registration.exam,
        site_url,
        class_label=class_level_label(registration.class_level) or "",
    )
    return render_payment_receipt(
        data,
        logo_path=LOGO_PATH if LOGO_PATH.is_file() else None,
        authority_signature_path=AUTHORITY_SIGNATURE_PATH if AUTHORITY_SIGNATURE_PATH.is_file() else None,
    )

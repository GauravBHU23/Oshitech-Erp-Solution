"""STRE Fee Payment Receipt PDF — one pure ReportLab layout for both Django and FastAPI
(no Django/FastAPI imports here)."""

from datetime import datetime
from decimal import Decimal
from io import BytesIO
from zoneinfo import ZoneInfo

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .admit_card_layout import (
    ACCENT,
    ACCENT_PALE,
    BODY,
    INK,
    LINE,
    MUTED,
    _box,
    _fit,
    _label,
    _section,
    _t,
    draw_authority_signature,
)
from .registration_slip_layout import METHOD_LABELS, _wrap_identifier

GREEN = colors.HexColor("#15803d")
GREEN_PALE = colors.HexColor("#ecfdf5")
GREEN_LINE = colors.HexColor("#a7f3d0")
SOFT = colors.HexColor("#f8fafc")


def _rupees(amount) -> str:
    return f"Rs. {Decimal(str(amount or 0)):,.2f}"


def _in_words(value) -> str:
    ones = [
        "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
        "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
        "Seventeen", "Eighteen", "Nineteen",
    ]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def two(n: int) -> str:
        return ones[n] if n < 20 else f"{tens[n // 10]}{(' ' + ones[n % 10]) if n % 10 else ''}"

    def three(n: int) -> str:
        return f"{ones[n // 100]} Hundred{(' ' + two(n % 100)) if n % 100 else ''}" if n >= 100 else two(n)

    dec = Decimal(str(value or 0)).quantize(Decimal("0.01"))
    whole = int(abs(dec))
    paise = int((abs(dec) - whole) * 100)
    if whole == 0:
        words = "Zero"
    else:
        parts = []
        crore, whole = divmod(whole, 10_000_000)
        lakh, whole = divmod(whole, 100_000)
        thousand, whole = divmod(whole, 1_000)
        if crore:
            parts.append(f"{three(crore)} Crore")
        if lakh:
            parts.append(f"{two(lakh)} Lakh")
        if thousand:
            parts.append(f"{two(thousand)} Thousand")
        if whole:
            parts.append(three(whole))
        words = " ".join(parts)
    if paise:
        return f"Rupees {words} and {paise} Paise only."
    return f"Rupees {words} only."


def payment_receipt_data(reg, exam, site_url: str, *, class_label: str = "") -> dict:
    """Plain dict for render_payment_receipt — built identically in Django and FastAPI."""
    site = site_url.rstrip("/")
    ref = reg.payment_reference or getattr(reg, "gateway_payment_id", "") or getattr(reg, "razorpay_payment_id", "") or "-"
    paid_on = (
        reg.paid_at.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %I:%M %p IST")
        if reg.paid_at else "-"
    )
    receipt_no = f"RCP-{reg.registration_no}"
    return {
        "exam_title": exam.title,
        "exam_code": exam.code,
        "exam_date": exam.exam_date.strftime("%a, %d %b %Y") if exam.exam_date else "-",
        "exam_mode": "Online" if reg.exam_mode == "online" else "Offline (exam centre)",
        "receipt_no": receipt_no,
        "registration_no": reg.registration_no,
        "roll_no": reg.roll_no or "To be issued",
        "full_name": reg.full_name,
        "father_name": reg.father_name or "-",
        "mobile": reg.mobile or "-",
        "email": reg.email or "-",
        "class_level": class_label or "-",
        "subject": reg.subject or "-",
        "school_name": reg.school_name or "-",
        "amount": reg.amount or 0,
        "free": not reg.amount,
        "method_label": "No fee required" if not reg.amount else METHOD_LABELS.get((reg.payment_method or "").lower(), (reg.payment_method or "-").title()),
        "payment_reference": ref,
        "paid_on": paid_on,
        "status_url": f"{site}/stre/status#token={reg.access_token}",
        "generated_on": datetime.now().strftime("%d %b %Y"),
        "site": site.split("://", 1)[-1],
    }


def render_payment_receipt(d: dict, *, logo_path=None, authority_signature_path=None) -> bytes:
    """Render an A4 STRE Fee Payment Receipt PDF."""
    W, H = A4
    m = 36
    cw = W - 2 * m
    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    pdf.setTitle(f"STRE Fee Receipt - {d['registration_no']}")
    pdf.setAuthor("STRE Exam Cell, Oshitech")

    # Top accent bar
    pdf.setFillColor(GREEN)
    pdf.rect(0, H - 8, W, 8, fill=1, stroke=0)
    top = H - 30
    if logo_path:
        try:
            pdf.drawImage(str(logo_path), m, top - 52, 52, 52, mask="auto")
        except Exception:  # noqa: BLE001
            pass

    tx = m + 64
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 7.5)
    pdf.drawString(tx, top - 8, "OSHITECH  ·  STRE EXAM CELL")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(tx, top - 27, _fit(d["exam_title"], "Helvetica-Bold", 15, cw - 64 - 90))
    pill = f"FEE PAYMENT RECEIPT  ·  {_t(d['exam_code'])}"
    pw = stringWidth(pill, "Helvetica-Bold", 8.5) + 18
    pdf.setFillColor(GREEN)
    pdf.roundRect(tx, top - 50, pw, 16, 8, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(tx + 9, top - 45, pill)

    # QR linking to status verification page
    qr_size = 66
    qr = QrCodeWidget(d["status_url"])
    b = qr.getBounds()
    drawing = Drawing(qr_size, qr_size, transform=[qr_size / (b[2] - b[0]), 0, 0, qr_size / (b[3] - b[1]), 0, 0])
    drawing.add(qr)
    renderPDF.draw(drawing, pdf, W - m - qr_size, top - qr_size + 4)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6.5)
    pdf.drawCentredString(W - m - qr_size / 2, top - qr_size - 2, "Scan to verify")

    y = top - qr_size - 16
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(1)
    pdf.line(m, y, W - m, y)

    # Receipt summary strip
    y -= 14
    strip_h = 46
    _box(pdf, m, y - strip_h, cw, strip_h, fill=ACCENT_PALE)
    cells = [
        ("Receipt number", d["receipt_no"], 12, ACCENT),
        ("Registration number", d["registration_no"], 12, INK),
        ("Roll number", d["roll_no"], 11, INK),
    ]
    sw = cw / 3
    for i, (label, val, size, color) in enumerate(cells):
        x = m + i * sw
        if i:
            pdf.setStrokeColor(colors.HexColor("#c7d2fe"))
            pdf.line(x, y - strip_h + 8, x, y - 8)
        _label(pdf, x + 12, y - 14, label)
        pdf.setFillColor(color)
        pdf.setFont("Helvetica-Bold", size)
        pdf.drawString(x + 12, y - strip_h + 11, _fit(val, "Helvetica-Bold", size, sw - 20))
    y -= strip_h + 14

    # Paid banner
    banner_h = 48
    pdf.setFillColor(GREEN_PALE)
    pdf.setStrokeColor(GREEN_LINE)
    pdf.roundRect(m, y - banner_h, cw, banner_h, 6, fill=1, stroke=1)
    pdf.setFillColor(GREEN)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(m + 14, y - 19, "No fee required — registration confirmed" if d["free"] else "Payment received — registration confirmed")
    pdf.setFillColor(BODY)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(m + 14, y - 35, _fit(f"Paid on: {d['paid_on']}  |  Method: {d['method_label']}", "Helvetica", 9, cw - 150))
    pdf.setFillColor(GREEN)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawRightString(W - m - 14, y - 30, "FREE" if d["free"] else _rupees(d["amount"]))
    y -= banner_h + 20

    # Candidate details
    _section(pdf, m, y, "Candidate details")
    y -= 14
    pairs = [
        ("Candidate name", d["full_name"], "Father's / guardian's name", d["father_name"]),
        ("Class / qualification", d["class_level"], "Subject", d["subject"]),
        ("Mobile number", d["mobile"], "Email", d["email"]),
        ("Exam mode", d["exam_mode"], "Exam date", d["exam_date"]),
    ]
    half = (cw - 16) / 2
    for l1, v1, l2, v2 in pairs:
        _label(pdf, m, y - 8, l1)
        pdf.setFillColor(INK)
        pdf.setFont("Helvetica-Bold", 9.5)
        pdf.drawString(m, y - 21, _fit(v1, "Helvetica-Bold", 9.5, half))
        pdf.setStrokeColor(LINE)
        pdf.line(m, y - 26, m + half, y - 26)

        rx = m + half + 16
        _label(pdf, rx, y - 8, l2)
        pdf.setFillColor(INK)
        pdf.setFont("Helvetica-Bold", 9.5)
        pdf.drawString(rx, y - 21, _fit(v2, "Helvetica-Bold", 9.5, half))
        pdf.line(rx, y - 26, rx + half, y - 26)
        y -= 32

    _label(pdf, m, y - 8, "School / college")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 9.5)
    pdf.drawString(m, y - 21, _fit(d["school_name"], "Helvetica-Bold", 9.5, cw))
    pdf.line(m, y - 26, W - m, y - 26)
    y -= 44

    # Payment breakdown table
    _section(pdf, m, y, "Payment details")
    y -= 14
    pdf.setFillColor(SOFT)
    pdf.setStrokeColor(LINE)
    pdf.rect(m, y - 22, cw, 22, fill=1, stroke=1)
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(m + 10, y - 14, "PARTICULARS")
    pdf.drawRightString(W - m - 10, y - 14, "AMOUNT (INR)")
    y -= 22

    ref_lines = _wrap_identifier(d["payment_reference"], "Helvetica", 8.5, cw - 150)
    rows = [
        (f"STRE examination registration fee ({d['exam_code']})", _rupees(d["amount"]), False),
        ("Total paid", "FREE" if d["free"] else _rupees(d["amount"]), True),
        ("Payment method", d["method_label"], False),
        ("Transaction / receipt reference", ref_lines[0], False),
        ("Payment date & time", d["paid_on"], False),
    ]
    for extra in ref_lines[1:]:
        rows.insert(4, ("", extra, False))

    for label, val, bold in rows:
        pdf.setFillColor(GREEN_PALE if bold else colors.white)
        pdf.setStrokeColor(LINE)
        pdf.rect(m, y - 24, cw, 24, fill=1, stroke=1)
        pdf.setFillColor(INK if bold else BODY)
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", 9)
        if label:
            pdf.drawString(m + 10, y - 15, _fit(label, "Helvetica-Bold" if bold else "Helvetica", 9, cw - 180))
        pdf.drawRightString(W - m - 10, y - 15, _fit(val, "Helvetica-Bold" if bold else "Helvetica", 9, 240))
        y -= 24

    y -= 22
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(m, y, "In words: ")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(m + 48, y, _fit(_in_words(d["amount"]), "Helvetica", 9, cw - 52))

    # Authority signature
    aw = cw * 0.28
    draw_authority_signature(pdf, W - m - aw, 64, aw, 58, authority_signature_path)

    pdf.setFillColor(BODY)
    pdf.setFont("Helvetica", 8)
    pdf.drawString(m, 80, "Keep this payment receipt safely for your records.")
    pdf.drawString(m, 68, "Verify registration status anytime using the QR code above.")

    # Footer
    pdf.setStrokeColor(LINE)
    pdf.line(m, 46, W - m, 46)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7)
    pdf.drawString(m, 34, _fit(f"Generated {d['generated_on']}  ·  Computer-generated fee payment receipt", "Helvetica", 7, cw * 0.7))
    pdf.drawRightString(W - m, 34, _fit(d["site"], "Helvetica", 7, cw * 0.28))

    pdf.showPage()
    pdf.save()
    return buf.getvalue()

"""STRE registration slip / confirmation PDF — one layout for both backends (no Django/FastAPI
imports here). Same visual language as the admit card (admit_card_layout.py), on one full A4 page:
identity, exam schedule, payment, next steps and, for an unpaid offline form, a box the exam cell
fills in when it takes the fee in cash."""

from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .admit_card_layout import ACCENT, ACCENT_PALE, BODY, INK, LINE, MUTED, _box, _fit, _image, _label, _section, _t, _wrap, draw_authority_signature

GREEN = colors.HexColor("#15803d")
GREEN_PALE = colors.HexColor("#ecfdf5")
GREEN_LINE = colors.HexColor("#a7f3d0")
AMBER = colors.HexColor("#b45309")
AMBER_PALE = colors.HexColor("#fffbeb")
AMBER_LINE = colors.HexColor("#fcd34d")

METHOD_LABELS = {
    "cash": "Cash", "upi": "UPI", "bank": "Bank transfer", "cheque": "Cheque / DD", "offline": "Offline",
    "other": "Other", "phonepe": "Online (PhonePe)", "cashfree": "Online (Cashfree)", "razorpay": "Online (Razorpay)", "manual": "UPI / bank transfer",
}


def _rupees(amount):
    return f"Rs. {float(amount):,.2f}"


def _field(pdf, x, y, w, label, value, size=9.5):
    _label(pdf, x, y - 9, label)
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", size)
    pdf.drawString(x, y - 22, _fit(value or "-", "Helvetica-Bold", size, w))
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(0.8)
    pdf.line(x, y - 27, x + w, y - 27)


def _field_wrapped(pdf, x, y, w, label, value, size=8.5, max_lines=2):
    _label(pdf, x, y - 9, label)
    lines = _wrap(value or "-", "Helvetica-Bold", size, w) or ["-"]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _fit(lines[-1] + "...", "Helvetica-Bold", size, w)
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", size)
    line_gap = size + 2
    for index, line in enumerate(lines):
        pdf.drawString(x, y - 22 - index * line_gap, line)
    bottom = y - 27 - (len(lines) - 1) * line_gap
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(0.8)
    pdf.line(x, bottom, x + w, bottom)
    return y - bottom


def _wrap_identifier(value, font, size, width):
    text = _t(value) or "-"
    lines, current = [], ""
    for char in text:
        if current and stringWidth(current + char, font, size) > width:
            lines.append(current)
            current = char
        else:
            current += char
    if current:
        lines.append(current)
    while len(lines) > 1 and stringWidth(lines[-1], font, size) < width * 0.35 and len(lines[-2]) > 1:
        lines[-1] = lines[-2][-1] + lines[-1]
        lines[-2] = lines[-2][:-1]
    return lines


def render_registration_slip(d, *, photo=None, signature=None, logo_path=None, authority_signature_path=None):
    """d: plain dict from registration_slip_data. photo/signature: ImageReader or None."""
    paid, free, online = d["paid"], d["free"], d["exam_mode"] == "online"
    confirmed = paid or free
    W, H = A4
    m = 36
    cw = W - 2 * m
    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    pdf.setTitle(f"STRE Registration - {d['registration_no']}")
    pdf.setAuthor("STRE Exam Cell, Oshitech")

    # ---------------------------------------------------------------- header
    pdf.setFillColor(ACCENT)
    pdf.rect(0, H - 8, W, 8, fill=1, stroke=0)
    top = H - 30
    if logo_path:
        try:
            pdf.drawImage(str(logo_path), m, top - 52, 52, 52, mask="auto")
        except Exception:  # noqa: BLE001
            pass
    tx = m + 64
    title = _t(d["exam_title"])
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 7.5)
    pdf.drawString(tx, top - 8, "OSHITECH  ·  STRE EXAM CELL" if title.upper() == "STUDENT TALENT RECOGNITION EXAM" else "STUDENT TALENT RECOGNITION EXAM")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(tx, top - 27, _fit(title, "Helvetica-Bold", 15, cw - 64 - 90))
    pill = f"{'REGISTRATION CONFIRMATION' if confirmed else 'REGISTRATION SLIP'}  ·  {_t(d['exam_code'])}"
    pw = stringWidth(pill, "Helvetica-Bold", 8.5) + 18
    pdf.setFillColor(GREEN if confirmed else ACCENT)
    pdf.roundRect(tx, top - 50, pw, 16, 8, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(tx + 9, top - 45, pill)

    qr_size = 70
    qr = QrCodeWidget(d["status_url"])
    b = qr.getBounds()
    drawing = Drawing(qr_size, qr_size, transform=[qr_size / (b[2] - b[0]), 0, 0, qr_size / (b[3] - b[1]), 0, 0])
    drawing.add(qr)
    renderPDF.draw(drawing, pdf, W - m - qr_size, top - qr_size + 6)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6.5)
    pdf.drawCentredString(W - m - qr_size / 2, top - qr_size, "Scan for your status")

    y = top - qr_size - 14
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(1)
    pdf.line(m, y, W - m, y)

    # ---------------------------------------------------------------- number strip
    y -= 12
    h = 46
    status_text = "No fee due" if free else ("Paid" if paid else "Fee pending")
    cells = [("Registration number", d["registration_no"], 19, ACCENT),
             ("Exam mode", "Online (from home)" if online else "At the exam centre", 11, INK),
             ("Payment status", status_text, 12, GREEN if confirmed else AMBER)]
    widths = [cw * 0.40, cw * 0.32, cw * 0.28]
    x = m
    _box(pdf, m, y - h, cw, h, fill=ACCENT_PALE)
    for i, ((label, value, size, color), w) in enumerate(zip(cells, widths)):
        if i:
            pdf.setStrokeColor(colors.HexColor("#c7d2fe"))
            pdf.line(x, y - h + 8, x, y - 8)
        _label(pdf, x + 12, y - 14, label)
        pdf.setFillColor(color)
        pdf.setFont("Helvetica-Bold", size)
        pdf.drawString(x + 12, y - h + 10, _fit(value, "Helvetica-Bold", size, w - 20))
        x += w
    y -= h + 12

    # ---------------------------------------------------------------- status banner
    if confirmed:
        head = "Registration confirmed"
        body = ("Your fee is received. " if paid else "") + (
            f"Roll number: {d['roll_no']}." if d.get("roll_no") else "Your roll number is assigned soon.")
        body += (" Your admit card is ready. Download it from your status page." if d.get("admit_card_issued")
                 else " The admit card is issued by the exam cell before the exam.")
        fill, line, color = GREEN_PALE, GREEN_LINE, GREEN
    else:
        head = f"Fee pending: {_rupees(d['amount'])}"
        body = ("Pay the fee in cash at the STRE exam cell and show this slip. Your registration is confirmed, "
                "and your roll number and admit card are issued, only after the payment."
                if not online else
                "Pay the fee online from your status page. Your registration is confirmed only after the payment.")
        fill, line, color = AMBER_PALE, AMBER_LINE, AMBER
    lines = _wrap(body, "Helvetica", 9, cw - 28)[:2]
    bh = 28 + 12 * len(lines)
    pdf.setFillColor(fill)
    pdf.setStrokeColor(line)
    pdf.roundRect(m, y - bh, cw, bh, 6, fill=1, stroke=1)
    pdf.setFillColor(color)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(m + 14, y - 17, _t(head))
    pdf.setFillColor(BODY)
    pdf.setFont("Helvetica", 9)
    ly = y - 31
    for part in lines:
        pdf.drawString(m + 14, ly, part)
        ly -= 12
    y -= bh + 16

    # ---------------------------------------------------------------- candidate
    _section(pdf, m, y, "Candidate details")
    y -= 14
    photo_w, photo_h = 92, 112
    sig_h = 36
    px = W - m - photo_w
    _box(pdf, px, y - photo_h, photo_w, photo_h, fill=colors.white, radius=4)
    if not _image(pdf, photo, px + 3, y - photo_h + 3, photo_w - 6, photo_h - 6):
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica", 7)
        pdf.drawCentredString(px + photo_w / 2, y - photo_h / 2, "Photo")
    _box(pdf, px, y - photo_h - 8 - sig_h, photo_w, sig_h, fill=colors.white, radius=4)
    _image(pdf, signature, px + 4, y - photo_h - 8 - sig_h + 4, photo_w - 8, sig_h - 8)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6.5)
    pdf.drawCentredString(px + photo_w / 2, y - photo_h - sig_h - 17, "Candidate's photo & signature")

    fields = [
        ("Candidate's name", d["full_name"]), ("Father's / guardian's name", d.get("father_name")),
        ("Date of birth", d.get("date_of_birth")), ("Gender", d.get("gender")),
        ("Class / qualification", d.get("class_level")), ("Subject", d.get("subject")),
        ("Category", d.get("category")), ("Mobile", d.get("mobile")),
    ]
    gap = 14
    fw = (px - m - 16 - gap) / 2
    row_h = 28
    for i, (label, value) in enumerate(fields):
        r, c = divmod(i, 2)
        _field(pdf, m + c * (fw + gap), y - r * row_h, fw, label, value, 10 if i == 0 else 9.5)
    fy = y - 4 * row_h
    _field(pdf, m, fy, px - m - 16, "Email", d.get("email"))
    _field(pdf, m, fy - row_h, px - m - 16, "School / college", d.get("school_name"))
    y -= max(6 * row_h, photo_h + sig_h + 22) + 4
    address_height = _field_wrapped(pdf, m, y, cw, "Address", d.get("address"))
    y -= address_height + 16

    # ---------------------------------------------------------------- exam
    _section(pdf, m, y, "Exam details")
    y -= 12
    if online:
        sched = [("Exam date", d["exam_date"]), ("Start between", d.get("exam_time")), ("Duration", d.get("duration")), ("Mode", "Online")]
    else:
        sched = [("Exam date", d["exam_date"]), ("Reporting time", d.get("reporting_time")), ("Exam time", d.get("exam_time")), ("Slot", d.get("slot"))]
    cg = 8
    cwid = (cw - 3 * cg) / 4
    for i, (label, value) in enumerate(sched):
        cx = m + i * (cwid + cg)
        _box(pdf, cx, y - 42, cwid, 42)
        _label(pdf, cx + 9, y - 14, label)
        pdf.setFillColor(INK)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(cx + 9, y - 31, _fit(value or "-", "Helvetica-Bold", 10, cwid - 16))
    y -= 50
    venue = d.get("venue") or "Will be announced by the exam cell."
    _box(pdf, m, y - 36, cw, 36, fill=colors.white)
    _label(pdf, m + 12, y - 14, "How to take the exam" if online else "Exam centre / venue")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 9.5)
    pdf.drawString(m + 12, y - 28, _fit(venue, "Helvetica-Bold", 9.5, cw - 24))
    y -= 36 + 16

    # ---------------------------------------------------------------- payment
    _section(pdf, m, y, "Payment details")
    y -= 12
    pay_w = (cw - 12) / 2
    amount = "No fee" if free else _rupees(d["amount"])
    method = d["method_label"] if paid else ("-" if free else ("Cash at the exam cell" if not online else "Online, from the status page"))
    reference = _wrap_identifier(d.get("payment_reference") if paid else "-", "Helvetica-Bold", 8.5, pay_w - 18)
    pay_h = 48 + 9 * len(reference)
    _box(pdf, m, y - pay_h, pay_w, pay_h, fill=ACCENT_PALE)
    _label(pdf, m + 9, y - 12, "Amount paid" if paid else "Fee")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(m + 9, y - 25, _fit(amount, "Helvetica-Bold", 10, pay_w - 18))
    _label(pdf, m + 9, y - 36, "Payment method")
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(m + 9, y - 49, _fit(method, "Helvetica-Bold", 8.5, pay_w - 18))

    pay_x = m + pay_w + 12
    _box(pdf, pay_x, y - pay_h, pay_w, pay_h, fill=colors.white)
    _label(pdf, pay_x + 9, y - 12, "Reference / receipt no.")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 8.5)
    for index, line in enumerate(reference):
        pdf.drawString(pay_x + 9, y - 24 - index * 9, _fit(line, "Helvetica-Bold", 8.5, pay_w - 18))
    paid_label_y = y - 26 - len(reference) * 9
    _label(pdf, pay_x + 9, paid_label_y, "Paid on")
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(pay_x + 9, paid_label_y - 13, _fit(d.get("paid_on") if paid else "-", "Helvetica-Bold", 8.5, pay_w - 18))
    y -= pay_h + 16

    # ---------------------------------------------------------------- next steps
    _section(pdf, m, y, "What happens next")
    y -= 12
    if confirmed:
        steps = ["Check your status and download the admit card using your registration number and date of birth."]
    elif online:
        steps = ["Pay online from your status page, then check payment and admit-card updates there."]
    else:
        steps = ["Pay at the exam cell, then check payment and admit-card updates on your status page."]
    cash_box = not confirmed and not online
    floor = 124  # every slip carries the exam authority signature at the bottom
    for n, step in enumerate(steps, start=1):
        wrapped = _wrap(step, "Helvetica", 9, cw - 18)[:2]
        if y - 12 * len(wrapped) < floor:
            break
        pdf.setFillColor(ACCENT)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(m, y, f"{n}.")
        pdf.setFillColor(BODY)
        pdf.setFont("Helvetica", 9)
        for part in wrapped:
            pdf.drawString(m + 16, y, part)
            y -= 10
        y -= 2

    # ---------------------------------------------------------------- exam cell box (cash forms)
    aw = cw * 0.25
    if cash_box:
        bh = 56
        by = 56
        bw = cw - aw - 10
        _box(pdf, m, by, bw, bh, fill=colors.white, radius=5)
        pdf.setFillColor(ACCENT)
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(m + 12, by + bh - 14, "FOR EXAM CELL USE")
        cols = [("Fee received (Rs.)", 0.22), ("Receipt no.", 0.24), ("Date", 0.18), ("Signature & stamp", 0.36)]
        cx = m + 12
        usable = bw - 24
        for label, share in cols:
            w = usable * share - 10
            pdf.setStrokeColor(LINE)
            pdf.line(cx, by + 20, cx + w, by + 20)
            pdf.setFillColor(MUTED)
            pdf.setFont("Helvetica", 7)
            pdf.drawString(cx, by + 9, label)
            cx += usable * share

    # Every slip is signed by the exam authority, like the admit card.
    draw_authority_signature(pdf, W - m - aw, 56, aw, 58, authority_signature_path)

    pdf.setStrokeColor(LINE)
    pdf.line(m, 46, W - m, 46)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7)
    pdf.drawString(m, 34, _fit(f"Registered {d['registered_on']}  ·  Generated {d['generated_on']}  ·  Computer-generated document", "Helvetica", 7, cw * 0.7))
    pdf.drawRightString(W - m, 34, _fit(d["site"], "Helvetica", 7, cw * 0.28))

    pdf.showPage()
    pdf.save()
    return buf.getvalue()


def registration_slip_data(reg, exam, slot, site_url, *, gender_label="", category_label="", class_label=""):
    """Plain data for registration_slip_layout — built the same way in both backends."""
    from .placeholders import window_label

    site = site_url.rstrip("/")
    online = reg.exam_mode == "online"
    reporting = (slot.reporting_time if slot else None) or exam.reporting_time
    window = window_label(exam.online_window_start, exam.online_window_end)
    paid = reg.status in ("paid", "admit_card_issued")
    return {
        "exam_title": exam.title, "exam_code": exam.code, "exam_mode": reg.exam_mode,
        "paid": paid, "free": not reg.amount, "admit_card_issued": reg.status == "admit_card_issued", "amount": reg.amount or 0,
        "registration_no": reg.registration_no, "roll_no": reg.roll_no, "full_name": reg.full_name,
        "father_name": reg.father_name, "date_of_birth": reg.date_of_birth.strftime("%d %b %Y") if reg.date_of_birth else "",
        "gender": gender_label, "category": category_label, "class_level": class_label, "subject": reg.subject,
        "school_name": reg.school_name, "address": getattr(reg, "address", "") or "", "mobile": reg.mobile, "email": reg.email,
        "slot": slot.label if slot else "",
        "exam_date": exam.exam_date.strftime("%a, %d %b %Y") if exam.exam_date else "",
        "reporting_time": reporting.strftime("%I:%M %p").lstrip("0") if reporting else "",
        "exam_time": (window or exam.exam_time) if online else ((slot.slot_time if slot else "") or exam.exam_time),
        "duration": f"{exam.online_duration_minutes} minutes" if exam.online_duration_minutes else "",
        "venue": ("Online exam through the STRE website. Sign in to the candidate portal during your exam window."
                  if online else (reg.school_name or (slot.venue if slot and slot.venue else "") or exam.venue)),
        "method_label": METHOD_LABELS.get((reg.payment_method or "").lower(), (reg.payment_method or "-").title()),
        "payment_reference": reg.payment_reference or getattr(reg, "gateway_payment_id", "") or getattr(reg, "razorpay_payment_id", ""),
        "paid_on": reg.paid_at.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %I:%M %p IST") if reg.paid_at else "",
        "status_url": f"{site}/stre/status#token={reg.access_token}",
        "registered_on": reg.created_at.strftime("%d %b %Y") if reg.created_at else "",
        "generated_on": datetime.now().strftime("%d %b %Y"),
        "site": site.split("://", 1)[-1],
    }

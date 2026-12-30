"""STRE admit card PDF — one layout for both backends (no Django/FastAPI imports here).

Laid out like admit cards from national exam bodies: who (photo, signature, identity),
where and when (centre, date, reporting time), what to bring, signature/thumb boxes for exam
day, and a QR code anyone can scan to check the card is genuine. Contact details (mobile,
email) are left off: they are not needed at the centre and the card is often shared/printed."""

import re
from datetime import datetime
from io import BytesIO

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

INK = colors.HexColor("#0f172a")
BODY = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748b")
LINE = colors.HexColor("#d5dbe5")
PALE = colors.HexColor("#f5f7fb")
ACCENT = colors.HexColor("#4338ca")
ACCENT_PALE = colors.HexColor("#eef2ff")

DEFAULT_INSTRUCTIONS = [
    "Bring this printed admit card and an original photo ID (Aadhaar card or school/college ID).",
    "Reach the exam centre before the reporting time. Late entry may not be allowed.",
    "Mobile phones, calculators, smart watches and other electronic devices are not allowed.",
    "Sign in the box below only in front of the invigilator.",
    "Check your details. If anything is wrong, raise a support request on the STRE page before the exam.",
]
ONLINE_INSTRUCTIONS = [
    "Sign in on the candidate portal on the exam date, inside the exam window, and start the exam.",
    "Use a laptop or phone with a working camera and a stable internet connection.",
    "The exam runs in full screen with camera monitoring. Leaving full screen hides the questions.",
    "Your answers save automatically and the exam submits itself when the time is over.",
    "Do not take help from anyone or use another device during the exam.",
]


def _t(value):
    """Built-in PDF fonts are cp1252; keep candidate text safe."""
    return str(value or "").replace("\u2013", "-").replace("\u2014", "-").encode("cp1252", "replace").decode("cp1252")


def _wrap(value, font, size, width):
    lines, current = [], ""
    for word in _t(value).split():
        candidate = f"{current} {word}".strip()
        if current and stringWidth(candidate, font, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _fit(value, font, size, width):
    text = _t(value)
    while text and stringWidth(text, font, size) > width:
        text = text[:-2] + "…" if len(text) > 2 else ""
        text = text.replace("……", "…")
    return text


def clean_instructions(text, online=False):
    """Admin text may already be numbered ("1. ..."); strip that so we number once."""
    lines = [re.sub(r"^\s*(\d+[.)]|[-*•])\s*", "", line).strip() for line in (text or "").splitlines()]
    lines = [line for line in lines if line]
    return lines or (ONLINE_INSTRUCTIONS if online else DEFAULT_INSTRUCTIONS)


def _label(pdf, x, y, text):
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 6.8)
    pdf.drawString(x, y, _t(text).upper())


def _section(pdf, x, y, title):
    pdf.setFillColor(ACCENT)
    pdf.rect(x, y - 2, 3, 12, fill=1, stroke=0)
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(x + 9, y, _t(title).upper())


def _box(pdf, x, y, w, h, fill=PALE, radius=6):
    pdf.setFillColor(fill)
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(0.8)
    pdf.roundRect(x, y, w, h, radius, fill=1, stroke=1)


def _image(pdf, source, x, y, w, h):
    if source is None:
        return False
    try:
        pdf.drawImage(source, x, y, w, h, preserveAspectRatio=True, anchor="c", mask="auto")
        return True
    except Exception:  # noqa: BLE001 — a bad upload must not break the whole admit card
        return False


def draw_authority_signature(pdf, x, y, w, h, path):
    """The Controller of Examination's signed box, the same on every STRE document."""
    _box(pdf, x, y, w, h, fill=colors.white, radius=4)
    if path:
        try:
            pdf.drawImage(str(path), x + 8, y + 20, w - 16, h - 26, preserveAspectRatio=True, anchor="c", mask="auto")
        except Exception:  # noqa: BLE001 — a missing image must not break the document
            pass
    pdf.setStrokeColor(LINE)
    pdf.line(x + 8, y + 19, x + w - 8, y + 19)
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 6.8)
    pdf.drawCentredString(x + w / 2, y + 10, "Controller of Examination")
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6)
    pdf.drawCentredString(x + w / 2, y + 3.5, "STRE Exam Cell, Oshitech")


def render_admit_card(d, *, photo=None, signature=None, logo_path=None, authority_signature_path=None):
    """d: plain dict (see the Django/FastAPI wrappers). photo/signature: ImageReader or None.
    authority_signature_path: the Controller of Examination's signature image, printed on every card."""
    online = d.get("exam_mode") == "online"
    W, H = A4
    m = 36
    cw = W - 2 * m
    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    pdf.setTitle(f"STRE Admit Card - {d['roll_no']}")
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
    pill = f"ADMIT CARD  ·  {_t(d['exam_code'])}"
    pw = stringWidth(pill, "Helvetica-Bold", 8.5) + 18
    pdf.setFillColor(ACCENT)
    pdf.roundRect(tx, top - 50, pw, 16, 8, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(tx + 9, top - 45, pill)

    qr_size = 70
    qr = QrCodeWidget(d["verify_url"])
    b = qr.getBounds()
    drawing = Drawing(qr_size, qr_size, transform=[qr_size / (b[2] - b[0]), 0, 0, qr_size / (b[3] - b[1]), 0, 0])
    drawing.add(qr)
    renderPDF.draw(drawing, pdf, W - m - qr_size, top - qr_size + 6)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6.5)
    pdf.drawCentredString(W - m - qr_size / 2, top - qr_size, "Scan to verify")

    y = top - qr_size - 14
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(1)
    pdf.line(m, y, W - m, y)

    # ---------------------------------------------------------------- roll strip
    y -= 12
    h = 46
    cells = [("Roll number", d["roll_no"], 22), ("Registration number", d["registration_no"], 11),
             ("Exam mode", "Online (from home)" if online else "At the exam centre", 11)]
    widths = [cw * 0.36, cw * 0.34, cw * 0.30]
    x = m
    _box(pdf, m, y - h, cw, h, fill=ACCENT_PALE)
    for i, ((label, value, size), w) in enumerate(zip(cells, widths)):
        if i:
            pdf.setStrokeColor(colors.HexColor("#c7d2fe"))
            pdf.line(x, y - h + 8, x, y - 8)
        _label(pdf, x + 12, y - 14, label)
        pdf.setFillColor(ACCENT if i == 0 else INK)
        pdf.setFont("Helvetica-Bold", size)
        pdf.drawString(x + 12, y - h + 10, _fit(value, "Helvetica-Bold", size, w - 20))
        x += w
    y -= h + 22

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
        pdf.drawCentredString(px + photo_w / 2, y - photo_h / 2, "Paste photo")
    _box(pdf, px, y - photo_h - 8 - sig_h, photo_w, sig_h, fill=colors.white, radius=4)
    _image(pdf, signature, px + 4, y - photo_h - 8 - sig_h + 4, photo_w - 8, sig_h - 8)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6.5)
    pdf.drawCentredString(px + photo_w / 2, y - photo_h - sig_h - 17, "Candidate's photo & signature")

    fields = [
        ("Candidate's name", d["full_name"]), ("Father's / guardian's name", d.get("father_name") or "-"),
        ("Date of birth", d.get("date_of_birth") or "-"), ("Gender", d.get("gender") or "-"),
        ("Class / qualification", d.get("class_level") or "-"), ("Subject", d.get("subject") or "-"),
        ("Identity proof", d.get("id_proof") or "-"), ("Category", d.get("category") or "-"),
    ]
    gap = 14
    fw = (px - m - 16 - gap) / 2
    row_h = 30
    for i, (label, value) in enumerate(fields):
        r, c = divmod(i, 2)
        fx, fy = m + c * (fw + gap), y - r * row_h
        _label(pdf, fx, fy - 9, label)
        pdf.setFillColor(INK)
        pdf.setFont("Helvetica-Bold", 10 if i == 0 else 9.5)
        pdf.drawString(fx, fy - 22, _fit(value, "Helvetica-Bold", 10 if i == 0 else 9.5, fw))
        pdf.setStrokeColor(LINE)
        pdf.line(fx, fy - 27, fx + fw, fy - 27)
    fy = y - 4 * row_h
    _label(pdf, m, fy - 9, "School / college")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 9.5)
    pdf.drawString(m, fy - 22, _fit(d.get("school_name") or "-", "Helvetica-Bold", 9.5, px - m - 16))
    y -= max(5 * row_h, photo_h + sig_h + 22) + 14

    # ---------------------------------------------------------------- schedule
    _section(pdf, m, y, "Exam schedule")
    y -= 12
    if online:
        sched = [("Exam date", d["exam_date"]), ("Start between", d.get("exam_time") or "-"),
                 ("Exam duration", d.get("duration") or "-"), ("Mode", "Online")]
    else:
        sched = [("Exam date", d["exam_date"]), ("Reporting time", d.get("reporting_time") or "-"),
                 ("Exam time", d.get("exam_time") or "-"), ("Slot", d.get("slot") or "-")]
    cg = 8
    cwid = (cw - 3 * cg) / 4
    for i, (label, value) in enumerate(sched):
        cx = m + i * (cwid + cg)
        _box(pdf, cx, y - 42, cwid, 42)
        _label(pdf, cx + 9, y - 14, label)
        pdf.setFillColor(INK)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(cx + 9, y - 31, _fit(value, "Helvetica-Bold", 10, cwid - 16))
    y -= 54

    venue_lines = _wrap(d.get("venue") or "Will be announced by the exam cell.", "Helvetica-Bold", 10, cw - 24)[:3]
    vh = 26 + 13 * len(venue_lines)
    _box(pdf, m, y - vh, cw, vh, fill=colors.white)
    _label(pdf, m + 12, y - 14, "Online exam link" if online else "Exam centre / venue")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 10)
    vy = y - 28
    for line in venue_lines:
        pdf.drawString(m + 12, vy, line)
        vy -= 13
    y -= vh + 18

    # ---------------------------------------------------------------- instructions
    _section(pdf, m, y, "Important instructions")
    y -= 16
    bottom_reserved = 160
    # The exam cell writes centre instructions; online candidates get the online-exam ones.
    for n, line in enumerate((ONLINE_INSTRUCTIONS if online else clean_instructions(d.get("instructions")))[:9], start=1):
        wrapped = _wrap(line, "Helvetica", 8.6, cw - 20)[:2]
        if y - 11 * len(wrapped) < bottom_reserved:
            break
        pdf.setFillColor(ACCENT)
        pdf.setFont("Helvetica-Bold", 8.6)
        pdf.drawString(m, y, f"{n}.")
        pdf.setFillColor(BODY)
        pdf.setFont("Helvetica", 8.6)
        for part in wrapped:
            pdf.drawString(m + 16, y, part)
            y -= 11
        y -= 3

    # ---------------------------------------------------------------- exam-day boxes
    by = 62
    bh = 58
    gapb = 10
    # Declaration the candidate signs (at the centre, in front of the invigilator). Same bottom layout on online and centre cards.
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 7.6)
    pdf.drawString(m, by + bh + 16, "Candidate's declaration")
    pdf.setFillColor(BODY)
    pdf.setFont("Helvetica", 7.4)
    pdf.drawString(m, by + bh + 6, _fit("I confirm that the details above are mine and that I am the person whose photo and signature appear on this admit card.", "Helvetica", 7.4, cw))
    # Online exams have no invigilator, so that one box is left out; the rest of the layout is the same.
    boxes = ([("Candidate's signature", 0.48), ("Left thumb impression", 0.27)] if online
             else [("Candidate's signature (sign at the centre)", 0.31), ("Left thumb impression", 0.17), ("Invigilator's signature with date", 0.27)])
    auth_share = 0.25
    usable = cw - gapb * len(boxes)
    bx = m
    for label, share in boxes:
        bw = usable * share
        _box(pdf, bx, by, bw, bh, fill=colors.white, radius=4)
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica", 6.8)
        pdf.drawString(bx + 8, by + 7, _fit(label, "Helvetica", 6.8, bw - 14))
        bx += bw + gapb
    # Signed by the exam authority (right-aligned on both online and centre cards).
    aw = usable * auth_share
    ax = W - m - aw
    draw_authority_signature(pdf, ax, by, aw, bh, authority_signature_path)

    pdf.setStrokeColor(LINE)
    pdf.line(m, 46, W - m, 46)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7)
    pdf.drawString(m, 34, _fit(f"Issued {d['issued_on']}  ·  Computer-generated admit card", "Helvetica", 7, cw * 0.62))
    pdf.drawRightString(W - m, 34, _fit(f"Verify: {d['verify_url'].split('://', 1)[-1]}", "Helvetica", 7, cw * 0.36))

    pdf.showPage()
    pdf.save()
    return buf.getvalue()


def admit_card_data(reg, exam, slot, site_url, *, gender_label="", category_label="", class_label=""):
    """Plain data for admit_card_layout — built the same way in both backends."""
    from .placeholders import window_label

    site = site_url.rstrip("/")
    online = reg.exam_mode == "online"
    reporting = (slot.reporting_time if slot else None) or exam.reporting_time
    window = window_label(exam.online_window_start, exam.online_window_end)
    issued = reg.admit_card_issued_at or datetime.now()
    return {
        "exam_title": exam.title, "exam_code": exam.code, "exam_mode": reg.exam_mode,
        "roll_no": reg.roll_no, "registration_no": reg.registration_no, "full_name": reg.full_name,
        "father_name": reg.father_name, "date_of_birth": reg.date_of_birth.strftime("%d %b %Y") if reg.date_of_birth else "",
        "gender": gender_label, "category": category_label, "class_level": class_label, "subject": reg.subject,
        "school_name": reg.school_name,
        "id_proof": f"{ {'school_id': 'School ID Card', 'college_id': 'College ID Card', 'aadhaar': 'Aadhaar Number', 'government_id': 'Other Government ID Card'}.get(reg.id_proof_type, 'Aadhaar Number' if reg.aadhaar_last4 else '') } · •••• {reg.id_proof_number_last4 or reg.aadhaar_last4}" if (reg.id_proof_number_last4 or reg.aadhaar_last4) else "",
        "slot": slot.label if slot else "",
        "exam_date": exam.exam_date.strftime("%a, %d %b %Y"),
        "reporting_time": reporting.strftime("%I:%M %p").lstrip("0") if reporting else "",
        "exam_time": (window or exam.exam_time) if online else ((slot.slot_time if slot else "") or exam.exam_time),
        "duration": f"{exam.online_duration_minutes} minutes" if exam.online_duration_minutes else "",
        "venue": (f"Sign in at {site.split('://', 1)[-1]}/stre/candidate/login on the exam date and start the exam inside the window."
                  if online else ((slot.venue if slot and slot.venue else "") or exam.venue)),
        "instructions": exam.instructions,
        "verify_url": f"{site}/stre/verify/{reg.roll_no}",
        "issued_on": f"{issued:%d %b %Y}",
    }

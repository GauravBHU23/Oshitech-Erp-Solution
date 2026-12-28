"""STRE question paper (study copy) and attendance register PDFs — one layout for both backends
(no Django/FastAPI imports here), in the same visual language as the admit card and slip."""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .admit_card_layout import ACCENT, ACCENT_PALE, BODY, INK, LINE, MUTED, PALE, _box, _fit, _label, _t, _wrap, draw_authority_signature

GREEN = colors.HexColor("#047857")
RED = colors.HexColor("#b91c1c")
AMBER = colors.HexColor("#b45309")
SKY = colors.HexColor("#0369a1")
ZEBRA = colors.HexColor("#f8fafc")


class _NumberedCanvas(canvas.Canvas):
    """Writes "Page X of Y" once the total page count is known."""

    def __init__(self, *args, footer_left="", margin=36, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages = []
        self._footer_left = footer_left
        self._margin = margin

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            w, _h = self._pagesize
            self.setStrokeColor(LINE)
            self.setLineWidth(0.8)
            # Same footer position and style as the admit card and registration slip.
            self.line(self._margin, 46, w - self._margin, 46)
            self.setFillColor(MUTED)
            self.setFont("Helvetica", 7)
            self.drawString(self._margin, 34, _fit(self._footer_left, "Helvetica", 7, w * 0.7))
            self.drawRightString(w - self._margin, 34, f"Page {self._pageNumber} of {total}")
            super().showPage()
        super().save()


def _header(pdf, W, H, m, *, title, kicker, pill, logo_path, right=None):
    """White header shared by all STRE documents. Returns the y just below it."""
    pdf.setFillColor(ACCENT)
    pdf.rect(0, H - 8, W, 8, fill=1, stroke=0)
    top = H - 30  # same header metrics as the admit card and registration slip
    if logo_path:
        try:
            pdf.drawImage(str(logo_path), m, top - 52, 52, 52, mask="auto")
        except Exception:  # noqa: BLE001
            pass
    tx = m + 64
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 7.5)
    pdf.drawString(tx, top - 8, _t(kicker))
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(tx, top - 27, _fit(title, "Helvetica-Bold", 15, W - tx - m - 160))
    pw = stringWidth(pill, "Helvetica-Bold", 8.5) + 18
    pdf.setFillColor(ACCENT)
    pdf.roundRect(tx, top - 50, pw, 16, 8, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(tx + 9, top - 45, _t(pill))
    if right:
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawRightString(W - m, top - 8, _t(right[0]).upper())
        pdf.setFillColor(INK)
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawRightString(W - m, top - 24, _t(right[1]))
    y = top - 64
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(1)
    pdf.line(m, y, W - m, y)
    return y


def _kicker(title):
    return "OSHITECH  ·  STRE EXAM CELL" if _t(title).upper() == "STUDENT TALENT RECOGNITION EXAM" else "STUDENT TALENT RECOGNITION EXAM"


# ---------------------------------------------------------------- question paper


def render_question_paper(d, questions, *, logo_path=None, authority_signature_path=None):
    """d: {exam_title, exam_code, exam_date, negative_marking}. questions: [(text, marks, [option texts])]."""
    W, H = A4
    m = 36
    cw = W - 2 * m
    buf = BytesIO()
    pdf = _NumberedCanvas(buf, pagesize=A4, pageCompression=1, margin=m,
                          footer_left=f"{_t(d['exam_code'])}  ·  Question paper (study copy)  ·  Answers are not included")
    pdf.setTitle(f"STRE Question Paper - {d['exam_code']}")
    pdf.setAuthor("STRE Exam Cell, Oshitech")

    def page_top(first):
        y = _header(pdf, W, H, m, title=d["exam_title"], kicker=_kicker(d["exam_title"]),
                    pill=f"QUESTION PAPER  ·  STUDY COPY  ·  {_t(d['exam_code'])}", logo_path=logo_path,
                    right=("Exam date", d.get("exam_date") or "-"))
        if not first:
            return y - 18
        y -= 12
        total_marks = sum(float(q[1] or 0) for q in questions)
        neg = float(d.get("negative_marking") or 0)
        cells = [("Questions", str(len(questions))), ("Total marks", f"{total_marks:g}"),
                 ("Negative marking", f"-{neg:g} per wrong answer" if neg else "None"), ("Answer type", "Choose one option")]
        g = 8
        w = (cw - 3 * g) / 4
        for i, (label, value) in enumerate(cells):
            x = m + i * (w + g)
            _box(pdf, x, y - 40, w, 40, fill=ACCENT_PALE if i == 0 else PALE)
            _label(pdf, x + 9, y - 13, label)
            pdf.setFillColor(INK)
            pdf.setFont("Helvetica-Bold", 9.5)
            pdf.drawString(x + 9, y - 29, _fit(value, "Helvetica-Bold", 9.5, w - 14))
        y -= 52
        note = ("A study copy of the questions in the question bank, for practice before the exam. "
                "It does not contain the answers. The exam itself is held at the exam centre on its paper.")
        lines = _wrap(note, "Helvetica", 8.5, cw - 24)[:3]
        nh = 14 + 11 * len(lines)
        _box(pdf, m, y - nh, cw, nh, fill=colors.white)
        pdf.setFillColor(BODY)
        pdf.setFont("Helvetica", 8.5)
        ly = y - 15
        for part in lines:
            pdf.drawString(m + 12, ly, part)
            ly -= 11
        return y - nh - 20

    y = page_top(True)
    bottom = 58
    labels = "ABCDEF"
    for n, (text, marks, options) in enumerate(questions, start=1):
        q_lines = _wrap(text, "Helvetica-Bold", 10, cw - 70)
        opt_w = (cw - 34 - 10) / 2
        short = all(stringWidth(_t(o), "Helvetica", 9, ) <= opt_w - 22 for o in options)
        opt_lines = [_wrap(o, "Helvetica", 9, (opt_w if short else cw - 34) - 22) for o in options]
        if short:
            rows = [opt_lines[i:i + 2] for i in range(0, len(opt_lines), 2)]
            opt_h = sum(max(len(c) for c in row) * 11 + 9 for row in rows)
        else:
            opt_h = sum(len(c) * 11 + 9 for c in opt_lines)
        block = 12 + 13 * len(q_lines) + 6 + opt_h + 12
        # The last question keeps room for the exam authority's signature below it.
        if y - block - (72 if n == len(questions) else 0) < bottom:
            pdf.showPage()
            y = page_top(False)
        # number badge + marks
        pdf.setFillColor(ACCENT)
        pdf.roundRect(m, y - 14, 26, 18, 5, fill=1, stroke=0)
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawCentredString(m + 13, y - 8, str(n))
        mark_text = f"{float(marks or 0):g} mark{'s' if float(marks or 0) != 1 else ''}"
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica-Bold", 7.5)
        pdf.drawRightString(W - m, y - 8, mark_text.upper())
        pdf.setFillColor(INK)
        pdf.setFont("Helvetica-Bold", 10)
        qy = y - 8
        for part in q_lines:
            pdf.drawString(m + 34, qy, part)
            qy -= 13
        oy = qy - 4

        def option(x, top, idx, parts, width):
            pdf.setStrokeColor(LINE)
            pdf.setFillColor(colors.white)
            pdf.circle(x + 7, top - 3, 6.5, fill=1, stroke=1)
            pdf.setFillColor(ACCENT)
            pdf.setFont("Helvetica-Bold", 7.5)
            pdf.drawCentredString(x + 7, top - 5.6, labels[idx] if idx < len(labels) else str(idx + 1))
            pdf.setFillColor(BODY)
            pdf.setFont("Helvetica", 9)
            ty = top - 6
            for part in parts:
                pdf.drawString(x + 20, ty, part)
                ty -= 11

        if short:
            for r, row in enumerate(rows):
                for c, parts in enumerate(row):
                    option(m + 34 + c * (opt_w + 10), oy, r * 2 + c, parts, opt_w)
                oy -= max(len(p) for p in row) * 11 + 9
        else:
            for i, parts in enumerate(opt_lines):
                option(m + 34, oy, i, parts, cw - 34)
                oy -= len(parts) * 11 + 9
        y = oy - 4
        pdf.setStrokeColor(colors.HexColor("#eef0f4"))
        pdf.setLineWidth(0.8)
        pdf.line(m, y, W - m, y)
        y -= 14
    if not questions:
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(m, y, "No questions have been published yet.")
        y -= 20
    # Issued by the exam authority, signed like the admit card.
    if y - 70 < bottom:
        pdf.showPage()
        y = page_top(False)
    aw = cw * 0.25
    draw_authority_signature(pdf, W - m - aw, y - 64, aw, 58, authority_signature_path)
    pdf.showPage()
    pdf.save()
    return buf.getvalue()


# ---------------------------------------------------------------- attendance register


def render_attendance_sheet(d, rows, counts, *, mode="all", logo_path=None, authority_signature_path=None):
    """d: {exam_title, exam_code, exam_date, venue, reporting}. rows: monitor rows. counts: totals."""
    W, H = landscape(A4)
    m = 30
    title = "Offline attendance register" if mode == "offline" else "Attendance register"
    buf = BytesIO()
    pdf = _NumberedCanvas(buf, pagesize=(W, H), pageCompression=1, margin=m,
                          footer_left=f"{_t(d['exam_code'])}  ·  {title}  ·  {len(rows)} candidate(s)  ·  Candidate's signature confirms attendance")
    pdf.setTitle(f"{d['exam_code']} - {title}")
    pdf.setAuthor("STRE Exam Cell, Oshitech")
    cols = [("#", 24), ("Reg. no.", 86), ("Roll no.", 66), ("Candidate", 120), ("School / college", 114),
            ("Class / slot", 88), ("Subject", 70), ("Mode", 44), ("Attendance", 64), ("Signature", 0)]
    fixed = sum(w for _, w in cols)
    cols[-1] = ("Signature", W - 2 * m - fixed)

    def page_top(first):
        y = _header(pdf, W, H, m, title=d["exam_title"], kicker=_kicker(d["exam_title"]),
                    pill=f"{title.upper()}  ·  {_t(d['exam_code'])}", logo_path=logo_path,
                    right=("Exam date", d.get("exam_date") or "-"))
        y -= 10
        if first:
            metrics = [("Applications", counts.get("total", 0), ACCENT), ("Eligible", counts.get("eligible", 0), ACCENT),
                       ("Online", counts.get("online", 0), SKY), ("Offline", counts.get("offline", 0), AMBER),
                       ("Present", counts.get("present", 0), GREEN), ("Absent", counts.get("absent", 0), RED),
                       ("Not marked", counts.get("pending", 0), MUTED)]
            g = 6
            w = (W - 2 * m - g * (len(metrics) - 1)) / len(metrics)
            for i, (label, value, color) in enumerate(metrics):
                x = m + i * (w + g)
                _box(pdf, x, y - 36, w, 36)
                pdf.setFillColor(color)
                pdf.rect(x, y - 36, 3, 36, fill=1, stroke=0)
                _label(pdf, x + 10, y - 12, label)
                pdf.setFillColor(INK)
                pdf.setFont("Helvetica-Bold", 13)
                pdf.drawString(x + 10, y - 29, str(value))
            y -= 44
            _box(pdf, m, y - 24, W - 2 * m, 24, fill=colors.white)
            _label(pdf, m + 10, y - 15, "Venue")
            pdf.setFillColor(INK)
            pdf.setFont("Helvetica-Bold", 8.5)
            pdf.drawString(m + 50, y - 15.5, _fit(d.get("venue") or "As printed on the admit card", "Helvetica-Bold", 8.5, (W - 2 * m) * 0.62))
            pdf.drawRightString(W - m - 10, y - 15.5, _t(d.get("reporting") or "-"))
            pdf.setFillColor(MUTED)
            pdf.setFont("Helvetica-Bold", 6.8)
            pdf.drawRightString(W - m - 14 - stringWidth(_t(d.get("reporting") or "-"), "Helvetica-Bold", 8.5), y - 15, "REPORTING  ")
            y -= 32
        pdf.setFillColor(ACCENT)
        pdf.roundRect(m, y - 20, W - 2 * m, 20, 4, fill=1, stroke=0)
        x = m
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 7.5)
        for label, w in cols:
            pdf.drawString(x + 6, y - 13, label.upper())
            x += w
        return y - 20

    y = page_top(True)
    status_color = {"PRESENT": GREEN, "ABSENT": RED}
    for i, row in enumerate(rows, start=1):
        attendance = str(row.get("attendance") or "pending").upper()
        class_slot = " / ".join(v for v in (str(row.get("class_level") or ""), str(row.get("slot") or "")) if v) or "-"
        values = [str(i), row.get("registration_no"), row.get("roll_no") or "-", row.get("name"), row.get("school_name") or "-",
                  class_slot, row.get("subject") or "-", str(row.get("exam_mode") or "").title(),
                  "Not marked" if attendance == "PENDING" else attendance.title(), ""]
        wrapped_cells = {}
        max_lines = 1
        for c in (3, 4):
            wrapped_cells[c] = _wrap(values[c], "Helvetica-Bold" if c == 3 else "Helvetica", 8, cols[c][1] - 12) or ["-"]
            max_lines = max(max_lines, len(wrapped_cells[c]))
        row_h = max(30, 12 + 10 * max_lines)
        if y - row_h < 56:
            pdf.showPage()
            y = page_top(False)
        if i % 2 == 0:
            pdf.setFillColor(ZEBRA)
            pdf.rect(m, y - row_h, W - 2 * m, row_h, fill=1, stroke=0)
        x = m
        for c, ((_, w), value) in enumerate(zip(cols, values)):
            bold = c in (1, 3)
            pdf.setFillColor(status_color.get(attendance, MUTED) if c == 8 else (INK if bold else BODY))
            font = "Helvetica-Bold" if bold or c == 8 else "Helvetica"
            pdf.setFont(font, 8)
            lines = wrapped_cells.get(c, [_fit(value, font, 8, w - 10)])
            for line_no, line in enumerate(lines):
                pdf.drawString(x + 6, y - 12 - line_no * 10, line)
            if c == len(cols) - 1:
                pdf.setStrokeColor(colors.HexColor("#94a3b8"))
                pdf.setLineWidth(0.6)
                pdf.line(x + 8, y - 22, x + w - 10, y - 22)
            x += w
        pdf.setStrokeColor(LINE)
        pdf.setLineWidth(0.6)
        pdf.line(m, y - row_h, W - m, y - row_h)
        y -= row_h
    if not rows:
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(m + 6, y - 18, "No candidates in this register.")
        y -= row_h
    # Invigilator signs on exam day; the register is issued under the exam authority's signature.
    if y - 90 < 56:
        pdf.showPage()
        y = page_top(False)
    y -= 24
    pdf.setStrokeColor(colors.HexColor("#94a3b8"))
    pdf.line(m, y - 40, m + 220, y - 40)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(m, y - 50, "Invigilator's name & signature")
    aw = 170
    draw_authority_signature(pdf, W - m - aw, y - 58, aw, 58, authority_signature_path)
    pdf.showPage()
    pdf.save()
    return buf.getvalue()

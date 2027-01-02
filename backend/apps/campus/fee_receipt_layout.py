"""School Fee Payment Receipt PDF — one pure ReportLab layout for both Django and FastAPI
(no Django/FastAPI imports here)."""

from datetime import datetime
from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

INK = colors.HexColor("#0f172a")
BODY = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748b")
LINE = colors.HexColor("#cbd5e1")
SOFT = colors.HexColor("#f8fafc")
EMERALD = colors.HexColor("#047857")
EMERALD_PALE = colors.HexColor("#ecfdf5")
EMERALD_LINE = colors.HexColor("#a7f3d0")
HEADER_BG = colors.HexColor("#0f172a")


def _t(value) -> str:
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    return text.encode("latin-1", "replace").decode("latin-1")


def _fit(text: str, font: str, size: float, width: float) -> str:
    clean = _t(text)
    if stringWidth(clean, font, size) <= width:
        return clean
    while clean and stringWidth(clean + "...", font, size) > width:
        clean = clean[:-1]
    return (clean + "...") if clean else ""


def _rupees(amount) -> str:
    val = Decimal(str(amount or 0))
    return f"Rs. {val:,.2f}"


def amount_in_words(value) -> str:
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


def render_fee_receipt_pdf(d: dict) -> bytes:
    """Render an A4 school fee payment receipt PDF from a plain dict."""
    W, H = A4
    m = 36
    cw = W - 2 * m
    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    pdf.setTitle(f"Fee Receipt - {d.get('receipt_no', '')}")
    pdf.setAuthor(_t(d.get("school_name") or "Oshitech Education ERP"))

    # Outer border
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(1)
    pdf.rect(m - 12, 32, cw + 24, H - 64, stroke=1, fill=0)

    # Dark header band + emerald accent line
    header_h = 84
    header_y = H - 32 - header_h
    pdf.setFillColor(HEADER_BG)
    pdf.rect(m - 12, header_y, cw + 24, header_h, fill=1, stroke=0)
    pdf.setFillColor(EMERALD)
    pdf.rect(m - 12, header_y, cw + 24, 5, fill=1, stroke=0)

    school_name = _t(d.get("school_name") or "School")
    badge_w = 88
    pdf.setFillColor(EMERALD)
    pdf.roundRect(m, header_y + 20, 44, 44, 8, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(m + 22, header_y + 35, school_name[:1].upper() or "S")

    tx = m + 58
    text_w = cw - 58 - badge_w - 16
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(tx, header_y + 46, _fit(school_name.upper(), "Helvetica-Bold", 15, text_w))
    addr = ", ".join(p for p in [d.get("school_address"), d.get("school_city"), d.get("school_state"), d.get("school_pincode")] if p)
    if d.get("school_phone"):
        addr = f"{addr}  |  Ph: {d['school_phone']}" if addr else f"Ph: {d['school_phone']}"
    pdf.setFillColor(colors.HexColor("#cbd5e1"))
    pdf.setFont("Helvetica", 8.5)
    pdf.drawString(tx, header_y + 28, _fit(addr, "Helvetica", 8.5, text_w))

    bx = W - m - badge_w
    pdf.setFillColor(colors.HexColor("#1e293b"))
    pdf.setStrokeColor(colors.HexColor("#475569"))
    pdf.roundRect(bx, header_y + 24, badge_w, 36, 6, fill=1, stroke=1)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawCentredString(bx + badge_w / 2, header_y + 44, "FEE")
    pdf.drawCentredString(bx + badge_w / 2, header_y + 32, "RECEIPT")

    # Meta row
    y = header_y - 24
    meta = [
        ("RECEIPT NO.", d.get("receipt_no") or "-"),
        ("PAYMENT DATE", d.get("paid_on") or "-"),
        ("INVOICE NO.", d.get("invoice_no") or "-"),
        ("MODE", str(d.get("mode") or "-").upper()),
    ]
    col_w = cw / 4
    for i, (label, val) in enumerate(meta):
        x = m + i * col_w
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica-Bold", 7.2)
        pdf.drawString(x, y, label)
        pdf.setFillColor(INK)
        pdf.setFont("Helvetica-Bold", 10.5)
        pdf.drawString(x, y - 16, _fit(val, "Helvetica-Bold", 10.5, col_w - 10))
        pdf.setStrokeColor(LINE)
        pdf.setLineWidth(0.7)
        pdf.line(x, y - 24, x + col_w - 10, y - 24)

    # Received from / Reference
    y -= 48
    half = cw / 2
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 7.2)
    pdf.drawString(m, y, "RECEIVED FROM")
    pdf.drawString(m + half + 10, y, "PAYMENT REFERENCE")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(m, y - 16, _fit(d.get("student_name") or "-", "Helvetica-Bold", 11, half - 14))
    pdf.drawString(m + half + 10, y - 16, _fit(d.get("reference") or "-", "Helvetica-Bold", 11, half - 14))
    sub = f"Admission no.: {d.get('admission_no') or '-'}"
    if d.get("class_level"):
        sub += f"  |  Class: {d['class_level']}"
    pdf.setFillColor(BODY)
    pdf.setFont("Helvetica", 8.8)
    pdf.drawString(m, y - 30, _fit(sub, "Helvetica", 8.8, half - 14))

    # Amount highlight box
    y -= 52
    amount_val = Decimal(str(d.get("amount") or 0))
    adjusted_val = Decimal(str(d.get("adjustment_total") or 0))
    net_val = amount_val - adjusted_val
    pdf.setFillColor(EMERALD_PALE)
    pdf.setStrokeColor(EMERALD_LINE)
    pdf.roundRect(m, y - 42, cw, 42, 6, fill=1, stroke=1)
    pdf.setFillColor(EMERALD)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(m + 14, y - 16, "AMOUNT RECEIVED" if adjusted_val <= 0 else "NET AMOUNT RECEIVED")
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(m + 14, y - 34, _rupees(net_val if adjusted_val > 0 else amount_val))
    pdf.setFillColor(EMERALD)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawRightString(W - m - 14, y - 24, "STATUS: PAID")

    # Particulars table
    y -= 66
    pdf.setFillColor(SOFT)
    pdf.setStrokeColor(LINE)
    pdf.rect(m, y - 22, cw, 22, fill=1, stroke=1)
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(m + 10, y - 14, "PARTICULARS")
    pdf.drawRightString(W - m - 10, y - 14, "AMOUNT (INR)")
    y -= 22

    rows: list[tuple[str, str, bool]] = [
        (d.get("invoice_title") or "School fee", _rupees(d.get("invoice_amount")), False),
    ]
    if Decimal(str(d.get("invoice_discount") or 0)) > 0:
        rows.append(("Less: discount / scholarship", f"- {_rupees(d.get('invoice_discount'))}", False))
    if Decimal(str(d.get("invoice_fine") or 0)) > 0:
        rows.append(("Add: late fine", _rupees(d.get("invoice_fine")), False))
    rows.append(("Amount received now", _rupees(amount_val), True))
    for adj in d.get("adjustments") or []:
        label = f"{adj.get('label', 'Adjustment')} ({adj.get('effective_date', '')} | {adj.get('reference', '')})"
        rows.append((label, f"- {_rupees(adj.get('amount'))}", False))
    if adjusted_val > 0:
        rows.append(("Net received after adjustments", _rupees(net_val), True))
    rows.append(("Balance remaining on this invoice", _rupees(d.get("invoice_balance")), False))

    row_h = 24
    for label, val, bold in rows:
        pdf.setFillColor(SOFT if bold else colors.white)
        pdf.setStrokeColor(LINE)
        pdf.rect(m, y - row_h, cw, row_h, fill=1, stroke=1)
        pdf.setFillColor(INK if bold else BODY)
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", 9)
        pdf.drawString(m + 10, y - 15, _fit(label, "Helvetica-Bold" if bold else "Helvetica", 9, cw - 130))
        pdf.drawRightString(W - m - 10, y - 15, val)
        y -= row_h

    # In words
    y -= 24
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(m, y, "In words: ")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(m + 48, y, _fit(amount_in_words(amount_val), "Helvetica", 9, cw - 52))

    # Signatory section
    sig_y = 104
    pdf.setFillColor(BODY)
    pdf.setFont("Helvetica", 8.5)
    pdf.drawString(m, sig_y, f"Received by: {_fit(d.get('received_by_name') or 'School office', 'Helvetica', 8.5, 220)}")
    pdf.setStrokeColor(MUTED)
    pdf.setLineWidth(0.8)
    pdf.line(W - m - 150, sig_y + 14, W - m, sig_y + 14)
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawCentredString(W - m - 75, sig_y, "Authorised signatory")

    # Footer
    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(0.6)
    pdf.line(m, 58, W - m, 58)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(m, 44, "This is a computer-generated fee payment receipt from Oshitech Education ERP.")
    pdf.drawRightString(W - m, 44, f"Generated {datetime.now().strftime('%d %b %Y')}")

    pdf.showPage()
    pdf.save()
    return buf.getvalue()

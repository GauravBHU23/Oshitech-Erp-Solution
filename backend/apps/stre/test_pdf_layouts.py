from django.test import SimpleTestCase
from reportlab.pdfbase.pdfmetrics import stringWidth

from .registration_slip_layout import _wrap_identifier, render_registration_slip


class StrePdfLayoutTests(SimpleTestCase):
    def test_long_payment_reference_wraps_without_losing_characters(self):
        reference = "OM26122814195809XYZ0012345678901234567890ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789ABCDEFGHIJKLMN"
        lines = _wrap_identifier(reference, "Helvetica-Bold", 8.5, 244)

        self.assertGreater(len(lines), 1)
        self.assertEqual("".join(lines), reference)
        self.assertTrue(all(stringWidth(line, "Helvetica-Bold", 8.5) <= 244 for line in lines))

    def test_unpaid_offline_slip_uses_online_payment_instructions(self):
        import base64
        import re
        import zlib

        pdf = render_registration_slip({
            "exam_title": "STRE 2026", "exam_code": "STRE26", "exam_mode": "offline",
            "paid": False, "free": False, "admit_card_issued": False, "amount": 200,
            "registration_no": "STRE26-000001", "roll_no": "", "full_name": "Test Student",
            "father_name": "Test Parent", "date_of_birth": "01 Jan 2010", "gender": "Male",
            "category": "General", "class_level": "Class 10", "subject": "Math",
            "school_name": "Test School", "address": "123 Street", "mobile": "9876543210",
            "email": "test@example.com", "slot": "", "exam_date": "01 Jun 2026",
            "reporting_time": "9:00 AM", "exam_time": "10:00 AM", "duration": "",
            "venue": "Test School", "method_label": "-", "payment_reference": "",
            "paid_on": "", "status_url": "https://example.com/stre/status#token=abc",
            "registered_on": "01 May 2026", "generated_on": "01 May 2026", "site": "example.com",
        })
        chunks = []
        for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf, re.S):
            raw = match.group(1).strip()
            try:
                if raw.endswith(b"~>"):
                    raw = base64.a85decode(raw if raw.startswith(b"<~") else b"<~" + raw, adobe=True)
                chunks.append(zlib.decompress(raw).decode("latin1", errors="ignore"))
            except Exception:
                continue
        text = "\n".join(chunks)
        self.assertIn("Online, from the status page", text)
        self.assertIn("Pay the fee online from your status page.", text)
        self.assertNotIn("Cash at the exam cell", text)
        self.assertNotIn("FOR EXAM CELL USE", text)

    def test_stre_and_school_fee_receipt_pdfs_render_cleanly(self):
        import base64
        import re
        import zlib
        from datetime import date, datetime, timezone
        from decimal import Decimal
        from types import SimpleNamespace

        from apps.campus.fee_receipt_layout import render_fee_receipt_pdf
        from .receipt_layout import payment_receipt_data, render_payment_receipt

        def extract(pdf_bytes):
            chunks = []
            for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.S):
                raw = match.group(1).strip()
                try:
                    if raw.endswith(b"~>"):
                        raw = base64.a85decode(raw if raw.startswith(b"<~") else b"<~" + raw, adobe=True)
                    chunks.append(zlib.decompress(raw).decode("latin1", errors="ignore"))
                except Exception:
                    continue
            return "\n".join(chunks)

        fee_pdf = render_fee_receipt_pdf({
            "receipt_no": "RCP-9001", "paid_on": "2027-01-01", "invoice_no": "INV-9001",
            "invoice_title": "Annual Fee", "invoice_amount": Decimal("1000"),
            "invoice_discount": Decimal("0"), "invoice_fine": Decimal("0"),
            "invoice_balance": Decimal("0"), "mode": "phonepe", "reference": "TXN-9001",
            "amount": Decimal("1000"), "adjustment_total": Decimal("0"), "adjustments": [],
            "student_name": "Riya Singh", "admission_no": "A-101", "class_level": "8",
            "received_by_name": "Office", "school_name": "Demo School",
        })
        self.assertIn("RCP-9001", extract(fee_pdf))
        self.assertIn("Riya Singh", extract(fee_pdf))

        exam = SimpleNamespace(title="STRE 2027", code="STRE27", exam_date=date(2027, 1, 31))
        reg = SimpleNamespace(
            exam_mode="offline", registration_no="STRE27-000011", roll_no="270011",
            full_name="Riya Singh", father_name="Sunil Singh", mobile="9876543210",
            email="riya@example.com", subject="Science", school_name="Demo School",
            amount=Decimal("100"), payment_method="phonepe", payment_reference="TXN-STRE-11",
            paid_at=datetime(2027, 1, 1, 9, 0, tzinfo=timezone.utc), access_token="tok-11",
        )
        stre_pdf = render_payment_receipt(payment_receipt_data(reg, exam, "https://oshitech.in", class_label="Class 8"))
        self.assertIn("RCP-STRE27-000011", extract(stre_pdf))
        self.assertIn("TXN-STRE-11", extract(stre_pdf))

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

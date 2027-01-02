import base64
import re
import unittest
import zlib
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace


def _extract_pdf_text(pdf: bytes) -> str:
    chunks = []
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf, re.S):
        raw = match.group(1).strip()
        try:
            if raw.endswith(b"~>"):
                raw = base64.a85decode(raw if raw.startswith(b"<~") else b"<~" + raw, adobe=True)
            chunks.append(zlib.decompress(raw).decode("latin1", errors="ignore"))
        except Exception:
            continue
    return "\n".join(chunks)


class ReceiptPdfTests(unittest.TestCase):
    def test_school_fee_receipt_pdf_renders_key_details(self):
        from app.campus.fee_receipt_layout import amount_in_words, render_fee_receipt_pdf

        pdf = render_fee_receipt_pdf({
            "receipt_no": "RCP-1001",
            "paid_on": "2027-01-01",
            "invoice_no": "INV-ABCD1234",
            "invoice_title": "Tuition Fee Q4",
            "invoice_amount": Decimal("2500.00"),
            "invoice_discount": Decimal("200.00"),
            "invoice_fine": Decimal("50.00"),
            "invoice_balance": Decimal("350.00"),
            "mode": "phonepe",
            "reference": "PP-REF-998877",
            "amount": Decimal("2000.00"),
            "adjustment_total": Decimal("0"),
            "adjustments": [],
            "student_name": "Aarav Kumar",
            "admission_no": "ADM-042",
            "class_level": "10",
            "received_by_name": "Accounts Desk",
            "school_name": "Model Public School",
            "school_address": "Main Road",
            "school_city": "Patna",
            "school_state": "Bihar",
            "school_pincode": "800001",
            "school_phone": "9876543210",
        })
        self.assertTrue(pdf.startswith(b"%PDF-"))
        text = _extract_pdf_text(pdf)
        self.assertIn("RCP-1001", text)
        self.assertIn("INV-ABCD1234", text)
        self.assertIn("Aarav Kumar", text)
        self.assertIn("PP-REF-998877", text)
        self.assertIn("Rs. 2,000.00", text)
        self.assertEqual(amount_in_words(Decimal("2000.50")), "Rupees Two Thousand and 50 Paise only.")

    def test_stre_payment_receipt_pdf_renders_key_details(self):
        from app.stre.receipt_layout import payment_receipt_data, render_payment_receipt

        exam = SimpleNamespace(title="STRE 2027", code="STRE27", exam_date=date(2027, 1, 31))
        reg = SimpleNamespace(
            exam_mode="offline",
            registration_no="STRE27-000010",
            roll_no="270010",
            full_name="Gaurav Kumar",
            father_name="Mahendra Sharma",
            mobile="9876543210",
            email="gaurav@example.com",
            subject="Mathematics",
            school_name="Gyan Deep School",
            amount=Decimal("200.00"),
            payment_method="phonepe",
            payment_reference="OM261229123456",
            paid_at=datetime(2027, 1, 1, 10, 30, tzinfo=timezone.utc),
            access_token="tok-abc",
        )
        data = payment_receipt_data(reg, exam, "https://oshitech.in", class_label="Graduation")
        pdf = render_payment_receipt(data)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        text = _extract_pdf_text(pdf)
        self.assertIn("RCP-STRE27-000010", text)
        self.assertIn("STRE27-000010", text)
        self.assertIn("Gaurav Kumar", text)
        self.assertIn("OM261229123456", text)
        self.assertIn("Rs. 200.00", text)
        self.assertIn("PhonePe", text)

    def test_fastapi_registers_receipt_pdf_routes(self):
        from app.campus.fees_router import payment_router
        from app.stre.admin_router import router as stre_admin_router
        from app.stre.public_router import router as stre_public_router

        payment_paths = {r.path for r in payment_router.routes}
        stre_public_paths = {r.path for r in stre_public_router.routes}
        stre_admin_paths = {r.path for r in stre_admin_router.routes}
        self.assertIn("/fee-payments/{payment_id}/receipt-pdf/", payment_paths)
        self.assertIn("/receipt/download/", stre_public_paths)
        self.assertIn("/admin/registrations/{reg_id}/receipt/", stre_admin_paths)


if __name__ == "__main__":
    unittest.main()

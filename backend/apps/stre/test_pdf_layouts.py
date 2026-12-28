from django.test import SimpleTestCase
from reportlab.pdfbase.pdfmetrics import stringWidth

from .registration_slip_layout import _wrap_identifier


class StrePdfLayoutTests(SimpleTestCase):
    def test_long_payment_reference_wraps_without_losing_characters(self):
        reference = "OM26122814195809XYZ0012345678901234567890ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789ABCDEFGHIJKLMN"
        lines = _wrap_identifier(reference, "Helvetica-Bold", 8.5, 244)

        self.assertGreater(len(lines), 1)
        self.assertEqual("".join(lines), reference)
        self.assertTrue(all(stringWidth(line, "Helvetica-Bold", 8.5) <= 244 for line in lines))

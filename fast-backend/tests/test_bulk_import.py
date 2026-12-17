import csv
import io
import unittest

from app.students.bulk_import import (
    _generate_password,
    _login_id,
    _parse_class,
    _parse_date,
    read_rows,
    template_file,
)
from app.core.errors import ApiError


class ParseClassTests(unittest.TestCase):
    def test_plain_digit(self):
        self.assertEqual(_parse_class("5"), "5")

    def test_strips_class_prefix(self):
        self.assertEqual(_parse_class("Class 10"), "10")

    def test_roman_numeral(self):
        self.assertEqual(_parse_class("IX"), "9")
        self.assertEqual(_parse_class("xii"), "12")

    def test_out_of_range_rejected(self):
        self.assertIsNone(_parse_class("13"))
        self.assertIsNone(_parse_class("0"))

    def test_garbage_rejected(self):
        self.assertIsNone(_parse_class("five"))


class ParseDateTests(unittest.TestCase):
    def test_dd_mm_yyyy(self):
        iso, err = _parse_date("15-08-2015")
        self.assertEqual(iso, "2015-08-15")
        self.assertIsNone(err)

    def test_excel_serial_date(self):
        iso, err = _parse_date(42000)  # a plausible Excel serial date
        self.assertIsNone(err)
        self.assertIsNotNone(iso)

    def test_blank_is_allowed(self):
        iso, err = _parse_date("")
        self.assertIsNone(iso)
        self.assertIsNone(err)

    def test_unparseable_text_errors(self):
        iso, err = _parse_date("not a date")
        self.assertIsNone(iso)
        self.assertIsNotNone(err)


class LoginIdTests(unittest.TestCase):
    def test_strips_non_alphanumerics(self):
        login = _login_id("2026-001", "AB-12")
        self.assertEqual(login, "2026001.ab12@student.local")

    def test_falls_back_to_random_slug_when_admission_no_is_empty(self):
        login = _login_id("", "sch")
        self.assertTrue(login.endswith(".sch@student.local"))
        self.assertNotEqual(login, ".sch@student.local")


class GeneratePasswordTests(unittest.TestCase):
    def test_has_word_and_six_digit_number(self):
        password = _generate_password()
        word, _, digits = password.partition("@")
        self.assertTrue(word.isalpha())
        self.assertEqual(len(digits), 6)
        self.assertTrue(digits.isdigit())


class ReadRowsTests(unittest.TestCase):
    def _csv_bytes(self, rows: list[list[str]]) -> bytes:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerows(rows)
        return out.getvalue().encode("utf-8")

    def test_parses_valid_csv(self):
        raw = self._csv_bytes([
            ["First name", "Admission no", "Class", "Father name", "Mother name"],
            ["Aarav", "2026001", "5", "Rakesh", "Sunita"],
        ])
        rows = read_rows("students.csv", raw)
        self.assertEqual(len(rows), 1)
        line, values = rows[0]
        self.assertEqual(values["first_name"], "Aarav")

    def test_rejects_missing_header(self):
        raw = self._csv_bytes([["Something", "Else"], ["a", "b"]])
        with self.assertRaises(ApiError) as raised:
            read_rows("students.csv", raw)
        self.assertIn("file", raised.exception.errors)

    def test_rejects_unsupported_extension(self):
        with self.assertRaises(ApiError):
            read_rows("students.txt", b"irrelevant")

    def test_rejects_xls(self):
        with self.assertRaises(ApiError) as raised:
            read_rows("students.xls", b"irrelevant")
        self.assertIn(".xlsx", str(raised.exception.errors))

    def test_skips_blank_rows(self):
        raw = self._csv_bytes([
            ["First name", "Admission no", "Class", "Father name", "Mother name"],
            ["", "", "", "", ""],
            ["Aarav", "2026001", "5", "Rakesh", "Sunita"],
        ])
        rows = read_rows("students.csv", raw)
        self.assertEqual(len(rows), 1)

    def test_rejects_file_too_large(self):
        raw = b"x" * (6 * 1024 * 1024)
        with self.assertRaises(ApiError) as raised:
            read_rows("students.csv", raw)
        self.assertIn("file", raised.exception.errors)


class TemplateFileTests(unittest.TestCase):
    def test_csv_template_round_trips_through_read_rows(self):
        content, mime, name = template_file("csv")
        self.assertEqual(mime, "text/csv")
        rows = read_rows(name, content)
        self.assertEqual(len(rows), 2)

    def test_xlsx_template_round_trips_through_read_rows(self):
        content, mime, name = template_file("xlsx")
        self.assertTrue(name.endswith(".xlsx"))
        rows = read_rows(name, content)
        self.assertEqual(len(rows), 2)

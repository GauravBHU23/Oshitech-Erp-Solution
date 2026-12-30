import unittest
from datetime import date

from pydantic import ValidationError

from app.core.demographics import STATE_LABELS
from app.stre.schemas import StreRegistrationCreate


def _base_payload(**overrides):
    data = {
        "first_name": "Aarav",
        "last_name": "Sharma",
        "father_name": "Rajesh Sharma",
        "date_of_birth": date(2012, 5, 10),
        "gender": "male",
        "caste_category": "general",
        "state_code": next(iter(STATE_LABELS)),
        "school_name": "Model Public School",
        "class_level": "8",
        "address": "Main Road, Patna",
        "mobile": "9876543210",
        "email": "aarav@example.com",
        "subject": "Mathematics",
        "aim_of_life": "Engineer",
        "interests": ["Reading"],
        "exam_mode": "offline",
    }
    data.update(overrides)
    return data


class StreIdProofSchemaTests(unittest.TestCase):
    def test_school_id_and_college_id_accept_alphanumeric_numbers(self):
        school_reg = StreRegistrationCreate(**_base_payload(id_proof_type="school_id", id_proof_number="SCH-2026-88"))
        college_reg = StreRegistrationCreate(**_base_payload(id_proof_type="college_id", id_proof_number="COL/99/12"))
        gov_reg = StreRegistrationCreate(**_base_payload(id_proof_type="government_id", id_proof_number="ABCDE1234F"))
        self.assertEqual((school_reg.id_proof_type, school_reg.id_proof_number), ("school_id", "SCH-2026-88"))
        self.assertEqual((college_reg.id_proof_type, college_reg.id_proof_number), ("college_id", "COL/99/12"))
        self.assertEqual((gov_reg.id_proof_type, gov_reg.id_proof_number), ("government_id", "ABCDE1234F"))

    def test_legacy_aadhaar_number_maps_to_id_proof_fields(self):
        reg = StreRegistrationCreate(**_base_payload(aadhaar_number="123456789012"))
        self.assertEqual(reg.id_proof_type, "aadhaar")
        self.assertEqual(reg.id_proof_number, "123456789012")

    def test_invalid_aadhaar_and_missing_id_proof_are_rejected(self):
        with self.assertRaises(ValidationError):
            StreRegistrationCreate(**_base_payload(id_proof_type="aadhaar", id_proof_number="12345"))
        with self.assertRaises(ValidationError):
            StreRegistrationCreate(**_base_payload(id_proof_type="invalid_type", id_proof_number="12345"))
        with self.assertRaises(ValidationError):
            StreRegistrationCreate(**_base_payload(id_proof_type="school_id", id_proof_number="   "))


if __name__ == "__main__":
    unittest.main()

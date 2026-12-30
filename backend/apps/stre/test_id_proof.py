from types import SimpleNamespace

from django.test import SimpleTestCase

from .serializers import StreAdminRegistrationSerializer


class StreIdProofSerializerTests(SimpleTestCase):
    def test_new_id_proof_fields_mask_number_and_preserve_type(self):
        obj = SimpleNamespace(
            id_proof_type="school_id",
            id_proof_number_last4="7890",
            aadhaar_last4="",
            aadhaar_encrypted="",
        )
        serializer = StreAdminRegistrationSerializer()
        self.assertEqual(serializer.get_id_proof_type(obj), "school_id")
        self.assertEqual(serializer.get_id_proof_number(obj), "•••• 7890")
        self.assertEqual(serializer.get_aadhaar_number(obj), "")

    def test_legacy_aadhaar_record_falls_back_to_aadhaar_type_and_last4(self):
        obj = SimpleNamespace(
            id_proof_type="",
            id_proof_number_last4="",
            aadhaar_last4="5809",
            aadhaar_encrypted="",
        )
        serializer = StreAdminRegistrationSerializer()
        self.assertEqual(serializer.get_id_proof_type(obj), "aadhaar")
        self.assertEqual(serializer.get_id_proof_number(obj), "•••• 5809")
        self.assertEqual(serializer.get_aadhaar_number(obj), "")

    def test_decryption_failure_falls_back_to_masked_aadhaar_last4(self):
        obj = SimpleNamespace(
            id_proof_type="aadhaar",
            id_proof_number_last4="5809",
            aadhaar_last4="5809",
            aadhaar_encrypted="not-a-valid-fernet-token",
        )
        serializer = StreAdminRegistrationSerializer()
        self.assertEqual(serializer.get_aadhaar_number(obj), "XXXX XXXX 5809")

    def test_id_proof_fields_exist_and_encrypted_value_is_excluded(self):
        fields = {f.name for f in StreAdminRegistrationSerializer.Meta.model._meta.get_fields()}
        self.assertIn("id_proof_type", fields)
        self.assertIn("id_proof_number_encrypted", fields)
        self.assertIn("id_proof_number_last4", fields)
        self.assertIn("id_proof_number_encrypted", StreAdminRegistrationSerializer.Meta.exclude)

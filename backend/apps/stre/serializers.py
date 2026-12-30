import re

from rest_framework import serializers

from apps.core.serializers import PdfAttachmentMixin

from apps.accounts.pii import decrypt_aadhaar, encrypt_aadhaar, encrypt_sensitive_id
from apps.accounts.serializers import validate_profile_photo_file
from apps.core.validators import normalize_mobile, validate_person_name

from .models import (
    CASTE_CATEGORY_CHOICES,
    CLASS_LEVEL_CHOICES,
    EXAM_MODE_CHOICES,
    GENDER_CHOICES,
    ID_PROOF_CHOICES,
    STATE_CHOICES,
    StreEmailLog,
    StreExam,
    StreExamAnswer,
    StreExamSession,
    StreExamSlot,
    StreFeedback,
    StreNotice,
    StreQuestion,
    StreQuestionOption,
    StreRegistration,
    StreSubject,
    StreSupportTicket,
)

INTEREST_OPTIONS = [
    "Game Development", "App Development", "Web Development", "Artificial Intelligence", "Robotics",
    "Coding / Programming", "Science Experiments", "Mathematics Olympiad", "Drawing & Painting", "Music",
    "Dance", "Sports", "Reading & Writing", "Public Speaking / Debate", "Photography", "Quiz",
]


class StreExamSerializer(serializers.ModelSerializer):
    registration_count = serializers.IntegerField(source="registrations.count", read_only=True)
    is_accepting = serializers.BooleanField(read_only=True)
    label = serializers.SerializerMethodField()  # exam-slots dropdown me readable naam

    class Meta:
        model = StreExam
        fields = "__all__"
        # Result ON/OFF sirf Results page se (wahan rank + email bhi hota hai)
        read_only_fields = ["id", "created_at", "updated_at", "results_published", "results_published_at"]

    def get_label(self, obj):
        return f"{obj.title} ({obj.code})"

    def validate_code(self, value):
        value = value.strip().upper()
        if not value.isalnum():
            raise serializers.ValidationError("Use letters and numbers only, e.g. STRE26.")
        return value

    def validate(self, attrs):
        from django.utils import timezone

        today = timezone.localdate()
        errors = {}
        last = attrs.get("last_date", getattr(self.instance, "last_date", None))
        exam = attrs.get("exam_date", getattr(self.instance, "exam_date", None))
        is_open = attrs.get("registration_open", getattr(self.instance, "registration_open", True))
        if self.instance is None and exam and exam < today:
            errors["exam_date"] = "The exam date cannot be in the past."
        # Naya exam ya last date badli ho: past date par registration kabhi khulega hi nahi
        if is_open and "last_date" in attrs and last and last < today:
            errors["last_date"] = f"The last date has already passed (today is {today:%d %b %Y}). Choose today or a future date, otherwise registration stays closed."
        elif last and exam and last > exam:
            errors["last_date"] = "The last date to register must be on or before the exam date."
        fee = attrs.get("fee", getattr(self.instance, "fee", 0))
        if fee is not None and fee < 0:
            errors["fee"] = "Fee cannot be negative."
        negative = attrs.get("negative_marking", getattr(self.instance, "negative_marking", 0))
        if negative is not None and negative < 0:
            errors["negative_marking"] = "Negative marking cannot be below 0. Use 0 for no negative marking."
        limits = attrs.get("section_time_limits", getattr(self.instance, "section_time_limits", {})) or {}
        duration = attrs.get("online_duration_minutes", getattr(self.instance, "online_duration_minutes", 90))
        if not isinstance(limits, dict):
            errors["section_time_limits"] = "Enter section times as a JSON object of section labels and minutes."
        else:
            clean_limits = {}
            for label, minutes in limits.items():
                try:
                    value = int(minutes)
                except (TypeError, ValueError):
                    errors["section_time_limits"] = "Each section time must be a whole number of minutes."
                    break
                if not str(label).strip() or isinstance(minutes, bool) or value < 1 or value > 180:
                    errors["section_time_limits"] = "Each section needs a label and a time from 1 to 180 minutes."
                    break
                clean_limits[str(label).strip()] = value
            if not errors and sum(clean_limits.values()) > duration:
                errors["section_time_limits"] = "The sum of section times cannot exceed the online exam duration."
            if not errors:
                attrs["section_time_limits"] = clean_limits
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class StreExamSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = StreExamSlot
        fields = ["id", "exam", "label", "reporting_time", "slot_time", "venue", "is_active"]

    def validate_label(self, value):
        return " ".join(value.split())


class StreQuestionOptionSerializer(serializers.ModelSerializer):
    """Admin-facing — includes is_correct. NEVER reuse this for candidate-facing
    payloads (see StreExamQuestionSerializer below, which deliberately omits it)."""

    class Meta:
        model = StreQuestionOption
        fields = ["id", "text", "is_correct", "order"]


class StreQuestionSerializer(serializers.ModelSerializer):
    """Admin question-bank editor: nested create/update of a question + its
    options in one request."""

    options = StreQuestionOptionSerializer(many=True)
    exam = serializers.PrimaryKeyRelatedField(read_only=True)
    exam_id = serializers.PrimaryKeyRelatedField(source="exam", queryset=StreExam.objects.all(), write_only=True)

    class Meta:
        model = StreQuestion
        fields = ["id", "exam", "exam_id", "subject", "class_band", "section", "text", "marks", "order", "is_active", "options", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_options(self, value):
        if len(value) < 2:
            raise serializers.ValidationError("Add at least 2 options.")
        if sum(1 for opt in value if opt.get("is_correct")) != 1:
            raise serializers.ValidationError("Exactly one option must be marked correct.")
        return value

    def create(self, validated_data):
        options = validated_data.pop("options")
        question = StreQuestion.objects.create(**validated_data)
        for order, opt in enumerate(options):
            StreQuestionOption.objects.create(question=question, order=opt.get("order", order), **{k: v for k, v in opt.items() if k != "order"})
        return question

    def update(self, instance, validated_data):
        options = validated_data.pop("options", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if options is not None:
            instance.options.all().delete()
            for order, opt in enumerate(options):
                StreQuestionOption.objects.create(question=instance, order=opt.get("order", order), **{k: v for k, v in opt.items() if k != "order"})
        return instance


class StreSubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = StreSubject
        fields = ["id", "name", "is_active"]

    def validate_name(self, value):
        value = " ".join(value.split())
        qs = StreSubject.objects.filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This subject already exists.")
        return value


def _image(value, label, max_mb):
    if value.size > max_mb * 1024 * 1024:
        raise serializers.ValidationError(f"{label} must be {max_mb} MB or smaller.")
    return validate_profile_photo_file(value)


def _capitalize_initials(value):
    result = []
    capitalize_next = True
    for char in value:
        if capitalize_next and char.isalpha():
            result.append(char.upper())
            capitalize_next = False
        else:
            result.append(char)
        if char.isspace() or char in "-'\u2019":
            capitalize_next = True
    return "".join(result)


def _capitalize_registration_text(attrs):
    for field in (
        "first_name", "last_name", "father_name", "school_name", "address",
        "subject", "subject_interest", "aim_of_life",
    ):
        if field in attrs:
            attrs[field] = _capitalize_initials(attrs[field])
    if "interests" in attrs:
        attrs["interests"] = [_capitalize_initials(item) for item in attrs["interests"]]


class StreRegistrationCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    email = serializers.EmailField()
    mobile = serializers.CharField(max_length=16)
    date_of_birth = serializers.DateField(error_messages={"invalid": "Enter date of birth as YYYY-MM-DD."})
    father_name = serializers.CharField(max_length=150)
    gender = serializers.ChoiceField(choices=GENDER_CHOICES)
    caste_category = serializers.ChoiceField(choices=CASTE_CATEGORY_CHOICES)
    state_code = serializers.ChoiceField(choices=STATE_CHOICES)
    school_name = serializers.CharField(max_length=200)
    class_level = serializers.ChoiceField(
        choices=[(value, label) for value, label in CLASS_LEVEL_CHOICES if value not in {"1", "2"}],
        error_messages={
            "invalid_choice": "STRE registration starts at Class 3. Select a valid class or qualification.",
            "required": "Select your class or qualification.",
        },
    )
    address = serializers.CharField(max_length=500)
    subject = serializers.CharField(max_length=100)
    subject_interest = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
    interests = serializers.ListField(child=serializers.CharField(max_length=60), allow_empty=False, max_length=15)
    aim_of_life = serializers.CharField(max_length=1000)
    id_proof_type = serializers.ChoiceField(choices=ID_PROOF_CHOICES, required=False)
    id_proof_number = serializers.CharField(max_length=100, required=False, allow_blank=True)
    aadhaar_number = serializers.RegexField(
        r"^\d{12}$", required=False, allow_blank=True, write_only=True,
        error_messages={"invalid": "Aadhaar number must have exactly 12 digits."},
    )
    photo = serializers.FileField()
    signature = serializers.FileField(required=False)
    slot = serializers.PrimaryKeyRelatedField(queryset=StreExamSlot.objects.filter(is_active=True), required=False, allow_null=True, default=None)
    email_token = serializers.CharField(write_only=True, required=False, allow_blank=True, default="")
    exam_mode = serializers.ChoiceField(choices=EXAM_MODE_CHOICES, required=False, default="offline")

    def validate_first_name(self, value):
        return validate_person_name(value)

    def validate_last_name(self, value):
        return validate_person_name(value)

    def validate_father_name(self, value):
        return validate_person_name(value)

    def validate_date_of_birth(self, value):
        from django.utils import timezone

        today = timezone.localdate()
        if value >= today:
            raise serializers.ValidationError("Date of birth must be in the past.")
        if today.year - value.year > 100:
            raise serializers.ValidationError("Enter a valid date of birth.")
        return value

    def validate_school_name(self, value):
        value = " ".join(value.split())
        if len(value) < 3:
            raise serializers.ValidationError("Enter your school's full name.")
        return value

    def validate_address(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Enter your full address (house, area, city, PIN code).")
        return value

    def validate_mobile(self, value):
        value = normalize_mobile(value)
        if not value:
            raise serializers.ValidationError("This field is required.")
        return value

    def validate_email(self, value):
        return value.strip().lower()

    def validate_subject(self, value):
        value = " ".join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError("Select or type a subject.")
        return value

    def validate_interests(self, value):
        cleaned = []
        for item in value:
            item = " ".join(item.split())
            if item and item.lower() not in [c.lower() for c in cleaned]:
                cleaned.append(item)
        if not cleaned:
            raise serializers.ValidationError("Choose at least one interest or skill.")
        return cleaned

    def validate_aim_of_life(self, value):
        value = value.strip()
        if len(value) < 5:
            raise serializers.ValidationError("Please write a few words about your aim in life.")
        return value

    def validate_photo(self, value):
        return _image(value, "Photo", 2)

    def validate_signature(self, value):
        return _image(value, "Signature", 1)

    def validate(self, attrs):
        from .security import check_email_token

        _capitalize_registration_text(attrs)
        legacy_aadhaar = attrs.pop("aadhaar_number", "").strip()
        proof_type = attrs.get("id_proof_type")
        proof_number = attrs.get("id_proof_number", "").strip()
        if not proof_type and legacy_aadhaar:
            proof_type = "aadhaar"
        if not proof_number and legacy_aadhaar:
            proof_number = legacy_aadhaar
        if not proof_type:
            raise serializers.ValidationError({"id_proof_type": "Select an identity document type."})
        if not proof_number:
            raise serializers.ValidationError({"id_proof_number": "Enter the identity document number."})
        if proof_type == "aadhaar" and not re.fullmatch(r"\d{12}", proof_number):
            raise serializers.ValidationError({"id_proof_number": "Aadhaar number must have exactly 12 digits."})
        attrs["id_proof_type"] = proof_type
        attrs["id_proof_number"] = proof_number
        exam = self.context["exam"]
        # Email OTP se verify hua ho tabhi registration
        check_email_token(attrs["email"], attrs.pop("email_token", ""))
        if StreRegistration.objects.filter(exam=exam, email=attrs["email"]).exists():
            raise serializers.ValidationError({"email": "This email is already registered for this exam. Use 'Check status' to see your registration."})
        if StreRegistration.objects.filter(exam=exam, mobile=attrs["mobile"]).exists():
            raise serializers.ValidationError({"mobile": "This mobile number is already registered for this exam."})
        slot = attrs.get("slot")
        if slot is not None and slot.exam_id != exam.id:
            raise serializers.ValidationError({"slot": "Select a valid slot for this exam."})
        elif slot is None and exam.slots.filter(is_active=True).exists():
            raise serializers.ValidationError({"slot": "Please select an exam slot."})
        return attrs

    def create(self, validated):
        exam = self.context["exam"]
        proof_type = validated.pop("id_proof_type")
        proof_number = validated.pop("id_proof_number")
        reg = StreRegistration(
            exam=exam,
            amount=exam.fee,
            id_proof_type=proof_type,
            id_proof_number_encrypted=encrypt_sensitive_id(proof_number),
            id_proof_number_last4=proof_number[-4:],
            aadhaar_encrypted=encrypt_aadhaar(proof_number) if proof_type == "aadhaar" else "",
            aadhaar_last4=proof_number[-4:] if proof_type == "aadhaar" else "",
            **validated,
        )
        if exam.fee <= 0:
            reg.status = StreRegistration.Status.PAID
            reg.payment_method = "free"
        reg.save()
        return reg


class StrePublicRegistrationSerializer(serializers.ModelSerializer):
    """Candidate ko dikhne wali jaankari (token ke saath)."""

    full_name = serializers.CharField(read_only=True)
    exam_title = serializers.CharField(source="exam.title", read_only=True)
    exam_date = serializers.DateField(source="exam.exam_date", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    results_published = serializers.BooleanField(source="exam.results_published", read_only=True)
    slot_label = serializers.CharField(source="slot.label", read_only=True, default="")
    slot_time = serializers.CharField(source="slot.slot_time", read_only=True, default="")

    class Meta:
        model = StreRegistration
        fields = [
            "results_published", "registration_no", "access_token", "full_name", "email", "mobile", "subject", "exam_title", "exam_date",
            "status", "status_label", "amount", "payment_method", "payment_reference", "paid_at", "roll_no",
            "admit_card_issued_at", "created_at", "payment_attempts", "last_payment_status", "last_payment_error",
            "slot_label", "slot_time", "exam_mode",
        ]


class StreAdminRegistrationSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    gender_label = serializers.CharField(source="get_gender_display", read_only=True)
    caste_category_label = serializers.CharField(source="get_caste_category_display", read_only=True)
    state_label = serializers.CharField(source="get_state_code_display", read_only=True)
    exam_title = serializers.CharField(source="exam.title", read_only=True)
    slot_label = serializers.CharField(source="slot.label", read_only=True, default="")
    id_proof_type = serializers.SerializerMethodField()
    id_proof_number = serializers.SerializerMethodField()
    aadhaar_number = serializers.SerializerMethodField()
    photo_url = serializers.SerializerMethodField()
    signature_url = serializers.SerializerMethodField()

    class Meta:
        model = StreRegistration
        exclude = ["aadhaar_encrypted", "id_proof_number_encrypted", "access_token", "photo", "signature"]

    def get_id_proof_type(self, obj):
        return obj.id_proof_type or ("aadhaar" if obj.aadhaar_last4 else "")

    def get_id_proof_number(self, obj):
        last4 = obj.id_proof_number_last4 or obj.aadhaar_last4
        return f"•••• {last4}" if last4 else ""

    def get_aadhaar_number(self, obj):
        try:
            aadhaar = decrypt_aadhaar(obj.aadhaar_encrypted) if obj.aadhaar_encrypted else ""
            return f"XXXX XXXX {aadhaar[-4:]}" if aadhaar else ""
        except Exception:  # noqa: BLE001
            return f"XXXX XXXX {obj.aadhaar_last4}"

    def get_photo_url(self, obj):
        return f"/api/v1/stre/admin/registrations/{obj.pk}/file/photo/" if obj.photo else None

    def get_signature_url(self, obj):
        return f"/api/v1/stre/admin/registrations/{obj.pk}/file/signature/" if obj.signature else None


class StreEmailLogSerializer(serializers.ModelSerializer):
    registration_no = serializers.CharField(source="registration.registration_no", read_only=True)
    candidate = serializers.CharField(source="registration.full_name", read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = StreEmailLog
        fields = ["id", "registration", "registration_no", "candidate", "batch", "kind", "kind_label", "subject", "to_email", "status", "error", "attempts", "created_at", "sent_at"]
        read_only_fields = fields


class StreAdminRegistrationUpdateSerializer(serializers.Serializer):
    """Admin candidate ki galti theek kar sake. Registration jaisi hi validation."""

    first_name = serializers.CharField(max_length=100, required=False)
    last_name = serializers.CharField(max_length=100, required=False)
    email = serializers.EmailField(required=False)
    mobile = serializers.CharField(max_length=16, required=False)
    father_name = serializers.CharField(max_length=150, required=False)
    gender = serializers.ChoiceField(choices=GENDER_CHOICES, required=False, allow_blank=True)
    caste_category = serializers.ChoiceField(choices=CASTE_CATEGORY_CHOICES, required=False, allow_blank=True)
    state_code = serializers.ChoiceField(choices=STATE_CHOICES, required=False, allow_blank=True)
    school_name = serializers.CharField(max_length=200, required=False)
    class_level = serializers.ChoiceField(choices=CLASS_LEVEL_CHOICES, required=False)
    address = serializers.CharField(max_length=500, required=False)
    subject = serializers.CharField(max_length=100, required=False)
    subject_interest = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    interests = serializers.ListField(child=serializers.CharField(max_length=60), required=False, allow_empty=False, max_length=15)
    aim_of_life = serializers.CharField(max_length=1000, required=False)
    id_proof_type = serializers.ChoiceField(choices=ID_PROOF_CHOICES, required=False)
    id_proof_number = serializers.CharField(max_length=100, required=False, allow_blank=False)
    aadhaar_number = serializers.RegexField(r"^\d{12}$", required=False, error_messages={"invalid": "Aadhaar number must have exactly 12 digits."})
    photo = serializers.FileField(required=False)
    signature = serializers.FileField(required=False)
    admin_note = serializers.CharField(max_length=300, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    login_enabled = serializers.BooleanField(required=False)

    validate_first_name = StreRegistrationCreateSerializer.validate_first_name
    validate_last_name = StreRegistrationCreateSerializer.validate_last_name
    validate_father_name = StreRegistrationCreateSerializer.validate_father_name
    validate_school_name = StreRegistrationCreateSerializer.validate_school_name
    validate_address = StreRegistrationCreateSerializer.validate_address
    validate_mobile = StreRegistrationCreateSerializer.validate_mobile
    validate_email = StreRegistrationCreateSerializer.validate_email
    validate_subject = StreRegistrationCreateSerializer.validate_subject
    validate_interests = StreRegistrationCreateSerializer.validate_interests
    validate_aim_of_life = StreRegistrationCreateSerializer.validate_aim_of_life
    validate_photo = StreRegistrationCreateSerializer.validate_photo
    validate_signature = StreRegistrationCreateSerializer.validate_signature
    validate_date_of_birth = StreRegistrationCreateSerializer.validate_date_of_birth

    def validate(self, attrs):
        _capitalize_registration_text(attrs)
        reg = self.instance
        current_type = reg.id_proof_type or ("aadhaar" if reg.aadhaar_last4 else "")
        proof_type = attrs.get("id_proof_type", current_type)
        if proof_type != current_type and "id_proof_number" not in attrs:
            raise serializers.ValidationError({"id_proof_number": "Enter the new identity document number when changing its type."})
        if "id_proof_number" in attrs and not proof_type:
            raise serializers.ValidationError({"id_proof_type": "Select an identity document type."})
        if proof_type == "aadhaar" and "id_proof_number" in attrs and not re.fullmatch(r"\d{12}", attrs["id_proof_number"].strip()):
            raise serializers.ValidationError({"id_proof_number": "Aadhaar number must have exactly 12 digits."})
        others = StreRegistration.objects.filter(exam=reg.exam).exclude(pk=reg.pk)
        if "email" in attrs and others.filter(email=attrs["email"]).exists():
            raise serializers.ValidationError({"email": "Another candidate is already registered with this email for this exam."})
        if "mobile" in attrs and others.filter(mobile=attrs["mobile"]).exists():
            raise serializers.ValidationError({"mobile": "Another candidate is already registered with this mobile number for this exam."})
        if attrs.get("login_enabled") and attrs.get("date_of_birth", reg.date_of_birth) is None:
            raise serializers.ValidationError({"login_enabled": "Set the candidate's date of birth before enabling portal login (it is used as the password)."})
        return attrs

    def update(self, reg, validated):
        changed = []
        proof_type = validated.pop("id_proof_type", None)
        proof_number = validated.pop("id_proof_number", None)
        aadhaar = validated.pop("aadhaar_number", None)
        if proof_number is not None:
            proof_type = proof_type or reg.id_proof_type or ("aadhaar" if reg.aadhaar_last4 else "")
            proof_number = proof_number.strip()
            reg.id_proof_type = proof_type
            reg.id_proof_number_encrypted = encrypt_sensitive_id(proof_number)
            reg.id_proof_number_last4 = proof_number[-4:]
            reg.aadhaar_encrypted = encrypt_aadhaar(proof_number) if proof_type == "aadhaar" else ""
            reg.aadhaar_last4 = proof_number[-4:] if proof_type == "aadhaar" else ""
            changed.extend(["id_proof_type", "id_proof_number"])
        if aadhaar:
            reg.id_proof_type = "aadhaar"
            reg.id_proof_number_encrypted = encrypt_sensitive_id(aadhaar)
            reg.id_proof_number_last4 = aadhaar[-4:]
            reg.aadhaar_encrypted = encrypt_aadhaar(aadhaar)
            reg.aadhaar_last4 = aadhaar[-4:]
            changed.extend(["id_proof_type", "id_proof_number"])
        old_files = []
        for field in ("photo", "signature"):
            if field in validated:
                old = getattr(reg, field)
                if old:
                    old_files.append(old)
                setattr(reg, field, validated.pop(field))
                changed.append(field)
        for field, value in validated.items():
            if getattr(reg, field) != value:
                setattr(reg, field, value)
                changed.append(field)
        reg.save()
        for old in old_files:
            try:
                old.delete(save=False)
            except Exception:  # noqa: BLE001 — purani file na mile to koi baat nahi
                pass
        self.changed_fields = changed
        return reg



class StreSupportCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    mobile = serializers.CharField(max_length=16)
    registration_no = serializers.CharField(max_length=30, required=False, allow_blank=True)
    category = serializers.ChoiceField(choices=StreSupportTicket.Category.choices)
    subject = serializers.CharField(max_length=160)
    message = serializers.CharField(max_length=3000)

    validate_name = StreRegistrationCreateSerializer.validate_first_name
    validate_mobile = StreRegistrationCreateSerializer.validate_mobile
    validate_email = StreRegistrationCreateSerializer.validate_email

    def validate_subject(self, value):
        value = " ".join(value.split())
        if len(value) < 3:
            raise serializers.ValidationError("Write a short subject (at least 3 letters).")
        return value

    def validate_message(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Please describe the problem in at least 10 characters.")
        return value

    def validate_registration_no(self, value):
        return value.strip().upper()

    def create(self, validated):
        reg = None
        if validated.get("registration_no"):
            reg = StreRegistration.objects.filter(registration_no=validated["registration_no"], mobile=validated["mobile"]).first()
        return StreSupportTicket.objects.create(registration=reg, **validated)


class StreFeedbackSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    design_rating = serializers.IntegerField(min_value=1, max_value=5)
    comments = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")


class StreFeedbackAdminSerializer(serializers.ModelSerializer):
    registration_no = serializers.CharField(source="registration.registration_no", read_only=True)
    roll_no = serializers.CharField(source="registration.roll_no", read_only=True)
    candidate = serializers.CharField(source="registration.full_name", read_only=True)
    exam = serializers.CharField(source="registration.exam.title", read_only=True)
    exam_id = serializers.UUIDField(source="registration.exam_id", read_only=True)

    class Meta:
        model = StreFeedback
        fields = ["id", "registration", "registration_no", "roll_no", "candidate", "exam", "exam_id", "rating", "design_rating", "comments", "submitted_at"]
        read_only_fields = fields


class StreSupportTicketSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    linked_registration_id = serializers.UUIDField(source="registration_id", read_only=True)
    linked_candidate = serializers.CharField(source="registration.full_name", read_only=True, default="")

    class Meta:
        model = StreSupportTicket
        fields = [
            "id", "ticket_no", "linked_registration_id", "linked_candidate", "registration_no", "name", "email", "mobile",
            "category", "category_label", "subject", "message", "status", "status_label", "admin_reply", "replied_at",
            "created_at", "updated_at",
        ]
        read_only_fields = [f for f in fields if f not in ("status", "admin_reply")]


class StreNoticeSerializer(PdfAttachmentMixin, serializers.ModelSerializer):
    attachment_path = "/api/v1/stre/notice-files/{id}/"

    class Meta:
        model = StreNotice
        fields = ["id", "title", "body", "is_pinned", "is_active", "publish_on", "expires_on", "created_at", "attachment", "attachment_url", "attachment_name", "remove_attachment"]
        extra_kwargs = {"is_active": {"default": True}}
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        start = attrs.get("publish_on", getattr(self.instance, "publish_on", None))
        end = attrs.get("expires_on", getattr(self.instance, "expires_on", None))
        if start and end and end < start:
            raise serializers.ValidationError({"expires_on": "The hide date must be on or after the publish date."})
        return attrs


class StreExamOptionOutSerializer(serializers.Serializer):
    """Candidate-safe option — is_correct is deliberately never included here."""

    id = serializers.UUIDField()
    text = serializers.CharField()


class StreExamQuestionOutSerializer(serializers.Serializer):
    """Candidate-safe question, built by the view from the shuffled order — never
    pass a StreQuestion/StreQuestionOption instance through a generic ModelSerializer
    here, or is_correct could leak."""

    id = serializers.UUIDField()
    subject = serializers.CharField(allow_blank=True)
    section = serializers.CharField()
    section_key = serializers.CharField()
    text = serializers.CharField()
    marks = serializers.DecimalField(max_digits=5, decimal_places=2)
    options = StreExamOptionOutSerializer(many=True)
    selected_option_id = serializers.UUIDField(allow_null=True)


class StreSnapshotUploadSerializer(serializers.Serializer):
    image = serializers.FileField()

    def validate_image(self, value):
        from PIL import Image

        if value.content_type != "image/jpeg":
            raise serializers.ValidationError("Upload a JPEG snapshot.")
        _image(value, "Snapshot", 1)
        try:
            value.seek(0)
            with Image.open(value) as photo:
                if photo.format != "JPEG" or max(photo.size) > 1920:
                    raise serializers.ValidationError("Upload a JPEG up to 1920 pixels per side.")
                photo.load()
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise serializers.ValidationError("Invalid JPEG snapshot.") from exc
        value.seek(0)
        value.name = "snapshot.jpg"
        return value


class StreExamCandidateSerializer(serializers.Serializer):
    full_name = serializers.CharField()
    roll_no = serializers.CharField()
    registration_no = serializers.CharField()
    exam_title = serializers.CharField()
    photo_url = serializers.CharField(allow_null=True)
    signature_url = serializers.CharField(allow_null=True)
    not_ready_reason = serializers.CharField(allow_null=True)
    pattern = serializers.SerializerMethodField()

    def get_pattern(self, obj):
        p = obj.get("pattern")
        if not p:
            return None
        return {**p, "total_marks": format(p["total_marks"].normalize(), "f"), "negative_marking": str(p["negative_marking"])}


class StreExamStateSerializer(serializers.Serializer):
    status = serializers.CharField()
    started_at = serializers.DateTimeField(allow_null=True)
    ends_at = serializers.DateTimeField(allow_null=True)
    remaining_seconds = serializers.IntegerField(allow_null=True)
    active_section_key = serializers.CharField(allow_null=True)
    active_section_label = serializers.CharField(allow_null=True)
    section_remaining_seconds = serializers.IntegerField(allow_null=True)
    section_number = serializers.IntegerField(allow_null=True)
    section_count = serializers.IntegerField()
    section_time_limits = serializers.DictField(child=serializers.IntegerField())
    questions = StreExamQuestionOutSerializer(many=True)
    score = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    total_marks = serializers.IntegerField(required=False)
    negative_marking = serializers.DecimalField(max_digits=4, decimal_places=2)
    warning_count = serializers.IntegerField()
    max_warnings = serializers.IntegerField()
    auto_submit_reason = serializers.CharField(allow_blank=True)
    correct_answers = serializers.IntegerField(required=False)
    wrong_answers = serializers.IntegerField(required=False)
    unanswered_answers = serializers.IntegerField(required=False)
    accuracy = serializers.FloatField(required=False)

"""Direct port of apps/core/validators.py's normalize_mobile/normalize_phone/
validate_person_name/validate_birth_date — the validators fast-backend's ported
apps need so far."""
import re
import unicodedata
from datetime import date

MOBILE_MESSAGE = "Enter a valid 10-digit mobile number, e.g. 9876543210."
PHONE_MESSAGE = "Enter a valid phone number."
NAME_MESSAGE = "Use letters only (spaces, . ' - allowed), at least 2 letters."


def normalize_mobile(value: str) -> str:
    """'+91 98765-43210' / '09876543210' -> '9876543210'. Blank allowed."""
    value = (value or "").strip()
    if not value:
        return ""
    digits = re.sub(r"[\s\-]", "", value)
    if digits.startswith("+91"):
        digits = digits[3:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValueError(MOBILE_MESSAGE)
    return digits


def normalize_phone(value: str) -> str:
    """Mobile ya landline (school office). Blank allowed."""
    value = (value or "").strip()
    if not value:
        return ""
    digits = re.sub(r"[\s\-]", "", value)
    if digits.startswith("+91"):
        digits = digits[3:]
    if not re.fullmatch(r"\d{8,12}", digits):
        raise ValueError(PHONE_MESSAGE)
    return digits


def validate_person_name(value: str, required: bool = True) -> str:
    """English/Hindi naam: sirf akshar (aur matras), space . ' - ; kam se kam 2 akshar."""
    value = " ".join((value or "").split())
    if not value:
        if required:
            raise ValueError("This field is required.")
        return ""
    letters = 0
    for ch in value:
        cat = unicodedata.category(ch)
        if cat.startswith("L"):
            letters += 1
        elif cat.startswith("M") or ch in " .'-":
            continue
        else:
            raise ValueError(NAME_MESSAGE)
    if letters < 2 or not unicodedata.category(value[0]).startswith("L"):
        raise ValueError(NAME_MESSAGE)
    return value


def validate_birth_date(value: date | None, min_age: int = 2, max_age: int = 100) -> date | None:
    if value is None:
        return value
    today = date.today()
    if value > today:
        raise ValueError("Date of birth cannot be in the future.")
    age = (today - value).days / 365.25
    if age < min_age:
        raise ValueError(f"The student must be at least {min_age} years old.")
    if age > max_age:
        raise ValueError("Please check the year of birth.")
    return value

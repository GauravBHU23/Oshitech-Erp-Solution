"""Port of Django's AUTH_PASSWORD_VALIDATORS (backend/config/settings/base.py):
MinimumLengthValidator, UserAttributeSimilarityValidator, CommonPasswordValidator,
NumericPasswordValidator — in that order, matching Django's validate_password()."""
import gzip
import re
from difflib import SequenceMatcher
from pathlib import Path

MIN_LENGTH = 10
MAX_SIMILARITY = 0.7
# This project's User model sets username = None (USERNAME_FIELD = "email"), so
# Django's DEFAULT_USER_ATTRIBUTES effectively only ever compares against these.
SIMILARITY_ATTRIBUTES = ("first_name", "last_name", "email")

_COMMON_PASSWORDS_PATH = Path(__file__).resolve().parent / "common-passwords.txt.gz"


def _load_common_passwords() -> frozenset[str]:
    with gzip.open(_COMMON_PASSWORDS_PATH, "rt", encoding="utf-8") as f:
        return frozenset(line.strip() for line in f)


_COMMON_PASSWORDS = _load_common_passwords()


def _exceeds_maximum_length_ratio(password: str, max_similarity: float, value: str) -> bool:
    """See Django's password_validation.py for the derivation of this bound —
    avoids running SequenceMatcher when the length difference alone already
    rules out similarity >= max_similarity."""
    pwd_len = len(password)
    length_bound_similarity = max_similarity / 2 * pwd_len
    value_len = len(value)
    return pwd_len >= 10 * value_len and value_len < length_bound_similarity


def user_similarity_attributes(*, first_name: str = "", last_name: str = "", email: str = "") -> dict[str, str]:
    """Convenience builder for the common call-site shape — pass only the fields
    the caller actually has (e.g. during registration, before a User row exists)."""
    return {"first_name": first_name, "last_name": last_name, "email": email}


def validate_password_strength(password: str, user_attributes: dict[str, str] | None = None) -> list[str]:
    """user_attributes: optional {"first_name": ..., "last_name": ..., "email": ...}
    (or any subset) for the similarity check — matches Django's `if not user: return`,
    this check is simply skipped when no attributes are passed."""
    errors = []
    if len(password) < MIN_LENGTH:
        errors.append(f"This password is too short. It must contain at least {MIN_LENGTH} characters.")

    if user_attributes:
        password_lower = password.lower()
        for attribute_name in SIMILARITY_ATTRIBUTES:
            value = user_attributes.get(attribute_name)
            if not value or not isinstance(value, str):
                continue
            value_lower = value.lower()
            value_parts = re.split(r"\W+", value_lower) + [value_lower]
            for value_part in value_parts:
                if _exceeds_maximum_length_ratio(password_lower, MAX_SIMILARITY, value_part):
                    continue
                if SequenceMatcher(a=password_lower, b=value_part).quick_ratio() >= MAX_SIMILARITY:
                    errors.append(f"The password is too similar to the {attribute_name.replace('_', ' ')}.")
                    break

    if password.lower().strip() in _COMMON_PASSWORDS:
        errors.append("This password is too common.")
    if password.isdigit():
        errors.append("This password is entirely numeric.")
    return errors

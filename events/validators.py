import re

from django.core.exceptions import ValidationError

PHONE_RE = re.compile(r"^\+?\d{10,13}$")


def clean_phone(value):
    """Strip spaces/dashes/brackets and validate a phone number (10-13 digits, optional +)."""
    cleaned = re.sub(r"[\s\-()]", "", value or "")
    if not PHONE_RE.match(cleaned):
        raise ValidationError("Enter a valid phone number with 10 to 13 digits (e.g. 9876543210).")
    return cleaned


def validate_phone(value):
    clean_phone(value)

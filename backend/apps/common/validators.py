"""Validators shared by several apps."""
from django.core.validators import RegexValidator

mobile_validator = RegexValidator(r"^9[678]\d{8}$", "Enter a 10-digit Nepali mobile number, e.g. 98XXXXXXXX.")

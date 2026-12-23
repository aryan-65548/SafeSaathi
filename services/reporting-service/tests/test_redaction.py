import pytest

from app.nlp_engine import redact_pii


@pytest.mark.parametrize("number", [
    "9876543210", "98765 43210", "98765-43210", "987-654-3210", "+91 98765 43210",
    "+919876543210", "09876543210", "98 76 54 32 10", "0261-2244100", "(0261) 2244100",
])
def test_phone_numbers_are_redacted(number):
    assert redact_pii(f"call {number} now") == "call [REDACTED_PHONE] now"


@pytest.mark.parametrize("text", [
    "on 2026-12-23 at 17:30", "bus 1204 to 395007", "at 21.170240, 72.831061", "he took 15000 rupees",
])
def test_other_numbers_are_kept(text):
    assert redact_pii(text) == text

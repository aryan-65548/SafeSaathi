import time

import pytest

from app.nlp_engine import classify_incident, extract_timeline, redact_pii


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


@pytest.mark.parametrize("text", ["asha.p-1@mail.example.co.in", "(asha@example.com)", "mail:asha@example.com"])
def test_emails_are_redacted(text):
    assert "asha" not in redact_pii(text)
    assert "[REDACTED_EMAIL]" in redact_pii(text)


@pytest.mark.parametrize("piece", ["x", "a@", "a.", "9 ", "91 ", "0", "not a ", "my name is "])
def test_long_text_cannot_freeze_the_server(piece):
    text = (piece * 5000)[:5000]
    started = time.perf_counter()
    redact_pii(text), classify_incident(text), extract_timeline(text)
    assert time.perf_counter() - started < 0.5  # one report once took 17 seconds


@pytest.mark.parametrize(("text", "expected"), [
    ("My name is Priya Shah, please help", "My name is [REDACTED_NAME], please help"),
    ("my name is priya and he hit me", "my name is [REDACTED_NAME] and he hit me"),
    ("a boy named Rahul from my college", "a boy named [REDACTED_NAME] from my college"),
    ("I told Mr. Mehta about it", "I told [REDACTED_NAME] about it"),
    ("I live at 12 Ring Road. He followed me", "I live at [REDACTED_ADDRESS]. He followed me"),
    ("he waited outside flat no 402", "he waited outside [REDACTED_ADDRESS]"),
    ("on a bike GJ 05 AB 1234 near VR Mall", "on a bike [REDACTED_VEHICLE] near VR Mall"),
    ("car gj05ab1234 sped off", "car [REDACTED_VEHICLE] sped off"),
])
def test_names_addresses_and_plates_are_redacted(text, expected):
    assert redact_pii(text) == expected
    assert redact_pii(expected) == expected  # it runs again on every read


@pytest.mark.parametrize("text", [
    "He shouted at me near the station at 5 am 2026", "They live there", "A man in a room full of people",
])
def test_ordinary_sentences_are_kept(text):
    assert redact_pii(text) == text

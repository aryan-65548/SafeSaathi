import pytest
from labelled_reports import LABELLED

from app.nlp_engine import classify_incident, extract_timeline


@pytest.mark.parametrize(("text", "category", "lowest", "highest"), LABELLED)
def test_labelled_reports(text, category, lowest, highest):
    result = classify_incident(text)
    assert result["category"] == category
    assert lowest <= result["severity"] <= highest


def test_timeline_matches_whole_words_only():
    timeline = extract_timeline("My name was shouted. A woman saw it.")
    assert timeline["when"] == "unknown time"  # "am" is inside "name"
    assert timeline["who"] == "unknown actor"  # "man" is inside "woman"

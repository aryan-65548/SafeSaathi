"""
Search quality. The floors sit just under the measured scores, so a change that
makes search worse fails here.
"""
import pytest
from app.laws import LAWS
from questions import TEST, TUNING


def key(law):
    return law["section_code"].replace("Section ", "").replace(" Act", "")


def score(search, questions):
    found = [({key(law) for law in search.search(question)}, wanted) for question, wanted in questions]
    return (
        sum(bool(laws & wanted) for laws, wanted in found if wanted),
        sum(not laws for laws, wanted in found if not wanted),
    )


def test_search_quality_on_unseen_questions(search):
    answered, refused = score(search, TEST)
    print(f"right law in the top 3: {answered}/24, unrelated refused: {refused}/10")
    assert answered >= 20
    assert refused >= 7


def test_search_quality_on_tuning_questions(search):
    answered, refused = score(search, TUNING)
    assert answered >= 42
    assert refused >= 15


@pytest.mark.parametrize(("question", "expected"), [
    ("What is Section 354D IPC?", ["78 BNS"]),
    ("what does 498A say", ["85 BNS"]),
    ("BNS 78", ["78 BNS"]),
    ("धारा 354 IPC क्या है", ["74 BNS"]),
    ("Section 76 IPC", []),  # not section 76 of the BNS
    ("Explain section 420 IPC", []),
])
def test_named_sections_are_looked_up(search, question, expected):
    assert [key(law) for law in search.search(question)] == expected


def test_questions_only_name_real_sections():
    known = {key(law) for law in LAWS}
    assert all(wanted <= known for _, wanted in TUNING + TEST)

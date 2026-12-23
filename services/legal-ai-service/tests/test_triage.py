import pytest
from app.triage import GREETING, THANKS, urgency


@pytest.mark.parametrize("text", [
    "A man is following me right now", "someone is chasing me now please", "He is outside my door", "help me", "HELP!!",
    "he has a knife", "they are trying to break in", "He is going to kill me", "I was raped", "I'm in danger",
    "बचाओ", "अभी एक आदमी मेरा पीछा कर रहा है", "वह मुझे मार डालेगा", "mujhe bachao", "abhi koi mera peecha kar raha hai",
    "બચાવો", "અત્યારે કોઈ મારો પીછો કરે છે",
])
def test_danger_is_noticed(text):
    assert urgency(text) == "danger"


@pytest.mark.parametrize("text", [
    "I want to die", "i dont want to live anymore", "thinking about suicide", "I will kill myself because he is outside my house",
    "मैं मरना चाहती हूं", "mujhe jeena nahi hai", "મારે મરી જવું છે",
])
def test_self_harm_comes_before_danger(text):
    assert urgency(text) == "self_harm"


@pytest.mark.parametrize("text", [
    "What is the punishment for stalking?", "Can you help me file an FIR?", "He hit me last year", "help me write a complaint",
    "मेरे पति मुझे मारते थे", "What does Section 78 BNS say now?",
])
def test_ordinary_questions_are_not_urgent(text):
    assert urgency(text) is None


def test_small_talk_must_be_the_whole_message():
    assert all(GREETING.fullmatch(t) for t in ("hi", "Hello!", "नमस्ते", "kem cho"))
    assert all(THANKS.fullmatch(t) for t in ("ok", "Thank you so much", "okay thanks"))
    for text in ("He hit me", "hi, my boss touched me", "ok but he hit me", "they looked at me", "thanks but what about the FIR?"):
        assert not GREETING.fullmatch(text) and not THANKS.fullmatch(text)

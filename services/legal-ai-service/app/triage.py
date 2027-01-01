"""
Spots messages that need a phone number before a legal answer. Plain rules, so
this works without AI and can't be talked out of it. When unsure it says
"urgent": an unneeded helpline costs nothing, a missed one might.
"""
import re

# From ncw.gov.in/other-useful-helplines and the Health Ministry's Tele-MANAS programme, December 2026
POLICE = {"name": "Emergency (police, ambulance)", "number": "112"}
WOMEN = {"name": "Women's helpline (Abhayam in Gujarat)", "number": "181"}
CYBER = {"name": "Cyber crime helpline", "number": "1930"}
CHILD = {"name": "Child helpline", "number": "1098"}
MENTAL_HEALTH = {"name": "Tele-MANAS (mental health, free, 24x7)", "number": "14416"}

SELF_HARM = re.compile(
    r"suicid|\b(?:kill(?:ing)?|hurt(?:ing)?|harm(?:ing)?) myself\b|\bend(?:ing)? my (?:own )?life\b"
    r"|\b(?:want|wish) (?:to die|i was dead|i were dead)\b|\bdon'?t want to (?:live|be alive)\b|\bno reason to live\b", re.IGNORECASE)

NOW = r"(?:right now|now|at this moment|as we speak|currently)"
DANGER = re.compile(
    rf"\b(?:follow|chas|attack|hitt|beat|touch|grop|threaten|hurt|stalk|wait)ing\b.{{0,40}}\b{NOW}\b"
    rf"|\b{NOW}\b.{{0,40}}\b(?:follow|chas|attack|hitt|beat|touch|grop|threaten|hurt|stalk)ing\b"
    r"|\b(?:is|are|he'?s|she'?s|they'?re) (?:standing |waiting )?(?:outside|at|inside|in) my (?:door|house|home|room|flat|gate)\b"
    r"|\b(?:break|broke|breaking|barging) (?:in|into)\b|\b(?:save|rescue) me\b|\bi(?:'m| am| feel) (?:in danger|not safe|unsafe)\b"
    r"|\b(?:has|have|holding|with) (?:a |an )?(?:knife|gun|acid|weapon)\b"
    r"|\b(?:going|trying|wants?|about) to (?:kill|rape|attack) (?:me|us)\b|\b(?:will|gonna) (?:kill|rape) me\b"
    r"|\bi (?:was|have been|got|am being|just got) raped\b|^\W*(?:please )?help(?: me)?(?: please| now| fast)*\W*$", re.IGNORECASE)

# The whole message, so "He hit me" is never mistaken for "hi"
GREETING = re.compile(
    r"\W*(?:hi+|hello|hey|namaste|good (?:morning|afternoon|evening))(?:[ ,]+(?:there|vidhi))?\W*"
    r"|\W*(?:who are you|what(?: i|')s your name)\W*",
    re.IGNORECASE)
THANKS = re.compile(r"\W*(?:ok(?:ay)?[ ,]*)?(?:thanks?(?: you)?(?: so much| a lot)?)\W*|\W*ok(?:ay)?\W*",
                    re.IGNORECASE)

ANSWERS = {
    "danger": "If you are in danger right now, call 112 or press the SOS button in this app. If you can, move towards people "
              "or a lit, open shop, and share your location with someone you trust. The women's helpline is 181. "
              "Your rights can wait: get safe first, then I can help with the legal steps.",
    "self_harm": "I'm really glad you told me, and I'm sorry it hurts this much. Please talk to someone now: Tele-MANAS is free, open day "
              "and night, and speaks many Indian languages, on 14416. If you might act on these thoughts, call 112. If you can, "
              "stay with someone you trust until you've spoken to them.",
}


def urgency(text: str):
    """"self_harm", "danger" or None."""
    if SELF_HARM.search(text):
        return "self_harm"
    return "danger" if DANGER.search(text) else None


def helplines(urgent, laws: list) -> list:
    if urgent == "self_harm":
        return [MENTAL_HEALTH, POLICE, WOMEN]
    online = any(law["category"] == "Cyber Crime" for law in laws[:1])
    return [POLICE, WOMEN, *([CYBER] if online else [])]

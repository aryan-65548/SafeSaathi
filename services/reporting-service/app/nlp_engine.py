import re
from typing import Any, Dict, Optional

# Simple regex-based PII Redactor
# The lookbehind matters: retrying from every letter of a long word takes seconds
EMAIL_REGEX = re.compile(r"(?<![\w.-])[\w.-]+@[\w.-]+\.\w+")
PHONE_REGEX = re.compile(
    r"(?<!\d)(?:(?:\+|00)?91[\s.-]*|0)?[6-9](?:[\s.-]?\d){9}(?!\d)"  # mobile, however it is spaced
    r"|(?<!\d)\d{5}[\s-]?\d{5}(?!\d)"                                # any other 5+5 digit number
    r"|(?<!\d)(?:\(0\d{2,4}\)|0\d{2,4})[\s-]?\d{6,8}(?!\d)"          # landline with area code
)

NAME_REGEX = re.compile(
    r"\b(name(?:'s| is| was)|named)\s+\w+(?:\s+(?!(?:and|i|he|she|who|from|is|was|at|in|on|near|but|the|my)\b)\w+)?", re.IGNORECASE)
TITLED_NAME_REGEX = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Shri|Smt)\.?\s+[A-Z]\w+(?:\s+[A-Z]\w+)?")
ADDRESS_REGEX = re.compile(
    r"\b((?:i|we|he|she|they) (?:live|stay|reside)s? (?:at|in|on|near)|address is)\s+"
    r"[^.,;\n]+?(?=[.,;\n]|$| and | but | when )", re.IGNORECASE)
HOUSE_REGEX = re.compile(r"\b(?:flat|house|plot|bungalow|room)\s*(?:no\.?|number|#)?\s*(?:[A-Z]-?)?\d+\w*", re.IGNORECASE)
STATES = "AP|AR|AS|BR|CG|CH|DD|DL|DN|GA|GJ|HP|HR|JH|JK|KA|KL|LA|LD|MH|ML|MN|MP|MZ|NL|OD|OR|PB|PY|RJ|SK|TN|TR|TS|UK|UP|WB"
PLATE_REGEX = re.compile(
    rf"\b(?:(?:{STATES})[ -]?\d{{1,2}}[ -]?[A-Z]{{1,3}}[ -]?\d{{4}}|(?:{STATES.lower()})\d{{1,2}}[a-z]{{1,3}}\d{{4}})\b")

# Whole words only: matching inside words once made "white car" an assault ("hit").
# In order of importance, which settles ties.
CATEGORY_PATTERNS = {
    "sexual-assault": [
        r"rap(?:e|ed|es|ing|ist)", r"molest\w*", r"grop(?:e|ed|es|ing)", r"fondl\w*", r"sexual(?:ly)? (?:assault|abus)\w*",
        r"touch(?:ed|es|ing)? (?:me|my|her|us|him|girls|women)", r"without (?:my |her |his )?consent",
        r"(?:tried to|forcibly|forced to) kiss", r"kissed me", r"(?:tore|removed|pulled) (?:my|her) (?:clothes|dress|shirt|dupatta)",
        r"rubb(?:ed|ing) (?:himself|against)", r"flash(?:ed|ing) (?:me|us|at)", r"expos(?:ed|ing) himself", r"private parts?",
        r"hands? (?:on|up) my \w+", r"grabb(?:ed|ing) (?:my|her) (?:waist|breasts?|chest|bottom|butt|thigh)",
    ],
    "assault": [
        r"hit(?:s|ting)?", r"beat(?:s|en|ing)?", r"slap\w*", r"punch(?:ed|es|ing)?", r"kick(?:ed|s|ing)?", r"push(?:ed|es|ing)",
        r"attack\w*", r"assault\w*", r"stab(?:s|bed|bing)?", r"injur\w*", r"hurt", r"acid", r"strangl\w*", r"dragg(?:ed|ing)", r"thrash\w*", r"twist(?:ed|ing) my", r"pulled my hair", r"fight(?:ing)?", r"chok(?:ed|ing)",
    ],
    "stalking": [
        r"stalk\w*", r"follow(?:ed|s|ing) (?:me|us|her|him|my|behind|girls|women)", r"chas(?:ed|es|ing)", r"behind me", r"tail(?:ed|ing)", r"show(?:s|ed|ing) up at", r"spying", r"coming after me",
        r"track(?:ed|s|ing) (?:me|my|her)", r"wait(?:s|ed|ing)? outside (?:my|her|our)",
    ],
    "theft": [
        r"st(?:ole|olen|eal|eals|ealing)", r"snatch\w*", r"rob(?:bed|s|bing|bery)?", r"theft", r"thie(?:f|ves)",
        r"pick(?:ed)? ?(?:my )?pocket\w*", r"broke into", r"burgl\w*", r"loot(?:ed|ing)", r"(?:went|is|gone) missing",
        r"(?:grabbed|took|taken) (?:my|her|our) (?:\w+ )?(?:purse|bag|phone|mobile|wallet|chain|jewell?ery|money|laptop)",
    ],
    "eve-teasing": [
        r"eve[- ]?teas\w*", r"whistl\w*", r"leer\w*", r"cat[- ]?call\w*", r"star(?:ed|es|ing) at", r"lewd", r"obscene",
        r"vulgar", r"indecent", r"wink(?:ed|s|ing)", r"dirty (?:sounds|looks|gestures)", r"hoot(?:ed|s|ing)?", r"pass(?:ed|es|ing) (?:\w+ )?(?:comment|remark)s?",
    ],
    "harassment": [
        r"harass\w*", r"verbal(?:ly)?", r"abus(?:ed|es|ing|ive)", r"teas(?:ed|es|ing)", r"threat\w*", r"blackmail\w*",
        r"shout(?:ed|s|ing) at", r"bad language", r"inappropriate", r"(?:obscene|dirty|unwanted) (?:messages|calls|jokes)", r"rumou?rs", r"swear(?:s|ing)?", r"comments?", r"remarks?",
    ],
}
CATEGORIES = list(CATEGORY_PATTERNS)
BASE_SEVERITY = {"sexual-assault": 4, "assault": 4, "stalking": 3, "theft": 3, "eve-teasing": 2, "harassment": 3}


def _any(patterns):
    return re.compile(r"\b(?:" + "|".join(patterns) + r")\b")


CATEGORY_REGEXES = {cat: [_any([p]) for p in patterns] for cat, patterns in CATEGORY_PATTERNS.items()}
EXTREME = _any([
    r"weapons?", r"kni(?:fe|ves)", r"guns?", r"gunpoint", r"pistols?", r"revolvers?", r"swords?", r"blades?", r"iron rod", r"acid", r"rap(?:e|ed|es|ing)",
    r"stab(?:bed|bing)?", r"kill(?:ed)? (?:me|her|him|us|them)", r"bleed\w*", r"unconscious", r"kidnap\w*", r"abduct\w*",
    r"hospitali[sz]ed", r"(?:in|to) (?:the )?hospital",
])
FRIGHTENED = _any([r"afraid", r"scared", r"terrified", r"ran away", r"scream\w*", r"crying"])
# "No one was hurt" must not count as someone being hurt
NEGATED = re.compile(
    r"\b(?:no ?one|nobody|not|never|\w+n't)(?: \w+){0,1} (?:hurt|injured|hit|attacked|robbed|touched|harmed|beaten)\b"
)

def redact_pii(text: str) -> str:
    """
    Redacts emails, phone numbers, vehicle plates, and names and addresses that
    are introduced by a phrase such as "my name is" or "I live at". Other names
    are not recognized, so the form asks people to leave them out.
    """
    redacted = EMAIL_REGEX.sub("[REDACTED_EMAIL]", text)
    redacted = PHONE_REGEX.sub("[REDACTED_PHONE]", redacted)
    redacted = PLATE_REGEX.sub("[REDACTED_VEHICLE]", redacted)
    redacted = NAME_REGEX.sub(r"\1 [REDACTED_NAME]", redacted)
    redacted = TITLED_NAME_REGEX.sub("[REDACTED_NAME]", redacted)
    redacted = ADDRESS_REGEX.sub(r"\1 [REDACTED_ADDRESS]", redacted)
    redacted = HOUSE_REGEX.sub("[REDACTED_ADDRESS]", redacted)
    return redacted

def classify_incident(text: str, category: Optional[str] = None) -> Dict[str, Any]:
    """
    Keyword rules, not a trained model. They miss a lot of ordinary phrasing,
    so the reporter's own choice of category should win. `confident` is False
    when nothing matched. Severity is 1 to 5: the category sets the starting
    point, details can raise it.
    """
    text = NEGATED.sub(" ", text.lower().replace("\u2019", "'"))
    scores = {cat: sum(bool(p.search(text)) for p in patterns) for cat, patterns in CATEGORY_REGEXES.items()}

    confident = category is not None or any(scores.values())

    if category is None:
        if scores["sexual-assault"]:
            category = "sexual-assault"  # never outvoted by milder words in the same report
        elif confident:
            category = max(scores, key=scores.get)  # on a tie, the first and most serious one
        else:
            category = "harassment"

    # Not recognizing a report doesn't make it mild, so it gets the middle value too
    severity = BASE_SEVERITY[category]
    if FRIGHTENED.search(text):
        severity = max(severity, 4)
    if EXTREME.search(text):
        severity = 5
    return {"category": category, "severity": severity, "confident": confident}

def _first_sentence_with(sentences, words, default):
    for word in words:
        pattern = re.compile(rf"\b{word}\b")
        for sentence in sentences:
            if pattern.search(sentence):
                return sentence.strip()[:100]
    return default


def extract_timeline(text: str) -> Dict[str, Any]:
    """
    Picks out the sentences that mention who, where and when, using keywords.
    Copies whole sentences, so only pass text that is already redacted.
    """
    sentences = re.split(r"[.\n]", text.lower())
    return {
        "who": _first_sentence_with(
            sentences, ["man", "boy", "group", "men", "boys", "biker", "driver", "stranger"], "unknown actor"),
        "what": "reported incident",
        "where": _first_sentence_with(
            sentences, ["near", "at", "outside", "opposite", "road", "street", "bridge", "station", "market", "circle"],
            "unknown location"),
        "when": _first_sentence_with(
            sentences, ["night", "morning", "afternoon", "evening", "yesterday", "today", "pm", "am", "clock"],
            "unknown time"),
    }

import re
from typing import Dict, Any

# Simple regex-based PII Redactor
EMAIL_REGEX = re.compile(r"[\w\.-]+@[\w\.-]+\.\w+")
PHONE_REGEX = re.compile(
    r"(?<!\d)(?:(?:\+|00)?91[\s.-]*|0)?[6-9](?:[\s.-]?\d){9}(?!\d)"  # mobile, however it is spaced
    r"|(?<!\d)\d{5}[\s-]?\d{5}(?!\d)"                                # any other 5+5 digit number
    r"|(?<!\d)(?:\(0\d{2,4}\)|0\d{2,4})[\s-]?\d{6,8}(?!\d)"          # landline with area code
)

# Basic dictionary rules for zero-shot classification
CATEGORY_KEYWORDS = {
    "harassment": ["harass", "verbally", "abused", "teasing", "comment", "shouted", "passed", "remarks"],
    "theft": ["stole", "snatched", "robbed", "theft", "chain", "purse", "pickpocket", "thief"],
    "assault": ["hit", "beat", "slapped", "attacked", "pushed", "assaulted", "injured", "hurt"],
    "stalking": ["followed", "stalked", "chased", "tracking", "behind me", "kept following"],
    "eve-teasing": ["eve-teasing", "whistled", "leering", "catcall", "staring", "indecent"],
}

def redact_pii(text: str) -> str:
    """
    Redacts emails and phone numbers from free text. Names and addresses are not detected.
    """
    redacted = EMAIL_REGEX.sub("[REDACTED_EMAIL]", text)
    redacted = PHONE_REGEX.sub("[REDACTED_PHONE]", redacted)
    return redacted

def classify_incident(text: str) -> Dict[str, Any]:
    """
    Simulates NLP classifier using keyword density matching.
    Returns:
        category: str
        severity: int (1 to 5)
    """
    text_lower = text.lower()
    scores = {cat: 0 for cat in CATEGORY_KEYWORDS}
    
    for cat, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in text_lower:
                scores[cat] += 1

    # Default fallback
    category = "harassment"
    max_score = 0
    for cat, score in scores.items():
        if score > max_score:
            max_score = score
            category = cat

    # Severity scoring logic
    severity = 3
    if any(w in text_lower for w in ["weapon", "knife", "gun", "bleeding", "severe", "threatened to kill", "hospital"]):
        severity = 5
    elif any(w in text_lower for w in ["afraid", "scared", "ran away", "screamed", "crying"]):
        severity = 4
    elif any(w in text_lower for w in ["annoying", "staring", "uncomfortable"]):
        severity = 2
    elif any(w in text_lower for w in ["info", "question", "general"]):
        severity = 1

    return {
        "category": category,
        "severity": severity
    }

def extract_timeline(text: str) -> Dict[str, Any]:
    """
    Extracts structured WHO, WHAT, WHERE, WHEN entities from free text reports.
    Copies whole sentences, so only pass text that is already redacted.
    """
    text_lower = text.lower()
    
    # Try to find "when" indicators
    when_val = "unknown time"
    time_indicators = ["night", "morning", "afternoon", "evening", "yesterday", "today", "pm", "am", "clock"]
    for t in time_indicators:
        if t in text_lower:
            match = re.search(r"([^.\n]*?" + t + r"[^.\n]*)", text_lower)
            if match:
                when_val = match.group(0).strip()
                break

    # Try to find "who" indicators
    who_val = "unknown actor"
    who_indicators = ["man", "boy", "group", "men", "boys", "biker", "driver", "stranger"]
    for w in who_indicators:
        if w in text_lower:
            match = re.search(r"([^.\n]*?" + w + r"[^.\n]*)", text_lower)
            if match:
                who_val = match.group(0).strip()
                break

    # Try to find "where" indicators
    where_val = "unknown location"
    where_indicators = ["near", "at", "outside", "opposite", "road", "street", "bridge", "station", "market", "circle"]
    for wh in where_indicators:
        if wh in text_lower:
            match = re.search(r"([^.\n]*?" + wh + r"[^.\n]*)", text_lower)
            if match:
                where_val = match.group(0).strip()
                break

    return {
        "who": who_val[:100],
        "what": "reported incident",
        "where": where_val[:100],
        "when": when_val[:100]
    }

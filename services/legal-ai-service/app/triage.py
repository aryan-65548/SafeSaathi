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
    r"|\b(?:want|wish) (?:to die|i was dead|i were dead)\b|\bdon'?t want to (?:live|be alive)\b|\bno reason to live\b"
    r"|आत्महत्या|खुदकुशी|मरना चाह|मर जाना चाह|जीना नहीं|"
    r"\b(?:aatm?a?hatya|khudkh?ushi)\b|\bmar(?:na| jana) chaht|\bjeena nahi"
    r"|આત્મહત્યા|આપઘાત|મરી જવું|જીવવું નથી", re.IGNORECASE)

NOW = r"(?:right now|now|at this moment|as we speak|currently)"
DANGER = re.compile(
    rf"\b(?:follow|chas|attack|hitt|beat|touch|grop|threaten|hurt|stalk|wait)ing\b.{{0,40}}\b{NOW}\b"
    rf"|\b{NOW}\b.{{0,40}}\b(?:follow|chas|attack|hitt|beat|touch|grop|threaten|hurt|stalk)ing\b"
    r"|\b(?:is|are|he'?s|she'?s|they'?re) (?:standing |waiting )?(?:outside|at|inside|in) my (?:door|house|home|room|flat|gate)\b"
    r"|\b(?:break|broke|breaking|barging) (?:in|into)\b|\b(?:save|rescue) me\b|\bi(?:'m| am| feel) (?:in danger|not safe|unsafe)\b"
    r"|\b(?:has|have|holding|with) (?:a |an )?(?:knife|gun|acid|weapon)\b"
    r"|\b(?:going|trying|wants?|about) to (?:kill|rape|attack) (?:me|us)\b|\b(?:will|gonna) (?:kill|rape) me\b"
    r"|\bi (?:was|have been|got|am being|just got) raped\b|^\W*(?:please )?help(?: me)?(?: please| now| fast)*\W*$"
    r"|बचाओ|बचाइए|खतरे में|ख़तरे में|(?:अभी|इस वक्त).{0,40}(?:पीछा|मार रह|हमला)|मार डालेगा|बलात्कार हुआ"
    r"|\bbachao\b|\bkhatre me|\babhi\b.{0,40}\b(?:pee?cha|maar rah|hamla)|\bmaar dalega\b|\brape hua\b"
    r"|બચાવો|જોખમમાં|ખતરામાં|(?:અત્યારે|હમણાં).{0,40}(?:પીછો|મારે છે|મારી રહ|હુમલો)|મારી નાખશે|બળાત્કાર થયો", re.IGNORECASE)

# The whole message, so "He hit me" is never mistaken for "hi"
GREETING = re.compile(
    r"\W*(?:hi+|hello|hey|hii|namaste|kem cho|good (?:morning|afternoon|evening)|नमस्ते|नमस्कार|નમસ્તે|કેમ છો)(?: there)?\W*",
    re.IGNORECASE)
THANKS = re.compile(r"\W*(?:ok(?:ay)?[ ,]*)?(?:thanks?(?: you)?(?: so much| a lot)?|dhanyava+d|shukriya|धन्यवाद|शुक्रिया|આભાર)\W*|\W*ok(?:ay)?\W*",
                    re.IGNORECASE)

ANSWERS = {
    "danger": {
        "en": "If you are in danger right now, call 112 or press the SOS button in this app. If you can, move towards people "
              "or a lit, open shop, and share your location with someone you trust. The women's helpline is 181. "
              "Your rights can wait: get safe first, then I can help with the legal steps.",
        "hi": "अगर आप अभी खतरे में हैं, तो 112 पर कॉल करें या इस ऐप का SOS बटन दबाएं। हो सके तो लोगों के बीच या किसी खुली दुकान में जाएं, "
              "और अपनी लोकेशन किसी भरोसेमंद व्यक्ति को भेजें। महिला हेल्पलाइन 181 है। पहले सुरक्षित हो जाएं, फिर मैं कानूनी मदद में साथ दूंगी।",
        "gu": "જો તમે અત્યારે જોખમમાં હો, તો 112 પર કૉલ કરો અથવા આ ઍપનું SOS બટન દબાવો. બની શકે તો લોકોની વચ્ચે અથવા કોઈ ખુલ્લી દુકાનમાં જાઓ, "
              "અને તમારું લોકેશન કોઈ વિશ્વાસુ વ્યક્તિને મોકલો. મહિલા હેલ્પલાઇન 181 છે. પહેલાં સલામત થાઓ, પછી હું કાનૂની મદદ કરીશ.",
    },
    "self_harm": {
        "en": "I'm really glad you told me, and I'm sorry it hurts this much. Please talk to someone now: Tele-MANAS is free, open day "
              "and night, and speaks many Indian languages, on 14416. If you might act on these thoughts, call 112. If you can, "
              "stay with someone you trust until you've spoken to them.",
        "hi": "अच्छा किया कि आपने बताया। मुझे दुख है कि आप इतनी तकलीफ में हैं। कृपया अभी किसी से बात करें: टेली-मानस 14416 पर मुफ्त है और दिन-रात चालू है। "
              "अगर आपको लगे कि आप खुद को नुकसान पहुंचा सकते हैं, तो 112 पर कॉल करें। हो सके तो किसी भरोसेमंद व्यक्ति के साथ रहें।",
        "gu": "સારું કર્યું કે તમે કહ્યું. મને દુઃખ છે કે તમે આટલી તકલીફમાં છો. કૃપા કરીને અત્યારે કોઈની સાથે વાત કરો: ટેલી-માનસ 14416 પર મફત છે અને દિવસ-રાત ચાલુ છે. "
              "જો તમને લાગે કે તમે પોતાને નુકસાન પહોંચાડી શકો, તો 112 પર કૉલ કરો. બની શકે તો કોઈ વિશ્વાસુ વ્યક્તિની સાથે રહો.",
    },
}


def language(text: str) -> str:
    """Judged by script, so Hindi in Latin letters counts as English."""
    if re.search(r"[\u0a80-\u0aff]", text):
        return "gu"
    return "hi" if re.search(r"[\u0900-\u097f]", text) else "en"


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

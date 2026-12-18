"""Which language was the question in, and what is it about? Simple, readable keyword rules."""

from __future__ import annotations

import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_GUJARATI = re.compile(r"[\u0A80-\u0AFF]")
_HINGLISH = {"kya", "mera", "meri", "mere", "batao", "bataiye", "hai", "hain", "kaise", "kaisa", "kitna", "aaj",
             "kuch", "khabar", "asar", "badla", "dikhao", "nahi", "mujhe", "karo", "kharido", "becho", "pakka",
             "kab", "kaun", "konsa", "khulega", "natije", "nateeje"}

# Checked in this order: an order request always wins, so it can never be answered as something else.
INTENT_WORDS: list[tuple[str, tuple[str, ...]]] = [
    ("order", ("buy", "sell", "order", "purchase", "apply", "subscribe", "place a", "kharid", "bech",
               "खरीद", "बेच", "ऑर्डर", "आर्डर", "आवेदन कर", "अप्लाई", "ખરીદ", "વેચ", "ઓર્ડર", "અરજી કર", "અપ્લાય")),
    ("ipo", ("ipo", "आईपीओ", "आइपीओ", "આઈપીઓ", "આઇપીઓ", "listing")),
    ("charts", ("chart", "technical", "trend", "split", "चार्ट", "रुझान", "ट्रेंड", "ચાર્ટ", "વલણ")),
    ("company", ("result", "earnings", "quarter", "company", "fund", "nateeje", "natije", "नतीजे", "परिणाम",
                 "कंपनी", "फंड", "પરિણામ", "કંપની", "ફંડ")),
    ("impact", ("affect", "impact", "matter", "asar", "असर", "प्रभाव", "અસર")),
    ("risk", ("risk", "warning", "concentration", "khatra", "जोखिम", "चेतावनी", "ખતરો", "જોખમ", "ચેતવણી")),
    ("uncertain", ("uncertain", "gap", "missing", "unknown", "pakka nahi", "अनिश्चित", "कमी", "અનિશ્ચિત", "ખામી")),
    ("portfolio", ("portfolio", "p&l", "profit", "value", "holdings", "munafa", "पोर्टफोलियो", "मुनाफ", "लाभ",
                   "પોર્ટફોલિયો", "નફો")),
    ("changes", ("what changed", "changed", "news", "overnight", "update", "badla", "khabar",
                 "बदला", "खबर", "समाचार", "બદલાયું", "સમાચાર")),
    ("summary", ("summary", "briefing", "brief", "everything", "saar", "sab kuch", "सारांश", "ब्रीफ़िंग", "सब कुछ",
                 "સારાંશ", "બ્રીફિંગ", "બધું")),
]
DETAIL_WORDS = ("detail", "full", "vistar", "विस्तार", "पूरा", "વિગત", "સંપૂર્ણ")


def detect_language(text: str) -> str:
    if _GUJARATI.search(text):
        return "gu"
    if _DEVANAGARI.search(text):
        return "hi"
    words = set(re.findall(r"[a-z]+", text.lower()))
    return "hinglish" if words & _HINGLISH else "en"


def detect_intent(text: str) -> str:
    low = text.lower()
    for intent, words in INTENT_WORDS:
        if any(w in low for w in words):
            return intent
    return "help"


def wants_detail(text: str) -> bool:
    low = text.lower()
    return any(w in low for w in DETAIL_WORDS)

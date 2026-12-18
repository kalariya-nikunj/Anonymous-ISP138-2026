"""Agent 08 - Multilingual Assistant.

Answers questions in English, Hindi, Hinglish and Gujarati from the REVIEWED
morning briefing only, using written templates (config/assistant_phrases.toml).
No AI model is needed. Numbers, dates, links and evidence ids are formatted
once, before a language is chosen, so every language shows identical values.
The assistant only reads; it has no way to place, change or cancel orders.
"""

AGENT_NAME = "08-assistant"
AGENT_VERSION = "0.1.0"
LANGUAGES = ("en", "hi", "hinglish", "gu")

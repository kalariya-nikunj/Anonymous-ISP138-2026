"""Agent 03 - Portfolio & Risk Analyst.

Joins holdings, watchlists, prices and Agent 02's sector notes - locally.
Every number is computed in code (paise, Decimal). Missing prices, unknown
sectors and incomplete cost records stay unknown; they are never filled in.
Watchlist items are shown for context but never carry weight in totals.
"""

AGENT_NAME = "03-portfolio-risk"
AGENT_VERSION = "0.1.0"

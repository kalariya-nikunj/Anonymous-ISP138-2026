"""Agent 07 - IPO Analyst.

Reads offer-document versions (the latest filing known at the time replaces
older terms), computes status from dates, proceeds, valuation at the price
band, minimum application and subscription by category, and lists risks.
Listing scenarios use only the user's own assumptions. Grey-market quotes are
kept in quarantine: counted, never shown as figures, never used.
No real applications (virtual-only scope). No forecasts.
"""

AGENT_NAME = "07-ipo"
AGENT_VERSION = "0.1.0"

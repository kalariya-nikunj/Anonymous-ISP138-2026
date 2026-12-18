"""Milestone 4 - paper trading with virtual money.

A double-entry ledger in paise, orders with reservations, cautious fills modelled
from daily bars, human control (manual or approval mode, kill switch, size limits),
split handling, clones of manual holdings, per-book reset, backup/restore and
reconciliation. Orders can never target a manual (real-holdings) book. Nothing here
ever touches a real broker, bank or exchange.
"""

PAPER_VERSION = "0.1.0"

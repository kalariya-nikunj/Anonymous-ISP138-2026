"""Money is stored as whole paise (int). Never float.

  to_paise("1234.50") -> 123450
  format_inr(12345678) -> "₹1,23,456.78"   (Indian digit grouping)
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

PAISE_PER_RUPEE = 100


def to_paise(rupees: str | int | Decimal) -> int:
    """Convert a rupee amount to paise exactly. Refuses floats and anything finer than one paisa."""
    if isinstance(rupees, float):
        raise TypeError("pass money as a string or Decimal, not float (floats round)")
    try:
        value = Decimal(str(rupees).replace(",", "").replace("₹", "").strip())
    except InvalidOperation as exc:
        raise ValueError(f"not a money amount: {rupees!r}") from exc
    paise = value * PAISE_PER_RUPEE
    if paise != paise.to_integral_value():
        raise ValueError(f"{rupees!r} is more precise than one paisa")
    return int(paise)


def _indian_grouping(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def format_inr(paise: int) -> str:
    if not isinstance(paise, int):
        raise TypeError("paise must be an int")
    sign = "-" if paise < 0 else ""
    rupees, p = divmod(abs(paise), PAISE_PER_RUPEE)
    return f"{sign}₹{_indian_grouping(str(rupees))}.{p:02d}"

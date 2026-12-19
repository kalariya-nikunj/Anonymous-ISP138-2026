"""Create ready-made DAMAGED synthetic files to upload in the Data Lab (Data Lab -> 3. Upload a synthetic file).

  .\\.venv\\Scripts\\python scripts\\make_damaged_data.py

Writes data\\damaged\\*.json (git-ignored) from your current Data Lab dataset, and prints what each file is, which "File type" to
choose when uploading, and what you should see. Everything stays synthetic; nothing leaves your computer.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zavix.lab import LAB  # noqa: E402

OUT = ROOT / "data" / "damaged"
rel = "SYN-RELIANCE"


def load(kind: str) -> dict:
    return json.loads((LAB / {"bars": "bars.json", "prices": "prices.json", "fundamentals": "fundamentals.json", "ipos": "ipos.json"}[kind]).read_text(encoding="utf-8"))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    bars, prices, fund, ipos = load("bars"), load("prices"), load("fundamentals"), load("ipos")
    cases = []  # (file, kind, data, what it is, what you should see)

    d = copy.deepcopy(bars)
    last = [y for y in d["bars"] if y["instrument_id"] == rel][-1]
    d["bars"].append(dict(last, session_date="2027-03-01", close="9999.00", high="9999.00", received_at="2027-03-01T10:30:00Z"))
    cases.append(("bars_future_bar", "bars", d, "a price bar dated AFTER the report time (close 9999)",
                  "accepted. RELIANCE's chart/price is unchanged - information from the future is never used"))

    d = copy.deepcopy(bars)
    d["bars"] = [y for y in d["bars"] if y["instrument_id"] != rel]
    cases.append(("bars_no_history", "bars", d, "RELIANCE has no price history at all",
                  "accepted. RELIANCE: trend 'unknown', no chart, and a gap line 'no complete bars known by this date'"))

    d = copy.deepcopy(bars)
    d["bars"].append(dict([y for y in d["bars"] if y["instrument_id"] == rel][-1], close="50.00", low="50.00"))
    cases.append(("bars_same_day_twice", "bars", d, "a later correction of RELIANCE's last day (close 50)",
                  "accepted. The later version replaces the earlier one and is flagged 'corrected by a later version'"))

    d = copy.deepcopy(bars)
    i = [k for k, y in enumerate(d["bars"]) if y["instrument_id"] == rel][-3]
    d["bars"][i]["high"], d["bars"][i]["low"] = "1.00", "999.00"
    cases.append(("bars_high_below_low", "bars", d, "an impossible bar (high 1, low 999)",
                  "accepted, but Agent 06 says 'bar ... rejected - high is below open, close or low' and does not use it"))

    d = copy.deepcopy(bars)
    d["bars"][10]["close"] = "-5.00"
    cases.append(("bars_negative_price", "bars", d, "a negative closing price", "REFUSED: 'Input should be greater than 0'"))

    cases.append(("bars_real_label", "bars", dict(bars, mode="REAL"), "bars labelled as real data",
                  "REFUSED: only SYNTHETIC or FIXTURE data is accepted"))

    d = copy.deepcopy(prices)
    d["prices"] = d["prices"][3:]
    cases.append(("prices_three_missing", "prices", d, "the first three prices in the file are removed (two of the six stocks you hold lose their price)",
                  "accepted. Portfolio says 'priced 4 of 6' and values only the priced holdings - never a zero"))

    d = copy.deepcopy(prices)
    d["prices"][0]["as_of"] = "2020-01-01"
    cases.append(("prices_one_very_old", "prices", d, "one price dated 2020", "accepted. That holding is marked STALE"))

    d = copy.deepcopy(fund)
    d["results"] = [r for r in d["results"] if r["instrument_id"] != rel]
    cases.append(("fundamentals_results_removed", "fundamentals", d, "RELIANCE loses all its quarterly results",
                  "accepted. Company screen says 'no results known by this date' (no growth numbers are invented)"))

    d = copy.deepcopy(ipos)
    d["documents"][0]["price_band_high"] = "0"
    cases.append(("ipos_price_band_zero", "ipos", d, "an IPO with a price band of 0", "REFUSED: 'Input should be greater than 0'"))

    print("Files written to", OUT, "\nUpload each in: Data Lab -> 3. Upload a synthetic file. Choose the File type shown.\n")
    for name, kind, data, what, expect in cases:
        (OUT / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        print(f"{name}.json   [File type: {kind}]\n   what: {what}\n   you should see: {expect}\n")
    print("When you are done: Data Lab -> Reset to default (this puts the clean data back).")


if __name__ == "__main__":
    main()

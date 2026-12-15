"""A day-by-day archive of every run -- ideas, odds and watchlist, or the reason
there was no trade. Written on EVERY run (unlike journal.csv, which only logs ideas
that fired), so the whole testing period can be reviewed later.

  records/YYYY-MM-DD-<mode>.json   full snapshot of that run
  records/log.csv                  one summary row per day+mode (newest wins on a re-run)
"""
import json
from pathlib import Path

import pandas as pd

DIR = Path(__file__).with_name("records")
LOG = DIR / "log.csv"
COLS = ["date", "time", "mode", "ideas", "symbols", "verdicts", "note"]


def _idea(card):
    t, od = card.get("t", {}), card.get("odds") or {}
    return {"symbol": t.get("symbol"), "name": card.get("name"), "side": t.get("side"),
            "entry": t.get("entry"), "stop": t.get("stop"), "target": t.get("target"),
            "qty": t.get("qty"), "day_open": t.get("day_open"), "prev_close": t.get("prev_close"),
            "verdict": od.get("verdict"), "odds_target": od.get("target"),
            "odds_stop": od.get("stop"), "avg_r": od.get("avg_r")}


def save(payload, when):
    """Append one dated snapshot + summary row for this run. Never raises on bad input."""
    DIR.mkdir(parents=True, exist_ok=True)
    mode = payload.get("mode", "update")
    date = when.date().isoformat()
    cards = payload.get("trades") or []
    snapshot = {"date": date, "time": when.strftime("%H:%M"), "mode": mode,
                "generated": payload.get("generated"),
                "ideas": [_idea(c) for c in cards],
                "watchlist": [w.get("s") for w in payload.get("watchlist") or []],
                "note": payload.get("note"), "data_check": payload.get("data_check")}
    (DIR / f"{date}-{mode}.json").write_text(json.dumps(snapshot, indent=2, default=str), encoding="utf-8")

    row = {"date": date, "time": when.strftime("%H:%M"), "mode": mode, "ideas": len(cards),
           "symbols": "; ".join(c.get("name", "") for c in cards),
           "verdicts": "; ".join((c.get("odds") or {}).get("verdict", "") for c in cards),
           "note": (payload.get("note") or payload.get("data_check") or "")[:160]}
    old = pd.read_csv(LOG, dtype=str) if LOG.exists() else pd.DataFrame(columns=COLS)
    old = old[~((old["date"] == date) & (old["mode"] == mode))]      # one row per day+mode
    pd.concat([old, pd.DataFrame([row])])[COLS].to_csv(LOG, index=False)
    return DIR / f"{date}-{mode}.json"

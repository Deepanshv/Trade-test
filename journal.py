"""Paper-trade record: every morning idea is saved, then scored after the close."""
from datetime import datetime, time
from pathlib import Path
import pandas as pd
from strategy import simulate

PATH = Path(__file__).with_name("journal.csv")
COLUMNS = ["date", "sent", "symbol", "side", "entry", "stop", "target", "qty", "result"]


def load():
    if PATH.exists():
        return pd.read_csv(PATH, dtype={"result": str, "date": str, "sent": str})
    return pd.DataFrame(columns=COLUMNS)


def record(trades, when):
    """Save today's ideas once. A second run on the same day changes nothing."""
    old, day = load(), when.date().isoformat()
    if not trades or day in set(old.date):
        return
    new = pd.DataFrame([{**{k: t[k] for k in COLUMNS[2:8]}, "date": day,
                         "sent": when.strftime("%H:%M"), "result": ""} for t in trades])[COLUMNS]
    (new if old.empty else pd.concat([old, new])).to_csv(PATH, index=False)


def score(intra, now):
    j = load()
    for i, row in j[j.result.isna() | (j.result == "")].iterrows():
        day = datetime.fromisoformat(row.date).date()
        if day > now.date() or (day == now.date() and now.time() < time(15, 30)):
            continue
        bars = intra.get(row.symbol)
        if bars is None or not (bars.index.date == day).any():
            continue
        pnl = simulate(row, bars[bars.index.date == day], not_before=time.fromisoformat(row.sent))
        j.loc[i, "result"] = "not entered" if pnl is None else str(round(pnl))
    if len(j):
        j.to_csv(PATH, index=False)


def profit_factor(results):
    won, lost = sum(r for r in results if r > 0), -sum(r for r in results if r < 0)
    return won / lost if lost else float("inf") if won else 0.0


def discipline(cooloff_losses=3):
    """A 'learn to lose to win' check: count losing paper trades in a row and flag a cool-off.
    Revenge-trading after losses is how most accounts bleed; this nudges you to step away."""
    pnl = pd.to_numeric(load().result, errors="coerce").dropna()
    if pnl.empty:
        return {"status": "ok", "consec_losses": 0, "net_recent": 0.0, "message": ""}
    consec = 0
    for v in reversed(list(pnl)):
        if v < 0:
            consec += 1
        else:
            break
    net_recent = float(pnl.tail(5).sum())
    if consec >= cooloff_losses:
        msg = (f"COOL-OFF: {consec} losing paper trades in a row. The pros step away here instead of trying "
               "to win it back the same day -- revenge trades fail about 90% of the time. Take a break, review "
               "your journal, and only come back for an A+ setup that fits your rules.")
        return {"status": "cooloff", "consec_losses": consec, "net_recent": net_recent, "message": msg}
    return {"status": "ok", "consec_losses": consec, "net_recent": net_recent, "message": ""}


def summary():
    j = load()
    pnl = pd.to_numeric(j.result, errors="coerce").dropna()
    if pnl.empty:
        return "PAPER RECORD: no scored trades yet."
    days = j.loc[pnl.index, "date"].nunique()
    ready = days >= 20 and pnl.sum() > 0 and profit_factor(pnl) > 1.3
    return (f"PAPER RECORD (your mailed ideas, scored on 5-minute candles)\n"
            f"  Days: {days}   Trades: {len(pnl)}   Winners: {(pnl > 0).mean():.0%}\n"
            f"  Net after costs: Rs {pnl.sum():,.0f}   Profit factor: {profit_factor(pnl):.2f}\n"
            + ("  Passes the minimum bar. If real money, start small." if ready else
               "  NOT ready for real money (needs 20+ days, a profit and profit factor above 1.3)."))

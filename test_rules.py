"""Offline checks of the rules: python test_rules.py"""
import pandas as pd
import tempfile
from datetime import datetime, time
from pathlib import Path
import config, datacheck, journal, strategy, trader

# fixed settings, so the checks still pass after you edit config.py
vars(config).update(CAPITAL=50_000, RISK_PCT=0.5, MAX_TRADES=3, SLOTS=3, REWARD_RISK=1.5,
                    SLIPPAGE_PCT=0.05, BROKERAGE_PCT=0.03, BROKERAGE_CAP=20,
                    RANGE_MINUTES=15, MIN_STOP_PCT=0.4, MIN_PRICE=100,
                    MIN_OPEN_VOLUME=1.2, NIFTY_FILTER=True,
                    MIN_NIFTY_MOVE=0.0, MAX_GAP_PCT=2.0)

def bars(rows, start="2026-12-10 09:15"):
    idx = pd.date_range(start, periods=len(rows), freq="5min", tz="Asia/Kolkata")
    return pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"], index=idx)

feat = dict(side="BUY", score=1, atr=20.0, prev_close=1000.0, rel_pct=1, vol_ratio=1)
op = [[1000, 1004, 998, 1002]] * 3
t = strategy.plan_trade("X", feat, bars(op))
assert t["stop"] < t["entry"] < t["target"] and t["amount"] <= config.CAPITAL / 3
assert t["qty"] * (t["entry"] - t["stop"]) <= config.CAPITAL * config.RISK_PCT / 100
quiet = [1002, 1003, 1001, 1002]
go = [1003, 1006, 1002, 1005]
hit = [1005, 1030, 1004, 1028]
assert strategy.simulate(t, bars(op + [quiet, go, hit])) > 0
assert strategy.simulate(t, bars(op + [quiet, go, [1005, 1030, 980, 1000]])) < 0  # both: stop
assert strategy.simulate(t, bars(op + [quiet] * 4)) is None                        # no entry
s = strategy.plan_trade("X", dict(feat, side="SELL"), bars(op))
assert s["target"] < s["entry"] < s["stop"]
assert strategy.simulate(s, bars(op + [quiet, [999, 1000, 996, 997], [997, 998, 970, 972]])) > 0
assert strategy.plan_trade("X", dict(feat, prev_close=950.0), bars(op)) is None    # big gap
assert 15 < strategy.charges(16000, 16000) + 0 < 19, strategy.charges(16000, 16000)
assert trader.score_headlines(["Firm narrows losses"])[0] > 0
assert trader.score_headlines(["Tax raids at firm"])[1] == "raid"
assert trader.score_headlines(["Firm wins order"])[1] is None
journal.PATH = Path(tempfile.mkdtemp()) / "journal.csv"
sent = datetime(2026, 12, 10, 9, 32)
journal.record([t], sent)
journal.record([t], sent)
assert len(journal.load()) == 1
data = {"X": bars(op + [quiet, go, hit])}
journal.score(data, datetime(2026, 12, 10, 12, 0))
assert journal.load().result.isna().all()           # day not over yet
journal.score(data, datetime(2026, 12, 10, 21, 30))
assert float(journal.load().result.iloc[0]) > 0
assert "NOT ready" in journal.summary()
assert strategy.simulate(t, data["X"], not_before=time(11, 5)) is None  # mail too late

def session(day, volume):
    b = bars(op, f"{day} 09:15")
    b["Volume"] = volume
    return b

past = [f"2026-12-0{d}" for d in (1, 2, 3, 4, 7)]
def history(today_volume):
    return pd.concat([session(d, 100) for d in past] + [session("2026-12-10", today_volume)])

day = datetime(2026, 12, 10).date()
market = {"^NSEI": history(100), "HDFCBANK": history(200), "SBIN": history(300), "INFY": history(50)}
ranked = [(s, dict(feat, index_close=1000.0)) for s in ("HDFCBANK", "SBIN", "INFY")]
picked = [x[0]["symbol"] for x in strategy.select(ranked, market, day)]
assert picked == ["SBIN"], picked                    # busiest bank only; quiet INFY dropped
falling = [(s, dict(f, index_close=2000.0)) for s, f in ranked]
assert strategy.select(falling, market, day) == []   # Nifty down: no buys

assert datacheck.opening_problem(session("2026-12-10", 100), 3) is None
assert datacheck.opening_problem(session("2026-12-10", 0), 3) == "no volume"
days = pd.bdate_range(end="2026-12-09", periods=70)
good = pd.DataFrame(dict(Open=100.0, High=101.0, Low=99.0, Close=100.0, Volume=10), index=days)
assert datacheck.daily_problem(good, days[-1].date()) is None
assert datacheck.daily_problem(good, day) == "out of date"
bad = good.copy()
bad.iloc[-1, :4] = [150, 151, 149, 150]
assert datacheck.daily_problem(bad, days[-1].date()).startswith("jump")

et = "https://economictimes.indiatimes.com"
raw = [("Infosys wins large order - ET", et), ("Infosys wins large order - Mint", "https://www.livemint.com"),
       ("Infosys multibagger alert - ET", et), ("Infosys to double soon - X", "https://tips.example.com"),
       ("Markets close higher - ET", et)]
assert [t for t, _ in datacheck.trusted_news(raw, "Infosys")] == ["Infosys wins large order - ET"]
assert trader.order_time(datetime(2026, 12, 10, 9, 31, 20)) == time(9, 35)
assert trader.order_time(datetime(2026, 12, 10, 9, 46, 40)) == time(9, 50)
config.MIN_NIFTY_MOVE = 0.5
assert strategy.select(ranked, market, day) == []   # Nifty barely moved
config.MIN_NIFTY_MOVE = 0.0

# --- Monte-Carlo odds (the "time machine") ---
import numpy as _np
import montecarlo
_rng = _np.random.default_rng(19)
_frames = []
for _d in range(1, 23):                               # 22 synthetic 5-minute sessions
    _idx = pd.date_range(f"2026-11-{_d:02d} 09:15", periods=72, freq="5min", tz="Asia/Kolkata")
    _px = 1000 * _np.exp(_np.cumsum(_rng.normal(0, 0.002, len(_idx))))
    _hi = _px * (1 + _np.abs(_rng.normal(0, 0.001, len(_idx))))
    _lo = _px * (1 - _np.abs(_rng.normal(0, 0.001, len(_idx))))
    _frames.append(pd.DataFrame({"Open": _px, "High": _hi, "Low": _lo, "Close": _px, "Volume": 1000}, index=_idx))
_bars = pd.concat(_frames)
_od = montecarlo.analyze(dict(side="BUY", entry=1000.0, stop=994.0, target=1009.0),
                         _bars, datetime(2026, 11, 23).date(), replays=800, seed=19)
assert _od and 99.9 <= _od["target"] + _od["stop"] + _od["neither"] <= 100.1, _od
assert _od["hist"]["n"] >= 15 and "verdict" in _od
assert montecarlo.analyze(dict(side="BUY", entry=1000.0, stop=994.0, target=1009.0),
                          _bars.tail(300), day, replays=200) is None  # too little history -> no odds

print(trader.format_trades([(t, 1, [("sample headline", "")])]))
print("\nALL CHECKS PASSED")

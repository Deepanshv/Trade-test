"""Per-trade odds -- the 'time machine', adapted from the day-trader-skill idea.

Pure Python + numpy. No agent, no extra network: it reuses the 5-minute bars the
morning run already downloaded. For one trade it does two things:

  1. Monte-Carlo: replay the rest of the day many times by resampling THIS stock's
     own recent 5-minute bars (same time of day, +/- a few slots), scaled to the
     entry price, checking the stop first then the target each bar.
  2. History: replay the same stop/target spacing on every real past session.

It is a reality check built from the last ~60 days, not a prediction.
"""
from datetime import time
import numpy as np
import config
from strategy import after_open, SQUARE_OFF

OPEN = time(9, 15)
TOWARD_STOP = ("Leans toward the stop", "Strongly toward the stop")


def toward_stop(odds):
    """True when the odds verdict leans the wrong way (used to filter ideas)."""
    return bool(odds) and odds.get("verdict") in TOWARD_STOP


def _slot(t):
    """5-minute slot index from 09:15 (09:15 -> 0, 09:35 -> 4, 15:10 -> 71)."""
    return (t.hour * 60 + t.minute - (OPEN.hour * 60 + OPEN.minute)) // 5


def _sessions(bars, day):
    """Full past sessions before `day`, one DataFrame each (most recent last)."""
    bars = bars[(bars.index.date < day) & (bars.index.time >= OPEN) & (bars.index.time <= SQUARE_OFF)]
    out = []
    for _d, g in bars.groupby(bars.index.date):
        if len(g) >= 40:                      # enough of a session to trust
            out.append(g)
    return out


def _pools(sessions):
    """slot -> numpy array of (high, low, close) ratios vs the previous bar's close."""
    buckets = {}
    for g in sessions:
        c, h, l, o = g.Close.values, g.High.values, g.Low.values, g.Open.values
        slots = [_slot(x.time()) for x in g.index]
        for i in range(len(g)):
            base = o[0] if i == 0 else c[i - 1]
            if base > 0:
                buckets.setdefault(slots[i], []).append((h[i] / base, l[i] / base, c[i] / base))
    return {k: np.asarray(v, float) for k, v in buckets.items()}


def _verdict(target_pct, stop_pct, rr):
    """One honest line. Break-even win share for an rr-to-1 target is 1/(1+rr)."""
    decided = target_pct + stop_pct
    share = (target_pct / decided * 100) if decided > 0 else 0.0
    breakeven = 100.0 / (1.0 + rr)
    gap = share - breakeven
    if abs(gap) < 5:
        return ("Close to a coin flip" if abs(rr - 1) < 0.05 else "Close to break-even"), breakeven
    if gap >= 15:
        return "Strongly toward the target", breakeven
    if gap >= 5:
        return "Leans toward the target", breakeven
    if gap <= -15:
        return "Strongly toward the stop", breakeven
    return "Leans toward the stop", breakeven


def _history(sessions, entry, stop, target, sign, start, end):
    """Replay the same stop/target spacing (as % of entry) on each past session."""
    risk_pct, rew_pct = abs(entry - stop) / entry, abs(target - entry) / entry
    t = s = n = used = 0
    for g in sessions:
        c, h, l = g.Close.values, g.High.values, g.Low.values
        slots = [_slot(x.time()) for x in g.index]
        ent = next((i for i, sl in enumerate(slots) if sl >= start), None)
        if ent is None:
            continue
        used += 1
        ep = c[ent]
        sp, tp = ep * (1 - sign * risk_pct), ep * (1 + sign * rew_pct)
        res = 0
        for i in range(ent + 1, len(g)):
            if slots[i] > end:
                break
            if sign == 1:
                if l[i] <= sp:
                    res = -1; break
                if h[i] >= tp:
                    res = 1; break
            else:
                if h[i] >= sp:
                    res = -1; break
                if l[i] <= tp:
                    res = 1; break
        t, s, n = t + (res == 1), s + (res == -1), n + (res == 0)
    return {"target": t, "stop": s, "neither": n, "n": used}


def analyze(trade, bars, day, replays=None, seed=None, window=None):
    """Odds for one trade, or None if there is too little clean history."""
    if bars is None:
        return None
    replays = config.MC_REPLAYS if replays is None else replays
    seed = config.MC_SEED if seed is None else seed
    window = config.MC_WINDOW if window is None else window
    try:
        sessions = _sessions(bars, day)
    except Exception:
        return None
    if len(sessions) < 15:
        return None
    entry, stop, target = float(trade["entry"]), float(trade["stop"]), float(trade["target"])
    sign = 1 if trade["side"] == "BUY" else -1
    risk = abs(entry - stop)
    if risk <= 0:
        return None
    rr = sign * (target - entry) / risk                      # the target's R multiple
    pools = _pools(sessions)
    start = _slot(after_open(config.RANGE_MINUTES + 5)) + 1   # bars after the entry window opens
    end = _slot(SQUARE_OFF)
    cands = []
    for sl in range(start, end + 1):
        parts = [pools[k] for k in range(sl - window, sl + window + 1) if k in pools]
        cands.append(np.vstack(parts) if parts else None)
    if not any(c is not None for c in cands):
        return None

    rng = np.random.default_rng(seed)
    price = np.full(replays, entry, float)
    alive = np.ones(replays, bool)
    outcome = np.zeros(replays, int)                         # 1 target, -1 stop, 0 neither
    rmult = np.zeros(replays, float)
    for arr in cands:
        if arr is None or not len(arr):
            continue
        pick = arr[rng.integers(0, len(arr), replays)]
        hi, lo, cl = price * pick[:, 0], price * pick[:, 1], price * pick[:, 2]
        if sign == 1:
            hs = alive & (lo <= stop)
            ht = alive & ~hs & (hi >= target)
        else:
            hs = alive & (hi >= stop)
            ht = alive & ~hs & (lo <= target)
        rmult[hs], outcome[hs] = -1.0, -1
        rmult[ht], outcome[ht] = rr, 1
        alive = alive & ~hs & ~ht
        price = np.where(alive, cl, price)
    rmult[alive] = sign * (price[alive] - entry) / risk      # neither: mark-to-close R

    tgt = float((outcome == 1).mean() * 100)
    stp = float((outcome == -1).mean() * 100)
    nei = float(alive.mean() * 100)
    green = float(((outcome == 1) | (alive & (sign * (price - entry) > 0))).mean() * 100)
    verdict, breakeven = _verdict(tgt, stp, rr)
    return {"target": tgt, "stop": stp, "neither": nei, "green": green,
            "avg_r": float(rmult.mean()), "verdict": verdict, "breakeven": breakeven,
            "replays": replays, "seed": seed, "sessions": len(sessions), "rr": rr,
            "hist": _history(sessions, entry, stop, target, sign, start, end)}

"""The trading rules. Live mails and the backtest both use these functions."""
from datetime import datetime, time, timedelta
import math
import pandas as pd
import config
import datacheck

ENTRY_UNTIL, SQUARE_OFF = time(11, 0), time(15, 10)


def after_open(minutes):
    return (datetime(2000, 1, 1, 9, 15) + timedelta(minutes=minutes)).time()


def charges(buy_value, sell_value):
    """Broker and statutory charges for one NSE intraday round trip, in rupees."""
    brokerage = sum(min(v * config.BROKERAGE_PCT / 100, config.BROKERAGE_CAP)
                    for v in (buy_value, sell_value))
    turnover = buy_value + sell_value
    exchange, sebi = turnover * 0.0000307, turnover * 0.000001
    stt, stamp = sell_value * 0.00025, buy_value * 0.00003
    return brokerage + exchange + sebi + stt + stamp + 0.18 * (brokerage + exchange + sebi)


def net_result(side, qty, entry, exit_price):
    sign = 1 if side == "BUY" else -1
    buy, sell = (entry, exit_price) if sign == 1 else (exit_price, entry)
    slip = qty * (entry + exit_price) * config.SLIPPAGE_PCT / 100
    return float(qty * (sell - buy) - charges(qty * buy, qty * sell) - slip)


def to_tick(p):
    """Round to a price step the exchange accepts."""
    for limit, step in ((1000, 0.05), (5000, 0.1), (10000, 0.5), (20000, 1)):
        if p < limit:
            break
    else:
        step = 5
    return round(round(p / step) * step, 2)


def daily_features(daily, index_close):
    """Features from completed days only. Returns None if no clear trend."""
    d = daily.dropna()
    if len(d) < 60:
        return None
    c = d["Close"]
    ema20 = c.ewm(span=20, adjust=False).mean().iloc[-1]
    ema50 = c.ewm(span=50, adjust=False).mean().iloc[-1]
    prev = c.shift(1)
    tr = pd.concat([d.High - d.Low, (d.High - prev).abs(), (d.Low - prev).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean().iloc[-1]
    last = c.iloc[-1]
    if last > ema20 > ema50:
        side = "BUY"
    elif last < ema20 < ema50:
        side = "SELL"
    else:
        return None
    idx = index_close.dropna()
    rel = (last / c.iloc[-21] - 1) - (idx.iloc[-1] / idx.iloc[-21] - 1)
    vol_ratio = d.Volume.iloc[-1] / max(d.Volume.iloc[-21:-1].mean(), 1)
    sign = 1 if side == "BUY" else -1
    score = sign * rel * 100 + min(vol_ratio, 3)
    return dict(side=side, score=float(score), atr=float(atr), prev_close=float(last),
                rel_pct=float(rel * 100), vol_ratio=float(vol_ratio))


def plan_trade(symbol, feat, opening):
    """opening = today's 5-minute candles of the opening range."""
    if len(opening) < config.RANGE_MINUTES // 5:
        return None
    hi, lo = float(opening.High.max()), float(opening.Low.min())
    atr, side = feat["atr"], feat["side"]
    gap = float(opening.Open.iloc[0]) / feat["prev_close"] - 1
    if abs(gap) > config.MAX_GAP_PCT / 100 or (hi - lo) > 0.8 * atr:
        return None  # big gap or very wild opening: skip
    sign = 1 if side == "BUY" else -1
    entry = hi * 1.0005 if side == "BUY" else lo * 0.9995
    far_side = lo if side == "BUY" else hi
    dist = min(abs(entry - far_side), config.STOP_ATR_MULT * atr)
    dist = max(dist, entry * config.MIN_STOP_PCT / 100)  # tight stops get hit by noise
    entry = to_tick(entry)
    stop = to_tick(entry - sign * dist)
    target = to_tick(entry + sign * dist * config.REWARD_RISK)
    dist = abs(entry - stop)
    qty = math.floor(min(config.CAPITAL * config.RISK_PCT / 100 / dist,
                         config.CAPITAL / config.SLOTS / entry))
    if qty < 1 or entry < config.MIN_PRICE:
        return None
    profit = net_result(side, qty, entry, target)
    loss = -net_result(side, qty, entry, stop)
    if profit <= 0:
        return None  # costs would eat the whole target
    if config.MIN_NET_RR and (loss <= 0 or profit / loss < config.MIN_NET_RR):
        return None  # after costs the reward is too small for the risk taken
    return dict(symbol=symbol, side=side, entry=entry, stop=stop, target=target, qty=qty,
                amount=qty * entry, profit=profit, loss=loss, breakeven=loss / (loss + profit),
                atr_pct=atr / entry * 100, day_open=float(opening.Open.iloc[0]),
                prev_close=feat["prev_close"], gap_pct=gap * 100, **{
                    k: feat[k] for k in ("score", "rel_pct", "vol_ratio")})


def simulate(trade, bars, not_before=None):
    """Net rupee result on one day's candles, or None if never entered.
    EXIT_MODE 'target': fixed stop/target; if both are touched in one candle, assume the stop.
    EXIT_MODE 'trail': let it run -- move the stop to breakeven at +1R, then trail it under
    the previous 5-minute candle; exit on a stop touch or at square-off."""
    sign = 1 if trade["side"] == "BUY" else -1
    entry, stop, target = trade["entry"], trade["stop"], trade["target"]
    risk = abs(entry - stop)
    trailing = config.EXIT_MODE == "trail"
    fill, last, trail, moved_be, prev_extreme = None, None, stop, False, None
    start = after_open(config.RANGE_MINUTES + 5)  # the mail says: order from this time
    if not_before:
        start = max(start, not_before)  # the mail arrived late
    for ts, b in bars.iterrows():
        t = ts.time()
        if t < start:
            continue
        if t >= SQUARE_OFF:
            break
        last = float(b.Close)
        if fill is None:
            if t >= ENTRY_UNTIL:
                return None
            if (b.High if sign == 1 else -b.Low) < sign * entry:
                continue
            fill = max(entry, b.Open) if sign == 1 else min(entry, b.Open)
            if abs(fill - entry) > 0.25 * abs(entry - stop):
                return None  # price ran away: do not chase
            prev_extreme = float(b.Low if sign == 1 else b.High)
        worst, best = (b.Low, b.High) if sign == 1 else (b.High, b.Low)
        if trailing:
            if sign * (float(worst) - trail) <= 0:
                return net_result(trade["side"], trade["qty"], fill, trail)
            if not moved_be and sign * (float(best) - entry) >= risk:
                trail, moved_be = entry, True  # risk-free: lock the stop at breakeven
            if moved_be and prev_extreme is not None:
                trail = max(trail, prev_extreme) if sign == 1 else min(trail, prev_extreme)
            prev_extreme = float(b.Low if sign == 1 else b.High)
        else:
            if sign * (worst - stop) <= 0:
                return net_result(trade["side"], trade["qty"], fill, stop)
            if sign * (best - target) >= 0:
                return net_result(trade["side"], trade["qty"], fill, target)
    return None if fill is None else net_result(trade["side"], trade["qty"], fill, last)


def sector(symbol):
    return next((k for k, v in config.SECTORS.items() if symbol in v.split()), symbol)


def open_volume_ratio(history, day):
    """Today's opening-range volume against the same minutes on earlier days."""
    early = history[history.index.time < after_open(config.RANGE_MINUTES)]
    by_day = early.Volume.groupby(early.index.date).sum()
    before = by_day[(by_day.index < day) & (by_day > 0)].tail(14)
    if len(before) < 5 or day not in by_day.index:
        return None
    return float(by_day[day] / before.mean())


def select(ranked, intra, day, veto=None):
    """Choose the day's trades. veto(symbol, trade) may return extra info, or None to reject."""
    end = after_open(config.RANGE_MINUTES)
    index = intra[config.INDEX]
    index = index[(index.index.date == day) & (index.index.time < end)]
    if index.empty:
        return []
    candidates = []
    for symbol, feat in ranked:
        if symbol not in intra:
            continue
        if abs(index.Close.iloc[-1] / feat["index_close"] - 1) * 100 < config.MIN_NIFTY_MOVE:
            continue
        if config.NIFTY_FILTER:
            up = index.Close.iloc[-1] > feat["index_close"]
            if up != (feat["side"] == "BUY"):
                continue
        bars = intra[symbol]
        opening = bars[(bars.index.date == day) & (bars.index.time < end)]
        if datacheck.opening_problem(opening, config.RANGE_MINUTES // 5):
            continue
        ratio = open_volume_ratio(bars, day)
        if config.MIN_OPEN_VOLUME and (ratio is None or ratio < config.MIN_OPEN_VOLUME):
            continue
        trade = plan_trade(symbol, feat, opening)
        if trade:
            trade["open_volume"] = ratio
            candidates.append(trade)
    if config.MIN_OPEN_VOLUME:
        candidates.sort(key=lambda t: -t["open_volume"])  # busiest stocks first
    chosen, used = [], set()
    for trade in candidates:
        if len(chosen) == config.MAX_TRADES:
            break
        if sector(trade["symbol"]) in used:
            continue
        extra = veto(trade["symbol"], trade) if veto else ()
        if extra is None:
            continue
        chosen.append((trade, *extra))
        used.add(sector(trade["symbol"]))
    return chosen

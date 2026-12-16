"""Usage: python trader.py evening | morning | backtest   (add --wait on a scheduler)"""
import os, re, sys, tempfile, time as clock, smtplib, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, time, timedelta
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
import pandas as pd
import config
import datacheck
import journal
import dashboard
import montecarlo
import records
from strategy import daily_features, select, simulate, after_open, to_tick, ENTRY_UNTIL, SQUARE_OFF

IST = ZoneInfo("Asia/Kolkata")
BAD = ("falls", "slumps", "plunge", "probe", "fraud", "raid", "penalty", "downgrade", "loss",
       "resign", "default", "ban", "weak", "misses", "tumbles", "sinks",
       "outage", "glitch", "hack", "breach", "disruption", "recall", "lawsuit", "halt")
GOOD = ("surge", "jumps", "rally", "wins", "order", "upgrade", "profit", "beats", "record",
        "approval", "acquire", "dividend", "buyback", "gains", "soars")


def now():
    return datetime.now(IST)


def ampm(t):
    """09:35 -> '9:35 AM' (friendlier than 24-hour for a new trader)."""
    return t.strftime("%I:%M %p").lstrip("0")


def download(interval, period):
    import yfinance as yf
    try:  # a per-run tz cache avoids the "database is locked" sqlite clash on CI
        yf.set_tz_cache_location(os.path.join(tempfile.gettempdir(), "yf-tz-cache"))
    except Exception:
        pass
    tickers = [s + ".NS" for s in config.UNIVERSE] + [config.INDEX]
    out = {}
    for attempt in range(3):  # threads=False + retry: slower but dodges cache locks and flaky fetches
        raw = yf.download(tickers, interval=interval, period=period, group_by="ticker",
                          auto_adjust=True, progress=False, threads=False)
        levels = raw.columns.get_level_values(0) if hasattr(raw, "columns") else []
        for t in tickers:
            if t.removesuffix(".NS") in out or t not in levels:
                continue
            df = raw[t].dropna()
            if len(df):
                if df.index.tz is not None:
                    df.index = df.index.tz_convert(IST)
                out[t.removesuffix(".NS")] = df
        if config.INDEX in out and len(out) >= len(tickers) * 0.6:
            break
        clock.sleep(3)
    return out


def news(name):
    """Headlines from the last 36 hours and a rough keyword score."""
    q = urllib.parse.quote(f'"{name}" share when:2d')
    url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        root = ET.fromstring(urllib.request.urlopen(req, timeout=15).read())
        items = []
        for it in root.iter("item"):
            when = parsedate_to_datetime(it.findtext("pubDate"))
            source = it.find("source")
            if now() - when < timedelta(hours=36):
                items.append((it.findtext("title"), source.get("url") if source is not None else "",
                              it.findtext("link"), when))
        items.sort(key=lambda x: x[3], reverse=True)
        items = datacheck.trusted_news(items, name)[:3]
    except Exception as e:
        return None, [("news could not be loaded: " + type(e).__name__, "")]
    score, flag = score_headlines([x[0] for x in items])
    heads = [(x[0], x[2]) for x in items]
    if flag:
        heads.insert(0, (f"RED FLAG: {flag}", ""))
    return score, heads


RED_FLAGS = ("raid", "fraud", "probe", "sebi order", "sebi notice", "pledge", "default",
             "auditor resign", "ceo resign", "cfo resign", "scam", "insolvency",
             "outage", "glitch", "hack", "breach", "data leak", "disruption", "recall")
FIXES = {"narrows loss": "gains", "loss narrows": "gains", "narrows losses": "gains",
         "falls less than expected": "beats", "profit falls": "falls", "profit drops": "falls"}


def score_headlines(titles):
    """(score, red_flag). Any red flag means: do not trade this stock today."""
    text = " | ".join(titles).lower().replace(",", " ")
    flag = next((r for r in RED_FLAGS if re.search(rf"\b{r}(s|ed|ing)?\b", text)), None)
    for old, new in FIXES.items():
        text = text.replace(old, new)
    words = text.split()
    good = sum(w.startswith(GOOD) for w in words)
    bad = sum(w == b or w == b + "s" for w in words for b in BAD)
    return good - bad, flag


def results_due(symbol, today):
    """True/False if quarterly results are due around today, None if unknown."""
    try:
        import yfinance as yf
        dates = yf.Ticker(symbol + ".NS").calendar.get("Earnings Date") or []
    except Exception:
        return None
    if any(-1 <= (d - today).days <= 1 for d in dates):
        return True
    return False if any(d > today for d in dates) else None


def order_time(sent):
    """Earliest 5-minute mark for placing orders, allowing time to read the mail."""
    ready = sent + timedelta(minutes=2)
    ready += timedelta(minutes=-ready.minute % 5)
    return max(after_open(config.RANGE_MINUTES + 5), ready.time().replace(second=0, microsecond=0))


def rank(daily, before, rejected=None):
    """All trending stocks with trustworthy data, using only days before `before`."""
    idx = daily.get(config.INDEX)
    if idx is None:
        raise RuntimeError("Market index (^NSEI) data was unavailable after retries; re-run shortly.")
    idx = idx[idx.index.date < before].Close.dropna()
    last_session = idx.index[-1].date()
    found = []
    for s in config.UNIVERSE:
        df = daily.get(s)
        df = df[df.index.date < before] if df is not None else None
        problem = "no data" if df is None else datacheck.daily_problem(df, last_session)
        if problem:
            if rejected is not None:
                rejected.append(f"{s} ({problem})")
            continue
        f = daily_features(df, idx)
        if f:
            f["index_close"] = float(idx.iloc[-1])
            found.append((s, f))
    return sorted(found, key=lambda x: -x[1]["score"])


def data_report(rejected):
    return f"DATA CHECK: {len(rejected)} stock(s) removed" + (": " + ", ".join(rejected) if rejected else ".")


def backtest_trades(daily, intra, cache):
    results, days = [], sorted(d for d in set(intra[config.INDEX].index.date) if d < now().date())
    if config.MIN_OPEN_VOLUME:
        days = days[5:]  # earlier days have no volume average yet
    for day in days:
        if day not in cache:
            cache[day] = rank(daily, day)  # same for every setup
        for (trade,) in select(cache[day], intra, day):
            bars = intra[trade["symbol"]]
            pnl = simulate(trade, bars[bars.index.date == day])
            if pnl is not None:
                results.append((day, pnl))
    return results, days


VARIANTS = {"Current settings": {}, "30-min range": {"RANGE_MINUTES": 30},
            "Best 1 trade only": {"MAX_TRADES": 1}, "Wider stop (0.8%)": {"MIN_STOP_PCT": 0.8},
            "Trailing exit": {"EXIT_MODE": "trail"},
            "Wider stop (1.0 ATR)": {"STOP_ATR_MULT": 1.0},
            "Trail + wide stop": {"EXIT_MODE": "trail", "STOP_ATR_MULT": 1.0},
            "Net R:R >= 1.0": {"MIN_NET_RR": 1.0},
            "Trail + net R:R": {"EXIT_MODE": "trail", "STOP_ATR_MULT": 1.0, "MIN_NET_RR": 1.0},
            "No new filters": {"MIN_OPEN_VOLUME": 0, "NIFTY_FILTER": False},
            "Skip flat Nifty": {"MIN_NIFTY_MOVE": 0.2}, "Gap limit 0.75%": {"MAX_GAP_PCT": 0.75}}


def run_backtest(daily, intra):
    lines = ["BACKTEST after charges and slippage (news and results-day filters not included)",
             f"{'Setup':19}{'Trades':>7}{'Winners':>8}{'Net Rs':>9}{'PF':>6}{'1st half':>9}{'2nd half':>9}{'Max fall':>9}"]
    cache = {}
    for name, change in VARIANTS.items():
        old = {k: getattr(config, k) for k in change}
        vars(config).update(change)
        try:
            results, days = backtest_trades(daily, intra, cache)
        finally:
            vars(config).update(old)
        if not results:
            lines.append(f"{name:19}  no trades")
            continue
        s = pd.Series([p for _, p in results], index=[d for d, _ in results])
        by_day = s.groupby(level=0).sum()
        curve = pd.concat([pd.Series([0.0]), by_day.cumsum()])
        mid = days[len(days) // 2]
        first = sum(p for d, p in results if d < mid)
        lines.append(f"{name:19}{len(s):>7}{(s > 0).mean():>8.0%}{s.sum():>9,.0f}{journal.profit_factor(s):>6.2f}{first:>9,.0f}"
                     f"{s.sum() - first:>9,.0f}{(curve - curve.cummax()).min():>9,.0f}")
    lines += ["Trust a setup only if BOTH halves are positive. Picking the best row from",
              "60 days can be pure luck (more rows, more chance), so paper trade it first.",
              "PF = money won / money lost. Below 1 loses; look for above 1.3."]
    return "\n".join(lines)


def evening():
    daily = download("1d", "1y")
    day = now().date() + timedelta(days=1)
    lines = ["WATCHLIST for the next session (not trades yet; wait for the 9:30 mail)", ""]
    rejected, watch = [], []
    for s, f in rank(daily, day, rejected)[:8]:
        score, heads = news(config.UNIVERSE[s])
        watch.append({"s": s, "f": f, "score": score, "heads": heads, "name": config.UNIVERSE[s]})
        lines.append(f"{f['side']:4} {s:11} close {f['prev_close']:,.1f} | vs Nifty 20d {f['rel_pct']:+.1f}% "
                     f"| volume {f['vol_ratio']:.1f}x | news score {score}")
        lines += [f"      - {t}\n        {link}" for t, link in heads]
    intra = download("5m", "60d")
    journal.score(intra, now())
    data_line, paper, bt = data_report(rejected), journal.summary(), run_backtest(daily, intra)
    lines += ["", data_line, "", paper, "", bt]
    epayload = {"mode": "evening", "watchlist": watch, "paper_record": paper,
                "backtest": bt, "data_check": data_line}
    disc = journal.discipline(config.COOLOFF_LOSSES)
    if disc["status"] == "cooloff":
        epayload["banner"] = disc["message"]
    send("Evening watchlist", "\n".join(lines), epayload)


def morning(wait):
    today = now().date()
    if not wait and now().time() < after_open(config.RANGE_MINUTES + 1):
        return send("Too early", "Run the morning scan after the opening range ends.",
                    {"mode": "morning", "note": "It's before the opening range has formed. The morning scan "
                     "runs after 9:31 AM — nothing to do yet."})
    if now().time() > time(10, 15):
        return send("No trades: scan ran too late", f"It ran at {now():%H:%M} IST. Setups are stale.",
                    {"mode": "morning", "note": f"Today's scan ran at {ampm(now().time())}, after the 10:15 AM "
                     "cut-off, so the setups are stale. No trade today — and that's fine, not trading is a "
                     "valid outcome. Tomorrow's scan runs at 9:31 AM."})
    while True:
        intra = download("5m", "60d")  # 60d gives the Monte-Carlo a proper pool of sessions
        idx = intra.get(config.INDEX)
        if idx is not None and ((idx.index.date == today) & (idx.index.time >= after_open(config.RANGE_MINUTES))).any():
            break
        if not wait or now().time() >= time(10, 5):
            return send("No trades: no fresh data", "Market holiday, or the free data feed is delayed.",
                        {"mode": "morning", "note": "No fresh market data yet — a holiday, or the free data "
                         "feed is delayed. No trade today."})
        clock.sleep(60)

    def check_news(symbol, trade):
        due = results_due(symbol, today)
        if due:
            return None  # results day: price can jump either way
        score, heads = news(config.UNIVERSE[symbol])
        if score is not None and score * (1 if trade["side"] == "BUY" else -1) <= -2:
            return None  # news clearly against the trade
        if heads and heads[0][0].startswith("RED FLAG"):
            return None
        if due is None:
            heads = heads + [("Results date unknown: check NSE before trading", "")]
        return score, heads

    daily, rejected = download("1d", "1y"), []
    latest = max(d for d in daily[config.INDEX].index.date if d < today)
    if (today - latest).days > 5:
        return send("No trades: daily data is old", f"Latest daily data is from {latest}.",
                    {"mode": "morning", "note": f"The daily data is old (latest {latest}). Skipping today to be safe."})
    ranked = rank(daily, today, rejected)
    trades = select(ranked, intra, today, check_news)
    sent = now()
    of, data_line = order_time(sent), data_report(rejected)
    cards = []
    for t, score, heads in trades:
        buy = t["side"] == "BUY"
        limit = to_tick(t["entry"] + (1 if buy else -1) * 0.25 * abs(t["entry"] - t["stop"]))
        card = {"t": t, "score": score, "heads": heads, "limit": limit,
                "name": config.UNIVERSE.get(t["symbol"], t["symbol"])}
        if config.MONTE_CARLO:
            try:
                card["odds"] = montecarlo.analyze(t, intra.get(t["symbol"]), today)
            except Exception as e:
                print("odds skipped for", t["symbol"], type(e).__name__, e)
        cards.append(card)
    if config.MC_FILTER:                                   # drop ideas the odds lean against
        kept, skipped = [], []
        for c in cards:
            (skipped if montecarlo.toward_stop(c.get("odds")) else kept).append(c)
        kept.sort(key=lambda c: -((c.get("odds") or {}).get("avg_r", 0.0)))   # best odds first
        cards = kept
        if skipped:
            data_line += "  Low-odds skipped: " + ", ".join(c["name"] for c in skipped) + "."
    kept = [(c["t"], c["score"], c["heads"]) for c in cards]
    shown = {c["t"]["symbol"] for c in cards}            # also-watching list, so there are always names to study
    watch = []
    for s, f in ranked:
        if len(watch) >= 6:
            break
        if s in shown:
            continue
        wscore, wheads = news(config.UNIVERSE[s])
        watch.append({"s": s, "f": f, "score": wscore, "heads": wheads, "name": config.UNIVERSE[s]})
    payload = {"mode": "morning", "data_check": data_line, "trades": cards, "watchlist": watch,
               "order_from": ampm(of), "entry_until": ampm(ENTRY_UNTIL), "square_off": ampm(SQUARE_OFF)}
    disc = journal.discipline(config.COOLOFF_LOSSES)
    if disc["status"] == "cooloff":
        payload["banner"] = disc["message"]
    send(f"{len(cards)} trade idea(s)", format_trades(kept, of) + "\n\n" + data_line, payload)
    journal.record([c["t"] for c in cards], sent)


def format_trades(trades, order_from=None):
    order_from = order_from or after_open(config.RANGE_MINUTES + 5)
    if not trades:
        return "No stock passed the rules today. Not trading is the plan."
    out = []
    for n, (t, score, heads) in enumerate(trades, 1):
        buy = t["side"] == "BUY"
        limit = t["entry"] + (1 if buy else -1) * 0.25 * abs(t["entry"] - t["stop"])
        out += [f"#{n}  {t['side']} {t['symbol']} (intraday/MIS)",
                f"  Entry: SL-limit {t['side']} order, trigger Rs {t['entry']:,.2f}, limit Rs {to_tick(limit):,.2f}",
                f"  Order at {order_from:%H:%M} or later. If price is already between trigger and limit,",
                f"  use a normal limit order at the limit. If it is {'above' if buy else 'below'} the limit, skip.",
                f"  Stop loss: Rs {t['stop']:,.2f}",
                f"  Target:    Rs {t['target']:,.2f}",
                f"  Quantity:  {t['qty']}  (amount about Rs {t['amount']:,.0f})",
                f"  If target hits: about +Rs {t['profit']:,.0f}",
                f"  If stop hits:   about -Rs {t['loss']:,.0f}  (can be more in a sharp move)",
                f"  Break-even win rate for this setup: {t['breakeven']:.0%}",
                f"  Why: trend {t['side']}, vs Nifty 20d {t['rel_pct']:+.1f}%, volume {t['vol_ratio']:.1f}x, "
                f"usual daily range {t['atr_pct']:.1f}%, news score {score}"]
        if t.get("open_volume"):
            out.append(f"  Opening volume today: {t['open_volume']:.1f}x its recent average")
        out += [f"    - {h}\n      {link}" for h, link in heads]
        out.append("")
    out += ["RULES: cancel if not entered by 11:00. Place the stop loss as soon as you are filled.",
            "When the stop or the target fills, cancel the other order at once.",
            "Close anything still open by 15:10. These are rule-based ideas, not guarantees."]
    return "\n".join(out)


def send(subject, body, payload=None):
    subject = f"[Trade mailer] {subject} - {now():%d %b %Y}"
    payload = dict(payload or {})
    payload.setdefault("title", subject)
    payload.setdefault("generated", f"{now():%d %b %Y, %H:%M} IST")
    payload.setdefault("body", body)
    try:
        dashboard.write(payload)  # always refresh the page so the link is never stale
    except Exception as e:
        print("dashboard not written:", type(e).__name__, e)
    try:
        records.save(payload, now())  # archive this run (ideas/odds, or the no-trade reason)
    except Exception as e:
        print("record not saved:", type(e).__name__, e)
    url = os.getenv("DASHBOARD_URL", "").strip()
    if url:
        body += f"\n\n----\nLive dashboard: {url}\n(updated after each weekday run)"
    print(subject, body, sep="\n\n")
    user, password = os.getenv("GMAIL_USER"), os.getenv("GMAIL_APP_PASSWORD")
    if not (user and password):
        print("\n(Email not configured, printed only.)")
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"] = subject, user
    msg["To"] = os.getenv("MAIL_TO") or config.MAIL_TO_DEFAULT or user
    msg.set_content(body)  # plain-text fallback
    try:
        msg.add_alternative(dashboard.render_email(payload, body, url), subtype="html")
    except Exception as e:
        print("html email not built:", type(e).__name__, e)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, password)
        s.send_message(msg)


def wait_until(t):
    secs = (datetime.combine(now().date(), t, IST) - now()).total_seconds()
    if secs > 0:
        clock.sleep(secs)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    wait = "--wait" in sys.argv
    try:
        if mode == "morning":
            if wait:
                wait_until(after_open(config.RANGE_MINUTES + 1))
            morning(wait)
        elif mode == "evening":
            if wait:
                wait_until(time(21, 30))
            evening()
        elif mode == "backtest":
            print(run_backtest(download("1d", "1y"), download("5m", "60d")))
        else:
            print(__doc__)
    except Exception as e:
        send("ERROR, no output today", f"{type(e).__name__}: {e}")
        raise

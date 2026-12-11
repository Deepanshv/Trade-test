"""Filters that throw away suspicious price data and unreliable news."""
import re
from urllib.parse import urlparse
import pandas as pd

TRUSTED = ("economictimes.indiatimes.com", "moneycontrol.com", "business-standard.com",
           "livemint.com", "thehindubusinessline.com", "thehindu.com", "reuters.com",
           "cnbctv18.com", "financialexpress.com", "ndtvprofit.com", "businesstoday.in",
           "nseindia.com", "bseindia.com")
TIPS = re.compile(r"multibagger|stocks? to (buy|sell|watch)|buy or sell|target price|price target|"
                  r"hot stocks?|stock picks?|should you (buy|sell|invest)|share price (live|today)|"
                  r"sponsored|brand ?stor|penny stock", re.I)


def daily_problem(df, last_session):
    """Why this daily history cannot be trusted, or None."""
    if len(df) < 60:
        return "too little history"
    if df.index[-1].date() != last_session:
        return "out of date"
    d = df.tail(60)
    prices = d[["Open", "High", "Low", "Close"]]
    if prices.isna().any().any() or (prices <= 0).any().any():
        return "missing or zero price"
    if ((d.High < prices[["Open", "Close"]].max(axis=1) * 0.998).any()
            or (d.Low > prices[["Open", "Close"]].min(axis=1) * 1.002).any()):
        return "high/low do not match open/close"
    if (d.Close.pct_change().abs() > 0.20).any():
        return "jump above 20% (split, bad tick or extreme event)"
    if (d.Volume.tail(20) <= 0).sum() > 1:
        return "volume missing"
    return None


def opening_problem(bars, count):
    if len(bars) != count:
        return "missing candles"
    if (pd.Series(bars.index).diff().dropna() != pd.Timedelta(minutes=5)).any():
        return "gap between candles"
    if (bars[["Open", "High", "Low", "Close"]] <= 0).any().any() or (bars.High < bars.Low).any():
        return "bad price"
    if ((bars.High / bars.Low - 1) > 0.05).any():
        return "5-minute spike above 5%"
    if bars.Volume.sum() <= 0:
        return "no volume"
    return None


def trusted_news(items, name):
    """items = (title, publisher_url, ...). Keep reliable, relevant, non-tip, non-repeated ones."""
    kept, seen = [], []
    words = name.lower().replace(" and ", " ").split()
    key = words[0] if len(words[0]) > 2 else name.lower()
    for item in items:
        title, source = item[0], item[1]
        host = (urlparse(source or "").hostname or "").lower()
        if not any(host == t or host.endswith("." + t) for t in TRUSTED):
            continue
        headline = title.rsplit(" - ", 1)[0]
        if TIPS.search(headline) or key not in headline.lower():
            continue
        tokens = set(re.findall(r"[a-z0-9]+", headline.lower()))
        if any(len(tokens & s) / max(len(tokens | s), 1) > 0.6 for s in seen):
            continue  # the same story copied around
        seen.append(tokens)
        kept.append(item)
    return kept

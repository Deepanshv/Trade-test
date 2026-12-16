"""Builds the web dashboard (index.html) AND the structured HTML email body.

No external libraries, no JS, no network -- just string building.
Design system lives in DESIGN.md. Palette: black / white / green / red. The web page
is a tight, token-based responsive layout; the watchlist table reflows to stacked rows
on phones (no horizontal scroll). The email uses inline-styled tables for Gmail/Outlook.
Trade cards are beginner-first: full company name, UP/DOWN chip, plain lead line, then
Today / Timing / Prices / Money, plus a short discipline checklist.
"""
import html
from pathlib import Path

SITE_DIR = Path(__file__).with_name("site")
RUPEE = "&#8377;"
UP, DOWN = "&#9650;", "&#9660;"
GREEN = "#16c784"
RED = "#ea3943"

# ---------------------------------------------------------------- web dashboard

_CSS = """
:root{--s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:24px;--s6:32px;--s7:48px;--r:10px;--maxw:920px;
--bg:#0a0a0b;--surface:#141418;--surface2:#101014;--line:rgba(255,255,255,.08);--line2:rgba(255,255,255,.15);
--fg:#ededef;--muted:#8a8a93;--faint:#5c5c66;--green:#16c784;--red:#ea3943;
--mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font-size:14px;line-height:1.5;
font-family:ui-sans-serif,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:var(--maxw);margin:0 auto;padding:0 var(--s4) var(--s7)}
header{position:sticky;top:0;z-index:10;display:flex;align-items:center;gap:var(--s2) var(--s3);flex-wrap:wrap;
padding:var(--s3) 0;margin-bottom:var(--s5);background:rgba(10,10,11,.78);
backdrop-filter:blur(14px) saturate(140%);-webkit-backdrop-filter:blur(14px) saturate(140%);border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:var(--s2);min-width:0}
.dot{width:8px;height:8px;border-radius:50%;background:var(--green);flex:none;box-shadow:0 0 0 3px rgba(22,199,132,.18)}
h1{font-size:16px;font-weight:600;margin:0;letter-spacing:-.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chip{font-size:10px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;
padding:4px 9px;border-radius:6px;border:1px solid var(--line2);color:var(--fg);flex:none}
.when{margin-left:auto;color:var(--muted);font-size:12px;font-family:var(--mono);white-space:nowrap}
h2{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.16em;color:var(--muted);
margin:var(--s6) 0 var(--s3);display:flex;align-items:center;gap:var(--s3)}
h2::after{content:"";flex:1;height:1px;background:var(--line)}
.muted{color:var(--muted)}.pos{color:var(--green)}.neg{color:var(--red)}
.summary{font-size:13.5px;color:var(--fg);margin:0 2px var(--s3);line-height:1.5}
.caption{color:var(--muted);font-size:12px;margin:calc(-1 * var(--s1)) 2px var(--s3);line-height:1.5}
details.guide{border:1px solid var(--line);border-left:2px solid var(--green);background:var(--surface);
border-radius:var(--r);margin-bottom:var(--s4);overflow:hidden}
details.guide summary{cursor:pointer;list-style:none;padding:var(--s3) var(--s4);font-size:13px;
font-weight:600;color:var(--fg);display:flex;justify-content:space-between;align-items:center}
details.guide summary::-webkit-details-marker{display:none}
details.guide summary::after{content:"+";color:var(--muted);font-weight:400;font-size:17px}
details.guide[open] summary::after{content:"\\2212"}
.guide-body{padding:0 var(--s4) var(--s4);font-size:12.5px;color:var(--muted);line-height:1.65}
.guide-body b{color:var(--fg)}
.guide-body ul{margin:var(--s2) 0 0;padding-left:var(--s4)}.guide-body li{margin:var(--s1) 0}
.guide-body dt{color:var(--fg);font-weight:600;margin-top:var(--s3)}.guide-body dd{margin:2px 0 0}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,290px),1fr));gap:var(--s3)}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
padding:var(--s4);position:relative;overflow:hidden;transition:border-color .15s}
.card:hover{border-color:var(--line2)}
.card::before{content:"";position:absolute;inset:0 auto 0 0;width:2px}
.card.BUY::before{background:var(--green)}.card.SELL::before{background:var(--red)}
.chead{display:flex;align-items:center;gap:var(--s2);flex-wrap:wrap;margin-bottom:2px}
.side{font-size:10px;font-weight:800;letter-spacing:.06em;padding:3px 8px;border-radius:5px}
.side.BUY{background:var(--green);color:#07120d}.side.SELL{background:var(--red);color:#1a0607}
.sym{font-size:15.5px;font-weight:600;line-height:1.2}
.tkr{font-size:11px;color:var(--faint);font-family:var(--mono);font-weight:500}
.dir{font-size:11px;font-weight:700;letter-spacing:.04em}
.dir.up{color:var(--green)}.dir.down{color:var(--red)}
.tag{font-size:11px;color:var(--faint);margin-bottom:var(--s3)}
.lead{font-size:13px;line-height:1.55;margin:0 0 var(--s1);color:#d2d2d8}
.shortnote{margin:0 0 var(--s1);font-size:11.5px;color:var(--muted);line-height:1.5;
border-left:2px solid var(--line2);padding-left:var(--s2)}
.block{margin-top:var(--s3)}
.blabel{font-size:10px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--faint);margin-bottom:var(--s1)}
.rows{display:grid;grid-template-columns:1fr auto;gap:5px var(--s3);font-size:13.5px}
.rows .k{color:var(--muted)}
.rows .v{text-align:right;font-family:var(--mono);font-weight:500;font-variant-numeric:tabular-nums}
.check{margin-top:var(--s3);padding:var(--s2) var(--s3);background:var(--surface2);border-left:2px solid var(--green);
border-radius:6px;font-size:11.5px;color:var(--muted);line-height:1.55}.check b{color:var(--fg)}
.verdict{margin-top:var(--s2);font-size:12px;color:var(--fg);font-weight:600}
.verdict span{color:var(--muted);font-weight:400}
.why{margin-top:var(--s3);padding-top:var(--s3);border-top:1px solid var(--line);font-size:12px;color:var(--muted);line-height:1.6}
.news{margin:var(--s2) 0 0;padding:0;list-style:none;font-size:12px}
.news li{margin:5px 0;padding-left:var(--s3);position:relative}
.news li::before{content:"";position:absolute;left:0;top:7px;width:4px;height:4px;border-radius:50%;background:var(--faint)}
.news a{color:var(--green);text-decoration:none}.news a:hover{text-decoration:underline}
.panel{border:1px solid var(--line);border-radius:var(--r);background:var(--surface);overflow:hidden}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{padding:10px var(--s3);border-bottom:1px solid var(--line);text-align:right;white-space:nowrap;vertical-align:top}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover td{background:rgba(255,255,255,.02)}
th{color:var(--muted);font-weight:600;text-transform:uppercase;font-size:10.5px;letter-spacing:.08em}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
td:nth-child(2){white-space:normal}
td .v,td.n{font-family:var(--mono);font-variant-numeric:tabular-nums}
.panel a{color:var(--green);text-decoration:none}
pre{margin:0;padding:var(--s4);overflow-x:auto;font-family:var(--mono);font-size:12px;line-height:1.5;
color:#d6d6db;-webkit-overflow-scrolling:touch}
.note{border:1px solid var(--line);background:var(--surface);border-radius:var(--r);padding:var(--s5);font-size:14.5px}
.banner{border:1px solid var(--red);border-left:3px solid var(--red);background:rgba(234,57,67,.08);
border-radius:var(--r);padding:var(--s3) var(--s4);margin-bottom:var(--s4);font-size:13px;color:var(--fg);line-height:1.6}
footer{margin-top:var(--s6);padding-top:var(--s4);border-top:1px solid var(--line);
color:var(--faint);font-size:11.5px;line-height:1.7;text-align:center}
@media(max-width:620px){
.wrap{padding:0 var(--s3) var(--s7)}
table,tbody,tr,td{display:block;width:100%}
thead{display:none}
tbody tr{padding:var(--s3) var(--s4)}
tbody td{display:flex;justify-content:space-between;gap:var(--s3);padding:3px 0;border:0;white-space:normal;text-align:right}
tbody td::before{content:attr(data-label);color:var(--muted);font-weight:600;font-size:11px;
text-transform:uppercase;letter-spacing:.04em;text-align:left}
tbody td:nth-child(2){display:block;font-size:15px;border-bottom:1px solid var(--line);padding-bottom:var(--s2);margin-bottom:var(--s1)}
tbody td:nth-child(2)::before{display:none}
}
"""

_GUIDE = (
    '<details class="guide" open><summary>New here? How to read this</summary>'
    '<div class="guide-body">'
    'Each trade idea is one bet for <b>today only</b> (intraday). '
    '<b>BUY = the tool expects the price to go UP</b>; <b>SELL = expects it to go DOWN</b>.'
    '<ul>'
    '<li>The full company name is shown so you pick the right stock.</li>'
    '<li>Enter only inside the <b>Timing</b> window (a start and end time), then set the '
    '<b>Stop loss</b> and <b>Target</b> at once.</li>'
    '<li><b>Max loss</b> is the most you lose if it goes wrong — never risk money you cannot afford.</li>'
    '<li>If nothing is hit, close the position by <b>3:10 PM</b>.</li>'
    '<li>You are in <b>practice mode</b>: paper-trade first; real money only once the '
    '<b>Paper-trade record</b> below is clearly positive.</li>'
    '</ul></div></details>'
)

_RULES = (
    '<details class="guide"><summary>The rules that separate the 5% (from a pro trader)</summary>'
    '<div class="guide-body">Most people who trade lose money. A former JPMorgan FX trader says the winners '
    'differ by <b>discipline</b>, not prediction:'
    '<ul>'
    '<li><b>Learn to lose to win.</b> Decide your max loss before every trade; always use a stop.</li>'
    '<li><b>Never revenge-trade.</b> After a loss, step away — trading again within minutes to "win it back" '
    'fails ~90% of the time.</li>'
    '<li><b>Know when to stop.</b> Once you hit your target (or your loss limit) for the day, stop — do not '
    'give it back.</li>'
    '<li><b>Trade with the trend until it bends.</b> Do not fight the price with your opinion.</li>'
    '<li><b>Base hits, not home runs.</b> Aim for small, repeatable gains. Paper-trade and journal first.</li>'
    '</ul></div></details>'
)

_GLOSSARY = (
    '<details class="guide"><summary>Glossary — trading words in plain English</summary>'
    '<div class="guide-body"><dl>'
    "<dt>Today's open</dt><dd>The price when the market opened at 9:15 AM today.</dd>"
    '<dt>Gap</dt><dd>How far the open is from yesterday\'s close (up or down).</dd>'
    '<dt>Intraday / MIS</dt><dd>Buy and sell on the same day; nothing is held overnight.</dd>'
    '<dt>Trigger</dt><dd>The price at which your order becomes active.</dd>'
    '<dt>Stop loss</dt><dd>An automatic exit that caps your loss if price goes the wrong way.</dd>'
    '<dt>Target</dt><dd>The price where you book your profit.</dd>'
    '<dt>Short / SELL</dt><dd>Betting the price falls: you sell first and buy back later, lower.</dd>'
    '<dt>Reward : risk</dt><dd>How much you can make versus how much you can lose.</dd>'
    '<dt>Break-even win%</dt><dd>How often you must be right just to not lose money, after costs.</dd>'
    '<dt>Odds / replays</dt><dd>The rest of the day is replayed thousands of times using this stock\'s own '
    'recent 5-minute moves, to estimate how often the target comes before the stop. A reality check from the '
    'past, never a promise.</dd>'
    '<dt>Average R</dt><dd>Average result in units of risk: +1 R means you made what you risked, &minus;1 R '
    'means you lost it. Near zero means roughly a coin flip.</dd>'
    '</dl></div></details>'
)


def _e(x):
    return html.escape(str(x))


def _signed(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return _e(x)
    return f'<span class="{"pos" if v >= 0 else "neg"}">{v:+.1f}%</span>'


def _headlines(heads):
    out = []
    for item in heads or []:
        title, link = item[0], (item[1] if len(item) > 1 else "")
        out.append(f'<li><a href="{_e(link)}" target="_blank" rel="noopener">{_e(title)}</a></li>'
                   if link else f"<li>{_e(title)}</li>")
    return f'<ul class="news">{"".join(out)}</ul>' if out else ""


def _block(label, rows):
    if not rows:
        return ""
    r = "".join(f'<span class="k">{_e(k)}</span><span class="v">{v}</span>' for k, v in rows)
    return f'<div class="block"><div class="blabel">{label}</div><div class="rows">{r}</div></div>'


def _trade_card(entry, timing):
    t, score = entry["t"], entry.get("score")
    name = entry.get("name", t["symbol"])
    side, buy = t["side"], t["side"] == "BUY"
    order_from, entry_until, square_off = timing
    dir_chip = (f'<span class="dir up">{UP} UP</span>' if buy else f'<span class="dir down">{DOWN} DOWN</span>')
    stop_mv = (t["stop"] / t["entry"] - 1) * 100
    tgt_mv = (t["target"] / t["entry"] - 1) * 100
    rr = t["profit"] / t["loss"] if t.get("loss") else 0
    lead = (f'{"Buy" if buy else "Sell (short)"} if the price {"rises" if buy else "falls"} to '
            f'{RUPEE}{t["entry"]:,.2f}. Book profit at {RUPEE}{t["target"]:,.2f}, or cut the loss at '
            f'{RUPEE}{t["stop"]:,.2f}.')
    today_rows = []
    if t.get("day_open"):
        today_rows.append(("Today's open", f"{RUPEE}{t['day_open']:,.2f}"))
    if t.get("prev_close"):
        today_rows.append(("Prev close", f"{RUPEE}{t['prev_close']:,.2f}"))
    if t.get("gap_pct") is not None:
        today_rows.append(("Gap from close", _signed(t["gap_pct"])))
    timing_rows = [("Enter between", f"{order_from} &ndash; {entry_until}"),
                   ("Hold", "Same day (intraday)"), ("Exit by (end)", square_off)]
    price_rows = [(("Buy" if buy else "Sell") + " trigger", f"{RUPEE}{t['entry']:,.2f}")]
    if entry.get("limit"):
        price_rows.append(("Order limit", f"{RUPEE}{entry['limit']:,.2f}"))
    price_rows += [("Stop loss", f'<span class="neg">{RUPEE}{t["stop"]:,.2f} ({stop_mv:+.1f}%)</span>'),
                   ("Target", f'<span class="pos">{RUPEE}{t["target"]:,.2f} ({tgt_mv:+.1f}%)</span>')]
    money_rows = [("Quantity", f"{t['qty']} shares"), ("Amount", f"{RUPEE}{t['amount']:,.0f}"),
                  ("Max gain", f'<span class="pos">+{RUPEE}{t["profit"]:,.0f}</span>'),
                  ("Max loss", f'<span class="neg">&minus;{RUPEE}{t["loss"]:,.0f}</span>')]
    check = (f'<div class="check">After you enter: immediately set the <b>Stop loss</b> and <b>Target</b>, '
             f'then <b>exit by {square_off}</b> if neither is hit.</div>')
    odds = entry.get("odds")
    odds_html = ""
    if odds:
        h = odds["hist"]
        odds_html = _block(f"Odds &middot; {odds['replays']:,} replays", [
            ("Target first", f'<span class="pos">{odds["target"]:.0f}%</span>'),
            ("Stop first", f'<span class="neg">{odds["stop"]:.0f}%</span>'),
            ("Neither by close", f'{odds["neither"]:.0f}%'),
            ("Average R", f'{odds["avg_r"]:+.2f}')])
        odds_html += (f'<div class="verdict">{_e(odds["verdict"])}'
                      f'<span> &middot; real history: {h["target"]}/{h["n"]} hit target, '
                      f'{h["stop"]}/{h["n"]} hit stop over the last {odds["sessions"]} days</span></div>')
    why = (f"Risk {RUPEE}{t['loss']:,.0f} to make {RUPEE}{t['profit']:,.0f} &middot; reward:risk {rr:.1f}:1 "
           f"&middot; break-even win {t['breakeven']:.0%} &middot; vs Nifty 20d {t['rel_pct']:+.1f}% "
           f"&middot; vol {t['vol_ratio']:.1f}x &middot; range {t['atr_pct']:.1f}%")
    if t.get("open_volume"):
        why += f" &middot; open vol {t['open_volume']:.1f}x"
    why += f" &middot; news {score}"
    short = ('' if buy else '<div class="shortnote">Short = you sell first <b>without owning it</b> (intraday '
             'only), then buy it back before 3:10 PM. You profit if the price falls.</div>')
    return (f'<div class="card {side}">'
            f'<div class="chead"><span class="side {side}">{side}</span>'
            f'<span class="sym">{_e(name)}</span><span class="tkr">{_e(t["symbol"])}</span>{dir_chip}</div>'
            f'<div class="tag">intraday &middot; MIS &middot; equity</div>'
            f'<p class="lead">{lead}</p>{short}'
            f'{_block("Today", today_rows)}{_block("Timing", timing_rows)}'
            f'{_block("Prices", price_rows)}{_block("Money", money_rows)}{odds_html}{check}'
            f'<div class="why">{why}</div>{_headlines(entry.get("heads"))}</div>')


def _watch_table(watchlist):
    body = []
    for w in watchlist:
        s, f, news, heads = w["s"], w["f"], w.get("score"), w.get("heads") or []
        name = w.get("name", s)
        hh = ""
        if heads:
            title, link = heads[0][0], (heads[0][1] if len(heads[0]) > 1 else "")
            hh = (f'<br><a href="{_e(link)}" target="_blank" rel="noopener" style="font-size:12px">{_e(title)}</a>'
                  if link else f'<br><span class="muted" style="font-size:12px">{_e(title)}</span>')
        dirlabel = (f'<span class="dir up">{UP} UP</span>' if f["side"] == "BUY"
                    else f'<span class="dir down">{DOWN} DOWN</span>')
        body.append(
            f'<tr><td data-label="Bet"><span class="side {f["side"]}" style="font-size:10px">{f["side"]}</span> {dirlabel}</td>'
            f'<td data-label="Stock"><b>{_e(name)}</b> <span class="tkr">{_e(s)}</span>{hh}</td>'
            f'<td data-label="Prev close" class="n">{RUPEE}{f["prev_close"]:,.1f}</td>'
            f'<td data-label="vs Nifty 20d" class="n">{_signed(f["rel_pct"])}</td>'
            f'<td data-label="Volume" class="n">{f["vol_ratio"]:.1f}x</td>'
            f'<td data-label="News" class="n">{_e(news)}</td></tr>')
    return ('<div class="panel"><table><thead><tr><th>Bet</th><th>Stock</th><th>Prev close</th>'
            '<th>vs Nifty 20d</th><th>Volume</th><th>News</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def _summary(trades):
    up = sum(1 for e in trades if e["t"]["side"] == "BUY")
    down = len(trades) - up
    bits = []
    if up:
        bits.append(f'<span class="pos">{up} UP</span>')
    if down:
        bits.append(f'<span class="neg">{down} DOWN</span>')
    return (f'<p class="summary"><b>{len(trades)} idea{"s" if len(trades) != 1 else ""} today</b>'
            f'{" &mdash; " + ", ".join(bits) if bits else ""}. Each is intraday &mdash; closed by 3:10 PM.</p>')


def render(payload):
    mode, title = payload.get("mode", "update"), payload.get("title", "Trade mailer")
    generated = payload.get("generated", "")
    timing = (payload.get("order_from", "9:35 AM"), payload.get("entry_until", "11:00 AM"),
              payload.get("square_off", "3:10 PM"))
    parts = []
    if payload.get("banner"):
        parts.append(f'<div class="banner">{_e(payload["banner"])}</div>')
    parts.append(_GUIDE)
    if payload.get("note"):
        parts.append(f'<div class="note">{_e(payload["note"])}</div>')
    trades = payload.get("trades") or []
    if trades:
        parts.append("<h2>Trade ideas</h2>")
        parts.append(_summary(trades))
        parts.append(f'<div class="cards">{"".join(_trade_card(t, timing) for t in trades)}</div>')
    elif mode == "morning" and not payload.get("note"):
        parts.append('<div class="note">No stock passed the rules today. Not trading is the plan.</div>')
    if payload.get("watchlist"):
        if mode == "morning":
            parts.append("<h2>Also watching today</h2>")
            parts.append('<p class="caption">Other trending stocks to keep an eye on today. '
                         f'{UP} UP = leaning up, {DOWN} DOWN = leaning down. These did NOT pass every trade '
                         'filter, so watch and learn &mdash; they are not trade-grade ideas.</p>')
        else:
            parts.append("<h2>Watchlist &mdash; next session</h2>")
            parts.append('<p class="caption">Shortlist for tomorrow (not trades yet). '
                         f'{UP} UP = expected to rise, {DOWN} DOWN = expected to fall. Full ideas with entry, stop '
                         'and target arrive in the 9:30 AM mail.</p>')
        parts.append(_watch_table(payload["watchlist"]))
    if payload.get("paper_record"):
        parts.append("<h2>Paper-trade record</h2>")
        parts.append('<p class="caption">How the mailed ideas would have done if you took every one '
                     '(scored on 5-minute candles). Practice first — no real money yet.</p>')
        parts.append('<div class="panel"><pre>' + _e(payload["paper_record"]) + "</pre></div>")
    if payload.get("backtest"):
        parts.append("<h2>Backtest (after charges)</h2>")
        parts.append('<p class="caption">How the rules would have done over the last ~60 days after costs. '
                     'Trust a row only if BOTH halves are positive.</p>')
        parts.append('<div class="panel"><pre>' + _e(payload["backtest"]) + "</pre></div>")
    if payload.get("data_check"):
        parts.append('<p class="muted" style="font-size:12.5px;margin:16px 2px">' + _e(payload["data_check"]) + "</p>")
    body = payload.get("body")
    if body and not trades and not payload.get("watchlist"):
        parts.append('<div class="panel"><pre>' + _e(body) + "</pre></div>")
    parts.append(_RULES)
    parts.append(_GLOSSARY)
    footer = ("Does not place orders &mdash; you decide and place them yourself. "
              "Rule-based ideas, not guarantees. Paper-trade first. Close anything open by 3:10 PM.")
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<meta http-equiv="refresh" content="900"><title>{_e(title)}</title>'
            f'<style>{_CSS}</style></head><body><div class="wrap">'
            f'<header><span class="brand"><span class="dot"></span><h1>{_e(title)}</h1></span>'
            f'<span class="chip">{_e(mode)}</span><span class="when">{_e(generated)}</span></header>'
            f'{"".join(parts)}<footer>{footer}</footer></div></body></html>')


def write(payload, directory=SITE_DIR):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "index.html"
    path.write_text(render(payload), encoding="utf-8")
    return path


# ---------------------------------------------------------------- HTML email
# Email clients ignore <style>/backdrop-filter, so everything here is inline and
# table-based. Same palette, "Rs" instead of the rupee glyph for client safety.

_BG, _PANEL, _BORDER = "#0a0a0a", "#141417", "#26262b"
_FG, _MUTED, _WHITE = "#eaeaea", "#8b8b92", "#ffffff"


def _em_wrap(inner):
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="background:{_BG};margin:0;padding:0"><tr><td align="center" style="padding:22px 12px">'
            f'<table role="presentation" width="620" cellpadding="0" cellspacing="0" '
            f'style="width:620px;max-width:100%;font-family:Segoe UI,Roboto,Helvetica,Arial,sans-serif">'
            f'{inner}</table></td></tr></table>')


def _em_panel(inner, accent=None):
    edge = f"border-left:3px solid {accent};" if accent else ""
    return (f'<tr><td style="padding:0 0 14px"><table role="presentation" width="100%" cellpadding="0" '
            f'cellspacing="0" style="background:{_PANEL};border:1px solid {_BORDER};{edge}border-radius:12px">'
            f'<tr><td style="padding:16px 18px">{inner}</td></tr></table></td></tr>')


def _em_kv(rows):
    out = []
    for k, v, color in rows:
        c = f"color:{color};" if color else f"color:{_FG};"
        out.append(f'<tr><td style="padding:4px 0;color:{_MUTED};font-size:13px">{k}</td>'
                   f'<td align="right" style="padding:4px 0;{c}font-size:14px;font-weight:600">{v}</td></tr>')
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{"".join(out)}</table>'


def _em_sub(label, kv):
    return (f'<div style="color:{_MUTED};font-size:10px;text-transform:uppercase;letter-spacing:.12em;'
            f'margin:13px 0 6px">{label}</div>{kv}')


def _em_trade(entry, timing):
    t, score = entry["t"], entry.get("score")
    name = entry.get("name", t["symbol"])
    side, buy = t["side"], t["side"] == "BUY"
    order_from, entry_until, square_off = timing
    accent = GREEN if buy else RED
    dir_txt = (f'<span style="color:{GREEN};font-size:12px;font-weight:700">{UP} UP</span>' if buy
               else f'<span style="color:{RED};font-size:12px;font-weight:700">{DOWN} DOWN</span>')
    stop_mv = (t["stop"] / t["entry"] - 1) * 100
    tgt_mv = (t["target"] / t["entry"] - 1) * 100
    rr = t["profit"] / t["loss"] if t.get("loss") else 0
    head = (f'<span style="background:{accent};color:#000;font-size:11px;font-weight:800;'
            f'padding:3px 9px;border-radius:5px;letter-spacing:.5px">{side}</span> '
            f'<span style="color:{_WHITE};font-size:16px;font-weight:600">{_e(name)}</span> '
            f'<span style="color:{_MUTED};font-size:12px">{_e(t["symbol"])}</span> {dir_txt}')
    lead = (f'<div style="color:#d2d2d8;font-size:13px;line-height:1.5;margin:11px 0 2px">'
            f'{"Buy" if buy else "Sell (short)"} if the price {"rises" if buy else "falls"} to '
            f'Rs {t["entry"]:,.2f}. Book profit at Rs {t["target"]:,.2f}, or cut the loss at Rs {t["stop"]:,.2f}.</div>')
    short = ('' if buy else f'<div style="color:{_MUTED};font-size:11.5px;line-height:1.5;margin:4px 0 0;'
             f'border-left:2px solid {_BORDER};padding-left:8px">Short = you sell first <b style="color:{_FG}">'
             f'without owning it</b> (intraday only), then buy it back before 3:10 PM. You profit if it falls.</div>')
    today = []
    if t.get("day_open"):
        today.append(("Today's open", f"Rs {t['day_open']:,.2f}", None))
    if t.get("prev_close"):
        today.append(("Prev close", f"Rs {t['prev_close']:,.2f}", None))
    if t.get("gap_pct") is not None:
        today.append(("Gap from close", f"{t['gap_pct']:+.1f}%", GREEN if t["gap_pct"] >= 0 else RED))
    timing_kv = _em_kv([("Enter between", f"{order_from} &ndash; {entry_until}", None),
                        ("Hold", "Same day (intraday)", None), ("Exit by (end)", square_off, None)])
    prices = [((("Buy" if buy else "Sell") + " trigger"), f"Rs {t['entry']:,.2f}", None)]
    if entry.get("limit"):
        prices.append(("Order limit", f"Rs {entry['limit']:,.2f}", None))
    prices += [("Stop loss", f"Rs {t['stop']:,.2f} ({stop_mv:+.1f}%)", RED),
               ("Target", f"Rs {t['target']:,.2f} ({tgt_mv:+.1f}%)", GREEN)]
    money_kv = _em_kv([("Quantity", f"{t['qty']} shares", None), ("Amount", f"Rs {t['amount']:,.0f}", None),
                       ("Max gain", f"+Rs {t['profit']:,.0f}", GREEN), ("Max loss", f"&minus;Rs {t['loss']:,.0f}", RED)])
    check = (f'<div style="margin-top:12px;padding:9px 11px;background:#0f0f12;border-left:2px solid {GREEN};'
             f'border-radius:6px;color:{_MUTED};font-size:11.5px;line-height:1.5">After you enter: set the '
             f'<b style="color:{_FG}">Stop loss</b> and <b style="color:{_FG}">Target</b> at once, then '
             f'<b style="color:{_FG}">exit by {square_off}</b>.</div>')
    today_block = _em_sub("Today", _em_kv(today)) if today else ""
    odds, odds_block = entry.get("odds"), ""
    if odds:
        h = odds["hist"]
        odds_block = _em_sub(f"Odds &middot; {odds['replays']:,} replays", _em_kv([
            ("Target first", f"{odds['target']:.0f}%", GREEN), ("Stop first", f"{odds['stop']:.0f}%", RED),
            ("Neither by close", f"{odds['neither']:.0f}%", None), ("Average R", f"{odds['avg_r']:+.2f}", None)]))
        odds_block += (f'<div style="margin-top:6px;font-size:12px;color:{_FG};font-weight:600">{_e(odds["verdict"])}'
                       f'<span style="color:{_MUTED};font-weight:400"> &middot; history {h["target"]}/{h["n"]} target, '
                       f'{h["stop"]}/{h["n"]} stop over {odds["sessions"]} days</span></div>')
    why = (f"Risk Rs {t['loss']:,.0f} to make Rs {t['profit']:,.0f} &middot; reward:risk {rr:.1f}:1 &middot; "
           f"break-even win {t['breakeven']:.0%} &middot; vs Nifty {t['rel_pct']:+.1f}% &middot; vol {t['vol_ratio']:.1f}x")
    news = ""
    for it in entry.get("heads") or []:
        title, link = it[0], (it[1] if len(it) > 1 else "")
        news += (f'<div style="margin-top:6px;font-size:12px">&bull; '
                 + (f'<a href="{_e(link)}" style="color:{GREEN};text-decoration:none">{_e(title)}</a>'
                    if link else f'<span style="color:{_MUTED}">{_e(title)}</span>') + "</div>")
    inner = (f'<div style="margin-bottom:2px">{head}</div>{lead}{short}{today_block}'
             f'{_em_sub("Timing", timing_kv)}{_em_sub("Prices", _em_kv(prices))}{_em_sub("Money", money_kv)}'
             f'{odds_block}{check}'
             f'<div style="border-top:1px solid {_BORDER};margin-top:13px;padding-top:10px;'
             f'color:{_MUTED};font-size:12px;line-height:1.6">{why}{news}</div>')
    return _em_panel(inner, accent)


def _em_watch(watchlist):
    head = (f'<tr style="color:{_MUTED};font-size:11px;text-transform:uppercase;letter-spacing:.5px">'
            f'<td style="padding:6px 8px">Bet</td><td style="padding:6px 8px">Stock</td>'
            f'<td align="right" style="padding:6px 8px">Close</td>'
            f'<td align="right" style="padding:6px 8px">vs Nifty</td>'
            f'<td align="right" style="padding:6px 8px">Vol</td></tr>')
    rows = []
    for w in watchlist:
        s, f, name = w["s"], w["f"], w.get("name", w["s"])
        col = GREEN if f["rel_pct"] >= 0 else RED
        sc = GREEN if f["side"] == "BUY" else RED
        arrow = UP if f["side"] == "BUY" else DOWN
        rows.append(
            f'<tr style="border-top:1px solid {_BORDER}">'
            f'<td style="padding:9px 8px"><span style="background:{sc};color:#000;font-size:10px;'
            f'font-weight:800;padding:2px 7px;border-radius:4px">{f["side"]}</span> '
            f'<span style="color:{sc};font-size:11px">{arrow}</span></td>'
            f'<td style="padding:9px 8px;color:{_WHITE};font-weight:600">{_e(name)}<br>'
            f'<span style="color:{_MUTED};font-size:11px;font-weight:400">{_e(s)}</span></td>'
            f'<td align="right" style="padding:9px 8px;color:{_FG}">{f["prev_close"]:,.1f}</td>'
            f'<td align="right" style="padding:9px 8px;color:{col}">{f["rel_pct"]:+.1f}%</td>'
            f'<td align="right" style="padding:9px 8px;color:{_FG}">{f["vol_ratio"]:.1f}x</td></tr>')
    table = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
             f'style="font-size:13px">{head}{"".join(rows)}</table>')
    return _em_panel(table)


def _em_pre(title, text):
    head = (f'<div style="color:{_MUTED};font-size:11px;text-transform:uppercase;letter-spacing:1px;'
            f'margin-bottom:10px">{_e(title)}</div>') if title else ""
    pre = (f'<pre style="margin:0;white-space:pre;overflow:auto;color:#d8d8dc;font-size:12px;'
           f'line-height:1.5;font-family:Consolas,Menlo,monospace">{_e(text)}</pre>')
    return _em_panel(head + pre)


def _em_heading(text):
    return (f'<tr><td style="padding:14px 2px 10px;color:{_MUTED};font-size:11px;'
            f'font-weight:700;text-transform:uppercase;letter-spacing:1.4px">{_e(text)}</td></tr>')


def _em_caption(text):
    return (f'<tr><td style="padding:0 2px 10px;color:{_MUTED};font-size:12px;line-height:1.5">{text}</td></tr>')


def _em_button(url):
    return (f'<tr><td style="padding:4px 0 18px"><a href="{_e(url)}" '
            f'style="display:inline-block;background:{GREEN};color:#000;font-weight:700;font-size:14px;'
            f'text-decoration:none;padding:12px 22px;border-radius:10px">View live dashboard &rarr;</a>'
            f'<div style="color:{_MUTED};font-size:11px;margin-top:7px">Updated after each weekday run</div></td></tr>')


def render_email(payload, body="", url=""):
    mode, title = payload.get("mode", "update"), payload.get("title", "Trade mailer")
    generated = payload.get("generated", "")
    timing = (payload.get("order_from", "9:35 AM"), payload.get("entry_until", "11:00 AM"),
              payload.get("square_off", "3:10 PM"))
    mbg = GREEN if mode == "morning" else (RED if mode == "evening" else _WHITE)
    header = (f'<tr><td style="padding:2px 2px 18px">'
              f'<table role="presentation" width="100%"><tr>'
              f'<td style="font-size:18px;font-weight:650;color:{_WHITE}">'
              f'<span style="background:{mbg};color:#000;font-size:10px;font-weight:800;padding:3px 9px;'
              f'border-radius:20px;letter-spacing:1px;text-transform:uppercase">{_e(mode)}</span>&nbsp;&nbsp;'
              f'{_e(title)}</td>'
              f'<td align="right" style="color:{_MUTED};font-size:12px;white-space:nowrap">{_e(generated)}</td>'
              f'</tr></table>'
              f'<div style="height:1px;background:{_BORDER};margin-top:14px"></div></td></tr>')
    s = []
    if payload.get("banner"):
        s.append(_em_panel(f'<div style="color:{_FG};font-size:13px;line-height:1.6;font-weight:600">'
                           f'{_e(payload["banner"])}</div>', RED))
    if payload.get("note"):
        s.append(_em_panel(f'<div style="color:{_FG};font-size:15px">{_e(payload["note"])}</div>'))
    if url:
        s.append(_em_button(url))
    trades = payload.get("trades") or []
    if trades:
        up = sum(1 for e in trades if e["t"]["side"] == "BUY")
        s.append(_em_heading("Trade ideas"))
        s.append(_em_caption(f'<b style="color:{_FG}">{len(trades)} today</b> &mdash; '
                             f'<span style="color:{GREEN}">{up} UP</span>, '
                             f'<span style="color:{RED}">{len(trades) - up} DOWN</span>. '
                             f'Enter in the Timing window, set stop loss + target at once, exit by {timing[2]}.'))
        s += [_em_trade(t, timing) for t in trades]
    elif mode == "morning" and not payload.get("note"):
        s.append(_em_panel(f'<div style="color:{_FG};font-size:15px">No stock passed the rules today. '
                           f'Not trading is the plan.</div>'))
    if payload.get("watchlist"):
        if mode == "morning":
            s.append(_em_heading("Also watching today"))
            s.append(_em_caption("Other trending stocks to watch today. They did not pass every trade filter, "
                                 "so watch and learn — not trade-grade ideas."))
        else:
            s.append(_em_heading("Watchlist — next session"))
            s.append(_em_caption("Shortlist for tomorrow (not trades yet). Full ideas with entry/stop/target "
                                 "come in the 9:30 AM mail."))
        s.append(_em_watch(payload["watchlist"]))
    if payload.get("paper_record"):
        s.append(_em_heading("Paper-trade record"))
        s.append(_em_pre(None, payload["paper_record"]))
    if payload.get("backtest"):
        s.append(_em_heading("Backtest (after charges)"))
        s.append(_em_pre(None, payload["backtest"]))
    if payload.get("data_check"):
        s.append(_em_panel(f'<div style="color:{_MUTED};font-size:12px">{_e(payload["data_check"])}</div>'))
    if not trades and not payload.get("watchlist") and not payload.get("note") and body:
        s.append(_em_pre(None, body))
    footer = (f'<tr><td style="padding:20px 4px 6px;color:{_MUTED};font-size:11px;line-height:1.7;'
              f'text-align:center">Does not place orders &mdash; you decide and place them yourself.<br>'
              f'Rule-based ideas, not guarantees. Paper-trade first. Close anything open by 3:10 PM.</td></tr>')
    return _em_wrap(header + "".join(s) + footer)

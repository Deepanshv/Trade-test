"""Builds a single self-contained index.html dashboard for the latest run.

No external libraries, no JS frameworks, no network: just string building, so it
works the same on GitHub Actions, as an email attachment, or opened locally.
The GitHub Pages workflow uploads the `site/` folder this writes to.
"""
import html
from datetime import time
from pathlib import Path

SITE_DIR = Path(__file__).with_name("site")

_CSS = """
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--fg:#e6edf3;--muted:#8b949e;
--buy:#2ea043;--sell:#f85149;--accent:#388bfd}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:16px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:900px;margin:0 auto;padding:18px}
header{display:flex;flex-wrap:wrap;align-items:center;gap:10px;
border-bottom:1px solid var(--line);padding-bottom:14px;margin-bottom:18px}
h1{font-size:20px;margin:0}
.badge{font-size:12px;font-weight:700;padding:3px 9px;border-radius:20px;
background:var(--accent);color:#fff;text-transform:uppercase;letter-spacing:.4px}
.muted{color:var(--muted);font-size:14px}
.when{margin-left:auto;color:var(--muted);font-size:13px}
h2{font-size:15px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);
margin:26px 0 12px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-left-width:4px;
border-radius:10px;padding:14px}
.card.BUY{border-left-color:var(--buy)}.card.SELL{border-left-color:var(--sell)}
.card h3{margin:0 0 10px;font-size:17px;display:flex;align-items:center;gap:8px}
.side{font-size:12px;font-weight:700;padding:2px 8px;border-radius:5px;color:#fff}
.side.BUY{background:var(--buy)}.side.SELL{background:var(--sell)}
.rows{display:grid;grid-template-columns:1fr 1fr;gap:6px 14px;font-size:14px}
.rows .k{color:var(--muted)}.rows .v{text-align:right;font-variant-numeric:tabular-nums}
.pos{color:var(--buy)}.neg{color:var(--sell)}
.why{margin-top:10px;padding-top:10px;border-top:1px solid var(--line);
font-size:13px;color:var(--muted)}
.news{margin:8px 0 0;padding-left:16px;font-size:13px}.news a{color:var(--accent)}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;
white-space:nowrap}th{color:var(--muted);font-weight:600;text-align:right}
th:nth-child(-n+2),td:nth-child(-n+2){text-align:left}
pre{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:14px;overflow:auto;font-size:12.5px;line-height:1.45}
.note{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:18px;font-size:15px}
footer{margin-top:28px;padding-top:14px;border-top:1px solid var(--line);
color:var(--muted);font-size:12.5px}
a{color:var(--accent)}
"""


def _e(x):
    return html.escape(str(x))


def _signed(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return _e(x)
    cls = "pos" if v >= 0 else "neg"
    return f'<span class="{cls}">{v:+.1f}%</span>'


def _headlines(heads):
    out = []
    for item in heads or []:
        title = item[0]
        link = item[1] if len(item) > 1 else ""
        if link:
            out.append(f'<li><a href="{_e(link)}" target="_blank" rel="noopener">{_e(title)}</a></li>')
        else:
            out.append(f"<li>{_e(title)}</li>")
    return f'<ul class="news">{"".join(out)}</ul>' if out else ""


def _trade_card(entry, order_from):
    t, score = entry["t"], entry.get("score")
    side = t["side"]
    rows = [
        ("Entry trigger", f"Rs {t['entry']:,.2f}"),
        ("Stop loss", f"Rs {t['stop']:,.2f}"),
        ("Target", f"Rs {t['target']:,.2f}"),
        ("Quantity", f"{t['qty']}"),
        ("Amount", f"Rs {t['amount']:,.0f}"),
        ("If target", f'<span class="pos">+Rs {t["profit"]:,.0f}</span>'),
        ("If stop", f'<span class="neg">-Rs {t["loss"]:,.0f}</span>'),
        ("Break-even win%", f"{t['breakeven']:.0%}"),
    ]
    rowhtml = "".join(f'<span class="k">{_e(k)}</span><span class="v">{v}</span>' for k, v in rows)
    why = (f"Why: trend {side} &middot; vs Nifty 20d {t['rel_pct']:+.1f}% &middot; "
           f"vol {t['vol_ratio']:.1f}x &middot; range {t['atr_pct']:.1f}% &middot; news {score}")
    if t.get("open_volume"):
        why += f" &middot; open vol {t['open_volume']:.1f}x"
    ordernote = f'<div class="muted" style="font-size:13px;margin-top:6px">Order at {order_from} or later</div>' if order_from else ""
    return (f'<div class="card {side}"><h3><span class="side {side}">{side}</span>{_e(t["symbol"])}'
            f'<span class="muted" style="font-size:13px">intraday / MIS</span></h3>'
            f'<div class="rows">{rowhtml}</div>{ordernote}<div class="why">{why}</div>'
            f'{_headlines(entry.get("heads"))}</div>')


def _watch_rows(watchlist):
    body = []
    for w in watchlist:
        s, f = w["s"], w["f"]
        news = w.get("score")
        heads = w.get("heads") or []
        head_html = ""
        if heads:
            first = heads[0]
            link = first[1] if len(first) > 1 else ""
            head_html = (f'<br><a href="{_e(link)}" target="_blank" rel="noopener" '
                         f'style="font-size:12px">{_e(first[0])}</a>') if link else f'<br><span class="muted" style="font-size:12px">{_e(first[0])}</span>'
        body.append(
            f'<tr><td><span class="side {f["side"]}" style="font-size:11px">{f["side"]}</span></td>'
            f'<td><b>{_e(s)}</b>{head_html}</td>'
            f'<td>{f["prev_close"]:,.1f}</td><td>{_signed(f["rel_pct"])}</td>'
            f'<td>{f["vol_ratio"]:.1f}x</td><td>{_e(news)}</td></tr>')
    return ("<table><thead><tr><th>Side</th><th>Stock</th><th>Close</th>"
            "<th>vs Nifty 20d</th><th>Volume</th><th>News</th></tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table>")


def render(payload):
    mode = payload.get("mode", "update")
    title = payload.get("title", "Trade mailer")
    generated = payload.get("generated", "")
    order_from = payload.get("order_from")
    parts = []

    if payload.get("note"):
        parts.append(f'<div class="note">{_e(payload["note"])}</div>')

    trades = payload.get("trades") or []
    if trades:
        parts.append("<h2>Trade ideas</h2>")
        parts.append(f'<div class="cards">{"".join(_trade_card(t, order_from) for t in trades)}</div>')
    elif mode == "morning" and not payload.get("note"):
        parts.append('<div class="note">No stock passed the rules today. Not trading is the plan.</div>')

    if payload.get("watchlist"):
        parts.append("<h2>Watchlist &mdash; next session</h2>")
        parts.append(_watch_rows(payload["watchlist"]))

    if payload.get("paper_record"):
        parts.append("<h2>Paper-trade record</h2><pre>" + _e(payload["paper_record"]) + "</pre>")
    if payload.get("backtest"):
        parts.append("<h2>Backtest (after charges)</h2><pre>" + _e(payload["backtest"]) + "</pre>")
    if payload.get("data_check"):
        parts.append('<p class="muted">' + _e(payload["data_check"]) + "</p>")

    body = payload.get("body")
    if body and not trades and not payload.get("watchlist"):
        parts.append("<pre>" + _e(body) + "</pre>")

    footer = ("It does not place orders &mdash; you decide and place them yourself. "
              "Rule-based ideas, not guarantees. Paper-trade first. "
              "Close anything open by 15:10.")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="900">
<title>{_e(title)}</title><style>{_CSS}</style></head><body><div class="wrap">
<header><span class="badge">{_e(mode)}</span><h1>{_e(title)}</h1>
<span class="when">{_e(generated)}</span></header>
{''.join(parts)}
<footer>{footer}</footer></div></body></html>"""


def write(payload, directory=SITE_DIR):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "index.html"
    path.write_text(render(payload), encoding="utf-8")
    return path

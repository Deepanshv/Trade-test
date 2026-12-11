# Trade mailer (personal use)

- 9:30 pm (Sun-Thu): watchlist, news headlines, 60-day backtest.
- 9:31 am (Mon-Fri): up to 3 intraday ideas with entry, stop, target, quantity.
- Every run also rebuilds a **web dashboard** (GitHub Pages) and emails the link.

It does not place orders. You decide and place them yourself.

## Setup (about 20 minutes)
1. Edit `config.py`: set CAPITAL. Mail is sent to wherever you want to receive it (see step 5).
2. Create a **public** GitHub repository (public is needed for the free dashboard) and
   upload everything in this folder. Check that `.github/workflows/mailer.yml` is there
   (it is a hidden folder; if the upload skips it, use "Add file > Create new file", type
   that path, paste the content). Nothing secret lives in the repo.
3. Settings > Pages > Build and deployment > Source: **GitHub Actions**. This turns the
   dashboard on. Your page will be `https://YOUR_NAME.github.io/YOUR_REPO/`.
4. Google account: turn on 2-Step Verification, then create an "App password".
5. Repository > Settings > Secrets and variables > Actions, add `GMAIL_USER` and
   `GMAIL_APP_PASSWORD` (the sending Gmail + its app password). Mail is delivered to
   `GMAIL_USER` by default, so send from the inbox you want to read it in. To deliver to
   a different address, also add a `MAIL_TO` secret.
6. Actions tab > trade-mailer > Run workflow > `backtest`. Read the log.
   Then run `evening` once to test the email and the dashboard link.

## Tuning the strategy (optional)
`config.py` controls the exit and stop. The backtest email compares them so you can see
the effect before changing anything live:
- `EXIT_MODE = "trail"` lets winners run (breakeven at +1R, then trail under the last
  5-minute candle) instead of a fixed target. In testing this roughly doubled expectancy.
- `STOP_ATR_MULT` / `MIN_STOP_PCT` widen the stop (tight stops get hit by noise).
- `MIN_NET_RR` rejects trades whose reward:risk *after costs* is too small.
Defaults keep the original fixed-target behaviour. Change them only after the backtest
AND your paper record agree.

On your own computer instead: `pip install -r requirements.txt`, then `python trader.py backtest`.

## Data filters
- Prices: stocks with old, missing, inconsistent or spiking data are removed, and listed in the mail.
- News: only publishers listed in `datacheck.py`; tip-style, off-topic and repeated headlines are dropped.
- These cannot detect a false story printed by a trusted publisher, or a wrong price that looks normal.

Stocks with quarterly results due around today are skipped when Yahoo knows the date;
otherwise the mail asks you to check. If data is delayed, the mail arrives later and
shows a later order time.

## Paper-trade record
Each morning's ideas are saved to `journal.csv` and scored by the next evening run.
The evening mail shows the running result. Results assume you took every idea exactly.

## If the morning mail is often late (optional)
A free scheduler such as cron-job.org can start the workflow on time instead:
1. GitHub > Settings > Developer settings > Fine-grained token, this repository only,
   permission **Actions: Read and write**.
2. In the scheduler, Mon-Fri 09:31 Asia/Kolkata, send a POST to
   `https://api.github.com/repos/YOUR_NAME/YOUR_REPO/actions/workflows/mailer.yml/dispatches`
   with headers `Authorization: Bearer YOUR_TOKEN`, `Accept: application/vnd.github+json`
   and body `{"ref":"main","inputs":{"mode":"morning"}}`.
3. Delete the `7 3 * * 1-5` cron line in `mailer.yml`, or you will get two mails.

## Rules used
Trend: price > 20 EMA > 50 EMA to buy (reverse to sell). Opening volume must be at least
1.2x normal (busiest first), Nifty must agree, one trade per sector. Entry on a break of the 9:15-9:30 range. Skips big gaps, wild
openings, clearly opposite news and red-flag headlines (raid, fraud, pledge etc). Target 1.5 x stop distance. Exit by 15:10.

## Before using real money
- Paper trade for at least 4-6 weeks and note every result.
- Stop if the backtest or your paper record is negative after costs.

## Limits
- Yahoo data is free and unofficial; it can be late, wrong or stop working.
  Compare the first few mails with your broker's chart.
- GitHub schedules can run late or be skipped. No mail by 10:10 = no trade.
- The news score only counts keywords. Read the headlines yourself.
- Short selling is intraday only. Charges in `strategy.py` follow Zerodha-style NSE rates;
  check them and the brokerage settings in `config.py` against your broker.
- Bracket orders are not offered by every broker (Zerodha stopped them). Know how you will
  place the stop and target before your first trade.
- Market holidays are not listed; you get a "no fresh data" mail.
- Private repositories have a monthly free-minutes quota; waiting counts toward it.

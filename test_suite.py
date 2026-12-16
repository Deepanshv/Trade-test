"""High-level test suite for trade-mailer.  Offline, deterministic, no network.

Run:  python test_suite.py          (prints a success rate at the end)
      python -m unittest test_suite  (plain unittest)

Covers strategy, data filters, the paper journal, news scoring, trader helpers,
the Monte-Carlo odds engine, and the dashboard / email renderers.
"""
import tempfile
import unittest
from datetime import datetime, time
from pathlib import Path

import numpy as np
import pandas as pd

import config
import datacheck
import journal
import strategy
import trader
import montecarlo
import dashboard

IST = "Asia/Kolkata"

# Fixed settings so results do not depend on an edited config.py.
BASE = dict(CAPITAL=50_000, RISK_PCT=0.5, MAX_TRADES=3, SLOTS=3, REWARD_RISK=1.5,
            SLIPPAGE_PCT=0.05, BROKERAGE_PCT=0.03, BROKERAGE_CAP=20, RANGE_MINUTES=15,
            MIN_STOP_PCT=0.4, MIN_PRICE=100, MIN_OPEN_VOLUME=1.2, NIFTY_FILTER=True,
            MIN_NIFTY_MOVE=0.0, MAX_GAP_PCT=2.0, STOP_ATR_MULT=0.5, EXIT_MODE="target",
            MIN_NET_RR=0.0, MONTE_CARLO=True, MC_REPLAYS=800, MC_SEED=19, MC_WINDOW=2)


def bars(rows, start="2026-12-10 09:15"):
    idx = pd.date_range(start, periods=len(rows), freq="5min", tz=IST)
    return pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"], index=idx)


def session(day, volume):
    b = bars([[1000, 1004, 998, 1002]] * 3, f"{day} 09:15")
    b["Volume"] = volume
    return b


PAST = [f"2026-12-0{d}" for d in (1, 2, 3, 4, 7)]


def market(today_volume):
    def hist(vol):
        return pd.concat([session(d, 100) for d in PAST] + [session("2026-12-10", vol)])
    return {"^NSEI": hist(100), "HDFCBANK": hist(200), "SBIN": hist(300), "INFY": hist(50)}


FEAT = dict(side="BUY", score=1, atr=20.0, prev_close=1000.0, rel_pct=1, vol_ratio=1)
OP = [[1000, 1004, 998, 1002]] * 3


def mc_bars(n=22):
    rng = np.random.default_rng(19)
    frames = []
    for d in range(1, n + 1):
        idx = pd.date_range(f"2026-11-{d:02d} 09:15", periods=72, freq="5min", tz=IST)
        px = 1000 * np.exp(np.cumsum(rng.normal(0, 0.002, len(idx))))
        hi = px * (1 + np.abs(rng.normal(0, 0.001, len(idx))))
        lo = px * (1 - np.abs(rng.normal(0, 0.001, len(idx))))
        frames.append(pd.DataFrame({"Open": px, "High": hi, "Low": lo, "Close": px, "Volume": 1000}, index=idx))
    return pd.concat(frames)


class Base(unittest.TestCase):
    def setUp(self):
        vars(config).update(BASE)


# ----------------------------------------------------------------- strategy
class TestCostsAndTicks(Base):
    def test_charges_in_range(self):
        self.assertTrue(15 < strategy.charges(16000, 16000) < 19)

    def test_net_result_profit_positive(self):
        self.assertGreater(strategy.net_result("BUY", 10, 1000, 1020), 0)

    def test_net_result_loss_negative(self):
        self.assertLess(strategy.net_result("BUY", 10, 1000, 980), 0)

    def test_to_tick_rounds(self):
        self.assertEqual(strategy.to_tick(1004.47), 1004.5)
        self.assertEqual(strategy.to_tick(950.03), 950.05)

    def test_after_open(self):
        self.assertEqual(strategy.after_open(20), time(9, 35))


class TestFeatures(Base):
    def _trend(self, step):
        days = pd.bdate_range(end="2026-12-09", periods=70)
        close = 100 + step * np.arange(70.0)
        df = pd.DataFrame(dict(Open=close, High=close + 1, Low=close - 1, Close=close, Volume=1000.0), index=days)
        idx = pd.Series(100.0, index=days)
        return strategy.daily_features(df, idx)

    def test_uptrend_is_buy(self):
        self.assertEqual(self._trend(1.0)["side"], "BUY")

    def test_downtrend_is_sell(self):
        self.assertEqual(self._trend(-1.0)["side"], "SELL")

    def test_flat_is_none(self):
        self.assertIsNone(self._trend(0.0))


class TestPlanTrade(Base):
    def test_buy_levels_ordered(self):
        t = strategy.plan_trade("X", FEAT, bars(OP))
        self.assertLess(t["stop"], t["entry"])
        self.assertLess(t["entry"], t["target"])

    def test_buy_risk_within_cap(self):
        t = strategy.plan_trade("X", FEAT, bars(OP))
        self.assertLessEqual(t["qty"] * (t["entry"] - t["stop"]), config.CAPITAL * config.RISK_PCT / 100 + 1)

    def test_amount_within_slot(self):
        t = strategy.plan_trade("X", FEAT, bars(OP))
        self.assertLessEqual(t["amount"], config.CAPITAL / config.SLOTS)

    def test_sell_levels_ordered(self):
        s = strategy.plan_trade("X", dict(FEAT, side="SELL"), bars(OP))
        self.assertLess(s["target"], s["entry"])
        self.assertLess(s["entry"], s["stop"])

    def test_big_gap_rejected(self):
        self.assertIsNone(strategy.plan_trade("X", dict(FEAT, prev_close=950.0), bars(OP)))

    def test_min_net_rr_filters(self):
        vars(config).update(MIN_NET_RR=5.0)   # unreachable after costs -> rejected
        self.assertIsNone(strategy.plan_trade("X", FEAT, bars(OP)))

    def test_carries_today_fields(self):
        t = strategy.plan_trade("X", FEAT, bars(OP))
        for k in ("day_open", "prev_close", "gap_pct"):
            self.assertIn(k, t)


class TestSimulate(Base):
    def setUp(self):
        super().setUp()
        self.t = strategy.plan_trade("X", FEAT, bars(OP))
        self.quiet = [1002, 1003, 1001, 1002]

    def test_target_win(self):
        hit = [1005, 1030, 1004, 1028]
        self.assertGreater(strategy.simulate(self.t, bars(OP + [self.quiet, [1003, 1006, 1002, 1005], hit])), 0)

    def test_stop_loss(self):
        bad = [1005, 1030, 980, 1000]
        self.assertLess(strategy.simulate(self.t, bars(OP + [self.quiet, [1003, 1006, 1002, 1005], bad])), 0)

    def test_no_entry_is_none(self):
        self.assertIsNone(strategy.simulate(self.t, bars(OP + [self.quiet] * 4)))

    def test_late_mail_is_none(self):
        data = bars(OP + [self.quiet, [1003, 1006, 1002, 1005], [1005, 1030, 1004, 1028]])
        self.assertIsNone(strategy.simulate(self.t, data, not_before=time(11, 5)))

    def test_trail_rides_further_than_fixed_target(self):
        rise = OP + [[1003, 1006, 1002, 1005]] + [[1005 + 6 * i, 1012 + 6 * i, 1004 + 6 * i, 1010 + 6 * i]
                                                  for i in range(12)]
        data = bars(rise)
        fixed = strategy.simulate(self.t, data)
        vars(config).update(EXIT_MODE="trail")
        trailed = strategy.simulate(self.t, data)
        self.assertIsNotNone(trailed)
        self.assertGreaterEqual(trailed, fixed)


class TestSelect(Base):
    def test_busiest_bank_only(self):
        ranked = [(s, dict(FEAT, index_close=1000.0)) for s in ("HDFCBANK", "SBIN", "INFY")]
        picked = [x[0]["symbol"] for x in strategy.select(ranked, market(300), datetime(2026, 12, 10).date())]
        self.assertEqual(picked, ["SBIN"])

    def test_nifty_down_blocks_buys(self):
        ranked = [(s, dict(FEAT, index_close=2000.0)) for s in ("HDFCBANK", "SBIN", "INFY")]
        self.assertEqual(strategy.select(ranked, market(300), datetime(2026, 12, 10).date()), [])

    def test_min_nifty_move_blocks(self):
        vars(config).update(MIN_NIFTY_MOVE=0.5)
        ranked = [(s, dict(FEAT, index_close=1000.0)) for s in ("HDFCBANK", "SBIN", "INFY")]
        self.assertEqual(strategy.select(ranked, market(300), datetime(2026, 12, 10).date()), [])


# ----------------------------------------------------------------- datacheck
class TestDatacheck(Base):
    def setUp(self):
        super().setUp()
        self.days = pd.bdate_range(end="2026-12-09", periods=70)
        self.good = pd.DataFrame(dict(Open=100.0, High=101.0, Low=99.0, Close=100.0, Volume=10), index=self.days)

    def test_clean_daily_ok(self):
        self.assertIsNone(datacheck.daily_problem(self.good, self.days[-1].date()))

    def test_out_of_date(self):
        self.assertEqual(datacheck.daily_problem(self.good, datetime(2026, 12, 10).date()), "out of date")

    def test_jump_detected(self):
        bad = self.good.copy()
        bad.iloc[-1, :4] = [150, 151, 149, 150]
        self.assertTrue(datacheck.daily_problem(bad, self.days[-1].date()).startswith("jump"))

    def test_opening_ok(self):
        self.assertIsNone(datacheck.opening_problem(session("2026-12-10", 100), 3))

    def test_opening_no_volume(self):
        self.assertEqual(datacheck.opening_problem(session("2026-12-10", 0), 3), "no volume")

    def test_trusted_news_filters(self):
        et = "https://economictimes.indiatimes.com"
        raw = [("Infosys wins large order - ET", et),
               ("Infosys multibagger alert - ET", et),
               ("Infosys to double soon - X", "https://tips.example.com"),
               ("Markets close higher - ET", et)]
        kept = [t for t, _ in datacheck.trusted_news(raw, "Infosys")]
        self.assertEqual(kept, ["Infosys wins large order - ET"])


# ----------------------------------------------------------------- journal
class TestJournal(Base):
    def setUp(self):
        super().setUp()
        journal.PATH = Path(tempfile.mkdtemp()) / "journal.csv"
        self.t = strategy.plan_trade("X", FEAT, bars(OP))

    def test_profit_factor(self):
        self.assertAlmostEqual(journal.profit_factor(pd.Series([10, -5, 10])), 4.0)

    def test_record_dedup(self):
        sent = datetime(2026, 12, 10, 9, 32)
        journal.record([self.t], sent)
        journal.record([self.t], sent)
        self.assertEqual(len(journal.load()), 1)

    def _log(self, results):
        import pandas as _pd
        rows = [{"date": "2026-12-10", "sent": "09:32", "symbol": "X", "side": "BUY", "entry": 1, "stop": 1,
                 "target": 1, "qty": 1, "result": r} for r in results]
        _pd.DataFrame(rows).to_csv(journal.PATH, index=False)

    def test_discipline_cooloff_after_losses(self):
        self._log([50, -10, -20, -15])            # 3 losses in a row at the end
        d = journal.discipline(3)
        self.assertEqual(d["status"], "cooloff")
        self.assertEqual(d["consec_losses"], 3)

    def test_discipline_ok_when_last_is_win(self):
        self._log([-10, -20, 30])                 # streak broken by a win
        self.assertEqual(journal.discipline(3)["status"], "ok")

    def test_discipline_no_trades(self):
        journal.PATH = Path(tempfile.mkdtemp()) / "none.csv"   # no file -> no scored trades
        self.assertEqual(journal.discipline(3)["status"], "ok")

    def test_score_and_summary(self):
        journal.record([self.t], datetime(2026, 12, 10, 9, 32))
        data = {"X": bars(OP + [[1002, 1003, 1001, 1002], [1003, 1006, 1002, 1005], [1005, 1030, 1004, 1028]])}
        journal.score(data, datetime(2026, 12, 10, 12, 0))
        self.assertTrue(journal.load().result.isna().all())          # day not over
        journal.score(data, datetime(2026, 12, 10, 21, 30))
        self.assertGreater(float(journal.load().result.iloc[0]), 0)
        self.assertIn("NOT ready", journal.summary())


# ----------------------------------------------------------------- news / trader helpers
class TestNews(Base):
    def test_narrows_losses_positive(self):
        self.assertGreater(trader.score_headlines(["Firm narrows losses"])[0], 0)

    def test_red_flag_raid(self):
        self.assertEqual(trader.score_headlines(["Tax raids at firm"])[1], "raid")

    def test_clean_headline_no_flag(self):
        self.assertIsNone(trader.score_headlines(["Firm wins order"])[1])

    def test_outage_red_flag(self):
        self.assertEqual(trader.score_headlines(["Kotak outage hits UPI, net banking and ATMs"])[1], "outage")

    def test_outage_scores_negative(self):
        self.assertLess(trader.score_headlines(["Bank outage disrupts services"])[0], 0)


class TestOddsFilter(Base):
    def test_toward_stop_true(self):
        self.assertTrue(montecarlo.toward_stop({"verdict": "Strongly toward the stop"}))
        self.assertTrue(montecarlo.toward_stop({"verdict": "Leans toward the stop"}))

    def test_toward_stop_false(self):
        self.assertFalse(montecarlo.toward_stop({"verdict": "Close to a coin flip"}))
        self.assertFalse(montecarlo.toward_stop({"verdict": "Strongly toward the target"}))
        self.assertFalse(montecarlo.toward_stop(None))      # no odds -> keep the idea


class TestTraderHelpers(Base):
    def test_order_time(self):
        self.assertEqual(trader.order_time(datetime(2026, 12, 10, 9, 31, 20)), time(9, 35))
        self.assertEqual(trader.order_time(datetime(2026, 12, 10, 9, 46, 40)), time(9, 50))

    def test_ampm(self):
        self.assertEqual(trader.ampm(time(9, 35)), "9:35 AM")
        self.assertEqual(trader.ampm(time(15, 10)), "3:10 PM")

    def test_data_report(self):
        self.assertIn("2 stock(s) removed", trader.data_report(["A (x)", "B (y)"]))

    def test_format_trades_empty(self):
        self.assertIn("No stock passed", trader.format_trades([]))

    def test_format_trades_has_levels(self):
        t = strategy.plan_trade("X", FEAT, bars(OP))
        out = trader.format_trades([(t, 1, [("news", "")])])
        self.assertIn("Stop loss", out)
        self.assertIn("Target", out)


# ----------------------------------------------------------------- montecarlo
class TestMonteCarlo(Base):
    def setUp(self):
        super().setUp()
        self.bars = mc_bars(22)
        self.trade = dict(side="BUY", entry=1000.0, stop=994.0, target=1009.0)

    def test_odds_sum_to_100(self):
        od = montecarlo.analyze(self.trade, self.bars, datetime(2026, 11, 23).date(), replays=800)
        self.assertIsNotNone(od)
        self.assertAlmostEqual(od["target"] + od["stop"] + od["neither"], 100.0, places=4)

    def test_history_present(self):
        od = montecarlo.analyze(self.trade, self.bars, datetime(2026, 11, 23).date(), replays=800)
        self.assertGreaterEqual(od["hist"]["n"], 15)
        self.assertIn("verdict", od)

    def test_reproducible(self):
        a = montecarlo.analyze(self.trade, self.bars, datetime(2026, 11, 23).date(), replays=800, seed=19)
        b = montecarlo.analyze(self.trade, self.bars, datetime(2026, 11, 23).date(), replays=800, seed=19)
        self.assertEqual(a["target"], b["target"])

    def test_too_little_history_is_none(self):
        self.assertIsNone(montecarlo.analyze(self.trade, self.bars.tail(200),
                                             datetime(2026, 11, 23).date(), replays=200))

    def test_slot(self):
        self.assertEqual(montecarlo._slot(time(9, 15)), 0)
        self.assertEqual(montecarlo._slot(time(9, 35)), 4)
        self.assertEqual(montecarlo._slot(time(15, 10)), 71)


# ----------------------------------------------------------------- dashboard / email
class TestDashboard(Base):
    def _payload(self):
        t = strategy.plan_trade("INFY", FEAT, bars(OP))
        od = montecarlo.analyze(t, mc_bars(22), datetime(2026, 11, 23).date(), replays=400)
        card = {"t": t, "score": 1, "name": "Infosys", "limit": t["entry"], "odds": od,
                "heads": [("Infosys wins order", "https://e.com")]}
        return {"mode": "morning", "title": "[Trade mailer] 1 idea", "order_from": "9:35 AM",
                "entry_until": "11:00 AM", "square_off": "3:10 PM", "trades": [card]}

    def test_render_is_html(self):
        html = dashboard.render(self._payload())
        self.assertTrue(html.startswith("<!doctype html>"))
        self.assertIn("Infosys", html)
        self.assertIn("Trade ideas", html)

    def test_render_shows_odds(self):
        self.assertIn("Odds", dashboard.render(self._payload()))

    def test_email_is_html(self):
        html = dashboard.render_email(self._payload(), "body", "https://x.github.io/")
        self.assertIn("Infosys", html)
        self.assertIn("View live dashboard", html)

    def test_render_no_trades_note(self):
        html = dashboard.render({"mode": "morning", "title": "t"})
        self.assertIn("No stock passed", html)


class TestRecords(Base):
    def setUp(self):
        super().setUp()
        import records
        self.records = records
        self.dir = Path(tempfile.mkdtemp())
        records.DIR, records.LOG = self.dir, self.dir / "log.csv"

    def _payload(self, note=None, ideas=True):
        if not ideas:
            return {"mode": "morning", "generated": "15 Dec 2026", "note": note}
        t = strategy.plan_trade("INFY", FEAT, bars(OP))
        card = {"t": t, "name": "Infosys", "score": 1,
                "odds": {"verdict": "Close to a coin flip", "target": 40.0, "stop": 35.0, "avg_r": 0.1}}
        return {"mode": "morning", "generated": "15 Dec 2026", "trades": [card], "data_check": "ok"}

    def test_saves_json_snapshot(self):
        import json
        self.records.save(self._payload(), datetime(2026, 12, 15, 9, 35))
        js = self.dir / "2026-12-15-morning.json"
        self.assertTrue(js.exists())
        snap = json.loads(js.read_text())
        self.assertEqual(snap["ideas"][0]["symbol"], "INFY")
        self.assertEqual(snap["ideas"][0]["verdict"], "Close to a coin flip")

    def test_writes_log_row(self):
        self.records.save(self._payload(), datetime(2026, 12, 15, 9, 35))
        self.assertTrue(self.records.LOG.exists())
        self.assertEqual(len(pd.read_csv(self.records.LOG)), 1)

    def test_records_no_trade_day(self):
        self.records.save(self._payload(note="No stock passed today", ideas=False), datetime(2026, 12, 16, 9, 35))
        row = pd.read_csv(self.records.LOG).iloc[0]
        self.assertEqual(int(row["ideas"]), 0)
        self.assertIn("No stock passed", str(row["note"]))

    def test_one_row_per_day_mode(self):
        self.records.save(self._payload(), datetime(2026, 12, 15, 9, 35))
        self.records.save(self._payload(), datetime(2026, 12, 15, 9, 40))   # re-run same day
        self.assertEqual(len(pd.read_csv(self.records.LOG)), 1)


if __name__ == "__main__":
    suite = unittest.TestLoader().loadTestsFromModule(__import__("__main__"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    bad = len(result.failures) + len(result.errors)
    passed = total - bad
    print("\n" + "=" * 60)
    print(f"  TOTAL {total}   PASSED {passed}   FAILED {bad}   "
          f"SUCCESS RATE {passed / total * 100:.1f}%")
    print("=" * 60)
    raise SystemExit(0 if bad == 0 else 1)

#!/usr/bin/env python3
"""Offline self-test for crash_bot.py — runs before every send (no network)."""
import datetime
import json

import crash_bot as cb

D0 = datetime.date(2026, 1, 1)


def series(prices, start=D0):
    """Weekday-dated synthetic closes."""
    out, d = [], start
    for p in prices:
        while d.weekday() >= 5:
            d += datetime.timedelta(days=1)
        out.append((d, float(p)))
        d += datetime.timedelta(days=1)
    return out


# [1] meter: zone opens at the first close <= -10% from the peak, stays open
# through a partial rebound, closes only on a new all-time high
s = series([90, 100, 95, 91, 90, 89.9, 95])
m = cb.meter(s)
assert m["peak"] == 100 and abs(m["dd"] + 0.05) < 1e-9
assert m["on"] and m["since"] == s[4][0], m          # opened at 90 (exactly -10%)
assert not m["trigger_today"] and abs(m["deepest"] + 0.101) < 1e-9
assert cb.meter(s[:5])["trigger_today"], "zone opening on the last bar = trigger day"
assert not cb.meter(s[:6])["trigger_today"], "the day after is not a trigger day"
assert not cb.meter(series([100, 95, 90.01]))["on"], "-9.99% is not the zone"
assert cb.meter(series([100, 90]))["on"], "exactly -10% opens the zone"
m2 = cb.meter(series([100, 85, 99, 100.5, 95]))
assert not m2["on"] and m2["peak"] == 100.5, "a new high closes the zone"
print("[1] meter: -10% opens, rebound stays open, new high closes ....... PASS")

# [2] pile: off-zone months accumulate, the opening day deploys the whole
# pile, months inside the zone invest on arrival
prices = [100] * 25 + [101] * 22 + [102] * 20 + [89] * 22 + [95] * 21
s = series(prices)
z = cb.zone_by_day(s)
open_day = next(d for d, on in z.items() if on)
assert dict(s)[open_day] == 89
p = cb.pile(s, D0, 100.0)
months = len({(d.year, d.month) for d, _ in s})
assert p["contributed"] == 100.0 * months
assert p["last_deploy"][0] == open_day and p["last_deploy"][1] > 0
assert abs(p["pile"] + p["invested"] - p["contributed"]) < 1e-9, "money conserved"
assert p["pile"] == 0.0, "after the zone opened, every month is invested"
# before the start date nothing counts
assert cb.pile(s, s[-1][0] + datetime.timedelta(days=1), 100.0)["contributed"] == 0
# a quiet market only ever adds to the pile
q = cb.pile(series([100 + i * 0.1 for i in range(120)]), D0, 50.0)
assert q["invested"] == 0 and q["pile"] == q["contributed"] > 0
print("[2] pile: accrues off-zone, deploys on open, conserves money ...... PASS")

# [3] buy day = first Mon–Fri of the month (Aug 2026: 1st is a Saturday)
assert cb.first_weekday_of_month(datetime.date(2026, 8, 3))
assert not cb.first_weekday_of_month(datetime.date(2026, 8, 4))
assert cb.first_weekday_of_month(datetime.date(2026, 12, 1))
print("[3] buy day: first weekday of the month ........................... PASS")

# [4] debt countdown
t = datetime.date(2026, 11, 26)
assert "set your balance" in cb.debt_line({}, t)
assert "ZERO" in cb.debt_line({"balance_sgd": 0}, t)
l = cb.debt_line({"balance_sgd": 5000, "target": "2026-12-31"}, t)
assert "S$5,000 left" in l and "35 days" in l and "/week" in l, l
print("[4] debt countdown: unset / zero / per-week pace .................. PASS")

# [5] render: buy-day sheet follows the zone per leg; trigger instruction
# repeats for a week; honesty line always present; HTML-safe
plan = {"monthly_usd": 1000, "start": "2026-01-01",
        "split": {"SPY": 0.5, "QQQ": 0.5}, "debt": {"balance_sgd": 0}}
on = {"date": t, "dd": -0.12, "peak": 1, "peak_date": D0, "on": True,
      "since": datetime.date(2026, 11, 26), "deepest": -0.12, "trigger_today": False}
off = dict(on, dd=-0.03, on=False, since=None)
pl = {"pile": 0.0, "invested": 0, "contributed": 0,
      "last_deploy": (datetime.date(2026, 11, 26), 6000.0)}
pq = {"pile": 3000.0, "invested": 0, "contributed": 0, "last_deploy": None}
legs = [("SPY", "S&P 500", "CSPX", on, pl), ("QQQ", "Nasdaq-100", "XNAS", off, pq)]
r = cb.render(datetime.date(2026, 12, 1), legs, plan)
assert "BUY US$500 CSPX" in r and "ADD US$500 to the Nasdaq-100 cash pile" in r, r
assert "BUY US$6,000 CSPX" in r, "trigger deploy still shown within a week"
assert "S&amp;P 500" in r and "S&P 500" not in r.replace("S&amp;P", ""), "escaped"
assert "👉 <b>DO TODAY</b>" in r and r.index("DO TODAY") < r.index("Index"), "actions first"
assert "not an edge" not in r and "every Monday" in r, "daily view is short"
assert "not an edge" in cb.render(datetime.date(2026, 12, 1), legs, plan, deep=True)
assert "Nothing to buy or sell today" in cb.render(datetime.date(2026, 12, 10), legs, plan)
r2 = cb.render(datetime.date(2026, 12, 2), legs, plan)
assert "BUY US$500" not in r2, "monthly sheet only on the buy day"
r3 = cb.render(datetime.date(2026, 12, 10), legs, plan)
assert "US$6,000" not in r3, "deploy reminder expires after a week"
r4 = cb.render(t, legs, dict(plan, start="2027-01-01"))
assert "your plan starts 2027-01-01" in r4 and "DO TODAY" not in r4, "nothing to buy before start"
assert "monthly amount" in cb.render(t, legs, dict(plan, monthly_usd=None)), "setup to-do"
assert cb._deep(datetime.date(2026, 11, 30), None), "Mondays are deep"
assert cb._deep(datetime.date(2026, 12, 2), {"checked": "2026-12-01"}), "morning after a check"
assert not cb._deep(datetime.date(2026, 12, 3), {"checked": "2026-12-01"})
print("[5] render: per-leg sheet, week-long deploy reminder, escaped .... PASS")

# [6] satellite thesis block: every thesis + break line printed, price is
# info only (no zone, no order), a failed fetch never drops the thesis,
# short histories say "since listing", HTML-escaped
sats = {"AAA": {"name": "A & Co", "thesis": ["moat <wide>", "growth"],
                "bear_case": ["capex burn", "dilution"],
                "breaks_if": ["margins fall"]},
        "BBB": {"name": "Bee", "thesis": ["x"]}}
blk = "\n".join(cb.satellite_block(sats, {"AAA": series([100, 120, 90]),
                                          "BBB": None}))
assert "WHY" in blk and "A &amp; Co" in blk and "sell if: margins fall" in blk
assert "2 reasons to own · 2 risks" in blk, "counts, not the full text (too wordy daily)"
assert "-25% from its peak since listing" in blk, blk
assert "Bee</b> (BBB) · price unavailable today" in blk
assert "BUY" not in blk and "zone" not in blk.lower(), "single stocks get no buy zone"
assert cb.satellite_block({}, {}) == []
full = cb.render(datetime.date(2026, 12, 2), legs, dict(plan, satellite=sats),
                 {"AAA": series([100, 120, 90])}, deep=True)
assert "WHY" in full and full.index("📌") < full.index("not an edge")
day = cb.render(datetime.date(2026, 12, 2), legs, dict(plan, satellite=sats),
                {"AAA": series([100, 120, 90])})
assert "📌" not in day and "<b>A &amp; Co</b> -25% since listing · not checked yet" in day
print("[6] satellite thesis: printed daily, info-only price, fail-soft ... PASS")

# [7] thesis check: the CODE computes bull/bear scores and the verdict from
# per-line judgments; --verify refuses rewritten/missing lines, bad
# statuses, no source; a met sell condition forces 🚨 SELL; stale says so
import thesis_check as tc
pl7 = {"satellite": {"AAA": {"thesis": ["t1", "t2"], "bear_case": ["r1", "r2"],
                             "breaks_if": ["b1"]}}}
def _row(line, **kw):
    return dict(line=line, evidence="e", source="https://x.test", **kw)
def _doc(t=("holding", "holding"), r=("not_happening", "partly"), trig=False):
    return {"checked": "2026-12-01", "stocks": {"AAA": {
        "thesis": [_row("t1", status=t[0]), _row("t2", status=t[1])],
        "bear": [_row("r1", status=r[0]), _row("r2", status=r[1])],
        "breaks": [_row("b1", triggered=trig)], "summary": "fine <ok>"}}}
ok7 = _doc()
assert tc.verify(ok7, pl7) == [], tc.verify(ok7, pl7)
s7 = tc.score(ok7["stocks"]["AAA"])
assert (s7["bull"], s7["bear"], s7["met"]) == (10, 2, []) and "🟢 HOLD" in s7["verdict"]
assert "WATCH" in tc.score(_doc(t=("holding", "weakening"))["stocks"]["AAA"])["verdict"]
assert "CONSIDER SELLING" in tc.score(_doc(t=("mixed", "weakening"))["stocks"]["AAA"])["verdict"], "bull 3"
assert "WATCH" in tc.score(_doc(r=("happening", "partly"))["stocks"]["AAA"])["verdict"], \
    "bear 8 vs bull 10: a strong thesis is not red (owner 2026-12-01)"
assert "risks outweigh" in tc.score(_doc(t=("holding", "mixed"), r=("happening", "happening"))["stocks"]["AAA"])["verdict"], \
    "bear 10 > bull 8 -> red"
assert "🚨 SELL" in tc.score(_doc(trig=True)["stocks"]["AAA"])["verdict"], \
    "a met sell condition overrides even a perfect bull score"
bad = _doc(); bad["stocks"]["AAA"]["thesis"][0]["line"] = "t1 (reworded)"
assert any("exactly" in p for p in tc.verify(bad, pl7)), "rewritten line refused"
bad = _doc(); bad["stocks"]["AAA"]["bear"] = bad["stocks"]["AAA"]["bear"][:1]
assert any("bear" in p for p in tc.verify(bad, pl7)), "every bear line judged"
bad = _doc(); bad["stocks"]["AAA"]["bear"][0]["status"] = "holding"
assert any("bear status" in p for p in tc.verify(bad, pl7))
bad = _doc(); bad["stocks"]["AAA"]["breaks"][0]["source"] = ""
assert any("source" in p for p in tc.verify(bad, pl7))
d7 = datetime.date(2026, 12, 2)
l7 = tc.line_for("AAA", ok7, d7)
assert "🟢 HOLD" in l7 and "bull 10/10 · bear 2/10" in l7 and "why: fine &lt;ok&gt;" in l7
assert "STALE" in tc.line_for("AAA", ok7, datetime.date(2027, 2, 1))
assert "sell condition met: b1" in tc.line_for("AAA", _doc(trig=True), d7)
assert tc.line_for("ZZZ", ok7, d7) is None and tc.line_for("AAA", None, d7) is None
blk7 = "\n".join(cb.satellite_block({"AAA": {"name": "A", "thesis": ["t1"]}},
                                    {}, scores=ok7, today=d7))
assert "🟢 HOLD" in blk7
# weekly sell-rule check: newer weekly rows replace the monthly `breaks`
w7 = {"checked": "2026-12-06", "stocks": {"AAA": [_row("b1", triggered=True)]}}
assert tc.verify_watch(w7, pl7) == [], tc.verify_watch(w7, pl7)
assert tc.sell_task(pl7) == {"AAA": {"name": "AAA", "breaks_if": ["b1"]}}
m7 = tc.merge_watch(ok7, w7)
assert "🚨 SELL" in tc.score(m7["stocks"]["AAA"])["verdict"], "weekly fire reaches the verdict"
assert ok7["stocks"]["AAA"]["breaks"][0]["triggered"] is False, "inputs not mutated"
assert "sell rule re-checked 06 Dec" in tc.line_for("AAA", m7, d7)
assert tc.merge_watch(ok7, dict(w7, checked="2026-11-01")) is ok7, "older weekly ignored"
assert tc.merge_watch(ok7, None) is ok7 and tc.merge_watch(None, w7) is None
assert tc.merge_watch(ok7, {"checked": "junk"}) is ok7
bad = {"checked": "2026-12-06", "stocks": {"AAA": [_row("b1 (reworded)", triggered=False)]}}
assert any("exactly" in p for p in tc.verify_watch(bad, pl7))
bad = {"checked": "2026-12-06", "stocks": {"AAA": [_row("b1", triggered="no")]}}
assert any("true/false" in p for p in tc.verify_watch(bad, pl7))
assert any("missing" in p for p in tc.verify_watch({"checked": "2026-12-06", "stocks": {}}, pl7))
stale = {"checked": "2026-12-06", "stocks": {"AAA": [_row("old rule", triggered=True)]}}
assert tc.merge_watch(ok7, stale)["stocks"]["AAA"]["breaks"][0]["line"] == "b1", \
    "a weekly check of OLD sell rules never overwrites the monthly rows"
e7 = tc.score({"thesis": [], "bear": [], "breaks": []})
assert "NO THESIS" in e7["verdict"] and e7["bull"] is None, "empty thesis is not a sell"
assert "NO THESIS" in tc.line_for("E", {"checked": "2026-12-01", "stocks": {"E": {"summary": "x"}}}, d7)
# conviction hold (owner 2026-12-01): a red month is a note, not "Decide"
red7 = _doc(t=("mixed", "weakening"))
hp = dict(plan, satellite={"AAA": {"name": "A", "thesis": ["t1", "t2"], "hold": "3-5y"}})
rh = cb.render(datetime.date(2026, 12, 10), legs, hp, scores=red7)
assert "conviction hold, nothing to do" in rh and "Decide" not in rh, rh
rn = cb.render(datetime.date(2026, 12, 10), legs, dict(hp, satellite={"AAA": {"name": "A", "thesis": ["t1", "t2"]}}), scores=red7)
assert "Decide: hold or sell A?" in rn
print("[7] thesis check: bull+bear scored in code, verdict rules, strict verify, weekly sell merge  PASS")

# [8] signals (reinstated 2026-11-30): Danny + 🐳 reads on the satellite
# names only — too-new names say so, a twin tape converts every price
# (zone AND the note's bands), a failure prints one line, never blocks
import random
from types import SimpleNamespace as NS
import signals as sg

def _sig(state="CAUTION", whale=True, last=100.0, zone=(97.0, 103.0),
         note="trend broken — pause adds · ⚠ topping-process breakdown below 120-130"):
    return NS(state=state, monthly_up=state != "CAUTION", candle="RED",
              weekly=NS(circle="WHITE" if state == "CAUTION" else "RED", score=0),
              chips=NS(last=last), add_zone=zone, note=note,
              whale=NS(whale=whale, absorption=True, divergence=False,
                       shelf_stable=whale))
c8 = {"name": "A & Co"}
l8 = "\n".join(sg.line("AAA", c8, {"sig": _sig(), "tape": "AAA", "n": 900, "fx": None}))
assert l8.startswith("⚪ <b>A &amp; Co</b> CAUTION · 100.00 · add zone 97.00–103.00"), l8
assert "🐳 absorb+shelf → 🐳 whale-dip (info: tested no better than any day)" in l8, "⚪ + 🐳 at the shelf"
assert "below 120-130" in l8 and "not warmed" not in l8
l8b = "\n".join(sg.line("AAA", c8, {"sig": _sig(last=110.0), "tape": "AAA",
                                    "n": 900, "fx": None}))
assert "🐳 absorb+shelf" in l8b and "WHALE-DIP" not in l8b, "above the shelf: no whale-dip"
l8c = "\n".join(sg.line("AAA", c8, {"sig": _sig(state="HOLD", whale=False),
                                    "tape": "AAA", "n": 900, "fx": None}))
assert l8c.startswith("🟢") and "🐳" not in l8c and "🎯 at support" in l8c
fx8 = "\n".join(sg.line("SKX", c8, {"sig": _sig(last=1000.0, zone=(970.0, 1030.0)),
                                    "tape": "000.KS", "n": 900, "fx": 0.1}))
assert "CAUTION · 100.00 · add zone ≈97.00–103.00" in fx8, fx8
assert "below ≈12.00–13.00" in fx8 and "120-130" not in fx8, "note bands converted"
assert "read on 000.KS" in fx8
yg = sg.line("ANT", c8, {"young": 6, "tape": "ANT"}, today=datetime.date(2026, 11, 30))
assert "too new" in yg[0] and "69 more" in yg[0] and "Mar 2027" in yg[0], yg
assert "unavailable" in sg.line("X", c8, RuntimeError("boom"))[0]
assert "unavailable" in sg.line("X", c8, None)[0]
assert "not warmed" in "\n".join(sg.line("AAA", c8, {"sig": _sig(), "tape": "AAA",
                                                     "n": 120, "fx": None}))
b8 = sg.block({"AAA": c8, "BBB": {"name": "B"}}, {"AAA": {"young": 3, "tape": "AAA"}})
assert "DANNY + WHALE SIGNALS" in b8[1] and "🕳⤴ vol-hole breakout (+0.6)" in b8[-1] and "none beat" in b8[-1]
assert any("B</b> — signal unavailable" in x for x in b8), "missing read = unavailable"
assert sg.block({}, {}) == []
# read(): real engine on synthetic bars (offline); a twin tape sets fx
rnd = random.Random(8)
def _bars(n, p0):
    out, p, d = [], p0, D0
    for _ in range(n):
        p *= 1 + rnd.gauss(0.0005, 0.02)
        out.append((d, p, p * 1.01, p * 0.99, p, 1e6 * (1 + rnd.random())))
        d += datetime.timedelta(days=1)
    return out
tapes = {"TAPE": _bars(400, 1000.0), "LIST": _bars(50, 10.0), "NEW": _bars(6, 50.0)}
fk = lambda sym, rng="5y": tapes[sym]
r8 = sg.read("LIST", {"yahoo": "LIST", "signal_tape": "TAPE"}, fk)
assert r8["tape"] == "TAPE" and abs(r8["fx"] - tapes["LIST"][-1][4] / tapes["TAPE"][-1][4]) < 1e-12
assert r8["sig"].state in sg.ICON
assert sg.read("NEW", {"yahoo": "NEW"}, fk) == {"young": 6, "tape": "NEW"}
def _boom(sym, rng="5y"):
    raise OSError("down")
assert isinstance(sg.read_all({"Z": {}}, _boom)["Z"], OSError), "read_all never raises"
# crash_bot wiring: the block sits under the thesis, fails soft
full8 = cb.render(datetime.date(2026, 12, 2), legs, plan, sig_lines=["", "📡 SIG"], deep=True)
assert "📡 SIG" in full8 and full8.index("📡 SIG") < full8.index("not an edge")
_orig = sg.read_all
sg.read_all = lambda sats, fetch=None, today=None: 1 / 0
try:
    top8, blk8, rd8 = cb.signal_lines({"A": {}})
    assert top8 == [] and rd8 is None and "signals unavailable today (ZeroDivisionError)" in blk8[1]
finally:
    sg.read_all = _orig
assert cb.signal_lines({}) == ([], [], None)
# 🚨 headline: event day + 2 sessions, then only in the block; sell rule flagged
_rd = lambda ago, fx=None: {"sig": _sig(state="HOLD", last=260.0), "fx": fx,
                            "brk": {"ago": ago, "date": D0, "level": 250.0}}
s8 = {"AAA": {"name": "A & Co"}, "BBB": {"name": "B"}}
EXP = {"groups": {g: {"n": 1234, "dip5": 72, "retest10": 64, "worst60_median": w,
                     "worst60_p10": p10, "ret5": {"median": 0.8, "up": 55},
                     "ret20": {"median": 2.2, "up": 57},
                     "ret60": {"median": m60, "up": 63}}
                 for g, w, p10, m60 in (("good", -9.9, -31.2, 8.7),
                                        ("dud", -15.7, -45.8, 0.9),
                                        ("index", -5.2, -17.7, 7.5))}}
a0 = sg.alerts(s8, {"AAA": _rd(0), "BBB": RuntimeError()}, exp=EXP)
j0 = "\n".join(a0)
assert a0[0] == ("🚨 <b>A &amp; Co ⤴ breakout+🐳</b> — Thu 01 Jan close above "
                 "250.00, now 260.00"), a0[0]
assert j0.count("🚨") == 1 and "B</b>" not in j0, "one block per firing name"
# clear actions: this month's planned buy if not in, never extra, never wait
assert "👉 <b>Buy this month's A &amp; Co amount in tonight's US session</b>" in j0
assert "No extra money" in j0 and len(a0) == 3, "three short lines"
# what to expect: dips are normal; good-stock and dud base rates at 3 months
assert "dips below your buy price within a week 72% of the time — don't sell" in j0
assert "3 months on: typically +9% (if it turns out a dud: +1%)" in j0
# a Friday close reported Saturday -> Monday night's session
sat = datetime.date(2026, 12, 5)
assert "Monday night's US session" in "\n".join(sg.alerts(
    s8, {"AAA": dict(_rd(0), brk={"ago": 0, "date": sat - datetime.timedelta(days=1),
                                  "level": 250.0})}, today=sat, exp=EXP))
# index names defer to the -10% rule; index base rates, no dud line
ji = "\n".join(sg.alerts({"QQQ": {"name": "Nasdaq-100", "index": True}},
                         {"QQQ": _rd(0)}, exp=EXP))
assert "your −10% rule decides Nasdaq-100 buys" in ji and "this month's" not in ji
assert "typically +8%" in ji and "dud" not in ji
# a fired thesis sell rule blocks the buy
js = "\n".join(sg.alerts(s8, {"AAA": _rd(0)}, sell={"AAA"}, exp=EXP))
assert "⛔ Don't buy — your sell rule for A &amp; Co fired" in js and "👉" not in js
# no expectations file -> actions still print, no 📈 line
jn = "\n".join(sg.alerts(s8, {"AAA": _rd(0)}))
assert "👉" in jn and "📈" not in jn
assert sg.load_expectations("/nonexistent.json") is None
# breakout ONLY (signal_backtest.py): a whale-dip never raises the alert
assert sg.alerts(s8, {"AAA": dict(_rd(9), wd={"ago": 0, "date": D0, "zone": None})}) == []
assert "whale_dips" not in dir(sg), "whale-dip alert path removed"
# fires ONLY in the first message after the close that hit (owner: "only
# fire when the signal hits"): next day yes; Monday re-reading Friday no
assert sg.alerts(s8, {"AAA": _rd(1)}) == [], "a day-old breakout: block only"
d1 = D0 + datetime.timedelta(days=1)
assert sg.alerts(s8, {"AAA": _rd(0)}, today=d1)[0].startswith("🚨"), "first message after the close"
assert sg.alerts(s8, {"AAA": _rd(0)}, today=D0 + datetime.timedelta(days=3)) == [], \
    "Fri close: Sat fires, Mon (same bar, 3 days on) stays quiet"
# unfinished bars: a bar dated the run day (Korea at 09:00 SGT) is dropped
kr = _bars(400, 1000.0)
td = kr[-1][0]
r_kr = sg.read("K", {"yahoo": "K"}, lambda s, rng="5y": kr, today=td)
assert r_kr["n"] == 399 and r_kr["sig"].chips.last == kr[-2][4], "partial session dropped"
assert sg.read("K", {"yahoo": "K"}, lambda s, rng="5y": kr,
               today=td + datetime.timedelta(days=1))["n"] == 400, "closed bars kept"
assert "close above ≈25.00, now 26.00" in sg.alerts(s8, {"AAA": _rd(0, fx=0.1)})[0]
assert sg.alerts(s8, {"AAA": {"young": 5, "tape": "AAA"}}) == []
top = cb.render(datetime.date(2026, 12, 2), legs, plan, alert_lines=["🚨 X"]).split("\n")
assert "🚨 X" in top and top.index("🚨 X") < top.index("<b>Index</b> — your −10% rule"), "alert sits in the action block, above the index lines"
nt8 = "\n".join(sg.line("QQQ", {"name": "Nasdaq-100", "note": "you buy <XNAS>"},
                        {"sig": _sig(state="HOLD"), "tape": "QQQ", "n": 900, "fx": None}))
assert "you buy &lt;XNAS&gt;" in nt8, "per-name note printed, escaped"
# ⤴ breakout: today vs dated recent event, level converted on a twin tape
bk = lambda b, fx=None: "\n".join(sg.line("AAA", c8, {"sig": _sig(state="HOLD", whale=False),
                                   "tape": "AAA", "n": 900, "fx": fx, "brk": b}))
assert "⤴ <b>BREAKOUT+🐳 at the last close</b> (Thu 01 Jan, closed above 250.00)" in bk({"ago": 0, "date": D0, "level": 250.0})
assert "⤴ breakout+🐳 on 01 Jan (3 sessions ago, above 250.00)" in bk({"ago": 3, "date": D0, "level": 250.0})
assert "1 session ago" in bk({"ago": 1, "date": D0, "level": 250.0})
assert "above ≈25.00" in bk({"ago": 0, "date": D0, "level": 250.0}, fx=0.1)
assert "⤴" not in bk(None)
_ob = sg.homily_breakout.breakout_today
sg.homily_breakout.breakout_today = lambda b: 1 / 0
try:
    assert sg.breakouts(tapes["TAPE"]) is None, "a breakout failure = no tag, no crash"
finally:
    sg.homily_breakout.breakout_today = _ob
_hits = {len(tapes["TAPE"]) - 2}
sg.homily_breakout.breakout_today = lambda b: len(b) in _hits
try:
    e8 = sg.breakouts(tapes["TAPE"])
    assert e8["ago"] == 2 and e8["date"] == tapes["TAPE"][-3][0], e8
    _hits = {len(tapes["TAPE"]) - 10}
    assert sg.breakouts(tapes["TAPE"]) is None, "older than 10 sessions = gone"
finally:
    sg.homily_breakout.breakout_today = _ob
assert "brk" in r8
assert sg.tag({"young": 5}) == "chart: too new" and sg.tag(None) == "signal n/a"
assert sg.tag(_rd(1)) == "chart: hold 🐳 · ⤴ breakout 01 Jan", sg.tag(_rd(1))
# 🕳⤴ volatility-hole breakout: dated tag + block line, never raises
vr = dict(_rd(9), vh={"ago": 2, "date": D0, "level": 250.0, "down": True})
vr["brk"] = None
assert sg.tag(vr) == "chart: hold 🐳 · 🕳⤴ vol-hole 01 Jan", sg.tag(vr)
vl = "\n".join(sg.line("AAA", {"name": "A"}, dict(vr, tape="AAA", n=900)))
assert "🕳⤴ vol-hole breakout on 01 Jan (2 sessions ago), above 250.00 — after a decline" in vl, vl
assert sg.vh_breakouts([]) is None and sg.vh_breakouts(None) is None
# V5 shipped it (fwd60 excess A +0.68 · B +0.60; schedule a wash): a fresh
# vol-hole breakout raises the 🚨 alert with its own base rates
va = sg.alerts(s8, {"AAA": dict(vr, vh=dict(vr["vh"], ago=0))}, exp=EXP)
assert va[0].startswith("🚨 <b>A &amp; Co 🕳⤴ vol-hole breakout</b>"), va[0]
assert "Buy this month's A &amp; Co amount" in va[1] and "typically +7%" in va[2], va
assert sg.alerts(s8, {"AAA": vr}) == [], "an old vol-hole breakout stays in the block"
both = sg.alerts(s8, {"AAA": dict(_rd(0), vh={"ago": 0, "date": D0, "level": 240.0, "down": False})}, exp=EXP)
assert "⤴ breakout+🐳 + 🕳⤴ vol-hole breakout" in both[0] and len(both) == 3, both
print("[8] signals: Danny + 🐳 on satellites, twin tape, fail-soft ....... PASS")

# [9] Telegram split: the full message runs past 4096 chars now; parts
# break at blank lines first, never exceed the limit, lose no text
txt9 = "\n\n".join("\n".join(f"<b>s{i}</b> line {j} " + "x" * 50 for j in range(20))
                   for i in range(8))
p9 = cb.chunks(txt9, limit=4000)
assert len(p9) > 1 and all(len(p) <= 4000 for p in p9), [len(p) for p in p9]
assert all(p.count("<b>") == p.count("</b>") for p in p9), "no tag cut"
assert "".join(p9).replace("\n", "") == txt9.replace("\n", ""), "no text lost"
assert all(p.startswith("<b>s") for p in p9), "sections stay whole when they fit"
assert cb.chunks("short") == ["short"]
big = cb.chunks("y" * 9000, limit=4000)
assert [len(p) for p in big] == [4000, 4000, 1000]
sec = "\n".join(["z" * 300] * 30)                 # one 9k section, split by lines
assert all(len(p) <= 4000 for p in cb.chunks(sec)) and \
    "\n".join(cb.chunks(sec)).count("z") == 9000
print("[9] Telegram split: ≤4000 per part, blank lines first, lossless .. PASS")

# [10] 📊 scorecard: buys inferred from IBKR snapshots, shadow QQQ per stock
import scorecard as sc
def _x(day, rows):
    ops = "".join(f'<OpenPosition symbol="{a}" position="{q}" costBasisMoney="{c}" '
                  f'positionValue="{v}" levelOfDetail="SUMMARY"/>' for a, q, c, v in rows)
    return (f'<FlexQueryResponse><FlexStatements><FlexStatement toDate="{day}">'
            f'<OpenPositions>{ops}</OpenPositions></FlexStatement></FlexStatements></FlexQueryResponse>')
d1, d2, d3 = (datetime.date(2026, 12, n) for n in (2, 18, 30))
rd, p1 = sc.parse(_x("20261202", [("ANT", 1, 105, 110), ("AAPL", 7, 2000, 2600)]), ["AMZN", "ANT"])
assert rd == d1 and p1["ANT"]["qty"] == 1 and p1["AMZN"]["qty"] == 0 and "AAPL" not in p1
L1 = sc.update(None, rd, p1)
assert L1["start"] == "2026-12-02" and L1["flows"] == [{"date": "2026-12-02", "sym": "ANT", "buy_usd": 110}]
assert sc.update(L1, rd, p1) is L1, "same snapshot twice = no change"
_, p2 = sc.parse(_x("20261218", [("ANT", 5, 545, 560)]), ["AMZN", "ANT"])
L2 = sc.update(L1, d2, p2)
assert L2["flows"][-1] == {"date": "2026-12-18", "sym": "ANT", "buy_usd": 440}, "buy = cost-basis increase"
assert len(L1["flows"]) == 1, "update never mutates its input"
_, p3 = sc.parse(_x("20261230", [("ANT", 4, 436, 480)]), ["AMZN", "ANT"])
L3 = sc.update(L2, d3, p3)
assert L3["flows"][-1]["sell_frac"] == 0.2 and L3["flows"][-1]["sell_usd"] == 120.0
bench = [(d1, 100.0), (d2, 110.0), (d3, 120.0)]
r = sc.score(L2, bench)    # 110/100 + 440/110 = 1.1 + 4 units of QQQ at 120 = 612
assert abs(r["shadow"] - 612) < 1e-9 and r["picks"] == 560 and r["invested"] == 550
assert r["diff_pct"] < 0 and "behind QQQ" in sc.line(L2, r, ["Anthropic"])
r3 = sc.score(L3, bench)   # sell 20% of 5.1 units at 120 = 122.4 banked; picks 480+120
assert abs(r3["shadow"] - (5.1 * 0.8 * 120 + 5.1 * 0.2 * 120)) < 1e-9 and r3["picks"] == 600
assert sc.score(None, bench) is None and sc.line(None, None, []) is None
assert sc.run({"scorecard": {}}, bench) is None, "nothing tracked -> no line"
import os, tempfile
with tempfile.TemporaryDirectory() as td:
    os.environ.pop("IBKR_FLEX_TOKEN", None)
    assert sc.run({"scorecard": {"track": ["ANT"]}}, bench, path=os.path.join(td, "x.json")) is None
    os.environ["IBKR_FLEX_TOKEN"], os.environ["IBKR_FLEX_QUERY"] = "t", "q"
    try:
        pth = os.path.join(td, "x.json")
        ln = sc.run({"scorecard": {"track": ["ANT"]}, "satellite": {"ANT": {"name": "Anthropic"}}},
                    bench, fetch=lambda t, q: _x("20261202", [("ANT", 1, 105, 110)]), path=pth)
        assert ln and "Scorecard</b> since 02 Dec (Anthropic)" in ln and os.path.exists(pth), ln
        # two accounts: holdings summed; one failing = no update at all
        os.environ["IBKR_FLEX_TOKEN_2"], os.environ["IBKR_FLEX_QUERY_2"] = "t2", "q2"
        p2 = os.path.join(td, "y.json")
        two = lambda t, q: _x("20261202", [("ANT", 1, 105, 110)] if t == "t" else [("ANT", 2, 200, 220), ("AMZN", 1, 250, 255)])
        sc.run({"scorecard": {"track": ["AMZN", "ANT"]}}, bench, fetch=two, path=p2)
        with open(p2) as fh:
            j2 = json.load(fh)
        assert j2["last"]["ANT"]["qty"] == 3 and j2["last"]["AMZN"]["value"] == 255, j2
        def half(t, q):
            if t == "t2": raise OSError("second account down")
            return _x("20261203", [("ANT", 1, 105, 110)])
        sc.run({"scorecard": {"track": ["AMZN", "ANT"]}}, bench, fetch=half, path=p2)
        with open(p2) as fh:
            assert json.load(fh) == j2, "one account down -> ledger untouched (no fake sale)"
        # an account added later: its holdings enter at that day's VALUE
        del os.environ["IBKR_FLEX_TOKEN_2"], os.environ["IBKR_FLEX_QUERY_2"]
        p3 = os.path.join(td, "z.json")
        sc.run({"scorecard": {"track": ["AMZN", "ANT"]}}, bench, fetch=two, path=p3)
        os.environ["IBKR_FLEX_TOKEN_2"], os.environ["IBKR_FLEX_QUERY_2"] = "t2", "q2"
        late = lambda t, q: _x("20261218", [("ANT", 1, 105, 110)] if t == "t" else [("AMZN", 1, 250, 270)])
        sc.run({"scorecard": {"track": ["AMZN", "ANT"]}}, bench, fetch=late, path=p3)
        with open(p3) as fh:
            j3 = json.load(fh)
        assert j3["flows"][-1] == {"date": "2026-12-18", "sym": "AMZN", "buy_usd": 270} and j3["n_src"] == 2, j3
        assert j3["last"]["AMZN"]["qty"] == 1 and len(j3["flows"]) == 2, j3
        del os.environ["IBKR_FLEX_TOKEN_2"], os.environ["IBKR_FLEX_QUERY_2"]
        def _bad(t, q): raise OSError("ibkr down")
        assert sc.run({"scorecard": {"track": ["ANT"]}}, bench, fetch=_bad, path=pth), \
            "IBKR down -> yesterday's ledger still reads"
    finally:
        del os.environ["IBKR_FLEX_TOKEN"], os.environ["IBKR_FLEX_QUERY"]
assert "📊 X" in cb.render(datetime.date(2026, 12, 10), legs, dict(plan, satellite=sats), score_line="📊 X")
print("[10] scorecard: snapshot buys/sells, shadow QQQ, fail-soft ....... PASS")

print("\nAll crash_bot checks passed.")

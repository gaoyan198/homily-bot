#!/usr/bin/env python3
"""
What happens after a ⤴ breakout+🐳 — base rates for the 🚨 alert.
=================================================================

Owner (2026-11-30): "the bot should tell me clear actions when the signal
fires and what to expect the upcoming trading days after I buy."

DESCRIPTIVE, not a verdict: no rule is being tested here, so nothing is
pre-registered — it measures what past breakouts looked like afterwards,
so the alert can say "this is normal" before a dip scares anyone out.
The edge itself is SIGNAL_BACKTEST.md's (V1: +1.6 / +4.6 pts over 60
sessions vs an ordinary day; V4: waiting for one costs).

Same conventions as signal_backtest.py: live breakout code
(archive/homily_breakout.breakout_today) on the trailing 1,260 bars, 300-bar
warm-up, entry = close of t+1 (you buy the session after the alert), 10y
Yahoo daily, split-adjusted closes, no dividends.

Groups:
  good  = signal_backtest universe A (36 names that did well — what a
          breakout looks like on a stock that keeps working)
  dud   = universe B minus A (22 names from the 2021 hype — what it looks
          like if the stock turns out to be a dud)
  index = SPY, QQQ

Per group, over every breakout event with a full 60-session future:
  dip5      % of events that closed below the entry price within 5 sessions
  retest10  % that closed back under the broken shelf within 10 sessions
  worst60   worst close vs entry over the next 60 sessions: median, p10
  ret5/20/60  return from entry: median and % positive

Writes signal_expectations.json (read by signals.alerts; the alert prints
without it if missing). Run: python3 signal_expectations.py  (≈3 min)
"""
import datetime
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "archive"))

import homily_breakout                               # noqa: E402
from homily_data import fetch_daily                  # noqa: E402
from signal_backtest import UNIVERSES, WARMUP, WINDOW  # noqa: E402

OUT = os.path.join(HERE, "signal_expectations.json")
GROUPS = {"good": UNIVERSES["A"], "dud": UNIVERSES["B"], "index": ["SPY", "QQQ"]}
H = 60


def events(sym):
    """-> (sym, last date, [event dicts]) — one per breakout with a full
    60-session future after entry."""
    bars = fetch_daily(sym, rng="10y")
    c = [b[4] for b in bars]
    n, out = len(bars), []
    for i in range(WARMUP, n - H - 1):
        pre = bars[max(0, i + 1 - WINDOW):i + 1]
        if not homily_breakout.breakout_today(pre):
            continue
        level = homily_breakout._r0(pre[:-1])
        e = i + 1
        fut = c[e + 1:e + H + 1]
        out.append({
            "dip5": min(fut[:5]) < c[e],
            "retest10": level is not None and min(fut[:10]) < level,
            "worst60": min(fut) / c[e] - 1,
            "ret5": c[e + 5] / c[e] - 1,
            "ret20": c[e + 20] / c[e] - 1,
            "ret60": c[e + H] / c[e] - 1,
        })
    return sym, bars[-1][0], out


def _q(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def stats(evs):
    pct = lambda k: round(100 * sum(e[k] for e in evs) / len(evs))
    r = lambda k: {"median": round(100 * _q([e[k] for e in evs], 0.5), 1),
                   "up": round(100 * sum(e[k] > 0 for e in evs) / len(evs))}
    return {"n": len(evs), "dip5": pct("dip5"), "retest10": pct("retest10"),
            "worst60_median": round(100 * _q([e["worst60"] for e in evs], 0.5), 1),
            "worst60_p10": round(100 * _q([e["worst60"] for e in evs], 0.1), 1),
            "ret5": r("ret5"), "ret20": r("ret20"), "ret60": r("ret60")}


def main():
    syms = sorted({s for g in GROUPS.values() for s in g})
    got = {}
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        for fut in [ex.submit(events, s) for s in syms]:
            try:
                s, last, ev = fut.result()
                got[s] = (last, ev)
            except Exception as e:                # noqa: BLE001
                print(f"[skip] {e}")
    asof = max(v[0] for v in got.values())
    res = {"asof": asof.isoformat(), "run": datetime.date.today().isoformat(),
           "groups": {}}
    for g, names in GROUPS.items():
        evs = [e for s in names if s in got for e in got[s][1]]
        res["groups"][g] = dict(stats(evs), names=sum(s in got for s in names))
        print(g, json.dumps(res["groups"][g]))
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1)
        f.write("\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

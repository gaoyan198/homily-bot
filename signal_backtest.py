#!/usr/bin/env python3
"""
Best-signal backtest — ⤴ breakout+🐳 and 🐳 whale-dip, weighted equally.
=======================================================================

RULES FROZEN 2026-11-30, committed before the first run (the repo's
pre-registration convention: the verdict rules below cannot move after the
numbers are seen).

Owner question (2026-11-30, after the Oct–Nov review): with both 🐳
signals weighted equally, (1) is a best-signal day a better entry than an
ordinary day, and (2) does using it to PICK THE DAY inside each month —
"let them pick the day, never whether" — beat buying on the first trading
day of the month?

Signal, exactly as the live bot computes it (signals.py → archived engine,
unchanged): day t is a BEST-SIGNAL day iff
    signals.whale_dip(danny_signal(bars))          🐳 WHALE-DIP, or
    homily_breakout.breakout_today(bars)           ⤴ breakout+🐳
on the trailing 1,260 bars ending at t (the live bot's 5y window), nothing
after t. Entry = CLOSE OF t+1: the bot reports the next Singapore morning
and the owner buys in the next US session. (The old studies entered at t's
own close; that number is printed too, for comparison with §5h/§23.)

Data: Yahoo daily, 10y range, split-adjusted raw closes — no dividends, the
same for every arm (they flatter no arm). 300-bar warm-up before the first
tested day. As-of date printed with the results.

Universes (archive/homily_strategy_backtest):
  A  = the old bot list, 36 names — HINDSIGHT-BIASED (every name survived
       and was picked for having done well). Read for direction only.
  B  = the 2021-hype control minus A, 22 names incl. the wrecks — THE judge.
  Y  = yours: 000660.KS (SK hynix's tape), AMZN, PLTR, QQQ — 4 names,
       anecdote only, never decides anything. ANT has too little history.

TEST 1 — entry quality (event study). Arms: EITHER (the live rule), BRK
only, WD only, BASE = every tested day. Forward return from entry at 20 /
60 / 120 sessions (days without the full forward window are dropped);
mean, median, win rate; day-rows pooled per universe; distinct EPISODES
(signal days > 5 sessions apart) reported so clustering is visible.
Excess = arm mean − BASE mean, same universe, same horizon.

TEST 2 — the owner's rule (schedule). Per name, $1 every calendar month of
the test span. DCA buys at the close of the month's first trading day.
PICK buys at the close of t+1 for the month's FIRST best-signal day t
whose t+1 is still inside the month; if none, at the close of the month's
last trading day. Both valued at the final close. Universe result =
total value / total invested; per-name wins counted.

VERDICTS (pre-registered):
  V1 entry: EITHER "is a better entry" iff fwd60 excess > 0 in BOTH A and
     B; "no better" iff ≤ 0 in B; else "only in hindsight".
  V2 equal weight: STANDS unless one single arm beats the other on fwd60
     excess by > 1.0 pt in BOTH A and B — then that arm is reported as the
     stronger one (the owner decides; the code does not re-weight).
  V3 schedule: PICK "helps" iff PICK > DCA in A AND B AND PICK wins on
     ≥ half the B names; "costs" iff PICK < DCA in both A and B; else "a
     wash". Expected cost/benefit is quoted per $1,000 a month.

FOLLOW-UP V4 — frozen 2026-11-30 AFTER V1–V3 were read and the owner
switched the alert to breakout-only, so this is a second, separately
pre-registered question, not a re-cut of V3. Owner: "does this signal beat
randomly buying or DCAing on a random day of the month?"
  DCA-1st   close of the month's first trading day (as V3)
  DCA-rand  the EXPECTED result of a uniformly random trading day in the
            month: mean of final/close over that month's days
  PICK-BRK  close of t+1 for the month's first ⤴ breakout+🐳 day t with
            t+1 inside the month; else the month's last trading day
  V4: PICK-BRK "helps" iff it beats BOTH DCA arms in A AND B and wins on
      >= half the B names vs DCA-rand; "costs" iff it loses to both DCA
      arms in both A and B; else "a wash".
Same scan, same data rules.

FOLLOW-UP V5 — frozen 2026-12-01, committed BEFORE its first run. Owner:
"add back the volatility hole breakout signal". The archived engine already
computes Danny's volatility hole (archive/homily_vol.find_hole: a cluster of
60-day lows in 5-day ATR/close, in force for 90 bars; it upgrades ⚪ CAUTION
to 🔵 BOTTOMING). The old daily study (archive/homily_vol_backtest.py, a
different universe, mean returns, no schedule test) showed a modest edge;
the weekly/monthly versions were NULL (BACKTEST_RESULTS §9).
  VH event at day t: find_hole(trailing 1,260 bars to t).status ==
  "BREAKOUT" and on t−1 it was not (the FIRST close above the zone's upper
  boundary). VH-DOWN = the same, only for holes formed after a decline
  (Danny's bottoming case) — reported, does not decide.
  V5a entry: VH "is a better entry" iff fwd60 excess vs BASE > 0 in BOTH A
      and B; "no better" iff ≤ 0 in B; else "only in hindsight".
  V5b schedule: PICK-VH (t+1 close of the month's first VH day, else the
      month's last day) vs DCA-1st and DCA-rand, V4's rules exactly.
  SHIPPING RULE (frozen): VH joins the 🚨 alert only if V5a = "is a better
      entry" AND V5b ≠ "costs". Otherwise it is shown in the digest as
      information only, like the 🐳 whale-dip.

Run:  python3 signal_backtest.py [--v4 | --v5]   (≈5 min on 8 cores)
"""
import datetime
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "archive"))

import signals                                       # noqa: E402
from homily_danny import danny_signal                # noqa: E402
import homily_breakout                               # noqa: E402
from homily_data import fetch_daily                  # noqa: E402
from homily_strategy_backtest import UNIV_A, UNIV_B  # noqa: E402

WINDOW = 1260
WARMUP = 300
HORIZONS = (20, 60, 120)
EPISODE_GAP = 5
UNIVERSES = {
    "A": list(UNIV_A),
    "B": [s for s in UNIV_B if s not in UNIV_A],
    "Y": ["000660.KS", "AMZN", "PLTR", "QQQ"],
}


# ------------------------------------------------------------- scanning --
def scan(sym):
    """-> (sym, dates, closes, brk[], wd[]) — per-day flags, point-in-time.
    Index i refers to bars[i]; flags are False inside the warm-up."""
    bars = fetch_daily(sym, rng="10y")
    n = len(bars)
    brk, wd = [False] * n, [False] * n
    for i in range(WARMUP, n):
        pre = bars[max(0, i + 1 - WINDOW):i + 1]
        brk[i] = homily_breakout.breakout_today(pre)
        wd[i] = signals.whale_dip(danny_signal(sym, pre))
    return (sym, [b[0] for b in bars], [b[4] for b in bars], brk, wd)


# ------------------------------------------------------------- test 1 ----
def events(res, arm, lag=1):
    """-> {h: [fwd returns]} and episode count for one arm on one name."""
    sym, dates, closes, brk, wd = res
    n = len(closes)
    flag = {"EITHER": lambda i: brk[i] or wd[i], "BRK": lambda i: brk[i],
            "WD": lambda i: wd[i], "BASE": lambda i: True}[arm]
    out = {h: [] for h in HORIZONS}
    eps, last = 0, None
    for i in range(WARMUP, n):
        if not flag(i):
            continue
        if arm != "BASE":
            if last is None or i - last > EPISODE_GAP:
                eps += 1
            last = i
        e = i + lag
        for h in HORIZONS:
            if e + h < n:
                out[h].append(closes[e + h] / closes[e] - 1)
    return out, eps


def summarize(results, arm, lag=1):
    pooled = {h: [] for h in HORIZONS}
    eps = 0
    for res in results:
        o, e = events(res, arm, lag)
        eps += e
        for h in HORIZONS:
            pooled[h] += o[h]
    st = {}
    for h in HORIZONS:
        xs = sorted(pooled[h])
        if xs:
            st[h] = (sum(xs) / len(xs), xs[len(xs) // 2],
                     sum(x > 0 for x in xs) / len(xs), len(xs))
    return st, eps


# ------------------------------------------------------------- test 2 ----
def schedule(res):
    """-> (dca_value, pick_value, invested, months_with_signal)."""
    sym, dates, closes, brk, wd = res
    n = len(closes)
    months = {}
    for i in range(WARMUP, n):
        months.setdefault((dates[i].year, dates[i].month), []).append(i)
    final = closes[-1]
    dca = pick = 0.0
    hit = 0
    for ym, idx in months.items():
        dca += final / closes[idx[0]]
        entry = idx[-1]
        for i in idx:
            if (brk[i] or wd[i]) and i + 1 <= idx[-1]:
                entry, hit = i + 1, hit + 1
                break
        pick += final / closes[entry]
    return dca, pick, len(months), hit


# ---------------------------------------------------------------- main ---
def main():
    syms = sorted({s for u in UNIVERSES.values() for s in u})
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        scanned = {}
        for fut in [ex.submit(scan, s) for s in syms]:
            try:
                r = fut.result()
                scanned[r[0]] = r
            except Exception as e:                # noqa: BLE001
                print(f"[skip] {e}")
    asof = max(r[1][-1] for r in scanned.values())
    print(f"BEST-SIGNAL BACKTEST — data as of {asof}, run {datetime.date.today()}")
    print(f"names scanned {len(scanned)}/{len(syms)}; missing: "
          f"{sorted(set(syms) - set(scanned)) or 'none'}\n")
    verdict = {}
    for u, names in UNIVERSES.items():
        res = [scanned[s] for s in names if s in scanned]
        print(f"=== universe {u} ({len(res)} names) ===")
        print(f"{'arm':<14}{'days':>7}{'eps':>6}" + "".join(
            f"{'fwd' + str(h) + ' mean/med/win':>26}" for h in HORIZONS))
        stats = {}
        for arm, lag in (("BASE", 1), ("EITHER", 1), ("BRK", 1), ("WD", 1),
                         ("EITHER t+0", 0)):
            st, eps = summarize(res, arm.split()[0], lag)
            stats[arm] = st
            cells = "".join(
                f"{st[h][0] * 100:>+10.1f}%{st[h][1] * 100:>+7.1f}%"
                f"{st[h][2] * 100:>7.0f}% " if h in st else f"{'—':>26}"
                for h in HORIZONS)
            days = st[60][3] if 60 in st else 0
            print(f"{arm:<14}{days:>7}{eps if arm != 'BASE' else '':>6}{cells}")
        ex60 = {a: (stats[a][60][0] - stats["BASE"][60][0]) * 100
                for a in ("EITHER", "BRK", "WD") if 60 in stats[a]}
        print("fwd60 excess vs BASE: " + " · ".join(
            f"{a} {v:+.2f} pts" for a, v in ex60.items()))
        dv = pv = inv = 0.0
        wins = hits = 0
        for r in res:
            d, p, m, h = schedule(r)
            dv, pv, inv = dv + d, pv + p, inv + m
            wins += p > d
            hits += h
        print(f"schedule: DCA {dv / inv:.3f} vs PICK {pv / inv:.3f} per $1 "
              f"({(pv / dv - 1) * 100:+.2f}%) · PICK wins {wins}/{len(res)} names "
              f"· a signal came in {hits / inv * 100:.0f}% of months\n")
        verdict[u] = {"ex60": ex60, "dca": dv / inv, "pick": pv / inv,
                      "wins": wins, "n": len(res)}
    A, B = verdict["A"], verdict["B"]
    ea, eb = A["ex60"].get("EITHER", 0), B["ex60"].get("EITHER", 0)
    v1 = ("IS A BETTER ENTRY" if ea > 0 and eb > 0 else
          "NO BETTER than any day" if eb <= 0 else "better ONLY IN HINDSIGHT")
    gap = {u: verdict[u]["ex60"].get("BRK", 0) - verdict[u]["ex60"].get("WD", 0)
           for u in ("A", "B")}
    v2 = ("STANDS" if not (all(g > 1 for g in gap.values())
                           or all(g < -1 for g in gap.values())) else
          f"{'BRK' if gap['A'] > 0 else 'WD'} is stronger in both universes")
    if A["pick"] > A["dca"] and B["pick"] > B["dca"] and B["wins"] * 2 >= B["n"]:
        v3 = "HELPS"
    elif A["pick"] < A["dca"] and B["pick"] < B["dca"]:
        v3 = "COSTS"
    else:
        v3 = "A WASH"
    print("VERDICTS (pre-registered)")
    print(f"  V1 entry:        EITHER {v1} (fwd60 excess A {ea:+.2f} · B {eb:+.2f} pts)")
    print(f"  V2 equal weight: {v2} (BRK−WD fwd60: A {gap['A']:+.2f} · B {gap['B']:+.2f} pts)")
    print(f"  V3 schedule:     picking the day {v3} — end value PICK vs DCA: "
          f"B {(B['pick'] / B['dca'] - 1) * 100:+.2f}% · "
          f"A {(A['pick'] / A['dca'] - 1) * 100:+.2f}%")


def schedule_v4(res):
    """-> (dca_1st, dca_rand, pick_brk, months, months_with_breakout)."""
    sym, dates, closes, brk, wd = res
    months = {}
    for i in range(WARMUP, len(closes)):
        months.setdefault((dates[i].year, dates[i].month), []).append(i)
    final = closes[-1]
    first = rand = pick = 0.0
    hit = 0
    for idx in months.values():
        first += final / closes[idx[0]]
        rand += sum(final / closes[i] for i in idx) / len(idx)
        entry = idx[-1]
        for i in idx:
            if brk[i] and i + 1 <= idx[-1]:
                entry, hit = i + 1, hit + 1
                break
        pick += final / closes[entry]
    return first, rand, pick, len(months), hit


def main_v4():
    syms = sorted({s for u in UNIVERSES.values() for s in u})
    scanned = {}
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        for fut in [ex.submit(scan, s) for s in syms]:
            try:
                r = fut.result()
                scanned[r[0]] = r
            except Exception as e:                # noqa: BLE001
                print(f"[skip] {e}")
    asof = max(r[1][-1] for r in scanned.values())
    print(f"V4 BREAKOUT-ONLY SCHEDULE — data as of {asof}, run "
          f"{datetime.date.today()}; scanned {len(scanned)}/{len(syms)}\n")
    out = {}
    for u, names in UNIVERSES.items():
        res = [scanned[s] for s in names if s in scanned]
        f = rd = p = inv = 0.0
        w1 = wr = hits = 0
        for r in res:
            a, b, c, m, h = schedule_v4(r)
            f, rd, p, inv, hits = f + a, rd + b, p + c, inv + m, hits + h
            w1 += c > a
            wr += c > b
        out[u] = (f / inv, rd / inv, p / inv, wr, len(res))
        print(f"{u} ({len(res)} names): DCA-1st {f / inv:.3f} · DCA-rand "
              f"{rd / inv:.3f} · PICK-BRK {p / inv:.3f} per $1 -> vs 1st "
              f"{(p / f - 1) * 100:+.2f}%, vs random {(p / rd - 1) * 100:+.2f}% "
              f"· wins {w1}/{len(res)} vs 1st, {wr}/{len(res)} vs random · "
              f"breakout in {hits / inv * 100:.0f}% of months")
    A, B = out["A"], out["B"]
    if (all(x[2] > x[0] and x[2] > x[1] for x in (A, B))
            and B[3] * 2 >= B[4]):
        v4 = "HELPS"
    elif all(x[2] < x[0] and x[2] < x[1] for x in (A, B)):
        v4 = "COSTS"
    else:
        v4 = "A WASH"
    print(f"\nV4 (pre-registered): waiting for a breakout inside the month {v4}")


# ------------------------------------------------------------------ V5 --
def scan_v5(sym):
    """-> (sym, dates, closes, vh[], vh_down[]) — first close above an
    in-force volatility hole, point-in-time, from the live engine."""
    bars = fetch_daily(sym, rng="10y")
    n = len(bars)
    vh, vhd = [False] * n, [False] * n
    prev = None
    for i in range(WARMUP - 1, n):
        hole = danny_signal(sym, bars[max(0, i + 1 - WINDOW):i + 1]).vol_hole
        st = hole.status if hole else None
        if i >= WARMUP and st == "BREAKOUT" and prev != "BREAKOUT":
            vh[i] = True
            vhd[i] = hole.trend_before == "DOWN"
        prev = st
    return (sym, [b[0] for b in bars], [b[4] for b in bars], vh, vhd)


def main_v5():
    syms = sorted({s for u in UNIVERSES.values() for s in u})
    scanned = {}
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        for fut in [ex.submit(scan_v5, s) for s in syms]:
            try:
                r = fut.result()
                scanned[r[0]] = r
            except Exception as e:                # noqa: BLE001
                print(f"[skip] {e}")
    asof = max(r[1][-1] for r in scanned.values())
    print(f"V5 VOLATILITY-HOLE BREAKOUT — data as of {asof}, run "
          f"{datetime.date.today()}; scanned {len(scanned)}/{len(syms)}\n")
    out = {}
    for u, names in UNIVERSES.items():
        res = [scanned[s] for s in names if s in scanned]
        # reuse the event/schedule code: slot 3 = the arm's flag, slot 4 unused
        as_brk = [(r[0], r[1], r[2], r[3], [False] * len(r[2])) for r in res]
        as_dn = [(r[0], r[1], r[2], r[4], [False] * len(r[2])) for r in res]
        base, _ = summarize(as_brk, "BASE")
        vh, eps = summarize(as_brk, "BRK")
        dn, eps_d = summarize(as_dn, "BRK")
        ex = {k: (st[60][0] - base[60][0]) * 100 if 60 in st else 0.0
              for k, st in (("VH", vh), ("VH-DOWN", dn))}
        f = rd = p = inv = 0.0
        w1 = wr = hits = 0
        for r in as_brk:
            a, b, c, m, h = schedule_v4(r)
            f, rd, p, inv, hits = f + a, rd + b, p + c, inv + m, hits + h
            w1 += c > a
            wr += c > b
        out[u] = {"ex": ex["VH"], "f": f / inv, "rd": rd / inv, "p": p / inv,
                  "wr": wr, "n": len(res)}
        row = lambda nm, st, e: (f"  {nm:<8} days {st[60][3] if 60 in st else 0:>6} "
                                 f"eps {e:>5}  fwd60 mean "
                                 f"{st[60][0] * 100 if 60 in st else 0:+.1f}% "
                                 f"med {st[60][1] * 100 if 60 in st else 0:+.1f}% "
                                 f"win {st[60][2] * 100 if 60 in st else 0:.0f}%")
        print(f"=== {u} ({len(res)} names) ===")
        print(row("BASE", base, "")); print(row("VH", vh, eps)); print(row("VH-DOWN", dn, eps_d))
        print(f"  fwd60 excess vs BASE: VH {ex['VH']:+.2f} pts · VH-DOWN {ex['VH-DOWN']:+.2f} pts")
        print(f"  schedule: DCA-1st {f / inv:.3f} · DCA-rand {rd / inv:.3f} · "
              f"PICK-VH {p / inv:.3f} per $1 -> vs 1st {(p / f - 1) * 100:+.2f}%, "
              f"vs random {(p / rd - 1) * 100:+.2f}% · wins {w1}/{len(res)} vs 1st, "
              f"{wr}/{len(res)} vs random · a VH in {hits / inv * 100:.0f}% of months\n")
    A, B = out["A"], out["B"]
    v5a = ("IS A BETTER ENTRY" if A["ex"] > 0 and B["ex"] > 0 else
           "NO BETTER than any day" if B["ex"] <= 0 else "better ONLY IN HINDSIGHT")
    if all(x["p"] > x["f"] and x["p"] > x["rd"] for x in (A, B)) and B["wr"] * 2 >= B["n"]:
        v5b = "HELPS"
    elif all(x["p"] < x["f"] and x["p"] < x["rd"] for x in (A, B)):
        v5b = "COSTS"
    else:
        v5b = "A WASH"
    ship = v5a == "IS A BETTER ENTRY" and v5b != "COSTS"
    print("VERDICTS (pre-registered)")
    print(f"  V5a entry:    VH {v5a} (fwd60 excess A {A['ex']:+.2f} · B {B['ex']:+.2f} pts)")
    print(f"  V5b schedule: waiting for a VH inside the month {v5b}")
    print(f"  ship: {'JOINS the 🚨 alert' if ship else 'information only (no 🚨 alert)'}")


if __name__ == "__main__":
    if "--v5" in sys.argv:
        main_v5()
    elif "--v4" in sys.argv:
        main_v4()
    else:
        main()

#!/usr/bin/env python3
"""
Scorecard — your conviction picks vs the same money in QQQ.
===========================================================

Owner 2026-12-03: "3 we can build that right, i am bullish only in amazon
and anthropic long term for now". Money follows proof, not effort: every
dollar that goes into a tracked stock is matched by a SHADOW buy of the same
US$ in QQQ on the same day; the digest shows which pile is ahead.

RULES FROZEN 2026-12-03 (before the first reading):
  * tracked: crash_plan.json "scorecard.track" (AMZN, ANT); benchmark QQQ,
    dividend-adjusted closes (QQQ pays ~0.6%/yr; AMZN/ANT pay none — this
    makes the benchmark fair, not flattered).
  * start: the first IBKR snapshot (report date 2026-12-02). Positions held
    then count as bought at that day's value, in both piles.
  * a BUY = shares up and IBKR cost basis up between two snapshots; its
    US$ is the cost-basis increase (commissions included), dated the
    snapshot's report date (IBKR Flex "LastBusinessDay"). The S$600 18th-of-
    the-month Anthropic auto-buy lands here with no typing.
  * a SELL = shares down: the stock pile banks shares × mark price as cash;
    that stock's own shadow pile sells the same FRACTION of its QQQ.
  * reading: picks value (positions + banked cash) vs shadow value, in US$
    and %. Verdict date 2027-12-01 (12 months): ahead → the stock share may
    rise 20% → 30% (the "money follows proof" rule); behind → it stays or
    goes back down. Information; the owner decides.

State: scorecard.json (committed by the daily workflow). Source: the IBKR
Flex Open-Positions query of EVERY account (repo secrets IBKR_FLEX_TOKEN /
IBKR_FLEX_QUERY for the original account, IBKR_FLEX_TOKEN_2 / _QUERY_2 for
the long-term account opened 2026-12; holdings are summed, and if any
account fails that day nothing is updated). Any failure → no line today, never a failed digest. Stdlib only.
"""
import datetime
import html
import json
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "scorecard.json")
VERDICT = datetime.date(2027, 12, 1)


def parse(xml_text, track):
    """-> (report_date, {sym: {"qty", "cost", "value"}}) for tracked symbols
    (absent = 0 shares). Lots are summed (a LOT query repeats the symbol)."""
    root = ET.fromstring(xml_text)
    fs = root.find(".//FlexStatement")
    rd = datetime.datetime.strptime(fs.get("toDate"), "%Y%m%d").date()
    pos = {s: {"qty": 0.0, "cost": 0.0, "value": 0.0} for s in track}
    for p in root.iter("OpenPosition"):
        s = p.get("symbol")
        if s in pos and p.get("levelOfDetail", "SUMMARY") == "SUMMARY":
            pos[s]["qty"] += float(p.get("position") or 0)
            pos[s]["cost"] += float(p.get("costBasisMoney") or 0)
            pos[s]["value"] += float(p.get("positionValue") or 0)
    return rd, pos


def update(led, rd, pos):
    """Pure. -> new ledger after one snapshot. Same or older report date =
    unchanged (re-runs and missed days are safe)."""
    if led and datetime.date.fromisoformat(led["asof"]) >= rd:
        return led
    led = json.loads(json.dumps(led)) if led else {
        "start": rd.isoformat(), "flows": [], "last": {}}
    first = not led["last"]
    for s, p in pos.items():
        prev = led["last"].get(s, {"qty": 0.0, "cost": 0.0})
        dq = p["qty"] - prev["qty"]
        if first and p["qty"] > 0:
            led["flows"].append({"date": rd.isoformat(), "sym": s,
                                 "buy_usd": round(p["value"], 2)})
        elif dq > 1e-6:
            usd = p["cost"] - prev["cost"]
            if usd > 0:
                led["flows"].append({"date": rd.isoformat(), "sym": s,
                                     "buy_usd": round(usd, 2)})
        elif dq < -1e-6 and prev["qty"] > 0:
            px = p["value"] / p["qty"] if p["qty"] else None
            led["flows"].append({"date": rd.isoformat(), "sym": s,
                                 "sell_frac": round(-dq / prev["qty"], 6),
                                 "sell_usd": round(-dq * px, 2) if px else None})
        led["last"][s] = {"qty": p["qty"], "cost": p["cost"],
                          "value": p["value"]}
    led["asof"] = rd.isoformat()
    return led


def _close_on(series, d):
    """Last close on or before d from [(date, close)]."""
    best = None
    for dd, c in series:
        if dd > d:
            break
        best = c
    return best


def score(led, bench):
    """Pure. -> {"invested", "picks", "shadow", "diff_pct"} or None.
    `bench` = [(date, adj close)] for QQQ, ascending. Each stock has its
    own shadow pile, so a sale removes exactly the same fraction of it."""
    if not led or not led["flows"]:
        return None
    units, cash_s, cash_p, invested = {}, 0.0, 0.0, 0.0
    for f in led["flows"]:
        px = _close_on(bench, datetime.date.fromisoformat(f["date"]))
        if px is None:
            return None
        s = f["sym"]
        if "buy_usd" in f:
            units[s] = units.get(s, 0.0) + f["buy_usd"] / px
            invested += f["buy_usd"]
        else:
            sold = units.get(s, 0.0) * f["sell_frac"]
            units[s] = units.get(s, 0.0) - sold
            cash_s += sold * px
            cash_p += f.get("sell_usd") or 0.0
    picks = sum(v["value"] for v in led["last"].values()) + cash_p
    shadow = sum(units.values()) * bench[-1][1] + cash_s
    return {"invested": invested, "picks": picks, "shadow": shadow,
            "diff_pct": (picks / shadow - 1) * 100 if shadow else 0.0}


def line(led, r, names, esc=lambda x: html.escape(str(x), quote=False)):
    """-> the one digest line, or None."""
    if not r:
        return None
    start = datetime.date.fromisoformat(led["start"])
    who = " + ".join(esc(n) for n in names)
    lead = ("ahead of" if r["diff_pct"] > 0.05 else
            "behind" if r["diff_pct"] < -0.05 else "level with")
    return (f"📊 <b>Scorecard</b> since {start:%d %b} ({who}): US${r['picks']:,.0f} "
            f"vs US${r['shadow']:,.0f} if it had gone into QQQ — "
            f"{abs(r['diff_pct']):.1f}% {lead} QQQ"
            if lead != "level with" else
            f"📊 <b>Scorecard</b> since {start:%d %b} ({who}): US${r['picks']:,.0f}, "
            f"level with QQQ") + f" · verdict {VERDICT:%d %b %Y}"


def run(plan, bench, *, fetch=None, path=FILE):
    """Fetch IBKR, update + save the ledger, -> digest line or None. Never
    raises; without secrets it only reads the saved ledger."""
    cfg = plan.get("scorecard") or {}
    track = cfg.get("track") or []
    if not track:
        return None
    names = [((plan.get("satellite") or {}).get(s) or {}).get("name", s)
             for s in track]
    try:
        with open(path) as f:
            led = json.load(f)
    except (OSError, ValueError):
        led = None
    # one Flex source per IBKR account (owner 2026-12-03: the long-term
    # holds live in a NEW account): IBKR_FLEX_TOKEN/QUERY, then _2, _3 ...
    srcs = []
    for sfx in ("", "_2", "_3"):
        tok, q = (os.getenv(f"IBKR_FLEX_TOKEN{sfx}"),
                  os.getenv(f"IBKR_FLEX_QUERY{sfx}"))
        if tok and q:
            srcs.append((tok, q))
    if srcs:
        try:
            if fetch is None:
                sys.path.append(os.path.join(HERE, "archive"))
                from homily_flex import fetch_flex as fetch
            # ALL accounts or nothing: a missing account would look like a sale
            snaps = [parse(fetch(tok, q), track) for tok, q in srcs]
            rd = min(d for d, _ in snaps)
            add = lambda ss: {sym: {k: sum(p[sym][k] for _, p in ss)
                                    for k in ("qty", "cost", "value")}
                              for sym in track}
            known = led.get("n_src", 1) if led else len(snaps)
            new = update(led, rd, add(snaps[:known]))
            if new is not led and len(snaps) > known:
                # an account joined: its holdings enter at today's value
                for _, p in snaps[known:]:
                    for sym, v in p.items():
                        if v["qty"] > 0:
                            new["flows"].append({"date": rd.isoformat(), "sym": sym,
                                                 "buy_usd": round(v["value"], 2)})
                        for k in ("qty", "cost", "value"):
                            new["last"][sym][k] += v[k]
            if new is not led:
                new["n_src"] = len(snaps)
            if new is not led:
                with open(path, "w") as f:
                    json.dump(new, f, indent=1)
                    f.write("\n")
            led = new
        except Exception as e:                    # noqa: BLE001
            print(f"[scorecard] IBKR fetch failed: {type(e).__name__}: {e}")
    try:
        return line(led, score(led, bench), names)
    except Exception as e:                        # noqa: BLE001
        print(f"[scorecard] {type(e).__name__}: {e}")
        return None

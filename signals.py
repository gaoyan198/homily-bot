#!/usr/bin/env python3
"""
Danny + whale signals for the satellite names — reinstated 2026-11-30.
=====================================================================

Owner's call (2026-11-30): bring back the original Danny-bot states and
the 🐳 whale-accumulation read, but ONLY for the hand-picked satellite
names in crash_plan.json (SKHY, AMZN, PLTR, ANT) — not the old universe —
plus `signals_also` (QQQ, added 2026-11-30: the Nasdaq-100 leg the owner
crash-buys; signals only, no thesis check).

The engine is the archived one, imported UNCHANGED (archive/homily_danny,
homily_whale, homily_chips, homily_clone, homily_vol, homily_data): the
same states, add zones and 🐳 footprints the old digest printed. This file
only fetches, picks the tape, and renders.

States (as before):  ⭐ ACCUMULATE  at the chip-support shelf, trend intact
                     🟢 HOLD        trend intact, extended above support
                     🟡 PULLBACK    weekly dip forming inside an uptrend
                     🔵 BOTTOMING   broke up out of a volatility hole
                     ⚪ CAUTION     trend broken — pause adds
                     🐳             big-buyer footprint in a dip (2 of 3:
                                    absorption day · money-flow divergence ·
                                    support shelf replenished)
                     🐳 WHALE-DIP   ⚪ + 🐳 + price at the shelf — the one
                                    ⚪ add the old system allowed, ≤2% of
                                    account
                     ⤴ BREAKOUT+🐳  first close above the nearest overhead
                                    chip shelf with 🐳 in the last 10
                                    sessions (archive/homily_breakout.py,
                                    added back 2026-11-30) — the best-
                                    tested entry: 60d +14.6% vs +13.4% any
                                    day, +5.6% vs +4.1% on the 2021 wrecks,
                                    shallower drawdowns; NO edge at 20d
                                    (§23). Shown on the day and for the
                                    BRK_LOOK sessions after, dated.

Tape: a name can read its signals off a longer-listed twin
(`signal_tape` in crash_plan.json). SKHY (US ADR, listed 2026-07-10) reads
off 000660.KS, SK hynix's Korean listing, so the monthly trend has history;
the add zone is converted to SKHY dollars by today's price ratio (≈, the
two markets close at different times).

Honesty: the old repo's tests (archive/BACKTEST_RESULTS.md) never found
these states beating plain scheduled buying — ⭐ at-support entries
subtracted on the 3-year replay (#125), the 🐳 whale-dip edge was small
(+10.9% vs +9.5% over 60 days, §5h) and 🐳 gave no warning of news (§40).
They print as information; no buy amounts.

Fail-soft: a name whose data fails prints "signal unavailable" and never
blocks the crash-meter message.
"""
import datetime
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "archive"))   # append: root names win

from homily_danny import danny_signal               # noqa: E402
import homily_breakout                              # noqa: E402
from homily_data import fetch_daily                 # noqa: E402

MIN_BARS = 75        # whale_read needs DIP_WIN 60 + SHELF_LOOK 10 + 5
WARM_BARS = 250      # under ~1 year: monthly trend not warmed (old MIN_HISTORY)
ICON = {"ACCUMULATE": "⭐", "HOLD": "🟢", "PULLBACK": "🟡",
        "BOTTOMING": "🔵", "CAUTION": "⚪"}
BRK_LOOK = 10        # also show a ⤴ from the last 10 sessions (dated)
_BAND = re.compile(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)")


def whale_dip(s):
    """The old promoted 🐳 tier (archive/daily_run.whale_dip, verbatim
    logic): ⚪ at the chip shelf WITH the whale footprint."""
    return bool(s.state == "CAUTION" and s.whale.whale and s.add_zone
                and s.chips.last <= s.add_zone[1])


def _closed(bars, today):
    """Drop a bar dated `today` (Singapore date) or later: at 09:00 SGT the
    Korean market has been open an hour, so its last bar is a half-finished
    session. A US bar is always dated the previous US day, so US names are
    never touched."""
    if today is not None:
        while bars and bars[-1][0] >= today:
            bars = bars[:-1]
    return bars


def read(tk, cfg, fetch=fetch_daily, today=None):
    """-> {"sig", "tape", "n", "fx"} or {"young": n_bars, "tape"}.
    fx = listing price / tape price (None when the tape IS the listing).
    `today` = run date (SGT): bars dated today or later are unfinished."""
    listing = cfg.get("yahoo", tk)
    tape = cfg.get("signal_tape") or listing
    bars = _closed(fetch(tape, rng="5y"), today)
    if len(bars) < MIN_BARS:
        return {"young": len(bars), "tape": tape}
    fx = None
    if tape != listing:
        lb = _closed(fetch(listing, rng="1y"), today)
        fx = lb[-1][4] / bars[-1][4]
    sig = danny_signal(tk, bars)
    return {"sig": sig, "tape": tape, "n": len(bars), "fx": fx,
            "brk": breakouts(bars)}


def breakouts(bars, look=BRK_LOOK):
    """-> most recent ⤴ event in the last `look` sessions as
    {"ago": sessions back (0 = today), "date", "level": the shelf it closed
    above}, or None. Never raises (a failure = no tag)."""
    try:
        for k in range(look):
            pre = bars[:len(bars) - k]
            if homily_breakout.breakout_today(pre):
                return {"ago": k, "date": pre[-1][0],
                        "level": homily_breakout._r0(pre[:-1])}
    except Exception:                             # noqa: BLE001
        pass
    return None


def _g(x):
    return f"{x:,.2f}" if x < 1000 else f"{x:,.0f}"


def line(tk, cfg, r, esc=lambda x: html.escape(str(x), quote=False),
         today=None):
    """Pure. -> the message lines for one name from a read() result, an
    Exception, or None."""
    name = esc(cfg.get("name", tk))
    if r is None or isinstance(r, Exception):
        why = f" ({esc(type(r).__name__)})" if r is not None else ""
        return [f"❔ <b>{name}</b> — signal unavailable today{why}"]
    if "young" in r:
        left = MIN_BARS - r["young"]
        when = ""
        if today:
            ready = today + datetime.timedelta(days=round(left * 7 / 5))
            when = f", around {ready:%b %Y}"
        return [f"🆕 <b>{name}</b> — too new to read: {r['young']} trading "
                f"days so far, the whale read needs {MIN_BARS} "
                f"(≈{left} more{when})"]
    s, fx = r["sig"], r["fx"]
    conv = (lambda x: x * fx) if fx else (lambda x: x)
    note = s.note
    if fx:      # the engine's notes quote tape prices (e.g. won): convert
        note = _BAND.sub(lambda m: f"≈{_g(conv(float(m.group(1))))}–"
                         f"{_g(conv(float(m.group(2))))}", note)
    parts = [f"{esc(s.state)} · {_g(conv(s.chips.last))}"]
    if s.add_zone:
        lo, hi = conv(s.add_zone[0]), conv(s.add_zone[1])
        parts.append(f"add zone {'≈' if fx else ''}{_g(lo)}–{_g(hi)}")
        if s.state != "ACCUMULATE" and s.chips.last <= s.add_zone[1]:
            parts.append("🎯 at support")
    if s.whale.whale:
        ev = "+".join(e for e, on in (("absorb", s.whale.absorption),
                                      ("flow", s.whale.divergence),
                                      ("shelf", s.whale.shelf_stable)) if on)
        parts.append(f"🐳 {ev}"
                     + (" → 🐳 whale-dip (info: tested no better than any day)" if whale_dip(s) else ""))
    tape = (f" · read on {esc(r['tape'])} (home listing), prices "
            "converted at today's ratio" if fx else "")
    warm = (" · ⚠ under a year of history, trend reads not warmed up"
            if r["n"] < WARM_BARS else "")
    if cfg.get("note"):
        warm += f" · {esc(cfg['note'])}"
    b = r.get("brk")
    if b:
        lvl = f"{'≈' if fx else ''}{_g(conv(b['level']))}"
        parts.append(f"⤴ <b>BREAKOUT+🐳 at the last close</b> "
                     f"({b['date']:%a %d %b}, closed above {lvl})"
                     if b["ago"] == 0 else
                     f"⤴ breakout+🐳 on {b['date']:%d %b} ({b['ago']} "
                     f"session{'s' if b['ago'] > 1 else ''} ago, above {lvl})")
    return [f"{ICON[s.state]} <b>{name}</b> " + " · ".join(parts),
            f"  <i>{esc(note)}</i>",
            f"  <i>weekly {esc(s.weekly.circle)} · monthly "
            f"{'UP' if s.monthly_up else 'DOWN'} · daily {esc(s.candle)}"
            f"{tape}{warm}</i>"]


def block(sats, reads, today=None):
    """Pure. -> lines for the 📡 SIGNALS section. `reads` = {tk: read()
    result | Exception | None}."""
    if not sats:
        return []
    out = ["", "📡 <b>DANNY + WHALE SIGNALS</b> — information, not orders"]
    for tk, c in sats.items():
        out += line(tk, c, reads.get(tk), today=today)
    out.append("<i>10y test (SIGNAL_BACKTEST.md): ⤴ breakout+🐳 beat an "
               "ordinary day by +1.6 pts over 3 months (+4.6 on the 2021 "
               "crashers); 🐳 whale-dip +0.4 (−2.5 on the crashers), so only "
               "the breakout raises a 🚨 alert. Waiting for a signal inside the "
               "month cost 0.1–1.3% vs buying on the 1st. None beat buying on "
               "a schedule over 10 years.</i>")
    return out


EXPECT_FILE = os.path.join(HERE, "signal_expectations.json")


def load_expectations(path=EXPECT_FILE):
    """-> signal_expectations.json's dict, or None (the alert then prints
    its actions without the 'what to expect' lines)."""
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _expect(g, level, dud=None):
    """-> the 📈 lines from one expectations group (+ the dud group)."""
    out = [f"  📈 <b>Expect</b> ({g['n']:,} past breakouts like this): within "
           f"a week it dips below your buy price {g['dip5']}% of the time, and "
           f"{g['retest10']}% fall back under {level} within 2 weeks — normal, "
           "don't sell.",
           f"  Next 3 months: worst dip typically {g['worst60_median']:+.0f}% "
           f"(1 in 10: {g['worst60_p10']:+.0f}%). Result after 1 month: median "
           f"{g['ret20']['median']:+.0f}%; after 3 months: median "
           f"{g['ret60']['median']:+.0f}%, up {g['ret60']['up']}% of the time."]
    if dud:
        out.append(f"  If it turns out a dud (the 2021 hype stocks): 3-month "
                   f"median {dud['ret60']['median']:+.0f}%, worst dip "
                   f"typically {dud['worst60_median']:+.0f}% (1 in 10: "
                   f"{dud['worst60_p10']:+.0f}%).")
    return out


def alerts(sats, reads, sell=frozenset(), today=None, exp=None,
           esc=lambda x: html.escape(str(x), quote=False)):
    """Pure. -> 🚨 lines for the TOP of the digest, one block per name whose
    ⤴ breakout+🐳 fired on the LATEST close, in the FIRST message after that
    close (owner 2026-11-30: "only fire when the signal hits"). Every close
    is first reported the next calendar day (runs Mon–Sat 09:00 SGT; a
    Friday close lands Saturday), so: event on the last bar AND dated the
    day before `today` — Monday re-reads Friday's bar and stays quiet. A
    failed run loses that day's alert; the dated ⤴ note in the 📡 block
    still shows it for 10 sessions.

    BREAKOUT ONLY (signal_backtest.py: breakout +1.6 / +4.6 pts fwd60 vs
    any day, whale-dip +0.4 / −2.5; an equal-weight alert was shipped and
    reverted the same day). Each alert carries (owner 2026-11-30) clear
    ACTIONS — consistent with the tests: this month's planned buy if not
    done yet, never extra money, never waiting (V4: waiting costs); index
    names defer to the −10% rule; a fired thesis sell rule blocks the buy —
    and WHAT TO EXPECT from signal_expectations.json (`exp`; base rates of
    past breakouts: good stocks, duds, index). `sell` = tickers whose own
    thesis sell rule has fired."""
    out = []
    groups = (exp or {}).get("groups") or {}
    session = ("Monday night's" if today is not None and today.weekday() == 5
               else "tonight's")
    for tk, c in sats.items():
        r = reads.get(tk)
        if not isinstance(r, dict) or "sig" not in r:
            continue
        b = r.get("brk")
        if not (b and b["ago"] == 0 and
                (today is None or (today - b["date"]).days <= 1)):
            continue
        conv = (lambda x: x * r["fx"]) if r.get("fx") else (lambda x: x)
        ap = "≈" if r.get("fx") else ""
        level = f"{ap}{_g(conv(b['level']))}"
        nm = esc(c.get("name", tk))
        out.append(f"🚨 <b>BEST SIGNAL: {nm} ⤴ breakout+🐳</b> at the "
                   f"{b['date']:%a %d %b} close — closed above {level}, now "
                   f"{_g(conv(r['sig'].chips.last))}")
        if c.get("index"):
            out.append(f"  👉 <b>Do:</b> nothing different — your −10% crash "
                       f"rule decides {nm} buys (zone open: this month's money "
                       "goes in as usual; closed: it stays in the cash pile). "
                       "Take it as a good sign, not an order.")
        elif tk in sell:
            out.append(f"  ⛔ <b>Do:</b> don't buy yet — your own sell rule "
                       f"fired for {nm}. Decide first whether you still own "
                       "it; the chart can't answer that.")
        else:
            out.append(f"  👉 <b>Do:</b> if this month's {nm} buy isn't in yet, "
                       f"buy your planned monthly amount in {session} US "
                       "session. Already bought this month → nothing; no "
                       "extra money (never tested). Don't wait for these "
                       "next month either — waiting costs.")
        g = groups.get("index" if c.get("index") else "good")
        if g:
            out += _expect(g, level, None if c.get("index") else groups.get("dud"))
        out.append("  ⏳ Judge it at ~3 months, not 1 (no edge at 1 month)"
                   + ("." if c.get("index") else
                      "; sell only if your thesis breaks, never on a dip."))
    return out


def read_all(sats, fetch=fetch_daily, today=None):
    """-> {tk: read() | Exception}; never raises."""
    out = {}
    for tk, c in sats.items():
        try:
            out[tk] = read(tk, c, fetch, today)
        except Exception as e:                    # noqa: BLE001 - fail-soft
            out[tk] = e
    return out


if __name__ == "__main__":
    import json
    with open(os.path.join(HERE, "crash_plan.json")) as f:
        sats = json.load(f).get("satellite") or {}
    print("\n".join(block(sats, read_all(sats), datetime.date.today())))

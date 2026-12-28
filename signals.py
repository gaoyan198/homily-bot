#!/usr/bin/env python3
"""
Danny + whale signals for the satellite names — reinstated 2026-11-30.
=====================================================================

Owner's call (2026-11-30): bring back the original Danny-bot states and
the 🐳 whale-accumulation read, but ONLY for the hand-picked satellite
names in crash_plan.json (SKHY, AMZN, ANT) — not the old universe —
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
from homily_vol import find_hole                    # noqa: E402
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
            "bars": bars, "brk": breakouts(bars), "vh": vh_breakouts(bars)}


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


def vh_breakouts(bars, look=BRK_LOOK):
    """-> the most recent volatility-hole breakout (Danny's 'most crucial'
    signal: first close above an in-force hole's upper boundary) in the last
    `look` sessions as {"ago", "date", "level": upper boundary, "down": hole
    formed after a decline = his bottoming case}, or None. Never raises.
    Information only unless signal_backtest.py V5 ships it to the alert."""
    try:
        def st(k):
            h = find_hole(bars[:len(bars) - k]) if k < len(bars) else None
            return h
        nxt = st(0)
        for k in range(look):
            cur, nxt = nxt, st(k + 1)
            if (cur and cur.status == "BREAKOUT"
                    and not (nxt and nxt.status == "BREAKOUT")):
                return {"ago": k, "date": bars[len(bars) - 1 - k][0],
                        "level": cur.upper, "down": cur.trend_before == "DOWN"}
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
    extra = (tape + warm).lstrip(" ·")
    v = r.get("vh")
    if v:
        lvl = f"{'≈' if fx else ''}{_g(conv(v['level']))}"
        when = ("at the last close" if v["ago"] == 0 else
                f"on {v['date']:%d %b} ({v['ago']} session{'s' if v['ago'] > 1 else ''} ago)")
        parts.append(f"🕳⤴ vol-hole breakout {when}, above {lvl}"
                     + (" — after a decline (Danny's bottoming case)" if v["down"] else ""))
    return ([f"{ICON[s.state]} <b>{name}</b> " + " · ".join(parts),
             f"  <i>{esc(note)}</i>"]
            + ([f"  <i>{extra}</i>"] if extra else []))


def tag(r):
    """Pure. -> a few words for the one-line stock list: state, 🐳, ⤴ date."""
    if r is None or isinstance(r, Exception):
        return "signal n/a"
    if "young" in r:
        return "chart: too new"
    s = r["sig"]
    out = "chart: " + s.state.lower() + (" 🐳" if s.whale.whale else "")
    b = r.get("brk")
    if b:
        out += f" · ⤴ breakout {b['date']:%d %b}"
    v = r.get("vh")
    if v:
        out += f" · 🕳⤴ vol-hole {v['date']:%d %b}"
    return out


DANNY_SAYS = {"ACCUMULATE": "buy zone", "HOLD": "wait for support",
              "PULLBACK": "dip forming", "BOTTOMING": "turning up",
              "CAUTION": "pause"}


def danny_short(r):
    """Pure. -> 'Danny ⭐ buy zone 🐳' for a dip-ladder line."""
    if r is None or isinstance(r, Exception):
        return "Danny n/a"
    if "young" in r:
        return "Danny: too new"
    s = r["sig"]
    return (f"Danny {ICON[s.state]} {DANNY_SAYS[s.state]}"
            + (" 🐳" if s.whale.whale else ""))


def split_inputs(tk, r, days):
    """For the dip ladder's split. `days` = dates levels were hit. -> (good,
    events): good(d) = his state on that day's bars was a yes (ACCUMULATE or
    BOTTOMING); events = dates of ⤴ breakout+🐳 or 🕳⤴ vol-hole breakouts
    after the first of `days`. Everything is read on the bars known that
    day. Under MIN_BARS of history nothing is readable: never good, no event."""
    if not days or not isinstance(r, dict) or not r.get("bars"):
        return (lambda d: False), []
    bars = r["bars"]
    upto = lambda d: [b for b in bars if b[0] <= d]
    yes = set()
    for d in set(days):
        pre = upto(d)
        if len(pre) >= MIN_BARS and danny_signal(tk, pre).state in ("ACCUMULATE", "BOTTOMING"):
            yes.add(d)
    events = []
    for i in range(max(MIN_BARS, len(upto(min(days))) + 1), len(bars) + 1):
        pre = bars[:i]
        if breakouts(pre, look=1) or vh_breakouts(pre, look=1):
            events.append(pre[-1][0])
    return (lambda d: d in yes), events


def danny_check(r, split=False):
    """Pure. -> his checks in his order (monthly trend, weekly trend, chip
    support, whales) for a dip level that was just hit. Never a veto: he
    pauses adds in a broken trend, which is where a deep ladder buys. On
    `split` names his read decides how much waits (crash_bot.dip_money); an
    index gets the full amount whatever he says (owner 2026-12-24)."""
    tail = ("" if split else
            " Information only: an index gets the full amount.")
    if r is None or isinstance(r, Exception):
        return "🧭 Danny's checks unavailable today." + tail
    if "young" in r:
        return ("🧭 Danny's checks: too new to read "
                f"({r['young']} of {MIN_BARS} trading days)." + tail)
    s = r["sig"]
    conv = (lambda x: x * r["fx"]) if r.get("fx") else (lambda x: x)
    ok = lambda b: "✅" if b else "❌"
    week = {"RED": "✅", "AMBER": "🟡"}.get(s.weekly.circle, "❌")
    if s.add_zone:
        lo, hi = (_g(conv(x)) for x in s.add_zone)
        sup = f"at support {ok(s.chips.last <= s.add_zone[1])} ({lo}–{hi})"
    else:
        sup = "at support ❌ (none below)"
    return (f"🧭 {danny_short(r)} — monthly trend {ok(s.monthly_up)} · weekly "
            f"trend {week} · {sup} · whales {ok(s.whale.whale)}." + tail)


def block(sats, reads, today=None):
    """Pure. -> lines for the 📡 SIGNALS section. `reads` = {tk: read()
    result | Exception | None}."""
    if not sats:
        return []
    out = ["", "📡 <b>DANNY + WHALE SIGNALS</b> — information, not orders"]
    for tk, c in sats.items():
        out += line(tk, c, reads.get(tk), today=today)
    out.append("<i>10y test: ⤴ breakout+🐳 (+1.6 pts over 3 months) and 🕳⤴ "
               "vol-hole breakout (+0.6) beat an ordinary day; none beat buying "
               "on a schedule.</i>")
    return out


EXPECT_FILE = os.path.join(HERE, "signal_expectations.json")
VH_GOOD, VH_DUD = 7.0, -0.8   # V5 fwd60 medians: universe A / B (2026-12-01)


def load_expectations(path=EXPECT_FILE):
    """-> signal_expectations.json's dict, or None (the alert then prints
    its actions without the 'what to expect' lines)."""
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _expect(g, level, dud=None):
    """-> one short 📈 line from an expectations group (+ the dud group)."""
    tail = (f" (if it turns out a dud: {dud['ret60']['median']:+.0f}%)"
            if dud else "")
    return [f"  📈 Normal: it dips below your buy price within a week "
            f"{g['dip5']}% of the time — don't sell. 3 months on: typically "
            f"{g['ret60']['median']:+.0f}%{tail}."]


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

    ⤴ BREAKOUT and, since V5 (2026-12-01), 🕳⤴ VOL-HOLE BREAKOUT (+0.68 /
    +0.60 pts fwd60, schedule a wash). Not the whale-dip
    (signal_backtest.py: breakout +1.6 / +4.6 pts fwd60 vs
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
        fresh = lambda ev: bool(ev and ev["ago"] == 0 and (
            today is None or (today - ev["date"]).days <= 1))
        b = r.get("brk") if fresh(r.get("brk")) else None
        v = r.get("vh") if fresh(r.get("vh")) else None
        if not (b or v):
            continue
        conv = (lambda x: x * r["fx"]) if r.get("fx") else (lambda x: x)
        ap = "≈" if r.get("fx") else ""
        ev = b or v
        level = f"{ap}{_g(conv(ev['level']))}"
        nm = esc(c.get("name", tk))
        what = " + ".join(w for w, on in (("⤴ breakout+🐳", b),
                                           ("🕳⤴ vol-hole breakout", v)) if on)
        out.append(f"🚨 <b>{nm} {what}</b> — {ev['date']:%a %d %b} "
                   f"close above {level}, now {_g(conv(r['sig'].chips.last))}")
        if c.get("index"):
            out.append(f"  👉 Nothing extra — your dip levels (−10% and lower) decide {nm} buys.")
        elif tk in sell:
            out.append(f"  ⛔ Don't buy — your sell rule for {nm} fired. "
                       "Decide first if you still own it.")
        elif c.get("auto_buy_sgd") is not None:   # 0 = no monthly buy
            out.append("  👉 Only the held dip money, if listed above. "
                       + ("Your monthly auto-buy covers the rest."
                          if c["auto_buy_sgd"] else
                          f"{nm} is bought on dips only."))
        else:
            out.append(f"  👉 <b>Buy this month's {nm} amount in {session} US "
                       "session</b> if you haven't yet. No extra money.")
        g = groups.get("index" if c.get("index") else "good")
        if b and g:
            out += _expect(g, level, None if c.get("index") else groups.get("dud"))
        elif v and not c.get("index"):
            # signal_backtest.py V5 (2026-12-01), fwd60 medians after a VH
            out.append(f"  📈 Past 10y: 3 months on typically {VH_GOOD:+.0f}% "
                       f"(if it turns out a dud: {VH_DUD:+.0f}%). Small edge — "
                       "don't wait for one.")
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

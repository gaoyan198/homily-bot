#!/usr/bin/env python3
"""
Crash-buying bot — the whole strategy, in one file.
===================================================

Since 2026-12-24 every buy comes from the 📉 dip ladder below; the S&P 500 was
dropped ("all in on tech") and the cash-pile rule has no legs. Its code stays,
switched off by an empty crash_plan.json "split".

The cash-pile rule (owner, 2026-11-26; OFF):
  * Two index legs: S&P 500 (bought as CSPX) and Nasdaq-100 (bought as XNAS),
    split per crash_plan.json.
  * The monthly money WAITS in a cash pile (T-bill / money-market / IBKR
    interest-bearing cash — never 0%).
  * When an index closes 10%+ below its all-time high, its BUY ZONE opens:
    that leg's whole pile goes in that day, and every monthly amount is
    invested on arrival until the index closes at a new all-time high.
  * Never with borrowed money.

What it prints (each morning Mon–Sat, ~08:41 SGT — every US close):
  🎯 deal meter  — how far each index is from its peak, zone ON/OFF
  💰 cash pile   — what should be waiting, per leg, if the sheet was followed
  🧾 debt        — countdown to debt-free (crash_plan.json "debt")
  🛒 buy sheet   — on the first weekday of the month, and on a trigger day
  📉 dip ladder  — Nasdaq-100, Amazon, Anthropic, HYPE: buy at -10% from the
                   all-time high, then every further 5% (crash_plan.json
                   "dips"; untested, owner 2026-12-24). On the single names
                   half of a buy waits for Danny's breakout signal unless he
                   is positive that day (dip_money). A leg listed there
                   leaves the cash-pile rule below.
  📡 signals     — Danny + 🐳 whale reads on the satellite names only
                   (signals.py, reinstated 2026-11-30; info, never orders)

Honesty (crash_backtest.py, rules frozen before the run, 1999→2026,
dividends in): this rule is NOT an edge. Plain monthly buying beat it in
most 10-year windows (S&P 13/17, Nasdaq 14/17), but by little — S&P full
history $5.73 vs $5.79 per $1, worst decade −7% (2012–22); Nasdaq −0.3%.
The owner runs it for discipline and to stay out of stock-picking, which
cost far more. The meter uses SPY/QQQ dividend-adjusted closes (the
tested series), not the UCITS funds' own prices.

Stdlib only, no state: everything is recomputed from price history and
crash_plan.json on every run.
"""
import datetime
import html
import json
import os
import time
import urllib.parse
import urllib.request

import thesis_check

try:                              # the signals engine lives in archive/;
    import signals                # a broken import must never block the
except Exception as _e:           # noqa: BLE001 - crash meter itself
    signals, SIGNALS_ERR = None, _e
else:
    SIGNALS_ERR = None

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN_FILE = os.path.join(HERE, "crash_plan.json")
FIRST_DIP, DIP_STEP = 10, 5       # dip ladder: -10%, then every further 5%
ZONE = -0.10                      # buy zone opens at 10% below the peak
EPS = 1e-12                       # float slack: exactly -10.0% opens the zone
LEGS = (("SPY", "S&P 500", "CSPX"), ("QQQ", "Nasdaq-100", "XNAS"))
HOSTS = ("query1.finance.yahoo.com", "query2.finance.yahoo.com")


# ---------------------------------------------------------------- data ----
def fetch(symbol, tries=4, min_bars=500):
    """-> [(date, adj_close)] full daily history from Yahoo. Raises after
    `tries` failures (the message then says so — never a silent skip)."""
    last = None
    for attempt in range(tries):
        host = HOSTS[attempt % len(HOSTS)]
        url = (f"https://{host}/v8/finance/chart/{urllib.parse.quote(symbol)}"
               f"?period1=0&period2={int(time.time())}&interval=1d"
               "&events=div,split")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.load(r)["chart"]["result"][0]
            ts = res["timestamp"]
            adj = res["indicators"]["adjclose"][0]["adjclose"]
            out = [(datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date(), a)
                   for t, a in zip(ts, adj) if a is not None]
            if len(out) < min_bars:
                raise ValueError(f"{symbol}: only {len(out)} bars")
            return out
        except Exception as e:                    # noqa: BLE001 - retry
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{symbol}: Yahoo failed {tries}x ({last})")


# --------------------------------------------------------------- logic ----
def meter(series, zone=ZONE):
    """Pure. -> dict for the LAST bar: dd (fraction), peak, peak_date,
    on (buy zone open), since (date the zone opened, or None), deepest dd
    of the current episode, trigger_today (zone opened on the last bar).
    Zone semantics = crash_backtest.py: opens on the first close at or
    below `zone` from the running all-time high; closes on a new high."""
    peak, peak_date = 0.0, None
    on, since, deepest = False, None, 0.0
    for d, p in series:
        if p >= peak:
            peak, peak_date = p, d
            on, since, deepest = False, None, 0.0
        dd = p / peak - 1
        deepest = min(deepest, dd)
        if not on and dd <= zone + EPS:
            on, since = True, d
    d, p = series[-1]
    return {"date": d, "price": p, "dd": p / peak - 1, "peak": peak,
            "peak_date": peak_date, "on": on, "since": since,
            "deepest": deepest, "trigger_today": on and since == d}


def dip(series, today):
    """Pure. The owner's dip ladder (2026-12-24) for one name, or None
    without a closed bar: buy at -10% from the all-time high, then again at
    every further 5% (-15%, -20%, ...). A level is hit once, on the first
    close at or under it; only a new all-time high resets the ladder, so a
    bounce never repeats a buy. Bars dated `today` are dropped (crypto's is
    unfinished). -> {"dd", "hit" (levels hit since the peak, in whole %),
    "new" (those hit within 3 days, so a weekend hit reaches Monday),
    "next" (the next level)}."""
    peak, hits, every, dd = 0.0, [], [], None
    for d, p in series or []:
        if d >= today:
            break
        if p >= peak:
            peak, hits = p, []
        dd = p / peak - 1
        while dd <= -(FIRST_DIP + DIP_STEP * len(hits)) / 100 + EPS:
            every.append((d, -(FIRST_DIP + DIP_STEP * len(hits))))
            hits.append(d)
    if dd is None:
        return None
    lv = [-(FIRST_DIP + DIP_STEP * i) for i in range(len(hits) + 1)]
    return {"dd": dd, "hit": lv[:-1], "next": lv[-1], "all": every,
            "new": [x for x, d in zip(lv, hits) if (today - d).days <= 3]}


def dip_money(hits, cfg, start, today, good=lambda d: False, events=()):
    """Pure. What the ladder says to do with money for one name, replayed
    from `start` as if every alert was followed (the bot sees no accounts).
    `hits` = dip()["all"]; `good(d)` = was Danny positive that day;
    `events` = dates of his breakout signals. Rule (owner 2026-12-24): a
    level is amount_sgd, trimmed to what is left under cap_sgd. With
    danny_split and Danny not positive, half is bought and half is held
    until the first breakout AFTER that day; a new high alone releases
    nothing. -> {"buy": S$ on levels hit within 3 days, "hold": S$ held back
    from those, "held": S$ still waiting now, "release": S$ released within
    3 days, "rel_date", "capped": a fresh level got less than its amount}."""
    amt, cap = cfg.get("amount_sgd") or 0, cfg.get("cap_sgd")
    left = float("inf") if cap is None else cap
    out = {"buy": 0, "hold": 0, "held": 0, "release": 0, "rel_date": None,
           "capped": False}
    for d, _lv in hits:
        if d < start:
            continue
        full = min(amt, left)
        left -= full
        back = full / 2 if cfg.get("danny_split") and not good(d) else 0
        if (today - d).days <= 3:
            out["buy"] += full - back
            out["hold"] += back
            out["capped"] |= full < amt
        rel = min((x for x in events if x > d), default=None)
        if rel is None:
            out["held"] += back
        elif back and (today - rel).days <= 3:
            out["release"] += back
            out["rel_date"] = rel
    return out


def zone_by_day(series, zone=ZONE):
    """Pure. -> {date: zone_open_bool} after each close (same rule as meter)."""
    peak, on, out = 0.0, False, {}
    for d, p in series:
        if p >= peak:
            peak, on = p, False
        if not on and p / peak - 1 <= zone + EPS:
            on = True
        out[d] = on
    return out


def pile(series, start, monthly_usd, zone=ZONE):
    """Pure. What one leg's cash pile SHOULD hold today if every sheet since
    `start` (a date) was followed: each first trading day of a month adds
    `monthly_usd` (invested instead while the zone is open); the day the
    zone opens, the whole pile is invested. -> {"pile", "invested",
    "contributed", "last_deploy": (date, usd) or None} in USD."""
    zones = zone_by_day(series, zone)
    cash = invested = contributed = 0.0
    last_deploy = None
    last_month, prev_on = None, None
    for d, _p in series:
        if d < start:
            prev_on = zones[d]
            continue
        on = zones[d]
        # zone state at the moment of the monthly buy = yesterday's close
        # (the bot runs before the US open on the previous close)
        ym = (d.year, d.month)
        if ym != last_month:
            last_month = ym
            contributed += monthly_usd
            if prev_on:
                invested += monthly_usd
            else:
                cash += monthly_usd
        if on and not prev_on and cash > 0:
            invested += cash
            last_deploy = (d, cash)
            cash = 0.0
        prev_on = on
    return {"pile": cash, "invested": invested, "contributed": contributed,
            "last_deploy": last_deploy}


def first_weekday_of_month(day):
    """True on the first Mon–Fri of the calendar month (the buy day)."""
    d = day.replace(day=1)
    while d.weekday() >= 5:
        d += datetime.timedelta(days=1)
    return day == d


def debt_line(debt, today):
    """-> one line for the debt countdown, from crash_plan.json "debt"."""
    target = datetime.date.fromisoformat(debt.get("target", "2026-12-31"))
    bal = debt.get("balance_sgd")
    days = (target - today).days
    if bal is None:
        return (f"🧾 <b>Debt:</b> {days} days to {target:%d %b} — set your "
                "balance in crash_plan.json to track it")
    if bal <= 0:
        return "🧾 <b>Debt: ZERO</b> 🎉 — monthly money now flows to the piles"
    weeks = max(days / 7, 1 / 7)
    asof = debt.get("as_of")
    return (f"🧾 <b>Debt:</b> S${bal:,.0f} left"
            + (f" (as of {asof})" if asof else "")
            + f" · {max(days, 0)} days to {target:%d %b} · "
            f"≈S${bal / weeks:,.0f}/week to make it")


# -------------------------------------------------------------- render ----
SHORT = {"🚨": "🚨 sell rule fired", "🔴": "🔴 consider selling",
         "🟢": "🟢 hold", "🟡": "🟡 hold, watch", "⚪": "⚪ no thesis yet"}


def _where(s):
    """-> '-36%' style distance from the peak (series of (date, close))."""
    if not s:
        return "price n/a"
    out = f"{(s[-1][1] / max(p for _, p in s) - 1) * 100:+.0f}%"
    return out + (f" since listing" if len(s) < 250 else "")


def _deep(today, scores):
    """Full thesis + signals: Mondays, and the morning after a fresh
    monthly check (owner 2026-12-01: the daily digest was too wordy)."""
    if today.weekday() == 0:
        return True
    try:
        d = (today - datetime.date.fromisoformat(scores["checked"])).days
        return 0 <= d <= 1
    except (TypeError, KeyError, ValueError):
        return False


def render(today, legs, plan, sat_prices=None, scores=None, sig_lines=None,
           alert_lines=None, reads=None, deep=None, dips=None):
    """Pure. ACTIONS FIRST (owner 2026-12-01: "too many words, not clear
    what I need to do"): what to do today, what to decide, what to set up;
    then one line per index and per stock; the full thesis and signal
    detail only on `deep` days (Mondays / after a monthly check).
    `legs` = [(sym, name, fund, meter_dict, pile_dict|None)];
    `sat_prices` = {ticker: series|None}; `reads` = signals.read_all();
    `dips` = {ticker: dip()|None} for crash_plan.json "dips"."""
    e = lambda x: html.escape(str(x), quote=False)
    sats = plan.get("satellite") or {}
    if deep is None:
        deep = _deep(today, scores)
    monthly = plan.get("monthly_usd")
    started = plan.get("start") and today >= datetime.date.fromisoformat(plan["start"])

    # 🛒 sheet: trigger day (deploy the pile) and/or the monthly buy day.
    # The deploy instruction repeats for a week after the zone opens, so one
    # missed run (or a weekend) can't swallow it.
    sheet = []
    for sym, name, fund, m, p in legs:
        ld = p and p.get("last_deploy")
        if (started and m["on"] and ld and ld[0] == m["since"]
                and (today - m["since"]).days <= 7):
            sheet.append(f"🔔 {e(name)} hit −10% on {m['since']:%d %b}: BUY "
                         f"US${ld[1]:,.0f} {e(fund)} (the whole {e(name)} "
                         "pile) if you haven't yet")
    if monthly and started and first_weekday_of_month(today):
        for sym, name, fund, m, p in legs:
            amt = monthly * plan["split"][sym]
            sheet.append(f"BUY US${amt:,.0f} {e(fund)} ({e(name)} zone open)"
                         if m["on"] else
                         f"ADD US${amt:,.0f} to the {e(name)} cash pile (zone closed)")

    watch = plan.get("dips") or {}
    dips = dips or {}
    dip_alerts = []
    for tk, c in watch.items():
        r = dips.get(tk)
        if r and r["new"]:
            cap, m = c.get("cap_sgd"), r.get("money")
            if not c.get("amount_sgd") or not m:
                do = "No amount set, so decide one before buying"
            elif m["buy"] <= 0:
                do = f"Your S${cap:,.0f} cap is used up: don't buy"
            else:
                do = f"👉 <b>Buy S${m['buy']:,.0f} now</b>"
                if m["hold"]:
                    do += (f", hold S${m['hold']:,.0f} until Danny's next "
                           "breakout signal")
                if m["capped"]:
                    do += " (trimmed: this reaches your cap)"
            dip_alerts.append(
                f"📉 <b>{e(c['name'])}: BUY level "
                + " and ".join(f"{x}%" for x in r["new"])
                + f" hit</b> (now {r['dd'] * 100:.1f}% from its high). {do}"
                + (f". Cap S${cap:,.0f}" if cap else " (no cap set)")
                + f". Next level {r['next']}%.")
            if signals is not None:
                dip_alerts.append("  " + e(signals.danny_check(
                    (reads or {}).get(tk), c.get("danny_split"))))
        m = (r or {}).get("money")
        if m and m["release"]:
            dip_alerts.append(
                f"🔓 <b>{e(c['name'])}: Danny's breakout signal fired</b> on "
                f"{m['rel_date']:%a %d %b}. 👉 <b>Buy the held "
                f"S${m['release']:,.0f}</b> if you haven't yet.")

    verdicts = {}
    for tk in sats:
        st = ((scores or {}).get("stocks") or {}).get(tk)
        verdicts[tk] = thesis_check.score(st) if st else None

    lines = [f"🎯 <b>{today:%a %d %b}</b>"]
    if sheet:
        lines += ["👉 <b>DO TODAY</b>"] + [f"· {s}" for s in sheet]
    lines += dip_alerts                 # 📉 a dip trigger was just crossed
    lines += alert_lines or []          # 🚨 best signal fired
    if not sheet and not alert_lines and not dip_alerts:
        why = ""
        if any(m["on"] for *_, m, _ in legs) and not started:
            why = (f" — buy zones are open, but your plan starts {e(plan['start'])}"
                   if monthly else
                   " — buy zones are open; set your monthly amount to get orders")
        lines.append(f"👉 <b>Nothing to buy or sell today</b>{why}")
    fired = [e(sats[tk].get("name", tk)) for tk, r in verdicts.items()
             if r and r["met"]]
    red = [e(sats[tk].get("name", tk)) for tk, r in verdicts.items()
           if r and not r["met"] and r["verdict"].startswith("🔴")
           and not sats[tk].get("hold")]
    # conviction holds (owner 2026-12-01: AMZN/ANT, 3–5 years, no sell
    # rules): a red month is a note, never a hold-or-sell prompt
    held_red = [e(sats[tk].get("name", tk)) for tk, r in verdicts.items()
                if r and r["verdict"].startswith("🔴") and sats[tk].get("hold")]
    if fired:
        lines.append(f"🚨 <b>Sell rule fired: {', '.join(fired)}</b> — sell, "
                     "unless you can say why not")
    if red:
        lines.append(f"⚠️ <b>Decide: hold or sell {', '.join(red)}?</b> "
                     "Checker says 🔴 consider selling — "
                     + ("reasons below" if deep else "reasons on Monday"))
    if held_red:
        lines.append(f"ℹ️ <i>{', '.join(held_red)}: risks scored high this month "
                     "— conviction hold, nothing to do</i>")
    setup = []
    if legs and not monthly:
        setup.append("monthly amount")
    if (plan.get("debt") or {}).get("balance_sgd") is None:
        setup.append("debt balance")
    setup += [f"{e(sats[tk].get('name', tk))} thesis" for tk, r in verdicts.items()
              if r and r["bull"] is None]
    if any(not c.get("amount_sgd") or not c.get("cap_sgd") for c in watch.values()):
        setup.append("dip amounts and caps")
    if setup:
        lines.append("✍️ <i>Still to set (crash_plan.json): "
                     + " · ".join(setup) + "</i>")

    if legs:
        lines += ["", "<b>Index</b> — your −10% rule"]
    for sym, name, fund, m, _ in legs:
        state = ("buy zone ON" if m["on"] else
                 f"zone at −10% ({(m['dd'] - ZONE) * 100:.1f} pts away)")
        lines.append(f"{'🟩' if m['on'] else '⬜'} {e(name)} "
                     f"{m['dd'] * 100:+.1f}% · {state}")
    if monthly and started:
        tot = sum(p["pile"] for *_, p in legs if p)
        lines.append(f"💰 Cash waiting: US${tot:,.0f}")
    bal = (plan.get("debt") or {}).get("balance_sgd")
    if bal is not None:
        lines.append(debt_line(plan.get("debt") or {}, today))

    if watch:
        lines += ["", "<b>Dip ladder</b> — buy at −10%, then every 5% lower"]
        for tk, c in watch.items():
            r = dips.get(tk)
            if not r:
                lines.append(f"❔ {e(c['name'])} price unavailable today")
                continue
            lines.append(
                f"{'🟩' if r['dd'] <= ZONE + EPS else '⬜'} {e(c['name'])} {r['dd'] * 100:+.1f}% · "
                + (f"hit down to {r['hit'][-1]}% · next buy {r['next']}%"
                   if r["hit"] else f"first buy {r['next']}%")
                + (f" · S${r['money']['held']:,.0f} held"
                   if (r.get("money") or {}).get("held") else "")
                + (" · " + e(signals.danny_short(reads.get(tk)))
                   if reads is not None and signals is not None else ""))

    if sats:
        lines += ["", "<b>Your stocks</b>"]
        for tk, c in sats.items():
            r = verdicts.get(tk)
            v = SHORT.get(r["verdict"][:1], r["verdict"]) if r else "❔ not checked yet"
            icon, _, word = v.partition(" ")
            sig = ""
            if reads is not None and signals is not None:
                sig = " · " + e(signals.tag(reads.get(tk)))
            lines.append(f"{icon} <b>{e(c.get('name', tk))}</b> "
                         f"{_where((sat_prices or {}).get(tk))} · {word}{sig}")

    if deep:
        lines += satellite_block(sats, sat_prices or {}, scores=scores,
                                 today=today)
        lines += sig_lines or []
        lines.append("<i>the ladder is your own rule, not a tested edge. Never "
                     "with borrowed money.</i>" if not legs else
                     "<i>not an edge: tested ≈1% behind plain monthly buying "
                     "(worst decade −7%) — the price of the discipline. Never "
                     "with borrowed money.</i>")
    else:
        lines.append("<i>Full reasons, thesis and signals: every Monday.</i>")
    return "\n".join(lines)


def satellite_block(sats, prices, esc=lambda x: html.escape(str(x), quote=False),
                    scores=None, today=None):
    """Pure. The daily thesis reminder. `sats` = crash_plan.json "satellite"
    ({ticker: {name, thesis[], breaks_if[]}}); `prices` = {ticker: series or
    None}. Distance from peak is INFORMATION ONLY here; the owner's
    dip levels live in the separate dip ladder. Why they stay small and capped: waiting for single-name dips lost to scheduled buying every time
    the old repo tested it (archive/BACKTEST_RESULTS §5f/§17/§30), and a
    single company, unlike the index, can fall and never come back."""
    if not sats:
        return []
    out = ["", "📌 <b>WHY — this month's check</b> (sell only if the thesis "
           "breaks, never because the price dropped)"]
    for tk, c in sats.items():
        s = prices.get(tk)
        if s:
            peak = max(p for _, p in s)
            where = f"{(s[-1][1] / peak - 1) * 100:+.0f}% from its peak"
            if len(s) < 250:                  # under a year of history
                where += f" since listing ({s[0][0]:%d %b %Y})"
        else:
            where = "price unavailable today"
        out.append(f"<b>{esc(c.get('name', tk))}</b> ({esc(tk)}) · {esc(where)}")
        sl = thesis_check.line_for(tk, scores, today) if today else None
        if sl:
            out.append(sl)
            if c.get("conflict_note"):
                out.append(f"  <i>⚖ {esc(c['conflict_note'])}</i>")
        if c.get("breaks_if"):
            out.append("  ✗ <i>sell if: "
                       + esc(" · ".join(c["breaks_if"])) + "</i>")
        n_t, n_b = len(c.get("thesis", [])), len(c.get("bear_case", []))
        if n_t or n_b:
            out.append(f"  <i>({n_t} reasons to own · {n_b} risks — full text "
                       "in crash_plan.json)</i>")
    return out


def signal_lines(sats, today=None, scores=None, extra=None):
    """-> (🚨 headline lines for the top, the 📡 block). Never raises: a
    failure is one warning line in the block and no headline. `extra` = names
    read and listed but never 🚨-alerted (HYPE: the breakout tests were on
    stocks, and its buys come from the dip ladder)."""
    if not sats:
        return [], [], None
    if signals is None:
        return [], ["", f"📡 signals unavailable today (engine import failed: "
                    f"{html.escape(type(SIGNALS_ERR).__name__, quote=False)})"], None
    try:
        shown = {**sats, **{k: v for k, v in (extra or {}).items() if k not in sats}}
        reads = signals.read_all(shown, today=today)
        sell = {tk for tk, st in ((scores or {}).get("stocks") or {}).items()
                if thesis_check.score(st)["met"]}
        return (signals.alerts(sats, reads, sell, today,
                               signals.load_expectations()),
                signals.block(shown, reads, today), reads)
    except Exception as e:                        # noqa: BLE001
        return [], ["", f"📡 signals unavailable today "
                    f"({html.escape(type(e).__name__, quote=False)})"], None


def load_plan(path=PLAN_FILE):
    with open(path) as f:
        return json.load(f)


TG_LIMIT = 4000                   # Telegram rejects > 4096 chars; margin


def chunks(text, limit=TG_LIMIT):
    """Pure. Split at section breaks (blank lines), then at line breaks, so
    no part exceeds `limit` and no HTML tag is cut (every tag opens and
    closes on one line). A single over-long line is hard-cut as a last
    resort. Joining the parts with the separators they lost = the text."""
    pieces = []                                   # (separator before, text)
    for si, sec in enumerate(text.split("\n\n")):
        lead = "\n\n" if si else ""
        if len(sec) <= limit:
            pieces.append((lead, sec))
            continue
        for li, ln in enumerate(sec.split("\n")):
            cuts = [ln[i:i + limit] for i in range(0, len(ln), limit)] or [""]
            for ci, c in enumerate(cuts):
                pieces.append((lead if li == ci == 0 else "\n" if ci == 0 else "", c))
    parts, cur = [], None
    for sep, pc in pieces:
        if cur is not None and len(cur) + len(sep) + len(pc) <= limit:
            cur += sep + pc
        else:
            if cur is not None:
                parts.append(cur)
            cur = pc
    if cur:
        parts.append(cur)
    return parts


def send(text):
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        print(text)
        print("\n[no TELEGRAM_* env — printed only]")
        return
    url = f"https://api.telegram.org/bot{tok}/sendMessage"
    parts = chunks(text)
    for part in parts:
        body = urllib.parse.urlencode({"chat_id": chat, "text": part,
                                       "parse_mode": "HTML"}).encode()
        urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=20)
    print(f"[sent to Telegram in {len(parts)} part(s)]")


def main(today=None):
    today = today or (datetime.datetime.now(datetime.timezone.utc)
                      + datetime.timedelta(hours=8)).date()   # SGT
    plan = load_plan()
    legs, errors, series = [], [], {}
    start = (datetime.date.fromisoformat(plan["start"])
             if plan.get("start") else None)
    for sym, name, fund in LEGS:
        if sym not in (plan.get("split") or {}):  # not on the cash-pile rule
            continue
        try:
            s = fetch(sym)
            series[sym] = s
        except Exception as e:                    # noqa: BLE001
            errors.append(str(e))
            continue
        p = (pile(s, start, plan["monthly_usd"] * plan["split"][sym])
             if plan.get("monthly_usd") and start else None)
        legs.append((sym, name, fund, meter(s), p))
    # satellite prices are context only: a failed fetch prints "price
    # unavailable" on that name and never blocks the message
    sat_prices = {}
    for tk, c in (plan.get("satellite") or {}).items():
        try:
            sat_prices[tk] = fetch(c.get("yahoo", tk), tries=2, min_bars=1)
        except Exception:                         # noqa: BLE001
            sat_prices[tk] = None
    # satellites + index legs the owner also wants read (crash_plan.json
    # "signals_also": QQQ) — info beside the −10% rule, never instead of it
    scores = thesis_check.load_scores()
    # 📉 dip ladder: fail-soft, a missing price prints as unavailable
    dips = {}
    for tk, c in (plan.get("dips") or {}).items():
        try:
            s = sat_prices.get(tk) or fetch(c["yahoo"], tries=2, min_bars=1)
            dips[tk] = dip(s, today)
        except Exception as e:                    # noqa: BLE001
            print(f"[dips] {tk}: {type(e).__name__}: {e}")
            dips[tk] = None
    alert_lines, sig_lines, reads = signal_lines(
        {**(plan.get("satellite") or {}), **(plan.get("signals_also") or {})},
        today, scores, extra=plan.get("dips"))
    # what to buy / hold / release on each ladder name (Danny split)
    if plan.get("dips_start"):
        start = datetime.date.fromisoformat(plan["dips_start"])
        for tk, c in (plan.get("dips") or {}).items():
            if not dips.get(tk):
                continue
            r, good, events = (reads or {}).get(tk), lambda d: False, []
            if c.get("danny_split") and signals is not None:
                try:
                    days = [d for d, _ in dips[tk]["all"] if d >= start]
                    good, events = signals.split_inputs(tk, r, days)
                except Exception as e:            # noqa: BLE001 - half + hold
                    print(f"[dips] {tk} Danny split: {type(e).__name__}: {e}")
            dips[tk]["money"] = dip_money(dips[tk]["all"], c, start, today,
                                          good, events)
    if errors:
        msg = ("⚠️ <b>CRASH METER FAILED TODAY</b> — price data unavailable: "
               + html.escape("; ".join(errors), quote=False)
               + "\nCheck the S&P/Nasdaq yourself before any buy.")
        if legs:
            msg += "\n\n" + render(today, legs, plan, sat_prices, scores,
                                     sig_lines, alert_lines, reads,
                                     dips=dips)
        send(msg)
        raise SystemExit(1)
    send(render(today, legs, plan, sat_prices, scores, sig_lines, alert_lines,
                reads, dips=dips))


if __name__ == "__main__":
    main()

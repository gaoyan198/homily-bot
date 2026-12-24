# homily-bot → crash meter

Since 2026-11-26 this repo runs one simple rule for new money:

1. Buy only two index funds: **CSPX** (S&P 500) and **XNAS** (Nasdaq-100).
   Both are Ireland-domiciled, so you pay less dividend tax and avoid US estate tax.
2. Monthly money **waits in interest-bearing cash**.
3. When an index closes **10%+ below its all-time high**, its **buy zone
   opens**. That leg's whole cash pile goes in, and every monthly amount after
   that is invested on arrival until the index makes a new all-time high.
4. **Never with borrowed money.**

Beside that (owner 2026-12-24): S$600 Amazon + S$600 Anthropic are bought automatically
every month and go up once the debt is cleared (June 2027). Extra money buys dips in the
Nasdaq-100, Amazon, Anthropic and HYPE on the 📉 dip ladder below. The Nasdaq-100 has
therefore left the cash-pile rule above, which now covers the S&P 500 only.

Every morning Monday–Saturday at ~08:41 SGT (a Claude cloud routine pushes `heartbeat.txt`, which starts the run; GitHub's own timer is only an 11:17 backup, and a guard sends at most one per day; so every US trading day's close reaches you
the next morning), `crash_bot.py` sends one Telegram message, ACTIONS FIRST (owner 2026-12-01: "too many words, not
clear what I need to do"): 👉 what to do today · ⚠️ what to decide (🚨/🔴 verdicts) ·
✍️ what's still to set up, then one line per index and per stock. The full reasons and
signal detail below are added only on **Mondays** and the morning after a monthly check
(split into parts past Telegram's 4,096-character limit):

- 🚨 **best signal** (top line, only when it fires): a ⤴ breakout+🐳 or a 🕳⤴ volatility-hole breakout (Danny's signal; V5 2026-12-01: small edge, +0.6 pts) on any signal name — not the whale-dip, which tested no better than any day (SIGNAL_BACKTEST.md).
  Each alert says what to do (this month's planned buy if it isn't in yet, never extra
  money, never wait; S&P/Nasdaq defer to the −10% rule; a fired sell rule blocks the
  buy) and what to expect afterwards: base rates from 10 years of past breakouts
  (`signal_expectations.json`, refreshed by `python3 signal_expectations.py`, e.g.
  once a year): how often it dips first, typical and 1-in-10 worst dips, results
  at 1 and 3 months, and what a dud looked like
  in the last 3 sessions, the best-tested entry, so you can line up that month's buy.
  It says so if that stock's own sell rule has fired.
- 🎯 **deal meter**: how far each index is from its peak, and whether its zone is open
- 💰 **cash pile**: what should be waiting, per index, if you followed every sheet
- 🧾 **debt countdown**: what's left to repay before 30 Jun 2027
- 📉 **dip ladder** (owner 2026-12-24): Nasdaq-100, Amazon, Anthropic and HYPE
  (Hyperliquid) all work the same way: buy at 10% below the all-time high (highest close),
  then again at −15%, −20%, −25%, −30% and so on. Each level alerts once (repeated for up
  to 3 days); a bounce never repeats a level, and a new all-time high resets the ladder.
  S$200 a level; caps S$1,800 per name, S$1,000 for HYPE. The bot can't see your accounts:
  it assumes you followed every alert since `dips_start`. The ladder itself is untested.
- ✂️ **the Danny split** (owner 2026-12-24): the Nasdaq-100 always gets the full amount. On
  Amazon, Anthropic and HYPE, if his read on the day a level hits is ⭐ buy zone or 🔵
  turning up, buy it all; otherwise buy half and hold half until his next breakout signal
  (⤴ breakout+🐳 or 🕳⤴ vol-hole), when a 🔓 line says to buy the held money. The nearest
  test (archive/BACKTEST_RESULTS.md §55, adding in stages) cost about 2–7% on average and
  softened the worst cases, so this is insurance, not extra return. On HYPE his signals
  are untested, and Anthropic is always half/half until it has 75 trading days (~March 2027).
- 🧭 **Danny's checks on the ladder** (owner 2026-12-24): each ladder line carries his read,
  and a level alert lists his checks in his order: monthly trend → weekly trend → is the
  price at a chip-support shelf → are whales buying the dip. His checks can hold back half a
  buy but never block a level, because he pauses in a broken trend and that is where
  a deep ladder buys. His other rules: signals time adds, never sales; add at support, not in
  the air between shelves; ignore the daily candle colour. Left out because our own tests
  found no edge: the descending ribbon, the red-candle ignition and the confirmation ladder
  (archive/BACKTEST_RESULTS.md §52, §54, §55). HYPE gets the read but no 🚨 breakout alert:
  those tests were on stocks.
- 📌 **why you own them**: your thesis for each satellite stock (SK hynix, Amazon,
  Palantir, Anthropic), its distance from its peak (information only), and what
  would break the thesis. Sell only if the thesis breaks, never because the price dropped.
- 🔁 **weekly sell-rule check**: a second cloud agent (Sonnet, Mondays 06:00 SGT) re-judges
  ONLY your sell conditions (`breaks_if`) into `sell_watch.json` — e.g. "Chris Camillo
  sells out of Amazon" — so a fired rule shows within a week, not a month. Newer weekly
  rows replace the monthly ones; the line says "sell rule re-checked <date>".
- 🧪 **monthly verdict**: a cloud agent (Opus, on the 28th) judges every thesis point
  (holding/mixed/weakening), every bear-case risk (happening/partly/not happening) and
  every sell condition, with sources. The code then turns those judgments into a bull
  score, a bear score and a verdict: 🚨 SELL (your sell rule fired) · 🔴 CONSIDER SELLING
  (bull ≤3, or bear ≥7 and above bull) · 🟢 HOLD (bull ≥6, bear ≤4) · 🟡 HOLD, WATCH CLOSELY. Information,
  not advice: you decide.
- 📡 **Danny + whale signals** (`signals.py`, reinstated 2026-11-30): the original
  Danny-bot states (⭐ ACCUMULATE · 🟢 HOLD · 🟡 PULLBACK · 🔵 BOTTOMING · ⚪ CAUTION),
  the add zone, the 🐳 whale-accumulation footprint, and ⤴ breakout+🐳 (first close
  above the overhead resistance shelf with 🐳 in the last two weeks — the best-tested
  entry, shown on the day and dated for 10 sessions after), for the satellite stocks
  only. The engine is the archived one, unchanged. SK hynix reads off its Korean
  listing (000660.KS) because the US ADR only started trading in July 2026. QQQ (the
  Nasdaq-100 you crash-buy) gets the signals too, via `signals_also`, with no thesis
  check; the −10% rule still decides its buys. SPY (the S&P 500 you crash-buy as CSPX) likewise. Anthropic
  shows "too new" until it has 75 trading days (~March 2027). Information, not orders:
  the old tests never found these beating buying on a schedule.
- 🛒 **today's orders**: on the first weekday of the month, and for a week after a zone opens

## Your settings: `crash_plan.json`

| field | meaning |
|---|---|
| `monthly_usd` | new money per month once the debt is gone (S&P 500 cash-pile rule) |
| `start` | first month the rule runs (now 2027-07-01, after the debt) |
| `split` | share per index under the cash-pile rule (S&P 500 only since 2026-12-24) |
| `debt.balance_sgd` / `as_of` | what's left to repay; update it when you pay some off |
| `dips` | per name: `amount_sgd` at each level, `cap_sgd` in total, `danny_split` on/off |
| `dips_start` | levels hit before this date don't count |
| `satellite` | per stock: `thesis` (printed daily) and `breaks_if` (your sell conditions), in your own words; optional `signal_tape` = read the signals off a longer-listed twin |

## Honesty

`crash_backtest.py` tested this exact rule against plain monthly buying, on
1999→2026 data with dividends included and the rules written down before the run.
**Plain monthly buying won in most ten-year periods.** The gap was small:

- **S&P, full history:** $5.73 vs $5.79 per $1.
- **S&P, worst decade (2012–2022):** about 7% behind.
- **Nasdaq, full history:** about 0.3% behind.

So the rule is not an edge. It's a cheap way to stay disciplined and out of stock-picking, and stock-picking cost about 34% in 2026.

## Files

| file | job |
|---|---|
| `crash_bot.py` | the bot (stdlib only, no state; everything recomputed each run) |
| `crash_validate.py` | offline self-test; a red test means no message goes out |
| `thesis_check.py` | the monthly thesis check's contract: `--prompt` (lines to judge), `--verify` (strict schema); the score is computed here, not by the agent |
| `thesis_scores.json` | the latest monthly check (written by the cloud routine on the 28th) |
| `sell_watch.json` | the latest weekly sell-rule check (`--prompt-sells` / `--verify-sells`) |
| `crash_backtest.py` | the test above, reproducible: `python3 crash_backtest.py` |
| `.github/workflows/crash-daily.yml` | the weekday schedule |
| `archive/` | the old stock-picking system, frozen but still runnable: `cd archive && python3 homily_validate.py` |

Run it locally: `python3 crash_bot.py` (it prints instead of sending when no Telegram env is set).

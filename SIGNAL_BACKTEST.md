# Best-signal backtest — 2026-11-30

Rules frozen and committed (0564545) before the first run; script
`signal_backtest.py`, raw output `signal_backtest_results.txt`. 10 years of
Yahoo daily data to 2026-11-30, the live bot's exact signal code, entry at the
next day's close (the morning after the alert).

## Plain answer

- **⤴ breakout+🐳 is a real, if modest, better entry.** Over 3 months it beat
  an ordinary day by +1.6 pts on the old bot list and by **+4.6 pts on the 2021
  hype stocks, including the ones that crashed**.
- **🐳 whale-dip is not.** +0.4 pts on the old list and **−2.5 pts on the 2021
  hype stocks**: on names that keep falling, the whales absorbing the dip were
  wrong more often than right. Over 6 months it was −6.8 pts there. This
  reverses the old 5-year study (§5h, +1.4 pts), which entered same-day, used a
  shorter window and pooled both lists.
- **Weighting them equally makes the alert worse than an ordinary day** on the
  control list (−1.2 pts). The pre-registered verdict is that the breakout is the
  stronger signal in both lists; the code doesn't re-weight on its own, so this is
  the owner's call.
- **Using either signal to pick the day inside the month cost money**: −0.1% of
  end value on the hype list, −1.3% on the old list, −0.8% on your four names, vs
  simply buying on the first trading day. Small, but a cost, not a gain. A signal
  arrived in only about half of all months; in the rest the money waited until
  month-end, and waiting in a rising market costs.

## Numbers (forward 60 sessions, mean)

| | old list (36, hindsight) | 2021 hype (22, THE judge) | yours (4) |
|---|---|---|---|
| any day | +9.2% | +2.9% | +8.9% |
| either signal | +10.2% | +1.8% | +6.4% |
| ⤴ breakout+🐳 | **+10.8%** | **+7.5%** | +7.0% |
| 🐳 whale-dip | +9.7% | +0.4% | +6.3% |
| pick-the-day vs 1st of month (end value) | −1.33% | −0.12% | −0.78% |

## Verdicts (as pre-registered)

- V1 entry: EITHER signal is **no better than any day** (B −1.15 pts).
- V2 equal weight: **breakout is stronger in both universes** (BRK−WD: A +1.15,
  B +7.16 pts) → reported to the owner; no automatic change.
- V3 schedule: picking the day **costs** (A −1.33%, B −0.12%).

## Limits

No dividends (same for every arm). The old list is hindsight-biased; the 2021
hype list is the honest control. Day-rows cluster (episodes printed). Your four
names are an anecdote. Anthropic has too little history to test.

## Follow-up V4 — breakout only vs buying on a fixed or random day (2026-11-30)

Pre-registered separately (5bd2fab) after the owner switched the alert to
breakout-only. Question: does waiting for a ⤴ breakout+🐳 inside each month beat
buying on the 1st, or on a random day of the month?

| | buy on the 1st | random day | wait for breakout (else month-end) | breakout came in |
|---|---|---|---|---|
| old list (36) | 3.993 | 3.956 | 3.938 (−1.39% / −0.46%) | 42% of months |
| 2021 hype (22) | 1.082 | 1.082 | 1.080 (−0.20% / −0.18%) | 24% of months |
| yours (4) | 5.462 | 5.426 | 5.415 (−0.87% / −0.20%) | 39% of months |

**Verdict V4: waiting for a breakout COSTS.** The breakout day itself is a better
entry than an average day (V1 table), but it arrives in only a quarter to under half
of months; in the rest the money sits until month-end, and that waiting gives back
more than the good days earn. As a monthly buying rule, plain DCA wins, narrowly.

## Follow-up V5 — Danny's volatility-hole breakout (2026-12-01)

Owner: "add back the volatility hole breakout signal". Pre-registered in 55d9880
before the first run, with the shipping rule frozen: it joins the 🚨 alert only if
it is a better entry in both lists AND waiting for it does not cost. Event = the
first close above an in-force volatility hole's upper boundary (the archived
engine's `find_hole`, unchanged).

| | 3-month return after the event vs any day | wait for one inside the month vs buy on the 1st / random day | came in |
|---|---|---|---|
| old list (36) | +9.9% vs +9.2% (**+0.68 pts**) | −0.98% / −0.02% | 43% of months |
| 2021 hype (22) | +3.5% vs +2.9% (**+0.60 pts**) | +0.16% / +0.18% | 41% of months |
| yours (4) | +9.1% vs +8.9% (+0.20 pts) | −1.31% / −0.63% | 42% of months |

**Verdict V5a: a better entry** (small: less than half the ⤴ breakout's +1.6 pts).
**V5b: waiting for one is a wash.** Under the frozen rule it **joins the 🚨 alert**,
with the same actions (this month's planned buy, no extra money, don't wait). Danny's
"bottoming" version (hole formed after a decline) was weaker on the hype list
(−1.08 pts) — reported, not used.

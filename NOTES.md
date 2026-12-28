# Notes: hourly SOL/USDC paper trading

## Scoring map (from the kit)

- Ranked by net PnL on the final 72h window (3 UTC days from the deadline,
  recorded after entries close, so it cannot be fitted). Practice/dev window:
  136 hourly bars, 7 symbols (FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF),
  $10,000 paper capital. Top 500 on the practice board reach the final.
- Prize only if net PnL beats the equal-weight buy-and-hold baseline; top 5
  share $2.04. House bots hold any paid place they take.
- Guardrails: at least 8 trades, max drawdown at most 25%, else the entry
  ranks below every entry that meets them.
- Caps: 25% max weight per symbol, 10 open positions, 16 orders/bar, long
  only, no leverage. Orders decided on bar k fill at bar k+1's open.
- Costs: 10 bps fee + 5 bps slippage per side, plus pool-depth impact
  (depths are millions of USDC, so impact on a <=$2,500 order is <3 bps).
- Two executions must agree byte for byte: fully deterministic, no clock,
  network, environment or unseeded randomness.

Design consequences: full investment needs exactly four names at the cap;
beating buy-and-hold needs upside participation in a rally (concentration +
early entry) and cash in a downtrend (breadth-gated gross), while turnover
must stay low because a full rotation costs about 30 bps of equity.

## Method (no tuning on the full sample)

Candidates were compared on: the full dev window, two cold-start halves,
six cold-start rolling 72h windows (the final's length), doubled costs, and
80-path 12h block-bootstrap 72h paths under four drift scenarios (down,
raw dev drift, flat, up), preserving cross-asset correlation (0.71-1.00
with SOL; JITOSOL is effectively SOL). Dev is one falling path (buy-and-hold
-8.59%), so dev-only winners were distrusted.

Rejected, with reasons:

- Pure 18h momentum top-4: best on dev (+1.17%) but a cliff in parameter
  space (12-16h lookbacks lose about 11% on dev; the result hinges on one
  entry episode) and it captures little upside in bootstrap rallies
  (beats buy-and-hold in only 6% of up-drift paths).
- Pure 24h mean reversion (buy the four biggest losers): +4.17% on dev but
  -2.78% in the second half, worse than buy-and-hold there; regime-specific.
- Always-invested rotation / buy-and-hold-plus tilt: best in rallies
  (beats buy-and-hold in 34-42% of up paths) but -11.5% on dev, worse than
  buy-and-hold, and poor in down-drift bootstrap; also risks the practice cut.
- 6h rebalancing: turnover 5.8-12x, costs and bounce-chasing erase the edge.
- Trend-only (SMA cross) and no-initial-position variants: similar or worse
  means in every bootstrap scenario than the chosen design.

Chosen: ensemble score (volatility-normalised 6/12/24h momentum + 24h-mean
trend gap), breadth-tiered gross (100/60/30/0%), top-4 at the 25% cap,
20%-of-gross idiosyncratic-dip sleeve, 50% equal-weight initial position,
12h rebalance, 4% no-trade band, rank hysteresis, sell leg before buy leg
(sell proceeds do not fund same-reply buys), tiny probe round trips if
fills are under 12 by bar 36 so the 8-trade guardrail cannot fail.
Initial gross 50% (not 0/100%) was the robust middle: 0% forfeits rally
participation, 100% doubles early drawdown in down paths.

## Numbers (protocol backtest, backtest.py; 15 bps/side unless stated)

Dev window, 136 bars, cold start:

| strategy | return | PnL on $10k | trades | turnover | max DD |
|---|---|---|---|---|---|
| this bot | -2.46% | -$246 | 41 | 4.6x | 2.46% |
| buy-and-hold | -8.59% | -$859 | 7 | 1.0x | 10.9% |
| cash | 0.00% | $0 | 0 | 0 | 0% (fails trade guardrail) |

- Cold-start halves: -2.03% / -2.47% (buy-and-hold -6.49% / -2.35%).
- Cold-start rolling 72h windows: -2.13, -4.59, +3.88, -0.25, -0.95, -0.85%
  (mean -0.82%, median -0.90%; buy-and-hold mean -2.73%, worst -6.75%).
- Costs: 0 bps/side -1.63%; doubled (30 bps/side) -3.29%. Cost drag at the
  real rate is about 0.83% of capital over 136 bars.
- Block bootstrap (80 paths/scenario, mean return; share beating
  buy-and-hold): down -2.13% (96%), raw drift -2.29% (62%), flat +2.15%
  (22%), up +7.06% (16%), against buy-and-hold means of -11.35, -4.82,
  +3.64, +9.70%. Honest read: this design is built to win the down/flat
  final and stay respectable in a rally; a strong straight-line rally is
  where buy-and-hold-plus entries would beat it.
- Determinism: five consecutive protocol runs identical after removing a
  set-iteration-order dependence in the hysteresis loop.
- grade-local could not run in this environment (no Docker, no Python
  3.13 on PATH); the kit verified and the bot was tested end to end through
  the real protocol with backtest.py instead. Re-run grade-local where
  Docker/Python 3.13 exists before submitting.

## Self-score against the rubric

- Guardrails: trades 41 on dev, probe insurance for cash windows, drawdown
  2.46% vs 25% cap. 5/5.
- Beat buy-and-hold: +6.1 pts on dev, 62-96% of down/raw bootstrap paths,
  weak (16-22%) in rallies. 3.5/5.
- Top-1 potential: concentration at the cap plus dip sleeve gives upside
  convexity; no leverage/shorts exist to do better in a crash. 3.5/5.
- Robustness: ensemble horizons, tiered gross, band + hysteresis, no
  parameter cliff relied upon; sensitivity checks in the build session. 4/5.
- Determinism/compliance: stdlib only, vendored kit shim, paper only. 5/5.

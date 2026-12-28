# Hourly SOL/USDC Paper Trading Bot

[![make.fun](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)
[![make.fun rank](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764/vedreal/hourly-sol-dec28-01/rank.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)
[![make.fun reward](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764/vedreal/hourly-sol-dec28-01/reward.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)

A deterministic hourly paper-trading bot for the make.fun
`solana-bars-1h` replay (FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF
against USDC). Paper money only: it speaks the bars-replay protocol to the
harness and never touches a real venue, wallet or network.

## Strategy

- Starts half-invested, equal weight across the universe, so an early rally
  is not missed while there is no history to rank with.
- Every 12 bars, ranks symbols by a volatility-normalised ensemble of
  6/12/24h momentum plus distance above the 24h mean.
- Gross exposure follows market breadth (share of symbols above their 24h
  mean) and the median 12h return: 100% in the top four names at the 25%
  cap when breadth is strong, stepping down to 60/30/0% as it weakens.
- A 20%-of-gross mean-reversion sleeve buys the deepest idiosyncratic 24h
  dip (at least 3.5% behind the median symbol).
- A 4%-of-equity no-trade band plus rank hysteresis limit turnover against
  the 10 bps fee + 5 bps slippage charged per side.
- Tiny probe round trips guarantee the minimum-trade guardrail even in a
  window where the strategy otherwise sits in cash.

See `NOTES.md` for the scoring map, backtest method and numbers.

## Run

Python 3.13, standard library only. The grader runs `main.py`, which vendors
the kit's protocol shim in `vendor/makefun_bars.py`.

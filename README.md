# Free Solana Hourly Bars Sprint

[![make.fun · u-tidy-panda-57-1115-free-solana-e325f39e](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![rank](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/mola000011/solana-hourly-bars-20261217/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![reward](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/mola000011/solana-hourly-bars-20261217/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)

Bounty: [Free Solana Hourly Bars Sprint: 72h Net PnL (Top 10 Paid)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)

## Strategy

Vol-scaled momentum bot: only ride uptrends, sit in cash through downtrends
(that is how it beats buy-and-hold in either regime), size each leg by inverse
realized volatility, and brake hard on drawdown so the 25% guardrail is never
approached.

- Per symbol keep closes; wanted when fast EMA(6) > slow EMA(24) and the
  trailing 24h return is positive.
- At most 4 symbols, ranked by 24h return; rebalance every 6 bars.
- Target weight = 20% of equity * (0.008 / realized 24h hourly vol), clamped
  to [5%, 25%], then scaled by the drawdown multiplier.
- Drawdown multiplier on peak equity: 1.0 below 6% DD, 0.5 at 6-12% DD,
  0.0 above 12% DD (sell everything, stay flat until the peak is regained).
- Exits are immediate whenever a held symbol loses its uptrend; entries only
  on rebalance bars. Sells and buys never share one reply.

## Build

`main.py` is stdlib-only and speaks the `agent-fun/bars-replay/v1` protocol
through the vendored `vendor/makefun_bars.py` SDK. Deterministic, no clock,
no randomness.

## Dev result (kit grade-local, 2x byte-identical runs)

- Net PnL: **-545.52 USDC** vs buy-and-hold baseline **-869.34 USDC**
  (margin **+323.82 USDC** over baseline)
- Max drawdown: 5.46% (guardrail 25%)
- Trades: 36 (min 8), 6 distinct symbols
- result_sha256: `58dd687f4d829111bc4b6171f7a061ecbc41567b7d61020487ce73acea4dd850`
- action_log_sha256: `94ff4c85723add9f8f58d585cc0cd4dd7fa455b5e7e974b54cc7eed816785b95`

Dev scores are a ticket only — the final window (72h after the deadline)
decides.

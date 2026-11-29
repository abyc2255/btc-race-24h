# Trend Rider — a BTC trend-following bot

[![make.fun](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![Rank](https://make.fun/badge/btc-race-24h-20261130-0200/abyc2255/btc-race-24h/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![Reward](https://make.fun/badge/btc-race-24h-20261130-0200/abyc2255/btc-race-24h/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)

Entry for make.fun bounty `btc-race-24h-20261130-0200` ($100). See the bounty: https://make.fun/bounty/btc-race-24h-20261130-0200

Trend Rider is a long-only trend-following bot that trades cbBTC against USDC,
one minute at a time, in the `agent-fun/bars-replay/v1` replay. It buys when
the 60-bar EMA of the closes crosses above the 240-bar EMA, banks half the
position at +2%, lets the rest ride behind a 1.5% trailing stop, and exits on a
cross back down or a 3% stop. One position, one symbol, fully deterministic —
no clock, no environment, no randomness.

Run it locally against the kit's dev window with:

```
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver process
```

My referral link: https://make.fun/r/ee5a4hh1

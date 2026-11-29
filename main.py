"""Trend Rider — a long-only trend-following bot for the BTC 24h race.

Strategy, in plain words: ride multi-hour uptrends in cbBTC/USDC and sit out
the chop. It watches two exponential moving averages of the 1-minute closes,
a fast one (60 bars) and a slow one (240 bars). When the fast average crosses
above the slow one it buys with (nearly) all of its cash. It sells everything
when the fast average crosses back below the slow one, or when the position
has lost 3% of its cost. Halfway through a good trend it banks half the
position once it is up 2%, and lets the rest ride behind a trailing stop 1.5%
under the highest close since entry, so a long trend pays more than a short
one and a reversal gives the profit back only slowly.

Why this shape: a full round trip costs roughly 40 bps in fees, slippage and
pool impact at full size, while one-minute noise is only about 7 bps, so fast
signals bleed money. A 60/240 cross fires only a few times a day, on moves
big enough to pay the toll. The partial take at +2% banks the common case
(a 2-3% swing that then reverses); the trailing stop keeps the bot in the
rarer 4%+ trend.

Deterministic: float64 EMA math only, seeded from the closes themselves;
no clock, no environment, no randomness. One reply per batch, at most one
order per reply (this contest holds one symbol and at most one position).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
FAST_SPAN = 60
SLOW_SPAN = 240
MAX_SLIPPAGE_BPS = 100
STOP_RATIO = 0.97          # sell everything if the position is worth 97% of cost
TAKE_RATIO = 1.02          # bank half the position once it is worth 102% of cost
TAKE_FRACTION = 0.5        # fraction of the position the partial take sells
TRAIL_RATIO = 0.985        # after the take, sell the rest 1.5% under the peak close


class Ema:
    """One exponential moving average, seeded as the mean of its first span."""

    def __init__(self, span):
        self.span = span
        self.alpha = 2.0 / (span + 1)
        self.warm = []
        self.value = None

    def step(self, close):
        if self.value is not None:
            self.value += self.alpha * (close - self.value)
            return self.value
        self.warm.append(close)
        if len(self.warm) == self.span:
            self.value = sum(self.warm) / self.span
        return self.value


class Trend:
    """The per-symbol trend state: the two EMAs and the position bookkeeping."""

    def __init__(self):
        self.fast = Ema(FAST_SPAN)
        self.slow = Ema(SLOW_SPAN)
        self.gap = None       # fast - slow after the previous bar
        self.peak = None      # highest close since the current entry
        self.took_profit = False

    def push(self, close):
        fast = self.fast.step(close)
        slow = self.slow.step(close)
        previous_gap = self.gap
        self.gap = None if fast is None or slow is None else fast - slow
        return previous_gap, self.gap


trend = Trend()


def on_batch(state, batch):
    if state.warming_up:
        return []
    for bar in batch["bars"]:
        if bar["symbol"] != SYMBOL:
            continue
        previous_gap, gap = trend.push(float(bar["c"]))
        if gap is None:
            continue
        held = state.positions.get(SYMBOL)
        if held is None:
            # Flat: enter on a fresh cross of the fast average above the slow.
            if previous_gap is not None and previous_gap <= 0 < gap:
                room = state.weight_room(SYMBOL)
                spend = min(state.cash, room)
                if spend >= int(state.hello["fees"]["min_notional_quote_units"]):
                    trend.peak = float(bar["c"])
                    trend.took_profit = False
                    return [{
                        "side": "buy",
                        "symbol": SYMBOL,
                        "notional_quote_units": spend,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }]
            return []
        # Holding: keep the peak close since entry up to date.
        close = float(bar["c"])
        if trend.peak is None or close > trend.peak:
            trend.peak = close
        value = state.value(SYMBOL, held.qty)
        cost = held.cost
        if cost <= 0:
            return []
        ratio = value / cost
        orders = []
        remaining_qty = held.qty
        # Bank half once the position is up 2%.
        if not trend.took_profit and ratio >= TAKE_RATIO:
            half = held.qty // 2
            if half > 0:
                orders.append({
                    "side": "sell",
                    "symbol": SYMBOL,
                    "qty": half,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
                remaining_qty -= half
                trend.took_profit = True
        # Exit the rest on a cross back down, the 3% stop, or the trailing stop.
        crossed_down = previous_gap is not None and previous_gap >= 0 and gap < 0
        stopped_out = ratio <= STOP_RATIO
        trailed_out = trend.took_profit and close <= trend.peak * TRAIL_RATIO
        if (crossed_down or stopped_out or trailed_out) and remaining_qty > 0:
            orders.append({
                "side": "sell",
                "symbol": SYMBOL,
                "qty": remaining_qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            # Flat again: drop the finished trade's bookkeeping so the next
            # entry starts clean instead of reusing a stale peak.
            trend.peak = None
            trend.took_profit = False
        return orders
    return []


makefun_bars.run(on_batch)

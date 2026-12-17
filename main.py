"""Vol-scaled momentum bot for the Free Solana Hourly Bars Sprint.

Idea: only ride uptrends, sit in cash through downtrends (that is how it beats
buy-and-hold in either regime), size each leg by inverse realized volatility,
and brake hard on drawdown so the 25% guardrail is never approached.

Rules (all deterministic, stdlib only, no clock / no randomness):
- Per symbol keep closes; fast EMA(6) vs slow EMA(24) + trailing 24h return.
- A symbol is wanted when EMA6 > EMA24 and its 24h return is positive.
- At most 4 symbols, ranked by 24h return; rebalance every 6 bars.
- Target weight = 20% of equity * (0.008 / realized 24h hourly vol), clamped
  to [5%, 25%] (the 25% cap), then scaled by the drawdown multiplier.
- Drawdown multiplier on peak equity: 1.0 below 6% DD, 0.5 at 6-12% DD,
  0.0 above 12% DD (sell everything, stay flat until the peak is regained).
- Exits are immediate whenever a held symbol loses its uptrend; entries only
  on rebalance bars. Sells and buys never share one reply: when a rebalance
  sells anything, its buys go out on the next batch (sell proceeds only fund
  buys after they fill at the next open).
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

FAST_N = 6
SLOW_N = 24
LOOKBACK = 24
REBALANCE_EVERY = 6
MAX_HOLD = 4
BASE_WEIGHT = 0.20
TARGET_VOL = 0.008
MIN_WEIGHT = 0.05
MAX_SLIPPAGE_BPS = 10000

SYMBOLS = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]

_closes = {s: [] for s in SYMBOLS}
_ema_fast = {}
_ema_slow = {}
_peak_equity = None
_next_rebalance = LOOKBACK  # first rebalance at bar 24: bars 0-23 only build EMAs/vol, no orders
_entering = None


def _ema(prev, price, n):
    alpha = 2.0 / (n + 1.0)
    return price * alpha + prev * (1.0 - alpha)


def _realized_vol(closes):
    """Std of hourly log returns over the last LOOKBACK bars (float)."""
    if len(closes) < LOOKBACK + 1:
        return TARGET_VOL
    window = closes[-(LOOKBACK + 1):]
    rets = [math.log(window[i + 1] / window[i]) for i in range(len(window) - 1)]
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / len(rets)
    vol = math.sqrt(var)
    return vol if vol > 1e-9 else TARGET_VOL


def _uptrend(symbol):
    closes = _closes[symbol]
    if len(closes) < LOOKBACK + 1:
        return False
    if _ema_fast[symbol] <= _ema_slow[symbol]:
        return False
    return closes[-1] > closes[-LOOKBACK - 1]


def _ret24(symbol):
    closes = _closes[symbol]
    if len(closes) < LOOKBACK + 1:
        return -1.0
    return closes[-1] / closes[-LOOKBACK - 1] - 1.0


def _dd_multiplier(equity):
    global _peak_equity
    if _peak_equity is None or equity > _peak_equity:
        _peak_equity = equity
    dd = (_peak_equity - equity) / _peak_equity if _peak_equity else 0.0
    if dd >= 0.12:
        return 0.0
    if dd >= 0.06:
        return 0.5
    return 1.0


def _target_weight(symbol, mult):
    vol = _realized_vol(_closes[symbol])
    w = BASE_WEIGHT * (TARGET_VOL / vol)
    w = max(MIN_WEIGHT, min(0.25, w))
    return w * mult


def _buys(state, symbols, mult):
    orders = []
    if mult <= 0.0:
        return orders
    room_slots = max(0, state.hello["caps"]["max_open_positions"] - len(state.positions))
    coming = [s for s in symbols if s not in state.positions and state.close(s) is not None][:room_slots]
    if not coming:
        return orders
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    for symbol in coming:
        target_value = int(_target_weight(symbol, mult) * state.equity)
        room = state.weight_room(symbol)
        spend = min(target_value, room, state.cash // max(1, len(coming)))
        if spend >= min_notional:
            orders.append({"side": "buy", "symbol": symbol,
                           "notional_quote_units": spend,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
    return orders


def on_batch(state, batch):
    global _next_rebalance, _entering
    if state.warming_up:
        return []
    for symbol in SYMBOLS:
        c = state.close(symbol)
        if c is None:
            _closes[symbol].append(None)
            continue
        if _closes[symbol] and _closes[symbol][-1] is not None:
            prev = _closes[symbol][-1]
            _ema_fast[symbol] = _ema(_ema_fast.get(symbol, prev), c, FAST_N)
            _ema_slow[symbol] = _ema(_ema_slow.get(symbol, prev), c, SLOW_N)
        else:
            _ema_fast[symbol] = float(c)
            _ema_slow[symbol] = float(c)
        _closes[symbol].append(c)
    mult = _dd_multiplier(state.equity)
    # Deferred buys from a rebalance whose sells filled last bar.
    if _entering is not None:
        want = _entering
        _entering = None
        return _buys(state, want, mult)
    # Immediate exit: a held symbol that lost its uptrend, or the DD brake.
    losers = [s for s in list(state.positions) if mult <= 0.0 or not _uptrend(s)]
    if losers:
        return [{"side": "sell", "symbol": s, "qty": state.positions[s].qty,
                 "max_slippage_bps": MAX_SLIPPAGE_BPS} for s in losers]
    if batch["seq"] < _next_rebalance:
        return []
    _next_rebalance = batch["seq"] + REBALANCE_EVERY
    ranked = sorted((s for s in SYMBOLS if _uptrend(s)),
                    key=lambda s: _ret24(s), reverse=True)
    want = ranked[:MAX_HOLD]
    sells = [{"side": "sell", "symbol": s, "qty": state.positions[s].qty,
              "max_slippage_bps": MAX_SLIPPAGE_BPS}
             for s in list(state.positions) if s not in want]
    if sells:
        _entering = want
        return sells
    return _buys(state, want, mult)


makefun_bars.run(on_batch)

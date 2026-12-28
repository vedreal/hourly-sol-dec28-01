"""End-to-end protocol backtest: feeds kit dev bars to main.py as a
subprocess and simulates fills the way the harness describes them (orders
decided on bar k fill at bar k+1's open, 10 bps fee + 5 bps slippage per
side, positions flattened at the final close). Pool-depth impact is omitted:
depths are millions of USDC against at most $2,500 orders, so impact is
under 3 bps. Usage: python3 backtest.py <kit-dataset-dir> [start] [bars]
"""

import gzip
import json
import os
import subprocess
import sys

COST = 0.0015  # fee + slippage per side
CAPITAL = 10_000.0


def load(dataset):
    manifest = json.load(open(os.path.join(dataset, "manifest.json")))
    symbols, bars = [], {}
    for entry in manifest["symbols"]:
        sym = entry["symbol"]
        symbols.append(entry)
        rows = [json.loads(line) for line in
                gzip.open(os.path.join(dataset, entry["file"]), "rt")]
        scale = 10 ** entry["price_scale"]
        bars[sym] = [{"t": r["t"], "o": int(r["o"]) / scale,
                      "h": int(r["h"]) / scale, "l": int(r["l"]) / scale,
                      "c": int(r["c"]) / scale, "raw": r} for r in rows]
    return symbols, bars


def run(dataset, start=0, count=None, cost=COST):
    symbols, bars = load(dataset)
    names = [s["symbol"] for s in symbols]
    total = min(len(bars[s]) for s in names)
    end = total if count is None else min(total, start + count)
    hello = {
        "type": "hello", "protocol": "agent-fun/bars-replay/v1", "seed": "1",
        "symbols": [{"symbol": s["symbol"], "mint": s["mint"],
                     "price_scale": s["price_scale"],
                     "qty_scale": s["qty_scale"]} for s in symbols],
        "capital": {"quote": "USDC", "quote_scale": 6,
                    "quote_units": str(int(CAPITAL * 10 ** 6))},
        "bar_interval": "1h", "first_close_ms": bars[names[0]][start]["t"],
        "caps": {"max_open_positions": 10, "max_orders_per_bar": 16,
                 "max_weight_bps": 2500, "shorts": False, "leverage": False},
        "fees": {"fee_bps": 10, "slippage_bps": 5,
                 "min_notional_quote_units": "1000000"},
        "latency_bars": 1,
    }
    proc = subprocess.Popen([sys.executable, "-P", "-s",
                             os.path.join(os.path.dirname(
                                 os.path.abspath(__file__)), "main.py")],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            text=True)
    cash, coins, cost_basis = CAPITAL, {s: 0.0 for s in names}, {s: 0.0 for s in names}
    pending, trades, turnover, equities = [], 0, 0.0, []

    def send(msg):
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()

    send(hello)
    for seq, k in enumerate(range(start, end)):
        fills = []
        for order in pending:  # fill at this bar's open
            sym, price = order["symbol"], bars[order["symbol"]][k]["o"]
            entry = next(s for s in symbols if s["symbol"] == sym)
            if order["side"] == "buy":
                notional = int(order["notional_quote_units"]) / 10 ** 6
                if notional > cash:
                    fills.append({**order, "status": "rejected"})
                    continue
                cash -= notional
                coins[sym] += notional * (1 - cost) / price
                cost_basis[sym] += notional
                turnover += notional
            else:
                qty = int(order["qty"]) / 10 ** entry["qty_scale"]
                qty = min(qty, coins[sym])
                proceeds = qty * price * (1 - cost)
                cash += proceeds
                if coins[sym] > 0:
                    cost_basis[sym] *= max(0.0, 1 - qty / coins[sym])
                coins[sym] -= qty
                turnover += qty * price
            trades += 1
            fills.append({"client_id": order["client_id"], "symbol": sym,
                          "side": order["side"], "status": "filled",
                          "reason": None, "decided_bar": seq - 1,
                          "fill_bar": seq, "price": "0", "qty": "0",
                          "notional_quote_units": "0", "fee_quote_units": "0"})
        pending = []
        equity = cash + sum(coins[s] * bars[s][k]["c"] for s in names)
        equities.append(equity)
        positions = [{"symbol": s,
                      "qty": str(int(coins[s] * 10 ** next(
                          e["qty_scale"] for e in symbols
                          if e["symbol"] == s))),
                      "cost_quote_units": str(int(cost_basis[s] * 10 ** 6))}
                     for s in names if coins[s] > 1e-12]
        batch = {"type": "batch", "seq": seq, "t": bars[names[0]][k]["t"],
                 "bars": [{"symbol": s, **{f: bars[s][k]["raw"][f]
                                            for f in ("t", "o", "h", "l", "c",
                                                      "v", "o_depth",
                                                      "c_depth")}}
                          for s in names],
                 "fills": fills,
                 "account": {"cash_quote_units": str(int(cash * 10 ** 6)),
                             "positions": positions,
                             "equity_quote_units": str(int(equity * 10 ** 6))}}
        send(batch)
        reply = json.loads(proc.stdout.readline())
        assert reply["seq"] == seq, reply
        if k < end - 1:
            pending = reply["orders"]
    final = cash + sum(coins[s] * bars[s][end - 1]["c"] * (1 - cost)
                       for s in names if coins[s] > 0)
    send({"type": "done", "seq": end - start,
          "account": {"cash_quote_units": str(int(final * 10 ** 6)),
                      "positions": [],
                      "equity_quote_units": str(int(final * 10 ** 6))}})
    proc.stdin.close()
    proc.wait(timeout=30)
    peak, drawdown = CAPITAL, 0.0
    for equity in equities + [final]:
        peak = max(peak, equity)
        drawdown = max(drawdown, 1 - equity / peak)
    return {"return": final / CAPITAL - 1, "pnl_usdc": final - CAPITAL,
            "trades": trades, "turnover_x": turnover / CAPITAL,
            "max_drawdown": drawdown, "bars": end - start}


if __name__ == "__main__":
    dataset = sys.argv[1]
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    count = int(sys.argv[3]) if len(sys.argv) > 3 else None
    print(json.dumps(run(dataset, start, count), indent=2))

"""Esposizione, costi e controlli specifici per O16-O20 a partire dai CSV dei risultati.
Uso: python wrappers/analyze_batch4.py"""
import json
import numpy as np
import pandas as pd

RUNS = {
    "o16": ("example_orders_16_intraday_30m_stop_breakout", "etf_30m"),
    "o17": ("example_orders_17_monthly_rotation_orders", "etf8_2y_daily"),
    "o18": ("example_orders_18_signal_change_rotation_orders", "etf_2y_daily"),
    "o19": ("example_orders_19_fx_momentum_lots", "fx_2y_daily"),
    "o20": ("example_orders_20_futures_donchian_contracts", "futures_2y_daily"),
}
naive = lambda x: x.dt.tz_localize(None) if x.dt.tz is not None else x

for key, (name, data) in RUNS.items():
    base = f"results/batch_16_20/{key}"
    res = json.load(open(f"{base}/results.json"))
    px = pd.read_csv(f"data/{data}.csv", parse_dates=["date"])
    px["date"] = naive(px["date"])
    close = px.pivot(index="date", columns="symbol", values="close")
    print(f"\n== {key}")
    for scen in ("originale", "comm_0.1pct"):
        t = pd.read_csv(f"{base}/{name}__{scen}__trades.csv", parse_dates=["timestamp"])
        t["timestamp"] = naive(t["timestamp"])
        nav = pd.read_csv(f"{base}/{name}__{scen}__nav.csv", index_col=0, parse_dates=True).iloc[:, 0]
        if nav.index.tz is not None:
            nav.index = nav.index.tz_localize(None)
        buy = t.side.str.lower().str.startswith("b")
        t["q"] = np.where(buy, t.quantity, -t.quantity)
        mult = (t.trade_value / t.quantity / t.price).groupby(t.instrument).median()
        pos = (t.pivot_table(index="timestamp", columns="instrument", values="q", aggfunc="sum")
               .reindex(close.index).fillna(0).cumsum().reindex(columns=close.columns).fillna(0))
        val = pos * close * mult.reindex(close.columns).fillna(1)
        gross = val.abs().sum(axis=1) / nav.reindex(close.index).ffill()
        per_name = (val.abs().T / nav.reindex(close.index).ffill()).T.max().max()
        slip = (t.slippage * t.quantity * t.instrument.map(mult)).sum()
        print(f"  {scen}: esposizione lorda media {gross.mean()*100:.1f}% max {gross.max()*100:.1f}% | max per strumento {per_name*100:.1f}%"
              f" | volume ${t.trade_value.sum():,.0f} comm ${t.transaction_cost.sum():,.0f} slip ${slip:,.0f}"
              f" | pnl ${nav.iloc[-1]-nav.iloc[0]:,.0f}")
        if scen == "originale":
            short_share = (pos < 0).any(axis=1).mean()
            print(f"    primo fill {t.timestamp.min()} | barre con almeno uno short {short_share*100:.0f}% | posizioni finali {pos.iloc[-1][pos.iloc[-1]!=0].to_dict()}")
            if key == "o16":
                n_buy = buy.sum()
                flat_to_long = 0
                for inst, g in t.groupby("instrument"):
                    c = g.q.cumsum(); flat_to_long += ((c - g.q).abs() < 1e-9).sum()
                print(f"    acquisti {n_buy} su {flat_to_long} ingressi da flat (acquisti aggiuntivi a posizione aperta: {n_buy-flat_to_long})")
            if key in ("o19", "o20"):
                by = t.groupby("instrument").quantity.agg(["count", "sum", "max"])
                print(by.to_string())
        r = res["strategies"][f"{name}|{scen}"]
        print(f"    ret {r['total_return_pct']:.2f} | sh {r['sharpe']:.2f} | eng {r['engine_sharpe']:.2f} | dd {r['max_drawdown_pct']:.2f} | win {r['win_rate_pct']:.1f} | rt {r['n_round_trips']} | fill {r['n_fills']} | open {r['open_positions_at_end']}")
    for k, v in res["benchmarks"].items():
        print(f"    BH {k}: {v['total_return_pct']:.2f} / {v['sharpe']:.2f} / {v['max_drawdown_pct']:.2f}")

"""Backtest delle strategie a pesi (example_weights_*) con storico di riscaldamento.

La strategia gira da WARMUP_START; le metriche si misurano solo sulla finestra
comune EVAL_START..fine. Regole, indicatori e politica di ribilanciamento sono
quelli originali: si cambiano solo fonte dati, periodo, costi e report.

Uso: python wrappers/run_weights.py <repo> <out_dir> <csv>:<strategia> [...]
"""
import asyncio, contextlib, importlib.util, io, json, os, sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(REPO))
from backtester import Backtester  # noqa: E402
from backtester.portfolio.weight_cost import FixedBpsWeightCostModel  # noqa: E402

EVAL_START = pd.Timestamp(os.environ.get("EVAL_START", "2024-11-27"))
SCENARIOS = {"originale": None, "comm_0.1pct": 10.0}  # bps per operazione


def naive(index):
    index = pd.DatetimeIndex(index)
    return index.tz_localize(None) if index.tz is not None else index


def perf(nav):
    ret = nav.pct_change().dropna()
    return {
        "total_return_pct": float((nav.iloc[-1] / nav.iloc[0] - 1) * 100),
        "sharpe": float(ret.mean() / ret.std() * np.sqrt(252)) if ret.std() > 0 else None,
        "max_drawdown_pct": float((nav / nav.cummax() - 1).min() * 100),
    }


def run(csv, name, bps):
    spec = importlib.util.spec_from_file_location(name, REPO / "strategies" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    base = next(o for o in vars(mod).values()
                if isinstance(o, type) and issubclass(o, Backtester) and o is not Backtester)
    px = pd.read_csv(csv, parse_dates=["date"])
    cap = {}

    class Wrapped(base):
        def __init__(self, **kw):
            kw.update(api_key=None, email=None, password=None, source="local", local_data=str(csv),
                      backtest_period={"start": str(px.date.min().date()), "end": str(px.date.max().date())},
                      show_text_reports=False, save_text_reports=False,
                      save_portfolio_plots=False, show_portfolio_plots=False)
            if bps is not None:
                kw["weight_cost_model"] = FixedBpsWeightCostModel(total_bps=bps)
            super().__init__(**kw); cap["s"] = self

    setattr(mod, base.__name__, Wrapped)
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(mod.main())
    s = cap["s"]; pdx = s.portfolio_data
    close = px.pivot(index="date", columns="symbol", values="close")

    nav = pdx.net_asset_value.copy(); nav.index = naive(nav.index)
    nav = nav[nav.index >= EVAL_START]
    pos = pdx.positions.copy(); pos.index = naive(pos.index)
    pos = pos.reindex(columns=close.columns).fillna(0.0)
    weights = pdx.weights.copy(); weights.index = naive(weights.index)
    weights = weights.loc[nav.index]
    flags = pdx.rebalance_flags.copy(); flags.index = naive(flags.index)
    costs = pdx.total_transaction_costs.copy(); costs.index = naive(costs.index)

    # operazioni implicite: variazioni di quantità nei giorni di ribilanciamento
    delta = pos.diff().fillna(pos).where(flags.reindex(pos.index).fillna(False).astype(bool), 0.0)
    delta = delta.loc[nav.index]
    cost_rate = (bps if bps is not None else 1.0) / 1e4
    trips, n_trades = [], int((delta.abs() > 1e-6).sum().sum())
    for inst in close.columns:
        q0 = float(pos.loc[:nav.index[0], inst].iloc[-1])
        qty, cash = 0.0, 0.0
        if abs(q0) > 1e-6:  # posizione già aperta a inizio finestra: valorizzata a quel giorno
            qty, cash = q0, -q0 * close.loc[nav.index[0], inst]
        for d, dq in delta[inst].iloc[1:].items():
            if abs(dq) <= 1e-6:
                continue
            if abs(qty) <= 1e-6:
                cash = 0.0
            price = close.loc[d, inst]
            qty += dq; cash -= dq * price + abs(dq * price) * cost_rate
            if abs(qty) <= 1e-6:
                trips.append(cash); qty = 0.0
    m = perf(nav)
    m.update(
        rebalances=int(flags.reindex(nav.index).fillna(False).sum()), trades=n_trades,
        closed_positions=len(trips),
        win_rate_pct=float(np.mean(np.array(trips) > 0) * 100) if trips else None,
        costs=float(costs.reindex(nav.index).sum()),
        avg_exposure_pct=float(weights.abs().sum(axis=1).mean() * 100),
        max_exposure_pct=float(weights.abs().sum(axis=1).max() * 100),
        max_weight_pct=float(weights.abs().max().max() * 100),
        first_bar=str(nav.index[0].date()), last_bar=str(nav.index[-1].date()),
    )
    return m, nav, weights


def main():
    results = {}
    for item in sys.argv[3:]:
        csv, name = item.split(":")
        csv = Path(csv).resolve()
        for scen, bps in SCENARIOS.items():
            m, nav, weights = run(csv, name, bps)
            results[f"{name}|{scen}"] = m
            nav.to_csv(OUT / f"{name}__{scen}__nav.csv")
            weights.to_csv(OUT / f"{name}__{scen}__weights.csv", float_format="%.6f")
            print(f"OK {name}|{scen}: " + " ".join(f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v}" for k, v in m.items()))
        close = pd.read_csv(csv, parse_dates=["date"]).pivot(index="date", columns="symbol", values="close")
        close = close[close.index >= EVAL_START]
        results[f"{name}|benchmark_EW"] = perf((close / close.iloc[0]).mean(axis=1))
        print("BH EW", name, results[f"{name}|benchmark_EW"])
    (OUT / "results.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

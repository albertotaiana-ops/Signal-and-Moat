"""Wrapper di backtest per le strategie example_orders_01..05 di quantjourney-bt.

Le strategie NON vengono modificate: il modulo originale viene importato e se ne
esegue il `main()`. Si sostituisce soltanto la classe-strategia nel namespace del
modulo con una sottoclasse che sovrascrive alcuni *parametri di configurazione*
del costruttore (sorgente dati, periodo, commissioni, output dei report).
Regole di ingresso/uscita, sizing, slippage e indicatori restano quelli originali.

Uso:
    python wrappers/run_backtests.py <repo_quantjourney-bt> <csv_dati> <out_dir> [strategia1,strategia2,...]
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib.util
import io
import json
import sys
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(sys.argv[1]).resolve()
DATA = Path(sys.argv[2]).resolve()
OUT = Path(sys.argv[3]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(REPO))

from backtester import Backtester  # noqa: E402
from backtester.execution.commission import FixedBpsCommission  # noqa: E402

STRATEGIES = [
    "example_orders_01_market_sma_cross",
    "example_orders_02_market_rsi_reversion",
    "example_orders_03_limit_rsi_dip",
    "example_orders_04_limit_trend_pullback",
    "example_orders_05_stop_breakout_entry",
]
if len(sys.argv) > 4:
    STRATEGIES = [x.strip() for x in sys.argv[4].split(",") if x.strip()]

prices = pd.read_csv(DATA, parse_dates=["date"])
PERIOD = {
    "start": prices["date"].min().strftime("%Y-%m-%d"),
    "end": prices["date"].max().strftime("%Y-%m-%d"),
}

# Scenari di costo: "originale" = commissioni dichiarate nel file;
# "0.1%" = commissione standard di 10 bps per trade (richiesta del test).
SCENARIOS = {
    "originale": None,
    "comm_0.1pct": lambda: FixedBpsCommission(bps=10.0),
}


def load_module(name: str):
    path = REPO / "strategies" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def strategy_class(mod):
    for obj in vars(mod).values():
        if isinstance(obj, type) and issubclass(obj, Backtester) and obj is not Backtester:
            return obj
    raise RuntimeError("Nessuna sottoclasse di Backtester trovata")


def round_trips(trades: pd.DataFrame) -> pd.DataFrame:
    """Ricostruisce i trade chiusi (flat -> long -> flat) per strumento, P&L netto costi."""
    rows = []
    if trades.empty:
        return pd.DataFrame(rows)
    trades = trades.sort_values("timestamp", kind="stable")
    for inst, grp in trades.groupby("instrument"):
        pos, cash, entry_ts = 0.0, 0.0, None
        for _, t in grp.iterrows():
            qty = float(t["quantity"])
            signed = qty if str(t["side"]).upper().startswith("B") else -qty
            # nozionale per unità (include moltiplicatore e lotto del contratto)
            unit = float(t["trade_value"]) / qty if "trade_value" in t else float(t["price"])
            cost = float(t.get("transaction_cost", 0.0) or 0.0) / qty
            left = signed
            while abs(left) > 1e-9:
                closing = pos != 0 and (pos > 0) != (left > 0)
                step = max(-abs(pos), min(abs(pos), left)) if closing else left
                if pos == 0:
                    entry_ts, cash = t["timestamp"], 0.0
                cash += -step * abs(unit) - cost * abs(step)
                pos += step
                left -= step
                if abs(pos) < 1e-9:
                    rows.append({"instrument": inst, "entry": entry_ts, "exit": t["timestamp"], "pnl": cash})
                    pos = 0.0
    return pd.DataFrame(rows)


def metrics(nav: pd.Series, trades: pd.DataFrame, periods: int = 252) -> dict:
    daily = nav
    days = pd.DatetimeIndex(nav.index).normalize()
    if days.duplicated().any():  # intraday: Sharpe su rendimenti giornalieri
        daily = pd.concat([nav.iloc[:1], nav.groupby(days).last()])
    ret = daily.pct_change().dropna()
    dd = nav / nav.cummax() - 1
    sharpe = float(ret.mean() / ret.std() * np.sqrt(periods)) if ret.std() > 0 else float("nan")
    rt = round_trips(trades)
    n_closed = len(rt)
    wins = int((rt["pnl"] > 0).sum()) if n_closed else 0
    return {
        "total_return_pct": float((nav.iloc[-1] / nav.iloc[0] - 1) * 100),
        "sharpe": sharpe,
        "max_drawdown_pct": float(dd.min() * 100),
        "n_fills": int(len(trades)),
        "n_round_trips": n_closed,
        "win_rate_pct": float(wins / n_closed * 100) if n_closed else float("nan"),
        "total_costs": float(trades["transaction_cost"].sum()) if len(trades) else 0.0,
        "final_nav": float(nav.iloc[-1]),
        "open_positions_at_end": int(
            sum(1 for v in (trades.groupby("instrument").apply(
                lambda g: (g["quantity"] * np.where(g["side"].str.upper().str.startswith("B"), 1, -1)).sum()
            ) if len(trades) else pd.Series(dtype=float)) if abs(v) > 1e-9)
        ),
    }


def run_one(name: str, scenario: str, comm_factory) -> dict:
    mod = load_module(name)
    base = strategy_class(mod)
    captured: dict = {}

    class Wrapped(base):  # type: ignore[misc, valid-type]
        def __init__(self, **kwargs):
            kwargs.update(
                api_key=None, email=None, password=None,
                source="local", local_data=str(DATA), backtest_period=PERIOD,
                show_text_reports=False, save_text_reports=False,
                save_portfolio_plots=False, show_portfolio_plots=False,
            )
            from intraday_payload import repo_specs
            specs = repo_specs(kwargs["instruments"])
            if specs:
                kwargs["contract_specs"] = specs
            if comm_factory is not None:
                kwargs["commission_scheme"] = comm_factory()
            captured["kwargs"] = {k: repr(v) for k, v in kwargs.items()}
            super().__init__(**kwargs)
            captured["self"] = self

        async def _fetch_market_data(self):
            from intraday_payload import build_payload, needs_adapter
            if not needs_adapter(self._granularity, self.instruments):
                return await super()._fetch_market_data()
            self._api_response = build_payload(DATA, self.instruments)
            self.session_id = self.dataset_id = None

    Wrapped.__name__ = base.__name__
    setattr(mod, base.__name__, Wrapped)

    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        asyncio.run(mod.main())
    strat = captured["self"]
    nav = strat.portfolio_data.net_asset_value
    trades = strat.blotter.get_trades_dataframe() if strat.blotter is not None else pd.DataFrame()
    trades = trades.rename(columns={
        "Timestamp": "timestamp", "Instrument": "instrument", "Side": "side",
        "Quantity": "quantity", "Price": "price", "TransactionCost": "transaction_cost",
        "TradeValue": "trade_value", "Slippage": "slippage",
    })
    m = metrics(nav, trades)
    m["engine_sharpe"] = (
        float(strat.portfolio_data.sharpe_ratio) if strat.portfolio_data.sharpe_ratio is not None else None
    )
    tag = f"{name}__{scenario}"
    nav.to_csv(OUT / f"{tag}__nav.csv")
    trades.to_csv(OUT / f"{tag}__trades.csv", index=False)
    round_trips(trades).to_csv(OUT / f"{tag}__round_trips.csv", index=False)
    (OUT / f"{tag}__stdout.txt").write_text(log.getvalue())
    m["commission_scheme"] = captured["kwargs"].get("commission_scheme")
    m["slippage_model"] = captured["kwargs"].get("slippage_model")
    return m


def benchmarks() -> dict:
    close = prices.pivot(index="date", columns="symbol", values="close")
    out = {}
    for sym in close.columns:
        out[f"Buy&Hold {sym}"] = metrics(close[sym] / close[sym].iloc[0] * 100_000, pd.DataFrame())
    ew = (close / close.iloc[0]).mean(axis=1) * 100_000
    out["Buy&Hold EW"] = metrics(ew, pd.DataFrame())
    return out


def main() -> None:
    results: dict = {"period": PERIOD, "data_file": DATA.name, "strategies": {}, "errors": {}}
    for name in STRATEGIES:
        for scen, factory in SCENARIOS.items():
            key = f"{name}|{scen}"
            try:
                results["strategies"][key] = run_one(name, scen, factory)
                r = results["strategies"][key]
                print(f"OK  {key}: ret={r['total_return_pct']:.2f}% sharpe={r['sharpe']:.2f} "
                      f"mdd={r['max_drawdown_pct']:.2f}% rt={r['n_round_trips']} win={r['win_rate_pct']:.1f}%")
            except Exception as exc:  # noqa: BLE001
                results["errors"][key] = "".join(traceback.format_exception(exc))
                print(f"ERR {key}: {exc!r}")
    results["benchmarks"] = benchmarks()
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=str))


if __name__ == "__main__":
    main()

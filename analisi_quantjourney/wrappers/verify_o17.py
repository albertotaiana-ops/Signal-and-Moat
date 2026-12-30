"""Verifica di O17 (rotazione mensile) su storico lungo: periodo originale,
sensibilità a LOOKBACK/TOP_N/giorno di ribilanciamento, variante senza leva.
La variante "originale" usa la classe del repo senza modifiche; le altre sono
esperimenti dichiarati. Uso: python wrappers/verify_o17.py <repo> <csv> <out>"""
import asyncio, contextlib, importlib.util, io, json, logging, sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO, DATA, OUT = (Path(a).resolve() for a in sys.argv[1:4])
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(REPO))
from backtester.execution.commission import FixedBpsCommission  # noqa: E402
from backtester.execution.order_types import Order, OrderSide, OrderType  # noqa: E402

logging.disable(logging.WARNING)
spec = importlib.util.spec_from_file_location("o17", REPO / "strategies/example_orders_17_monthly_rotation_orders.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
BASE = mod.MonthlyRotationOrders
px = pd.read_csv(DATA, parse_dates=["date"])
close = px.pivot(index="date", columns="symbol", values="close")


def variant(lookback=126, top_n=3, offset=0, no_leverage=False):
    """Copia della logica originale con giorno di ribilanciamento e cap di cassa opzionali."""
    class V(BASE):
        LOOKBACK, TOP_N = lookback, top_n

        def _compute_orders(self, date, bars, current_positions, nav):
            month = (date.year, date.month)
            if month != getattr(self, "_month", None):
                self._month, self._day = month, 0
            else:
                self._day += 1
            if self._day != offset:
                return
            c = self.instruments_data.get_feature("adj_close")
            i = c.index.get_loc(date)
            if i < self.LOOKBACK:
                return
            mom = c.iloc[i] / c.iloc[i - self.LOOKBACK] - 1.0
            target = set(mom.dropna().nlargest(self.TOP_N).index)
            cash = nav - sum(current_positions.get(k, 0.0) * bars[k].close for k in self.instruments)
            for k in self.instruments:
                p = current_positions.get(k, 0.0)
                if p > 0 and k not in target:
                    self.fill_engine.submit(Order(k, OrderSide.SELL, p, OrderType.MARKET))
                    cash += p * bars[k].close
            buys = [k for k in sorted(target) if current_positions.get(k, 0.0) == 0]
            each = nav / max(1, len(target))
            if no_leverage and buys:
                each = min(each, max(cash, 0.0) * 0.995 / len(buys))
            for k in buys:
                q = int(each / bars[k].close)
                if q > 0:
                    self.fill_engine.submit(Order(k, OrderSide.BUY, q, OrderType.MARKET))
    return V


def run(cls, start, end, bps10):
    cap = {}

    class W(cls):
        def __init__(self, **kw):
            kw.update(api_key=None, email=None, password=None, source="local", local_data=str(DATA),
                      backtest_period={"start": start, "end": end}, show_text_reports=False,
                      save_text_reports=False, save_portfolio_plots=False, show_portfolio_plots=False)
            if bps10:
                kw["commission_scheme"] = FixedBpsCommission(bps=10.0)
            super().__init__(**kw); cap["s"] = self

    mod.MonthlyRotationOrders = W
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(mod.main())
    s = cap["s"]
    nav = s.portfolio_data.net_asset_value.copy()
    nav.index = pd.DatetimeIndex(nav.index).tz_localize(None)
    t = s.blotter.get_trades_dataframe()
    q = np.where(t.Side.str.lower().str.startswith("b"), t.Quantity, -t.Quantity)
    ts = pd.to_datetime(t.Timestamp).dt.tz_localize(None)
    pos = (pd.DataFrame({"d": ts, "k": t.Instrument, "q": q}).pivot_table(index="d", columns="k", values="q", aggfunc="sum")
           .reindex(nav.index).fillna(0).cumsum().reindex(columns=close.columns).fillna(0))
    expo = (pos * close.reindex(nav.index)).sum(axis=1) / nav
    return nav, expo, len(t)


def stats(nav):
    r = nav.pct_change().dropna()
    years = (nav.index[-1] - nav.index[0]).days / 365.25
    return dict(ret=(nav.iloc[-1] / nav.iloc[0] - 1) * 100, cagr=((nav.iloc[-1] / nav.iloc[0]) ** (1 / years) - 1) * 100,
                sharpe=r.mean() / r.std() * np.sqrt(252), mdd=(nav / nav.cummax() - 1).min() * 100)


res = {}


def report(label, nav, expo=None, fills=None):
    m = stats(nav)
    if expo is not None:
        m.update(expo_avg=expo.mean() * 100, expo_max=expo.max() * 100, days_over_100=(expo > 1.0).mean() * 100, fills=fills)
    res[label] = {k: round(float(v), 3) for k, v in m.items()}
    print(f"{label:34s}", " ".join(f"{k}={v:.2f}" for k, v in res[label].items()))


START, END = "2007-01-03", "2026-11-25"
# periodo originale del file, esattamente come nel repo
for bps10, tag in [(False, "orig"), (True, "0.1%")]:
    n, e, f = run(BASE, START, "2025-12-31", bps10)
    report(f"originale 2007-2025 {tag}", n, e, f)
    n.to_csv(OUT / f"o17_originale_2007_2025_{tag.strip('%')}.csv")
# controllo: la variante con parametri di default deve coincidere con l'originale
a = run(BASE, START, END, True)[0]; b = run(variant(), START, END, True)[0]
print("controllo variante == originale: max diff NAV =", float((a - b).abs().max()))
report("originale 2007-2026 0.1%", a)
# storico con riscaldamento: la strategia parte dal 2006, metriche dal 2007
full, expo, fills = run(BASE, str(px.date.min().date()), END, True)
full = full.loc["2007-01-03":]
report("con riscaldamento 2007-2026 0.1%", full, expo.loc[full.index], fills)
full.to_csv(OUT / "o17_nav_2006_2026.csv")
for label, sl in [("  di cui 2007-2016", slice("2007", "2016")), ("  di cui 2017-2026", slice("2017", "2026"))]:
    report(label, full.loc[sl])
yr = full.resample("YE").last() / full.resample("YE").last().shift(1).fillna(full.iloc[0]) - 1
spy = close.SPY.loc["2007-01-03":END]
spy_y = spy.resample("YE").last() / spy.resample("YE").last().shift(1).fillna(spy.iloc[0]) - 1
res["annual"] = {str(d.year): [round(float(v) * 100, 2), round(float(spy_y.loc[d]) * 100, 2)] for d, v in yr.items()}
print("anni (O17, SPY):", res["annual"])
# benchmark
c = close.loc["2007-01-03":END]
report("BH SPY", c.SPY)
report("BH EW 8 ETF", (c / c.iloc[0]).mean(axis=1))
r = c.pct_change().fillna(0)
for label, w in [("EW 8 ETF ribil. mensile", pd.Series(1 / 8, index=c.columns)), ("60/40 SPY/IEF mensile", pd.Series({"SPY": .6, "IEF": .4}))]:
    nav, hold, month = [], w.copy(), None
    for d, row in r[w.index].iterrows():
        hold = hold * (1 + row)
        total = hold.sum()
        if month != (d.year, d.month):
            hold, month = w * total, (d.year, d.month)
        nav.append(total)
    report(label, pd.Series(nav, index=r.index))
# sensibilità (0.1%, con riscaldamento; dati dal 2006)
print("\n-- sensibilità LOOKBACK x TOP_N")
for lb in (63, 126, 189, 252):
    for tn in (2, 3, 4, 5):
        start_eval = "2007-04-02"  # tutte le varianti già calde
        n, e, f = run(variant(lb, tn), str(px.date.min().date()), END, True)
        report(f"LB={lb} TOP={tn}", n.loc[start_eval:], e.loc[start_eval:], f)
print("\n-- giorno di ribilanciamento (barra n del mese)")
for off in (0, 4, 9, 14):
    n, e, f = run(variant(offset=off), str(px.date.min().date()), END, True)
    report(f"offset={off}", n.loc["2007-04-02":], e.loc["2007-04-02":], f)
n, e, f = run(variant(no_leverage=True), str(px.date.min().date()), END, True)
report("senza leva 2007-2026 0.1%", n.loc["2007-01-03":], e.loc["2007-01-03":], f)
(OUT / "o17_verify.json").write_text(json.dumps(res, indent=2))

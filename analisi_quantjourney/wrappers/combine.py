"""Combinazioni a parti uguali di O17 e W01-W05 (ribilanciate a fine mese).
Regole fissate prima di guardare i risultati: tutti i sottoinsiemi da 2 a 6,
scelta sulla prima metà (fino al 2016), controllo sulla seconda (dal 2017).
Uso: python wrappers/combine.py <dir_w_long> <o17_nav.csv> <csv_etf8> <out>"""
import itertools, sys
from pathlib import Path

import numpy as np
import pandas as pd

WDIR, O17, DATA, OUT = (Path(a) for a in sys.argv[1:5])
OUT.mkdir(parents=True, exist_ok=True)
START, COST = "2007-04-02", 0.001


def load(path):
    s = pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
    s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
    return s


names = {"O17": O17}
for i, n in enumerate(["01_sma_daily", "02_monthly_drift_etf", "03_weekly_rsi_reversion",
                       "04_quarterly_dual_momentum", "05_monthly_inverse_vol"], 1):
    names[f"W0{i}"] = WDIR / f"example_weights_{n}__comm_0.1pct__nav.csv"
navs = pd.DataFrame({k: load(v) for k, v in names.items()}).loc[START:]
assert not navs.isna().any().any(), navs.isna().sum()
R = navs.pct_change().fillna(0.0)


def combo(cols):
    w = np.full(len(cols), 1 / len(cols))
    hold, month, out = w.copy(), R.index[0].month, []
    for d, row in zip(R.index, R[list(cols)].to_numpy()):
        before = hold.sum()
        hold = hold * (1 + row)
        total = hold.sum()
        if d.month != month:  # ribilancia alla prima chiusura del nuovo mese
            total -= np.abs(w * total - hold).sum() * COST
            hold, month = w * total, d.month
        out.append(total / before - 1)
    return pd.Series(out, index=R.index)


def stats(r):
    nav = (1 + r).cumprod()
    years = (r.index[-1] - r.index[0]).days / 365.25
    return dict(cagr=(nav.iloc[-1] ** (1 / years) - 1) * 100, sharpe=r.mean() / r.std() * np.sqrt(252),
                mdd=(nav / nav.cummax().clip(lower=1) - 1).min() * 100)


PERIODS = {"full": slice(START, None), "h1": slice(START, "2016-12-31"),
           "h2": slice("2017-01-01", None), "2y": slice("2024-11-27", None)}
close = pd.read_csv(DATA, parse_dates=["date"]).pivot(index="date", columns="symbol", values="close").loc[START:]
rc = close.pct_change().fillna(0.0)
series = {k: R[k] for k in names}
for n in range(2, 7):
    for c in itertools.combinations(names, n):
        series["+".join(c)] = combo(c)
spy_ief = R[[]].copy(); spy_ief["SPY"], spy_ief["IEF"] = rc.SPY, rc.IEF
nav, hold, month = [], np.array([.6, .4]), R.index[0].month
for d, row in zip(spy_ief.index, spy_ief.to_numpy()):
    before = hold.sum(); hold = hold * (1 + row); total = hold.sum()
    if d.month != month:
        hold, month = np.array([.6, .4]) * total, d.month
    nav.append(total / before - 1)
series["BH_SPY"], series["BH_60_40"] = rc.SPY, pd.Series(nav, index=R.index)

rows = []
for name, r in series.items():
    row = {"name": name}
    for p, sl in PERIODS.items():
        row.update({f"{k}_{p}": v for k, v in stats(r.loc[sl]).items()})
    rows.append(row)
T = pd.DataFrame(rows).set_index("name")
T.round(3).to_csv(OUT / "combinazioni.csv")
corr = R.corr(); corr.round(3).to_csv(OUT / "correlazioni.csv")
pd.set_option("display.width", 250)
cols = ["cagr_full", "sharpe_full", "mdd_full", "sharpe_h1", "sharpe_h2", "mdd_h2", "cagr_2y", "sharpe_2y", "mdd_2y"]
print("correlazioni rendimenti giornalieri\n", corr.round(2))
print("\nSINGOLE E BENCHMARK\n", T.loc[list(names) + ["BH_SPY", "BH_60_40"], cols].round(2))
C = T[T.index.str.contains("+", regex=False)]
print("\nTOP 8 scelte sulla prima metà (Sharpe 2007-2016)\n", C.sort_values("sharpe_h1", ascending=False).head(8)[cols].round(2))
print("\nTOP 8 sul periodo intero (con il senno di poi)\n", C.sort_values("sharpe_full", ascending=False).head(8)[cols].round(2))
print("\nO17 in coppia\n", C.loc[[f"O17+W0{i}" for i in range(1, 6)] + ["+".join(names)], cols].round(2))
rank = C.sharpe_h1.rank().corr(C.sharpe_h2.rank())
print("\ncorrelazione di rango Sharpe h1 vs h2 tra le 57 combinazioni:", round(float(rank), 2))
print("mediana Sharpe h2 di tutte le combinazioni:", round(float(C.sharpe_h2.median()), 2))

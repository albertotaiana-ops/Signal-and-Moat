"""Dati per O16, O17, O19, O20 (stesso formato CSV degli altri dataset).
Uso: python wrappers/download_batch4.py <cartella_output>"""
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
DAILY = dict(start="2024-11-27", end="2026-11-27", interval="1d")
SETS = {
    "etf8_2y_daily.csv": (["SPY", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"], DAILY),
    "fx_2y_daily.csv": (["EURUSD=X", "GBPUSD=X", "AUDUSD=X", "NZDUSD=X"], DAILY),
    "futures_2y_daily.csv": (["MES=F", "MNQ=F", "CL=F", "GC=F"], DAILY),
    "etf_30m.csv": (["SPY", "QQQ", "IWM"], dict(start=date.today() - timedelta(days=59), end=date.today(), interval="30m")),
}

for fname, (symbols, kw) in SETS.items():
    frames = []
    for sym in symbols:
        df = yf.download(sym, auto_adjust=True, progress=False, **kw)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if df.empty:
            sys.exit(f"Download vuoto per {sym}")
        df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
        df["high"] = df[["open", "high", "low", "close"]].max(axis=1)
        df["low"] = df[["open", "high", "low", "close"]].min(axis=1)
        df["adj_close"] = df["close"]
        df["symbol"] = sym
        if kw["interval"] == "1d":
            df.index = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
        else:
            df.index = df.index.tz_convert("UTC")
        df.index.name = "date"
        frames.append(df.reset_index())
    common = set.intersection(*(set(f["date"]) for f in frames))
    data = pd.concat(frames)
    data = data[data["date"].isin(common)]
    if kw["interval"] == "1d":
        data["date"] = data["date"].dt.strftime("%Y-%m-%d")
    data = data[["date", "symbol", "open", "high", "low", "close", "adj_close", "volume"]]
    data.sort_values(["date", "symbol"]).to_csv(OUT / fname, index=False, float_format="%.6f")
    wide = data.pivot(index="date", columns="symbol", values="close")
    print(fname, len(wide), "barre", wide.index.min(), "->", wide.index.max(),
          "| max |ret| per barra:", {k: round(v, 3) for k, v in wide.pct_change().abs().max().items()})

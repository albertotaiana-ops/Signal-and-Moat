"""Storico 2005/2006 -> 2026 per la verifica di O17 e le combinazioni di strategie.
Uso: python wrappers/download_long.py <cartella_output>"""
import sys
from pathlib import Path

import pandas as pd
import yfinance as yf

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
SETS = {
    "sectors_2005_daily.csv": ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "etf8_2006_daily.csv": ["SPY", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"],
}
START = {"sectors_2005_daily.csv": "2005-01-03", "etf8_2006_daily.csv": "2006-02-06"}
for fname, symbols in SETS.items():
    frames = []
    for sym in symbols:
        df = yf.download(sym, start=START[fname], end="2026-11-27", auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if df.empty:
            sys.exit(f"Download vuoto per {sym}")
        df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
        df["high"] = df[["open", "high", "low", "close"]].max(axis=1)
        df["low"] = df[["open", "high", "low", "close"]].min(axis=1)
        df["adj_close"] = df["close"]
        df["symbol"] = sym
        df.index.name = "date"
        frames.append(df.reset_index())
    common = set.intersection(*(set(f["date"]) for f in frames))
    data = pd.concat(frames)
    data = data[data["date"].isin(common)]
    data["date"] = data["date"].dt.strftime("%Y-%m-%d")
    data = data[["date", "symbol", "open", "high", "low", "close", "adj_close", "volume"]]
    data.sort_values(["date", "symbol"]).to_csv(OUT / fname, index=False, float_format="%.6f")
    wide = data.pivot(index="date", columns="symbol", values="close")
    print(fname, len(wide), "barre", wide.index.min(), "->", wide.index.max(),
          "max |ret|", round(float(wide.pct_change().abs().max().max()), 3))

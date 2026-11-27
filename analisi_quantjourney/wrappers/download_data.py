"""Scarica 2 anni di barre giornaliere (auto-adjusted) e le salva nel formato
CSV richiesto dal loader locale di quantjourney-bt:
date,symbol,open,high,low,close,adj_close,volume  (adj_close == close)."""
import sys
from pathlib import Path

import pandas as pd
import yfinance as yf

SYMBOLS = ["SPY", "QQQ", "IWM"]
START, END = "2024-11-27", "2026-11-27"  # end esclusivo in yfinance
out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/etf_2y_daily.csv")

frames = []
for sym in SYMBOLS:
    df = yf.download(sym, start=START, end=END, interval="1d", auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    # piccole incoerenze OHLC dovute all'aggiustamento -> clamp
    df["high"] = df[["open", "high", "low", "close"]].max(axis=1)
    df["low"] = df[["open", "high", "low", "close"]].min(axis=1)
    df["adj_close"] = df["close"]
    df["symbol"] = sym
    df.index.name = "date"
    frames.append(df.reset_index())

data = pd.concat(frames)
# pannello completo: solo date presenti per tutti i simboli
common = set.intersection(*(set(f["date"]) for f in frames))
data = data[data["date"].isin(common)]
data["date"] = pd.to_datetime(data["date"]).dt.strftime("%Y-%m-%d")
data = data[["date", "symbol", "open", "high", "low", "close", "adj_close", "volume"]]
data.sort_values(["date", "symbol"]).to_csv(out, index=False, float_format="%.6f")
print(out, len(data), data["date"].min(), data["date"].max())

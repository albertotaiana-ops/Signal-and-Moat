"""Scarica le ultime ~60 giornate disponibili di barre a 5 minuti (SPY/QQQ/IWM,
sessione regolare, auto-adjusted). Yahoo non fornisce intraday più vecchio."""
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/etf_5m.csv")
end = date.today()
frames = []
for sym in ["SPY", "QQQ", "IWM"]:
    df = yf.download(sym, start=end - timedelta(days=59), end=end, interval="5m",
                     auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    df["high"] = df[["open", "high", "low", "close"]].max(axis=1)
    df["low"] = df[["open", "high", "low", "close"]].min(axis=1)
    df["adj_close"] = df["close"]
    df["symbol"] = sym
    df.index = df.index.tz_convert("UTC")
    df.index.name = "date"
    frames.append(df.reset_index())
if any(f.empty for f in frames):
    sys.exit("Download vuoto per almeno un simbolo")
common = set.intersection(*(set(f["date"]) for f in frames))
data = pd.concat(frames)
data = data[data["date"].isin(common)]
data = data[["date", "symbol", "open", "high", "low", "close", "adj_close", "volume"]]
data.sort_values(["date", "symbol"]).to_csv(out, index=False, float_format="%.6f")
print(out, len(data), data["date"].min(), data["date"].max(), data["date"].dt.date.nunique(), "sedute")

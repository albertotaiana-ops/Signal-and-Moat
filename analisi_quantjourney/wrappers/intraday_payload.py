"""Adattatore dati intraday: il loader locale del repo accetta solo barre giornaliere,
il resto del motore no. Si riusa il suo builder con date giornaliere fittizie e poi
si ripristinano i timestamp reali. Strategia e motore restano invariati."""
import pandas as pd

from backtester.local_data import prepare_local_data


def build_payload(csv_path, instruments):
    raw = pd.read_csv(csv_path, parse_dates=["date"])
    stamps = pd.DatetimeIndex(sorted(raw["date"].unique()), name="date")
    fake = pd.date_range("2000-01-01", periods=len(stamps), freq="D", tz="UTC")
    raw["date"] = raw["date"].map(dict(zip(stamps, fake)))
    data = prepare_local_data(raw, instruments=instruments)
    for key in ("prices", "metrics", "parameters", "nav"):
        data[key].index = stamps
    data["summary"].update(source="local_intraday", start=str(stamps[0].date()), end=str(stamps[-1].date()))
    return data

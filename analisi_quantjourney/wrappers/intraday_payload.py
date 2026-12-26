"""Adattatore dati: il loader locale del repo accetta solo barre giornaliere di equity
USD (e rifiuta simboli con "="); il resto del motore no. Si riusa il suo builder con
date e simboli segnaposto e poi si ripristinano quelli reali. Strategia e motore
restano invariati."""
import pandas as pd

from backtester.local_data import prepare_local_data


def build_payload(csv_path, instruments):
    raw = pd.read_csv(csv_path, parse_dates=["date"])
    if raw["date"].dt.tz is None:
        raw["date"] = raw["date"].dt.tz_localize("UTC")
    stamps = pd.DatetimeIndex(sorted(raw["date"].unique()), name="date")
    fake = pd.date_range("2000-01-01", periods=len(stamps), freq="D", tz="UTC")
    raw["date"] = raw["date"].map(dict(zip(stamps, fake)))
    names = {s: f"S{i}" for i, s in enumerate(instruments)}
    real = {v: k for k, v in names.items()}
    raw = raw[raw["symbol"].isin(instruments)].assign(symbol=lambda d: d["symbol"].map(names))
    data = prepare_local_data(raw, instruments=list(real))
    for key in ("prices", "metrics", "parameters", "nav"):
        data[key].index = stamps
    for key in ("prices", "metrics", "parameters"):
        data[key] = data[key].rename(columns=real, level=0)
    data["instrument_names"] = list(instruments)
    data["summary"].update(source="local_adapter", start=str(stamps[0].date()), end=str(stamps[-1].date()))
    return data


def needs_adapter(granularity, instruments):
    return granularity != "1d" or any("=" in s for s in instruments)


def repo_specs(instruments):
    """Specifiche dei contratti prese dal registro COMMON_SPECS del repository."""
    import dataclasses

    from backtester.execution.contract_spec import COMMON_SPECS

    out = {}
    for sym in instruments:
        if sym.endswith(("=X", "=F")):
            out[sym] = dataclasses.replace(COMMON_SPECS[sym[:-2]], symbol=sym)
    return out

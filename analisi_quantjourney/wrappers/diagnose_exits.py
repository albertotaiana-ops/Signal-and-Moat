"""Diagnostica delle uscite per le strategie con stop (O06-O10): tipo di ordine che
ha chiuso ogni posizione, rientri entro 1-2 barre dallo stop, stop-limit attivati ma
non eseguiti e trailing stop scattati nella stessa barra che ha alzato l'anchor.
Uso: python wrappers/diagnose_exits.py <repo> <csv> <strategia1,...>"""
import asyncio, contextlib, importlib.util, io, sys
from collections import Counter
from pathlib import Path
import pandas as pd

REPO, DATA = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(REPO))
from backtester import Backtester  # noqa: E402

prices = pd.read_csv(DATA, parse_dates=["date"])
PERIOD = {"start": str(prices.date.min().date()), "end": str(prices.date.max().date())}
hi = prices.pivot(index="date", columns="symbol", values="high")
lo = prices.pivot(index="date", columns="symbol", values="low")

for name in sys.argv[3].split(","):
    spec = importlib.util.spec_from_file_location(name, REPO / "strategies" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    base = next(o for o in vars(mod).values() if isinstance(o, type) and issubclass(o, Backtester) and o is not Backtester)
    cap = {}
    class W(base):
        def __init__(self, **kw):
            kw.update(api_key=None, email=None, password=None, source="local", local_data=str(DATA),
                      backtest_period=PERIOD, show_text_reports=False, save_text_reports=False,
                      save_portfolio_plots=False, show_portfolio_plots=False)
            super().__init__(**kw); cap["s"] = self
    setattr(mod, base.__name__, W)
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(mod.main())
    fe = cap["s"].fill_engine
    orders = {o.order_id: o for o in fe.order_history}
    fills = sorted(fe.fill_history, key=lambda f: f.timestamp)
    exits = Counter(); status = Counter()
    for o in orders.values():
        status[(o.side.value, o.order_type.value, o.status.value)] += 1
    reentry, sameday_trail, last_stop_exit = 0, 0, {}
    dates = list(hi.index)
    for f in fills:
        o = orders.get(f.order_id); ot = o.order_type.value if o else "?"
        d = pd.Timestamp(f.timestamp).tz_localize(None)
        if f.side.value == "sell":
            exits[ot] += 1
            if ot != "market":
                last_stop_exit[f.instrument] = d
            if ot == "stop_trail" and o is not None:
                # l'anchor finale coincide col massimo del giorno di uscita?
                if abs(o._trail_anchor - hi.loc[d, f.instrument]) < 1e-9:
                    sameday_trail += 1
        else:
            prev = last_stop_exit.pop(f.instrument, None)
            if prev is not None and dates.index(d) - dates.index(prev) <= 2:
                reentry += 1
    print(f"\n== {name}")
    print("   uscite per tipo ordine:", dict(exits))
    print("   rientri <=2 barre dopo uno stop:", reentry)
    if exits.get("stop_trail"):
        print("   trailing scattati nella stessa barra che ha fissato il nuovo massimo:", sameday_trail, "/", exits["stop_trail"])
    print("   stato ordini (side,tipo,stato):", {f"{a}/{b}/{c}": n for (a, b, c), n in sorted(status.items())})

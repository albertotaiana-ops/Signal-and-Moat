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
if prices.date.dt.tz is not None:  # intraday
    prices["date"] = prices.date.dt.tz_localize(None)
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
            from intraday_payload import repo_specs
            if repo_specs(kw["instruments"]):
                kw["contract_specs"] = repo_specs(kw["instruments"])
            super().__init__(**kw); cap["s"] = self

        async def _fetch_market_data(self):
            from intraday_payload import build_payload, needs_adapter
            if not needs_adapter(self._granularity, self.instruments):
                return await super()._fetch_market_data()
            self._api_response = build_payload(DATA, self.instruments)
            self.session_id = self.dataset_id = None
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
            if ot not in ("market", "limit"):
                last_stop_exit[f.instrument] = d
            if ot == "stop_trail" and o is not None:
                # l'anchor finale coincide col massimo del giorno di uscita?
                if abs(o._trail_anchor - hi.loc[d, f.instrument]) < 1e-9:
                    sameday_trail += 1
        else:
            prev = last_stop_exit.pop(f.instrument, None)
            if prev is not None and dates.index(d) - dates.index(prev) <= 2:
                reentry += 1
    # posizione minima (negativa = vendite in eccesso, cioè short involontario)
    pos, min_pos = Counter(), 0.0
    for f in fills:
        pos[f.instrument] += f.quantity if f.side.value == "buy" else -f.quantity
        min_pos = min(min_pos, pos[f.instrument])
    # durata dei trade chiusi e posizioni tenute oltre la seduta
    opened, held, overnight, closed = {}, [], 0, 0
    pos = Counter()
    for f in fills:
        d = pd.Timestamp(f.timestamp).tz_localize(None)
        if pos[f.instrument] == 0:
            opened[f.instrument] = d
        pos[f.instrument] += f.quantity if f.side.value == "buy" else -f.quantity
        if pos[f.instrument] == 0:
            closed += 1
            overnight += d.date() != opened[f.instrument].date()
            held.append(dates.index(d) - dates.index(opened[f.instrument]))
    # ingresso OCO: nella barra del fill erano raggiungibili entrambe le gambe?
    n_oco, both = 0, 0
    pairs = {}
    for o in orders.values():
        if o.order_type.value == "oco" and o.oco_pair_id:
            pairs.setdefault(o.oco_pair_id, []).append(o)
    for f in fills:
        o = orders.get(f.order_id)
        if o and o.order_type.value == "oco":
            n_oco += 1
            legs = pairs[o.oco_pair_id]
            lim = next(x.limit_price for x in legs if x.limit_price is not None)
            stp = next(x.stop_price for x in legs if x.stop_price is not None)
            d = pd.Timestamp(f.timestamp).tz_localize(None)
            both += lo.loc[d, f.instrument] <= lim and hi.loc[d, f.instrument] >= stp
    # bracket: il giorno dell'ingresso stop e target non vengono controllati
    n_br, low_hit, high_hit, gaps = 0, 0, 0, []
    for o in orders.values():
        if o.tag.startswith("bracket_entry") and o.filled_qty > 0:
            n_br += 1
            d = next(pd.Timestamp(f.timestamp).tz_localize(None) for f in fills if f.order_id == o.order_id)
            tp, sl = o._bracket_children
            low_hit += lo.loc[d, o.instrument] <= sl.stop_price
            x = next((f for f in fills if f.order_id == sl.order_id), None)
            if lo.loc[d, o.instrument] <= sl.stop_price and x is not None:
                gaps.append((x.fill_price / sl.stop_price - 1) * 100)
            high_hit += hi.loc[d, o.instrument] >= tp.limit_price
    # trailing stop-limit: attivato nella barra di trigger o rimasto in attesa
    delayed = []
    for o in orders.values():
        if o.order_type.value == "stop_trail_limit" and o._limit_activated:
            delayed.append((o.instrument, o.status.value, round(o._activated_limit_price, 2)))
    print(f"\n== {name}")
    print("   posizione minima:", min_pos)
    if held:
        print(f"   trade chiusi: {closed}; chiusi in un giorno diverso dall'apertura: {overnight}; durata mediana in barre: {pd.Series(held).median():.0f}")
    if n_oco:
        print(f"   ingressi OCO: {n_oco}; barra con entrambe le gambe raggiungibili: {both}")
    if n_br:
        print(f"   bracket eseguiti: {n_br}; giorno d'ingresso con low<=stop: {low_hit}, con high>=target: {high_hit}")
    if gaps:
        print(f"   stop violati il giorno d'ingresso: uscita reale vs livello di stop, media {sum(gaps)/len(gaps):+.2f}%, peggiore {min(gaps):+.2f}%, migliore {max(gaps):+.2f}% (n={len(gaps)})")
    if delayed:
        print("   stop-limit trailing attivati (strumento, stato, limite):", delayed)
    print("   uscite per tipo ordine:", dict(exits))
    print("   rientri <=2 barre dopo uno stop:", reentry)
    if exits.get("stop_trail"):
        print("   trailing scattati nella stessa barra che ha fissato il nuovo massimo:", sameday_trail, "/", exits["stop_trail"])
    print("   stato ordini (side,tipo,stato):", {f"{a}/{b}/{c}": n for (a, b, c), n in sorted(status.items())})

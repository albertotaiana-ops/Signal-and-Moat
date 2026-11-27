# Risultati dei backtest: quantjourney-bt, strategie O01–O05

## 1. Setup del test (Step 3)

| Voce | Valore |
|:--|:--|
| Dati | Yahoo Finance via `yfinance` 1.8, `auto_adjust=True`, barre **giornaliere** |
| Universo | `SPY`, `QQQ`, `IWM`: l'universo dichiarato dalle 5 strategie (SPY è anche benchmark) |
| Periodo | **27/11/2024 → 25/11/2026**, 500 sedute (ultimi 2 anni) |
| Warm-up | Le prime ~50 barre servono a SMA50/RSI14, quindi i primi trade partono a gennaio/febbraio 2025 |
| Capitale iniziale | 100.000 $ (originale) |
| Motore | Il backtester del repository (`FillEngine` + `ExecutionSimulator`), **non un motore esterno** |
| Ambiente | `venv` Python 3.13, `pip install -e ".[reports,data]"` |
| File dati | `data/etf_2y_daily.csv` (formato locale del repo: `date,symbol,open,high,low,close,adj_close,volume`) |

**Dati e script già presenti nel repo:** c'è un launcher (`strategy.sh`) e un loader CSV locale, ma **non ci sono dati storici reali**: solo una fixture sintetica nei test. Di default i dati arrivano dall'API cloud `qj-api`, che richiede una API key. Per questo ho scaricato i dati da Yahoo e usato `source="local"`.

**Wrapper** (`wrappers/run_backtests.py`): importa il file originale, sostituisce la classe-strategia con una sottoclasse che cambia **solo parametri del costruttore** (fonte dati, periodo, commissione, report disattivati) e lancia il `main()` originale. Regole, sizing, slippage e indicatori restano invariati. Nessun file del repo originale è stato modificato.

**Due scenari di costo:**
- **A, commissione standard 0,1%:** `FixedBpsCommission(bps=10)` per ogni fill, più lo slippage originale della strategia (3–5 bps). È lo scenario richiesto.
- **B, costi originali:** quelli dichiarati nel file (1 bp oppure $0,005/azione).

**Metriche:** rendimento totale dalla curva NAV del motore. Sharpe annualizzato (√252) con **rf = 0**; tra parentesi lo Sharpe calcolato dal motore con **rf = 2%**. Max drawdown sul NAV giornaliero. Il win rate è calcolato sui **trade chiusi** (round-trip flat → long → flat), con P&L al netto di commissioni e slippage.

---

## 2. Risultati: scenario A (commissione 0,1% per trade)

| Strategia | Rend. totale | Sharpe (rf 0) | Sharpe motore (rf 2%) | Max DD | Win rate | Trade chiusi | Fill | Costi comm. $ |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| O01 SMA Cross | **+7,84%** | 0,64 | 0,32 | −4,96% | 58,3% | 12 | 24 | 446 |
| O02 RSI Reversion | −0,34% | −0,01 | −0,43 | −6,67% | 62,5%* | 8 | 19 | 228 |
| O03 Limit RSI Dip | +3,64% | 0,34 | −0,00 | −7,30% | 100,0%* | 14 | 31 | 471 |
| O04 Trend Pullback | +4,57% | **0,70** | 0,10 | −2,89% | 50,0% | 72 | 144 | 1.763 |
| O05 Stop Breakout | +2,63% | 0,50 | −0,24 | **−1,83%** | 61,3% | 62 | 124 | 1.246 |

\* *Win rate distorto:* O02 e O03 chiudono il periodo con **3 posizioni aperte in perdita ciascuna**, escluse dal conteggio dei trade chiusi (vedi §4). Contando anche le posizioni aperte a mercato: **O02 ≈ 45%** (5/11), **O03 ≈ 82%** (14/17).

## 3. Risultati: scenario B (costi originali) e benchmark

| Strategia | Rend. totale | Sharpe (rf 0) | Sharpe motore | Max DD | Win rate | Trade chiusi | Costi comm. $ |
|:--|--:|--:|--:|--:|--:|--:|--:|
| O01 SMA Cross | +8,26% | 0,67 | 0,35 | −4,87% | 58,3% | 12 | 24 |
| O02 RSI Reversion | −0,13% | 0,01 | −0,41 | −6,64% | 62,5% | 8 | 23 |
| O03 Limit RSI Dip | +4,02% | 0,37 | 0,03 | −7,27% | 100,0% | 14 | 47 |
| O04 Trend Pullback | +6,16% | 0,94 | 0,33 | −2,47% | 50,0% | 72 | 177 |
| O05 Stop Breakout | +3,75% | 0,70 | −0,04 | −1,63% | 64,5% | 62 | 124 |
| *Buy & Hold SPY* | *+22,45%* | *0,67* | | *−18,76%* | | | |
| *Buy & Hold QQQ* | *+26,73%* | *0,62* | | *−22,77%* | | | |
| *Buy & Hold IWM* | *+13,95%* | *0,42* | | *−27,34%* | | | |
| *Buy & Hold equal-weight* | *+21,04%* | *0,58* | | *−21,68%* | | | |

**Impatto delle commissioni (A rispetto a B):** costa poco alle strategie con pochi trade (O01 −0,4 pp, O02 −0,2 pp, O03 −0,4 pp). Pesa molto su quelle più attive: **O04 −1,6 pp** (Sharpe da 0,94 a 0,70) e **O05 −1,1 pp** (Sharpe da 0,70 a 0,50). Con 0,1% per lato, O04 spende in commissioni circa il 28% del suo profitto lordo.

### Esposizione media al mercato (scenario B)

| Strategia | Esposizione media | Esposizione massima |
|:--|--:|--:|
| O01 | 35,3% | 58,3% |
| O02 | 8,7% | 36,4% |
| O03 | 9,0% | 44,3% |
| O04 | 15,1% | 36,0% |
| O05 | 13,5% | 31,3% |

---

## 4. Lettura dei risultati
1. **Nessuna strategia batte il buy & hold in rendimento assoluto** in un biennio fortemente rialzista (SPY +22%). Il risultato è atteso, perché restano investite in media solo il 9–35% del capitale.
2. **Rispetto al rischio il quadro cambia.** O04 e O05 hanno drawdown 6–10 volte più bassi del benchmark, con Sharpe (rf 0) paragonabile o superiore a SPY nello scenario a costi originali. Lo Sharpe del motore, con rf al 2%, penalizza molto queste strategie a bassa esposizione: il cash non rende nel modello, quindi per gran parte del tempo restano sotto il tasso privo di rischio.
3. **O01** è la migliore in rendimento: è la più esposta e cavalca il trend del 2025–2026. Pochi trade, quindi poco sensibile ai costi.
4. **O02 e O03** (mean reversion senza stop) sono le più deboli. A fine periodo hanno posizioni aperte con perdite latenti fino al −9% (QQQ) e IWM in carico da settembre 2026. Il loro win rate "alto" è un artefatto della regola di uscita.
5. **Campione statistico ridotto:** 8–72 trade chiusi in 2 anni e un solo regime di mercato. I numeri vanno letti come **smoke test funzionale**, non come stima affidabile dell'edge.

---

## 5. Bug, errori di runtime e bias riscontrati

| # | Tipo | Strategia | Gravità | Descrizione |
|:--|:--|:--|:--:|:--|
| 1 | Errori di runtime | Tutte | ✅ nessuno | Le 5 strategie girano senza eccezioni né warning su dati locali in entrambi gli scenari |
| 2 | Look-ahead bias | Tutte | ✅ assente | Il motore esegue gli ordini decisi in *t* solo da *t+1*. Verificato sui fill: i market order sono eseguiti all'apertura del giorno dopo il segnale. O05 esclude correttamente la barra corrente dal massimo a 20 giorni |
| 3 | Bias di misura / payoff | O03 (e O02) | 🔴 alta | Assenza di stop loss e uscita solo in profitto: **win rate 100% illusorio**, perdite nascoste nelle posizioni aperte. Rischio di coda non limitato |
| 4 | Possibile bug sui dati | O05 | 🟠 media | Livello di breakout su `adj_close`, trigger su OHLC. Con dati raw più `adj_close` aggiustato lo stop scatta subito senza un breakout reale. Non si manifesta sui dati auto-adjusted usati qui |
| 5 | Bug logico | O01 | 🟡 bassa | `_prev_signal` parte da 0: alla prima barra valida compra senza un vero incrocio. Riscontrato il 12/02/2025 su SPY e QQQ |
| 6 | Bug logico | O04 | 🟡 bassa | Il buy-limit pendente non viene cancellato se il trend si rompe prima del fill, quindi un ingresso è possibile sotto la SMA50 |
| 7 | Survivorship / selezione | Tutte | 🟡 bassa | Universo di soli 3 ETF USA scelti ex-post, che sono sopravvissuti e performanti. Limitato, perché si tratta di indici |
| 8 | Dati aggiustati | Tutte | ℹ️ nota | Con prezzi auto-adjusted i dividendi entrano nel prezzo: approssimazione accettabile, ma l'esecuzione a commissione per azione (O01, O05) avviene su prezzi non storici |
| 9 | Metrica | Report del motore | ℹ️ nota | Lo Sharpe del motore usa rf = 2% senza remunerare il cash: strategie a bassa esposizione appaiono peggiori di quanto siano. Va tenuto presente nel confronto |

## 6. Raccomandazioni
- **O03 / O02:** aggiungere uno stop loss (es. −5%) o un time-exit prima di qualsiasi uso.
- **O05:** calcolare il canale sulla stessa base di prezzo dell'esecuzione (`high` o `close` non aggiustati), oppure usare sempre dati auto-adjusted.
- **O01:** inizializzare lo stato del segnale senza operare alla prima barra.
- **Validazione:** ripetere su 2001–2026, il periodo originale che include 2008, 2020 e 2022, e su altri regimi; usare gli esempi `wf_*` del repo per il walk-forward.

---

## 7. Riproducibilità
```bash
python -m venv venv && ./venv/bin/pip install -e "<quantjourney-bt>[reports,data]"
./venv/bin/python wrappers/download_data.py data/etf_2y_daily.csv
./venv/bin/python wrappers/run_backtests.py <quantjourney-bt> data/etf_2y_daily.csv results
```
In `results/` si trovano, per ogni strategia e scenario: curva NAV, blotter dei fill, round-trip, log, più `results.json` con tutte le metriche.

*Nota su BTC-USD ed EURUSD:* non li ho testati. Il loader locale del repo accetta solo "daily USD equity" e queste 5 strategie sono progettate esplicitamente per ETF azionari.

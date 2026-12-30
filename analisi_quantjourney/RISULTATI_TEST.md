# Risultati dei backtest: quantjourney-bt, strategie O01–O20

> Blocco 1 (O01–O05): §1–§6. Blocco 2 (O06–O10): §7. Blocco 3 (O11–O15): §8. **Blocco 4 (O16–O20): §9.** Classifica complessiva: §10. Setup identico salvo dove indicato (O15 §8.4; O16, O17, O19, O20 §9).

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

## 7. Blocco 2: strategie O06–O10

Stesso setup del §1: stessi dati, periodo, wrapper e due scenari di costo. Risultati grezzi in `results/batch_06_10/`. In più ho aggiunto `wrappers/diagnose_exits.py`, che legge lo storico ordini del motore per classificare le uscite.

### 7.1 Scenario A: commissione 0,1% per trade

| Strategia | Rend. totale | Sharpe (rf 0) | Sharpe motore (rf 2%) | Max DD | Win rate | Trade chiusi | Fill | Costi comm. $ |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| O06 Protective Stop Loss | **+6,54%** | 0,64 | 0,26 | −3,94% | 58,3% | 12 | 24 | 370 |
| O07 Stop-Limit Breakout | +2,20% | 0,42 | −0,32 | −2,10% | 52,8% | 53 | 106 | 1.060 |
| O08 Stop-Limit Protection | +4,35% | 0,50 | 0,06 | −3,71% | 50,0% | 12 | 24 | 362 |
| O09 Trailing Stop Trend | +4,12% | **0,81** | 0,03 | −2,88% | 58,3% | 12 | 24 | 362 |
| O10 RSI + Trailing Stop | −6,98% | −0,72 | −1,12 | −10,75% | 25,0% | 40 | 82 | 1.151 |

### 7.2 Scenario B: costi originali

| Strategia | Rend. totale | Sharpe (rf 0) | Sharpe motore | Max DD | Win rate | Trade chiusi | Costi comm. $ |
|:--|--:|--:|--:|--:|--:|--:|--:|
| O06 Protective Stop Loss | +6,85% | 0,67 | 0,29 | −3,86% | 58,3% | 12 | 24 |
| O07 Stop-Limit Breakout | +3,20% | 0,60 | −0,14 | −1,99% | 58,5% | 53 | 106 |
| O08 Stop-Limit Protection | +4,73% | 0,54 | 0,10 | −3,63% | 50,0% | 12 | 24 |
| O09 Trailing Stop Trend | +4,46% | 0,88 | 0,09 | −2,78% | 58,3% | 12 | 24 |
| O10 RSI + Trailing Stop | −6,01% | −0,62 | −1,03 | −10,37% | 27,5% | 40 | 116 |

Benchmark invariati: buy & hold SPY +22,45% con max DD −18,76%; equal-weight +21,04% con max DD −21,68%.

### 7.3 Diagnostica delle uscite (scenario B)

| Strategia | Esposizione media / max | Uscite per tipo | Note |
|:--|:--|:--|:--|
| O06 | 29,2% / 48,9% | 4 stop −5%, 8 incrocio | Nessuna posizione aperta a fine periodo |
| O07 | 13,7% / 31,6% | 53 a tempo (12 barre) | **120 buy stop-limit su 176 scaduti senza fill** |
| O08 | 25,1% / 46,8% | 5 stop-limit, 7 incrocio | Tutti gli stop-limit attivati sono stati eseguiti: nessun gap oltre il limite nel campione |
| O09 | 11,9% / 45,7% | **12 su 12 da trailing** | L'uscita per incrocio ribassista non scatta mai |
| O10 | 15,7% / 46,6% | 34 trailing, 6 RSI > 65 | **28 rientri entro ≤ 2 barre dopo lo stop**. 2 posizioni aperte a fine periodo, in leggero utile (+0,4% / +2,1%) |

### 7.4 Lettura dei risultati
1. **Esperimento controllato sulle uscite.** O01, O06, O08 e O09 hanno lo stesso ingresso SMA20/50 e cambiano solo l'uscita. Aggiungere uno stop **riduce il drawdown** (O01 −4,96% → O06 −3,94% → O08 −3,71% → O09 −2,88%) **a costo di rendimento** (+7,84% → +6,54% → +4,35% → +4,12%). Il trailing 4% di O09 ottiene lo Sharpe migliore di tutte e 10 le strategie, ma resta investito solo l'11,9% del tempo: è un'uscita molto "nervosa" per ETF azionari.
2. **O07 rispetto a O05.** Il limite di prezzo sull'ingresso dimezza circa il numero di trade e riduce il rendimento (+2,20% contro +2,63% nello scenario A). In questo campione il fill risk ha tolto più trade buoni che cattivi.
3. **O10 è la peggiore delle 10.** Il trailing stop del 5% applicato a ingressi su ipervenduto viene colpito di continuo dalla prosecuzione del ribasso. Il rientro immediato moltiplica le perdite: P&L mediano −423 $ per trade. Non è un problema di parametri ma di logica (vedi §7.5).
4. **Commissioni 0,1%:** impatto contenuto sulle strategie SMA (−0,3/−0,4 pp), più alto su O07 (−1,0 pp) e O10 (−1,0 pp).

### 7.5 Bug, errori di runtime e bias: blocco 2

| # | Tipo | Strategia | Gravità | Descrizione |
|:--|:--|:--|:--:|:--|
| 10 | Errori di runtime | O06–O10 | ✅ nessuno | Tutte girano senza eccezioni in entrambi gli scenari |
| 11 | Look-ahead bias | O06–O10 | ✅ assente | Stessa esecuzione a *t+1* del blocco 1. O07 esclude la barra corrente dal canale |
| 12 | Bug logico (churn) | O10 | 🔴 alta | Dopo lo stop l'RSI è ancora sotto 38 e la strategia ricompra subito: 28 rientri su 34 stop. Serve un cooldown o un ingresso a "incrocio" dell'RSI |
| 13 | Assunzione intrabar | O09, O10 (motore) | 🟠 media | Il trailing viene aggiornato con il massimo della barra e poi verificato sul minimo della stessa barra, presumendo che il massimo venga prima. Su dati giornalieri il percorso è ignoto. Caso verificatosi in 6 uscite su 34 per O10 e in 0 su 12 per O09 |
| 14 | Possibile bug sui dati | O07 | 🟠 media | Canale su `adj_close` con trigger su OHLC, come O05. Con un limite stretto (+0,4%), dati non aggiustati farebbero anche scadere gli ordini |
| 15 | Rischio di esecuzione | O08 | 🟡 bassa | Lo stop-limit può non essere eseguito su un gap. Il flag `_has_stop_limit` resta True e la protezione non viene ripiazzata. Non è successo nel campione |
| 16 | Bug logico | O06, O08, O09 | 🟡 bassa | Ingresso alla prima barra valida senza un vero incrocio (come O01, 12/02/2025) |
| 17 | Bug logico | O06, O08, O09, O10 | 🟡 bassa | Priorità `elif`: nella barra di aggancio dello stop, l'uscita a segnale viene ignorata |
| 18 | Fragilità | O06, O08, O09, O10 | ℹ️ nota | Lo stato degli stop è tenuto in flag locali e non verificato sugli ordini attivi del motore |

---

## 8. Blocco 3: strategie O11–O15

O11–O14 usano lo stesso setup dei blocchi precedenti (`results/batch_11_15/`). O15 richiede dati intraday ed è riportata a parte (§8.4).

### 8.1 Scenario A: commissione 0,1% per trade

| Strategia | Rend. totale | Sharpe (rf 0) | Sharpe motore (rf 2%) | Max DD | Win rate | Trade chiusi | Fill | Costi comm. $ |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| O11 Trailing Stop-Limit | +3,77% | 0,80 | −0,04 | −2,81% | 58,3% | 12 | 24 | 362 |
| O12 Bracket Trend | **+4,74%** | **1,23** | 0,19 | −2,75% | 66,7% | 12 | 24 | 361 |
| O13 Bracket RSI Reversion | −7,03% | −0,99 | −1,54 | −8,09% | 33,3% | 39 | 78 | 1.104 |
| O14 OCO Dip or Breakout | +2,08% | 0,28 | −0,22 | −5,01% | 57,0% | 79 | 160 | 1.575 |

### 8.2 Scenario B: costi originali

| Strategia | Rend. totale | Sharpe (rf 0) | Sharpe motore | Max DD | Win rate | Trade chiusi | Costi comm. $ |
|:--|--:|--:|--:|--:|--:|--:|--:|
| O11 Trailing Stop-Limit | +4,10% | 0,87 | 0,02 | −2,72% | 58,3% | 12 | 36 |
| O12 Bracket Trend | +5,14% | 1,32 | 0,29 | −2,66% | 66,7% | 12 | 24 |
| O13 Bracket RSI Reversion | −6,09% | −0,86 | −1,41 | −7,41% | 33,3% | 39 | 111 |
| O14 OCO Dip or Breakout | +3,50% | 0,46 | −0,05 | −4,91% | 57,0% | 79 | 160 |

O14 chiude il periodo con 2 posizioni aperte, escluse dal win rate.

### 8.3 Diagnostica e lettura

| Strategia | Esposizione media / max | Uscite | Note |
|:--|:--|:--|:--|
| O11 | 11,0% / 45,7% | 12 trailing stop-limit | Tutti eseguiti: rischio gap non testato |
| O12 | 6,4% / 44,8% | 8 take profit, 4 stop | Nessun TP/SL violato il giorno d'ingresso |
| O13 | 4,8% / 45,0% | 13 take profit, 26 stop | 20 rientri entro 2 barre dallo stop; 10 stop violati il giorno d'ingresso |
| O14 | 17,1% / 30,8% | 79 a tempo | 81 ingressi OCO; 100 ordini scaduti |

1. **O12** ha lo Sharpe più alto di tutte le strategie giornaliere (1,23), ma con **12 soli trade** e il 6,4% di esposizione media: il dato è fragile e non basta per preferirla.
2. **O11 contro O09:** il limite sul trailing non ha cambiato quasi nulla (+3,77% contro +4,12%), perché nel campione non ci sono stati gap oltre il limite.
3. **O13** è la peggiore delle strategie giornaliere. Stessa debolezza di O10: compra l'ipervenduto con uno stop stretto e ricompra subito.
4. **O14** non ha un segnale di ingresso. Il suo risultato riflette soprattutto l'esposizione a un mercato rialzista.

### 8.4 O15: intraday 5 minuti

- **Dati:** Yahoo, 41 sedute dal **28/10/2026 al 24/12/2026**, 3.122 barre per simbolo. La finestra del file originale non è più scaricabile.
- **Adattatore:** `wrappers/intraday_payload.py` aggira il vincolo "solo giornaliero" del loader locale; strategia e motore invariati.
- **Sharpe** calcolato sui rendimenti giornalieri, annualizzato √252. Su 41 sedute è **statisticamente quasi privo di significato**.

| Scenario | Rendimento | Sharpe (rf 0) | Max DD | Win rate | Trade chiusi | Commissioni $ |
|:--|--:|--:|--:|--:|--:|--:|
| A: 0,1% | **−9,75%** | −7,40 | −9,95% | 31,9% | 182 | 6.818 |
| B: originali | −3,36% | −3,57 | −3,65% | 32,4% | 182 | 364 |
| Buy & Hold SPY, stesse sedute | −4,16% | −0,87 | −10,89% | | | |

- Volume scambiato circa 7 milioni di $ su 100.000 $ di capitale. Il solo slippage stimato è circa 1.200 $.
- La perdita resta negativa **anche prima dei costi** (circa −1,8%): non è solo un problema di commissioni.
- Con lo 0,1% per trade le commissioni da sole valgono il 6,8% del capitale in due mesi.
- Win rate del 32% contro un pareggio teorico del 40% (target 0,6%, stop 0,4%, **senza** costi).

### 8.5 Bug e bias: blocco 3

| # | Tipo | Strategia | Gravità | Descrizione |
|:--|:--|:--|:--:|:--|
| 19 | Look-ahead bias | O11–O15 | ✅ assente | Esecuzione dalla barra successiva al segnale |
| 20 | Errore di runtime | O15 | ℹ️ atteso | `ValueError: Local data supports daily equity data only` con il loader locale; risolto con l'adattatore |
| 21 | Bug logico (churn) | O13, O15 | 🔴 alta | Rientro immediato dopo lo stop: 20/26 e 92/121 |
| 22 | Limite del motore | O12, O13, O15 | 🟠 media | Stop e TP del bracket attivi solo dalla barra successiva all'ingresso. O13: uscita media 2,57% sotto lo stop nei 9 casi violati. O15: 0,07% in 14 casi |
| 23 | Rischio non gestito | O15 | 🟠 media | Nessuna chiusura a fine seduta: 22 trade tenuti overnight |
| 24 | Riproducibilità | O15 | 🟠 media | Periodo hardcoded non più scaricabile; `_recent_period()` è codice morto |
| 25 | Assunzione ottimistica | O14 (motore) | 🟡 bassa | Con entrambe le gambe OCO raggiungibili vince il limit (2 casi su 81) |
| 26 | Path dependence | O14 | 🟡 bassa | Gli ingressi dipendono dalla data di inizio (`bar_count % 5`) |
| 27 | Rischio di esecuzione | O11 | 🟡 bassa | Stop-limit non eseguito su gap, protezione non ripiazzata (non verificatosi) |

---

## 9. Blocco 4: strategie O16–O20

Risultati grezzi in `results/batch_16_20/`. Stesso periodo di 2 anni, con queste differenze:

| Strategia | Dati | Adattamenti |
|:--|:--|:--|
| O16 | ETF, barre 30m, 41 sedute (28/10–24/12/2026) | adattatore intraday |
| O17 | 8 ETF giornalieri (`etf8_2y_daily.csv`) | nessuno |
| O18 | stesso file di O01 | nessuno |
| O19 | 4 coppie FX (`fx_2y_daily.csv`) | adattatore simboli + specifiche `COMMON_SPECS` |
| O20 | 4 future continui (`futures_2y_daily.csv`) | adattatore simboli + specifiche `COMMON_SPECS` |

Per questo blocco ho anche corretto il calcolo dei trade chiusi nel wrapper: ora gestisce posizioni short, inversioni in un solo fill e moltiplicatori di contratto. Per le strategie solo long precedenti il metodo è equivalente.

### 9.1 Risultati

| Strategia | Scenario | Rend. | Sharpe (rf 0) | Sharpe motore | Max DD | Win rate | Trade chiusi | Fill |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|
| O16 30m Breakout | A 0,1% | −1,19% | −0,35 | −0,56 | −7,70% | 46,6% | 58 | 192 |
| | B orig. | +3,96% | 1,43 | 1,56 | −4,89% | 51,7% | 58 | 192 |
| O17 Monthly Rotation | A 0,1% | **+22,73%** | 0,86 | 0,71 | −13,86% | 62,5% | 8 | 19 |
| | B orig. | +23,40% | 0,88 | 0,73 | −13,66% | 62,5% | 8 | 19 |
| O18 Signal Change | A 0,1% | +7,95% | 0,65 | 0,33 | −4,94% | 58,3% | 12 | 24 |
| | B orig. | +8,35% | 0,68 | 0,36 | −4,85% | 58,3% | 12 | 24 |
| O19 FX Momentum | A 0,1% | −6,78% | −1,23 | −1,95 | −9,63% | 23,4% | 94 | 99 |
| | B orig. | −3,86% | −0,69 | −1,43 | −6,93% | 30,9% | 94 | 103 |
| O20 Futures Donchian | A 0,1% | +1,32% | 0,12 | −0,10 | −14,40% | 45,0% | 20 | 155 |
| | B orig. | +1,29% | 0,12 | −0,10 | −15,21% | 40,0% | 20 | 172 |

Posizioni aperte a fine periodo, escluse dal win rate: O16 1, O17 3, O19 4, O20 3.

### 9.2 Benchmark: buy & hold equal-weight sullo stesso universo

| Strategia | Intero periodo | Finestra attiva (dal primo trade) |
|:--|:--|:--|
| O16 | −4,79% (41 sedute) | stessa |
| O17 | +22,47%, Sharpe 0,98, DD −11,11% | dal 02/07/2025: +13,13%, Sharpe 0,91, DD −10,43% |
| O19 | +1,30%, DD −7,64% | dal 28/05/2025: −2,79%, DD −7,64% |
| O20 | +25,19%, Sharpe 0,78, DD −17,28% | dal 28/02/2025: +22,38%, Sharpe 0,78, DD −17,12% |

### 9.3 Lettura

1. **O17** è la prima strategia il cui rendimento eguaglia o supera il buy & hold (+22,7% contro +13,1% nella finestra attiva), con Sharpe simile e drawdown più alto. Ha però solo 8 trade chiusi, un universo scelto a posteriori e un periodo in cui materie prime ed emergenti sono saliti molto: **non è evidenza di un edge**.
2. **O16:** il risultato positivo nello scenario B dipende da ordini duplicati e leva fino a 181%. Con lo 0,1% diventa negativo (5.200 $ di commissioni su 100.000 $).
3. **O18** replica O01 (+8,35% contro +8,26%): la differenza è il solo slippage.
4. **O19** perde anche prima dei costi (circa −3,7%). La commissione dello 0,1% è molto superiore agli spread reali FX: lo scenario B è il più realistico.
5. **O20:** i costi quasi uguali nei due scenari non significano che le commissioni non contino (1.200 $ contro 23.900 $). Cambiando il NAV cambia l'arrotondamento dei contratti, e quindi il percorso dei trade: il risultato è **molto instabile**.

### 9.4 Bug e bias: blocco 4

| # | Tipo | Strategia | Gravità | Descrizione |
|:--|:--|:--|:--:|:--|
| 28 | Look-ahead bias | O16–O20 | ✅ assente | Canali calcolati escludendo la barra corrente; esecuzione dalla barra successiva |
| 29 | Ordini duplicati | O16 | 🔴 alta | Nessun `_has_pending`: 75 acquisti aggiuntivi, esposizione lorda fino a 181% |
| 30 | Limite non applicato | Tutte (motore) | 🔴 alta | `max_position_size` ignorato in modalità ordini |
| 31 | Sizing a zero | O20 | 🟠 media | 0 contratti chiude la posizione e perde la direzione |
| 32 | Leva involontaria | O17 | 🟡 bassa | Esposizione fino a 109%, posizioni mantenute non ribilanciate |
| 33 | Whipsaw | O19 | 🟡 bassa | Segnale senza banda di tolleranza |
| 34 | Qualità dei dati | O19 | 🟠 media | Nelle barre FX giornaliere di Yahoo la chiusura coincide quasi con l'apertura (scarto mediano 0,2–2% del range, contro ~47% sugli ETF). Il segnale «sulla chiusura» usa di fatto il prezzo di inizio giornata: un ritardo di circa un giorno, e risultati FX poco affidabili |
| 35 | Qualità dei dati | O20 | ℹ️ nota | Serie continue senza rettifica dei roll: i salti di contratto entrano in PnL e segnali |
| 36 | Riproducibilità | O16 | 🟠 media | Periodo hardcoded non più scaricabile |

---

## 10. Classifica complessiva (scenario A: commissione 0,1%)

### 10.1 Stesso universo e periodo (SPY/QQQ/IWM, giornaliero, 15 strategie)

| # | Strategia | Tipologia | Rend. | Sharpe (rf 0) | Max DD |
|:--|:--|:--|--:|--:|--:|
| 1 | O12 Bracket Trend | Trend | +4,74% | 1,23 | −2,75% |
| 2 | O09 Trailing Stop Trend | Trend | +4,12% | 0,81 | −2,88% |
| 3 | O11 Trailing Stop-Limit | Trend | +3,77% | 0,80 | −2,81% |
| 4 | O04 Limit Trend Pullback | Trend | +4,57% | 0,70 | −2,89% |
| 5 | O18 Signal Change | Trend | +7,95% | 0,65 | −4,94% |
| 6 | O01 Market SMA Cross | Trend | +7,84% | 0,64 | −4,96% |
| 7 | O06 Protective Stop Loss | Trend | +6,54% | 0,64 | −3,94% |
| 8 | O05 Stop Breakout | Breakout | +2,63% | 0,50 | −1,83% |
| 9 | O08 Stop-Limit Protection | Trend | +4,35% | 0,50 | −3,71% |
| 10 | O07 Stop-Limit Breakout | Breakout | +2,20% | 0,42 | −2,10% |
| 11 | O03 Limit RSI Dip | Mean reversion | +3,64% | 0,34 | −7,30% |
| 12 | O14 OCO Dip or Breakout | Ibrida | +2,08% | 0,28 | −5,01% |
| 13 | O02 Market RSI Reversion | Mean reversion | −0,34% | −0,01 | −6,67% |
| 14 | O10 RSI + Trailing Stop | Ibrida | −6,98% | −0,72 | −10,75% |
| 15 | O13 Bracket RSI Reversion | Mean reversion | −7,03% | −0,99 | −8,09% |

### 10.2 Universi o timeframe diversi (non confrontabili tra loro)

| Strategia | Universo | Rend. | Sharpe | Max DD |
|:--|:--|--:|--:|--:|
| O17 Monthly Rotation | 8 ETF, giornaliero | +22,73% | 0,86 | −13,86% |
| O20 Futures Donchian | 4 future, giornaliero | +1,32% | 0,12 | −14,40% |
| O19 FX Momentum | 4 coppie FX, giornaliero | −6,78% | −1,23 | −9,63% |
| O16 30m Breakout | ETF, 30m, 41 sedute | −1,19% | −0,35 | −7,70% |
| O15 5m Bracket | ETF, 5m, 41 sedute | −9,75% | −7,40 | −9,95% |

**Sintesi sulle 20 strategie a ordini:** sono template didattici, utili per imparare i tipi di ordine e non pronti per operare. Nel campione il trend-following va meglio della mean-reversion, ma con 8–94 trade per strategia e un solo regime di mercato le differenze **non sono statisticamente distinguibili**.

---

## 12. Strategie a pesi: W01–W05

**Setup:** dati Yahoo dal **03/01/2022** (riscaldamento) e metriche misurate solo su **27/11/2024 → 25/11/2026**. Wrapper `wrappers/run_weights.py`, risultati in `results/batch_w01_05/`. Scenario A: 0,1% per operazione (`FixedBpsWeightCostModel`). Scenario B: default del motore, 1 bp. **Senza slippage**, a differenza delle strategie a ordini: i due gruppi non sono direttamente confrontabili.

| Strategia | Scenario | Rend. | Sharpe (rf 0) | Max DD | Win rate | Posizioni chiuse | Ribilanciamenti | Operazioni | Costi $ |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| W01 Daily SMA | A | +8,95% | 0,40 | −16,05% | 46,7% | 15 | 500 | 3.505 | 1.298 |
| | B | +9,91% | 0,44 | −15,91% | 46,7% | 15 | 500 | 3.505 | 132 |
| W02 Monthly Drift | A | +15,73% | 0,71 | −12,71% | 41,7% | 12 | 43 | 262 | 788 |
| | B | +16,46% | 0,74 | −12,67% | 41,7% | 12 | 43 | 262 | 80 |
| W03 Weekly RSI | A | +15,75% | 0,61 | −14,17% | 75,6% | 41 | 104 | 328 | 2.992 |
| | B | +17,91% | 0,68 | −14,08% | 75,6% | 41 | 104 | 328 | 311 |
| W04 Dual Momentum | A | +15,72% | 0,53 | −24,20% | 60,0% | 5 | 8 | 21 | 741 |
| | B | +16,23% | 0,54 | −24,07% | 60,0% | 5 | 8 | 21 | 74 |
| W05 Inverse Vol | A | **+16,39%** | **1,00** | **−7,04%** | n/d | 0 | 24 | 192 | 248 |
| | B | +16,60% | 1,01 | −7,01% | n/d | 0 | 24 | 192 | 25 |

*Win rate:* calcolato sulle posizioni chiuse (peso da positivo a zero) nella finestra; quelle già aperte all'inizio sono valorizzate dal primo giorno. Le posizioni ancora aperte non sono incluse. W05 non chiude mai, quindi il dato non esiste.

**Benchmark, buy & hold equal-weight sulla stessa finestra**

| Universo | Rend. | Sharpe | Max DD |
|:--|--:|--:|--:|
| 9 settoriali (W01, W03) | +20,27% | 0,75 | −15,74% |
| 8 multi-asset (W02, W04, W05) | +22,47% | 0,98 | −11,11% |

**Lettura**
1. **Nessuna batte il proprio benchmark in rendimento.**
2. **W05** è l'unica che migliora il profilo di rischio: Sharpe circa pari (1,00 contro 0,98), drawdown −7% contro −11%, a fronte di 6 punti di rendimento in meno.
3. **W01** ribilancia ogni giorno (3.505 operazioni) e ottiene il risultato peggiore.
4. **W04** ha il drawdown più alto (−24%): due soli asset in portafoglio.
5. **W03:** win rate alto ma senza stop loss, stessa cautela di O02 e O03.

**Bug e bias**

| # | Tipo | Strategia | Gravità | Descrizione |
|:--|:--|:--|:--:|:--|
| 37 | Look-ahead bias | W01–W05 | ✅ assente | `shift(1)` sui pesi |
| 38 | Errori di runtime | W01–W05 | ✅ nessuno | |
| 39 | Concentrazione | W04 | 🟠 media | Due asset, peso fino al 54% per deriva tra trimestri |
| 40 | Costi ottimistici di default | Modalità pesi | 🟠 media | 1 bp e nessuno slippage |
| 41 | Turnover | W01 | 🟡 bassa | Ribilanciamento giornaliero senza soglia |
| 42 | Nessuno stop loss | W01–W05 | ℹ️ nota | Uscite solo a segnale o a calendario |

**Riproduzione**
```bash
./venv/bin/python wrappers/download_weights.py data
./venv/bin/python wrappers/run_weights.py <quantjourney-bt@8d1a600> results/batch_w01_05 \
  data/sectors_long_daily.csv:example_weights_01_sma_daily data/etf8_long_daily.csv:example_weights_02_monthly_drift_etf \
  data/sectors_long_daily.csv:example_weights_03_weekly_rsi_reversion data/etf8_long_daily.csv:example_weights_04_quarterly_dual_momentum \
  data/etf8_long_daily.csv:example_weights_05_monthly_inverse_vol
```

---

## 13. Verifica di O17 sul periodo lungo

Dati Yahoo dal 06/02/2006, metriche dal 2007, fino al 25/11/2026, commissione 0,1%. Script `wrappers/verify_o17.py`, risultati in `results/o17/`.

| Test | CAGR | Sharpe (rf 0) | Max DD |
|:--|--:|--:|--:|
| Periodo originale del file 2007–2025, costi originali | 8,62% | 0,68 | −28,22% |
| Periodo originale del file 2007–2025, 0,1% | 8,07% | 0,64 | −29,41% |
| 2007–2026 con riscaldamento | 8,36% | 0,63 | −29,41% |
| di cui 2007–2016 / 2017–2026 | 9,22% / 7,48% | 0,66 / 0,60 | −21,09% / −29,41% |
| Variante senza leva | 7,96% | 0,63 | −29,17% |
| Buy & hold SPY | 10,48% | 0,61 | −55,19% |
| 8 ETF equal-weight, ribilanciati ogni mese | 6,23% | 0,55 | −37,46% |
| 60/40 SPY/IEF, ribilanciato ogni mese | 8,00% | **0,76** | −32,17% |

**Sensibilità ai parametri** (da aprile 2007)
- 16 combinazioni di `LOOKBACK` (63–252) e `TOP_N` (2–5): Sharpe da 0,44 a 0,77, max DD da −22,7% a −38,2%. I valori del file (126, 3) danno 0,63: una scelta nella media.
- Giorno di ribilanciamento (barra del mese 0, 4, 9, 14): Sharpe 0,63 / 0,63 / **0,47** / 0,60. Il risultato dipende in parte dal giorno scelto.

**Lettura:** la O17 regge sul periodo lungo, con drawdown circa dimezzato rispetto a SPY (nel 2008: +14% contro −37%), ma rende meno di SPY e **non batte un semplice 60/40**. Nel 2022 ha perso il 18% come SPY. Resta un universo di ETF scelto con il senno di poi. L'esposizione supera il 100% nel 98% dei giorni (media 104%, massimo 117%); non ho verificato se il motore addebita un costo sulla cassa negativa.

## 14. Combinazioni di O17 con W01–W05

**Regole fissate prima di vedere i risultati:** capitale in parti uguali, ribilanciato a fine mese (0,1% sul capitale spostato); tutte le 57 combinazioni da 2 a 6; scelta sul 2007–2016, controllo sul 2017–2026. Si combinano le curve NAV (`wrappers/combine.py`, `results/combo/`), non un portafoglio eseguito con ordini netti. Le gambe W sono senza slippage.

**Strategie singole sul periodo lungo** (02/04/2007 → 25/11/2026)

| | CAGR | Sharpe | Max DD |
|:--|--:|--:|--:|
| O17 | 8,28% | 0,63 | −29,41% |
| W01 | 8,56% | 0,66 | −32,88% |
| W02 | 4,70% | 0,50 | −19,79% |
| W03 | 6,20% | 0,46 | **−49,75%** |
| W04 | 2,55% | 0,24 | −42,85% |
| W05 | 5,42% | 0,69 | −20,44% |

**Combinazioni principali**

| Combinazione | CAGR | Sharpe | Max DD | Sharpe 07–16 | Sharpe 17–26 | Ultimi 2 anni: CAGR / Sharpe / DD |
|:--|--:|--:|--:|--:|--:|:--|
| **O17+W01+W05** | 7,58% | **0,75** | **−21,05%** | 0,75 | 0,75 | 9,51% / 0,92 / −9,38% |
| O17+W01 | 8,58% | 0,72 | −25,41% | 0,72 | 0,72 | 10,19% / 0,85 / −11,03% |
| O17+W05 | 6,94% | 0,70 | −20,60% | 0,72 | 0,69 | 12,09% / 1,09 / −10,11% |
| W01+W05 | 7,10% | 0,73 | −23,60% | 0,69 | 0,77 | 6,20% / 0,67 / −10,62% |
| O17+W03+W05 | 6,89% | 0,71 | −25,73% | 0,62 | 0,79 | 10,73% / 1,05 / −9,01% |
| Tutte e sei | 6,21% | 0,62 | −24,88% | 0,56 | 0,69 | 8,76% / 0,82 / −10,15% |
| *60/40 SPY/IEF* | 8,04% | 0,76 | −32,17% | 0,65 | 0,87 | 7,53% / 0,74 / −10,57% |
| *Buy & hold SPY* | 10,57% | 0,61 | −55,19% | 0,43 | 0,82 | 10,53% / 0,66 / −18,75% |

**Lettura**
1. **O17+W01+W05** è prima sia sulla prima metà sia sul periodo intero, con Sharpe uguale nelle due metà (0,75).
2. Rispetto al 60/40 ha Sharpe pari (0,75 contro 0,76), drawdown molto più basso (−21% contro −32%) e circa 0,5 punti l'anno in meno. Nel 2017–2026 il 60/40 ha fatto meglio (0,87 contro 0,75).
3. Il vantaggio della combinazione è la **riduzione del drawdown**, non un rendimento in più.
4. O17 e W02 sono quasi la stessa cosa (correlazione 0,85). La meno correlata a O17 è W03 (0,25), che però da sola arriva a −50%.
5. Aggiungere tutto peggiora: W04 abbassa il risultato.
6. Cautele: 57 combinazioni provate, correlazione di rango dello Sharpe tra le due metà solo 0,59; le differenze di pochi centesimi di Sharpe non sono significative. Anche le strategie di partenza sono state scelte conoscendo il periodo.

---

## 11. Riproducibilità
```bash
python -m venv venv && ./venv/bin/pip install -e "<quantjourney-bt>[reports,data]"
./venv/bin/python wrappers/download_data.py data/etf_2y_daily.csv
./venv/bin/python wrappers/run_backtests.py <quantjourney-bt> data/etf_2y_daily.csv results
# blocco 2
./venv/bin/python wrappers/run_backtests.py <quantjourney-bt> data/etf_2y_daily.csv results/batch_06_10 \
  example_orders_06_stop_loss_protection,example_orders_07_stop_limit_breakout,example_orders_08_stop_limit_protection,example_orders_09_trailing_stop_trend,example_orders_10_trailing_stop_rsi
./venv/bin/python wrappers/diagnose_exits.py <quantjourney-bt> data/etf_2y_daily.csv <strategie separate da virgola>
# blocco 3
./venv/bin/python wrappers/run_backtests.py <quantjourney-bt> data/etf_2y_daily.csv results/batch_11_15 \
  example_orders_11_trailing_stop_limit,example_orders_12_bracket_trend,example_orders_13_bracket_rsi_reversion,example_orders_14_oco_dip_or_breakout
./venv/bin/python wrappers/download_intraday.py data/etf_5m.csv
./venv/bin/python wrappers/run_backtests.py <quantjourney-bt> data/etf_5m.csv results/batch_11_15_intraday example_orders_15_intraday_5m_bracket_reversion
```
In `results/` si trovano, per ogni strategia e scenario: curva NAV, blotter dei fill, round-trip, log, più `results.json` con tutte le metriche.

Blocco 4:
```bash
./venv/bin/python wrappers/download_batch4.py data
# un comando per strategia: run_backtests.py <repo> data/<file>.csv results/batch_16_20/o16..o20 <strategia>
./venv/bin/python wrappers/analyze_batch4.py
```

*I dati intraday cambiano a ogni download (finestra mobile); il file usato è `data/etf_5m.csv`.*

*Nota su BTC-USD:* non testato, nessuna delle 20 strategie a ordini lo prevede. EURUSD è coperto da O19.

**Periodo lungo e combinazioni**
```bash
./venv/bin/python wrappers/download_long.py data
./venv/bin/python wrappers/verify_o17.py <quantjourney-bt@8d1a600> data/etf8_2006_daily.csv results/o17
EVAL_START=2007-04-02 ./venv/bin/python wrappers/run_weights.py <repo> <dir_w_long> <csv>:<strategia> ...   # sectors_2005 per W01/W03, etf8_2006 per le altre
./venv/bin/python wrappers/combine.py <dir_w_long> results/o17/o17_nav_2006_2026.csv data/etf8_2006_daily.csv results/combo
```

# Analisi e classificazione delle strategie: quantjourney-bt

**Repository analizzato:** [QuantJourneyOrg/quantjourney-bt](https://github.com/QuantJourneyOrg/quantjourney-bt), versione `0.13.1`, clone del 27/11/2026, branch `main`
**Perimetro:** la cartella `/strategies` contiene **51 strategie** (26 a pesi, 20 a ordini, 5 walk-forward). Analisi progressiva a blocchi di 5 file in ordine alfabetico. **Strategie a pesi: coperte W01–W05 (§5).** **Strategie a ordini: tutte le 20 coperte:** blocco 1 `example_orders_01` … `05`, blocco 2 `06` … `10`, blocco 3 `11` … `15`, blocco 4 `16` … `20`.

---

## 1. Esplorazione del repository (Step 1)

| Elemento | Contenuto |
|:--|:--|
| `backtester/` | Motore proprietario (≈ 2.400 righe in `core.py`): fill engine con ordini market/limit/stop/stop-limit/trailing/bracket/OCO, modelli di slippage e commissioni, ledger contabile, metriche e report |
| `strategies/` | 51 esempi autonomi più un `README.md` con l'idea di ciascuno |
| `tests/` | ~20 file pytest (motore, esecuzione, dati locali). Una sola fixture di prezzi: `tests/fixtures/observations/prices_two_years.csv`, **sintetica** |
| `_local/` | Script `download_yfinance.py` per un universo fisso di 50 titoli. **Nessun dato reale versionato** |
| `strategy.py` / `strategy.sh` | Launcher CLI (`--check`, `--data-file`, `--sample-data`, `--all`) |
| Dipendenze | `requirements.txt` / `pyproject.toml`: `pandas`, `numpy`, `scipy`, `matplotlib`, `seaborn`, `httpx`, `pydantic`, `quantjourney_ti` (indicatori). Extra opzionali: `yfinance`, `pyarrow`, `optuna`. Python ≥ 3.11 |
| Fonte dati di default | API cloud `qj-api`, che richiede `QJ_API_KEY`. In alternativa CSV/Parquet locale (`source="local"`) |

**Modello di esecuzione** (`backtester/execution/simulator.py` e `fill_engine.py`). Per ogni barra *t* il ciclo è:
costruzione barra → **esecuzione degli ordini pendenti sull'OHLC di t** → mark-to-market del NAV alla chiusura di t → callback `_compute_orders(t)`.

Ne segue che un ordine generato sulla chiusura di *t* può essere eseguito solo da *t+1* in poi: i market order all'apertura, i limit/stop al prezzo di trigger o a un'apertura migliore. Lo slippage all'apertura usa il volume della barra precedente. **Il motore è quindi strutturalmente privo di look-ahead nell'esecuzione.** L'ho verificato sui fill reali: rapporto mediano prezzo di fill / apertura del giorno = 1,000 (± slippage).

---

## 2. Tabella riassuntiva

| # | Strategia | Tipologia | Ingresso | Uscita | Ordini | Stop Loss | Take Profit | Position sizing | Stato |
|:--|:--|:--|:--|:--|:--|:--:|:--:|:--|:--|
| O01 | Market SMA Crossover | Trend Following | SMA20 incrocia sopra SMA50 | SMA20 incrocia sotto SMA50 | Market | ❌ | ❌ | 18% NAV per ETF (cap 25%) | ✅ Funzionante, bug minore |
| O02 | Market RSI Reversion | Mean Reversion | RSI14 < 35 | RSI14 > 60 | Market | ❌ | ❌ (uscita a segnale) | 12% NAV (cap 20%) | ✅ Funzionante |
| O03 | Limit RSI Dip Buyer | Mean Reversion (passiva) | RSI14 < 40, buy-limit −1,5% sotto la chiusura (valido 3 barre) | Sell-limit +3% sul prezzo medio, rinnovato ogni 3 barre | Limit | ❌ | ✅ +3% | 15% NAV (cap 25%) | ⚠️ Funzionante, rischio strutturale |
| O04 | Limit Trend Pullback | Trend Following con ingresso su pullback | Close > SMA50, buy-limit −1% (valido 2 barre) | TP limit +4%, oppure market se close < SMA50 | Limit + Market | ✅ implicito (rottura SMA50) | ✅ +4% | 12% NAV (cap 20%) | ✅ Funzionante, difetto logico minore |
| O05 | Stop Breakout Entry | Breakout / Momentum | Buy-stop a +0,2% sopra il massimo delle 20 chiusure precedenti (valido 5 barre) | Uscita a tempo: market dopo 10 barre | Stop + Market | ❌ | ❌ | 10% NAV (cap 20%) | ⚠️ Funzionante, possibile bug sui dati |
| O06 | Protective Stop Loss | Trend Following | SMA20 incrocia sopra SMA50 (come O01) | Stop fisso −5% dal prezzo medio, oppure incrocio ribassista a mercato | Market + Stop | ✅ −5% fisso | ❌ | 15% NAV (cap 25%) | ✅ Funzionante, bug minori |
| O07 | Stop-Limit Breakout | Breakout / Momentum | Buy stop-limit: stop a +0,2% sopra il massimo a 20 chiusure, limite a +0,4% sopra lo stop (valido 5 barre) | Uscita a tempo: market dopo 12 barre | Stop-Limit + Market | ❌ | ❌ | 10% NAV (cap 20%) | ⚠️ Funzionante, stesso possibile bug sui dati di O05 |
| O08 | Stop-Limit Protection | Trend Following | SMA20 incrocia sopra SMA50 (come O01) | Stop-limit di vendita: stop −4%, limite −4,5%; oppure incrocio ribassista | Market + Stop-Limit | ⚠️ −4% (può non eseguire su gap) | ❌ | 15% NAV (cap 25%) | ✅ Funzionante, bug minori |
| O09 | Trailing Stop Trend | Trend Following | SMA20 incrocia sopra SMA50 (come O01) | Trailing stop 4% dal massimo, oppure incrocio ribassista | Market + Trailing Stop | ✅ trailing 4% | ❌ (trailing) | 15% NAV (cap 25%) | ✅ Funzionante, bug minori |
| O10 | RSI + Trailing Stop | Mean Reversion (ingresso) e trend (uscita) | RSI14 < 38 | Trailing stop 5%, oppure RSI14 > 65 a mercato | Market + Trailing Stop | ✅ trailing 5% | ❌ (uscita a segnale) | 15% NAV (cap 25%) | 🔴 Funzionante ma con bug di rientro immediato |
| O11 | Trailing Stop-Limit | Trend Following | SMA20 incrocia sopra SMA50 | Trailing stop-limit (distanza 4%, limite 0,5% sotto lo stop) o incrocio ribassista | Market + Trailing Stop-Limit | ⚠️ trailing (può non eseguire) | ❌ | 15% NAV (cap 25%) | ✅ Funzionante, bug minori |
| O12 | Bracket Trend | Trend Following | SMA20 incrocia sopra SMA50 | Bracket +6% / −3%, o incrocio ribassista | Bracket | ✅ −3% | ✅ +6% | 15% NAV (cap 25%) | ✅ Funzionante, bug minore |
| O13 | Bracket RSI Reversion | Mean Reversion | RSI14 < 35 | Bracket +4% / −2%, o RSI14 > 70 | Bracket | ✅ −2% (attivo dalla barra successiva) | ✅ +4% | 15% NAV (cap 25%) | 🔴 Funzionante ma con rientro immediato |
| O14 | OCO Dip or Breakout | Ibrida (reversion / breakout), senza segnale | Ogni 5 barre: buy-limit −2% e buy-stop +2% in OCO | A tempo: market dopo 10 barre | OCO + Market | ❌ | ❌ | 10% NAV (cap 20%) | ⚠️ Funzionante, ingresso senza filtro |
| O15 | Intraday 5m Bracket Reversion | Mean Reversion intraday | RSI14 < 30 su barre 5m | Bracket +0,6% / −0,4% | Bracket | ✅ −0,4% | ✅ +0,6% | 20% NAV (cap 25%) | 🔴 Rientro immediato; periodo non riproducibile; serve adattatore dati |
| O16 | Intraday 30m Stop Breakout | Breakout intraday | Buy-stop a +0,1% sopra il massimo di 12 barre (valido 3 barre) | A tempo: market dopo 8 barre | Stop + Market | ❌ | ❌ | 20% NAV per ordine, **cumulabile** | 🔴 Ordini duplicati, leva involontaria fino a 181% |
| O17 | Monthly Rotation | Momentum cross-sectional | Primo giorno del mese: compra i 3 migliori per rendimento a 126 barre | Vende chi esce dai primi 3 | Market | ❌ | ❌ | NAV/3 ai nuovi ingressi, nessun ribilanciamento | ⚠️ Funzionante, leva fino a 109% |
| O18 | Signal-Change Rotation | Trend Following | SMA20 incrocia sopra SMA50 | SMA20 incrocia sotto SMA50 | Market | ❌ | ❌ | 18% NAV | ✅ Funzionante, di fatto un doppione di O01 |
| O19 | FX Momentum Lots | Time-series momentum FX, long/short | Segno del rendimento a 126 barre | Inversione del segno (rivalutata ogni barra) | Market | ❌ | ❌ | Lotti interi: rischio ATR 0,5%, nozionale 20% | ⚠️ Funzionante, forte whipsaw |
| O20 | Futures Donchian | Trend Following (breakout), long/short | Chiusura oltre il massimo/minimo a 55 barre | Breakout opposto (o size arrotondata a zero) | Market | ❌ | ❌ | Contratti interi: rischio ATR 0,5%, nozionale 25%, margine 15% | 🔴 Il sizing azzera le posizioni |

**Asset e timeframe** (O01–O14 e O18: come segue. O15: barre 5m. O16: barre 30m. O17: 8 ETF multi-asset. O19: 4 coppie FX. O20: 4 future continui): universo `SPY`, `QQQ`, `IWM` (ETF azionari USA molto liquidi), barre **giornaliere**, periodo originale 2001–2026, benchmark SPY. Le regole sono pensate per ETF azionari long-only. Non c'è nulla di specifico per crypto o FX: niente short, niente lotti.

**Costi originali:** slippage fisso di 3–5 bps. Commissioni `PerShareCommission($0,005/azione, min $1)` per O01 e O05, `FixedBpsCommission(1 bp)` per O02, O03 e O04.

---

## 3. Schede delle singole strategie

### O01: Market SMA Crossover (`example_orders_01_market_sma_cross.py`)
- **Tipologia:** Trend Following classico a doppia media mobile ("golden/death cross").
- **Logica:** per ogni ETF calcola `signal = 1 se SMA20 > SMA50`. Compra a mercato quando il segnale passa da 0 a 1 e la posizione è flat, vende tutto quando passa da 1 a 0. Lo stato precedente è in `self._prev_signal`.
- **Rischio:** nessuno stop né take profit. L'uscita avviene solo sull'incrocio ribassista, che arriva in ritardo. Size fissa al 18% del NAV, quindi al massimo il 54% investito.
- **Stato:** completo e funzionante.
- **Bug minore:** `_prev_signal` parte da 0 per default. Alla prima barra con SMA50 valida la strategia compra quindi ogni ETF già in trend **anche senza un incrocio reale**. Nel test: acquisto di SPY e QQQ il 12/02/2025, primo giorno utile, con SMA20 già sopra SMA50. Correzione suggerita: inizializzare `_prev_signal` con il segnale della prima barra valida senza operare.

### O02: Market RSI Mean Reversion (`example_orders_02_market_rsi_reversion.py`)
- **Tipologia:** Mean Reversion (ipervenduto/ipercomprato).
- **Logica:** compra a mercato se RSI(14) < 35 e la posizione è flat. Vende tutto se RSI(14) > 60.
- **Rischio:** **nessuno stop loss.** Se il prezzo continua a scendere la posizione resta aperta finché l'RSI non risale sopra 60, senza alcun limite temporale né di prezzo. Size 12% NAV.
- **Stato:** completo e funzionante. Template minimale.
- **Nota:** l'assenza di stop combinata con l'uscita solo "in profitto probabile" gonfia il win rate dei trade chiusi (vedi `RISULTATI_TEST.md`).

### O03: Limit RSI Dip Buyer (`example_orders_03_limit_rsi_dip.py`)
- **Tipologia:** Mean Reversion passiva con ordini limit.
- **Logica:** con RSI(14) < 40 piazza un buy-limit all'1,5% sotto la chiusura, valido 3 barre. Una volta in posizione piazza un sell-limit a +3% sul prezzo medio di carico, valido 3 barre e ripiazzato a ogni scadenza.
- **Rischio:** take profit fisso al 3%, **nessuno stop loss e nessuna uscita a tempo o a segnale.** È un profilo "vendi solo in profitto": ogni trade chiuso è per costruzione vincente (win rate 100% sui trade chiusi) mentre le perdite restano latenti nelle posizioni aperte. Payoff asimmetrico sfavorevole: guadagno limitato al 3%, perdita illimitata. Size 15% NAV.
- **Stato:** funzionante, ma va rivisto prima di qualunque uso reale: aggiungere uno stop o un time-exit.
- **Nota:** la docstring del README parla di "weak RSI" senza soglia. Nel codice la soglia è 40, diversa dai 35 di O02.

### O04: Limit Trend Pullback (`example_orders_04_limit_trend_pullback.py`)
- **Tipologia:** Trend Following con ingresso "buy the dip" nel trend.
- **Logica:** se close > SMA50 piazza un buy-limit all'1% sotto la chiusura, valido 2 barre. In posizione mette un take profit limit a +4% sul prezzo medio, valido 5 barre e rinnovato. Se la chiusura scende sotto la SMA50 cancella tutto ed esce a mercato.
- **Rischio:** take profit +4% e stop "dinamico" sulla rottura della SMA50, che funziona da trailing stop di trend. È la gestione del rischio più completa delle 5. Size 12% NAV.
- **Stato:** completo e funzionante.
- **Difetto logico minore:** se il trend si rompe mentre il buy-limit è ancora pendente e la posizione è flat, l'ordine **non viene cancellato** (il ramo `pos == 0 and pending` non fa nulla) e può essere eseguito sotto la SMA50, contro la regola stessa. L'impatto è limitato dalla validità di 2 barre.

### O05: Stop Breakout Entry (`example_orders_05_stop_breakout_entry.py`)
- **Tipologia:** Breakout / Momentum di breve, tipo canale di Donchian sulle chiusure.
- **Logica:** da flat piazza un buy-stop a `max(adj_close delle 20 barre precedenti) × 1,002`, valido 5 barre. Dopo l'esecuzione tiene la posizione esattamente 10 barre ed esce a mercato.
- **Rischio:** **nessuno stop né take profit.** L'unica protezione è l'uscita a tempo, quindi il rischio massimo per trade è il movimento di 10 sedute. Size 10% NAV.
- **Stato:** funzionante. Lo slicing `iloc[idx-20:idx]` esclude correttamente la barra corrente, quindi niente look-ahead.
- **Possibile bug (dipende dai dati):** il livello di breakout è calcolato su `adj_close`, mentre lo stop scatta sui prezzi `open/high` delle barre. Se la fonte dati fornisce OHLC **non aggiustati** e `adj_close` aggiustato per i dividendi, il livello risulta artificialmente più basso del prezzo reale e il buy-stop scatta subito all'apertura senza un vero breakout. Su un backtest 2001–2026 lo scarto tra SPY raw e adjusted supera il 30%. Nel mio test i dati sono auto-adjusted (`close == adj_close`), quindi il problema non si manifesta. Non ho potuto verificare cosa restituisce `qj-api`. Correzione suggerita: usare `close` o `high` sulla stessa base di prezzo delle barre di esecuzione.

### O06: Protective Stop Loss (`example_orders_06_stop_loss_protection.py`)
- **Tipologia:** Trend Following. Ingresso identico a O01, più uno stop di protezione.
- **Logica:** compra a mercato sull'incrocio rialzista SMA20/SMA50. Alla prima barra in cui vede la posizione aperta, aggancia uno **stop di vendita al 95% del prezzo medio di carico**. Il flag `_has_stop` impedisce di duplicarlo. Esce a mercato sull'incrocio ribassista, cancellando prima lo stop.
- **Rischio:** stop loss fisso −5%, non trailing. Gli ordini sono GTC per default nel motore, quindi lo stop resta attivo finché viene eseguito o cancellato. Size 15% NAV.
- **Stato:** completo e funzionante. Nel test: 4 uscite da stop e 8 da incrocio.
- **Bug minori:**
  1. Stesso difetto di O01 su `_prev_signal` = 0 iniziale: ingresso senza un vero incrocio il 12/02/2025 su SPY e QQQ.
  2. **Priorità dei rami `elif`:** nella barra in cui lo stop viene agganciato, il ramo "aggancia stop" viene valutato prima dell'uscita per incrocio ribassista. Se l'incrocio cade proprio in quella barra, l'uscita a segnale viene persa e `_prev_signal` passa a 0: la posizione resta protetta solo dallo stop fino al ciclo successivo. È un caso raro, perché richiede un incrocio entro un giorno dall'ingresso.

### O07: Stop-Limit Breakout (`example_orders_07_stop_limit_breakout.py`)
- **Tipologia:** Breakout / Momentum. Variante di O05 con prezzo massimo d'ingresso.
- **Logica:** buy **stop-limit**: lo stop si attiva a `max(adj_close delle 20 barre precedenti) × 1,002`, il limite è a `stop × 1,004`. Se il prezzo apre o corre oltre il limite, l'ordine non viene eseguito. Validità 5 barre. Uscita a tempo a mercato dopo 12 barre.
- **Rischio:** nessuno stop né take profit. Uscita solo a tempo. Size 10% NAV.
- **Stato:** funzionante. Nel test **120 ordini su 176 sono scaduti senza esecuzione** (mai attivati, oppure attivati ma con prezzo oltre il limite): è il "fill risk" che l'esempio vuole mostrare.
- **Possibile bug sui dati:** stesso problema di O05. Il livello è calcolato su `adj_close`, il trigger sulle barre OHLC. Con dati non aggiustati, il limite stretto (+0,4%) farebbe anche **scadere** molti ordini, perché il prezzo reale sarebbe già sopra il limite.

### O08: Stop-Limit Protection (`example_orders_08_stop_limit_protection.py`)
- **Tipologia:** Trend Following. Stesso ingresso di O01/O06.
- **Logica:** come O06, ma la protezione è uno **stop-limit di vendita** con stop a −4% e limite a −4,5% dal prezzo medio.
- **Rischio:** lo stop-limit evita di vendere sotto il −4,5%, ma **su un gap ribassista oltre il limite non viene eseguito**. La posizione resta allora scoperta finché il prezzo non risale al limite o arriva l'incrocio ribassista. Siccome `_has_stop_limit` resta True, la protezione non viene ripiazzata. Nel test, su un mercato senza gap estremi, i 5 stop-limit attivati sono stati tutti eseguiti.
- **Stato:** funzionante. Ha gli stessi due bug minori di O06 (ingresso iniziale senza incrocio, priorità degli `elif`).

### O09: Trailing Stop Trend (`example_orders_09_trailing_stop_trend.py`)
- **Tipologia:** Trend Following con uscita a trailing stop.
- **Logica:** ingresso sull'incrocio SMA20/SMA50. Il motore gestisce un **trailing stop del 4%** dal massimo raggiunto, aggiornato a ogni barra. Uscita alternativa sull'incrocio ribassista.
- **Rischio:** trailing stop 4%, che protegge il capitale e i profitti. Size 15% NAV.
- **Stato:** funzionante. Nel test **tutte e 12 le uscite sono avvenute per trailing stop**: con il 4% su ETF azionari lo stop scatta sempre prima dell'incrocio ribassista, che di fatto non viene mai usato. L'esposizione media scende all'11,9% contro il 35% di O01.
- **Bug minori:** come O06 (ingresso iniziale senza incrocio, priorità degli `elif`).
- **Assunzione del motore:** nella stessa barra il riferimento del trailing viene alzato con il **massimo** e poi confrontato con il **minimo**, quindi si presume che il massimo sia arrivato prima del minimo. Con dati giornalieri l'ordine reale non è noto. Non è un look-ahead in senso stretto, ma rende ottimistico o pessimistico il prezzo di uscita a seconda del percorso. Nel test non ha avuto effetto su O09 (0 casi su 12).

### O10: RSI Entry with Trailing Stop (`example_orders_10_trailing_stop_rsi.py`)
- **Tipologia:** ibrida, con ingresso Mean Reversion e uscita da trend.
- **Logica:** compra a mercato con RSI14 < 38. Aggancia un trailing stop del 5% ed esce a mercato con RSI14 > 65.
- **Rischio:** trailing 5%. Size 15% NAV.
- **Stato:** funzionante, ma **con un bug di logica grave nella pratica**.
- **Bug "falling knife" (rientro immediato):** quando il trailing stop chiude la posizione durante una discesa, l'RSI è quasi sempre ancora sotto 38. Alla barra successiva la strategia **ricompra subito**, senza un periodo di attesa né la conferma di un nuovo segnale. Nel test **28 uscite da stop su 34 sono state seguite da un riacquisto entro 2 barre**. Il risultato è una sequenza di piccole perdite (40 trade, win rate 25–27%, P&L mediano −423 $ per trade). Correzione suggerita: un cooldown dopo lo stop, oppure riarmare l'ingresso solo dopo che l'RSI è risalito sopra la soglia (logica a "incrocio" anziché a livello).
- **Bug minore:** priorità degli `elif` come O06. Nella barra di aggancio del trailing, un RSI > 65 non genera l'uscita.
- **Assunzione intrabar:** 6 trailing su 34 sono scattati nella stessa barra che ha fissato il nuovo massimo (vedi O09).

### O11: Trailing Stop-Limit (`example_orders_11_trailing_stop_limit.py`)
- **Tipologia:** Trend Following. Variante di O09.
- **Logica:** ingresso sull'incrocio SMA20/SMA50. Poi un trailing **stop-limit**: distanza pari al 4% della chiusura al momento del piazzamento, limite 0,5% (sempre della chiusura) sotto lo stop.
- **Rischio:** se il prezzo scavalca il limite in gap, l'ordine resta aperto a un limite fisso. Il flag `_has_trail_limit` resta True, quindi la protezione non viene ripiazzata e rimane solo l'uscita a segnale. Nel campione tutte le 12 uscite sono state eseguite.
- **Stato:** funzionante. Stessi bug minori di O09 (ingresso iniziale senza incrocio, priorità `elif`).
- **Nota:** la distanza è un **importo fisso in dollari**, non una percentuale: se il prezzo sale, il trailing si stringe in termini relativi. Vale anche l'assunzione intrabar "massimo prima del minimo" descritta per O09.

### O12: Bracket Trend (`example_orders_12_bracket_trend.py`)
- **Tipologia:** Trend Following con uscite predefinite.
- **Logica:** ingresso sull'incrocio SMA20/SMA50 con un bracket: take profit limit a +6% e stop a −3%. L'incrocio ribassista cancella il bracket ed esce a mercato. Dopo un'uscita da TP o SL non rientra fino a un nuovo incrocio.
- **Rischio:** il più definito finora, rapporto rendimento/rischio teorico 2:1. Size 15% NAV.
- **Stato:** completo e funzionante. Ingresso iniziale senza incrocio come O01.
- **Note:** TP e SL sono prezzi assoluti calcolati sulla **chiusura del segnale**, non sul prezzo di esecuzione (il motore offrirebbe `take_profit_pct` / `stop_loss_pct`): con un gap all'apertura il rapporto reale si discosta da 2:1.

### O13: Bracket RSI Reversion (`example_orders_13_bracket_rsi_reversion.py`)
- **Tipologia:** Mean Reversion.
- **Logica:** con RSI14 < 35 compra con bracket +4% / −2%. Esce a mercato con RSI14 > 70.
- **Stato:** funzionante, con difetti di logica.
- **Rientro immediato:** dopo lo stop l'RSI è spesso ancora sotto 35 e la strategia ricompra. **20 stop su 26** sono seguiti da un nuovo ingresso entro 2 barre (stesso problema di O10).
- **Protezione ritardata:** il motore attiva stop e TP dalla barra successiva all'ingresso. In 10 trade su 39 lo stop era già violato il giorno d'ingresso; l'uscita è avvenuta dopo, in media **2,57% sotto il livello di stop** (peggiore −7,52%, 9 casi). Un bracket reale presso un broker sarebbe attivo subito: qui il backtest è probabilmente **pessimistico**.
- **Codice mai usato nel test:** l'uscita RSI > 70 non è mai scattata (26 stop, 13 TP).

### O14: OCO Dip or Breakout (`example_orders_14_oco_dip_or_breakout.py`)
- **Tipologia:** ibrida, di fatto **senza segnale**: nessun indicatore.
- **Logica:** ogni 5 barre, se flat, piazza due ordini in OCO (buy-limit a −2% e buy-stop a +2% dalla chiusura, validi 5 barre). Il primo eseguito cancella l'altro. Uscita a mercato dopo 10 barre.
- **Rischio:** nessuno stop né TP. Size 10% NAV.
- **Stato:** funzionante come dimostrazione degli ordini OCO, non come strategia.
- **Note:** (1) la cadenza dipende da `bar_count % 5`, quindi dalla **data di inizio** del backtest (non ho misurato quanto); (2) se nella stessa barra sono raggiungibili entrambe le gambe, il motore esegue per prima quella inviata per prima, cioè il limit (prezzo più favorevole): assunzione ottimistica, verificatasi in 2 ingressi su 81.

### O15: Intraday 5m Bracket Reversion (`example_orders_15_intraday_5m_bracket_reversion.py`)
- **Tipologia:** Mean Reversion intraday.
- **Logica:** su barre da 5 minuti, con RSI14 < 30 e posizione flat, compra con bracket +0,6% / −0,4%.
- **Rischio:** stop e target stretti. **Nessuna chiusura di fine giornata:** 22 trade su 182 sono rimasti aperti oltre la seduta, esposti al gap notturno. Size 20% NAV.
- **Stato:** la logica gira, ma:
  1. il periodo è scritto a mano (`2026-06-10` → `2026-07-11`), ormai fuori dai ~60 giorni di storico intraday di Yahoo; la funzione `_recent_period()` che calcolerebbe una finestra mobile è definita e **mai usata**;
  2. rientro immediato: **92 stop su 121** seguiti da un nuovo ingresso entro 2 barre;
  3. il guadagno target (0,6%) è dello stesso ordine di grandezza dei costi: andata e ritorno allo 0,1% per lato costa 0,2%, un terzo del target.

### O16: Intraday 30m Stop Breakout (`example_orders_16_intraday_30m_stop_breakout.py`)
- **Tipologia:** Breakout intraday.
- **Logica:** a ogni barra, se flat, invia un buy-stop a +0,1% sopra il massimo delle 12 barre precedenti (20% NAV, valido 3 barre). Uscita a mercato dopo 8 barre.
- **Rischio:** nessuno stop, nessuna chiusura di fine giornata.
- **Bug grave (ordini duplicati):** manca il controllo `_has_pending`. Restano attivi fino a 3 buy-stop contemporanei, che continuano a eseguirsi anche a posizione aperta: **75 acquisti aggiuntivi** su 134 totali. Un ETF arriva al 63% del NAV e il portafoglio al **181% di esposizione lorda**, cioè a leva non voluta e non dichiarata.
- **Altro:** `_entry_bar` è fissato all'invio dell'ordine, non al fill. Periodo hardcoded (`2026-05-16` → `2026-07-11`) non più scaricabile, `_recent_period()` mai usata.

### O17: Monthly Event-Driven Rotation (`example_orders_17_monthly_rotation_orders.py`)
- **Tipologia:** Momentum cross-sectional (rotazione).
- **Universo:** SPY, EFA, EEM, TLT, IEF, GLD, DBC, VNQ. Giornaliero.
- **Logica:** alla prima barra del mese classifica per rendimento a 126 barre; vende chi esce dai primi 3 e compra i nuovi entrati per NAV/3.
- **Rischio:** nessuno stop. Nessun filtro di momentum assoluto: compra i «migliori» anche se tutti negativi. Le posizioni mantenute **non vengono ribilanciate**, quindi i pesi derivano.
- **Note:** acquisti dimensionati sulla chiusura e senza verifica della liquidità: esposizione fino al 109% (cassa leggermente negativa).

### O18: Signal-Change Rotation (`example_orders_18_signal_change_rotation_orders.py`)
- **Tipologia:** Trend Following.
- **Logica:** identica a O01 (SMA20/50, 18% NAV); cambiano solo lo slippage (3 bps contro 5) e l'assenza di `cancel_all` e del controllo sugli ordini pendenti.
- **Stato:** funzionante. Stesso bug dell'ingresso iniziale senza incrocio. Il nome «rotation» è fuorviante: non confronta gli asset tra loro.

### O19: FX Momentum con lotti standard (`example_orders_19_fx_momentum_lots.py`)
- **Tipologia:** Time-series momentum long/short su EURUSD, GBPUSD, AUDUSD, NZDUSD. Capitale 1.000.000 $.
- **Logica:** direzione = segno di (chiusura attuale − chiusura 126 barre prima). Lotti interi = minimo tra rischio ATR(20) allo 0,5% e nozionale al 20%.
- **Rischio:** il «rischio ATR» dimensiona la posizione ma **non è uno stop**. Margine e swap overnight non modellati (dichiarato nella docstring).
- **Difetto:** nessuna banda di tolleranza. Quando il prezzo oscilla attorno al livello di 126 barre prima la posizione si inverte di continuo (94 trade chiusi).

### O20: Futures Donchian (`example_orders_20_futures_donchian_contracts.py`)
- **Tipologia:** Trend Following a breakout, long/short, su MES, MNQ, CL, GC. Capitale 2.000.000 $.
- **Logica:** long se chiusura > massimo a 55 barre, short se < minimo, altrimenti mantiene. Contratti interi limitati da rischio ATR, nozionale e margine (specifiche da `COMMON_SPECS` del repo).
- **Rischio:** nessuno stop, l'uscita è solo il breakout opposto.
- **Bug di dimensionamento:** se il calcolo dà **0 contratti** la posizione viene chiusa e la direzione si perde (`sign(0)`), fino a un nuovo breakout. Sull'oro accade appena ATR > 100 o prezzo > 5.000 $: nel gennaio 2026 la strategia esce dal trend a 5.178 $ per il solo limite di nozionale.
- **Limiti dichiarati:** serie continue senza gestione dei roll, niente margini di variazione.

---

## 4. Osservazioni trasversali
- **Codice pulito e omogeneo.** Le 5 strategie condividono lo stesso scheletro (`_credentials`, `_has_pending`, `_compute_orders`, `main`): sono template didattici, non sistemi di produzione.
- **Sizing su `bar.close`, esecuzione all'apertura successiva.** Il numero di azioni è calcolato sulla chiusura di *t* ma l'ordine viene eseguito all'apertura di *t+1*. Lo scarto è piccolo e non è un bias. **Correzione:** in una versione precedente di questo report ho scritto che `max_position_size` fa da cap di sicurezza. È **falso**: in modalità ordini il parametro non viene applicato (`core.py`, «not enforced (orders mode…)»), compare solo nei report. I «cap» indicati in tabella sono quindi nominali. L'effetto è visibile in O16 e O17.
- **Famiglia SMA20/50 (O01, O06, O08, O09):** stesso ingresso e quattro uscite diverse. È un esperimento controllato utile: confronta nel report l'effetto di stop fisso, stop-limit e trailing sullo stesso segnale. Tutte e quattro condividono il bug dell'ingresso iniziale senza incrocio.
- **`max_position_size` non applicato** in modalità ordini: nessuna strategia ha un vero limite di esposizione a livello di motore.
- **Bracket (O12, O13, O15):** stop e TP si attivano solo dalla barra successiva all'ingresso. È un limite del motore, non delle strategie.
- **Rientro dopo stop (O10, O13, O15):** le tre strategie che entrano su RSI a *livello* con stop stretto ricomprano subito. È il difetto ricorrente più costoso.
- **Stop e stato interno:** O06, O08, O09 e O10 tengono un flag (`_has_stop`, `_has_trail`…) invece di interrogare il motore sugli ordini attivi. Funziona, ma è fragile: se un ordine venisse rifiutato o cancellato dal motore, il flag resterebbe True e la posizione resterebbe senza protezione.
- **Leva e short (O01–O15):** nessuna. Cambia nel blocco 4: O16 e O17 usano leva involontaria, O19 e O20 vanno short. L'esposizione media è bassa (9–35%, vedi risultati), il che rende scorretto il confronto "rendimento assoluto vs buy & hold" senza aggiustare per il rischio.
- **Overfitting:** le soglie (35/60, 40, 1,5%, 3%, 4%, 20/10 barre) sono valori "tondi" senza ottimizzazione visibile nel codice. Rischio basso di data snooping nei file, ma nessuna validazione out-of-sample inclusa (gli esempi `wf_*` esistono a parte).

---

## 5. Strategie a pesi: W01–W05

Qui la strategia non invia ordini: calcola **pesi obiettivo** e il motore ribilancia secondo una politica (calendario, soglia di scostamento).

**Modello di esecuzione** (`core.py`, `portfolio/rebalance.py`): il peso calcolato alla chiusura *t−1* viene eseguito alla chiusura *t* (`shift(1)`) e rende da *t+1*. **Nessun look-ahead**, con un giorno di ritardo. Il motore tiene un **5% in cassa**. In modalità pesi `max_position_size` **è applicato**. Costo di default 1 bp, **nessuno slippage**.

| # | Strategia | Tipologia | Ingresso / uscita | Ribilanciamento | Universo | Stop / TP | Sizing | Stato |
|:--|:--|:--|:--|:--|:--|:--:|:--|:--|
| W01 | Daily SMA Trend | Trend Following | Dentro se SMA50 > SMA200 | Giornaliero | 9 ETF settoriali | ❌ | Equal-weight tra gli attivi, max 25% | ✅ Funzionante |
| W02 | Monthly Trend + Drift | Trend Following | Come W01 | Fine mese o scostamento > 5% | 8 ETF multi-asset | ❌ | Equal-weight, max 30% | ✅ Funzionante |
| W03 | Weekly RSI Reversion | Mean Reversion | Entra con RSI14 < 35, esce con RSI14 > 60 | Venerdì | 9 ETF settoriali | ❌ | Equal-weight, max 25% | ⚠️ Funzionante, senza stop |
| W04 | Quarterly Dual Momentum | Momentum relativo + assoluto | Top 2 per rendimento a 252 barre, solo se positivo | Fine trimestre | 8 ETF multi-asset | ❌ | 50% ciascuno | ✅ Funzionante, molto concentrata |
| W05 | Monthly Inverse Vol | Risk budgeting (sempre long) | Nessun segnale: sempre investita | Fine mese | 8 ETF multi-asset | ❌ | Inverso della volatilità a 63 barre, max 35% | ✅ Funzionante |

**Note sul codice**
- **W01, W02:** il tetto per peso (`clip`) non ridistribuisce l'eccedenza: con meno di 4 asset attivi il resto rimane in cassa.
- **W03:** lo stato è calcolato ogni giorno ma eseguito solo il venerdì, quindi un segnale nato e chiuso in settimana viene ignorato. Il ciclo `iterrows` è corretto ma lento su storici lunghi (candidato a refactoring).
- **W04:** con due soli asset al 50% il rischio di concentrazione è alto. La scelta usa il dato del giorno prima della fine trimestre.
- **W05:** non è una strategia di timing, è un modo di pesare un paniere.


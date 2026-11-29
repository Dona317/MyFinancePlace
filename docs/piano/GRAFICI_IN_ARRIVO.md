# Grafici «in arrivo» della dashboard: piano

> **Scelte dell'utente (29 nov 2026):** A — un solo patrimonio netto, `balance_sheet` corretto con le quote di allora; B — colori **per segno** (verde se sale, rosso se scende) nella cascata e nel calo dal massimo, al posto della raccomandazione; E/G — proiezione in euro di oggi con le ipotesi di Pensione e FIRE; avvio dal **round 1**, mostrato a schermo prima del round 2. Le altre decisioni seguono la raccomandazione.

*29 nov 2026 · ramo `test-Cloud` · riguarda i sette blocchi che oggi la dashboard disegna come schizzi grigi (UI-19)*

> **Stato:** round 1 fatto il 29 nov (ramo `grafici-giro-1`): `fire` e `drawdown` sono blocchi veri (UI-71…73), la
> pagina Pensione ha lo stesso ventaglio, il backup demo a 3 anni ha un piano Pensione salvato.
> Round 2 fatto il 29 nov (ramo `grafici-giri-2-3`): `debt_payoff`, `goals_eta` e `future_income` sono blocchi veri
> (UI-74…76) con P5 (`wealth.payoff`), P6 (`partials/compact_list.html`) e P7 (`net_worth_growth.units_on`); Debiti →
> Panoramica, la scheda Obiettivi, Portafoglio → Rendite e In evidenza usano gli stessi servizi. I dati demo bastavano
> già (fondo d'emergenza collegato al conto deposito con 200 € al mese); il BTP della demo non ha scadenza, quindi le
> sue cedole restano «fuori dalla stima» finché non si aggiungono le caratteristiche dell'obbligazione.
> Round 3 fatto il 29 nov (ramo `grafici-giri-2-3`): `net_worth_bridge` e `future_net_worth` sono blocchi veri
> (UI-77, UI-78) con P8 (un solo patrimonio netto: `balance_sheet` con le quote di ogni data, Debiti vari e prestiti
> tra persone dentro), P9 (`analytics.saving_pace`) e P10 (`planning.net_worth_path`); Contabilità → Crescita e il
> bilancio dell'anno usano `net_worth_growth.between`. **Alcune cifre storiche cambiano** (decisione A): i bilanci
> passati, «Andamento del patrimonio», la card a fine di un periodo passato e Crescita ora contano le quote di allora
> (demo: titoli a fine 2023 −5.952 €, a fine 2025 −1.810 €). Sulla demo «Altro» è 0 nel 2025 e sotto i 150 € al mese
> nel 2026. Dei sette blocchi solo `future_net_worth` con meno di 3 mesi completi resta uno schizzo (il dato manca).
> Revisione del round 3: Commissioni e Tasse sono solo quelle dei titoli e dei dossier (come dice il calcolo di A1:
> «uscite con titolo»; il bollo e le commissioni di un dossier importati senza titolo ci sono), le commissioni del
> conto corrente restano nel Risparmio; la categoria «Bollo» resta in Tasse e bollo (decisione D).

## Che cosa ho controllato nel codice

Ho verificato le affermazioni da cui dipende l'ordine dei lavori. Tutto è stato letto senza modificare nulla.

- **I motivi degli schizzi sono in parte vecchi** (`app/templates/dashboard/index.html:606-612`):
  - **Calo dal massimo** (riga 607) dice che servono i prezzi giornalieri della Fase 2. Il calo mensile però esiste già: `performance.report()` restituisce `drawdowns`, `from_peak`, `max_drawdown` e `underwater_months`, `drawdown_spells()` dà i periodi di calo, e Rendimenti lo disegna.
  - **Rendite dei prossimi 12 mesi** (riga 612) dice che servono le cedole previste. Queste esistono già: `bonds.upcoming(holdings, on, months=12)`, usato in `routes/portfolio_rules.py:190`.
  - **Obiettivi** (riga 610) dice «quando saranno collegati a un conto». Il collegamento c'è già (`Goal.account_id`, `monthly_contribution`, `expected_return`, `planning.sync`). Manca solo quello a un portafoglio (T22).
  - Gli altri quattro motivi sono giusti.
- **Nessuno dei sette blocchi riceve dati**: `routes/dashboard.py:249-257` (`new_blocks`) non ha chiavi per loro. I dati di un blocco si calcolano solo se il blocco è sulla pagina (`on_page`, riga 260). Dopo UI-69 la Panoramica mostra tutti i grafici, quindi in Panoramica si calcolano tutti a ogni apertura.
- **Difetto che esiste già, confermato**: `wealth.value_on()` (wealth.py:319-324) valuta un titolo a una data passata con `holding.units × prezzo di allora`, cioè con le **quantità di oggi**. `balance_sheet()` lo usa (riga 467). Lo usano anche `_net_worth_trend` della dashboard (routes/dashboard.py:165, il grafico «Andamento del patrimonio») e `wealth.net_worth_trend`. Invece `net_worth_growth._holdings_value` corregge le quantità con `units_after()`.
  - Conseguenza: un titolo venduto del tutto sparisce dai bilanci passati, e uno comprato dopo li gonfia.
  - Il patrimonio netto di `net_worth_growth` non conta i «Debiti vari» (`debt_picture()['extra']`) né i prestiti tra persone (`_people_balances`), che `balance_sheet` invece conta.
  - Le due definizioni non coincidono, e questo blocca la cascata e il tratto passato della proiezione.
- **Debiti**:
  - `balance_on()` per una data futura restituisce `debt.balance` sempre uguale quando il saldo è stato inserito a mano (riga 152). Con il conto del prestito (F34) vale solo fino a oggi (riga 150), poi si ricade sul piano.
  - `debts_projection()` ha l'etichetta «Oggi» non tradotta.
  - `debt_summary()['end_date']` è la fine del contratto (`plan[-1].due`).
  - Serve quindi un ammortamento che parta dal saldo vero.
- **Pensione**:
  - `planning.simulate(plan, runs, seed, glide=True)` rifà sempre la simulazione «senza passaggio» quando c'è il passaggio alle obbligazioni.
  - Passare `glide=False` **toglie il passaggio** invece di saltare solo il confronto. Serve un parametro nuovo (per esempio `compare`).
  - Le bande sono solo 0.1, 0.5 e 0.9 (riga 217).
  - `load()` senza un piano salvato restituisce `suggested()` con l'età 40 inventata.
  - `retirement.html:99` disegna 3 linee tratteggiate, senza ventaglio.
- **Rendite**:
  - `income_report.report()` calcola `last_12` sommando tutti i pagamenti, anche quelli di titoli già venduti, senza scalare sulle quote di oggi.
  - `payments()` classifica come cedola anche una descrizione che contiene «cedol».
  - La stima dei 12 mesi va rifatta mese per mese.
- **Permessi nel template**:
  - Il filtro di riga 210 nasconde senza Portafoglio solo `investments`, `investments_trend` e `drawdown`.
  - `future_income` (Portafoglio), `fire` (`forecast`), `goals_eta` (`goals`, interruttore `lifestyle_goals`) e `debt_payoff` (`debt`, `module_debt`) non sono filtrati.
- **Test da aggiornare quando i blocchi diventano veri**: `tests/test_pages.py:198` (si aspetta «In arrivo» in `drawdown`) e `tests/test_dashboard_month_and_bands.py:64`.
- **Stato del piano** (PIANO_E_TODO): F47 🔄 (parte 4, il TWR giornaliero, non fatta), F49 🔄, F45 ⬜, F110 ✅, F53 ✅. L'ultima voce del registro di DESIGN.md è **UI-70**: le nuove decisioni partono da **UI-71**.

## 1. Riepilogo

| Blocco | A che domanda risponde | Dati pronti? | Sforzo | Dipende da |
|---|---|---|---|---|
| **Pensione e indipendenza finanziaria** (`fire`) | I soldi mi bastano fino alla fine? A che età sono indipendente? | **sì** (`planning.simulate`) | S-M (~1 g) | parametro `compare` e percentili 25/75 in `planning`; piano salvato |
| **Calo dal massimo** (`drawdown`) | Di quanto sono sotto il massimo, da quanto, qual è stato il calo peggiore? | **sì** per il mensile (F49); **no** per il giornaliero | S (fase A) · M (fase B) | `monthly_returns` / `drawdown_spells`; fase B dopo F47 parte 4 |
| **Debiti: quando finisco** (`debt_payoff`) | Quando finisco di pagare, quanto resta, quanti interessi? | **sì** (piani); **in parte** per i saldi inseriti a mano | M (~1,5 g) | nuovo `wealth.payoff()` dal saldo vero |
| **Obiettivi: quando ci arrivo** (`goals_eta`) | Quando arrivo a ogni obiettivo? Sono in tempo? | **in parte** (conto collegato sì; portafoglio e storia dei versamenti no) | M (~1,5 g) | `planning.saved_now()` senza scrittura; dati demo |
| **Rendite dei prossimi 12 mesi** (`future_income`) | Quanto incasso mese per mese, quanto è certo e quanto stimato? | **sì** per le cedole (F53); **in parte** per i dividendi (stimati dal passato) | M | `bonds.upcoming`, `income_report.payments`, `units_after` |
| **Variazione del patrimonio** (`net_worth_bridge`) | Perché il patrimonio è cambiato nel periodo? | **in parte** (F20g c'è; mancano l'intervallo libero, la divisione rendite/commissioni/tasse/beni e un patrimonio netto unico) | M (L con l'effetto cambio e il bollo) | correzione di `balance_sheet` a date passate; `net_worth_growth.between()` |
| **Patrimonio tra 10 anni** (`future_net_worth`) | Quanto avrò fra 10 anni al ritmo di oggi, e quanto è incerto? | **sì** (tutti gli ingredienti esistono) | M | `wealth.payoff()` (round 2), correzione del bilancio (tratto passato), stesse ipotesi di Pensione |

## 2. Ordine dei lavori

L'ordine segue tre criteri:
- prima i blocchi il cui calcolo esiste già e va solo esposto;
- poi quelli che chiedono un servizio nuovo ma autonomo;
- per ultimi quelli che dipendono da una definizione unica del patrimonio netto, che oggi non c'è.

Ogni round chiude con lint, test a fine sessione (non dopo ogni modifica di interfaccia), `untested_functions` a 0, le traduzioni aggiornate e una voce UI-nn nel registro.

### Pezzi comuni (da costruire una volta sola)

| # | Pezzo | Dove | Usato da | Round |
|---|---|---|---|---|
| P1 | **Il blocco vero**: un macro per la card (titolo, sottotitolo, «i», pulsante verso la pagina) e lo stato vuoto con il motivo vero (`empty_state`) al posto di `ghost()`. Lo schizzo resta solo per «manca davvero un dato» | `templates/dashboard/index.html` | tutti | 1 |
| P2 | **Permessi per blocco**: una mappa blocco → sezione (`drawdown`/`future_income`/`investments*` → `portfolio`, `fire` → `forecast`, `goals_eta` → `goals`, `debt_payoff` → `debt`), usata dal filtro di riga 210 e dalla funzione di calcolo, che si ferma se `not sections.allowed(...)` | `dashboard_prefs.py` + template | tutti | 1 |
| P3 | **Uscita sicura per `|tojson`**: solo numeri e stringhe, date già formattate (`mm/aaaa`). Ogni funzione nuova ha un test che la passa per `tojson` | servizi nuovi | tutti | 1 |
| P4 | **`request_cache` su `performance.monthly_returns`**: `dashboard_blocks`, `drawdown` e Rendimenti usano gli stessi fine mese | `performance.py` | drawdown, investments_trend | 1 |
| P5 | **`wealth.payoff(today)`**: ammortamento dal saldo vero di oggi fino a zero, con il contratto come confronto; `no_plan`, `never_ends`, fine reale | `wealth.py` | debt_payoff, pagina Debiti, future_net_worth | 2 |
| P6 | **Elenco compatto in card** (lo stile `budget-mini` / `big-exp-list` diventa un macro comune) | template | goals_eta, debt_payoff, future_income | 2 |
| P7 | **Quote a una data** (`units_after` reso pubblico come «quote possedute il giorno X» per titolo) | `net_worth_growth.py` o `holding_moves.py` | future_income, balance_sheet corretto | 2 |
| P8 | **Patrimonio netto unico a una data**: `balance_sheet` con le quantità di allora (via P7); `net_worth_growth` e la cascata leggono lo stesso netto (Debiti vari e prestiti tra persone compresi) | `wealth.py`, `net_worth_growth.py` | net_worth_bridge, future_net_worth (passato), Andamento del patrimonio, card | 3 |
| P9 | **Ritmo di risparmio unico**: la media degli ultimi 12 mesi completi (oggi la stessa regola è ripetuta in `planning.suggested` e `_health`) | `analytics.py` | future_net_worth, fire (suggerimento), goals (eventuale) | 3 |
| P10 | **Proiezione mese per mese** (`planning.net_worth_path`): investimenti, liquidità, beni, debiti da P5, rate che si liberano, pensione; tre scenari (r−2, r, r+2) | `planning.py` | future_net_worth (ed eventualmente Pensione) | 3 |

### Round 1: esporre i calcoli che ci sono già (~1,5 giorni)

**Blocchi:** `fire` e `drawdown` (fase A, mensile).

- **Pensione e FIRE**
  - In `planning.simulate` serve un parametro `compare` (default `True`) che salti il secondo giro senza togliere il passaggio, e i percentili `0.25` e `0.75` in `_simulate`.
  - Nuova `dashboard_charts.retirement_fan(today)`. Restituisce `{'state': 'unset'}` senza un piano salvato e `{'state': 'invalid'}` se `check()` fallisce.
  - Lo stesso ventaglio (bande 10–90 e 25–75, mediana, linea tratteggiata «Quanto serve») va su `forecast/retirement.html`, così pagina e blocco si leggono uguali (G59-G60).
  - Dati demo: un piano Pensione salvato in `genera_completo.py`.
- **Calo dal massimo**
  - Nuova `performance.underwater(holdings, today)` sopra `monthly_returns` e `drawdown_spells`. Il picco si calcola sempre dall'inizio della storia; la finestra mostrata è quella del periodo condiviso (viste con periodo) o gli ultimi 36 mesi (vista Investimenti).
  - Grafico ad area sotto lo zero, rosso tenue, un solo punto evidenziato sul minimo peggiore.
- **Pezzi comuni del round:** P1, P2, P3, P4.
- **File:** `app/services/planning.py`, `app/services/performance.py`, `app/services/dashboard_charts.py`, `app/routes/dashboard.py`, `app/services/dashboard_prefs.py`, `app/templates/dashboard/index.html`, `app/templates/forecast/retirement.html`, `docs/Transaction samples/dati_fittizi/…/genera_completo.py`, `docs/tecnica/DESIGN.md` (UI-71 «blocco vero contro schizzo», UI-72 «ventaglio Pensione», UI-73 «calo per significato»), catalogo EN.
- **Test:**
  - `tests/test_planning.py`:
    - `simulate(compare=False)` non ha `without` e ha lo stesso `success` di `simulate(plan)`;
    - p10 ≤ p25 ≤ p50 ≤ p75 ≤ p90 a ogni età;
    - gap 0 dà `needed` 0.
  - `tests/test_performance.py`:
    - rendimenti [+10, −10, +5, +10] danno dd [0, −10, −5,5, 0];
    - un calo in corso;
    - il picco viene da prima della finestra;
    - coerenza con `report().from_peak` e `max_drawdown`;
    - `monthly_returns` chiamata una volta per richiesta.
  - Dashboard:
    - canvas `fireChart` con piano salvato, «Imposta il piano» senza piano;
    - nessun blocco con Previsioni bloccata o senza Portafoglio;
    - non calcolati se assenti dal layout;
    - `tests/test_pages.py:198` aggiornato.
- **Fatto quando:**
  - `fire` e `drawdown` non hanno più la classe `ghost-card`;
  - i loro numeri coincidono con Pensione e Rendimenti sugli stessi dati (stesso seme, stessi titoli);
  - senza dati mostrano uno stato vuoto con il motivo vero e il link;
  - con la sezione spenta spariscono;
  - suite verde, copertura ≥ 94 %, `untested_functions` a 0.

### Round 2: i servizi «da oggi» (~4 giorni)

**Blocchi:** `debt_payoff`, `goals_eta`, `future_income`. Sono tutti nella fascia Futuro, partono da oggi e non seguono il periodo.

- **Debiti: quando finisco**
  - `wealth.payoff(today)` (P5): ammortamento alla francese dal saldo di `debt_summary(today)`, prima rata dalla riga di `schedule()` dopo oggi; contratto dal piano, non da `balance_on`, per evitare il saldo piatto; `no_plan`, `never_ends` e `other_debts` (Debiti vari e persone).
  - La scheda Panoramica di Debiti usa `payoff()` al posto di `debts_projection` (`routes/debt.py:93`), e «Ultima rata» usa la stessa fine.
  - Area viola (unico uso del viola), tratteggio grigio per il contratto solo se diverso di più dell'1 %, elenco dei primi 3 debiti.
- **Obiettivi: quando ci arrivo**
  - `planning.saved_now(goal)`: lettura senza scrittura (la dashboard in GET non deve sporcare la sessione); `planning.sync` la riusa.
  - Ritmo: il versamento mensile impostato, altrimenti la crescita del conto collegato negli ultimi 6 mesi.
  - Stati `on_time`, `late`, `expired`, `no_date`, `no_pace`; tacca «dove dovresti essere»; prima il fondo d'emergenza; massimo 5 righe.
  - Lo stesso elenco in cima alla pagina Obiettivi.
  - Dati demo: versamento mensile e conto collegato al «Fondo d'emergenza».
- **Rendite dei prossimi 12 mesi**
  - `income_report.next_12(today)`: cedole certe da `bonds.upcoming` (nette, lordo nel tooltip, rimborsi fuori dalle barre); dividendi stimati ripetendo quelli degli ultimi 12 mesi per quota × quote di oggi (P7), solo per i titoli non obbligazionari e non `acc`; i titoli venduti non contano.
  - Barre impilate blu: piene per le cedole, più chiare per la stima.
  - La «Stima 12 mesi» di Portafoglio → Rendite e di `portfolio_highlights` passa a `next_12`, così lo stesso numero compare ovunque.
- **Pezzi comuni del round:** P5, P6, P7.
- **File:** `app/services/wealth.py`, `app/services/planning.py`, `app/services/income_report.py`, `app/services/net_worth_growth.py` (P7), `app/services/dashboard_charts.py`, `app/routes/dashboard.py`, `app/routes/debt.py` e il suo template della Panoramica, `app/routes/lifestyle.py` e `templates/lifestyle/goals.html`, la pagina Rendite del Portafoglio, `app/templates/dashboard/index.html`, dati demo, DESIGN.md (UI-74 debito residuo/G35, UI-75 elenco degli obiettivi, UI-76 certo contro stimato), catalogo EN.
- **Test:**
  - `tests/test_wealth.py`:
    - 12.000 € a tasso 0 con 3 rate pagate → 9 mesi;
    - un saldo a mano più basso finisce prima del contratto;
    - conto del prestito con una rata in più;
    - `residual[0] == debt_picture()['section']`;
    - `never_ends` e `no_plan` fuori dalla curva;
    - `contract` è `None` sotto l'1 %;
    - il test di `debts_projection` diventa quello di `payoff`.
  - `tests/test_planning.py`:
    - 1.000 su 5.000 con 400 €/mese → +10 mesi;
    - `late` con il ritardo giusto;
    - ritmo dal conto;
    - `db.session.dirty` vuoto dopo `goals_eta`;
    - ordine con l'emergenza per prima;
    - nota del doppio conteggio;
    - `test_goal_plan_and_sync` resta verde.
  - `tests/test_income_report.py` (o `tests/test_bonds.py`):
    - BTP 4,40 % semestrale → 192,50 netti a cedola;
    - BOT → solo rimborso;
    - ETF `dist` da 100 a 150 quote → ×1,5;
    - venduto a metà → stima dimezzata;
    - nessuna cedola contata due volte;
    - solo `acc` → testo dedicato;
    - totale uguale alla pagina Rendite.
  - Dashboard: canvas presenti, blocchi assenti con il modulo spento.
- **Fatto quando:**
  - i tre blocchi sono veri;
  - Debiti e dashboard danno la stessa data di fine;
  - Obiettivi e dashboard la stessa data prevista;
  - Rendite e dashboard la stessa stima a 12 mesi;
  - la dashboard non scrive nel database in GET;
  - suite verde, `untested_functions` a 0.

### Round 3: un solo patrimonio netto, poi la cascata e la proiezione (~4 giorni)

**Blocchi:** `net_worth_bridge` e `future_net_worth`.

- **Prima di tutto P8 (correzione di un difetto che esiste già).**
  - Si scrive un test che fallisce oggi: un titolo comprato dopo la data X, o venduto prima di oggi, deve valere nel `balance_sheet(X)` per le quote di allora.
  - Poi `value_on`/`balance_sheet` usano le quote di allora (P7).
  - `net_worth_growth` legge il netto da `balance_sheet` (Debiti vari e persone compresi).
  - Cambiano i numeri della card «Patrimonio netto» a fine periodo passato, di «Andamento del patrimonio», dello Stato patrimoniale e di Contabilità → Crescita. Va detto all'utente (vedi la decisione A).
  - *Fatto (29 nov):* `wealth.value_on` conta le quote del giorno (`held_units`), quindi anche l'imposta di bollo di
    fine anno dei titoli (`stamp_duty.holding_duties`) usa le quote al 31/12; nota in DESIGN.md §9 («Un solo
    patrimonio netto»).
- **Variazione del patrimonio**
  - `net_worth_growth.between(first, last)`: apertura = giorno prima dell'inizio del periodo, chiusura = fine del periodo o oggi.
  - Voci: Risparmio, Rendite, Mercati (solo le classi d'investimento), Commissioni (anche quelle con `fee_for_id`, che oggi finiscono in «Altro»), Tasse, Debiti, Beni (compreso l'ammortamento dell'auto, che oggi finisce in «Mercati») e Altro sopra una soglia.
  - `months()` diventa la somma di `between()` mese per mese, così Crescita e cascata non divergono.
  - Barre fluttuanti di sole variazioni che partono da 0 (consiglio: orizzontali, a 1/3 di larghezza); inizio e fine nell'intestazione.
- **Patrimonio tra 10 anni**
  - `planning.net_worth_path()` (P10) con il ritmo di risparmio (P9), la quota investita dagli acquisti netti dei 12 mesi, rendimento e inflazione da `planning.load()` in euro di oggi, debiti da `payoff()` (P5) con le rate che tornano risparmio, veicoli con `valuations.worth`, pensione se salvata.
  - Banda r−2 / r+2; passato dalle fini d'anno di `balance_sheet` corretto (P8); il punto «Oggi» uguale alla card.
- **Pezzi comuni del round:** P8, P9, P10.
- **File:** `app/services/wealth.py`, `app/services/net_worth_growth.py`, `app/services/analytics.py`, `app/services/planning.py`, `app/services/dashboard_charts.py`, `app/routes/dashboard.py`, `app/routes/accounting.py` e `growth.html` (nuove voci), `annual_review`, `app/templates/dashboard/index.html`, `app/static/js/charts.js` (solo se serve la cascata orizzontale in `makeBarChart`), DESIGN.md (UI-77 cascata di sole variazioni e colori, UI-78 passato pieno, futuro tratteggiato, banda), catalogo EN.
- **Test:**
  - `tests/test_wealth.py`: bilancio passato con le quote di allora (titolo venduto, titolo comprato dopo).
  - `tests/test_net_worth_growth.py`:
    - stipendio, spesa, ETF con commissione, dividendo, imposta, rata → somma dei passi = chiusura − apertura e Altro = 0;
    - commissione in Commissioni, dividendo in Rendite;
    - acquisto e vendita neutri;
    - auto in Beni;
    - nuovo prestito viola negativo;
    - `between` su 12 mesi = somma di `months(12)`;
    - periodo futuro → `None`;
    - in corso → `partial`;
    - inizio e fine = `balance_sheet(...)['net_worth']`.
  - `tests/test_planning.py`:
    - netto 0, 1.000 €/mese, reale 0 % → 120.000 €;
    - coincide con `future_value` sui soli investimenti;
    - low < central < high;
    - debito estinto → la pendenza cresce;
    - pensione dentro i 10 anni;
    - risparmio negativo con la liquidità che non va sotto zero;
    - meno di 3 mesi → `None`.
  - Dashboard: canvas `netWorthBridgeChart` / `futureNetWorthChart`; interruttori `dashboard_net_worth_trend` / `dashboard_future`; `tests/test_dashboard_month_and_bands.py:64` aggiornato.
- **Fatto quando:**
  - card «Patrimonio netto», «Andamento del patrimonio», inizio e fine della cascata, Crescita e il punto «Oggi» della proiezione danno lo stesso numero alla stessa data;
  - «Altro» è vicino a 0 sui dati demo;
  - nessuno dei sette blocchi usa più `ghost()` (resta solo per il Sankey senza movimenti e per il saldo previsto con meno di 3 mesi);
  - suite verde, `untested_functions` a 0.

### Round 4: approfondimenti (quando arrivano le dipendenze, fuori da questo piano)

- **Calo dal massimo, fase B (giornaliero)**: dopo F47 parte 4 (TWR giornaliero); il giornaliero si usa solo se i titoli collegati allo storico coprono ≥ 80 % del valore.
- **Cascata completa**: le tasse e la Tobin per operazione (F45), il bollo pro rata (F56b), l'effetto cambio per periodo (G51/F68).
- **Rendite**: il calendario dei dividendi da Yahoo (`events=div`, oggi scartato da `market_data.parse_chart`) per i titoli `dist` appena comprati.
- **Obiettivi**: il collegamento a un portafoglio (T22), la probabilità di arrivarci (T23).
- **Debiti**: il rimborso anticipato e la strategia valanga contro palla di neve (T24), sopra `payoff()`.

**Facoltativo, da fare subito (circa 15 minuti):** correggere i due motivi sbagliati degli schizzi (`drawdown` e `future_income`), che oggi dicono cose non vere, finché i blocchi non arrivano.

## 3. Decisioni che spettano all'utente

| # | Decisione | Opzioni | Consiglio |
|---|---|---|---|
| A | **Un solo patrimonio netto** a una data passata | (1) correggere `balance_sheet` con le quote di allora e usarlo ovunque; (2) lasciare due definizioni e spiegare la differenza | **(1)**: è un difetto (i titoli venduti spariscono dai bilanci passati). Cambierà alcuni numeri già visti nei mesi passati: va detto nel registro e nelle note di rilascio |
| B | **Colori** della cascata e del calo | per significato (Mercati sempre blu, il calo rosso perché è una perdita) oppure per segno (verde/rosso) | **per significato**, come il resto dell'app (contanti verdi, investimenti blu, debiti viola); il segno sta nell'etichetta «−» |
| C | **Cascata**: barre di sole variazioni da 0, o la classica Inizio → … → Fine | sole variazioni / classica con l'asse che non parte da 0 | **sole variazioni**, inizio e fine nell'intestazione; **orizzontale** a 1/3 e sul telefono |
| D | **Cascata, prima versione**: il bollo in «Tasse e bollo» e gli interessi passivi in una barra viola a parte | sì / più avanti | bollo **sì** (è già nella categoria Tasse con un tag); interessi passivi **più avanti** (restano nel Risparmio, detto nella «i») |
| E | **Proiezione**: euro di oggi o nominali | reali / nominali | **euro di oggi**, come Pensione e FIRE; il sottotitolo lo dice |
| F | **Proiezione**: l'incertezza | banda deterministica ±2 punti / percentili del Monte Carlo | **±2 punti**, come gli Obiettivi; il Monte Carlo resta nel blocco Pensione |
| G | **Proiezione**: le ipotesi | dalle impostazioni di Pensione e FIRE (una fonte sola) / un selettore rapido 3-5-7 % nel blocco | **Pensione e FIRE**, con il pulsante «Cambia le ipotesi →» |
| H | **Proiezione**: liquidità e rate dei debiti | liquidità allo 0 % o al tasso privo di rischio; la rata estinta torna risparmio oppure no | liquidità **allo 0 %** nominale (perde l'inflazione); rata estinta **torna risparmio**, detto nella «i» |
| I | **Pensione senza piano salvato** | stato vuoto «Imposta il piano» / simulazione con le cifre proposte e l'avviso «età da confermare» | **stato vuoto** (l'età 40 è inventata, UI-19). Da valutare a parte: salvare l'anno di nascita invece dell'età |
| J | **Pensione**: il numero in evidenza e il patrimonio usato | probabilità di successo o età dell'indipendenza; patrimonio salvato o quello di oggi | **probabilità di successo**; **patrimonio salvato** (coerente con la pagina), con la data del salvataggio nella «i» |
| K | **Calo dal massimo**: subito mensile o aspettare il giornaliero | mensile ora, giornaliero dopo F47.4 / aspettare | **mensile ora**: il calcolo è già nella pagina Rendimenti |
| L | **Calo dal massimo**: la finestra | il periodo condiviso (con il picco sempre dall'inizio) / sempre tutta la storia / ultimi 3 anni | **periodo condiviso** nelle viste con il periodo, **36 mesi** nella vista Investimenti |
| M | **Rendite**: che cosa contare | solo i titoli / anche gli interessi dei conti (verdi); netto o lordo; i rimborsi | **titoli e interessi** (serie verde facoltativa); **netto** nelle barre e lordo nel tooltip; **rimborsi in una riga a parte** |
| N | **Rendite**: titoli `dist` comprati da poco e senza storico | fuori con una nota / stima da Yahoo | **fuori con una nota** ora; Yahoo nel round 4 |
| O | **Debiti**: senza debiti in corso; carta di credito senza piano; dettaglio | mostrare «Nessun debito in corso» o nascondere; carta saldata il mese dopo o «senza piano»; mese per mese o a inizio d'anno | **mostrare** (è una buona notizia); carta **«senza piano»**; **mese per mese** (i tick si diradano da soli) |
| P | **Obiettivi**: forma e ritmo | elenco con barre / linea del tempo; ritmo del conto su 6 o 12 mesi; senza ritmo, chiedere di impostarlo o salvare la storia dei «Versa» | **elenco**; **6 mesi**; **chiedere di impostare** il versamento (la storia dei versamenti è un lavoro a sé) |
| Q | **Allineare le pagine esistenti** nello stesso round | sì / più avanti | **sì**: Crescita e annual_review (round 3), Debiti → Panoramica (round 2), Portafoglio → Rendite (round 2), Pensione (round 1). Altrimenti pagina e dashboard danno due numeri diversi |

## 4. Rischi

1. **Numeri che cambiano (decisione A).**
   - Rischio: la correzione di `balance_sheet` cambia le cifre storiche già viste (card a fine periodo passato, Andamento del patrimonio, Stato patrimoniale, Crescita).
   - Rimedio: un test prima della correzione, una nota nel registro, una riga nelle note di rilascio.
2. **Prestazioni della Panoramica.**
   - Rischio: dopo UI-69 tutti i blocchi sono sulla pagina, quindi si calcolano tutti a ogni apertura (Monte Carlo 1.000 × ~55 anni, `monthly_returns` con un valore per ogni fine mese, `payoff` fino a 300 mesi, 3 proiezioni a 120 mesi).
   - Rimedio: `request_cache` (P4), nessuna cache permanente; misurare il tempo della pagina sul database demo a 3 anni prima e dopo ogni round.
3. **Doppi conteggi.** Sono possibili in tre punti:
   - rendite dentro il Risparmio;
   - cedole storiche più le cedole del calendario;
   - due obiettivi sullo stesso conto.
   Rimedio: un test esplicito per ciascuno e, dove resta, una nota sotto il blocco.
4. **Pagina e blocco che divergono.**
   - Rischio: ogni blocco ha una pagina gemella (Pensione, Rendimenti, Debiti, Obiettivi, Rendite, Crescita).
   - Rimedio: una sola funzione di servizio per entrambe, e un test che confronta i due numeri.
5. **Dati inventati (UI-19).**
   - Rischio: il piano Pensione non salvato (età 40), gli obiettivi senza ritmo, la stima dei dividendi.
   - Rimedio: stati vuoti con il motivo vero; la stima sempre detta «stima» e disegnata diversa dal certo.
6. **Dati demo incompleti.**
   - Rischio: oggi la demo non ha un piano Pensione né obiettivi collegati o con versamento, quindi mostrerebbe solo stati vuoti.
   - Rimedio: aggiornare `genera_completo.py` nello stesso round.
7. **Scrittura in GET.**
   - Rischio: `planning.sync` modifica gli oggetti e la dashboard non deve fare commit.
   - Rimedio: `saved_now()` e un test su `db.session.dirty`.
8. **Privacy e serializzazione.**
   - Rischio: gli importi sugli assi e nei tooltip devono passare per `formatMoney` (mascherati da main.js); `|tojson` scrive le date come «Wed, 01 Jan…».
   - Rimedio: P3 e una prova manuale con la privacy attiva.
9. **Tempo della suite.**
   - Rischio: la suite gira in ~30 minuti contro un limite di 40, e ogni round aggiunge test di servizio e di pagina.
   - Rimedio: test di servizio su archivi piccoli; niente Monte Carlo a 1.000 percorsi nei test dove non serve (`runs` ridotto, salvo il test di coerenza con la pagina).
10. **Verifica a schermo limitata su Windows.**
    - Rischio: i test live nel browser non girano qui.
    - Rimedio: prova manuale con `python scripts/demo_server.py` (porta 5055); test live al primo passaggio su Linux/CI.
11. **Ipotesi da spiegare.**
    - Rischio: tasso fisso dei debiti, euro di oggi, prezzi mensili per il calo.
    - Rimedio: la «i» di ogni blocco lo dice in una frase; nessuna precisione apparente (cifre arrotondate nei sottotitoli delle proiezioni).

---

## Appendice: analisi complete per blocco

### A1. Variazione del patrimonio (`net_worth_bridge`), cascata del periodo

**Domanda.** Perché il mio patrimonio netto è cambiato nel periodo scelto? Quanto viene dal risparmio, quanto dai mercati e dalle rendite, quanto mi sono costati commissioni e tasse, quanto viene dai debiti rimborsati e dai beni?

**Dati di oggi.** Il motivo dello schizzo (index.html:606, «I movimenti che servono ci sono già») è giusto ma incompleto: il grosso del calcolo esiste già.
- `app/services/net_worth_growth.py` (F20g) scompone mese per mese la variazione del netto in:
  - `savings`: `value_total` delle entrate − uscite;
  - `markets`: valore dei titoli con le quantità di allora via `units_after`, − acquisti netti − nuovi beni;
  - `debt_repaid`: `_owed` inizio − fine, dai piani di ammortamento;
  - `new_assets`;
  - `other`: il residuo.
- La scomposizione è usata da Contabilità → Crescita (barre impilate) e da `annual_review`.
- Ci sono anche:
  - `income_report.payments(start, end)`: dividendi, cedole, interessi;
  - le commissioni come movimenti con `fee_for_id` (`holding_moves.fees`, `portfolio_overview._fees`), più quelle sciolte con la categoria `broker.FEE_CATEGORY`;
  - le imposte sui titoli (`portfolio_ops.kind_of` → «tax», `TAX_CATEGORY`);
  - `capital_gains.realized`;
  - `wealth.prices_on` con il database dei prezzi;
  - `valuations.depreciate`;
  - `wealth.ASSET_CLASSES`.
- `makeBarChart` accetta già barre fluttuanti `[low, high]` (le usa il Bridge del mese).

**Manca:**
1. una funzione per un intervallo qualsiasi;
2. la divisione di `savings` in risparmio, rendite, commissioni e tasse, e di `markets` in investimenti contro beni (l'ammortamento dell'auto oggi finisce in «Mercati»);
3. la classificazione delle commissioni con `fee_for_id`, che oggi finiscono in «Altro»;
4. l'effetto cambio per periodo, il bollo pro rata (F56b) e le tasse per operazione (F45).

**Verificato nel codice:** `wealth.balance_sheet` a una data passata usa le quantità di oggi, e il netto di `net_worth_growth` non comprende Debiti vari né prestiti tra persone.

**Calcolo.** Nuova `net_worth_growth.between(first, last)`.
- Date: (S, E) = `period.bounds(today)`; apertura O = S − 1 giorno; chiusura C = min(E − 1 giorno, oggi). Se S > oggi → `None`.
- Netto a una data: NW(d) = liquidità + titoli con le quantità di allora − debiti (+ Debiti vari e persone, se si allinea a `balance_sheet`). Δ = NW(C) − NW(O); % solo se NW(O) > 0.
- Movimenti in (O, C]:
  - **Rendite** R = Σ `payments`.
  - **Tasse** T = uscite con titolo nella categoria Tasse (+ bollo, da decidere).
  - **Commissioni** F = movimenti con `fee_for_id` + uscite con titolo nella categoria Commissioni.
  - **Risparmio** = (entrate − uscite) − R + T + F_sciolte.
  - **Mercati** M = sulle sole classi d'investimento, come in F20g; nel tooltip il realizzato.
  - **Beni** B = rivalutazioni, ammortamenti e nuovi beni.
  - **Debiti** D = `_owed(O)` − `_owed(C)`.
  - **Altro** A = Δ − (somma delle voci), mostrato solo se |A| ≥ max(1 €, 0,5 % di |Δ|).
- Uscita: `{opening, closing, change, pct, steps[], partial, first, last}`.
- Casi limite:
  - archivio vuoto o futuro → `None`;
  - NW(O) = 0 → niente %;
  - tutto in valuta base;
  - giroconti e acquisti/vendite neutri;
  - più anni: una chiamata sola;
  - privacy: importi solo con `|money` e `formatMoney`.

**Grafico.**
- Cascata di barre fluttuanti di sole variazioni da 0, a 1/3 di larghezza, in «Nel tempo» accanto ad «Andamento del patrimonio».
- Intestazione: «Variazione del patrimonio — {periodo}», con il sottotitolo «Da 182.400 € a 191.150 € · +8.750 € (+4,8 %)» e «in corso fino a oggi» se il periodo non è chiuso.
- Barre, nell'ordine: Risparmio (verde) · Rendite (blu) · Mercati (blu ±) · Commissioni (rosso) · Tasse e bollo (rosso) · Debiti (viola) · Beni (grigio) · Altro (grigio chiaro) · Variazione (verde o rosso). Le barre a zero non si disegnano.
- Consigliata la versione orizzontale.
- Tooltip con l'importo, la quota della variazione e il contenuto della voce.
- Icona «i»: «Le barre spiegano la variazione del patrimonio netto nel periodo: risparmio, rendite, mercati, costi, debiti e beni. Acquisti, vendite e giroconti non la cambiano.»
- Clic sulle barre:
  - Risparmio → `accounting.cash_flow`;
  - Rendite → `portfolio.income`;
  - Mercati → `portfolio.performance_page`;
  - Commissioni e Tasse → `portfolio.orders_page`;
  - Debiti → `debt.index`;
  - «Vedi tutto» → `accounting.growth`.
- Stato vuoto: lo schizzo `waterfall` con il motivo vero. `aria-label` sul canvas (G70).

**Periodo.** Segue il periodo condiviso (PERIOD_VIEWS). Registrazione: `"net_worth_bridge": lambda day: dashboard_charts.net_worth_bridge(pie_start, as_of)`. Con «Confronta» si può aggiungere nel tooltip il periodo prima (facoltativo).

**Dipendenze:**
- F20g (da estendere con `between`);
- `income_report.payments`;
- `kind_of` / `TAX_CATEGORY`, `FEE_CATEGORY`, `holding_moves.fees`;
- `capital_gains.realized`;
- F110, F114, F119 (prezzi);
- la correzione di `balance_sheet` a date passate;
- F45, F56b e l'effetto cambio, non bloccanti;
- una voce UI-nn.

**Sforzo:** M (L con l'effetto cambio e il bollo).

**Test:**
- la somma dei passi + Altro = Δ, con Altro = 0;
- la commissione in Commissioni, il dividendo in Rendite;
- acquisti e vendite neutri;
- l'auto in Beni;
- un nuovo prestito viola negativo;
- `between` su 12 mesi = `months(12)`;
- periodo futuro o archivio vuoto → `None`;
- `partial` per il periodo in corso; più anni con una chiamata sola;
- inizio e fine = `balance_sheet`;
- canvas presente e non più `ghost-card`; interruttore; non calcolato se assente dalla pagina;
- soglia di Altro e barre a zero.

**Domande aperte:**
- quale netto per inizio e fine;
- sole variazioni o cascata classica;
- colori per significato o per segno;
- bollo nella prima versione;
- interessi passivi a parte;
- orizzontale o verticale;
- allineare Crescita e `annual_review`.

### A2. Patrimonio tra 10 anni (`future_net_worth`)

**Domanda.** Se continuo a risparmiare come adesso e i miei investimenti rendono quanto ipotizzo, quanto patrimonio netto avrò tra 10 anni, e quanto è incerta la stima?

**Dati di oggi.** Il motivo dello schizzo è giusto: c'è tutto quello che serve.
- `planning.future_value` e `_monthly_rate` (scenari ±2 degli Obiettivi);
- `planning.Retirement`, `load()`, `suggested()` e `simulate`;
- `wealth.balance_sheet`;
- `wealth.schedule`, `balance_on`, `installment`, `debt_summary`, `debts_projection`;
- `valuations.worth` + `depreciation_rate`;
- `value_total` e `analytics.last_12_months`;
- `holding_moves.trades`;
- `MIN_HISTORY = 3`;
- lo stile della banda di `future_balance`.

Manca la funzione di proiezione e il suo disegno. `forecast.load` arriva al massimo a 24 mesi.

**Calcolo.** Nuova `dashboard_charts.future_net_worth(today)` (o `planning.net_worth_path`).
1. **Partenza** da `balance_sheet(today)`: liquidità, investimenti, veicoli, altri beni, debiti a piano e senza piano.
2. **Ritmo di risparmio** s = (entrate − uscite) degli ultimi 12 mesi completi / 12, meno le rendite se il rendimento è totale. Quota investita q = acquisti netti / (s × 12), tra 0 e 1. Con meno di 3 mesi → `None`.
3. **Ipotesi** da `planning.load()`, in euro di oggi: rendimento reale mensile rr = ((1+r)/(1+i))^(1/12) − 1. La liquidità perde i (o rende il tasso privo di rischio); la casa resta costante; i veicoli seguono `valuations.worth`.
4. **120 mesi**, mese per mese:
   - I = I(1+rr) + q·s;
   - L = L(1+rl) + (1−q)·s;
   - debiti da `balance_on`, deflazionati; la rata estinta torna risparmio;
   - dalla pensione s = −(spese − pensione)/12;
   - netto = L + I + beni − debiti.
5. **Banda**: lo stesso calcolo con r−2 e r+2.
6. **Passato**: `balance_sheet` al 31/12 degli ultimi 5 anni + oggi.

Uscita: `{labels, past, central, low, high, end, end_low, end_high, monthly_saving, invested_share, rate, inflation, retire_year?, debt_free_year?}`.

Casi limite:
- risparmio negativo → la linea scende;
- liquidità sotto zero → si segnala l'anno e si preleva dagli investimenti;
- q = 0 → banda stretta;
- netto 0 e risparmio 0 → stato vuoto;
- tutto in euro; giroconti esclusi; privacy rispettata.

**Grafico.**
- Linea a 2/3 di larghezza, nella fascia Futuro accanto a Pensione e nella vista Patrimonio.
- Asse x annuale: gli anni passati, «Oggi», poi i 10 anni futuri.
- Serie: passato verde pieno; futuro verde tratteggiato [6, 4]; banda grigia tra «Più prudente» e «Più ottimista» (`fill '-1'`, 0.12, `noLegend`). Facoltativa una linea «Solo risparmio».
- Sottotitolo: «Nel {anno} circa 412.000 € (da 350.000 a 480.000) · risparmio 850 € al mese · rendimento 5 %, inflazione 2 %, in euro di oggi».
- Pulsante «Cambia le ipotesi →» verso `forecast.retirement`.
- Icona «i»: «Il patrimonio di oggi con il risparmio medio degli ultimi 12 mesi e il rendimento di Pensione e FIRE, in euro di oggi. La banda: rendimento 2 punti più basso o più alto. I debiti scendono con i loro piani.»
- Tooltip per anno; marcatori facoltativi sull'anno in cui finisce un debito e su quello della pensione.
- Stato vuoto: schizzo `line` con «Servono almeno 3 mesi completi…». `aria-label` (G70).

**Periodo.** Non lo segue: parte da oggi, anche nelle viste che hanno la riga del periodo. Registrazione in `new_blocks` come `future_balance`.

**Dipendenze:**
- F20i (`future_value`, `load`);
- `balance_sheet` e i piani dei debiti;
- `valuations.worth`;
- `value_total`, `last_12_months`, `trades`;
- `income_report.payments`;
- `MIN_HISTORY` e `dashboard_future`;
- la correzione di `balance_sheet` per il passato;
- la coerenza con `fire`;
- una voce UI-nn.

**Sforzo:** M (~80–100 righe).

**Test:**
- 0 € di partenza, 1.000 €/mese, q = 1, reale 0 → 120.000 €;
- uguale a `future_value` sui soli investimenti;
- low < central < high;
- un prestito che finisce fra 3 anni;
- un'auto al 15 %;
- una pensione dentro i 10 anni;
- risparmio negativo con la liquidità che non va sotto zero;
- meno di 3 mesi → `None`;
- senza piano → `suggested()`;
- il punto «Oggi» uguale alla card;
- dashboard `view=future` con il canvas e non più `ghost-card` (aggiornare `test_dashboard_month_and_bands.py:64`); interruttore; non calcolato se assente.

**Domande aperte:**
- euro di oggi o nominali;
- ipotesi da Pensione o un selettore nel blocco;
- ±2 punti o Monte Carlo;
- liquidità allo 0 % o al tasso privo di rischio;
- rata estinta che torna risparmio;
- media di 12 mesi o il primo anno della previsione;
- obiettivi datati tolti dal patrimonio;
- rivalutazione della casa.

### A3. Pensione e indipendenza finanziaria (`fire`)

**Domanda.** Con il patrimonio e il risparmio di oggi i soldi mi bastano fino alla fine, e a che età sono indipendente?

**Dati di oggi.** Il calcolo c'è tutto:
- `planning.Retirement`, `load()` (il piano salvato in `planning.retirement`, altrimenti `suggested()`);
- `simulate()`: 1.000 percorsi, seme fisso, restituisce `ages`, `p10`/`p50`/`p90`, `success`, `median_at_retirement`, `sustainable`, `needed`, `fire_age`, `first_broke`, `gap`;
- la pagina `forecast.retirement` disegna 3 linee (G17), senza ventaglio né la linea «Quanto serve» (G59-G60).

Mancano:
- i percentili 25/75;
- un modo di saltare la seconda simulazione «senza passaggio»: `glide=False` toglierebbe il passaggio, va aggiunto un parametro;
- la data del salvataggio (età e patrimonio invecchiano);
- un modo di sapere se il piano è stato salvato davvero.

**Calcolo.**
1. `dashboard_charts.retirement_fan(today)` in `new_blocks`; si ferma se `not allowed('forecast')`.
2. Senza un piano salvato → `{'state': 'unset'}`.
3. `simulate(plan, compare=False)`; su `ValueError` → `'invalid'`.
4. Le bande diventano 0.1, 0.25, 0.5, 0.75, 0.9.
5. Uscita: `ages`, p10…p90, `needed`, `retire_at` con il suo indice, `success`, `fire_age`, `median_at_retirement`, `first_broke`, `gap`. Solo numeri e stringhe.
6. Casi limite:
   - gap 0 → «La pensione copre le spese»;
   - tutto a 0 → stato `'empty'`;
   - `fire_age` `None` → «non raggiunta entro i %(age)s anni»;
   - tutto in euro di oggi.
7. Costo: poche decine di ms; stesso seme, niente cache.

**Grafico.**
- Linea a 1/3 di larghezza (`chart-h-md`).
- Bande blu: 10–90 a 0.10 e 25–75 a 0.18; mediana blu piena con un punto all'età della pensione; «Quanto serve» grigio tratteggiato (DESIGN §9).
- Nessuna legenda. Tooltip: «A 67 anni: mediana X · 10 % peggiore Y · serve Z».
- Numero in evidenza: la probabilità di successo (verde ≥ 85 %, ambra ≥ 60 %, rosso sotto), con «Indipendenza a 58 anni · a 65 anni mediana 610.000 €».
- Icona «i»: Monte Carlo, euro di oggi, data del piano, non segue il periodo.
- Senza piano o con un piano non valido: card con `empty_state` e il pulsante «Imposta il piano».
- Pulsante «Pensione →»; sul telefono un tick ogni 10 anni.
- Lo stesso grafico su `retirement.html`.

**Periodo.** Non lo segue (fascia Futuro e vista Investimenti); in Panoramica la «i» lo dice.

**Dipendenze:**
- `compare=False` e i percentili 25/75 in `planning`;
- G59-G60;
- `sections.allowed('forecast')`;
- una voce UI-nn e §9.1 punto 4;
- traduzioni EN;
- un piano salvato nei dati demo.

**Sforzo:** S-M (~1 g).

**Test:**
- `'unset'` → «Imposta il piano», non lo schizzo;
- i numeri coincidono con `simulate` (stesso seme);
- `compare=False` senza `without`, con lo stesso `success`;
- i percentili ordinati;
- gap 0;
- `'invalid'` → la pagina risponde 200;
- Previsioni bloccata → blocco assente;
- non calcolato se assente dal layout;
- `|tojson` senza date;
- `retirement.html` con 6 serie;
- `test_pages`: canvas `fireChart`; `untested_functions` a 0.

**Domande aperte:**
- senza piano: stato vuoto o cifre proposte;
- patrimonio salvato o quello di oggi;
- anno di nascita invece dell'età;
- il numero in evidenza;
- colore del ventaglio (blu o neutro).

### A4. Obiettivi: quando ci arrivo (`goals_eta`)

**Domanda.** Per ogni obiettivo, quando ci arrivo al ritmo di oggi, e sono in tempo per la data che mi sono dato?

**Dati di oggi.** Il motivo è in parte superato:
- `Goal` ha già `account_id`, `monthly_contribution`, `expected_return`;
- `planning.goal_plan` restituisce `reached_on`, `needed`, `months_left` e gli scenari ±2;
- `months_to`, `required_monthly` e `future_value` sono testati;
- la pagina Obiettivi mostra le cifre senza grafico.

Mancano:
- il collegamento a un portafoglio o a un titolo (T22);
- la storia dei «Versa»;
- una lettura senza scrittura (`sync` modifica gli oggetti ORM);
- nei dati demo, obiettivi con un conto o un versamento.

**Calcolo.**
1. `dashboard_charts.goals_eta(today)`; si ferma se `not allowed('goals')`.
2. Gli obiettivi attivi.
3. `present` = `planning.saved_now(goal)`: il saldo del conto (≥ 0, convertito con `currency.to_base`) o `saved_amount`, senza scrivere.
4. Ritmo: `monthly_contribution`, altrimenti (saldo di oggi − saldo di 6 mesi fa)/6 se > 0, altrimenti nessuno.
5. `eta = add_months(today, months_to(...))`, oppure `None`.
6. Stati: `late` (con il ritardo in mesi), `on_time`, `expired`, `no_date`, `no_pace`; `needed` = `required_monthly`.
7. Tacca: (oggi − creazione) / (data obiettivo − creazione).
8. Ordine: prima l'emergenza, poi `late` ed `expired`, poi per data; massimo 5 righe e «+N altri».
9. Uscita: `rows`, `on_time_count`, `dated_count`, `saved_total`, `target_total`, `completed_count`; nessuna data come oggetto.
10. Casi limite:
    - nessun obiettivo → «Crea un obiettivo» con i tre suggeriti;
    - tutti raggiunti → «Tutti raggiunti»;
    - stesso conto → nota del doppio conteggio;
    - scaduto in rosso;
    - privacy.

**Grafico.**
- Elenco HTML (stile `budget-mini`), una riga per obiettivo: nome e data prevista in grassetto; barra verde con la tacca grigia; sotto lo stato («9.000 / 15.000 € · in tempo», «in ritardo di 4 mesi · servono 320 €/mese», «imposta un versamento mensile»).
- Il fondo d'emergenza ha l'icona dello scudo.
- Intestazione: «3 su 4 in tempo», con «Messo da parte 12.400 € su 26.200 €».
- Icona «i»: da dove viene la data prevista; da oggi.
- Pulsante «Obiettivi →»; clic sulla riga verso la modifica.
- Lo stesso elenco in cima alla pagina Obiettivi (REDESIGN §7).
- Alternativa: una linea del tempo.

**Periodo.** Non lo segue.

**Dipendenze:**
- `planning.saved_now`;
- `allowed('goals')`;
- T22 e T23 per dopo;
- dati demo;
- una voce UI-nn; traduzioni EN.

**Sforzo:** M (~1,5 g).

**Test:**
- 1.000 su 5.000 con 400 €/mese → +10 mesi, `on_time`;
- `late` con il ritardo e `needed`;
- ritmo dal conto; ritmo ≤ 0 → `no_pace`;
- nessuna scrittura;
- ordine con l'emergenza per prima e al massimo 5 righe;
- nessun obiettivo; tutti completati;
- `expired`;
- doppio conteggio;
- modulo spento;
- `|tojson`;
- `test_goal_plan_and_sync` verde; `untested_functions` a 0.

**Domande aperte:**
- elenco o linea del tempo;
- senza ritmo: chiedere o salvare la storia dei «Versa»;
- stesso conto: dividere o avvisare;
- il numero in evidenza;
- ritmo su 6 o 12 mesi.

### A5. Debiti: quando finisco (`debt_payoff`)

**Domanda.** Quando avrò finito di pagare tutti i debiti, quanto mi resta e quanti interessi devo ancora pagare?

**Dati di oggi.** I piani ci sono: `installment`, `schedule`, `never_ends`, `balance_on`, `debt_summary`, `debts()`, `debt_picture()`, `debts_projection()` (10 anni a inizio d'anno, «Oggi» non tradotto).

Limite: per una data futura `balance_on` restituisce il saldo inserito a mano sempre uguale; con il conto del prestito (F34) ricade sul contratto. Mancano:
- la curva dal saldo vero fino a zero;
- il confronto con il contratto (G35);
- la proiezione dei debiti senza piano.

**Calcolo.**
1. `wealth.payoff(today)`, riusata da `dashboard_charts.debt_payoff` e dalla Panoramica di Debiti; si ferma se `not allowed('debt')`.
2. Per ogni debito con saldo > 0: b0, r = tasso/1200, `pay` = `installment`. Senza rata → `no_plan`; `pay` ≤ b0·r → `never_ends`.
3. Prima rata: la prima riga di `schedule()` dopo oggi, oppure il mese dopo.
4. Ammortamento dal saldo vero, mese per mese fino a `MAX_PLAN_MONTHS`.
5. Contratto dalla riga di `schedule()`.
6. Somma per mese: `residual`, `contract` (solo se lo scarto supera l'1 %).
7. Uscita: `labels`, `residual`, `contract`, `total_today` = `debt_picture()['section']`, `end_label`, `interest_left`, `debts[]`, `no_plan`, `never_ends`, `other_debts`.
8. Casi limite: nessun debito; tasso 0; solo debiti senza piano; `never_ends` fuori dalla somma; tasso fisso; valuta base; rate F34 tramite il saldo del conto; privacy.

**Grafico.**
- Area viola (unico uso del viola) a 0.15, `tension 0`; contratto grigio tratteggiato solo se diverso.
- 1/3 di larghezza; asse x mm/aa; nessuna legenda; tooltip «03/2031 · residuo 84.200 € · da contratto 88.900 €».
- Intestazione: «Finisci a 03/2047», con «Ancora 152.300 € · interessi da pagare 61.400 €».
- Elenco dei primi 3 debiti, con i badge «mai» e «senza piano» e la riga «+ … di altri debiti senza piano».
- Icona «i»: tasso fisso, da oggi, il tratteggio è il contratto.
- Pulsante «Debiti →»; clic verso `debt.index?tab=amortization`.
- Lo stesso grafico nella Panoramica di Debiti; «Ultima rata» allineata.

**Periodo.** Non lo segue, anche nella scheda Patrimonio; il totale coincide con «Debito totale» di oggi.

**Dipendenze:**
- `wealth.payoff`;
- `schedule`, `installment`, `debt_summary`, `debt_picture`;
- `allowed('debt')`;
- T24 per dopo;
- una voce UI-nn e le traduzioni EN (anche «Oggi»);
- un caso demo con il saldo inserito a mano.

**Sforzo:** M (~1,5 g).

**Test:**
- 12.000 € a tasso 0 con 3 rate pagate → 9 mesi;
- saldo a mano più basso → fine anticipata, contratto fino a `schedule()[-1]`;
- conto F34 con una rata in più;
- `residual[0] == section`;
- `never_ends`; `no_plan`; `other_debts`;
- nessun debito; modulo spento;
- `contract` `None` sotto l'1 %;
- Panoramica di Debiti e «Ultima rata»;
- `|tojson`; `untested_functions` a 0.

**Domande aperte:**
- nascondere o mostrare il blocco senza debiti;
- la carta di credito;
- mese per mese o a inizio d'anno;
- area unica o impilata per debito;
- «Ultima rata» dal saldo vero o con le due date affiancate.

### A6. Calo dal massimo (`drawdown`)

**Domanda.** Di quanto i miei investimenti sono oggi sotto il loro punto più alto, da quanto tempo, e qual è stato il calo peggiore (e se l'ho recuperato)?

**Dati di oggi.** Il motivo dello schizzo è superato:
- `performance.monthly_returns` (TWR mensile Modified Dietz, solo titoli, D12);
- `report()` con `drawdowns`, `from_peak`, `max_drawdown`, `drawdown_months`, `drawdown_recovered`, `underwater_months`;
- `drawdown_spells()`;
- il grafico `drawdownChart` in Rendimenti;
- prezzi storici (`market_data`, `history_filler`, `fx_store`), `daily_values()`, `portfolio_overview.investments()`.

Mancano:
1. una funzione leggera per la dashboard;
2. il TWR giornaliero (F47 parte 4);
3. la cache `daily_valuations`;
4. il passaggio dei dati nella rotta.

**Calcolo, fase A (mensile).** `performance.underwater(holdings, today, months=None)`:
1. `monthly_returns`; con meno di 2 rendimenti → `{"empty": "few"}`;
2. indice cumulato, picco dall'inizio della storia, dd = (L/P − 1)×100;
3. `spells`: il calo in corso, il calo peggiore e il recupero;
4. finestra: il periodo condiviso, oppure 36 mesi nella vista Investimenti;
5. uscita: `labels`, `dd`, `today_dd`, `underwater_months`, `peak_label`, `worst`, `at_peak`.

`request_cache` per `monthly_returns`. La chiave si calcola se `drawdown` è in `on_page`.

**Calcolo, fase B (giornaliera).** `daily_twr` da `daily_values` e dai flussi del giorno; si usa solo con una copertura ≥ 80 %.

Casi limite: nessun titolo; storia sotto i 2 mesi; base ≤ 0; periodo fuori dai dati; tutto in euro; liquidità fuori perimetro; solo percentuali (niente da mascherare, salvo un eventuale importo in euro).

**Grafico.**
- Area sotto lo zero: rossa tenue (0.12) con bordo rosso, `tension 0`, `pointRadius 0`, linea dello zero grigia, punto sul minimo «−18,4 % · 03/25».
- Nessuna legenda; tooltip «06/25: 8,4 % sotto il massimo».
- Icona «i»: «Di quanto i titoli (TWR, senza contare versamenti e vendite) sono sotto il loro punto più alto precedente, mese per mese; zero quando sono al massimo».
- Sottotitolo: «Oggi −3,2 % · sotto il massimo da 4 mesi (dal 07/26)» oppure «Al massimo storico». Seconda riga con il calo peggiore e il recupero.
- Pulsante «Rendimenti →»; 1/3 di larghezza; con meno di 6 mesi la nota «storia breve»; stato vuoto con `empty_state`.

**Periodo.** In parte: nelle viste con il periodo, l'asse x mostra i mesi del periodo e il picco viene dall'inizio della storia («a fine periodo» oppure «oggi»); nella vista Investimenti 36 mesi.

**Dipendenze:**
- `monthly_returns` e `drawdown_spells`;
- `underwater()` e `request_cache`;
- rotta e template (riga 607);
- F47 parte 4 per la fase B;
- `tests/test_pages.py:198`;
- traduzioni e una voce UI-nn.

**Sforzo:** S (fase A) · M (fase B).

**Test:**
- [+10, −10, +5, +10] → [0, −10, −5,5, 0];
- calo in corso;
- picco da prima della finestra;
- casi vuoti;
- coerenza con Rendimenti;
- un acquisto grande non crea un falso massimo;
- pagina e permessi;
- 36 mesi o 12 etichette;
- `request_cache`;
- (fase B) copertura sotto l'80 % → ricade sul mensile.

**Domande aperte:**
- mensile ora o giornaliero dopo;
- area rossa o blu;
- periodo condiviso o tutta la storia;
- anche «−€ X dal massimo»;
- in Panoramica accanto a «Investimenti: valore e versato».

### A7. Rendite dei prossimi 12 mesi (`future_income`)

**Domanda.** Quanto incasserò da cedole e dividendi nei prossimi 12 mesi, mese per mese, e quanto di questo è certo (le cedole dei titoli di Stato) e quanto stimato (i dividendi)?

**Dati di oggi.** Il motivo dello schizzo è superato:
1. `bonds.schedule` e `upcoming(holdings, on, months=12)` (F53), con lordo e netto (12,5 % e 26 %) e il rimborso; la pagina Rendite le mostra già;
2. `income_report.payments()` e `report()` (`last_12`, `monthly_average`), ma la stima a 12 mesi è `last_12` ripetuto: non è divisa per mese, conta i titoli venduti, non scala sulle quote e conta due volte le cedole;
3. `Holding.distribution`;
4. `units_after`;
5. `market_data` scarta i dividendi di Yahoo.

Manca la funzione che unisce le due fonti, la chiave di contesto e la card.

**Calcolo.** `income_report.next_12(today)`: 12 mesi a partire da domani, titoli con quote > 0.
1. **Cedole certe**: `bonds.upcoming`, nette per mese, lordo nel tooltip; i rimborsi in una riga a parte.
2. **Dividendi stimati**: per i titoli non obbligazionari e non `acc`, i pagamenti degli ultimi 12 mesi diviso le quote di allora, × le quote di oggi, alla stessa data + 12 mesi. Le obbligazioni sono escluse (nessun doppio conteggio); i titoli venduti non contano.
3. **Interessi dei conti**: serie facoltativa.
4. **Uscita**: `labels`, `coupons`, `dividends`, `interest`, `total`, `monthly`, `certain`, `estimated`, i 3 prossimi incassi, `redemptions`, `missing`.

Casi limite: nessun titolo; solo `acc`; obbligazione senza scadenza; valuta base; privacy (anche l'asse y).

**Grafico.**
- Barre impilate per 12 mesi, in blu: cedole piene, dividendi più chiari o a righe (come «Dai risparmi» di UI-70); interessi in verde. Legenda in basso.
- Tooltip: «Cedole € 220 (lordo € 251) · Dividendi stimati € 85 · Totale € 305».
- Clic verso `portfolio.income#bond-coupons`.
- Icona «i»: «Le cedole delle obbligazioni dal loro calendario, nette; i dividendi stimati ripetendo quelli degli ultimi 12 mesi sulle quote di oggi. Non sono rendite i rimborsi a scadenza».
- Sottotitolo: «In tutto € 3.120 netti · € 260 al mese · certe € 2.200».
- Elenco dei 3 prossimi incassi e la riga dei rimborsi; pulsante «Rendite →»; 1/3 di larghezza, `chart-h-sm`.

**Periodo.** Non lo segue.

**Dipendenze:**
- `bonds.upcoming` e `schedule`;
- `payments` e la nuova `next_12`; `units_after`;
- `investments()`;
- `new_blocks`;
- template (riga 612) e il filtro dei permessi (riga 210);
- facoltativo: i dividendi di Yahoo;
- l'allineamento della pagina Rendite e di `portfolio_highlights`;
- traduzioni e una voce UI-nn.

**Sforzo:** M (la parte Yahoo sarebbe un altro M).

**Test:**
- BTP 4,40 % → due cedole da 220 lordi / 192,50 netti;
- BOT → solo il rimborso;
- `dist` da 100 a 150 quote → ×1,5;
- `acc` con un dividendo per errore (decidere);
- venduto del tutto o a metà;
- cedola contata una volta sola;
- pagamento di ieri → dentro l'ultimo mese;
- casi vuoti;
- `missing`;
- USD → euro;
- pagina e permessi;
- coerenza con la pagina Rendite.

**Domande aperte:**
- interessi dei conti inclusi;
- netto o lordo;
- i rimborsi;
- `dist` senza storico;
- allineare subito Rendite e Panoramica del Portafoglio;
- in Panoramica accanto a Pensione e FIRE.

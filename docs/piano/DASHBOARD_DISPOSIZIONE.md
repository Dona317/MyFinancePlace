# Dashboard: la disposizione predefinita, dal quadro al dettaglio

> Proposta del 4 dic 2026, **approvata e fatta il 4–5 dic** (UI-83 il tempo, UI-84 la disposizione, UI-90 la
> previsione onesta in DESIGN.md). Nasce dalle richieste dell'utente del 3–4 dic (nomi delle fasce, «Come sto»,
> «Nel tempo» bloccato sul mese, la previsione da ~1 milione, la scheda «Questo mese», un flusso dal macro al micro
> uguale in tutte le schede, l'anno in corso come periodo di partenza). L'analisi del codice è stata fatta in sola
> lettura: inventario dei 35 blocchi, logica dei periodi, diagnosi delle previsioni sul database demo, tre proposte
> indipendenti messe a confronto e un controllo finale di completezza.

## 1. La regola, uguale in ogni scheda

**Ogni scheda risponde a una domanda e si legge in al massimo tre righe.**

| Riga | Livello | Cosa contiene |
|---|---|---|
| 1 | **Quadro** | la risposta alla domanda della scheda, in un colpo d'occhio |
| 2 | **Spiegazione** | da dove viene e dove va: le parti che spiegano la riga 1 |
| 3 | **Dettaglio** | le cose da fare e i dettagli; nascosta di partenza, si accende da «Modifica» |

Ogni riga si chiude a tre terzi: il grafico largo (2/3, asse dei mesi o dei giorni) a sinistra, il blocco che lo
completa (1/3) a destra. **Ogni blocco ha una scheda di casa e una sola larghezza**, uguale ovunque. La Panoramica
applica la stessa regola alla pagina intera: in testa le cifre, poi una fascia per scheda, dal più ampio al più stretto.

## 2. Il tempo: due regole sole

1. **Il periodo in alto parte dall'anno in corso** (letto dalla data di oggi). Tutti i blocchi che seguono il periodo
   mostrano quell'anno fino a oggi.
2. **«Questo mese» è sempre il mese di oggi** e non segue la pillola del periodo: il suo titolo lo scrive
   («Questo mese · dicembre 2026»), così resta chiaro anche dopo aver fatto scorrere la pagina.

Cosa segue cosa:

| Fascia / scheda | Periodo |
|---|---|
| Testata (card) | oggi |
| «Entrate e uscite» con «Confronta» | il periodo in alto |
| Net worth, Trend | il periodo in alto; **con un mese scelto, l'anno di quel mese fino a quel mese** (gen–nov 2026), non il mese da solo |
| Questo mese | sempre il mese di oggi |
| Portfolio, Outlook | da oggi (la «i» lo dice) |

«Andamento del patrimonio» parte dalla fine del mese prima della finestra (il 31/12 per l'anno), così anche gennaio
ha due punti.

## 3. Le fasce della Panoramica e le schede

Stesso ordine e stessi nomi per le fasce della Panoramica e per le schede in alto: **Panoramica · Net worth ·
Portfolio · Trend · Questo mese · Outlook**. I nomi in inglese sono quelli che l'utente ha chiesto (eccezione voluta
alla regola «niente inglese evitabile»); «Questo mese» resta in italiano.

### Testata (era «Come sto»): senza titolo
- Riga di card: Patrimonio netto (2), Risparmio del mese, Liquidità, Da sistemare — **di oggi** (oggi la card del
  patrimonio è a fine periodo mentre la sua linea è a oggi: si corregge).
- «Entrate e uscite — 2026» con «Confronta con 2025».

### Net worth · 2026 — «Quanto valgo, perché è cambiato e quanto sono solido?»
| Riga | 2/3 | 1/3 |
|---|---|---|
| Quadro | Andamento del patrimonio | Variazione del patrimonio (cascata) |
| Spiegazione | Salute finanziaria | Debiti |

### Portfolio · oggi — «Come vanno i miei investimenti?»
| Riga | 2/3 | 1/3 |
|---|---|---|
| Quadro | Valore contro versato | Investimenti oggi |
| Spiegazione | Calo dal massimo (sempre 36 mesi) | Rendite dei prossimi 12 mesi |

### Trend · 2026 — «Com'è andato l'anno?»
| Riga | 2/3 | 1/3 |
|---|---|---|
| Quadro | Flusso di cassa e risparmio | Tasso di risparmio mese per mese |
| Spiegazione | Uscite per categoria nel tempo | Ciambella delle uscite |
| Dettaglio (nascosta) | Entrate per categoria nel tempo | Ciambella delle entrate |

### Questo mese · dicembre 2026 — «Com'è andato il mese?» (4 grafici)
| Riga | 2/3 | 1/3 |
|---|---|---|
| Quadro | Ritmo di spesa | Bridge del mese |
| Spiegazione | Flusso del denaro (Sankey) | Dove va il denaro (mappa a riquadri) |
| Dettaglio (nascosta) | Prossimi 30 giorni | Budget più vicini al limite |

Escono dalla scheda: «Flusso di cassa e risparmio» e «Uscite per categoria nel tempo» (vanno solo in Trend),
«Totale del periodo» (tolto dall'app: ripeteva le cifre di «Entrate e uscite»), «Entrate e uscite del mese»
(nascosto: le sue cifre sono già in testa al Sankey), le due ciambelle (vanno in Trend, sull'anno).

### Outlook · da oggi — «Dove sto andando?»
| Riga | 2/3 | 1/3 |
|---|---|---|
| Quadro | Patrimonio tra 10 anni | Pensione e FIRE |
| Spiegazione | Saldo dei prossimi 12 mesi (solo con la «previsione onesta», § 4) | Uscite grosse in arrivo |
| Dettaglio (nascosta) | Debiti: quando finiscono | Obiettivi: quando ci arrivo |

In Panoramica ogni fascia mostra le righe Quadro e Spiegazione, con «Apri la scheda →»; le righe Dettaglio stanno
solo nelle schede (nascoste, si accendono da «Modifica»).

## 4. La «previsione onesta» (Saldo dei prossimi 12 mesi)

Sul demo la previsione dà 32,8k € a dicembre 2027 (37,4k il bordo alto): il milione non si ripete lì. **Trovato
nell'archivio vero** (lettura in sola lettura): una «Riconciliazione» di +15.108,63 € il 29/11/2026, contata come
entrata (novembre 19.719 € contro ~1.000 € al mese) e ripetuta ogni mese dalla media. Le cause trovate nel codice spiegano come ci si arriva:

1. **Le una tantum diventano uno stipendio.** Ogni entrata non ricorrente della finestra si media e si ripete per 13
   mesi: 10k € una volta in 6 mesi → +1.667 € al mese per sempre (`forecast.py:254-264`, `75-94`). Con 150k € (una
   vendita, un'eredità, una riconciliazione) la mediana arriva a 503k € e il bordo alto a 2,09 milioni.
2. **Le riconciliazioni contano come entrate.** La previsione non usa le regole delle analisi (`totals.analysed()`):
   la «Riconciliazione» creata al primo collegamento di un conto entra come reddito (`forecast.py:506-507`).
3. **La banda non è un'incertezza**: è la somma, mese dopo mese, del metodo più ottimista fra sei, trend e
   stagionale compresi (`dashboard_charts.py:177-182`); il trend estrapola una retta per 13 mesi e la stagionalità
   moltiplica per un fattore senza limiti.
4. **Il punto di partenza non è la liquidità**: è la somma di tutte le entrate meno le uscite mai registrate
   (`forecast.py:446`), diversa dal saldo dei conti (e da «Prossimi 30 giorni»).
5. **Nessuna guardia**: bastano 3 mesi; nessun avviso se i movimenti si fermano o il reddito è molto irregolare.

Il rimedio, in una sola modifica (circa un giorno con i test), che vale anche per la pagina Previsioni e per la riga
di previsione sotto «Entrate e uscite»:
- stesse regole delle analisi e partenza dalla liquidità dello Stato patrimoniale;
- le una tantum (sopra mediana + 3·MAD della categoria) non si proiettano e si elencano sotto il grafico;
- banda vera dalla variabilità del netto mensile degli ultimi 12 mesi (8 mesi su 10 dentro), con un tetto; trend e
  stagionale fuori dalla banda;
- stati al posto dei numeri: meno di 6 mesi completi («Servono almeno 6 mesi…»), movimenti fermi da più di 45 giorni
  («I movimenti si fermano al …: importa gli estratti»), reddito molto irregolare (solo la parte certa).

Trovati anche: **«Uscite grosse in arrivo» conta due volte** mutuo, prestito auto e polizza (dal piano del debito e
dalla transazione ricorrente: ~20,7k € su 20,8k € sono il mutuo contato due volte, e una rata mensile non è una
«uscita grossa»); **«Patrimonio tra 10 anni»** media le una tantum sul ritmo di risparmio (stessa correzione del
punto 1).

## 5. Ordine dei lavori

1. Periodo: l'anno in corso come partenza; «Questo mese» fisso sul mese di oggi; Net worth e Trend con l'anno fino al
   mese scelto (`time_window`).
2. Disposizione: fasce, nomi, schede e righe come al § 3 (nuovo passo di `reveal()`, con il ripristino della
   disposizione di prima, come per UI-68).
3. Previsione onesta (§ 4) e doppioni di «Uscite grosse»; fino ad allora «Saldo dei prossimi 12 mesi» resta nascosto.
4. Test, traduzioni, voci UI-nn nel registro di DESIGN.md, verifica a schermo a 1440 e 1024 px.

## 6. Decisioni dell'utente

| # | Domanda | Decisione (4 dic 2026) |
|---|---|---|
| 1 | «Come sto»: via solo il titolo, o anche le card? | solo il titolo (scelta dell'utente) |
| 2 | Nomi in inglese (Net worth, Portfolio, Trend, Outlook) anche per le schede in alto? | sì, uguali a fasce e schede (scelta dell'utente) |
| 3 | Il periodo scelto si ricorda per sempre o riparte dall'anno in corso a ogni apertura dell'app? | riparte a ogni accesso; dentro la sessione si ricorda (scelta dell'utente) |
| 4 | Controllo in sola lettura del tuo archivio per trovare l'entrata che fa il milione? | sì: è la riconciliazione del 29/11 (§ 4) |
| 5 | Con un trimestre o un semestre scelto, Net worth e Trend partono dal 1° gennaio? | sì, una regola sola (consiglio applicato) |

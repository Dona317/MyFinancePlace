# Linee guida di design — MyFinancePlace

Le regole dell'interfaccia, in un posto solo, perché ogni pagina nuova (o rifatta) somigli alle altre.
**Va letto prima di toccare template o CSS.** Quando si prende una decisione di design nuova, si aggiunge al
[registro delle decisioni](#15-registro-delle-decisioni) in fondo e, se serve, si aggiorna la sezione che la riguarda.

Stato: prima versione, 18 nov 2026. Le voci segnate **(da fare)** sono decise ma non ancora applicate al codice:
si sistemano con le card di pulizia **T42–T48** del piano ([CARD_PROSSIME_TASK.md](../piano/CARD_PROSSIME_TASK.md),
giro D), in ordine di impatto (UI-12). Le domande non ancora decise vanno in [Decisioni aperte](#14-decisioni-aperte).

---

## 1. Principi
1. **I dati prima della decorazione.** Cifre, tabelle e grafici sono il contenuto; tutto il resto si fa piccolo.
2. **Una sola azione principale per vista.** Un solo pulsante arancio pieno; gli altri sono leggeri o con bordo.
3. **Le azioni compaiono quando servono.** Quelle sulle righe selezionate si vedono quando c'è una selezione;
   i pannelli (filtri, modifica massiva) si aprono a richiesta e la pagina ricorda se erano aperti.
4. **Coerenza prima della novità.** Prima di inventare un elemento si cerca quello che esiste già (macro e
   partial in `app/templates/partials/`); se manca, si crea riusabile.
5. **Chiaro e scuro, desktop e telefono.** Ogni modifica si guarda nei due temi e a larghezza di telefono.

## 2. Colori
Tutti i colori vengono dalle variabili di `app/static/css/theme.css` (tema chiaro e tema scuro). **Mai codici
colore scritti a mano** nei template o in `main.css`: se serve un colore nuovo si aggiunge una variabile, con il suo
valore per entrambi i temi.

### 2.1 Ruoli
| Ruolo | Variabili | Si usa per |
|---|---|---|
| Primario (arancio) | `--clr-primary`, `-hover`, `-light`, `-muted`, `--clr-on-primary` | **solo** azioni e stato attivo: pulsante principale, link, scheda/voce attiva, interruttori accesi, focus |
| Positivo (verde) | `--clr-positive`, `-bg`, `-text` | entrate, guadagni, contanti, esiti riusciti |
| Negativo (rosso) | `--clr-negative`, `-bg`, `-text` | uscite, perdite, errori, eliminazioni |
| Avviso | `--clr-warning`, `-bg` | da controllare, scadenze vicine |
| Neutro | `--clr-neutral`, `-bg` | informazioni (avvisi «info»), trasferimenti — vedi UI-08 |
| Testi | `--clr-text-primary`, `-secondary`, `-muted`, `-inverse` | gerarchia del testo |
| Superfici e bordi | `--clr-bg-app`, `-card`, `-input`, `-table-alt`, `--clr-border`, `-light` | sfondi, riquadri, campi, righe |
| Velo | `--clr-scrim` | la pagina scurita dietro un foglio dal basso (il pannello del periodo sul telefono, UI-68) |
| Menu laterale | `--clr-sidebar-*` | solo il menu laterale |
| Grafici | `--chart-1` … `--chart-8`, `--chart-amber` | serie dei grafici senza un significato proprio |

### 2.2 I colori della finanza (valgono ovunque: KPI, icone, badge, serie dei grafici)
| Cosa | Colore | Classi |
|---|---|---|
| Entrate | verde | `kpi-positive`, `.amount` positivo |
| Uscite | rosso | `kpi-negative`, `.amount` negativo |
| Contanti | verde | `kpi-positive`, `.acc-cash` |
| Investimenti (valore, investito, posizioni) | **blu** (`--chart-3`) | `kpi-blue`, colore grafico `blue` |
| Debiti (debito residuo, debiti totali, serie Debiti) | **viola** (`--chart-5`), **riservato ai debiti** | `kpi-purple`, colore grafico `purple` |
| Trasferimenti / giroconti | neutro, **non blu** (UI-08) | `.tx-transfer`, `.amount-kind.transfer` |
| Patrimonio netto, totali generali | neutro, mai arancio (UI-79) | `kpi-neutral` |

Il blu appartiene agli investimenti: `--clr-neutral` (trasferimenti, avvisi «info», KPI neutri) è un grigio-ardesia
(#5B6B7F in chiaro, #9AA8B8 in scuro).

## 3. Tipografia
- Carattere: `--font-body` (Inter); cifre nelle tabelle e negli importi: `--font-mono`.
- Dimensioni: **solo la scala** `--font-size-xs` (12px) · `-sm` (14) · `-md` (16) · `-lg` (18) · `-xl` (20) · `-2xl` (24)
  · `-3xl` (32). Unica eccezione ammessa: le etichette minuscole in maiuscoletto (intestazioni di colonna, etichette
  dei filtri e dei KPI) a 11px. **(da fare)** oggi ci sono 15 dimensioni scritte a mano fuori scala.
- Spessore: **400** normale, **600** per titoli ed evidenze. Niente 500 né 700 **(da fare: 55 usi di 700)**.
- Maiuscole: **solo la prima lettera** in titoli, pulsanti, schede e voci di menu («Elenco transazioni», «Nuova
  transazione», «Conti e carte»); i nomi propri restano maiuscoli. Il maiuscoletto (intestazioni di colonna,
  etichette KPI) lo fa il CSS con `text-transform`, il testo nel template resta normale.

## 4. Spaziature **(da fare)**
Scala unica a passi di 4px, da introdurre come variabili e da usare per margini, padding e distanze:
`--space-1` 4px · `--space-2` 8px · `--space-3` 12px · `--space-4` 16px · `--space-5` 24px · `--space-6` 32px.
Distanza standard tra riquadri: 16px; padding dei riquadri: 16–20px; distanza tra controlli affiancati: 8px.

## 5. Forme, ombre, movimento
- Angoli: `--border-radius` (14px) riquadri · `--border-radius-sm` (8px) campi, pulsanti, pannelli interni ·
  `--border-radius-lg` (20px) finestre · `999px` pillole · `50%` cerchi. **Nessun altro valore** **(da fare: oggi 15)**.
  Un elemento con sfondo proprio sul bordo di un riquadro ne segue gli angoli (niente spigoli che sporgono).
- Ombre: `--shadow-card` riquadri · `--shadow-sm/md/lg` per menu, popup, finestre. Niente ombre colorate.
- Movimento: `--transition` (0,18s) per colori e hover; aperture e chiusure 0,2–0,25s con curva morbida
  (`--sidebar-ease`); niente oltre 0,3s salvo i caricamenti. **Sempre** `prefers-reduced-motion: reduce` che spegne
  le animazioni.

## 6. Impaginazione
### 6.1 Struttura della pagina
- **Menu laterale** a sinistra: icone + nomi o solo icone (pulsante a pannello in alto, scelta ricordata); su
  telefono è nascosto e si apre con ☰ dalla barra in alto.
- **Barra in alto** (60px): a sinistra ☰ (su telefono), ←, titolo della pagina e percorso (Home / …); **a destra
  niente, su ogni pagina** (UI-57). Le azioni della pagina stanno a destra della riga delle schede (`.page-actions`,
  blocco `topbar_actions`), sempre nello stesso ordine dato dal CSS: filtri → servizio ed export → link → Modifica →
  Gestisci → l'unico arancio (UI-59); se non ci stanno restano solo le icone.
- **Periodo**: un solo selettore in tutta l'app, il riquadro di `partials/period_box.html` (`period_box`,
  `choice_box`, `year_box`), nella **riga del periodo** subito sotto le schede (blocco `period_row`), solo dove il
  periodo cambia quello che si vede (UI-58). Accanto, le date per esteso e al più un gruppo di interruttori
  (`period_switches`, `.pill-switch`). Ordine di ogni pagina: barra → schede con azioni → periodo → numeri → contenuto (UI-60).
- **Schede** sotto la barra: sempre **sottolineate** (`partials/tabs.html`, `tab_bar`). Le pillole sono solo per
  filtri e interruttori. **Al massimo 7 schede** per pagina: le altre in una scheda «Altro» o in sottosezioni (UI-14)
  **(da fare: il Portafoglio ne ha 13)**.
- **Funzioni non pronte**: il badge «TBD» nel menu e nelle schede **resta visibile** a tutti (UI-13): dice che la
  sezione funziona ma è da rivedere; si toglie quando la sezione supera l'elenco «sezione finita» del piano (T07).

### 6.2 Larghezze a cui la pagina si ridispone **(da fare: oggi 15 diverse)**
Solo quattro: **576px** (telefono) · **768px** (tablet verticale) · **992px** (il menu laterale diventa a scomparsa)
· **1200px** (desktop largo).

### 6.3 Pulsanti fluttuanti
Il + (nuova transazione o file, tasto «n») in basso a sinistra, l'assistente AI e «torna su/giù» in basso a destra.
Il fondo di ogni pagina lascia lo spazio perché non coprano contenuto (ultima riga, colonna Importo): `main.page-content` ha in fondo l'altezza delle bolle (26 nov).

## 7. Componenti
### 7.1 Pulsanti
| Classe | Quando |
|---|---|
| `btn btn-primary` | l'azione principale della vista — **al massimo uno** (Nuovo conto, Salva, Applica…) |
| `btn btn-outline` | azione secondaria importante |
| `btn btn-ghost` | azioni di servizio (CSV, Controlla registro, Azzera…) |
| `btn btn-danger` / `btn-danger-ghost` | eliminare; sempre con domanda di conferma (`data-confirm` / `mfpConfirm`) |
| `btn-sm`, `btn-icon` | dimensione piccola; solo icona (con `title` e `aria-label`) |

Testo del pulsante: verbo + oggetto, prima lettera maiuscola («Aggiungi posizione»). I pulsanti disattivati si
evitano se si può spiegare cosa manca.

### 7.2 Riquadri e pannelli
- Riquadro: `.card` con `.card-header` (titolo + sottotitolo a sinistra, azioni piccole a destra) e `.card-body`.
- Titolo con trattino lungo solo per «Sezione — sottosezione» nelle impostazioni; altrove titoli semplici.
- Pannelli che si aprono e chiudono: dentro il riquadro a cui servono (non riquadri a sé sopra), stato ricordato
  nel browser (`store`, chiavi `mfp-…`).

### 7.3 Tabelle
- **Compatte di default** ovunque (UI-11). Importi a destra, in `--font-mono`, con segno e colore; date `gg/mm/aaaa`.
- Intestazioni in maiuscoletto 11px; clic per ordinare (freccia sulla colonna in uso); imbuto per filtrare una
  colonna; larghezze trascinabili dove serve.
- Testi lunghi: si tagliano con «…» **solo** se il testo completo resta leggibile al passaggio del mouse (`title`)
  o nella modifica; le categorie hanno una larghezza minima che lascia leggere la parola.
- Sopra le colonne, dentro il riquadro, la **barra della tabella** (modello Transazioni): ricerca compatta (30px,
  parte con Invio, senza pulsante «Cerca»), pillole «Viste» e «Modifica massiva · selezionate/trovate». Sotto, la
  **riga dei filtri**, sempre visibile (UI-17): il tipo come interruttore a pillole, le tendine principali da 28px
  con il nome nel valore vuoto («Tutte le categorie»), l'importo «€ da – a» scritto a mano e la pillola «Altro · N»
  per i filtri meno usati. Un filtro attivo ha il bordo arancio. Le date non sono filtri: le decide il Periodo.
  Il pannello della modifica massiva si apre sotto la barra con controlli da 28px, 4 per riga (2 su tablet, 1 su telefono).
- Le righe si aprono con un clic per la modifica rapida; le azioni di riga (matita, cestino) a destra.
- **Su telefono** (sotto 576px) solo le colonne essenziali (data, descrizione, importo; le altre si nascondono) e
  scorrimento orizzontale dentro il riquadro, mai la pagina tagliata a destra; righe a scheda solo nelle liste brevi
  (UI-16) **(da fare)**.

### 7.4 KPI
Macro `kpi()` di `partials/kpi.html`: etichetta in maiuscoletto, cifra grande, nota sotto, icona nel quadratino.
Il colore (`cls`) segue la tabella 2.2; **l'arancio non si usa per i KPI**: la classe `kpi-primary` non esiste più
(UI-79) e un KPI senza classe è neutro.

### 7.5 Badge, tag, pillole
- `badge-positive/negative/warning/neutral/muted/blue`: brevi stati e categorie.
- **Categorie** e tipi con badge neutro (o il colore del suo gruppo di spesa), **conteggi** in testo normale: niente
  arancio, che resta alle azioni (UI-15). La classe `badge-primary` non esiste più (UI-80); un acquisto di titoli
  usa `badge-blue`, il colore degli investimenti.
- Tag: `tag-chip` (link al filtro di quel tag).
- Pillole (999px): filtri e interruttori, mai navigazione.

### 7.6 Form
Etichetta sopra il campo; altezza 36px nei form, 28–30px nei pannelli compatti; segnaposto con un esempio reale;
errori sotto il campo, in rosso, con cosa fare. Le stesse parti comuni di `partials/fields.html`.

### 7.7 Spiegazioni (tooltip)
«Tooltip» = l'icona **«i»** con una schedina (macro `info()` di `partials/info.html`), nello stesso rigo del titolo,
mai a capo da sola. Testo: una frase, solo su ciò che non è ovvio; un elenco di tipi va un punto per riga. Il `title`
del browser è un'altra cosa: solo il suggerimento al passaggio del mouse su elementi cliccabili.

### 7.8 Stati vuoti, avvisi, conferme
- Pagina o tabella vuota: `empty_state()` di `partials/empty.html` con titolo, una riga e il pulsante per iniziare.
- Avvisi: `.alert-info/-warning/…` sopra il riquadro a cui si riferiscono; dopo un'azione annullabile la barra
  Annulla/Ripeti (Ctrl+Z / Ctrl+Y).
- Ogni eliminazione chiede conferma e dice quante cose elimina.

## 8. Numeri, valute, date
Sempre all'italiana con i filtri dell'app (`money`, `number`, `it_date`, `pct`…), mai formattati a mano:
`€ 1.234,56`, `−€ 27,09`, `+€ 2.600,00`, `4,01%`, `24/10/2026`. Uscite con il meno e in rosso, entrate con il più
e in verde, trasferimenti con ⇄ e colore neutro. Le valute diverse dall'euro mostrano sotto il controvalore «≈ €».

## 9. Grafici
- Chart.js per i grafici normali (`partials/charts.html`); D3 solo dove Chart.js non basta.
- Colori: prima quelli di significato (2.2), poi `--chart-1…8` per le serie senza significato proprio.
- Legenda cliccabile per nascondere serie; «Deseleziona tutto» quando le serie sono tante; le etichette della
  legenda non si troncano a metà parola.
- Assi e numeri nel formato italiano; niente decimali inutili sugli assi.
- Etichette dirette sulle linee al posto delle legende lunghe; **un solo numero in evidenza** per grafico (l'«oggi» o
  il totale); il confronto (mese scorso, anno scorso, budget) sempre **tratteggiato e grigio**, mai un secondo colore.
- Un clic su una barra, un mese o una categoria apre le transazioni filtrate.
- Al massimo una ciambella per pagina; niente torte. Eccezione (UI-69): in Panoramica «Uscite per categoria» ed
  «Entrate per categoria» stanno affiancate nella stessa riga, alte uguali, come piccoli multipli.
- **Grafico senza i dati che gli servono** (UI-19): si mostra lo stesso, con uno schizzo grigio al posto delle serie
  e l'icona «i» che dice cosa manca e quando si riempirà («Servono i prezzi giornalieri: arrivano con la Fase 2 del
  Portafoglio»). Niente dati inventati.
- **Blocco vero contro schizzo** (UI-71): un blocco il cui calcolo esiste è una card vera (`block_card()` della
  dashboard: titolo con la «i», una o due righe sotto, il pulsante verso la sua pagina); quando non si può disegnare
  dice il motivo vero con `empty_state()` e il pulsante per rimediare («Imposta il piano», «Apri il Portafoglio»),
  leggero (`btn-ghost`): con più blocchi vuoti la pagina avrebbe più pulsanti arancio pieni (UI-10).
  Lo schizzo grigio resta solo per i blocchi il cui dato manca davvero. Un blocco della dashboard compare solo a chi
  può usare la sua sezione (Portafoglio, Previsioni, Obiettivi, Debiti), e senza la sezione non si calcola.
- **Elenchi compatti nelle card** (P6, UI-75): `partials/compact_list.html` — `bar_row()` (nome e cifre, la barra
  con il suo stato e una tacca: il ritmo del budget nel colore del testo, «dove dovresti essere oggi» di un obiettivo grigia; una riga sotto) e `amount_list()` / `amount_item()` (cosa
  a sinistra, con una nota grigia o un badge, l'importo a destra). Gli stessi nei blocchi della dashboard e nelle
  loro pagine (budget, uscite grosse, obiettivi, debiti, rendite).
- **Certo contro stimato** (UI-76): nello stesso grafico ciò che è certo ha il colore pieno, la stima lo stesso colore
  più chiaro (alfa 0,4), detta «stima» nell'elenco e nel sottotitolo («certe … · stimate …»).
- **Un solo patrimonio netto** (P8, decisione A, 29 nov 2026): a ogni data il patrimonio è quello dello Stato
  patrimoniale (`wealth.balance_sheet`), con le **quote che i titoli avevano quel giorno**, i «Debiti vari» e i
  prestiti tra persone. Lo leggono la card «Patrimonio netto», «Andamento del patrimonio», Contabilità → Crescita, il
  bilancio dell'anno, la variazione del patrimonio e il punto «Oggi» della proiezione: alla stessa data lo stesso
  numero. **Alcune cifre storiche sono cambiate**: prima un bilancio passato contava le quote di oggi, così un titolo
  venduto spariva dai mesi passati e uno comprato dopo li gonfiava (sui dati demo i titoli a fine 2023 valgono circa
  6.000 € in meno, a fine 2025 circa 1.800 €: il PAC non era ancora tutto comprato). Va detto nelle note di rilascio.
- **Cascata di sole variazioni** (UI-77): barre fluttuanti da zero, ogni voce da dove finisce la precedente, la
  variazione per ultima, sempre da zero; l'inizio e la fine sono numeri nell'intestazione, non barre. Colori **per
  segno** (scelta B dell'utente): verde se aggiunge, rosso se toglie.
- **Proiezione** (UI-78): il passato pieno, il futuro tratteggiato `[6, 4]` dello stesso colore, l'incertezza una
  banda grigia (0,12) senza linee proprie; in euro di oggi, detto nel sottotitolo.

### 9.1 Dashboard (UI-18, rifatta da UI-84 e da UI-87)
Le schede in alto, nell'ordine scelto dall'utente (i nomi in inglese sono una sua scelta): Panoramica · Questo mese ·
Net worth · Portfolio · Trend · Outlook. Ognuna si legge in righe da 2/3 + 1/3, il grafico sull'asse del tempo a
sinistra e il blocco che lo completa a destra; un blocco da solo prende la riga.
0. **Panoramica** (UI-87), senza fasce né titolo — le 4 card di oggi (patrimonio netto con variazione del mese e
   linea minima; liquidità: i mesi coperti grandi e gli euro sotto; risparmio dell'anno fino a oggi; «Da sistemare»
   con icona, voce e numero a destra), «Entrate e uscite» del periodo in alto (l'anno in corso fino a oggi) con
   «Confronta», poi tre righe: flusso del denaro dell'anno | ritmo di spesa; andamento del patrimonio | flusso
   cumulato; investimenti in breve (2/3) | saldo dei prossimi 12 mesi. Sotto ogni blocco «Apri la scheda →».
1. **Questo mese · dicembre 2026** (sempre il mese di oggi) — ritmo di spesa | risparmio del mese; flusso del denaro
   (Sankey, UI-70) | dove va il denaro (mappa a riquadri); il mese contro la media | bridge del mese.
2. **Net worth** — andamento del patrimonio | composizione del patrimonio; salute finanziaria.
3. **Portfolio** (da oggi) — valore contro versato | investimenti in breve; calo dal massimo (sempre gli ultimi 36
   mesi).
4. **Trend** — flusso di cassa e risparmio; tasso di risparmio mese per mese | budget più vicini al limite; uscite per
   categoria nel tempo | ciambella delle uscite; entrate per categoria nel tempo | ciambella delle entrate.
5. **Outlook** (da oggi) — saldo dei prossimi 12 mesi (previsione onesta, UI-90) | obiettivi (UI-75); patrimonio tra
   10 anni (UI-78).

I grafici nuovi di UI-87 (flusso dell'anno, flusso cumulato, composizione del patrimonio, il mese contro la media)
hanno un tag «NEW» grigio nel titolo (`badge-neutral badge-new`).

**Il tempo (UI-83)**: il periodo in alto parte dall'anno in corso a ogni accesso; Panoramica, Net worth e Trend leggono
un mese, un trimestre o un semestre come il suo anno fino alla sua fine («Gen–Nov 2026»), «Entrate e uscite» il
periodo stesso; «Questo mese» è sempre il mese di oggi; Portfolio e Outlook partono da oggi. La riga del periodo c'è
solo in Panoramica, Net worth e Trend.

**Misure (UI-84)**: ogni blocco ha una sola larghezza, uguale in Panoramica e nella sua scheda (gli investimenti in
breve, 1/3 in Portfolio, sono 2/3 in Panoramica per scelta dell'utente). A tutta riga solo le righe di numeri e i
grafici larghi. Tra 769 e 1200 px un terzo rimasto solo riempie il buco (`grid-auto-flow: dense`).

Il redesign delle altre schermate sullo stesso modello è in bozza in
[REDESIGN_SCHERMATE.md](../piano/REDESIGN_SCHERMATE.md).

Le opzioni di ogni riquadro (confronto, serie, vista alternativa, export) stanno dietro il suo ⋯; «Gestisci» sceglie
riquadri, ordine e fasce aperte. «Ultime transazioni» non è più in dashboard (ripete il registro).

## 10. Testi
- Italiano; termini inglesi solo se non hanno un uso comune in italiano (ETF, IBAN, PAC, KPI). Niente «Defaults»,
  «Backtest» come etichetta senza spiegazione.
- Tutti i testi con `_()` (catalogo inglese in `app/translations/`).
- Messaggi di errore: cosa è successo e cosa fare, in una frase.

## 11. Accessibilità
Contrasto sufficiente in entrambi i temi; focus visibile su ogni controllo; pulsanti solo icona con `aria-label`;
pannelli con `aria-expanded`/`aria-controls`; niente informazioni affidate solo al colore (segno ±, icona o testo).

## 12. Regole per chi sviluppa
- **Niente `style="…"` nei template**: classi in `main.css` (le utilità di T48 in fondo al file). Ammessi solo gli stili calcolati dai dati (`{{ }}`: la larghezza di una barra, un colore dei dati). Al 28 nov: 39 fissi rimasti (erano 674) e 58 calcolati; `python scripts/design_audit.py` li conta.
- Colori, dimensioni, angoli e durate solo tramite le variabili; nessun codice colore a mano.
- CSS nuovo in una sezione con il suo titolo di commento in `main.css` (in inglese), vicino ai componenti simili.
- Prima di un elemento nuovo si cerca la macro esistente; se manca, la si crea in `partials/`.
- Modifiche solo visive: lint (`ruff check .`) e screenshot; i test si lanciano a fine sessione o su richiesta.

## 13. Checklist per una pagina nuova o rifatta
- [ ] Barra in alto: titolo + percorso a sinistra, azioni a destra con le classi dell'ordine; Periodo con il riquadro comune.
- [ ] Al massimo un pulsante arancio pieno.
- [ ] Colori di significato rispettati (verde, rosso, blu investimenti, viola debiti); arancio solo per azioni.
- [ ] Testi con `_()`, solo prima lettera maiuscola, niente inglese evitabile; «i» dove qualcosa non è chiaro.
- [ ] Nessuno `style="…"`, nessun colore o dimensione fuori variabili.
- [ ] Tabelle compatte, importi a destra con il formato italiano.
- [ ] Stato vuoto con `empty_state()`.
- [ ] Guardata in chiaro e in scuro, a 1440px, 992px e a larghezza di telefono; niente testi tagliati illeggibili,
      niente pulsanti fluttuanti sopra il contenuto.
- [ ] Animazioni spente con «riduci animazioni».

## 14. Decisioni aperte
Nessuna (le A1–A5 del 18 nov sono diventate UI-12…UI-16). Una domanda nuova si scrive qui con la sua proposta.

| # | Domanda | Proposta |
|---|---|---|

## 15. Registro delle decisioni
| ID | Data | Decisione |
|---|---|---|
| UI-01 | 30 set 2026 | Menu laterale: icone + nomi o solo icone, con il pulsante a pannello in alto nel menu; animazione fluida (le icone non si spostano), niente logo né nome dell'app nel menu |
| UI-02 | 1 nov 2026 | «Tooltip» = icona «i» con schedina; testi brevi, solo su ciò che non è chiaro |
| UI-03 | 2 nov 2026 | Colori: contanti verde, debiti viola (riservato), investimenti blu |
| UI-04 | 2 nov 2026 | Transazioni: ricerca, filtri e modifica massiva dentro il riquadro della tabella, con pannelli compatti (proposta B); importo «Da»/«A» scritto a mano |
| UI-05 | 15 nov 2026 | Un solo selettore del periodo (`period_box`), condiviso tra le pagine di analisi |
| UI-06 | 16 nov 2026 | Barra in alto ancorata a destra con ordine fisso; schede sempre sottolineate, pillole solo per filtri e interruttori |
| UI-07 | 18 nov 2026 | Maiuscole: solo la prima lettera in titoli, pulsanti, schede e menu |
| UI-08 | 18 nov 2026 | Il blu è degli investimenti: trasferimenti e informazioni passano a un colore neutro non blu |
| UI-09 | 18 nov 2026 | Due spessori del testo: 400 e 600 |
| UI-10 | 18 nov 2026 | Al massimo un pulsante arancio pieno per vista |
| UI-11 | 18 nov 2026 | Tabelle compatte di default |
| UI-12 | 18 nov 2026 | Il codice vecchio si allinea con card di pulizia nel piano (T42–T48, giro D), in ordine di impatto |
| UI-13 | 18 nov 2026 | Il badge «TBD» resta visibile a tutti finché la sezione non supera l'elenco «sezione finita» |
| UI-14 | 18 nov 2026 | Al massimo 7 schede per pagina, il resto in «Altro» o in sottosezioni |
| UI-15 | 18 nov 2026 | Categorie con badge neutro (o colore del gruppo di spesa), conteggi in testo normale: niente arancio |
| UI-16 | 18 nov 2026 | Tabelle su telefono: colonne essenziali e scorrimento dentro il riquadro; righe a scheda solo nelle liste brevi |
| UI-17 | 18 nov 2026 | Filtri di Transazioni (aggiorna UI-04): una riga compatta sempre visibile — tipo a pillole, Categoria, Conto, Tag, importo «da – a», «Altro» (Verso il conto, Persona, Gruppo, Solo ricorrenti); niente Dal/Al/Mese dove c'è il Periodo; niente pulsante «Cerca»; «Classifica con AI» e «Da confermare» come pulsanti leggeri |
| UI-18 | 18 nov 2026 | Dashboard in fasce: Come sto · Questo mese · Nel tempo (chiusa) · Futuro; grafici nuovi: ritmo di spesa, ponte del mese, prossimi 30 giorni, valore contro versato, budget al limite, treemap; via «Ultime transazioni»; opzioni dietro il ⋯ |
| UI-19 | 18 nov 2026 | Un grafico senza dati si mostra con uno schizzo grigio e la «i» che dice cosa manca e quando arriverà |
| UI-20 | 21 nov 2026 | Dashboard: via le vecchie schede numeriche in alto; «Come sto» sono 4 numeri (patrimonio netto con linea e variazione del mese, risparmio del mese contro la media, mesi coperti dalla liquidità, da sistemare); il loro contenuto va nelle schede Panoramica · Questo mese · Patrimonio · Investimenti, ognuna con la sua «Modifica»; la mappa a riquadri dice dove va il denaro, il Sankey è il riquadro dei flussi |
| UI-21 | 21 nov 2026 | Conti e Carte, Obiettivi, Budget, Promemoria (con Eventi come scheda), Previsioni e Debiti passano allo stile a schede, non a riquadri impilati: proposta in REDESIGN_SCHERMATE.md |
| UI-22 | 21 nov 2026 | Bridge del mese (non «Ponte»): mostra il mese del periodo in alto (il mese in corso se c'è, se no l'ultimo) e lo scrive; conta solo entrate e spese vere (giroconti, prelievi e riconciliazioni no); in fondo «Risparmi» in verde, oppure, se si è speso più delle entrate, «Presi dai risparmi» in grigio sopra le entrate, così la cascata scende sempre a zero |
| UI-23 | 21 nov 2026 | «Collegamenti bancari» (PSD2, F107) è la quinta scheda di Conti e Carte: un riquadro per banca collegata (stato del consenso a badge, azioni Aggiorna ora · Rinnova consenso · Scollega a destra, tabella compatta dei conti con il conto dell'app da scegliere e «Controlla N»), poi «Collega una banca» (l'unico pulsante pieno, «Vai alla banca») e le credenziali dell'applicazione; i movimenti in attesa si rivedono nell'anteprima dell'import, non in una pagina nuova |
| UI-24 | 22 nov 2026 | Il collegamento bancario (PSD2) **parte dal conto**: Conti e Carte → modifica conto → riquadro «Collegamento bancario (PSD2)» con banca a tendina e «Collega a Enable Banking» (pulsante con bordo: il pieno resta «Salva Modifiche»); al ritorno si torna sul conto. «Collegamenti bancari» e «Gestione PSD2» solo gestiscono (stato, rinnovo, scollega, registro) e non avviano collegamenti, così non si collega mai un conto non ancora creato. Con più conti autorizzati, una pagina chiede quale è il conto; gli altri restano «Già autorizzato dalla banca», usabili da un altro conto senza nuovo consenso |
| UI-25 | 22 nov 2026 | Dashboard: le fasce **«Nel tempo» e «Futuro» partono aperte** (cambia UI-18: chiuse non le apriva nessuno; il browser ricorda solo una chiusura fatta dopo). **Panoramica**: «Entrate e uscite» del periodo della barra subito sotto «Come sto», e «Flusso di cassa e risparmio» di nuovo visibile (mostrati una volta anche a chi li aveva nascosti). **Questo mese**: la card «Entrate e uscite» è **del mese in corso** (contro il mese scorso e la media dei 12 mesi prima), non più dell'anno. Entrate e Uscite (Transazioni): via la card «Entrate − Uscite = Netto del periodo» |
| UI-26 | 22 nov 2026 | **Categorie per verso**: nel modulo della transazione l'elenco mostra solo le categorie d'uscita per un'uscita e solo quelle d'entrata per un'entrata (più quelle «per entrambe»; un trasferimento le vede tutte; quella già scelta resta anche se dell'altro verso). Nell'elenco (anche nelle parti di «Suddividi») si può **scrivere una categoria nuova**: compare «＋ Crea «…»» e, al salvataggio, la categoria nasce per il verso del movimento |
| UI-27 | 22 nov 2026 | **Il «+» tondo nel Portafoglio** aggiunge posizioni, non transazioni: la stessa finestrella di scelta («Posizione singola» o «Più posizioni da un file», cioè l'estratto del broker o il modello Excel) e lo stesso pop-up con la pagina ferma dietro, con «Indietro» e «Chiudi»; al salvataggio il pop-up si chiude e la pagina si ricarica. Nel pop-up dell'import non c'è la copia di sicurezza della sezione. **Panoramica**: accanto a Entrate, Uscite e Tasso di risparmio del periodo, la card **«Portafoglio e debiti»** (il valore totale del Portafoglio e i debiti, alla fine del periodo) |
| UI-28 | 22 nov 2026 | **Niente matrioska nei pop-up**: se dentro un pop-up finisce una pagina intera dell'app (dopo un salvataggio che porta a una lista o a un dettaglio, o dopo un link), il pop-up si chiude da solo: dopo un salvataggio la pagina sotto si ricarica e mostra il messaggio in basso, dopo un link la pagina sotto va lì. **«Flusso del denaro» (Sankey) in «Questo mese»**: del mese in corso qualunque sia il periodo della barra, largo 2 e alto 2, visibile di base (mostrato una volta anche a chi l'aveva nascosto, interruttore in Impostazioni compreso) |
| UI-29 | 22 nov 2026 | **Import di un file di posizioni** (Fineco «Portafoglio di sintesi»): l'anteprima mostra la data (il giorno in cui la posizione viene registrata, come una riconciliazione), **# quote** e **PMC €** (prezzo medio di carico); niente colonna «Operazione» (non è un acquisto, la posizione c'è già) né «Commissione» (il file non la dice) |
| UI-30 | 22 nov 2026 | **Conti e Carte senza «Panoramica»** (i saldi per tipo di conto non servivano): la pagina si apre su **Conti**; le schede sono Conti, Carte, Riconciliazioni, Collegamenti bancari |
| UI-31 | 22 nov 2026 | **Portafoglio con meno schede**: «Panoramica e posizioni» (Riepilogo · Posizioni), «Portafogli e rendimenti» (Portafogli e conti titoli · Rendimenti), «Ordini» (Eseguiti · Teorici): una scheda per coppia, con un interruttore sotto la riga delle schede. **«Importa dal broker» non è più una scheda**: le posizioni si aggiungono con il «+» (una, o più da un file) |
| UI-32 | 22 nov 2026 | **La chat «Chiedi ai tuoi dati» lavora in sottofondo**: la domanda continua anche chiudendo il pannello o cambiando pagina; il pannello aperto resta aperto da una pagina all'altra; mentre l'AI pensa, il pulsante pulsa e accanto c'è «L'AI sta pensando…» (clic: apre il pannello); quando la risposta è pronta e il pannello è chiuso arriva l'avviso «La risposta dell'AI è pronta. Apri» |
| UI-33 | 22 nov 2026 | **Sankey disegnato sulla misura del blocco** (static/js/sankey.js): il server manda solo i numeri, la pagina disegna sulla larghezza e sull'altezza vere e ridisegna quando il blocco cambia misura (Modifica, finestra, menu). Scritte sempre della grandezza della pagina. **2 colonne**: fino a 7 categorie per lato con nome e importo; **3 colonne**: fino a 10, con la percentuale; **blocco basso**: quante ne stanno, il resto in «Altre»; **1 colonna o telefono**: il flusso va dall'alto in basso (entrate sopra, uscite sotto) con l'elenco di nomi e importi sotto |
| UI-34 | 22 nov 2026 | **Menu laterale sintetico**: sotto l'archivio la **ricerca delle pagine** («Cerca…», Ctrl+K), in una **finestra al centro con la pagina dietro oscurata e ferma** (Esc o clic fuori la chiude): tutte le pagine per macro sezione (riga non cliccabile), sezione e, rientrate, le sue schede; si cercano anche le schede (la sezione resta come contesto). Poi **Dashboard, Transazioni, Portfolio (ex Portafoglio; per un momento «Holdings»), Obiettivi**; tutto il resto nella tendina **«Da smistare»**, chiusa all'inizio (ricorda se la apri; aperta quando ci sei dentro). L'elenco delle pagine è in services/page_index.py |
| UI-35 | 22 nov 2026 | **Transazioni → «Investimenti»**: gli acquisti e le vendite di titoli (e le loro commissioni) hanno una scheda loro, con quote, prezzo, importo e commissione (lo stesso registro di Portfolio → Ordini), e non stanno più nell'elenco delle transazioni; i dividendi restano tra le entrate. **«Sposta negli investimenti»** (azioni sulla selezione dell'elenco): per ogni movimento il titolo (del portafoglio o nuovo, per nome, ISIN o ticker), le quote o il prezzo, la commissione (compresa nell'importo del movimento) |
| UI-36 | 23 nov 2026 | **Investimenti: nell'elenco e contati come investimenti** (cambia UI-35): le operazioni su titoli e le loro commissioni restano anche nell'elenco di Transazioni, con una valigetta viola prima della descrizione, e sono anche nella scheda Investimenti. Non contano come spese: nel **Sankey** a destra c'è «Investimenti» (acquisti − vendite + commissioni), tolto da quello che altrimenti sarebbe «Risparmio»; nel grafo **Flussi** vanno al nodo viola «Investimenti» (le vendite ne tornano); nei totali le commissioni delle operazioni non sono uscite. Screenshot in docs/screenshots/investimenti/ |
| UI-37 | 23 nov 2026 | **Tutorial di primo avvio** (F109): pagine a tutta larghezza senza menu, una card centrata (760px), barra arancio «Passo n di m» (benvenuto e scelta non contano), titolo grande; un solo pulsante pieno «Avanti», «Salta questo passo» e «Indietro» leggeri, «Configura più tardi» in alto a destra (non nell'ultimo passo). Le scelte grandi sono card cliccabili (bordo arancio al passaggio); le opzioni a radio e le aree sono riquadri che si colorano quando scelti; i conti si aggiungono da bottoni-tipo tratteggiati, una riga per conto con la sua icona |
| UI-38 | 23 nov 2026 | **«Primi passi»**: più che un tutorial, una sezione per avviare l'app. Una card con la barra «n di m» e l'elenco delle cose da preparare: cerchio verde con ✓ quando fatta («Rivedi», grigio), icona della voce quando da fare («Inizia», arancio); sotto ogni voce il dettaglio (es. «4 conti», «1126 movimenti»). Nel menu la voce «Primi passi» con il conteggio sta sotto le principali e sparisce quando è tutto fatto |
| UI-39 | 23 nov 2026 | **Portafoglio → Prezzi → «Storico dei tuoi titoli»** (F110): una riga per titolo con «serve dal», una barra verde di copertura (% dei giorni di borsa con chiusura, dal… al…), i buchi (badge giallo, ✓ se nessuno), la fonte (Yahoo, Stooq, file) e «non letto» rosso con l'errore al passaggio; pulsante leggero «Riempi i buchi ora» |
| UI-40 | 23 nov 2026 | **Sezione «Dati»** nel menu (sotto Primi passi, aperta): **Cambi** con il numero di valute da sistemare (badge giallo) e **Prezzi storici**. In Cambi un pallino per valuta (verde a posto, giallo da guardare, rosso cambi mancanti) e la colonna «Cosa manca» in parole. **Pillola dell'aggiornamento dati** gemella di quella AI (stessa forma, icona nuvola): «Aggiornamento dati: n di m · titolo», poi «cambi BCE», alla fine «Dati aggiornati: … chiusure, … buchi» con «Vedi»; la X la nasconde per quel giro senza fermarlo; con entrambe aperte sta sopra quella AI |
| UI-41 | 23 nov 2026 | **«Incolla il link»** in Dati → Prezzi storici, sotto la copertura: una riga con il titolo (tendina), il link (campo largo) e «Leggi lo storico» (spento con i prezzi da internet spenti); sotto, i link salvati con la X per toglierli. Gli errori dicono cosa fare (per Investing: scarica il CSV; senza ISIN: apri la pagina del titolo). Nella colonna Fonte i nomi come li scrive il sito: «justETF», «CSV» |
| UI-42 | 23 nov 2026 | **«Database dei prezzi»** in Dati → Prezzi storici, ultima scheda: sottotitolo «condiviso da tutti gli archivi», tre numeri (titoli, chiusure, dal… al…) e dove si trova il file in piccolo; a destra «Esporta il database» (contorno), sotto una riga con il file .zip e «Importa» con la frase che rassicura: si aggiunge solo, niente di quello che c'è viene cambiato; se l'app ha il database di partenza (F114), sopra c'è «Importa il database di partenza» con una riga che dice cosa contiene |
| UI-43 | 24 nov 2026 | **«Cambi nel database dei prezzi»** in Dati → Cambi, sotto «Le valute che usi»: tabella valuta (codice e nome), dal… al…, giorni, fonte (BCE o CSV); sotto, due modi per aggiungere in una riga: «Aggiungi una valuta dalla BCE» (tendina con le sole valute che mancano, spenta con i prezzi da internet spenti) e «Oppure da un file CSV» (codice di tre lettere, file, «Carica») |
| UI-44 | 25 nov 2026 | **Opzioni**: nel modulo del titolo il riquadro «Caratteristiche dell'opzione» (tipo, strike, scadenza; sottostante, stile, regolamento) si vede solo per «Derivato» o se già compilato, e scegliendo call/put il moltiplicatore 1 diventa 100; nella pagina del titolo la scheda «Opzione · AAPL call 200 · 18/12/2026» con giorni alla scadenza, badge giallo «venduta» e premio incassato; dalla scadenza un avviso giallo e il modulo per chiuderla (tre scelte con quella suggerita già segnata, prezzo del sottostante precompilato, «Chiudi l'opzione»); nel riquadro dell'opzione «Scegli dalla catena (USA)» (contorno, piccolo) con la tendina delle scadenze e una tabella call | strike | put (intestazione ferma in alto con il prezzo del sottostante, strike più vicino in grassetto e al centro; ogni cella un pulsante «ultimo denaro–lettera») |
| UI-45 | 25 nov 2026 | **Flusso del denaro (Sankey)**: di base il mese in corso fino a oggi; se nel selettore del periodo è scelto un singolo mese, il blocco mostra quel mese (titolo, cifre e link alle transazioni); con un anno, semestre o trimestre resta il mese in corso. Tooltip: «Riferito al mese in corso, aggiornato a oggi. Se nel periodo in alto è selezionato un singolo mese, il grafico mostra quel mese.» |
| UI-46 | 25 nov 2026 | **Primi passi → Lingua e valuta**: «Formato numeri» e «Formato data» sono due tendine affiancate (grid-2) invece della lista unica di cinque combinazioni; offrono solo i formati che l'app sa mostrare, gli stessi di Impostazioni → Visualizzazione, ciascuno con un esempio (`1.234,56`; `31/12/2026 (DD/MM/YYYY)`) |
| UI-47 | 25 nov 2026 | **«Primi passi» come pillola**: non più voce del menu a sinistra ma una pillola piccola in alto al centro, sotto la barra in alto e nel flusso della pagina (non copre nulla; 26 nov, prima era sopra il «+» in basso a sinistra) (stesso aspetto della pillola della classificazione AI: bordo, ombra, barra sottile), con bandierina, «Primi passi» e «4/6»; il clic apre la lista in una finestra sopra la pagina (sfondo oscurato e fermo, come «Nuova transazione»), con «Salta» per voce senza uscire e «Salta i primi passi» in fondo. Sparisce quando è tutto fatto o nascosto; la pagina /benvenuto/primi-passi resta (Impostazioni, Ctrl+K) |
| UI-48 | 26 nov 2026 | **Conti e Carte dentro Transazioni**: è la seconda scheda di Transazioni (dopo «Transazioni», prima di «Entrate»), non più voce del menu a sinistra; sulle sue pagine il menu illumina Transazioni. La pagina resta com'era: riquadro «Conti in breve» e le sue sottoschede (Conti, Carte, Riconciliazioni, Collegamenti bancari) sotto le schede di Transazioni; briciole «Transazioni › Conti e Carte». Resta trovabile con Ctrl+K |
| UI-49 | 26 nov 2026 | (superata da UI-69, 29 nov) **Dashboard più leggibile**: le schede in alto diventano Panoramica · Questo mese · **Nel tempo** · **Futuro** · Patrimonio · Investimenti. La Panoramica tiene «Come sto» (card ed «Entrate e uscite del periodo») e un grafico per sezione: Flusso del denaro (Questo mese), Flusso di cassa e risparmio (Nel tempo), Saldo dei prossimi 12 mesi (Futuro); accanto al titolo di ogni sezione «Tutti i grafici →» apre la sua scheda. Gli altri blocchi restano in «Modifica» come nascosti (si rimettono in vista quando si vuole); una disposizione salvata prima li nasconde una volta sola |
| UI-50 | 26 nov 2026 | **Grafici di «Nel tempo» con le stesse opzioni**: anche «Tasso di risparmio mese per mese» ha «Vedi tutto →» (Report → Riepilogo, con il tasso mese per mese) e il pulsante «Deseleziona tutto / Seleziona tutto» a destra dei pulsanti degli anni, con lo stile della legenda degli altri grafici. Gli anni restano scelti con i pulsanti: per gli altri grafici gli anni li dà il selettore del periodo in alto |

| UI-51 | 26 nov 2026 | **Una sola riga dei numeri**: in cima a ogni pagina la riga compatta `stat_row` (3–5 numeri); le schede numeriche grandi (`kpi()`) restano solo nei 4 numeri di «Come sto» della dashboard |
| UI-52 | 26 nov 2026 | **Un solo selettore del periodo** (aggiorna UI-05): il riquadro di `partials/period_box.html` nella barra in alto, con solo i controlli che servono (solo anno per Fisco e Lavoretti, solo mese per Budget); niente frecce, preset o selettori dentro la pagina |
| UI-53 | 26 nov 2026 | **Un solo stile di schede** (aggiorna UI-06, UI-14): `tab_bar`, nel contenitore `page-tabs`; due livelli ammessi (es. Transazioni → Conti) con lo stesso stile, al massimo 7 schede per riga; niente `statement-tabs` né schede fatte a mano |
| UI-54 | 26 nov 2026 | **TBD come contatore** (aggiorna UI-13): il badge «TBD» di una sezione si toglie quando le sue pagine passano la checklist «pagina allineata» di [REDESIGN_SCHERMATE.md](../piano/REDESIGN_SCHERMATE.md) (giri 0–5 del 26 nov) |
| UI-55 | 26 nov 2026 | **«Primi passi» flottante** (aggiorna UI-47): la pillola galleggia in basso al centro della pagina, come le altre bolle (il + a sinistra, l'assistente a destra); non ha più uno spazio suo sotto la barra in alto |
| UI-56 | 28 nov 2026 | **Niente preset nella dashboard** (toglie F36): via i tre tasti «Preset 1–3», «Salva preset» e il doppio clic per rinominare. Nella barra restano il periodo condiviso, «Confronta», «Modifica» e «Gestisci»; la disposizione dei blocchi resta una sola, quella di «Modifica». Restano i preset dell'import (F61, F76) e gli scenari delle Previsioni |
| UI-57 | 28 nov 2026 | **Barra in alto vuota** (aggiorna UI-06): su ogni pagina solo ☰ (sotto 992 px), ← con il posto sempre tenuto, titolo e percorso; a destra niente, a ogni larghezza. Via periodo, azioni, l'hamburger «Periodo e modifica» e la data vuota |
| UI-58 | 28 nov 2026 | **Riga del periodo** (aggiorna UI-05 e UI-52): un solo posto, subito sotto le schede (in cima alla pagina se non ce ne sono), solo nelle schede dove il periodo cambia qualcosa sotto, riga dei numeri compresa (regola unica, scelta dell'utente). Dentro: il riquadro di `partials/period_box.html`, le date per esteso, al più un gruppo di interruttori. Cambiarlo resta sulla stessa scheda; scorre con la pagina. Proposta completa: [PERIODO_NELLA_PAGINA.md](../piano/PERIODO_NELLA_PAGINA.md) |
| UI-59 | 28 nov 2026 | **Azioni della pagina** (aggiorna UI-06): a destra dell'ultima riga di schede, ordine fisso su `.page-actions` (filtri → servizio ed export → link → Modifica → Gestisci → l'unico arancio); senza schede da sole a destra; se non ci stanno solo icone, mai l'arancio; sotto 576 px su una riga loro |
| UI-60 | 28 nov 2026 | **Ordine di ogni pagina** (aggiorna UI-21 e UI-51): barra in alto → schede con le azioni → riga del periodo → avvisi della pagina → riga dei numeri → contenuto. La riga dei numeri non sta mai sopra le schede |
| UI-61 | 28 nov 2026 | **Niente sopra le schede si muove**: tutti i messaggi dopo un'azione in basso come i toast (scelta dell'utente); l'avviso «Periodo: …» diventa lo stato «cambiato» della riga del periodo |
| UI-62 | 28 nov 2026 | **Intervalli di un riquadro nel riquadro** (precisa UI-50 e UI-52): 1M…Max e Contributo in Rendimenti, frecce del Calendario, anni del Tasso di risparmio, mesi del saldo di un conto, Dal–Al di Ordini |
| UI-63 | 28 nov 2026 | **Dashboard** (aggiorna UI-56): riga del periodo in Panoramica, Questo mese, Nel tempo e Patrimonio, non in Futuro e Investimenti; «Confronta» solo in Panoramica; cambiare il periodo resta sulla vista |
| UI-64 | 28 nov 2026 | **Un solo interruttore a pillola** `.pill-switch` (ex `.preset-btn`) per Confronta, Confronta con l'anno prima, scenari e intervalli dei riquadri; acceso in **arancio chiaro** (`--clr-primary-light`, testo arancio: scelta dell'utente), mai `btn-primary` per uno stato |
| UI-65 | 28 nov 2026 | **Piccoli tagli**: via il link «Pensione e FIRE» da Previsioni; le azioni del calendario in un menu «Calendario ▾»; il «Gestisci» di Transazioni diventa «Righe e colonne» nel riquadro dell'elenco; Transazioni › Investimenti segue il periodo condiviso, Portafoglio › Ordini tiene Dal–Al nel riquadro |
| UI-66 | 28 nov 2026 | **Menu laterale ridotto come quello largo**: una sezione chiusa non si vede a sole icone (niente linea né freccetta: il menu resta snello; si riapre dal menu largo); la lente della ricerca sta nel suo riquadro |
| UI-67 | 28 nov 2026 | **Il chip del periodo** (scelta dell'utente, realizzato il 28 nov 2026 in `partials/period_box.html`, `shared_period.nav`, `initPeriodPicker`; aggiorna UI-58): al posto delle tre tendine una capsula «‹ ▦ 2026 ▾ ›» — le frecce spostano il periodo di una sua unità con un clic, il centro apre un pannello con 5 scelte rapide del calendario (non preset), l'anno con le frecce, i mesi in righe di trimestre, i semestri, «Più anni». Nomi brevi di oggi («4Q26», «2H26»). Gli orizzonti da oggi (Promemoria, Ricorrenti, Previsioni, Crescita) usano una scala a segmenti, 1 clic. «in corso» è un'etichetta grigia; ∞ grigio dopo le date. Dettagli in [PERIODO_NELLA_PAGINA.md](../piano/PERIODO_NELLA_PAGINA.md) |
| UI-68 | 29 nov 2026 | **Il chip del periodo, le parti rimandate** (completa UI-67): sul telefono (≤ 576 px) il pannello è un **foglio dal basso** a tutta larghezza (al massimo l'85 % dell'altezza, scorre dentro, angoli in alto da 20 px, maniglia, titolo «Scegli il periodo» con ✕), sopra la pagina scurita dal nuovo velo `--clr-scrim` (chiaro e scuro), che non scorre; si chiude con ✕, toccando il velo o con Esc, il fuoco resta dentro e torna al chip; voci alte almeno 44 px; niente animazione con «riduci movimento». Budget: «· giorno 28 di 30» dopo i giorni del mese in corso. Tastiera: un solo punto di Tab nella griglia (frecce, Home/Fine, PagSu/PagGiù per l'anno, Invio e Spazio scelgono), PagSu/PagGiù sul chip per la stessa parte un anno prima o dopo, il tasto «p» fuori dai campi apre il pannello della riga del periodo (scritto «(P)» nel title). Stato patrimoniale: «Oggi · Fine mese scorso · Fine anno scorso» in cima, poi i mesi sotto il titolo «Fine mese». «Più anni»: due anni fra ‹ › («‹ 2024 › – ‹ 2026 ›») invece dei campi numerici. ‹ › caricate in anticipo al passaggio del mouse o col fuoco; una pagina caricata in anticipo non cambia il periodo condiviso finché non si apre davvero |
| UI-69 | 29 nov 2026 | **La Panoramica mostra tutti i grafici** (chiude UI-49; aggiorna UI-25 e §9.1): si legge come un racconto — come sto → dove vanno i soldi questo mese → come va nel tempo → cosa arriva — con l'ordine e le misure di §9.1; «Salute finanziaria» passa in «Nel tempo» (misura gli ultimi 12 mesi). Accanto al titolo di una fascia «Apri la scheda →»: le schede restano viste mirate con la loro Modifica. Gli schizzi grigi (UI-19) restano visibili nelle loro righe in fondo alle fasce. Due ciambelle affiancate come eccezione scritta a §9. **Chi aveva già una disposizione** la ritrova una volta sola sul nuovo predefinito (`reveal()`, passo «all-charts-ui68»): la vecchia è tenuta in `dashboard.layout.before_ui68` e un messaggio in basso (UI-61) offre «Ripristina la disposizione di prima»; restano com'erano le card in alto, le disposizioni delle schede e gli interruttori spenti in Impostazioni → Dashboard (si riaccende solo quello del Sankey, come già prima) |
| UI-70 | 29 nov 2026 | **Sankey per significato** (aggiorna UI-33 e UI-45): colori dal tipo di ogni nodo — entrate nella palette delle entrate (`--inc-N`, come le ciambelle), uscite in quella delle uscite (`--exp-N`), investimenti e vendite di titoli blu, risparmio verde, tronco centrale ardesia (`--sankey-trunk`), «Altre» grigio, «Dai risparmi» grigio a righe; niente arancio delle azioni né viola. Bande sfumate (piene vicino alla categoria), evidenza di un percorso al passaggio del mouse, dal focus della tastiera (Esc la toglie) e al primo tocco (il secondo apre); tooltip come una card con l'importo, la quota e cosa fa il clic. Ordine: le categorie dalla più grande, poi «Altre (n)» (sotto il 2,5 % del totale, con l'elenco nel tooltip e il clic sul report del mese), poi uno stacco e Investimenti e Risparmio (in grassetto verde: l'unico numero in evidenza). A tutta larghezza etichette su una riga con gli importi in colonna al bordo («€ 820 · 25 %», euro senza decimali, nel formato della valuta scelta), le didascalie «ENTRATE» / «USCITE E RISPARMIO» e un alone dietro le scritte; a due terzi nome e importo su due righe. **Altezza automatica** (scelta dell'utente): `clamp(56 + righe × 24, 320, 420)` px, cresce con le categorie; un'altezza scelta in Modifica vale come prima. Nell'intestazione la riga dei totali del mese (Entrate · Uscite · Investiti · Risparmio con la quota, ▲▼ grigi contro il mese prima); la frase lunga nella «i». Mese vuoto: schizzo grigio (UI-19). Telefono: dall'alto in basso, alto 240–340 px, con l'elenco «Entrate» / «Uscite e risparmio» sotto; su un blocco largo lo stesso elenco resta per i lettori di schermo |
| UI-71 | 29 nov 2026 | **Blocco vero contro schizzo** (round 1 di [GRAFICI_IN_ARRIVO](../piano/GRAFICI_IN_ARRIVO.md), aggiorna UI-19): un blocco della dashboard il cui calcolo esiste è una card vera — `block_card()`: titolo con la «i», una o due righe sotto, il pulsante verso la pagina gemella — e quando non si può disegnare mostra `empty_state()` con il motivo vero e il pulsante per rimediare, non lo schizzo «In arrivo». Lo schizzo grigio resta per i blocchi il cui dato manca davvero (oggi: variazione del patrimonio, patrimonio tra 10 anni, obiettivi, debiti, rendite; il Sankey di un mese vuoto). **Permessi per blocco** (`dashboard_prefs.BLOCK_SECTION`): investimenti, valore e versato, calo dal massimo e rendite → Portafoglio; pensione → Previsioni; obiettivi → Obiettivi; debiti → Debiti. Chi non può usare la sezione (spenta in Moduli o bloccata dall'amministratore) non vede il blocco, e il blocco non si calcola |
| UI-72 | 29 nov 2026 | **Ventaglio della Pensione** (G59-G60), uguale in Previsioni → Pensione e nel blocco «Pensione e indipendenza finanziaria» (macro `fan_chart` di `partials/retirement_fan.html`): bande blu dal 10 % peggiore al 10 % migliore (0,10) e dal 25 al 75 % (0,18), mediana blu piena con un punto all'età della pensione, «Quanto serve» grigio tratteggiato (assente quando la pensione copre le spese); niente legenda, tooltip «A 67 anni» con mediana, 10 % peggiore e quanto serve. Nel blocco il numero in evidenza è la **probabilità di successo** (verde da 85 %, ambra da 60 %, rossa sotto), poi l'età dell'indipendenza e la mediana alla pensione in euro interi. Usa **solo il piano salvato** e il suo patrimonio, con la data del salvataggio nella «i»; senza piano salvato «Imposta il piano» (le cifre proposte hanno l'età 40 inventata, UI-19). Stesso seme della pagina: stessi numeri. Non segue il periodo |
| UI-73 | 29 nov 2026 | **Calo dal massimo per segno** (scelta B dell'utente: verde se sale, rosso se scende): area **rossa** tenue (0,12) sotto lo zero con il bordo rosso, linea dello zero grigia, un punto sul mese peggiore; nell'intestazione «Oggi −3,2 % · sotto il massimo da 4 mesi (dal 07/26)» in rosso o «al massimo storico» in verde, sotto il calo peggiore e se è stato recuperato. Mensile (TWR dei titoli, come Rendimenti: stessi numeri). Il massimo si cerca **sempre dall'inizio della storia**; si mostrano i mesi del periodo condiviso (almeno i 6 fino alla sua fine, un mese da solo non fa una linea) nelle viste con il periodo, gli ultimi 36 mesi nella vista Investimenti. Senza titoli, con meno di due mesi o con un periodo prima della storia o ancora da venire: stato vuoto con il motivo |
| UI-74 | 29 nov 2026 | **Debito residuo dal saldo vero** (round 2 di [GRAFICI_IN_ARRIVO](../piano/GRAFICI_IN_ARRIVO.md), G35): `wealth.payoff()` porta i debiti da quanto si deve oggi (il saldo inserito, il conto del prestito F34, altrimenti il piano) a zero, con la rata e il tasso fisso del piano, dalla prima rata ancora da pagare; lo stesso grafico in Debiti → Panoramica (al posto delle linee per debito a inizio d'anno) e nel blocco «Debiti: quando finisco». **Area viola** (0,15, l'unico uso del viola), a gradini, senza punti; il **contratto grigio tratteggiato** solo quando si allontana di più dell'1 % del debito di oggi; asse mese per mese «mm/aa», niente legenda. Nell'intestazione «Finisci a 05/2047», sotto «Ancora … · interessi da pagare …»; sotto il grafico i primi 3 debiti con la loro fine, i badge «mai» (la rata non copre gli interessi) e «senza piano» (fuori dalla curva), la riga degli altri debiti senza piano (Debiti vari, prestiti tra persone). «Ultima rata» di Debiti è la stessa fine. Senza debiti: «Nessun debito in corso: una buona notizia.» Non segue il periodo |
| UI-75 | 29 nov 2026 | **Obiettivi: quando ci arrivo** (round 2, P6): un **elenco**, non una linea del tempo, uguale nel blocco della dashboard e in cima alla scheda Obiettivi (`partials/goals_eta.html`, sopra `planning.goals_eta()`, che legge senza scrivere). Una riga per obiettivo: nome (lo scudo verde per il fondo d'emergenza) e «arrivo mm/aaaa», la barra verde di quanto è messo da parte (rossa solo se scaduto: lo stato lo dice la riga sotto) con la tacca grigia «dove dovresti essere oggi» (il tempo passato dalla creazione alla data), sotto «in tempo» in verde, «in ritardo di n mesi · servono … al mese» in rosso, «scaduto», «senza scadenza» o «imposta un versamento mensile» (decisione P: senza ritmo si chiede di impostarlo). Il ritmo è il versamento mensile, altrimenti la crescita del conto collegato negli ultimi 6 mesi. Prima il fondo d'emergenza, poi i ritardi, poi per data; al massimo 5 righe e «e altri n». Nell'intestazione «3 su 4 in tempo» e «Messo da parte … su …»; due obiettivi sullo stesso conto hanno la nota del doppio conteggio. La card «In ritardo» della pagina conta gli stessi ritardi. Elenchi compatti comuni: `partials/compact_list.html` |
| UI-76 | 29 nov 2026 | **Rendite: certo contro stimato** (round 2): `income_report.next_12()` — barre impilate dei prossimi 12 mesi (un mese è da oggi + k mesi a oggi + k + 1, con il nome del mese che ne tiene la parte maggiore): **cedole blu piene** (certe, dal calendario delle obbligazioni, nette), **dividendi blu chiari** (alfa 0,4: stimati ripetendo quelli degli ultimi 12 mesi per quota × le quote di oggi, solo i titoli non obbligazionari e non ad accumulazione), interessi dei conti **verdi chiari** quando ci sono. Tooltip con l'intervallo dei giorni, ogni serie, il totale e le cedole lorde; clic verso Rendite. Sottotitolo «In tutto … netti · … al mese», sotto «certe … · stimate …»; i 3 prossimi incassi (con «stima» accanto ai non certi), la riga dei rimborsi a scadenza (fuori dalle barre: non sono rendite) e «Fuori dalla stima» (obbligazione senza scadenza, titolo a distribuzione senza rendite negli ultimi 12 mesi). **Lo stesso numero** nella card «Prossimi 12 mesi (stima)» di Portafoglio → Rendite e in «Rendite attese» di In evidenza. Solo fondi ad accumulazione: stato vuoto che lo dice |
| UI-77 | 29 nov 2026 | **Variazione del patrimonio a cascata** (round 3 di [GRAFICI_IN_ARRIVO](../piano/GRAFICI_IN_ARRIVO.md), decisioni A-B-C-D): `net_worth_growth.between(primo, ultimo)` spiega il patrimonio netto dalla fine del giorno prima del periodo alla sua fine (o a oggi, «in corso fino a oggi») con le voci **Risparmio** (entrate meno uscite delle analisi, senza le rendite e i costi dei titoli; la rata intera di un mutuo è un'uscita), **Rendite** (dividendi, cedole, interessi), **Mercati** (titoli, fondi, conti deposito, al netto di acquisti e vendite), **Commissioni** (quelle salvate con l'operazione, che prima finivano in «Altro», e la categoria Commissioni su un titolo o un dossier; quelle del conto corrente restano nel Risparmio), **Tasse e bollo** (le spese di un titolo o di un dossier che non sono operazioni né commissioni, e la categoria «Bollo»), **Debiti** (il capitale rimborsato dai piani; un debito nuovo senza soldi arrivati è negativo; i debiti su un conto Debiti sono già nella liquidità), **Beni** (case, auto e beni di valore — anche l'ammortamento dell'auto, che prima finiva in «Mercati» — e le posizioni entrate senza versamenti) e **Altro** (cambi, rettifiche, categorie escluse, prestiti tra persone), disegnato solo da 1 € e dallo 0,5 % della variazione. Gli interessi passivi restano nel Risparmio (decisione D). **Barre orizzontali di sole variazioni da zero** (anche a un terzo e sul telefono), la variazione per ultima; inizio e fine nell'intestazione «Da … a … · +… (+…%)»; **colori per segno**, verde o rosso; le barre a zero non si disegnano; tooltip con l'importo, la quota della variazione e cosa c'è nella voce; un clic apre la pagina della voce (Flusso di cassa, Rendite, Rendimenti, Operazioni, Debiti, Portafoglio, Crescita) a chi può usarla. Segue il periodo condiviso; un periodo ancora da venire lo dice. **La stessa funzione** in Contabilità → Crescita (colonne e barre mese per mese con le stesse voci, e la cascata del periodo scelto accanto: `months()` è `between()` mese per mese) e nel bilancio dell'anno (pagina e PDF). Il patrimonio è quello unico di P8 |
| UI-78 | 29 nov 2026 | **Patrimonio tra 10 anni** (round 3, decisioni E-F-G-H): `planning.net_worth_path()` (P10) porta il patrimonio di oggi (lo stesso della card) mese per mese per 120 mesi **in euro di oggi**: il ritmo di risparmio unico (P9, `analytics.saving_pace`: gli ultimi 12 mesi completi, in media sui mesi che l'archivio copre — lo usano anche la proposta di Pensione e la salute finanziaria) meno le rendite dei titoli (il rendimento è totale), investito nella quota dei 12 mesi passati; rendimento e inflazione **di Pensione e FIRE** (senza piano salvato quelli proposti, e la card lo dice); liquidità allo 0 % nominale; debiti giù con i loro piani (`wealth.payoff_paths`, P5) e la rata di un debito finito che **torna risparmio**; i veicoli perdono valore; con un piano salvato, dalla pensione si spende la differenza tra spese e pensione. Banda grigia (0,12) del rendimento **2 punti più basso o più alto**; il passato **pieno verde** dalle fini d'anno dello Stato patrimoniale corretto (al massimo 5 anni, solo quelli con dati) fino a «Oggi», il futuro **tratteggiato verde**, un punto l'anno; tooltip per anno senza ripetere «Oggi». Sottotitolo «Nel 2036 circa … (da … a …)», sotto «risparmio … al mese · rendimento 5 %, inflazione 2 %, in euro di oggi», l'anno della pensione e quello senza debiti quando cadono nei 10 anni. Pulsante **«Cambia le ipotesi →»** verso Pensione. Con meno di 3 mesi completi lo schizzo grigio (il dato manca davvero), senza patrimonio né risparmio uno stato vuoto. Blocco della sezione Previsioni (P2). Non segue il periodo |
| UI-79 | 3 dic 2026 | **Niente arancio sui KPI** (chiude la parte di T42 sui KPI): la card «Patrimonio netto» di «Come sto» passa dall'arancio al neutro (icona e linea grigio-ardesia); gli altri 20 KPI che portavano `kpi-primary` (Stato patrimoniale, Flusso di cassa, Conto economico, Saldo del conto, Portafoglio, Rendite, Fisco, Previsioni, Eventi, Polizze, Ricorrenti, Confronta fotografie…) diventano `kpi-neutral`, e la classe è tolta dal CSS: l'arancio resta alle azioni. Una card senza classe ricade sul neutro, non più sull'arancio |
| UI-80 | 3 dic 2026 | **Niente arancio sui badge** (chiude T42 con UI-79): le categorie (registro, conto, Entrate/Uscite, Previsioni, Ricorrenti, Duplicati, Regole), il tipo di documento, la classe dello strumento e il bollo in Fisco passano a `badge-neutral`; «Preset applicato» e «Aggiunta a mano» neutri, il cambio «Manuale» `badge-muted` accanto a «BCE» neutro, il modello AI «In uso» `badge-positive`; l'acquisto di titoli in `badge-blue` (nuova, il blu degli investimenti). La classe `badge-primary` è tolta dal CSS |
| UI-81 | 3 dic 2026 | **«Confronta» dove agisce** (precisa UI-64): l'interruttore lascia la riga del periodo ed entra nell'intestazione della card «Entrate e uscite», l'unica che cambia; si chiama col periodo che porta («Confronta con 2025», «Confronta con Ott 2026», «… con 2021–2023»), e il suo link torna alla card (`#period-totals`), così le righe aggiunte sono in vista. Sotto Entrate, Uscite e Tasso di risparmio la riga dice il periodo come la barra («2025: € …», non «01/2025 – 12/2025»). Le card del riquadro vanno a righe (2 per riga sotto 1200 px, 1 sotto 768): prima due restavano schiacciate e le altre finivano in colonne in più |
| UI-82 | 4 dic 2026 | **«Ultimi 12 mesi» = i 12 mesi chiusi** (scelta dell'utente): il periodo condiviso va dal 1° del mese di un anno fa alla fine del mese scorso (il 4 dic 2026: dic 2025 – nov 2026), così non coincide mai con l'anno solare; niente «in corso» e niente «Torna a…» (sono sempre gli ultimi). Stessa regola per «Ultimi 3/6/12 mesi» del Report. Le frecce spente dicono «Gli ultimi 12 mesi finiscono sempre con il mese scorso» |
| UI-83 | 4 dic 2026 | **Il tempo della dashboard** (scelte dell'utente del 4 dic): il periodo in alto riparte dall'anno in corso, letto dalla data di oggi, a ogni accesso (`shared_period.fresh_start`, un segno nella sessione tolto al login); dentro la sessione la scelta resta. Net worth e Trend leggono un mese, un trimestre o un semestre come **il suo anno fino alla sua fine** (`time_window`, `window_label`: «Gen–Nov 2026»), così un grafico nel tempo non si riduce a un punto; «Andamento del patrimonio» parte dalla fine del mese prima della finestra. **«Questo mese» è sempre il mese di oggi** e non segue la pillola (Sankey, bridge, mappa a riquadri, ritmo); la riga del periodo sparisce dalla sua scheda. Le card in alto sono di oggi; «Portafoglio e debiti» e «Debiti» restano alla fine del periodo; «Calo dal massimo» sempre gli ultimi 36 mesi. |
| UI-84 | 4 dic 2026 | **Dashboard dal quadro al dettaglio** (rifà UI-69, proposta in `docs/piano/DASHBOARD_DISPOSIZIONE.md`): fasce e schede con lo stesso ordine e nome — Panoramica · Net worth · Portfolio · Trend · Questo mese · Outlook (inglese per scelta dell'utente; «Questo mese · dicembre 2026» in italiano). Via il titolo «Come sto» (card ed «Entrate e uscite» restano in testa), via «Totale del periodo» (ripeteva «Entrate e uscite»). Ogni fascia in righe 2/3 + 1/3: quadro, spiegazione, dettaglio (nascosto di base). Una disposizione salvata torna una volta alla nuova predefinita, con «Ripristina la disposizione di prima» (copia in `dashboard.layout.before_ui84`); le schede ripartono dalla nuova predefinita (le vecchie restano sotto la chiave di prima). |
| UI-87 | 5 dic 2026 | **Panoramica a sé e schede rifatte** (scelte dell'utente blocco per blocco del 5 dic): schede nell'ordine Panoramica · Questo mese · Net worth · Portfolio · Trend · Outlook. La Panoramica non ripete più tutti i grafici in fasce: card di oggi, «Entrate e uscite» e tre righe accoppiate (flusso del denaro dell'anno | ritmo di spesa; andamento del patrimonio | flusso cumulato; investimenti in breve 2/3 | saldo dei prossimi 12 mesi), ognuna con «Apri la scheda →» sotto, a destra. Card: patrimonio netto, **liquidità con i mesi grandi e gli euro sotto**, **risparmio dell'anno** (nuova: entrate − uscite dal 1° gennaio a oggi), **«Da sistemare» come elenco** (icona, voce, numero a destra; «Categorie proposte da confermare»); il risparmio del mese diventa un blocco di «Questo mese». «Entrate e uscite» dell'anno in corso arriva a oggi e «Confronta» prende gli stessi giorni dell'anno prima. **Quattro grafici nuovi con il tag «NEW»** (badge neutro): flusso del denaro dell'anno (Sankey senza frecce ▲▼), flusso cumulato (entrate verdi, uscite rosse, risparmio cumulato), composizione del patrimonio (ciambella: liquidità verde, investimenti blu, altri beni grigi; sotto le voci, i debiti viola e il netto), il mese contro la media (barre orizzontali: questo mese rosso, media 12 mesi grigia). **Tolti**: il blocco «Da sistemare», variazione del patrimonio, debiti, rendite dei prossimi 12 mesi, prossimi 30 giorni, entrate e uscite del mese, pensione e FIRE, uscite grosse, debiti: quando finisco (le loro pagine restano: Crescita, Debiti, Rendite, Pensione); via anche l'interruttore «Debito totale» nelle Impostazioni. Una disposizione salvata torna una volta alla nuova predefinita (copia in `dashboard.layout.before_ui87`), con un messaggio senza «Ripristina»: i vecchi blocchi sono nelle schede. Le schede ripartono dalla nuova predefinita (`dashboard.view.ui87.*`) |
| UI-90 | 4 dic 2026 | **Previsione onesta** (il blocco «Saldo dei prossimi 12 mesi» arrivava a circa un milione per una «Riconciliazione» di +15.108,63 € ripetuta ogni mese): `forecast.load/build` legge i movimenti **delle analisi** (`totals.analysed`: niente categorie escluse come «Riconciliazione», storni, commissioni dei titoli) e **parte dalla liquidità di oggi**, la stessa di «Prossimi 30 giorni». Le **una tantum** (`services.one_offs`: per tipo e categoria, un mese oltre mediana + 3·MAD, almeno 1.000 € e 3 volte la mediana, se succede al massimo un mese su quattro; si toglie l'eccesso sulla mediana dai movimenti da almeno 500 €) non si proiettano e si elencano corte sotto il grafico, nel blocco e in Previsioni: «Una tantum non proiettate: …»; lo stesso vale per il ritmo di risparmio (`analytics.saving_pace`, quindi «Patrimonio tra 10 anni» e la proposta di Pensione). **Banda empirica** al posto di quella tra i metodi: σ = 1,4826·MAD del netto mensile degli ultimi 12 mesi completi, P10–P90 = saldo ± 1,28·σ·√mesi, al massimo 6 mesi di spese medie per parte; il tooltip dice «dove il saldo resta 8 mesi su 10»; trend e stagionale non entrano nella banda, il trend resta nell'intervallo della sua finestra allargato una volta, il fattore stagionale tra 0,5 e 2; gli scenari Prudente e Ottimista sono i bordi della banda. **Stati al posto dei numeri**: «pochi» (meno di 6 mesi completi: lo schizzo grigio «Servono almeno 6 mesi completi di movimenti…»), «fermi» (ultimo movimento oltre 45 giorni fa: «I movimenti si fermano al gg/mm/aaaa: importa gli estratti per vedere la previsione», con «Importa»), «irregolari» (σ oltre 2 volte il netto medio in valore assoluto: solo la parte programmata, senza banda, e lo dice); la previsione sotto le card «Entrate e uscite» e quella di Entrate/Uscite si nascondono se lo stato non è «ok»; in Previsioni un avviso giallo sopra i pannelli. **Uscite grosse**: ogni impegno conta una volta (una ricorrente collegata allo stesso debito, o nello stesso mese con importo entro il 3 % e una parola in comune, ripete la rata o la polizza e cade), e le serie che tornano ogni mese (rate, abbonamenti) non sono grosse, salvo una data oltre 1,5 volte il loro importo solito |

## 16. Fotografia di partenza (18 nov 2026)
Da dove si parte, per misurare i progressi della pulizia:
626 `style="…"` in 133 template (record: `export/bank_preview.html` 47, `settings/ai.html` 29, `settings/index.html` 29);
15 dimensioni del testo fuori scala; 15 raggi d'angolo; 15 larghezze di ridisposizione; 11 durate di animazione;
14 codici colore e 11 trasparenze in `main.css` fuori variabili; variabili usate ma non definite: `--border`,
`--shadow-card-hover`; `font-weight` 700 usato 55 volte; `main.css` di 2.491 righe; 166 icone diverse.

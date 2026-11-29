# Il periodo dentro la pagina (proposta del 28 nov 2026)

Proposta scelta dall'utente il 28 nov 2026: **variante A** (riga del periodo sotto le schede, azioni a destra delle schede).
Decisioni dell'utente: regola unica anche dove il periodo cambia solo la riga dei numeri; tutti i messaggi in basso come i toast;
interruttori accesi in arancio chiaro. Le altre domande aperte seguono la raccomandazione (vedi «Decisioni»).

## Idea

La barra in alto diventa uguale su ogni pagina: solo ☰, ←, titolo e percorso, e a destra niente, sempre. Così lassù non compare e non scompare più nulla. Il periodo scende dentro la pagina, in un posto solo: una riga sottile subito sotto le schede, cioè nello spazio tra la scheda scelta e il contenuto (subito sotto la barra se la pagina non ha schede). Compare solo nelle schede dove cambiarlo cambia davvero qualcosa sotto, riga dei numeri compresa, e sta sopra tutto quello che cambia. Le altre azioni della pagina (Nuovo…, Modifica, Gestisci, CSV, PDF) scendono di un gradino, a destra della riga delle schede; la riga dei numeri passa sotto il periodo; i messaggi vanno in basso come i toast. Così le schede restano sempre alla stessa altezza e l'hamburger della dashboard non serve più.

## Ordine di ogni pagina

- 1. Barra in alto (60 px, ferma allo scorrimento come oggi): ☰ (solo sotto 992 px), ← (il suo posto è sempre tenuto, così il titolo non si sposta), titolo e percorso. A destra niente, su ogni pagina e a ogni larghezza.
- 2. Schede (`tab_bar` in `page-tabs`, al massimo due righe, la seconda con level=2). Sono sempre il primo elemento della pagina, quindi alla stessa altezza in ogni scheda.
- 3. Azioni della pagina, a destra sulla riga dell'ultima fila di schede, in ordine fisso: filtri della pagina (Persona, Filtri) → servizio ed export → link → Modifica → Gestisci → l'unico arancio pieno. Senza schede hanno una riga loro, a destra e senza linea. Né schede né azioni: niente.
- 4. Riga del periodo, solo dove il periodo cambia qualcosa sotto: a sinistra il riquadro (`period_box`, `choice_box`, `year_box`), poi le date per esteso; a destra al più un gruppo di interruttori del periodo (Confronta, Confronta con il 2025, Prudente · Base · Ottimista).
- 5. Avvisi della pagina: budget superati, duplicati, ordini teorici, cambi mancanti, la nota del Fisco.
- 6. Riga dei numeri (`stat_row`; nella Panoramica della dashboard i 4 numeri di «Come sto»).
- 7. Contenuto: riquadri, grafici, tabelle. Un intervallo che vale per un solo riquadro resta nella testata di quel riquadro (1M…Max, mese del calendario, anni del Tasso di risparmio).
- Fuori dal flusso, non spostano niente: i messaggi dopo un'azione (in basso, come i toast) e le bolle fluttuanti (+, assistente, Primi passi, torna su).

## La riga del periodo

Nome: riga del periodo (`.period-row`), una sola per tutta l'app; si disegna dal blocco nuovo `period_row` di base.html.

Posto: primo elemento sotto le schede, 12 px (`--space-3`) sotto la loro linea; senza schede, primo elemento della pagina (12 px sotto la riga delle azioni, se c'è). 16 px (`--space-4`) sotto di lei vengono gli avvisi o la riga dei numeri. Mai nella barra in alto. Non ha un fondo suo (sta su `--clr-bg-app`, come le schede). Margine sinistro uguale a quello delle schede (28 px; 16 px sotto 576 px).

Misure: riga alta almeno 40 px, flex che va a capo, `gap: var(--space-3)`. Riquadro alto 32 px: bordo 1 px, `border-radius: 999px`, padding 3 px 10 px, `gap: 6px`. Tendine `form-select-sm` alte 26 px, testo 12 px. Pillole `.pill-switch` alte 28 px.

Etichetta: icona `bi-calendar3`, poi «Periodo» (11 px, peso 600, maiuscoletto via CSS, `letter-spacing .06em`), poi ∞ (`bi-link-45deg`) solo se il periodo è condiviso, poi la «i» di `info()`. La parola «Periodo» resta visibile fino a 577 px (oggi sparisce già sotto 1600 px perché la barra in alto era piena); sotto resta solo l'icona.

Controlli: quelli del riquadro comune, invariati: Dal–Al più la parte dell'anno (`period_box`), una sola tendina (`choice_box`) o l'anno (`year_box`). Con una sola scelta possibile il valore è scritto, senza tendina (Lavoretti con un anno solo, Bollette con il solo «Ultimi 12 mesi»). A destra (`margin-left: auto`) al più un gruppo di `.pill-switch` del periodo: «Confronta», «Confronta con il 2025», «Prudente · Base · Ottimista».

Date leggibili (`.period-range`, 12 px, `--clr-text-secondary`, cifre tabellari, mai a capo al loro interno): inizio e fine per esteso, solo se la tendina non le dice già. Esempi: «1 gen – 31 dic 2026 · in corso», «1 dic 2025 – 30 nov 2026» (Ultimi 12 mesi), «1 lug – 31 dic 2026», «1–30 nov 2026 · giorno 28 di 30» (Budget), «da oggi al 27 gen 2027» (Prossimi 60 giorni), «fino a novembre 2027» (Previsioni), «Tutto il 2026 · il periodo condiviso è mar 2026» (Riepilogo). Nessuna data nello Stato patrimoniale («Al 31/10/2026» la dice già).

Colori (solo variabili di theme.css; chiaro e scuro vengono da soli, nessun colore nuovo):
- riquadro `--clr-bg-card` con bordo `--clr-border`;
- tendine `--clr-text-primary`;
- etichetta e ∞ `--clr-text-muted`;
- date `--clr-text-secondary`;
- pillola accesa: fondo `--clr-primary` e testo `--clr-on-primary`, oppure, se si sceglie la variante leggera, `--clr-primary-light` con testo `--clr-primary` (decisione aperta);
- passaggio del mouse: bordo `--clr-primary`;
- fuoco e anello: `--clr-primary`, `--clr-primary-light`.

Stati:
- Normale: come sopra.
- Aperto (una tendina aperta o con il fuoco): il riquadro prende il bordo `--clr-primary` e un alone `0 0 0 3px var(--clr-primary-light)` (`:focus-within`).
- Fuoco da tastiera (`:focus-visible`) su tendine e pillole: contorno 2 px `--clr-primary`, staccato di 2 px.
- Spento: gli anni con «Ultimi 12 mesi», la parte dell'anno con più anni; opacità .5 e il perché nel `title`, come oggi.
- Condiviso: ∞ con `role=img`, `aria-label` «Periodo condiviso» e il title completo, preso da `SHARED_PAGES` («vale anche per Dashboard, Transazioni, Entrate, Uscite, Flussi, Report e Budget»). Non c'è nei periodi propri (Panoramica finanziaria, Previsioni, Promemoria, Ricorrenti, Fisco, Rendite, Lavoretti, Bollette).
- Cambiato (arrivando da un link con un altro periodo): al posto dell'avviso «Periodo: …» in alto, che oggi sposta le schede, il riquadro e le date si evidenziano (`--clr-primary-light`) con «Cambiato dal link» per 6 secondi, in una zona `role=status`, senza spostare niente. Con «riduci animazioni» il colore cambia senza dissolvenza.

Comportamento: cambiare il periodo ricarica la stessa scheda, perché il riquadro porta con sé `view` (dashboard), `tab` (Promemoria, Previsioni, Budget) e `kind` (Ricorrenti). Oggi la dashboard torna a Panoramica, Promemoria a Prossimi e Previsioni a Prossimi 12 mesi.

Tastiera: l'ordine di Tab è quello visivo (schede → azioni → Dal → Al → Parte → interruttori → contenuto). Le tendine sono native (Alt+↓ apre, frecce, Invio); le pillole sono link con `aria-pressed`, e gli scenari un `role=radiogroup`. La riga ha `role=group` con `aria-label` «Periodo della pagina». Facoltativo: il tasto «p» (fuori dai campi, come «n») porta il fuoco sulla prima tendina e la riporta in vista.

## Riga dei numeri

La riga dei numeri sta sempre sotto la riga del periodo (e sotto gli avvisi della pagina), mai sopra le schede. Le ragioni:
1. Il periodo deve stare sopra tutto quello che cambia, e i numeri sono la prima cosa che cambia.
2. Le schede restano attaccate alla barra in alto in ogni pagina e in ogni scheda. Oggi in Previsioni, Budget, Promemoria, Debiti e Obiettivi la riga dei numeri sta sopra le schede (UI-21): passando a «Pensione e FIRE», che non la ha, le schede salgono di quasi 100 px.
3. Dall'alto si legge: dove sono (schede) → quale periodo → quanto fa → il dettaglio.

Non serve toccare la macro: basta spostare le schede nel blocco `page_tabs` di base.html, e la `stat_row` resta prima in `content`, quindi finisce da sola sotto. Una cifra che non segue il periodo dice la sua finestra nell'etichetta («Risparmio del mese», «Interessi nell'anno», «Saldo tra 12 mesi»). Questo aggiorna UI-21 e UI-51.

## Barra in alto

Su ogni pagina, sempre uguale, 60 px, ferma in alto come oggi.
- A sinistra: ☰ (solo sotto 992 px); ← «Torna indietro», con il suo posto di 36 px sempre tenuto e acceso solo se c'è una pagina dell'app a cui tornare; titolo h1 e percorso «Home / …».
- A destra: niente. Spariscono `<div class=topbar-actions>`, il blocco `topbar_actions` lì dentro (il nome resta, ma si disegna nella riga delle schede, così i 47 template non cambiano nome), l'hamburger «Periodo e modifica» e lo span vuoto della data.
- Sul telefono non va più a capo.
- Nei pop-up (`embed=1`) e nelle pagine a tutto schermo non c'è, come oggi, e non ci sono nemmeno la riga delle azioni e quella del periodo.

## Larghezze

- 1200 px e oltre (menu aperto, contenuto di circa 880–1124 px): schede e azioni sulla stessa riga, con i nomi; la riga del periodo su una riga, con la parola «Periodo».
- Da 993 a 1199 px: quando schede e azioni non ci stanno, le azioni leggere diventano solo icone (`.page-head.is-compact`, il nome nel title e in aria-label), l'arancio tiene il nome. Le schede lunghe scorrono di lato con le frecce che ci sono già. In Previsioni gli scenari possono andare a capo, allineati a destra.
- Da 769 a 992 px: il menu laterale si nasconde e compare ☰ nella barra; il contenuto usa tutta la larghezza; nessun controllo si nasconde.
- Da 577 a 768 px: la riga del periodo va a capo quando serve (riquadro sopra; date e interruttori sotto, interruttori a destra).
- 576 px e meno (375): la barra non va a capo. Le schede usano tutta la larghezza e scorrono. Le azioni hanno una riga loro sotto la linea delle schede, a destra, solo icone tranne l'arancio. La riga del periodo va su due righe: il riquadro a tutta larghezza (icona del calendario al posto della parola, ∞, tendine; la parte dell'anno al massimo 130 px), poi date e interruttori. Margine di 16 px, nessuno scorrimento laterale della pagina.
- Hamburger della dashboard: tolto del tutto (pulsante, `topbar-tools`, script, blocco a 1200 px). A nessuna larghezza il periodo o le azioni finiscono dietro un menu.
- Si usano solo le quattro larghezze di DESIGN.md §6.2: 576, 768, 992, 1200.

## Scorrimento

La riga del periodo non resta ferma: scorre con la pagina, come le schede. Resta ferma solo la barra in alto di 60 px, come oggi.
1. Il periodo si sceglie prima di leggere, e i titoli dei riquadri lo ripetono («Entrate e uscite — 2026», «Flusso di cassa e risparmio — 2026»).
2. Una riga ferma in più toglierebbe 40 px (64 sul telefono) a ogni schermata.
3. Gli elementi già fermi dentro le pagine (riepilogo di Report, menu delle Impostazioni, barra «Salva» dell'import) contano solo i 60 px della barra.
4. Un periodo che si attacca in alto quando si scorre sarebbe di nuovo «qualcosa in alto che compare e scompare».
Per tornarci bastano la bolla «torna su» o, se lo vuoi, il tasto «p».

## Dove va ogni comando

- **Periodo condiviso (`period_box`: Dal–Al + parte dell'anno): Dashboard, Transazioni, Entrate, Uscite, Flussi, Report, Transazioni › Investimenti**: Riga del periodo, a sinistra, con la stessa macro di oggi più le date per esteso — Sta sopra tutto quello che cambia, nello stesso posto in ogni pagina che lo condivide, e non dipende più da quanto è piena la barra in alto (UI-05, UI-52 aggiornate).
- **Scelta unica (`choice_box`): data dello Stato patrimoniale, mesi di Crescita, mese del Budget, periodo delle Bollette**: Riga del periodo, a sinistra; con una sola opzione il valore è scritto — È lo stesso selettore con meno controlli: un solo posto per il periodo, qualunque forma abbia.
- **Orizzonte (`choice_box`): Previsioni, Promemoria, Entrate e uscite ricorrenti**: Riga del periodo, a sinistra, con «fino al …» per esteso — È il periodo delle pagine che guardano avanti; cambia la riga dei numeri, quindi sta sopra di lei.
- **Anno (`year_box`, `partials/year_select.html`): Riepilogo, Ritmo, Bilancio dell'anno, Conto economico, Flusso di cassa, Fisco, Lavoretti, Rendite**: Riga del periodo, a sinistra; in Report con ∞ (l'anno del periodo condiviso) — Stessa regola; le date dicono se il periodo condiviso è più stretto dell'anno.
- **«Confronta» della Dashboard**: Riga del periodo, a destra, `.pill-switch`; solo in Panoramica — Agisce solo su «Entrate e uscite del periodo», che sta in Panoramica (verificato nel codice); è un modo di leggere il periodo.
- **«Confronta con il 2025» della Panoramica finanziaria**: Riga del periodo, a destra, `.pill-switch` con `aria-pressed`, non più `btn-primary` quando è acceso — Stessa forma degli altri interruttori; il pieno resta all'azione principale (UI-10).
- **Scenari «Prudente · Base · Ottimista» di Previsioni (oggi [pill])**: Riga del periodo, a destra dell'orizzonte, gruppo di `.pill-switch` (`role=radiogroup`); il link porta anche `tab` — Cambiano la lettura dell'orizzonte e della riga dei numeri su tutte e quattro le schede.
- **Persona («Tutta la famiglia ▾»: Rendimenti, Composizione)**: Riga delle schede, a destra, primo delle azioni (filtri della pagina) — È un filtro, non un periodo: non deve far comparire la riga del periodo dove il periodo non c'è.
- **«Filtri» (conto) di Report, Entrate e Uscite**: Riga delle schede, a destra, prima di Modifica; in Entrate e Uscite sale dalla riga che oggi ha a sé — In Report è già così (`report-bar`): i filtri della pagina stanno con le azioni, il periodo da solo nella sua riga.
- **Righe per pagina (select page_size) e «Salva» [primary] del «Gestisci» di Transazioni**: Intestazione del riquadro dell'elenco, come «Righe e colonne» (`<details>` come oggi, il «Salva» nel pop-up) — Sono impostazioni della tabella (§7.2); così in Transazioni le azioni della riga delle schede (Cerca duplicati, Storni) restano con il nome, e in Entrate e Uscite non ci sono due «Gestisci».
- **«Modifica» e, in modifica, «Nascosti», «Ripristina predefinito», «Fatto»[primary] (Dashboard, Entrate, Uscite, Previsioni, Promemoria, Eventi)**: Riga delle schede, a destra. In modifica restano visibili solo questi (`.fc-editing .page-actions > :not(.edit-tools)` nascosti) e «Fatto» è l'unico pieno — Agiscono su tutta la scheda; spegnere le altre azioni evita due arancio pieni (Promemoria).
- **«Gestisci»: Dashboard → Impostazioni; Entrate e Uscite → Categorie**: Riga delle schede, ultimo dei leggeri, subito dopo Modifica — È l'ordine di oggi (UI-06), spostato su `.page-actions`.
- **Export: CSV, Excel, PDF, «PDF di gruppo»**: Riga delle schede, a destra, leggeri; il PDF di Bilancio dell'anno è l'arancio e tiene il nome — Sono azioni sulla scheda: scendono di un gradino senza cambiare forma.
- **«Scarica .ics», «Importa tutte le scadenze future», «Importa in Google Calendar» (Promemoria, Eventi)**: Riga delle schede, a destra, in un solo menu «Calendario ▾» (`<details>` come `tx-manage`) — Sono tre modi della stessa cosa e lasciano spazio a Modifica e «Nuovo promemoria».
- **«Segna tutti come visti» (Promemoria, Eventi)**: Intestazione del riquadro «Promemoria» — Agisce solo su quella lista (§7.2: il comando dentro il riquadro a cui serve).
- **Link ad altre pagine: Cerca duplicati, Storni, Flusso di cassa →, Importa da file, Gestione PSD2, Conti, Esporta e backup, Primi passi, Modifica modello, Portafogli modello**: Riga delle schede (o riga delle azioni se non ci sono schede), a destra, come `btn-ghost btn-sm` — Un posto solo per tutte le azioni della pagina.
- **Link «Pensione e FIRE» di Previsioni**: Tolto — È già una scheda della stessa riga.
- **Pulsante arancio di creazione: Nuovo conto, Nuovo obiettivo, Nuovo promemoria, Aggiungi posizione, Nuovo conto titoli, Nuovo PAC, Nuovo debito, Nuova polizza (e Nuovo modello, Nuova operazione nelle pagine di dettaglio)**: Ultimo a destra della riga delle schede, o da solo a destra se la pagina non ha schede; tiene sempre il nome — L'unico arancio della vista, sempre nello stesso punto, mai ridotto a icona (UI-10).
- **Azioni di servizio: Aggiorna prezzi, Scarica i cambi BCE, Ripristina i predefiniti**: Riga delle schede, a destra, o da sole a destra senza schede — Stessa regola di tutte le azioni.
- **Hamburger «Periodo e modifica» della Dashboard sotto 1200 px (`topbar-menu-btn`, `topbar-tools`)**: Tolto: pulsante, script, `.dash-center`, `.dash-presets` e le regole CSS — Era il «compare e scompare» che non ti piace: periodo, Confronta, Modifica e Gestisci restano visibili a ogni larghezza.
- **☰ «Espandi il menu» e ← «Torna indietro»**: Restano nella barra in alto, a sinistra; il ← tiene il suo posto (visibility al posto di hidden) — Sono la navigazione dell'app; tenendo il posto, il titolo non si sposta più.
- **Data a destra della barra (span con `moment`)**: Tolta — `moment` non esiste: lo span è sempre vuoto e occupava il lato destro.
- **Avviso «Periodo: …» (flash da shared_period._share) e altri messaggi dopo un'azione**: Il primo diventa lo stato «cambiato» della riga del periodo; gli altri vanno in basso, fuori dal flusso (`.flash-stack`, come `.toast`) — Oggi stanno tra la barra e le schede e le spingono giù per qualche secondo.
- **Intervalli dentro i riquadri: 1M…Max e «Periodo» di Contributo dei titoli (Rendimenti), Dal–Al di Ordini, frecce del Calendario, anni del Tasso di risparmio, «Ultimi N mesi» del grafico del saldo di un conto**: Restano nella testata del loro riquadro, a `.pill-switch` dove sono pulsanti (mai `btn-primary`) — Cambiano un solo riquadro: nella riga del periodo direbbero che cambia la pagina, e non è vero (UI-62).

## Pagina per pagina

| Sezione | Pagina o scheda | Periodo | Controllo | Note |
|---|---|---|---|---|
| Dashboard | (pagina) = Panoramica | sì | period_box condiviso + «Confronta» a destra | Seguono il periodo: il patrimonio di «Come sto» (alla fine del periodo; l'etichetta lo dice), «Entrate e uscite del periodo» (con Confronta) e il Flusso del denaro se il periodo è un mese. Risparmio del mese, Liquidità e Da sistemare lo dicono nell'etichetta. Modifica e Gestisci a destra delle schede; l'avviso dei budget sotto la riga del periodo; niente hamburger. |
| Dashboard | Questo mese | sì | period_box condiviso, senza Confronta (keep view) | Seguono il periodo: bridge, Dove va il denaro, ciambelle, Totale del periodo, Flusso di cassa, Uscite nel tempo, Sankey. Entrate e uscite del mese, ritmo, budget e prossimi 30 giorni sono del mese in corso, e lo dice il titolo (decisione aperta). |
| Dashboard | Nel tempo | sì | period_box condiviso (keep view) | Flusso di cassa, andamento del patrimonio, categorie nel tempo, debiti alla fine del periodo. |
| Dashboard | Nel tempo: anni a pulsanti di «Tasso di risparmio mese per mese» | no | restano nel riquadro (UI-50), a .pill-switch | Scelgono gli anni di un solo grafico. |
| Dashboard | Futuro | no | — | Tutto parte da oggi (verificato in VIEWS). Le schede e Modifica/Gestisci restano dove sono; il contenuto sale di circa 56 px. |
| Dashboard | Patrimonio | sì | period_box condiviso (keep view) | Andamento del patrimonio sui mesi del periodo e debito alla sua fine; Salute finanziaria dice «ultimi 12 mesi». |
| Dashboard | Investimenti | no | — | Blocchi a oggi. Modifica e Gestisci a destra delle schede. |
| Transazioni | (pagina) = elenco | sì | period_box condiviso | Le date non sono filtri (UI-17). A destra delle schede: Cerca duplicati, Storni. «Righe e colonne» (righe per pagina, colonne, Salva) nell'intestazione del riquadro dell'elenco. Duplicati e Annulla/Ripeti sotto la riga del periodo. |
| Transazioni | Entrate | sì | period_box condiviso | A destra delle schede: Filtri (conto), Modifica, Gestisci. La previsione dei prossimi mesi dice la sua finestra nel titolo. |
| Transazioni | Uscite | sì | period_box condiviso | Come Entrate; «Spese e tendenze» scrive l'anno del periodo. |
| Transazioni | Entrate e uscite ricorrenti (Abbonamenti e spese fisse · Entrate ricorrenti) | sì | choice_box orizzonte, proprio (keep kind, già oggi) | La riga sta sotto la seconda riga di schede. L'orizzonte cambia la cifra «Prossimi N giorni»; nessuna azione. |
| Transazioni | Investimenti | sì | period_box condiviso (raccomandato; decisione aperta) | orders_response prende start/end dal periodo condiviso; Dal/Al escono dalla riga dei filtri del riquadro, gli altri filtri restano. CSV ed Excel a destra delle schede. Così tutte le schede di Transazioni con dati del periodo hanno la stessa riga. |
| Transazioni | Flussi | sì | period_box condiviso | Il grafo è del periodo; «Ridisponi» resta nel riquadro. Nessuna azione. |
| Transazioni | Storni | no | — | Niente schede né azioni: il contenuto parte sotto la barra. |
| Conti e carte | (pagina) = Conti | no | — | Due righe di schede; «Nuovo conto» (arancio) a destra della seconda; «Conti in breve» sotto, come già oggi. |
| Conti e carte | Carte | no | — | «Speso nel mese» è del mese in corso e lo dice la colonna. Nuovo conto a destra. |
| Conti e carte | Riconciliazioni | no | — | Come Conti. |
| Conti e carte | Collegamenti bancari | no | — | Importa da file e Gestione PSD2 a destra della seconda riga, che passa a level=2. |
| Report | (pagina) = Spese, Entrate, Flusso di cassa | sì | period_box condiviso | La `report-bar` si scioglie: schede in page_tabs, Filtri a destra delle schede. |
| Report | Riepilogo | sì | year_box condiviso (∞) | CSV ed Excel a destra delle schede. I link delle schede non portano più `year=`, così passare a Ritmo non allarga il periodo condiviso. |
| Report | Ritmo | sì | year_box condiviso | «Cosa è cambiato il mese scorso» dice la sua finestra. |
| Report | Bilancio dell'anno | sì | year_box condiviso | PDF di gruppo (leggeri) e PDF (arancio) a destra delle schede. |
| Panoramica finanziaria | (pagina) | sì | come Stato patrimoniale | /accounting/ apre la prima scheda. |
| Panoramica finanziaria | Stato patrimoniale | sì | choice_box data + «Confronta con il 2025» (.pill-switch) | La tendina dice già la data: niente date accanto. Nessuna azione. |
| Panoramica finanziaria | Conto economico | sì | year_box proprio + Confronta con il 2025 | PDF a destra delle schede. |
| Panoramica finanziaria | Flusso di cassa | sì | year_box proprio + Confronta con il 2025 | PDF a destra delle schede. |
| Panoramica finanziaria | Crescita del patrimonio | sì | choice_box mesi | Grafico, tabella e numeri sono dei mesi scelti. |
| Panoramica finanziaria | Bilanci annuali | no | — | Elenco degli anni chiusi; le schede restano ferme. |
| Previsioni | (pagina) = Prossimi 12 mesi | sì | choice_box orizzonte + scenari a destra | La riga dei numeri scende sotto schede e periodo. A destra delle schede: Flusso di cassa →, Modifica; via il link «Pensione e FIRE». Orizzonte e scenari conservano la scheda. Senza movimenti niente riga dei numeri, la riga del periodo resta. |
| Previsioni | Mese per mese | sì | orizzonte + scenari | La tabella arriva fino all'orizzonte. |
| Previsioni | Entrate e uscite ricorrenti | sì | orizzonte + scenari | I riquadri non seguono l'orizzonte, ma la riga dei numeri sì («Saldo tra N mesi»): verificato nel codice. Decisione aperta n. 1. |
| Previsioni | Metodi | sì | orizzonte + scenari | Come Ricorrenti: cambia solo la riga dei numeri. |
| Previsioni | Pensione e FIRE | no | — | Le ipotesi sono campi del modulo; niente riga dei numeri; le schede restano dove sono. |
| Obiettivi | (pagina) e Raggiunti, Fondo d'emergenza, Suggeriti | no | — | «Nuovo obiettivo» a destra delle schede; «Obiettivi in breve» scende sotto le schede. |
| Budget | (pagina) = Questo mese, e Categorie, Accantonamenti, Storico | sì | choice_box mese condiviso (∞), keep tab già oggi | Tutte le schede leggono il mese (lo Storico mostra i 12 mesi fino a quello scelto; in Accantonamenti cambia la riga dei numeri). «Il mese in breve» sotto la riga del periodo. Nessuna azione. |
| Eventi | (pagina) = scheda Eventi di Promemoria | sì | orizzonte (per la regola: cambia due cifre della riga dei numeri) | L'elenco degli eventi non segue l'orizzonte. Senza scadenze non ci sono né riga dei numeri né riga del periodo. Azioni come Promemoria. Decisione aperta n. 1. |
| Promemoria | (pagina) = Prossimi | sì | choice_box orizzonte, proprio (keep tab) | A destra delle schede: Calendario ▾, Modifica, Nuovo promemoria (arancio). «Segna tutti come visti» nell'intestazione del riquadro Promemoria. |
| Promemoria | Calendario | sì | orizzonte (per la regola) | Il mese del calendario resta nelle frecce del suo riquadro (UI-62). |
| Promemoria | Le tue scadenze | sì | orizzonte (per la regola) | L'elenco è completo; cambiano due cifre della riga dei numeri. |
| Portafoglio | (pagina) = Posizioni | no | — | Due righe di schede; Aggiorna prezzi e Aggiungi posizione (arancio) a destra della seconda; l'avviso degli ordini teorici sotto le schede. |
| Portafoglio | Riepilogo | no | — | Tutto a oggi. |
| Portafoglio | Portafogli e conti titoli | no | — | Nuovo conto titoli (arancio) a destra. |
| Portafoglio | Rendimenti | no | Persona a destra delle schede | I numeri in alto contano dall'inizio: la pagina non ha un periodo suo. |
| Portafoglio | Rendimenti: 1M · 3M · Da inizio anno · 1A · 3A · 5A · Max (Valore giorno per giorno) e «Periodo» di Contributo dei titoli | no | nella testata del loro riquadro, .pill-switch (non più btn-primary) | Ognuno cambia solo il suo riquadro (UI-62). |
| Portafoglio | Ordini (Eseguiti), con il suo Dal–Al | no | Dal–Al restano nella riga dei filtri del riquadro | Il Portafoglio non ha un periodo della pagina; CSV ed Excel a destra della seconda riga di schede. Se scegli l'opzione B della decisione n. 3, la riga del periodo compare anche qui. |
| Portafoglio | Ordini teorici | no | — | Nessuna azione. |
| Portafoglio | Calcolo commissioni | no | — | Calcolatore. |
| Portafoglio | In evidenza | no | — | Due finestre fisse affiancate, nessuna scelta. |
| Portafoglio | Rendite | sì | year_box proprio | Seguono l'anno «Nel 2026», il grafico e la colonna dell'anno; Ultimi 12 mesi e Prossimi 12 lo dicono nell'etichetta. |
| Portafoglio | Composizione | no | Persona a destra delle schede | La composizione è a oggi. |
| Portafoglio | Portafoglio modello | no | — | Modifica modello e Portafogli modello a destra. |
| Portafoglio | Backtest | no | — | Una riga di schede, pagina in arrivo. |
| Portafoglio | Regole e PAC | no | — | Nuovo PAC (arancio) a destra. |
| Portafoglio | Importa dal broker | no | — | Una riga di schede; nel pop-up niente schede, come oggi. |
| Debiti | (pagina) e Elenco dei debiti, Ammortamento, Strumenti dei debiti | no | — | «Interessi nell'anno» dice l'anno nell'etichetta. Nuovo debito (arancio) a destra; «Debiti in breve» sotto le schede. |
| Lavoretti | (pagina) | sì | year_box proprio; con un solo anno il valore è scritto, senza tendina | Niente schede: la riga è il primo elemento della pagina. |
| Prestiti tra persone | (pagina) | no | — | Niente testata. |
| Assicurazioni | (pagina) | no | — | Niente schede: «Nuova polizza» da sola a destra, in una riga. |
| Bollette | (pagina), una scheda per utenza | sì | choice_box periodo (Ultimi 12 mesi, Anno 2025…); con una sola scelta il valore è scritto | Seguono il periodo le cifre e le stagioni; il testo introduttivo scende sotto la riga del periodo. |
| Documenti | (pagina) e In scadenza | no | — | «Anno fiscale» è un filtro dell'archivio e resta nella sua barra; le schede vanno in page-tabs. |
| Fisco | (pagina) e 730, Plusvalenze, Bollo e IVAFE, Tetti di versamento, Lavori occasionali | sì | year_box proprio | Tutte le schede sono dell'anno scelto. La nota «Stime per pianificare…» esce da tax/_tabs.html e diventa un avviso della pagina sotto la riga del periodo. |
| Cambi | (pagina) | no | — | Scarica i cambi BCE a destra delle schede Cambi · Prezzi storici. |
| Prezzi storici | (pagina) | no | — | Nessuna azione. |
| Importa | (pagina) | no | — | Conti ed Esporta e backup da soli a destra, in una riga. |
| Esporta e backup, Istantanee, Salute dei dati, Clienti, Gruppi e famiglia | (pagine) | no | — | Niente testata; nel Consolidato di un gruppo CSV ed Excel da soli a destra. |
| Primi passi | (pagina) e Lingua e valuta, I tuoi conti, Ripristina un backup | no | — | I passi a tutto schermo (UI-37) non cambiano. |
| Impostazioni | (pagina) | no | — | Primi passi e Ripristina i predefiniti da soli a destra; il menu interno resta com'è. |
| Impostazioni | Categorie, Regole di categorizzazione, Valute e cambi, Modelli AI, Classificazioni dei titoli | no | — | Niente testata. |
| Conti e carte (fuori dal menu) | Dettaglio di un conto | no | «Ultimi N mesi» nella testata del grafico del saldo | Oggi sta nella barra in alto ma cambia solo quel grafico (UI-62). Transazioni e Modifica da soli a destra. |

## Decisioni

- **Nelle schede dove il periodo cambia solo qualche cifra della riga dei numeri (Previsioni › Ricorrenti e Metodi; Promemoria › Calendario, Le tue scadenze, Eventi) la riga del periodo deve esserci?** Opzioni: Sì, per la regola unica: c'è se cambia qualcosa sotto, riga dei numeri compresa / No: c'è solo dove cambia il contenuto della scheda, e quelle cifre scrivono la loro finestra nel nome («Saldo tra 12 mesi») / Promemoria: riga dei numeri solo in «Prossimi», e nelle altre schede niente periodo. Raccomandazione: Sì: altrimenti un numero cambia per un controllo che in quella scheda non si vede (verificato nel codice), e la riga resterebbe ferma in tutte le schede della stessa pagina.
- **Nelle schede senza periodo dentro una sezione che lo ha (Dashboard › Futuro e Investimenti, Bilanci annuali, Pensione e FIRE) cosa succede allo spazio della riga?** Opzioni: La riga sparisce e il contenuto sale di circa 56 px (le schede restano ferme) / La riga resta con una frase grigia («Qui il periodo non conta: si parte da oggi»). Raccomandazione: La riga sparisce: hai chiesto che il periodo compaia solo dove si usa, e le schede, cioè la cosa che si clicca, non si muovono comunque.
- **Transazioni › Investimenti e Portafoglio › Ordini: dove vanno le date Dal–Al?** Opzioni: Investimenti segue il periodo condiviso nella riga (come le altre schede di Transazioni); Ordini tiene Dal–Al nel riquadro / Tutte e due restano un filtro dentro il riquadro, come oggi / Tutte e due nella riga del periodo, con un periodo loro che parte da «Tutte le date». Raccomandazione: La prima: in Transazioni ogni scheda di dati ha la stessa riga del periodo condiviso (UI-17: le date non sono filtri), e il Portafoglio, che non ha un periodo della pagina, resta com'è.
- **I messaggi dopo un'azione (Salvato, errori, «Periodo: …»), che oggi spingono giù le schede, dove vanno?** Opzioni: Tutti in basso, come i toast, fuori dal flusso / In basso solo le conferme; gli errori nella pagina, sotto la riga del periodo / Sotto la testata, nel flusso (spostano il contenuto, non le schede). Raccomandazione: Tutti in basso, tranne «Periodo: …», che diventa l'evidenza «cambiato» della riga del periodo: niente sopra le schede si muove più.
- **Dashboard › Questo mese mescola blocchi del periodo (ciambelle, Dove va il denaro, Totale del periodo, Flusso di cassa) e blocchi del mese in corso. Come la teniamo?** Opzioni: Così com'è, con la riga del periodo / Spostiamo i blocchi del periodo in «Nel tempo», e «Questo mese» resta senza periodo. Raccomandazione: Così com'è in questo giro, controllando che i titoli dei blocchi del mese in corso lo dicano; lo spostamento dei blocchi è un lavoro a parte.
- **Gli interruttori del periodo accesi (Confronta, Confronta con il 2025, scenari) di che colore sono?** Opzioni: Arancio pieno, come la pillola accesa di oggi / Arancio chiaro (`--clr-primary-light` con testo arancio), così il pieno resta solo all'azione principale. Raccomandazione: Arancio chiaro: in Panoramica finanziaria e in Previsioni oggi l'interruttore acceso è un secondo arancio pieno accanto all'azione principale (UI-10).
- **Le azioni di Transazioni: «Gestisci» (righe per pagina e colonne) resta a destra delle schede o entra nel riquadro dell'elenco?** Opzioni: Nel riquadro dell'elenco, come «Righe e colonne» / Resta a destra delle schede, con Cerca duplicati e Storni (a 1440 px probabilmente solo icone). Raccomandazione: Nel riquadro: sono impostazioni della tabella, e così le azioni rimaste in riga tengono il nome.
- **Previsioni: la scheda «Prossimi 12 mesi» va rinominata, visto che l'orizzonte va da 3 a 24 mesi?** Opzioni: Sì, «Prossimi mesi» / Sì, «Saldo previsto» / No, resta «Prossimi 12 mesi». Raccomandazione: «Prossimi mesi»: è il nome più vicino a oggi e non contraddice l'orizzonte scritto nella riga del periodo.

## Registro (da portare in DESIGN.md)

- UI-57 (28 nov 2026) — Barra in alto vuota (aggiorna UI-06): su ogni pagina solo ☰ (sotto 992 px), ← con il posto sempre tenuto, titolo e percorso; a destra niente, a ogni larghezza. Via periodo, azioni, l'hamburger «Periodo e modifica» e la data vuota; sul telefono non va più a capo.
- UI-58 — Riga del periodo (aggiorna UI-05 e UI-52): un solo posto, subito sotto le schede (o in cima alla pagina se non ce ne sono), solo nelle schede dove cambiare il periodo cambia qualcosa sotto, riga dei numeri compresa. Dentro: il riquadro di partials/period_box.html, le date per esteso e al più un gruppo di interruttori del periodo. Cambiarlo resta sulla stessa scheda; la riga scorre con la pagina. «Niente selettori dentro la pagina» di UI-52 diventa «nessun periodo fuori dalla riga del periodo, salvo gli intervalli di un riquadro (UI-62)».
- UI-59 — Azioni della pagina (aggiorna UI-06): a destra dell'ultima riga di schede, ordine fisso su `.page-actions` (filtri → servizio ed export → link → Modifica → Gestisci → l'unico arancio). Senza schede stanno da sole a destra; se non ci stanno restano solo le icone, mai l'arancio; sotto 576 px vanno su una riga loro. In modifica restano solo i comandi della modifica.
- UI-60 — Ordine di ogni pagina (aggiorna UI-21 e UI-51): barra in alto → schede con le azioni → riga del periodo → avvisi della pagina → riga dei numeri → contenuto. La riga dei numeri non sta mai sopra le schede: cambiano Previsioni, Budget, Promemoria, Debiti e Obiettivi.
- UI-61 — Niente sopra le schede si muove: i messaggi dopo un'azione compaiono in basso come i toast, fuori dal flusso; l'avviso «Periodo: …» diventa lo stato «cambiato» della riga del periodo.
- UI-62 — Un intervallo che cambia un solo riquadro resta nella testata del riquadro (1M…Max e Contributo dei titoli in Rendimenti, frecce del Calendario, anni del Tasso di risparmio, mesi del grafico del saldo di un conto, Dal–Al di Ordini). Precisa UI-50 e UI-52.
- UI-63 — Dashboard (aggiorna UI-56): la riga del periodo c'è in Panoramica, Questo mese, Nel tempo e Patrimonio, non in Futuro e Investimenti (costante `PERIOD_VIEWS`); «Confronta» solo in Panoramica; Modifica e Gestisci a destra delle schede; cambiare il periodo resta sulla vista.
- UI-64 — Un solo interruttore a pillola `.pill-switch` (ex `.preset-btn`: i preset non ci sono più) per Confronta, Confronta con l'anno prima, scenari e intervalli dei riquadri; mai `btn-primary` per dire uno stato.
- UI-65 — Piccoli tagli: via il link «Pensione e FIRE» da Previsioni; le tre azioni del calendario in un menu «Calendario ▾»; «Segna tutti come visti» nel riquadro Promemoria; il «Gestisci» di Transazioni diventa «Righe e colonne» nel riquadro dell'elenco; Transazioni › Investimenti segue il periodo condiviso (se approvato).
- Aggiornamenti dei testi: DESIGN.md §6.1 (barra in alto, schede con azioni, riga del periodo), §7.1 (ordine delle azioni), §13 (checklist); REDESIGN_SCHERMATE.md, punto 2 della checklist «pagina allineata»: «periodo solo nella riga del periodo (UI-58)». UI-05, UI-06, UI-21, UI-51, UI-52 restano nel registro con il rimando.

## Lavoro

Circa 2 giornate, una sezione alla volta come nel riallineamento del 26 nov, con un commit per sezione.
- Mezza giornata per la parte centrale: base.html, period_box.html, shared_period, dashboard_prefs/dashboard, CSS (circa 130 righe nuove e 70 tolte), main.js (circa 30 righe).
- Un giorno per lo spostamento meccanico in circa 50 template di pagina più 6 partial (47 hanno oggi `topbar_actions`, 52 disegnano schede, in gran parte gli stessi), e per i casi particolari: Dashboard, Previsioni, Promemoria, Report, Panoramica finanziaria, Transazioni.
- Mezza giornata per test (3 da adattare e 4 nuovi), design_audit, documenti, traduzioni e prove a schermo sul server demo a 1440, 992 e 375 px nei due temi.
- A parte, se approvato, Transazioni › Investimenti con il periodo condiviso: circa 2 ore.

- `app/templates/base.html`: Nell'header restano ☰, ← (visibility al posto di hidden) e titolo con percorso; via `topbar-actions` e lo span della data. In `<main>`, prima di `content` e solo se `not embedded`: `.page-head` con il blocco nuovo `page_tabs` e `.page-actions` con il blocco `topbar_actions` (stesso nome), poi `.period-row` con il blocco nuovo `period_row`. Ognuno si disegna solo se non è vuoto (`self.blocco()|trim`, come già `page_title`). I flash vanno in `.flash-stack` fisso in basso, saltando la categoria 'period'.
- `circa 45 template con schede (dashboard, transactions/*, reports/*, accounting/base, accounts, banking, subscriptions, forecast/index e retirement, lifestyle/budget e goals, deadlines, debt, utilities, data, documents, tax ×5, portfolio ×17) e i partial transactions/_tabs, forecast/_tabs, tax/_tabs, data/_tabs, documents/_tabs, portfolio/_nav`: La chiamata delle schede passa da `content` a `{% block page_tabs %}`. Le variabili create con `{% set %}` dentro `content` (`tab_items` e `link()` del Report, `month_arg` del Budget, `utility_tabs`, `nav_active`, `view_tabs`) salgono in cima al template. La `stat_row` resta prima in `content`.
- `circa 24 template con un periodo (dashboard, transactions/index, flows, investments, reports ×4, accounting ×4, forecast/index, lifestyle/budget, deadlines, subscriptions, portfolio/income, gigs, utilities, tax ×5)`: Il riquadro e gli interruttori del periodo passano da `topbar_actions` a `{% block period_row %}`; `keep` porta view, tab o kind.
- `app/templates/dashboard/index.html`: Via `topbar-menu-btn`, `topbar-tools`, `dash-center`, `dash-presets` e lo script. `period_row` solo se `period_on_page`; `period_box(..., keep={'view': view})`; Confronta (.pill-switch) solo in Panoramica, con view nel link. `edit_controls` in `topbar_actions`.
- `app/services/dashboard_prefs.py, app/routes/dashboard.py`: `PERIOD_VIEWS = {'overview', 'month', 'time', 'wealth'}` con il commento sul perché; la route passa `period_on_page` e `compare_on_page`, e mantiene `view` quando cambia compare.
- `app/templates/partials/period_box.html`: Classi `period-box`, `period-title`, `period-word` al posto di `dash-period-*`. Dopo il riquadro `.period-range` (da `period.range_text()`, o il parametro `range` per choice_box e year_box). Con una sola opzione il valore è scritto. Title del ∞ da `SHARED_PAGES`. Stato «cambiato» da `get_flashed_messages(category_filter=['period'])`. Macro nuova `period_switches(items)`.
- `app/services/shared_period.py`: `Period.range_text(today)`; `SHARED_PAGES` (Dashboard, Transazioni, Entrate, Uscite, Flussi, Report, Budget); in `_share()` `flash(found.label(), 'period')` al posto dell'avviso «Periodo: …».
- `app/templates/forecast/index.html, app/routes/forecast.py`: Via il link «Pensione e FIRE»; scenari con `period_switches` e `tab` nel link; l'orizzonte porta `tab` e il redirect di `remember=1` lo conserva.
- `app/templates/deadlines/index.html`: `choice_box('horizon', ..., keep={'tab': tab})`; le tre azioni del calendario in un `<details>` «Calendario ▾»; «Segna tutti come visti» nell'intestazione del riquadro Promemoria.
- `app/templates/accounting/_compare.html`: `.pill-switch` (`is-active`, `aria-pressed`) al posto di `btn-primary`/`btn-ghost`, dentro `period_row`.
- `app/templates/reports/index.html, summary.html, rhythm.html, year_review.html`: La `report-bar` si scioglie: schede in `page_tabs`, Filtri in `topbar_actions`; i link delle schede senza `year=`.
- `app/templates/transactions/index.html, _register.html`: Il `<details class=tx-manage>` (righe per pagina, colonne, Salva) passa nell'intestazione del riquadro dell'elenco come «Righe e colonne»; Cerca duplicati e Storni restano in `topbar_actions`.
- `app/routes/portfolio_securities.py, app/templates/portfolio/_orders_body.html, transactions/investments.html (se approvato)`: Chiamata da Transazioni, `orders_response` prende start/end da `shared_period.current().bounds()` e il riquadro non mostra Dal/Al; in Portafoglio › Ordini resta tutto com'è. CSV ed Excel portano il periodo.
- `app/templates/banking/index.html, tax/_tabs.html, utilities/index.html, data/_tabs.html, documents/_tabs.html, portfolio/performance.html`: Collegamenti bancari a level=2; la nota del Fisco e il testo delle Bollette sotto la riga del periodo; `section-tabs` e `mb-16` diventano `page-tabs`; gli intervalli 1M…Max a `.pill-switch`.
- `app/static/css/main.css`: Nuove sezioni «Page head» (`.page-head`, `.page-actions` con l'ordine spostato da `.topbar-actions > …`, `.is-compact`, telefono) e «Period row» (`.period-row`, `.period-box`, `.period-range`, `.is-changed`, `.pill-switch`, `:focus-within`, riduci animazioni), più `.flash-stack`. Via `.topbar-menu-btn`, `.topbar-tools`, `.topbar-actions:has(...)`, `.topbar:has(...)`, `.dash-center`, `.dash-presets`, `.dash-period-*`, la regola a 1600 px e il «va a capo» della barra a 768 px.
- `app/static/js/main.js`: `initPageHead()`: un ResizeObserver mette `.is-compact` quando schede e azioni non ci stanno (calcolato prima del primo disegno); `initFlash` lavora sul contenitore in basso; lo stato «cambiato» torna normale dopo 6 s; tasto «p» facoltativo.
- `scripts/design_audit.py`: Contatori con obiettivo 0: `topbar-actions` nell'header, period_box/choice_box/year_box fuori da `period_row`, `tab_bar` fuori da `page_tabs`, `.preset-btn` rimasti.
- `tests/test_dashboard_bar.py, tests/test_period_notice.py, tests/test_pages.py, più test nuovi`: Periodo e Confronta si cercano in `.period-row`; l'avviso diventa lo stato «cambiato»; `<header>` non contiene moduli né pulsanti oltre ☰ e ←. Test nuovi: Futuro e Investimenti senza `.period-row`; in Previsioni e Budget le schede vengono prima della riga dei numeri; cambiare il periodo su «Nel tempo» resta su «Nel tempo»; Promemoria e Previsioni conservano la scheda. Da lanciare a fine sessione.
- `docs/tecnica/DESIGN.md, docs/piano/REDESIGN_SCHERMATE.md, app/translations`: §6.1, §7.1, §13 e registro UI-57…UI-65 con gli aggiornamenti; punto 2 della checklist. Testi nuovi («Cambiato dal link», «in corso», «giorno %(n)s di %(m)s», «Calendario», «Righe e colonne», «Periodo della pagina») con `python scripts/translations.py update` e `compile`.

## Rischi

- Circa 50 template toccati: una chiamata delle schede rimasta in `content` le disegna sotto il periodo o due volte. Rimedio: i contatori di design_audit.py e un test che apre tutte le pagine del menu.
- Ambito dei blocchi Jinja: le variabili create con `{% set %}` dentro `content` non si vedono in `page_tabs` e `period_row`; vanno portate in cima al template. Un errore qui rompe la pagina, non solo l'aspetto.
- base.html disegna due volte i blocchi per sapere se sono vuoti (`|trim`): `period_view()` e `shared_period.current()` girano due volte. Va verificato che il flash 'period' non si consumi al primo passaggio (leggerlo una volta sola nel contesto).
- Nelle schede senza periodo in una sezione che lo ha (Dashboard › Futuro e Investimenti, Bilanci annuali, Pensione e FIRE) il contenuto sale di circa 56 px. Le schede no. È l'effetto chiesto («solo dove serve»), ma si vede: vedi la decisione n. 2.
- Dove il periodo cambia solo la riga dei numeri (Previsioni › Ricorrenti e Metodi, Promemoria › Calendario, Le tue scadenze ed Eventi, Budget › Accantonamenti) la riga c'è per la regola, ma può sembrare di troppo.
- «Come sto» mescola il patrimonio alla fine del periodo con cifre di oggi: sotto la riga del periodo può sembrare tutto del periodo; le etichette vanno controllate. Già oggi «dalla fine del mese scorso» del patrimonio è sbagliato con un periodo passato.
- I messaggi in basso possono coprire per qualche secondo «Primi passi» e le bolle; e un errore in basso si nota meno che in alto (decisione n. 4).
- Pop-up (`embed=1`): la riga delle azioni e quella del periodo vanno disegnate solo fuori dai pop-up, altrimenti compaiono nelle finestre.
- Transazioni ha 7 schede lunghe: anche spostando «Righe e colonne» nel riquadro, sotto i 1280 px Cerca duplicati e Storni diventano icone; le icone vanno scelte bene (↺ è già usata per Ripristina).
- Transazioni › Investimenti con il periodo condiviso: di base si vedono solo le operazioni del periodo e non più tutte; i link salvati con start/end devono continuare a funzionare.
- Spostare la riga dei numeri sotto le schede cambia su cinque pagine un'impaginazione approvata il 21 nov (UI-21).
- Da adattare: tests/test_dashboard_bar.py, tests/test_period_notice.py, tests/test_pages.py; i test live (Playwright) che cercano il periodo nella barra non girano su Windows, quindi un errore si vede tardi.

## Disegni (1440 px)

```
Legenda: ▾ tendina · ∞ periodo condiviso · (i) spiegazione · ━ scheda attiva · ⇄ Confronta · ✎ Modifica · ≡ Gestisci
· [ ] pulsante · ( ) pillola o riquadro · (testo in corsivo tra parentesi) = nota. Menu laterale (260 px) non disegnato.

1) Dashboard › Panoramica — 1440 px
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ←  Dashboard                                                                                     │
│    Home / Dashboard                                                    (a destra niente, sempre) │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Panoramica  Questo mese  Nel tempo  Futuro  Patrimonio  Investimenti   [✎ Modifica] [≡ Gestisci] │
│ ━━━━━━━━━━────────────────────────────────────────────────────────────────────────────────────── │
│ ( ▦ PERIODO ∞ (i) [2026▾]–[2026▾] [Tutto l'anno▾] )  1 gen – 31 dic 2026 · in corso  (⇄ Confronta) │
│                                                                                                  │
│ ! Budget del mese: Ristoranti 108 % (superato). Vedi i budget →                                  │
│ COME STO                                                                                         │
│ ┌──────────────────────────────────┬────────────────────┬────────────────────┬─────────────────┐ │
│ │ PATRIMONIO NETTO al 31 dic       │ RISPARMIO DEL MESE │ LIQUIDITÀ (i)      │ DA SISTEMARE    │ │
│ │ € 184.320          ▁▂▃▅▆         │ 31 %               │ 7,4 mesi           │ 3               │ │
│ │ +€ 2.140 dal mese scorso         │ media 12 mesi 27 % │ ▓▓▓▓▓▓░░ su 6      │ 2 da confermare │ │
│ └──────────────────────────────────┴────────────────────┴────────────────────┴─────────────────┘ │
│ ┌ Entrate e uscite — 2026 (i) ─────────────────────────────────────────────────────────────────┐ │
│ │ ENTRATE € 38.400   USCITE € 29.120   RISPARMIO 24,2 %   PORTAFOGLIO E DEBITI € 61.900        │ │
│ │ ⇄ 2025: € 36.950   ⇄ € 28.310        ⇄ 23,4 %                         (solo con «Confronta») │ │
│ └──────────────────────────────────────────────────────────────────────────────────────────────┘ │
│ › Questo mese                                                                  Tutti i grafici → │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
Questo mese, Nel tempo, Patrimonio: stessa riga, senza «Confronta». Futuro e Investimenti: niente riga del periodo;
schede e azioni restano esattamente lì, il contenuto parte circa 56 px più in alto. Nessun hamburger a nessuna larghezza.

2) Budget › Questo mese — una sola scelta (il mese, condiviso)
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ←  Budget                                                                                        │
│    Home / Stile di vita / Budget                                       (a destra niente, sempre) │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Questo mese  Categorie  Accantonamenti  Storico                                                  │
│ ━━━━━━━━━━━───────────────────────────────────────────────────────────────────────────────────── │
│ ( ▦ PERIODO ∞ (i) [Novembre 2026 ▾] )  1–30 nov 2026 · giorno 28 di 30                           │
│                                                                                                  │
│ ┌────────────────────┬─────────────────┬─────────────────┬───────────────────┬─────────────────┐ │
│ │ SPESO / PREVISTO   │ RIMANE          │ GIORNI DEL MESE │ CATEGORIE SFORATE │ FUORI BUDGET    │ │
│ │ € 1.840            │ € 410           │ 28 / 30         │ 1                 │ € 95            │ │
│ │ su € 2.250 ▓▓▓▓▓░  │ riportati € 40  │ passati         │ Ristoranti        │ senza budget    │ │
│ └────────────────────┴─────────────────┴─────────────────┴───────────────────┴─────────────────┘ │
│ ┌ Ritmo di spesa (i) ──────────────────────────────────────── A questo ritmo chiudi a € 2.010 ┐  │
│ │   ╱‾‾╱‾‾  speso nel mese      - - - ritmo ideale      ····· mese scorso                     │  │
│ └─────────────────────────────────────────────────────────────────────────────────────────────┘  │
│ ┌ Le categorie, dalla più vicina al limite (i) ────────────────────────── [✎ Cambia i budget] ┐  │
│ │ Ristoranti      ▓▓▓▓▓▓▓▓▓▓▓▓|▓▓  € 260 / € 240 · 108 %                                      │  │
│ └─────────────────────────────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
Nessuna azione a destra delle schede. «Il mese in breve», oggi sopra le schede, è sceso sotto il periodo.
Fisco ha la stessa forma: ( ▦ PERIODO (i) [2026 ▾] ), senza ∞, e la nota «Stime…» sotto, come avviso della pagina.

3) Debiti › Panoramica — senza periodo
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ←  Debiti                                                                                        │
│    Home / Debiti                                                       (a destra niente, sempre) │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Panoramica  Debiti  Ammortamento  Strumenti                                     [+ Nuovo debito] │
│ ━━━━━━━━━━────────────────────────────────────────────────────────────────────────────────────── │
│                                                                                                  │
│ ┌──────────────────┬────────────────┬────────────────────┬─────────────────────┬───────────────┐ │
│ │ DEBITO RESIDUO   │ RATE MENSILI   │ RATE / REDDITO     │ INTERESSI NELL'ANNO │ ULTIMA RATA   │ │
│ │ € 96.400 (viola) │ € 780          │ 18,4 %             │ € 1.920             │ 03/2041       │ │
│ │ 3 debiti         │ rate in corso  │ su € 4.240 al mese │ dal piano           │ ai piani      │ │
│ └──────────────────┴────────────────┴────────────────────┴─────────────────────┴───────────────┘ │
│ ┌ Debito residuo nei prossimi anni ─────────────────┐ ┌ Per debito ────────────────────────────┐ │
│ │ ▇▇▆▆▅▅▄▄▃▃▂▂▁  (viola, contratto tratteggiato)    │ │ Mutuo casa        € 88.900             │ │
│ └───────────────────────────────────────────────────┘ └────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
Niente riga del periodo: la riga dei numeri viene 16 px sotto la linea delle schede. «Nuovo debito» è l'unico arancio.
```

## Disegni (375 px)

```
375 px, margine di 16 px. ▣ = icona del calendario (sul telefono sostituisce la parola «Periodo»).

1) Dashboard › Panoramica
┌──────────────────────────────────────┐
│ ☰ ←  Dashboard                       │
│      Home / Dashboard                │
├──────────────────────────────────────┤
│ Panoramica  Questo mese  Nel tem ›   │
│ ━━━━━━━━━━────────────────────────── │
│                              [✎] [≡] │
│ ( ▣ ∞ [2026▾]–[2026▾] [Tutto l'a▾] ) │
│ 1 gen–31 dic 2026      (⇄ Confronta) │
│                                      │
│ COME STO                             │
│ ┌──────────────────────────────────┐ │
│ │ PATRIMONIO NETTO                 │ │
│ │ € 184.320          ▁▂▃▅▆         │ │
│ │ +€ 2.140 dal mese scorso         │ │
│ ├──────────────────────────────────┤ │
│ │ RISPARMIO DEL MESE 31 %          │ │
│ ├──────────────────────────────────┤ │
│ │ LIQUIDITÀ 7,4 mesi  ▓▓▓▓▓░       │ │
│ └──────────────────────────────────┘ │
└──────────────────────────────────────┘

2) Budget › Questo mese
┌──────────────────────────────────────┐
│ ☰ ←  Budget                          │
│      Home / Stile di vita / Budget   │
├──────────────────────────────────────┤
│ Questo mese  Categorie  Accanton ›   │
│ ━━━━━━━━━━━───────────────────────── │
│ ( ▣ ∞ [Novembre 2026          ▾] )   │
│ 1–30 nov 2026 · giorno 28 di 30      │
│                                      │
│ ┌─────────────────┬────────────────┐ │
│ │ SPESO / PREV.   │ RIMANE         │ │
│ │ € 1.840 ▓▓▓▓░   │ € 410          │ │
│ ├─────────────────┼────────────────┤ │
│ │ GIORNI DEL MESE │ SFORATE        │ │
│ │ 28 / 30         │ 1 Ristoranti   │ │
│ └─────────────────┴────────────────┘ │
│ ┌ Ritmo di spesa (i) ──────────────┐ │
│ │ ╱‾‾╱‾‾ speso  - - ideale         │ │
│ └──────────────────────────────────┘ │
└──────────────────────────────────────┘

3) Debiti › Panoramica
┌──────────────────────────────────────┐
│ ☰ ←  Debiti                          │
│      Home / Debiti                   │
├──────────────────────────────────────┤
│ Panoramica  Debiti  Ammortamen ›     │
│ ━━━━━━━━━━────────────────────────── │
│                     [+ Nuovo debito] │
│                                      │
│ ┌─────────────────┬────────────────┐ │
│ │ DEBITO RESIDUO  │ RATE MENSILI   │ │
│ │ € 96.400        │ € 780          │ │
│ ├─────────────────┼────────────────┤ │
│ │ RATE / REDDITO  │ INTERESSI ANNO │ │
│ │ 18,4 %          │ € 1.920        │ │
│ └─────────────────┴────────────────┘ │
│ ┌ Debito residuo nei prossimi… ────┐ │
│ │ ▇▆▅▄▃▂▁ (viola)                  │ │
│ └──────────────────────────────────┘ │
└──────────────────────────────────────┘
Sul telefono la barra in alto non va più a capo. Le schede scorrono di lato. Le azioni hanno una riga loro
sotto la linea delle schede, a destra: solo icone (il nome nel title e in aria-label), tranne l'arancio, che
tiene il nome. La riga del periodo va su due righe: il riquadro a tutta larghezza, poi date e interruttori.
```

## Il chip del periodo (redesign scelto il 28 nov 2026, realizzato lo stesso giorno)

Scelte dell'utente: chip con pannello; scala a segmenti per gli orizzonti da oggi; nomi brevi di oggi («4Q26», «2H26»).

### Idea

La riga resta dov'è: sotto le schede, solo dove il periodo conta, e scorre con la pagina. Le tre tendine diventano un solo chip a capsula con ‹ e › attaccati, che spostano il periodo di una sua unità con un clic (mese, trimestre, semestre, anno, oppure l'intervallo intero di anni). Il centro del chip apre un pannello calmo: cinque scelte rapide del calendario (non sono preset), poi l'anno con le sue frecce, che non ricaricano niente, poi una griglia compatta in cui ogni riga è un trimestre («T1 │ gen feb mar») e sotto «1° sem · 2° sem · Tutto il 2026». In fondo, chiuso, «Più anni». La parola PERIODO, la (i) e l'arancio della ∞ escono dalla riga. Gli orizzonti da oggi (Promemoria, Ricorrenti, Previsioni, Crescita) usano invece una scala a segmenti, così si cambiano con 1 clic.

### Anatomia

Riga .period-row: è quella di oggi (flex, a capo, gap var(--space-2) var(--space-3)); min-height passa da 40 a 44 px. Da sinistra a destra:

1. CHIP .period-chip (div role=group, aria-label «Periodo della pagina»). Alto 36 px, radius 999px, fondo --clr-bg-card, bordo 1px --clr-border, ombra --shadow-sm.
  a) ‹ .period-step: un <a href> calcolato dal server, 34×36 px, bi-chevron-left 14 px in --clr-text-muted. Al passaggio del mouse fondo --clr-bg-input e icona --clr-text-primary. aria-label e title dicono la meta: «Periodo precedente: Ottobre 2026». Spento (aria-disabled, opacità .35, niente href) al primo anno di years() e con «Ultimi 12 mesi»; il title spiega perché («Gli ultimi 12 mesi arrivano sempre a oggi»).
  b) Separatore 1×20 px in --clr-border-light.
  c) CENTRO .period-trigger: il <summary> di <details class=period-picker>, con aria-haspopup=dialog. Padding 0 14px. Icona bi-calendar3 15 px --clr-text-muted, poi l'etichetta in --font-size-sm, peso 600, --clr-text-primary, cifre tabellari, poi bi-chevron-down 11 px --clr-text-muted, che ruota di 180° quando il pannello è aperto. min-width 11.5em e testo centrato, così › resta fermo e si può cliccare più volte nello stesso punto. Le etichette vengono dalla nuova Period.title(): «Novembre 2026», «4° trimestre 2026», «2° semestre 2026», «2026», «2024 – 2026», «Ultimi 12 mesi». label() resta per lo stato «cambiato».
  d) Separatore e ›, speculari ad a) e b). › si spegne oltre l'anno prossimo, l'ultimo di years().
  Stati del chip: passaggio del mouse sul centro → bordo --clr-primary. Aperto → bordo --clr-primary e alone 0 0 0 3px var(--clr-primary-light). Fuoco da tastiera → contorno 2px --clr-primary staccato di 2px su ciascun pezzo. Cambiato da un link (UI-61, invariato) → bordo --clr-primary e «Periodo: … · cambiato dal link» per 6 s. In caricamento (dopo un clic, fino alla nuova pagina) → opacità .6 e cursor progress, così un secondo clic non sembra perso.
2. DATE .period-range: invariate (12 px, --clr-text-secondary, cifre tabellari, nowrap), «1–30 nov 2026». Il «· in corso» diventa un'etichetta .period-tag: 11 px, fondo --clr-neutral-bg, testo --clr-neutral, radius 999px, padding 1px 7px. È neutra: niente verde, che nell'app vuol dire contanti o positivo, e niente arancio. Il Budget aggiunge «· giorno 28 di 30».
3. ∞ .period-shared: 13 px, passa da --clr-primary a --clr-text-muted, role=img, con il title completo di oggi. Compare solo nei periodi condivisi.
4. TORNA A OGGI .period-today: link di testo, 12 px, --clr-text-secondary, sottolineato al passaggio del mouse: «↺ Torna a novembre» o «↺ Torna al 2026». C'è solo quando il periodo non contiene oggi e porta al periodo della stessa unità che contiene oggi.
5. INTERRUTTORI: margin-left:auto, period_switches/.pill-switch invariati (Confronta, Confronta con il 2025, Prudente · Base · Ottimista), alti 32 px per allinearsi al chip.

PANNELLO .period-pop: un <form method=GET> con i keep, year e year_to nascosti. Sta 6 px sotto il chip, allineato al suo bordo sinistro (a destra se non c'è spazio). Largo 320 px, padding 16 px, fondo --clr-bg-card, bordo --clr-border, radius --border-radius, ombra --shadow-lg, z-index 60 come .tx-manage-pop. Dall'alto:
  - Scelte rapide: link .pill-switch da 28 px che vanno a capo: Questo mese · Mese scorso · Quest'anno · Anno scorso · Ultimi 12 mesi. Quella uguale al periodo attuale è is-active.
  - Linea 1px --clr-border-light.
  - Testata «‹ 2026 ›»: 15 px peso 600, frecce ghost da 28 px; cambiano solo l'anno nascosto e le marcature della griglia.
  - Griglia .period-grid (role=grid): 4 righe, una per trimestre. Ogni riga ha l'intestazione «T1» a sinistra (44 px, 12 px peso 600, un <button name=part value=Q1>, con «gen–mar» nel title) e 3 celle mese «gen feb mar» (36 px, 13 px, --clr-text-secondary, radius --border-radius-sm). Sotto, una riga di 3 celle «1° sem · 2° sem · Tutto il 2026».
  - Stati delle celle: passaggio del mouse → bordo --clr-primary. Scelta → fondo --clr-primary-light, testo --clr-primary, peso 600, aria-current. Celle che contengono la scelta (T4, 2° sem e Tutto il 2026 quando è scelto novembre) → --clr-text-primary in peso 600, senza fondo. Mese di oggi → un punto da 4 px --clr-text-muted sotto. Mesi futuri → --clr-text-muted, ma si possono scegliere.
  - «▸ Più anni»: un <details> da 13 px; dentro «Dal ‹ 2024 › Al ‹ 2026 ›» e «Mostra 2024 – 2026» in btn-sm secondario, non arancio pieno.
  - Piede: 12 px --clr-text-muted, «∞ Vale anche per Dashboard, Transazioni, Entrate, Uscite, Flussi, Report e Budget». Prende il posto della (i).

SCALA .period-scale (solo per gli orizzonti da oggi e le durate all'indietro). «Prossimi» o «Ultimi» in 12 px --clr-text-muted, poi un binario alto 32 px (radius 999px, fondo --clr-bg-input, bordo --clr-border, padding 2px) con segmenti <a> da 28 px in 13 px --clr-text-secondary. Il segmento acceso ha fondo --clr-primary-light e testo --clr-primary, come .pill-switch.is-active (UI-64). role=radiogroup, ←/→ fra i segmenti.

### Interazione

Ogni controllo che ricarica è un link GET (‹, ›, scelte rapide, segmenti, «Torna a…») o un pulsante del form del pannello (celle, T1…T4, semestri, «Tutto il», «Mostra»), con keep (view, tab, kind) più year, year_to e part. Ogni clic carica una volta la stessa pagina e la stessa scheda, e il periodo condiviso si salva come oggi (_share). Senza JS funziona tutto tranne le frecce dell'anno nel pannello.

- Periodo precedente o successivo: 1 clic su ‹ o ›, con Period.shift(±1) tramite shift_month, che passa anche l'anno (dic 2026 › gen 2027, T4 › T1). Un intervallo di anni scorre intero (2024–2026 → 2025–2027). Tastiera: ←/→ con il fuoco sul chip.
- Cambiare anno tenendo la parte: con un anno intero bastano ‹ › (1 clic). Altrimenti PagSu/PagGiù sul chip (T2 2026 → T2 2025, 1 tasto), oppure centro → ‹ › della testata (senza ricaricare) → cella: 3 clic, 1 ricarica. «Quest'anno» e «Anno scorso»: 2 clic.
- Cambiare mese: centro → mese: 2 clic, 1 ricarica. Il pannello si apre sull'anno del periodo.
- Trimestre o semestre: centro → «T3» o «2° sem»: 2 clic.
- Questo mese, ultimi 12 mesi: 2 clic dal pannello. Da un periodo lontano, 1 clic su «↺ Torna a novembre» (stessa unità di oggi).
- Più anni: centro → «Più anni» → frecce Dal e Al (senza ricaricare) → «Mostra». Se Dal è dopo Al si scambiano da soli, come fa già clean().
- Chiusura: Esc, un clic fuori o la scelta stessa; il fuoco torna sul centro. Nella griglia c'è il roving tabindex (frecce, Home/End, PagSu/PagGiù per l'anno, Invio per scegliere). Sul centro, Invio, Spazio e Alt+↓ aprono il pannello. Tasto globale «p» fuori dai campi: porta in vista la riga e apre il pannello. Niente [ ] (sulla tastiera italiana vogliono AltGr). Il tasto «n» oggi esiste solo nel registro di Transazioni (_register_js.html:222), non in tutta l'app.
- Pagine a scelta unica: sulle sequenze nel tempo, ‹ › vanno all'opzione vicina nell'elenco; sulle scale, 1 clic su un segmento (e Previsioni la ricorda come oggi, remember=1).
- Cosa si ricarica: solo la scelta finale. Facoltativo: un prefetch di ‹ e › al passaggio del mouse (<link rel=prefetch>), così il passo sembra immediato.

### Pagine con una sola scelta

Regola unica in choice_box(kind='auto'). Opzioni che sono una serie nel tempo (anni, mesi, fine mese, Bollette): il chip con ‹ ›. Durate da oggi o all'indietro (al massimo 6): la scala a segmenti. Un'opzione sola: il valore scritto (.period-only, come oggi). Niente più tendine native.

- FISCO (le sue schede tramite year_select.html), REPORT (Riepilogo, Ritmo, Bilancio dell'anno), RENDITE, LAVORETTI, CONTO ECONOMICO, FLUSSO DI CASSA (year_box): «( ‹ │ ▦ 2026 ▾ │ › )  1 gen – 31 dic 2026 {in corso}». Il pannello è stretto (240 px): in cima «Quest'anno» e «Anno scorso», poi gli anni offerti in 3 colonne, quello scelto in arancio chiaro e quello di oggi con il punto. In Report, ∞ dopo le date. La nota «Stime…» di Fisco resta sotto, come avviso. Lavoretti con un anno solo: «2026» scritto, senza frecce.
- BUDGET (mese condiviso): «( ‹ │ ▦ Novembre 2026 ▾ │ › )  1–30 nov 2026 · giorno 28 di 30 {in corso} ∞». Nel pannello: «Questo mese · Mese scorso», la testata «‹ 2026 ›» e la griglia dei mesi senza T1…T4 né semestri; i mesi fuori da month_choices sono spenti. ‹ › spostano di un mese e cambiano anche il periodo condiviso (part=Mxx). Su un mese passato compare «↺ Torna a novembre».
- PROMEMORIA, RICORRENTI, PREVISIONI (orizzonte da oggi): «Prossimi ( 30 g │[60 g]│ 3 mesi │ 6 mesi │ 1 anno )  da oggi al 27 gen 2027», senza ‹ ›, perché un orizzonte non ha un prima e un dopo. Si cambia con 1 clic. In Previsioni ci sono le sue durate e gli scenari a destra.
- CRESCITA: «Ultimi ( 3 │ 6 │[12]│ 24 │ 36 │ 60 mesi )», con le opzioni che ha oggi.
- STATO PATRIMONIALE (data): «( ‹ │ ▦ Al 31 ott 2026 ▾ │ › )», senza date accanto. ‹ › vanno alla fine del mese prima o dopo, e l'ultimo passo di › è «Ad oggi». Nel pannello: «Oggi · Fine mese scorso · Fine anno scorso», poi «‹ 2026 ›» e i 12 mesi sotto il titolo «Fine mese». «Confronta con il 2025» resta a destra.
- BOLLETTE: il chip con ‹ ›, che scorrono «Ultimi 12 mesi → Anno 2025 → Anno 2024»; con un'opzione sola, il valore scritto.
- SALDO DI UN CONTO (testata del riquadro, UI-62): la scala piccola .period-scale.is-small, alta 26 px, «3 · 6 · 12 · 24 mesi», senza pannello, così l'overflow della testata non la taglia.

### Telefono

576 px e meno (375 px, margine di 16 px, niente scorrimento laterale):
- Riga 1: il chip a sinistra, flessibile, alto 40 px, con ‹ e › da 44×40 px. Il centro usa Period.title(short=True): «Nov 2026», «T4 2026», «S2 2026», «2024–26», «Ult. 12 mesi»; il nome intero resta nell'aria-label. A destra Confronta diventa solo l'icona ⇄ (36 px, il nome nell'aria-label). Gli scenari di Previsioni vanno nella riga 2.
- Riga 2 (12 px): date, {in corso}, ∞ e «↺ Torna a…». Se non ci stanno, va a capo «Torna a…», mai le date. Le righe sono sempre due, fisse: la pillola non va più a capo dove capita.
- Il pannello diventa un foglio dal basso: <dialog>, fisso in basso a tutta larghezza, radius 20 px solo in alto, maniglia 36×4 px --clr-border, al massimo l'85vh, padding-bottom env(safe-area-inset-bottom), velo --clr-bg-app al 60 %. z-index 500, sopra .flash-stack (450) e le bolle. La pagina sotto non scorre. Le scelte rapide scorrono di lato su una riga; la griglia a righe-trimestre ha celle da 44 px; sotto c'è «Più anni». Si chiude toccando il velo, trascinando la maniglia o con Esc.
- Le scale degli orizzonti stanno su una riga (5 segmenti, 343 px), con le etichette corte «30g · 60g · 3m · 6m · 1a» sotto 360 px.
- Da 577 a 992 px: il chip intero, con date e interruttori accanto se ci stanno, altrimenti sotto. Il pannello resta un pannello, allineato a destra se il chip è vicino al bordo.

### Disegni

```
Legenda: ( ) capsula · │ separatore · ▦ calendario · ▾/▴ pannello chiuso/aperto · {in corso} etichetta grigia · ∞ condiviso · [x] acceso in arancio chiaro · ━ scheda attiva

1) DASHBOARD › Panoramica, 1440 px (contenuto circa 1150 px)
 Panoramica   Questo mese   Nel tempo   Patrimonio   Futuro   Investimenti                           [✎ Modifica] [≡ Gestisci]
 ━━━━━━━━━━────────────────────────────────────────────────────────────────────────────────────────────────────────────────
 ( ‹ │ ▦      2026      ▾ │ › )   1 gen – 31 dic 2026 {in corso} ∞                                              (⇄ Confronta)

   lo stesso su un periodo passato:
 ( ‹ │ ▦   Marzo 2025   ▾ │ › )   1–31 mar 2025 ∞   ↺ Torna a novembre                                          (⇄ Confronta)

2) BUDGET › Questo mese, 1440 px
 Questo mese   Categorie   Accantonamenti   Storico                                                          [+ Nuovo budget]
 ━━━━━━━━━━━───────────────────────────────────────────────────────────────────────────────────────────────────────────────
 ( ‹ │ ▦ Novembre 2026  ▾ │ › )   1–30 nov 2026 · giorno 28 di 30 {in corso} ∞

3) PROMEMORIA › Prossimi, 1440 px (orizzonte: scala, niente frecce)
 Prossimi   Calendario   Le tue scadenze   Eventi                                   [Calendario ▾] [✎ Modifica] [+ Nuovo promemoria]
 ━━━━━━━━──────────────────────────────────────────────────────────────────────────────────────────────────────────────────
 Prossimi ( 30 g │[60 g]│ 3 mesi │ 6 mesi │ 1 anno )   da oggi al 27 gen 2027

4) STATO APERTO (Dashboard, periodo = Novembre 2026)
 ( ‹ │ ▦ Novembre 2026  ▴ │ › )   1–30 nov 2026 {in corso} ∞                                                 (⇄ Confronta)
 ┌────────────────────────────────────────┐
 │ [Questo mese] (Mese scorso) (Quest'anno)│
 │ (Anno scorso) (Ultimi 12 mesi)         │
 │ ────────────────────────────────────── │
 │          ‹       2026       ›          │  ← cambia solo la griglia
 │  T1 │  gen     feb     mar             │
 │  T2 │  apr     mag     giu             │
 │  T3 │  lug     ago     set             │
 │ *T4*│  ott   [ nov ]   dic             │  ← nov scelto; *T4* = contiene la scelta; • sotto nov = oggi
 │ ────────────────────────────────────── │
 │  1° sem   *2° sem*   *Tutto il 2026*   │
 │ ────────────────────────────────────── │
 │ ▸ Più anni                             │
 │ ∞ Vale anche per Dashboard, Transazioni,│
 │   Entrate, Uscite, Flussi, Report, Budget│
 └────────────────────────────────────────┘

5) 375 px, Dashboard
 ( ‹ │ ▦ Nov 2026 ▾ │ › )            (⇄)
 1–30 nov 2026 {in corso} ∞
```

### Realizzato (28 nov 2026)

Fatto: chip con ‹ › (link calcolati dal server, `Period.shift`), pannello con le 5 scelte rapide, anno con frecce solo in JS, griglia «Q1 │ gen feb mar», «1° sem · 2° sem · Tutto il 2026», «Più anni» (Dal/Al con Applica), nota ∞ in fondo; date, etichetta grigia «in corso», ∞ grigio e «Torna a…» dopo il chip; choice_box(kind='steps'|'scale'|'auto'): chip con elenco per anni, mesi del Budget, date dello Stato patrimoniale e Bollette, scala a segmenti per Promemoria, Ricorrenti, Previsioni, Crescita e (piccola) Saldo del conto; ←/→ sul chip e sulla scala, Esc e clic fuori. Etichette: «4Q26», «2H26», «Novembre 2026» (sul telefono «Nov 2026»).
Non fatto allora (rimandato), fatto il 29 nov 2026: vedi sotto.

### Realizzato (29 nov 2026): le parti rimandate

- Telefono (≤ 576 px): il pannello è un foglio dal basso, fisso a tutta larghezza, al massimo l'85vh e con lo scorrimento dentro,
  angoli in alto da 20 px (--border-radius-lg), maniglia 36×4 px, titolo «Scegli il periodo» con ✕, padding in basso con la safe area.
  Dietro, il velo .period-scrim con il colore nuovo --clr-scrim (chiaro e scuro in theme.css), z-index 499/500 sopra .flash-stack.
  La pagina non scorre (html.no-scroll), il pannello ha aria-modal; si chiude con ✕, toccando il velo o con Esc, e il fuoco torna sul
  centro del chip; Tab e Maiusc+Tab restano dentro il foglio. Voci alte almeno 44 px (scelte rapide su una riga che scorre di lato,
  celle, frecce dell'anno, «Più anni», Applica); la griglia resta a righe di trimestre (4 righe × 3 mesi). Con «riduci movimento»
  niente animazione. È ancora un <details>, non un <dialog>: stesso markup su desktop e telefono, cambia solo il CSS.
- Budget: «1–30 nov 2026 · giorno 28 di 30 {in corso} ∞», solo nel mese di oggi (shared_period.month_day_text, testo nuovo
  «giorno %(day)s di %(days)s», senza plurali).
- Tastiera: nella griglia un solo punto di Tab (la scelta, altrimenti oggi): frecce fra mesi e intestazioni T1…T4 (dalla riga dei mesi
  a quella dei semestri per colonna), Home/Fine ai capi della riga, PagSu/PagGiù cambiano l'anno mostrato tenendo il fuoco, Invio e
  Spazio scelgono (Spazio vale in tutto il pannello). Sul chip chiuso PagSu/PagGiù vanno alla stessa parte un anno prima o dopo
  (T2 2026 → T2 2025: nav year_before/year_after, nei limiti di years(); sulle pagine con un elenco solo, l'opzione vicina come ‹ ›).
  Il tasto «p» fuori dai campi (niente Ctrl/Alt/Meta, non in input, textarea, select o contenteditable, non con una finestra aperta)
  porta in vista la riga del periodo e apre il pannello sulla scelta attuale (su una scala: il segmento acceso); il title del centro
  dice «(P)» e c'è aria-keyshortcuts.
- Stato patrimoniale: nel pannello «Oggi · Fine mese scorso · Fine anno scorso» (solo quando le date sono fra quelle offerte, e una
  volta sola: a gennaio la fine del mese scorso è la fine dell'anno scorso), poi i mesi («Ott 2026», «Set 2026»…, nel title la data
  intera) sotto il titolo «Fine mese». choice_box ha i parametri quick, heading e listed.
- «Più anni»: «‹ 2024 › – ‹ 2026 ›» con due piccoli passi al posto dei campi numerici, nei limiti di years() e il secondo mai prima del
  primo (le frecce si spengono), poi Applica. Gli anni viaggiano in campi nascosti: senza JS si applica l'intervallo mostrato.
- Prefetch di ‹ ›: al passaggio del mouse o con il fuoco, una volta per indirizzo, un <link rel=prefetch> (non con «risparmio dati»).
  Una pagina caricata in anticipo non salva il periodo condiviso (shared_period.prefetched: Sec-Purpose, Purpose o X-Moz «prefetch»)
  e non mostra avvisi; la riga è marcata data-period-unshared e, quando la pagina si apre davvero, main.js la chiede di nuovo con una
  HEAD, che salva il periodo come una visita.
- Revisione (29 nov 2026): un solo pannello aperto alla volta (anche quando lo apre «p»); passando sopra o sotto i 576 px con il
  pannello aperto, il pannello si chiude (niente popover bloccato come un foglio, né foglio senza blocco); ✕ e il velo ascoltano il
  clic su se stessi (iOS non manda al documento il clic di un <div> semplice); tornando alla pagina dalla cronologia il pannello è
  chiuso; i passi di «Più anni» si ridisegnano dai campi nascosti (il browser può ripristinarli); le scelte rapide dello Stato
  patrimoniale non dipendono dalla data dell'indirizzo; sul telefono la riga delle scelte rapide lascia spazio all'anello del fuoco;
  il foglio è alto al massimo l'85 % dell'altezza visibile (85dvh, con 85vh per i browser che non lo conoscono), senza le barre del
  browser del telefono.

Non fatto: chiudere il foglio trascinando la maniglia (resta solo un segno); le etichette corte delle scale sotto 360 px; Confronta
come sola icona sul telefono. Da provare a schermo nel webview dell'app desktop e con un lettore di schermo.

### Lavoro

Circa 1,5 giorni. Gli indirizzi (year, year_to, part) e i nomi delle macro non cambiano, quindi i template che chiamano period_box e year_box restano uguali.
1) app/services/shared_period.py (circa 80 righe, 0,3 g): Period.unit (month, quarter, half, year, years, last12); Period.shift(n), con shift_month, che fa scorrere intero un intervallo di anni e dà None con LAST_12; Period.contains(today); Period.title(short=False); quick_choices(today), che restituisce 5 coppie (etichetta, Period); neighbors(period, years) e home(period, today). days_text deve dare «in corso» a parte, per esempio range_parts() → (testo, in_corso), perché diventi l'etichetta grigia. part_choices si può togliere: oggi la usano app/web/context.py:88 e app/routes/dashboard.py:274, che passeranno invece un dizionario nav.
2) Un global Jinja period_url(period, keep), in app/web/context.py.
3) app/templates/partials/period_box.html, riscritto (circa 150 righe): period_box disegna chip, pannello, date, tag, ∞ e «Torna a…»; choice_box(kind='auto'|'step'|'scale'), con i vicini presi dagli indici dell'elenco; year_box usa il chip. Il commento su dash-year va tolto: nessuno script lo legge. I template con le durate passano kind='scale' (circa 5 righe): deadlines/index.html, subscriptions/index.html, forecast/index.html, accounting/growth.html, accounts/detail.html (is-small).
4) app/static/css/main.css (circa 130 righe nuove, circa 25 tolte): .period-chip, .period-step, .period-trigger, .period-pop, .period-grid, .period-cell, .period-tag, .period-today, .period-scale (anche .is-small), il foglio sotto 576 px, gli stati is-changed e is-loading. Da togliere: .dash-period-box, .dash-period-title e .dash-period-word (righe 2042-2046, 2274, 2660, 2665, 2677-2678, 3065). .period-shared (riga 2566) passa a --clr-text-muted. theme.css non cambia: nessun colore nuovo.
5) app/static/js/main.js (circa 90 righe), initPeriodPicker(): Esc e clic fuori, ritorno del fuoco, frecce dell'anno che riscrivono year e le marcature, roving tabindex, ←/→ e PagSu/PagGiù sul chip, il tasto «p», il <dialog> del foglio con lo scorrimento bloccato, lo stato di caricamento e il prefetch facoltativo.
6) Test (0,3 g): tests/test_dashboard_bar.py e tests/test_register_tools.py cercano dash-period-box e le tendine, vanno adattati; test_period_notice.py va controllato. Test nuovi per shift, title, contains, quick_choices, neighbors e home (fine anno, intervalli, last12, limiti di years()), necessari perché untested_functions dia 0. Gli script in scripts/live non usano le tendine (verificato con grep). Prova a schermo con scripts/demo_server.py a 1440, 992 e 375 px, nei due temi.
7) Traduzioni (python scripts/translations.py update e compile): «Periodo precedente: %(label)s», «Torna a %(label)s», Più anni, «Mostra %(label)s», Questo mese, Mese scorso, Quest'anno, Anno scorso, i nomi dei trimestri e dei semestri, le forme brevi, Prossimi, Ultimi.
8) Documenti: in docs/tecnica/DESIGN.md la voce UI-66 «Chip del periodo» (aggiorna UI-58 e precisa UI-64 per la scala), più il §6.1 e la checklist; in docs/piano/PERIODO_NELLA_PAGINA.md le sezioni «La riga del periodo» e «Tastiera».

### Rischi

- Ogni passo ricarica ancora la pagina: chi scorre 6 mesi ricarica 6 volte. Il prefetch al passaggio del mouse e la griglia (2 clic per qualunque mese) lo attenuano, ma un cambio senza ricarica sarebbe un lavoro pagina per pagina.
- Con «Ultimi 12 mesi» ‹ › sono spenti, perché clean() lo ancora sempre a oggi (shared_period.py:92-94), e questo può sembrare un difetto. Per farli scorrere bisogna estendere il modello (decisione aperta).
- Le tendine native davano l'accessibilità gratis: il pannello va fatto bene (dialog, grid, roving tabindex, ritorno del fuoco, aria-current) e provato con un lettore di schermo (design:accessibility-review).
- Le frecce cambiano anche il periodo condiviso: un clic su › nel Budget sposta il mese anche in Dashboard e Transazioni. Succede già oggi, ma un gesto così rapido può sorprendere di più.
- La larghezza minima del centro (11.5em) va misurata con le etichette più lunghe («4° trimestre 2026», «Al 31 ott 2026», l'inglese «2nd quarter 2026»), altrimenti › si sposta lo stesso.
- Il pannello dentro <details> può essere tagliato da un contenitore con overflow nascosto: per questo nelle testate dei riquadri si usa la scala piccola senza pannello.
- Sul telefono il foglio deve stare sopra .flash-stack (z-index 450) e le bolle, bloccare lo scorrimento e rispettare la safe area; va provato anche nel webview dell'app desktop.
- «Più anni» chiuso costa 2-3 clic in più a chi confronta gli anni: è voluto, perché si usa poco, ma va scritto nel registro.
- Le cinque scelte rapide del pannello non devono sembrare i preset tolti con UI-56: sono fisse e calcolate su oggi, senza «salva» né nomi.

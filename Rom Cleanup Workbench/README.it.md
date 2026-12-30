<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

<h1 align="center">Rom Cleanup Workbench</h1>

<h3 align="center"><em>Clean up once, scrape once, export everywhere.</em></h3>

[English](README.md) · [Deutsch](README.de.md) · **Italiano** · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

Trasforma più raccolte di ROM in un'unica copia pulita, la copia master, e questa nella versione giusta per ogni dispositivo. Di che cosa si tratta, con il percorso in un'immagine: [pagina iniziale del progetto](../README.md) (in inglese).

> **Versione beta:** Il programma legge soltanto le tue raccolte, ma è ancora in fase di test. Tieni quindi un backup e controlla un'esportazione prima di farci affidamento.

**In questa pagina:** [Installazione](#installazione) · [Primi passi](#primi-passi) · [Che cosa sa fare il programma](#che-cosa-sa-fare-il-programma) · [Sistemi di destinazione](#sistemi-di-destinazione) · [Tasti importanti](#tasti-importanti) · [Aiuto](#aiuto)

**Per approfondire:** tutorial ([PDF](<docs/Rom Cleanup Workbench - Tutorial (Italiano).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Italiano).docx>)) · guida per l'utente ([PDF](<docs/Rom Cleanup Workbench - Guida utente.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guida utente.docx>)) · [Scheda rapida](docs/cheat-sheet.it.pdf) · [riferimento](docs/reference.md) con tutte le regole, i tasti e le impostazioni (in inglese)

## Installazione

I pacchetti pronti si trovano nell'[ultima release](https://github.com/arved9926/rom-cleanup-workbench/releases/latest) sotto **Assets**. Python non serve. `<Version>` sta per il numero, per esempio `0.55.1`.

### Windows

1. Scarica `RomCleanupWorkbench-<Version>-Setup.exe` e fai doppio clic.
2. La prima volta Windows avvisa, perché il programma non è firmato: **Ulteriori informazioni**, poi **Esegui comunque**.
3. Avvia Rom Cleanup Workbench dal menu Start.

Non servono diritti di amministratore. Funziona anche senza setup: decomprimi `RomCleanupWorkbench-<Version>.zip` e avvia `RomCleanupWorkbench.exe`.

### Linux

L'AppImage è un solo file e funziona sui PC x86_64, con le distribuzioni più diffuse dal 2022 circa in poi ([quali esattamente](docs/reference.md#installation), in inglese). Contiene sia la finestra sia la versione per terminale. Metti il file in una cartella in cui può restare, apri lì un terminale e avvialo, qui per la versione 0.55.1:

```bash
chmod +x RomCleanupWorkbench-0.55.1-x86_64.AppImage
./RomCleanupWorkbench-0.55.1-x86_64.AppImage
```

Al primo avvio il programma chiede se deve aggiungersi al menu del desktop.

Via SSH la versione per terminale si avvia da sola, altrimenti con `--tui`.

### Docker su un NAS

Su un NAS la versione per terminale gira in un container che crei dal codice sorgente. ScreenScraper.fr al momento non è supportato nel container, perché l'accesso necessario è contenuto solo nei pacchetti pronti. I passi sono nella [guida utente](<docs/Rom Cleanup Workbench - Guida utente.pdf>), sezione 6.3, e nel [riferimento](docs/reference.md#docker-for-example-on-a-synology) (in inglese).

### Nuova versione

Su Windows esegui il nuovo setup, su Linux avvia una volta il nuovo file: la voce di menu si aggiorna da sola. Impostazioni e repository di giochi restano.

## Primi passi

Il modo migliore per conoscere il programma è il **tutorial**: la voce `Rom Cleanup Workbench - Tutorial` del menu Start (su Linux `--tutorial`) crea raccolte di prova con giochi inventati. Poi con i tuoi giochi:

1. **Aprire:** Scegli la cartella con le tue cartelle di piattaforma (`nes`, `snes`, `psx` …). Nella stessa pagina decidi dove va il *repository di giochi*; tutto ciò che il programma scrive finisce lì.
2. **Includere altre raccolte:** con `Includi altre collezioni...`, per esempio la scheda di un dispositivo.
3. **Scansionare:** con `Scansiona ▾` → `Tutte`. La prima volta è la più lunga; poi il programma legge solo ciò che è nuovo o modificato.
4. **Controllare:** `Enter` apre una piattaforma e mostra che cosa viene scartato. `k` mantiene un gioco, `x` lo scarta.
5. **Creare la copia master:** `F12`. Le tue raccolte restano invariate.
6. **Scaricare immagini e descrizioni:** `g` mostra la copia master; lì fai clic su `Scraping...`. Poi `F12` porta i nuovi dati nella copia master.
7. **Esportare:** Nella terza pagina, `Dispositivi` (`b`), crea un dispositivo con `Nuovo dispositivo` e fai clic su `Aggiorna`. La preparazione dell'esportazione mostra prima che cosa viene copiato e quanto spazio occorre.

## Che cosa sa fare il programma

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/overview-it-dark.jpg">
  <img src="docs/logo/overview-it.jpg" alt="La strada in un colpo d'occhio: più raccolte si riuniscono in una vista; da questa il programma crea una copia master e dalla copia master una versione per ogni piattaforma di destinazione">
</picture>

### Giochi doppi

- Riconosce lo stesso gioco nonostante grafie diverse: `Pac-Man` e `Pac Man`, `Final Fantasy VII` e `Final Fantasy 7`, `The Simpsons` e `Simpsons, The`.
- Sceglie in base a regione, lingua e numero di versione. La priorità la decidi tu; quella predefinita è USA > Europa > senza regione > Giappone > Beta. La versione 2.1 di un gioco vince sulla versione 1.0.
- Se vuoi, scarta anche i file con certe parole nel nome, come `Hack`, `Chinese` o `Proto`, e con essi a volte un gioco intero.
- Ciò che va insieme resta insieme: più dischi di un gioco, oppure `.cue` e `.bin`.

### Copia master

- Le piattaforme che si trovano in più cartelle (`genesis` e `megadrive`) finiscono in una sola.
- Le informazioni sui giochi e i media di più raccolte si completano a vicenda.
- Un'altra esecuzione copia solo ciò che è nuovo o modificato.

### Immagini e descrizioni

- **ScreenScraper.fr:** Ti serve un account tuo, gratuito, presso il fornitore; inseriscilo in `Impostazioni...` → `ScreenScraper...`. Vengono riempite solo le lacune, i tuoi dati restano. Puoi fermarti in qualsiasi momento, continuare più tardi e annullare tutto.
- **Altre fonti di scraping** al momento non sono supportate. In quel caso punta un tuo scraper, come Skraper o ARRM, sulla cartella `Golden Copy`. Il prossimo `F12` riprende ciò che ha aggiunto lì.

### I tuoi dispositivi

- Ognuno dei tuoi dispositivi, cioè una scheda o una console, ha regole proprie su che cosa riceve dalla copia master: per piattaforma, genere, anno della console, stelle o dimensione massima, per esempio *console prima del 2000, genere avventura, almeno 3 stelle, al massimo 32 GB*.
- La pagina `Dispositivi` mostra per ogni dispositivo se è collegato, quanto spazio è libero e che cosa cambia con la prossima esportazione.
- Il programma riconosce una scheda da un identificativo nella cartella `.rcw`, anche con un'altra lettera di unità. Sulla scheda di un altro dispositivo non scrive nulla.
- I file BIOS e i set principali dei cloni arcade vengono inclusi da soli.
- `x` nella copia master blocca un gioco per tutti i dispositivi; `x` tra i giochi di un dispositivo lo lascia fuori solo lì.
- L'esportazione non sovrascrive i salvataggi sul dispositivo.

## Sistemi di destinazione

| Sistema | Nomi delle cartelle | Immagini e informazioni sui giochi |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` e `Media` |
| **RetroPie** | come Batocera, con i nomi propri di RetroPie | `gamelist.xml` e `Media` |
| **muOS** | `snes`, `wsc` | catalogo di muOS: box, anteprima, testo |
| **Onion (Miyoo Mini)** | `FC`, `PS` | un'immagine per gioco in `Imgs`; niente port né ScummVM |
| **Anbernic Linux** (firmware originale) | `SFC`, `MD`, `PS` | un'immagine per gioco in `Imgs` |
| **Anbernic Android** | nomi di ES-DE: `snes`, `genesis` | `gamelists` e `downloaded_media` di ES-DE |
| **Anbernic Android (RGLauncher)** | come Anbernic Android | `gamelist.xml` e `images` nella cartella della piattaforma |

Anche Daijišhō accetta le cartelle di Anbernic Android. I dettagli si trovano nella [ricerca sui sistemi di destinazione](docs/target-systems-research.md) e nella [tabella delle estensioni](docs/extensions-table.md) (in inglese).

Che cosa significano `[!]`, `(Rev A)` o una cartella come `fbneo` è spiegato in [Cosa significano i nomi di ROM e cartelle](docs/rom-names.it.md).

## Tasti importanti

| Dove | Tasto | Effetto |
| :--- | :--- | :--- |
| ovunque | `F1` o `?` | mostra tutti i tasti |
| raccolta | `Enter` | apre la piattaforma |
| raccolta | `r` / `a` / `d` | scansiona una piattaforma / tutte / scansione approfondita |
| raccolta | `F12` | sincronizza la copia master |
| raccolta | `g` | mostra la copia master |
| raccolta | `/` / `L` | cerca giochi su tutte le piattaforme / filtri |
| piattaforma | `k` / `x` | mantieni / scarta |
| piattaforma | `t` | scambia versione: il file selezionato al posto di quello mantenuto |
| piattaforma | `1` / `2` / `3` | alternative scartate / giochi non inclusi / tutti i giochi |
| copia master | `x` / `k` | blocca un gioco per ogni esportazione / sbloccalo |
| copia master | `z` | immagini o elenco |
| dispositivi | `+` / `e` / `b` | nuovo / modifica / aggiorna |

Tutti i tasti, le opzioni della riga di comando e le regole si trovano nel [riferimento](docs/reference.md) (in inglese).

## Aiuto

- **Domande:** [Discussions, Q&A](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/q-a)
- **Idee e sistemi mancanti:** [Discussions, Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas)
- **Errori:** [apri una issue](https://github.com/arved9926/rom-cleanup-workbench/issues), per favore con il tuo sistema, la versione, il dispositivo di destinazione e i passaggi che hanno portato all'errore

Per favore non condividere lì ROM o file BIOS, né link a essi.

## Sviluppare il programma

Il programma è stato scritto con [Claude Code](https://claude.com/claude-code), e puoi svilupparlo allo stesso modo: clona il repository, avvia `claude` al suo interno e descrivi che cosa deve cambiare. I test si eseguono con `python -m unittest` nella cartella `Rom Cleanup Workbench`. Come avviarlo dal codice sorgente e creare i pacchetti è spiegato nel [riferimento](docs/reference.md) (in inglese).

## Licenza e riconoscimenti

Copyright (C) 2026 M. Kärcher. Software libero secondo la GNU General Public License, versione 3 o successiva; vedi [LICENSE](../LICENSE). Uso a proprio rischio, senza alcuna garanzia. Tieni un backup della tua raccolta.

- Idea e concetto: M. Kärcher
- Programmazione: Claude Code
- Dati e media su richiesta - da [ScreenScraper.fr](https://www.screenscraper.fr) e dai suoi utenti

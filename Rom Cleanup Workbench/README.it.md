# Rom Cleanup Workbench

[English](README.md) · [Deutsch](README.de.md) · **Italiano** · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

**Guida per l'utente con schermate:** [PDF](<docs/Rom Cleanup Workbench - Guida utente.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guida utente.docx>)

**Tutorial per iniziare** (undici lezioni su una raccolta di prova creata da `make_tutorial_collection.py`): [PDF](<docs/Rom Cleanup Workbench - Tutorial (Italiano).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Italiano).docx>)


Trova i file ROM duplicati in una cartella in base al nome del gioco e li elimina su richiesta.
Richiede Python 3.10 o successivo. La finestra non ha bisogno di pacchetti aggiuntivi; la versione per terminale per Linux richiede Textual (vedi [Versione per terminale (Linux)](#versione-per-terminale-linux)).
Il programma parla inglese, tedesco, italiano, spagnolo, francese e giapponese (vedi [Lingua](#lingua)).

**Importante:** non usare questo programma sui tuoi file ROM originali. Crea una copia del tuo archivio di ROM e usa il programma per fare la pulizia solo sulla copia.

## Installazione

Non serve un account GitHub. Ogni comando sta in un riquadro a sé; scrivilo così e premi Invio.

### Windows

Scrivi tutti i comandi in PowerShell.

1. **Controllare se Python è installato:**

   ```powershell
   python --version
   ```

   - **Compare `Python 3.10` o superiore:** Python c'è, prosegui con il passo 2.

   - **Compare un errore o una versione più vecchia:** scarica Python 3.10 o più recente da [python.org/downloads](https://www.python.org/downloads/) e installalo. Se il programma di installazione offre “Add python.exe to PATH”, spunta l'opzione. `tkinter` per la finestra è incluso. Poi apri una nuova finestra di PowerShell e ripeti il controllo.

2. **Controllare se Git è installato:**

   ```powershell
   git --version
   ```

   - **Compare un numero di versione, per esempio `git version 2.47.0`:** scarica il programma con Git:

     ```powershell
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **Compare un errore:** scarica il programma come file ZIP. Nel browser, sulla [pagina GitHub](https://github.com/arved9926/rom-cleanup-workbench), scegli **Code** e poi **Download ZIP**; poi estrai il file con il tasto destro del mouse (**Estrai tutto...**) e rinomina la cartella `rom-cleanup-workbench-main` in `rom-cleanup-workbench`. Oppure in PowerShell, un comando alla volta:

     ```powershell
     Invoke-WebRequest https://github.com/arved9926/rom-cleanup-workbench/archive/refs/heads/main.zip -OutFile rom-cleanup-workbench.zip
     ```

     ```powershell
     Expand-Archive rom-cleanup-workbench.zip -DestinationPath .
     ```

     ```powershell
     Rename-Item rom-cleanup-workbench-main rom-cleanup-workbench
     ```

3. **Entrare nella cartella del programma:**

   ```powershell
   cd "rom-cleanup-workbench\Rom Cleanup Workbench"
   ```

   La finestra non richiede altri pacchetti. Solo chi vuole usare la versione per terminale su Windows installa anche Textual:

   ```powershell
   python -m pip install textual==8.2.8
   ```

### Linux

Scrivi tutti i comandi in un terminale. Gli esempi valgono per Debian e Ubuntu.

1. **Controllare se Python è installato:**

   ```bash
   python3 --version
   ```

   - **Compare `Python 3.10` o superiore:** Python c'è, prosegui con il passo 2.

   - **Compare un errore o una versione più vecchia:** installa Python:

     ```bash
     sudo apt install python3 python3-venv
     ```

   Il pacchetto `python3-tk` serve solo se su Linux con un display grafico vuoi usare la finestra invece della versione per terminale.

2. **Controllare se Git è installato:**

   ```bash
   git --version
   ```

   - **Compare un numero di versione:** scarica il programma con Git:

     ```bash
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **Compare un errore:** scarica il programma come file ZIP ed estrailo, un comando alla volta:

     ```bash
     sudo apt install wget unzip
     ```

     ```bash
     wget https://github.com/arved9926/rom-cleanup-workbench/archive/refs/heads/main.zip -O rom-cleanup-workbench.zip
     ```

     ```bash
     unzip rom-cleanup-workbench.zip
     ```

     ```bash
     mv rom-cleanup-workbench-main rom-cleanup-workbench
     ```

3. **Entrare nella cartella del programma:**

   ```bash
   cd "rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

4. **Installare Textual in un ambiente virtuale:**

   ```bash
   python3 -m venv ~/venvs/rom-cleanup-workbench
   ```

   ```bash
   ~/venvs/rom-cleanup-workbench/bin/pip install textual==8.2.8
   ```

## Uso

### Windows

Apri un terminale (per esempio PowerShell) nella cartella `Rom Cleanup Workbench` e avvia il programma con la cartella dei tuoi giochi:

```powershell
cd "rom-cleanup-workbench\Rom Cleanup Workbench"
```

```powershell
python rom_cleanup_workbench.py "D:\Games"
```

Senza una cartella il programma riapre l'ultima cartella scelta, una cartella `roms` con la sua panoramica, qualsiasi altra direttamente; la prima volta la finestra ne chiede una. Per la versione da terminale si aggiunge `--tui`.

### Linux

Entra nella cartella `Rom Cleanup Workbench` e avvia il programma con il Python dell'ambiente virtuale e la cartella dei tuoi giochi:

```bash
cd "rom-cleanup-workbench/Rom Cleanup Workbench"
```

```bash
~/venvs/rom-cleanup-workbench/bin/python rom_cleanup_workbench.py ~/roms
```

Senza display grafico, per esempio tramite SSH, la versione per terminale parte da sola. Con un display grafico si apre la finestra (serve `python3-tk`); con `--tui` parte comunque la versione per terminale. Altro in [Versione per terminale (Linux)](#versione-per-terminale-linux).

### Che cosa succede poi

Il programma apre la finestra di analisi e mostra tutto lì; nel terminale non stampa nulla e non chiede nulla. Anche domande, messaggi e la scelta della cartella compaiono dentro la finestra, nella lingua del programma, mai come popup di Windows; Invio sceglie il pulsante preselezionato ed Esc risponde No. Senza una cartella, la finestra chiede la cartella. I file vengono eliminati solo dopo la conferma nella finestra. **I file eliminati non finiscono nel Cestino.**

| Opzione | Effetto |
| --- | --- |
| `--review all` | apre la finestra con `Da eliminare` per questo avvio |
| `--priority USA Europe Japan none` | imposta la priorità per questa esecuzione |
| `--delete-tag Hack Hacks Proto` | imposta le parole da eliminare per questa esecuzione |
| `--config file.json` | usa un'altra configurazione |
| `--report-only` | senza finestra: stampa solo il rapporto nel terminale |
| `--yes` | senza finestra: elimina i file marcati senza chiedere |
| `--scan-all` | senza finestra: scansiona tutte le cartelle delle piattaforme della cartella `roms` indicata e le salva nel suo database; non elimina nulla |
| `--deep-scan` | con `--scan-all`: scansione profonda, rilegge ogni file invece dei soli file nuovi e modificati (`--full` funziona ancora) |
| `--write-gamelists` | senza finestra: scrive il `gamelist.xml` di ogni piattaforma della cartella `roms` indicata dal suo database; ogni file precedente resta come copia |
| `--all` | con `--report-only`: mostra anche i giochi senza file marcati |
| `--tui` | usa la versione per terminale invece della finestra (automatico su Linux senza display grafico) |
| `--ascii` | versione per terminale solo con caratteri ASCII (automatico sulla console di Linux); implica `--tui` |

Le opzioni della riga di comando e il loro aiuto (`--help`) sono sempre in inglese.

I test si eseguono con `python -m unittest`.

## La raccolta: molte piattaforme e il database

Di solito i giochi si trovano in una cartella comune, divisi per piattaforma, per esempio `roms/nes`, `roms/snes`, `roms/n64`. Se scegli questa cartella `roms`, il programma mostra la **panoramica** di tutte le piattaforme. Da quel momento, avviato senza cartella, apre sempre la panoramica dell'ultima cartella `roms` usata, anche se l'ultima volta era aperta una piattaforma o hai scelto direttamente una cartella di piattaforma; viene ricordata quando la scegli e a ogni chiusura. Una singola cartella senza raccolta riapre se stessa. Conta come cartella `roms` una cartella che ha già un database oppure che non contiene file ROM ma sottocartelle. I file di accompagnamento come `info.txt`, immagini o PDF non contano come file ROM. Ogni altra cartella viene analizzata da sola come prima, senza database.

**Il database.** La prima volta il programma crea nella cartella `roms` la cartella nascosta `.rom_cleanup_workbench` con un database SQLite. È l'unica cosa che scrive nella tua raccolta. Vi si salvano i risultati di ogni scansione: file, dimensioni, date di modifica, il contenuto degli ZIP con i checksum. Da questi il programma ricalcola le decisioni in un attimo quando si apre una piattaforma. Le impostazioni modificate valgono quindi subito, senza una nuova scansione. Vi stanno anche le modifiche a mano (`k`/`x`), i file di stato e di salvataggio confermati e le impostazioni proprie delle singole piattaforme. Conta la cartella: se una cartella di piattaforma non esiste più, la panoramica all'apertura cancella tutto ciò che il database sapeva di essa, comprese le impostazioni proprie e `senza giochi`. Una nuova cartella con lo stesso nome ricomincia allora da capo. Lo stesso vale per una cartella rinominata in Esplora risorse; `F2` nella panoramica la rinomina senza perdere nulla. Se la cartella `roms` stessa non è raggiungibile, per esempio un'unità di rete senza connessione, non si cancella nulla.

**La panoramica** mostra per ogni piattaforma: file e giochi; sotto `Eliminare` le ROM in più marcate da eliminare (`ROM extra`) e i giochi di cui non resterebbe alcun file (`gioco intero`); sotto `Metadati` quanto sono complete le informazioni dei giochi (`completi`) e le voci del `gamelist.xml` che non sono state riportate (`orfani`); poi l'ultima scansione e lo stato (`non scansionata`, `aggiornata` o `modificata` se da allora file sono stati aggiunti, tolti o modificati), con il totale sotto. Una linea separa il totale dalle piattaforme; lo stato `modificata` è in giallo (nella finestra l'intera riga). Un clic sull'intestazione `Piattaforma`, `File`, `Giochi`, `ROM extra`, `gioco intero`, `completi` o `orfani` ordina secondo essa, un secondo clic al contrario; una freccia mostra la direzione, il totale resta in fondo, le piattaforme senza numeri vengono per ultime e la scelta resta salvata. Le piattaforme sono raggruppate per produttore: una riga d'intestazione verde nomina il produttore, per esempio Nintendo, Sega o Sony, con le somme delle sue piattaforme, e sotto, rientrate, stanno le sue piattaforme. I produttori seguono l'ordine alfabetico; gli emulatori arcade per molti produttori (MAME, FinalBurn), le console fantasy, il PC e motori e port formano gruppi propri, e le cartelle senza produttore noto vengono per ultime sotto `Altro`. Ordinate per piattaforma, le piattaforme di un produttore seguono l'anno di uscita della loro console, la più vecchia prima (`nes`, `gb`, `snes`, `n64`); un secondo clic inverte l'ordine, e motori e port senza anno seguono per nome. Ordinate per una colonna numerica, il numero vale all'interno di ogni produttore. Nella finestra un produttore si chiude con la freccia davanti al suo nome.

| Pulsante | Tasto | Effetto |
| --- | --- | --- |
| `Apri` | `Invio` | apre la piattaforma evidenziata nel solito elenco (anche doppio clic) |
| `Scansiona` | `r` o `F5` | scansiona la piattaforma evidenziata e la apre |
| `Scansiona tutto` | `a` | scansiona tutte le piattaforme una dopo l'altra; ognuna viene salvata subito e i suoi numeri compaiono subito nella panoramica; `Annulla` tiene quelle finite; non elimina nulla |
| `Scansione profonda` | `d` | interruttore (punto rosso) per Scansiona e Scansiona tutto: rilegge ogni file invece dei soli file nuovi e modificati |
| | `F12` | pulire tutte le piattaforme scansionate, dopo un'unica domanda (vedi sotto) |
| `Unisci...` | `j` | unire la piattaforma evidenziata a un'altra: `j` sulla sorgente, poi `j` sulla destinazione; `Esc` annulla (vedi sotto) |
| `Rinomina...` | `F2` | rinominare la piattaforma evidenziata con la sua cartella (vedi sotto) |
| | `t` | stabilire quale sistema contiene la piattaforma evidenziata (vedi sotto) |
| `Esporta...` | `b` | disporre la raccolta come copia per un sistema di destinazione in un'altra cartella, per esempio su una scheda SD (vedi sotto) |
| `Uniforma...` | `v` | portare tutte le cartelle di piattaforma ai nomi standard dei loro sistemi, dopo una prova (vedi sotto) |
| `Arricchisci...` | `i` | aggiungere informazioni sui giochi e media dai `gamelist.xml` di un'altra cartella `roms` (vedi sotto) |
| `Nascondi vuote` | `h` | interruttore (punto rosso): nasconde le cartelle senza file di gioco, per esempio `bios` o una cartella con solo `info.txt`; i file di contorno non contano come file di gioco; la scelta viene ricordata |
| `Cartella...` | `f` | sceglie un'altra cartella `roms` |
| | `n` | segna la cartella evidenziata come `senza giochi` o lo annulla (vedi sotto) |
| | `w` | scrive il `gamelist.xml` della piattaforma evidenziata dal database (dopo una domanda) |
| | `q` o `Esc` | chiude il programma |

I tasti sono gli stessi nella finestra e nella versione per terminale. La riga sopra la tabella nomina i principali; `F1` o `?` li mostra tutti.

**Scansione.** Una scansione di solito è veloce: legge solo i file nuovi e modificati (riconosciuti da nome, dimensione e data di modifica) e prende tutto il resto dal database. Con `Scansione profonda` ogni file viene riletto. `F5` nell'elenco scansiona velocemente la piattaforma aperta. `Pulisci...` registra subito i file eliminati e rinominati; dopo non serve una nuova scansione.

**Tornare alla panoramica**: nell'elenco con `Esc`, `q` o il pulsante `Panoramica`, nella versione per terminale anche con `o`. `Esc` o `q` nella panoramica chiude il programma; per uscire del tutto si preme quindi due volte. Vale anche quando scegli direttamente la cartella di una piattaforma o quando si riapre all'avvio come ultima cartella aperta: se si trova in una cartella `roms` con database, fa parte della raccolta, e `Esc` porta alla sua panoramica.

**Il gamelist.xml.** Se una cartella di piattaforma contiene un `gamelist.xml` (EmulationStation, RetroPie, Batocera, ES-DE, ARRM), la scansione lo legge e riporta nel database ciò che si può verificare: nome, descrizione, valutazione, data, sviluppatore, editore, genere, giocatori, regione, preferito, tempo di gioco e i riferimenti ai file multimediali come immagini e video, per categoria (`wheel` e `logo` restano distinti anche se puntano allo stesso file). Tutti gli altri campi vengono portati avanti invariati. Il numero in `<genreid>` (per esempio `1538`) viene dall'elenco dei generi di Recalbox: genere principale × 256 più sottogenere, quindi `1538` = `0x0602` = Sport, sottogenere 2 «Simulazione sportiva»; strumenti come ARRM lo scrivono durante lo scraping. La vista del gioco mostra il numero con il suo nome, per esempio «1538 – Simulazione sportiva (Sport)». Non ha nulla a che fare con i numeri di genere di ScreenScraper. Se una piattaforma ha numeri di genere, l'elenco mostra una colonna `Genere`. Un clic sulla sua intestazione ordina i giochi per genere (nell'ordine dell'elenco Recalbox, i giochi senza genere per ultimi, per nome all'interno di un genere), un secondo clic o un clic su `File` di nuovo per nome; la scelta resta salvata. Nel modulo di modifica `Genere (lista Recalbox)` sceglie il numero tra tutti i generi Recalbox; il campo di testo `Genere` resta libero accanto. Un numero scelto a mano resta anche con una nuova importazione. Non vengono riportate, e contano come problemi, le voci la cui ROM non è nella cartella della piattaforma e i riferimenti a file che non esistono. I percorsi di un altro computer come `/home/pi/RetroPie/roms/nes/…` vengono riscritti sulla cartella della piattaforma e contati come avvisi. Il file viene letto solo se è cambiato; un `gamelist.xml` modificato imposta lo stato su `modificata`. Il file stesso non viene modificato. Il deposito è il database, non il `gamelist.xml`: se il file viene cancellato, le informazioni restano; se invece una ROM o un file multimediale sparisce dalla cartella, sparisce anche dal database, e una ROM eliminata porta con sé le sue informazioni. Sotto `Metadati` la panoramica mostra in `completi` quanto sono complete le informazioni dei giochi, e in `orfani` ciò che non è stato riportato. Per `completi` ogni gioco riceve punti: descrizione e immagine 3 ciascuna, valutazione, data, sviluppatore, editore, genere, giocatori, video e boxart 1 ciascuno, 14 in tutto. Come immagine contano `image`, `screenshot`, `snap`, `mix` e le immagini del titolo, come boxart `boxart`, `box`, `cover`, `3dbox` e `thumbnail`. Conta il file del gioco con più punti; la piattaforma mostra i suoi punti in rapporto a tutti quelli possibili, arrotondati per difetto, quindi 100 % solo se ogni gioco ha tutto. Un gioco con solo nome e immagine arriva a 3 punti su 14, il 21 %; dopo il nome della piattaforma un testo grigio dice quante voci sono state riportate. Se il file è rovinato, non si riporta nulla e resta ciò che c'era.

**gamelist.xml e file multimediali fuori dalla cartella della piattaforma.** Se la cartella della piattaforma non ha un proprio `gamelist.xml`, il Workbench cerca dove i frontend lo tengono, in quest'ordine: `~/ES-DE/gamelists/<piattaforma>/` (ES-DE), `~/.emulationstation/gamelists/<piattaforma>/` (EmulationStation, RetroPie) e su Linux `/etc/emulationstation/gamelists/<piattaforma>/`. Il nome della cartella della piattaforma vale come nome del sistema. Percorsi come `%ROMPATH%/nes/…` si riferiscono alla cartella della piattaforma. La riga grigia, il rapporto e la domanda prima della scrittura indicano il luogo; si scrive nello stesso luogo, con la copia di sicurezza lì. Il Workbench cerca file multimediali anche in `~/ES-DE/downloaded_media/<piattaforma>/` (o nella cartella multimediale scelta nelle impostazioni di ES-DE) e in `~/.emulationstation/downloaded_media/` e `downloaded_images/`. Questi file fuori dalla raccolta vengono solo mostrati e scritti nel `gamelist.xml`, ma mai eliminati o rinominati; solo `F2` (rinominare una piattaforma) dà alle loro cartelle di piattaforma il nuovo nome.

**File multimediali nelle sottocartelle.** A ogni scansione il Workbench cerca inoltre in tutte le sottocartelle di una piattaforma immagini, video e manuali che il `gamelist.xml` non nomina già. Si assegna solo ciò che il nome dice in modo univoco: una cartella per categoria con il nome della ROM (`wheel/10yard.png`, `marquees/10yard.png`) oppure nome della ROM, separatore (`-`, `.` o `_`) e categoria in una cartella qualsiasi (`downloaded_images/10yard-wheel.png`, `game.image.jpg`). Se corrispondono più ROM, vince il nome più lungo (`sf2ce-image.png` appartiene a `sf2ce.zip`, non a `sf2.zip`); non c'è un'assegnazione per somiglianza. Ciò che non è univoco resta senza ROM. Ogni ROM di gioco senza voce nel `gamelist.xml` riceve una voce vuota con il nome prima della prima parentesi; i file BIOS (`BIOS` in una parentesi o nomi noti come `neogeo`, `pgm`, `skns`) non contano come giochi e non ricevono file multimediali. Dopo il nome della piattaforma un testo grigio dice quanti file multimediali sono assegnati e quanti sono rimasti senza ROM; I file multimediali trovati contano per `completi` come quelli del `gamelist.xml`.

**Media tramite il confronto dei nomi.** Se nessun nome di file corrisponde esattamente, il Workbench assegna un file multimediale con lo stesso confronto dei nomi usato per le ROM (regola 1): `images/PacMan (USA) (Namco)-image.png` appartiene a `Pac-Man (USA).nes`, `Bard's Tale, The (USA)-image.png` a `Bard's Tale  The (USA).nes`. Se un file del gioco ha esattamente le stesse parentesi, il file multimediale appartiene a quello, altrimenti a tutti i file del gioco. Una terminazione come `-video` stabilisce la categoria anche in una cartella di categoria. Questi media non contano mai come inutilizzati nella pulizia, e il rapporto `g` li elenca sotto `Media assegnati confrontando i nomi` per la verifica.

**Pulire in tre passi.** In una piattaforma della raccolta, `Pulisci...` o `F12` chiede cosa deve fare la pulizia, con tre caselle di spunta; accanto a ciascuna c'è quanto c'è da fare:

1. **Elimina i file ROM non più necessari**: i file marcati, con numero e dimensione; inoltre togliere il numero davanti ai nomi mantenuti e portare con sé i file multimediali delle ROM eliminate (vedi sotto).
2. **Riscrivi il gamelist.xml**: dal database, come con `w`, con una copia di sicurezza. Viene proposto se la piattaforma ha un `gamelist.xml` che altrimenti nominerebbe file che non esistono più: ROM che il primo passo elimina o rinomina, o voci sotto `orfani` nella panoramica il cui file manca già.
3. **Elimina i file multimediali non più necessari**: immagini, video e manuali che niente usa. Nessuna ROM della cartella ha il loro nome e nessun `gamelist.xml` li collega, per esempio le immagini di una ROM eliminata fuori dal Workbench. Si aggiungono i media doppi: se un gioco ha più file in una categoria (per esempio `wheel/Game (USA).png` e `downloaded_images/Game (USA)-wheel.png`), resta quello in `downloaded_images` (o `downloaded_media`), scaricato per ultimo; se lì non ce n'è nessuno o ce ne sono diversi, resta il primo letto. Gli altri vengono eliminati e tolti dal `gamelist.xml`; se il `gamelist.xml` ne collega uno, viene riscritto per questo, anche se il secondo passo non è spuntato. Le categorie restano separate: `box` e `boxart`, `logo` e `wheel`, `snap` e `video` non sono doppi. Un file che un'altra ROM o un'altra categoria mantiene resta.

Un passo senza nulla da fare è disattivato; gli altri sono spuntati. `Pulisci` esegue i passi spuntati in quest'ordine, `Annulla` (o `Esc`) nessuno. L'ordine conta: finché il vecchio `gamelist.xml` collega l'immagine di un gioco eliminato, essa conta come usata. Per questo il terzo passo cerca i file multimediali inutilizzati solo dopo che i primi due sono finiti; possono quindi essere un po' di più di quelli contati prima. Per i file multimediali si cerca solo nelle cartelle multimediali dentro la cartella della piattaforma, cioè in cartelle il cui nome è una categoria (`images`, `videos`, `marquees`, `wheel`, `manuals` …) oppure `media`, `downloaded_images`, `downloaded_media`, `artwork`, `boxart`, `covers`. I file direttamente nella cartella della piattaforma, in altre sottocartelle (per esempio nella cartella di un gioco) e nelle cartelle multimediali di ES-DE o RetroPie fuori dalla raccolta non vengono mai toccati. Prima il Workbench rilegge la cartella e un `gamelist.xml` modificato; se il `gamelist.xml` non è leggibile, non elimina file multimediali, e la domanda dice perché. Quali file multimediali sono senza ROM lo mostra prima il rapporto con `g`. Alla fine un messaggio dice cosa ha fatto ogni passo. Una singola cartella senza raccolta ha solo il primo passo e la domanda di prima. **I file eliminati non finiscono nel Cestino.**

**Vista del gioco, nome e rapporto.** Il nome del `gamelist.xml` vale per l'intero gioco, non per un file: l'intestazione di un gioco mostra il nome del file mantenuto e il nostro titolo tra parentesi dopo, per esempio `10-Yard Fight (10yard)`; se sono uguali o non c'è un nome, c'è solo il nostro titolo. Nella riga con il nome di un gioco colonne proprie mostrano la valutazione come stelle una accanto all'altra, a mezzi passi (`★★★★½` per 4,5 su 5, con `--ascii` `****+`), i giocatori (`1-2`) e l'anno di uscita, allineati a destra uno sotto l'altro; una colonna compare solo se la piattaforma ha tali dati, e senza dato la cella resta vuota. Un clic su `Voto`, `Giocatori` o `Anno` ordina i giochi secondo essi (miglior voto, più giocatori, anno più vecchio prima; giochi senza dato per ultimi, uguali per nome), un secondo clic o un clic su `File` di nuovo per nome; la scelta resta salvata, come per il genere. I valori vengono dal file mantenuto o, se questo non li ha, da un altro file del gioco. I file BIOS e i file segnati con `n` mostrano `non è un gioco` nella colonna `Nota`. `Enter` (nella finestra anche un doppio clic su un file) mostra al posto dell'elenco tutto ciò che si sa del gioco: i suoi file con la loro decisione, i campi come descrizione, valutazione (come x / 5), data, sviluppatore, tempo di gioco e preferito, gli altri campi del `gamelist.xml` e i file multimediali per categoria; le anteprime mancano di proposito. `g` mostra il rapporto gamelist: cosa non è stato riportato e perché, gli avvisi, le ROM senza informazioni, i file multimediali senza ROM e i file che non sono giochi. `n` segna i file selezionati come `non è un gioco` o lo annulla; un `gamelist.xml` successivo non lo cambia. Se un file si mantiene o si elimina lo decidono sempre le regole. Il riepilogo di `gamelist.xml` e file multimediali sta in grigio su una riga propria sotto la riga della piattaforma.

**Eliminare e rinominare portano con sé i file multimediali.** Quando `Pulisci...` elimina una ROM, i suoi file multimediali vengono eliminati con essa, immagini, video e manuali del `gamelist.xml` come delle sottocartelle; la domanda prima dell'eliminazione ne indica il numero. Un file multimediale usato anche da una ROM che resta rimane. Se il file mantenuto dello stesso gioco non ha ancora un file multimediale di una categoria, prende quello del file eliminato invece di farlo eliminare (per esempio il video di `Game (Europe)` per `Game (USA)`); la domanda prima dell'eliminazione conta solo ciò che viene davvero eliminato. Una ROM eliminata porta con sé anche le sue informazioni, preferito e tempo di gioco compresi. Quando `Pulisci...` toglie il numero davanti a un nome, i file multimediali il cui nome inizia con il vecchio nome della ROM vengono rinominati con essa (`01 - Alpha (USA)-image.png` diventa `Alpha (USA)-image.png`). Il `gamelist.xml` stesso non viene modificato.

**Modificare le informazioni del gioco.** Nella vista del gioco `e` apre un modulo per il file: nome, nome per ordinare, descrizione, valutazione (da 0 a 5 stelle, anche 3,5), data di uscita (`AAAA`, `AAAA-MM` o `AAAA-MM-GG`), sviluppatore, editore, genere, giocatori, regione, lingue, oltre a preferito, nascosto e per bambini. Tempo di gioco, numero di partite e l'identificativo restano come li tengono frontend e scraper. `Ctrl+S` o `Salva` salva, `Esc` o `Annulla` torna alla vista del gioco senza salvare; un valore sbagliato viene indicato e il modulo resta aperto. I campi modificati portano una `✎` nella vista del gioco; una nuova importazione del `gamelist.xml` li lascia come sono. Una voce vuota diventa vera con la modifica. Quando si scrive il `gamelist.xml`, le modifiche vi entrano.

**Scrivere il gamelist.xml.** Solo su richiesta il Workbench riscrive il `gamelist.xml` di una piattaforma dal suo database: con `w` nella piattaforma o nella panoramica per la piattaforma evidenziata, con `--write-gamelists` per tutte. Nella pulizia è il secondo dei tre passi (vedi sopra). Prima il file precedente viene salvato come `gamelist.xml.<data_ora>.bak`; restano le ultime tre copie, le più vecchie vengono eliminate. Il nuovo file nasce prima con un altro nome e poi sostituisce il vecchio in un solo passo, così non resta mai un file a metà. Contiene tutti i giochi, anche quelli con una voce vuota, ma non i file BIOS e gli altri non giochi; inoltre tutti i campi noti, i file multimediali per categoria (un file in due categorie compare due volte), l'identificativo e tutti gli altri campi come sono stati letti. I valori uguali al predefinito mancano, come in EmulationStation. Nel blocco `<provider>` come software c'è `RCW` (Rom Cleanup Workbench) con la nostra pagina GitHub; il sistema resta. Dopo, il file conta come letto.

**Pulire tutte le piattaforme.** `F12` nella panoramica esegue la pulizia in tutte le piattaforme, come `F12` in una singola piattaforma: eliminare i file marcati, togliere il numero davanti al nome, portare con sé i media delle ROM eliminate. Valgono le impostazioni di ogni piattaforma e le tue modifiche a mano (`k`/`x`). Prima il programma chiede una volta e indica le piattaforme, il numero e la dimensione dei file, le rinominazioni, quanti giochi problematici ci sono e le modifiche a mano. Sotto ci sono le stesse tre caselle di spunta di una piattaforma, con le somme su tutte le piattaforme: file ROM, il numero di `gamelist.xml` riscritti e i file multimediali inutilizzati. Ogni piattaforma attraversa i passi spuntati uno dopo l'altro. Così si può rinnovare il `gamelist.xml` e fare ordine anche senza ROM da eliminare. Vengono saltate le piattaforme mai scansionate e quelle cambiate dall'ultima scansione; la domanda le nomina. Scansionale prima e dagli un'occhiata. I possibili file di stato o salvataggio restano come sempre, ma qui non vengono confermati; continuano a comparire in `Da eliminare`. Un errore in una piattaforma non ferma le altre; alla fine il programma indica cosa non è riuscito. **I file eliminati non finiscono nel Cestino.**

**Rinominare una piattaforma.** `F2` (o `Rinomina...`) chiede il nuovo nome della piattaforma evidenziata, proponendo quello vecchio; `Enter` lo conferma, `Esc` annulla. Una domanda indica poi cosa verrà rinominato. La cartella prende il nuovo nome e la piattaforma conserva tutto ciò che il database sa di lei: file (nessuna nuova scansione), informazioni sui giochi, file multimediali, impostazioni proprie, file di salvataggio confermati e modifiche a mano. Se il `gamelist.xml` o i file multimediali della piattaforma si trovano presso ES-DE o RetroPie fuori dalla raccolta (per esempio `ES-DE/gamelists/<piattaforma>` o `ES-DE/downloaded_media/<piattaforma>`), anche queste cartelle prendono il nuovo nome. Se dopo il `gamelist.xml` nomina ancora la vecchia cartella, per esempio in `%ROMPATH%/snes/...`, il programma propone di riscriverlo dal database, con una copia di sicurezza.

- Il nome non deve contenere nessuno dei caratteri `< > : " / \ | ? *`, non deve finire con un punto o uno spazio e non deve iniziare con un punto o con `gamelist`. Cambiare solo maiuscole e minuscole (`nes` → `NES`) funziona.
- Se esiste già una cartella con il nuovo nome, non si rinomina nulla; per unire due cartelle c'è `Unisci...`. Lo stesso vale se un frontend ha già una cartella con il nuovo nome.
- Se un file della piattaforma è aperto, la cartella non si può rinominare; allora non cambia nulla.

ES-DE e RetroPie riconoscono un sistema dal nome della cartella: per loro `snes` è il Super Nintendo, `Super Nintendo` non lo conoscono. Rinominare conviene quindi soprattutto per dare a una cartella il nome che il frontend si aspetta, per esempio `SNES` → `snes` o `megadrive` → `genesis`.

**Il sistema dietro il nome della cartella.** La panoramica riconosce dal nome della cartella quale sistema contiene una piattaforma. Il riferimento sono i nomi delle cartelle di Batocera, che usa anche Knulli. Gli altri nomi vengono ricondotti a questi nomi standard: le maiuscole del firmware Anbernic e Miyoo (`FC` → `nes`, `SFC` → `snes`, `MD` → `megadrive`, `PS` → `psx`), altri frontend (`genesis` → `megadrive`, `sms` → `mastersystem`) e i nomi MinUI con la sigla tra parentesi (`Super Nintendo (SFC)` → `snes`). Maiuscole e minuscole non contano. Se il nome della cartella è diverso dal nome standard, quest'ultimo segue la cartella dopo una freccia, grigio nel terminale: `SFC  → snes`. Produttore, anno di uscita e ordinamento seguono il sistema riconosciuto, così anche `SFC` sta sotto Nintendo nell'anno 1990.

- Hack e varianti come `snesh`, `gbh` o `megadrive-japan` sono sistemi a sé; non vengono assegnati al sistema principale.
- `PICO` significa PICO-8 su Anbernic e Miyoo, e il Pico di Sega in EmulationStation. Decide la maggioranza delle altre cartelle: se per lo più si chiamano come nel firmware originale (`FC`, `SFC`, `MD` …), vale PICO-8.
- `amiga` vale come `amiga500`, `msx` come `msx1`.
- `t` chiede quale sistema contiene la piattaforma evidenziata, per esempio per una cartella come `I miei giochi`. Vale qualsiasi nome conosciuto, `SFC` come `snes`; un campo vuoto fa di nuovo riconoscere il sistema dal nome della cartella. L'assegnazione resta salvata nel database, anche se rinomini la cartella con `F2`.
- Le cartelle non vengono né rinominate né spostate; lo fa solo `Uniforma...`.

**Uniformare.** `v` (oppure `Uniforma...`) porta le cartelle di piattaforma ai nomi standard dei loro sistemi. Prima una prova controlla tutte le piattaforme senza cambiare nulla. Poi un'unica domanda indica ogni cartella con una spunta, per esempio `genesis → megadrive` o `SFC → snes (unisci)`; togli la spunta dove tutto deve restare com'è. Solo `Uniforma` cambia qualcosa:

- Se non c'è ancora una cartella con il nome standard, la cartella viene rinominata come con `F2`: conserva tutto ciò che il database sa di lei, e le cartelle di ES-DE e RetroPie vengono rinominate insieme.
- Se c'è già (anche scritta diversamente), le cartelle vengono unite come con `j`: se lì c'è lo stesso file, la copia viene eliminata; lo stesso nome con un altro contenuto riceve in aggiunta il nome della vecchia cartella, per esempio `Sonic (USA) [md].gen`; non viene sovrascritto nulla, e le informazioni sui giochi seguono.
- Se più cartelle portano il nome dello stesso sistema (`genesis` e `md`), la prima viene rinominata e le altre vengono unite a essa. Tutte le ridenominazioni avvengono prima di tutte le unioni.
- Se dopo un `gamelist.xml` nomina la vecchia cartella, o se ci sono state unioni, viene riscritto, con una copia di sicurezza.
- Partecipano solo le piattaforme scansionate e `aggiornata`, e anche la cartella in cui si unisce deve essere `aggiornata`. La domanda indica le altre sotto *Restano come sono*, con il motivo. Varianti come `snesh` restano comunque, e così le cartelle senza sistema riconosciuto.
- Dove il sistema riconosciuto non è giusto (per esempio `amiga`, che vale come `amiga500`), assegnalo prima con `t`.

Dopo, un messaggio indica cosa è stato rinominato e unito. Non si può annullare; meglio provarlo prima su una copia.

**Esportare.** `b` (oppure `Esporta...`) dispone la raccolta di nuovo per un sistema di destinazione, come copia in un'altra cartella, per esempio su una scheda SD. La raccolta stessa viene solo letta. Prima scegli il sistema di destinazione, poi la cartella di destinazione; una prova indica poi cosa viene copiato, e solo `Esporta` copia.

| Sistema di destinazione | Cartella nella destinazione | Cartelle di piattaforma |
| --- | --- | --- |
| Knulli / Batocera | `roms` | nomi standard (`snes`, `megadrive`) |
| Anbernic Linux | `Roms` | maiuscole del firmware originale (`SFC`, `MD`, `PS`) |
| Anbernic Android | `ROMs` | nomi ES-DE (`snes`, `genesis`), che usano anche Daijišhō e il RGLauncher |

- Se scegli una cartella che si chiama già `roms`, `Roms` o `ROMs`, le piattaforme vanno direttamente lì; altrimenti nella sottocartella che il sistema di destinazione si aspetta.
- I sistemi che la destinazione non conosce (per esempio `ps2` su Anbernic Linux) vengono tralasciati e indicati nella prova, come le cartelle senza sistema riconosciuto.
- Se la destinazione mette più sistemi in una cartella (Anbernic Linux: `nes` e `famicom` in `FC`, `ngp` e `ngpc` in `NGP`), lì vengono riuniti. Lo stesso file entra una sola volta; lo stesso nome con un altro contenuto riceve in aggiunta il nome della cartella di origine, per esempio `A (USA) [famicom].nes`. La cartella con il nome standard ha la precedenza.
- Vengono copiati i giochi, cioè i file e le cartelle di gioco di ogni piattaforma (per esempio `Game.pc` per DOS), e le loro informazioni sui giochi e i media dal database, nella forma della destinazione:
  - **Knulli / Batocera:** `gamelist.xml` e media nella cartella della piattaforma, come nella raccolta. I media che si trovano fuori dalla raccolta (per esempio con ES-DE) vanno in `images`, `videos` o `manuals`.
  - **Anbernic Linux:** nessun `gamelist.xml`, ma un'immagine per gioco come `Imgs/<nome della ROM>.png`, come le salvano il firmware originale e il suo Tiny Scraper. Si prende la prima presente tra box art, copertina, scatola 3D, immagine, screenshot, miniatura, mix, schermata del titolo, marquee e logo. Il firmware mostra solo PNG; un JPG viene convertito se Pillow è installato (`pip install pillow`), altrimenti viene tralasciato e contato nella prova. Il firmware originale non mostra video.
  - **Anbernic Android:** `ES-DE/gamelists/<sistema>/gamelist.xml` e i media in `ES-DE/downloaded_media/<sistema>/covers`, `screenshots`, `titlescreens`, `marquees`, `videos`, `manuals` e così via, ognuno con il nome della ROM, come li cerca ES-DE.
- Un `gamelist.xml` nella destinazione viene sostituito quando è cambiato qualcosa.
- Se la destinazione si trova sulla stessa unità della raccolta, i file diventano hard link e non occupano altro spazio.
- Un'ulteriore esportazione nella stessa cartella copia solo ciò che è nuovo o è cambiato (dimensione o ora). I file nella destinazione che l'esportazione non nomina restano dove sono.
- La destinazione non può trovarsi nella raccolta, né la raccolta nella destinazione.

**Unire piattaforme.** Se la stessa piattaforma si trova in due cartelle, per esempio `A2600` e `atari2600` oppure `famicom` e `nes`, `j` le unisce: `j` (oppure `Unisci...`) sulla piattaforma che viene sciolta, poi `j` sulla destinazione; `Esc` annulla. Entrambe devono essere scansionate e avere lo stato `aggiornata`. Una domanda indica prima tutto ciò che succede; non si può annullare.

- Tutti i file passano nella cartella di destinazione, comprese le cartelle dei media come `images`; le sottocartelle con lo stesso nome vengono unite.
- Se la destinazione ha già un file con lo stesso contenuto, quello della sorgente viene eliminato. Se ha lo stesso nome ma un altro contenuto, il file della sorgente riceve in aggiunta il nome della sorgente: `Zelda (USA).nes` diventa `Zelda (USA) [famicom].nes`. Non viene mai sovrascritto nulla. I file nascosti come `.DS_Store` che la destinazione ha già vengono eliminati.
- Le voci del database passano alla destinazione: file con contenuto ZIP (non serve una nuova scansione), informazioni sui giochi, media, file di salvataggio confermati e modifiche a mano (`k`/`x`). Se la destinazione ha già informazioni per lo stesso file, la sorgente riempie solo i campi vuoti; per preferito, tempo di gioco e conteggio delle partite vale il valore maggiore. Le impostazioni proprie della sorgente decadono.
- Il `gamelist.xml` della sorgente resta nella destinazione come `gamelist.xml.<sorgente>.bak`; il suo contenuto è già nel database. Dopo il programma propone di riscrivere il `gamelist.xml` della destinazione dal database, con una copia di sicurezza. I `gamelist.xml` e i media fuori dalla raccolta (ES-DE, RetroPie) restano intatti.
- Dopo, la cartella e la piattaforma della sorgente non ci sono più. Se un file non si può spostare, resta nella sorgente con le sue voci, e il messaggio lo indica.

In ES-DE e RetroPie `nes` e `famicom` sono sistemi distinti: dopo l'unione tutti i giochi compaiono lì sotto la destinazione.

**Arricchire da un'altra raccolta.** `i` (oppure `Arricchisci...`) nella panoramica legge i `gamelist.xml` di un'altra cartella `roms`, per esempio di una seconda raccolta o di un vecchio insieme già scrapato, e completa ciò che manca qui. Scegli l'altra cartella con la solita scelta della cartella; viene solo letta, mai modificata.

- Le **piattaforme** vanno insieme se le loro cartelle hanno lo stesso nome (maiuscole e minuscole non contano) o altri nomi comuni dello stesso sistema, per esempio `genesis` e `megadrive`, `a2600` e `atari2600`, `tg16` e `pcengine`. La domanda nomina le cartelle senza partner.
- I **giochi** vanno insieme in quest'ordine: 1. stesso contenuto (checksum; vengono letti solo i file di dimensione corrispondente; il database conserva i checksum dei propri file che la scansione non conosceva ancora, così un'altra esecuzione non li rilegge), 2. stesso nome di file, 3. lo stesso gioco nella stessa regione, con lo stesso confronto dei nomi delle regole (`Pac-Man (USA)` = `PacMan (USA) (Namco)`), ma solo se corrisponde esattamente una voce. Un'altra regione (`Contra (Japan)` per `Contra (USA)`) non conta. Una voce senza ROM nell'altra cartella può comunque corrispondere tramite il nome (passi 2 e 3).
- Vengono **riempiti** solo i campi vuoti: nome, nome per l'ordinamento, descrizione, valutazione, data, sviluppatore, editore, genere, numero del genere, giocatori, regione, lingue, per bambini. I campi che hai modificato a mano (`✎`) restano. Preferito, nascosto, tempo di gioco, conteggio delle partite e ultima partita non vengono mai presi: descrivono come si è giocato altrove.
- I **media** (immagini, video, manuali) vengono copiati se la ROM qui non ne ha ancora di quella categoria, nemmeno tramite il confronto dei nomi. Nell'altra cartella contano anche i media a cui il suo `gamelist.xml` non rimanda, se il loro nome corrisponde esattamente o tramite il confronto dei nomi (allora solo stesso gioco, stesse parentesi, esattamente una corrispondenza); la prova li conta a parte. Vengono copiati nella cartella dei media che la piattaforma usa già per la categoria (altrimenti `images`, `videos` ...), con il nome della nostra ROM, per esempio `images/Contra (USA)-image.png`. Un file esistente non viene mai sovrascritto.
- Prima una **domanda mostra il risultato della prova**: per piattaforma le corrispondenze per passo, le voci senza corrispondenza e tutti i giochi assegnati solo tramite il nome (passo 3), da verificare; le piattaforme senza alcuna corrispondenza stanno insieme in una riga. Un testo lungo si può scorrere, i pulsanti restano visibili. Solo dopo `Sì` viene scritto qualcosa, una piattaforma alla volta.
- Nella **vista del gioco** i campi presi portano un `⇐`, e una riga indica da dove vengono. Una nuova importazione del proprio `gamelist.xml` li lascia com'erano finché non ha un valore per quel campo; se ne ha uno, vale quello.
- Dopo una domanda propone di riscrivere dal database il `gamelist.xml` delle piattaforme arricchite, con una copia di sicurezza.

Per l'origine dei campi il database riceve una nuova colonna (versione 6); le versioni precedenti del programma poi non lo aprono più.

**Avanzamento.** `F12` per tutte le piattaforme, l'unione e l'arricchimento lavorano in background: la riga in basso mostra cosa sta succedendo (per esempio `Controllo dei file da unire: 120 di 900`, `Unione: 450 di 900 file` o, durante l'arricchimento, `Lettura di psx: 131 di 131 voci`, poi `Confronto del contenuto in psx: 47 di 131 file`; nella pulizia di tutte le piattaforme per esempio `Pulizia di psx (3 di 40): cerco file multimediali inutilizzati e doppi`, con la barra che scorre una volta su tutte le piattaforme e avanza a ogni passo; con immagini di CD su un'unità di rete questo confronto può durare molti minuti alla prima esecuzione), con accanto una barra di avanzamento. Intanto la finestra resta utilizzabile, ma la panoramica è bloccata. Finché si spostano o si eliminano file, la finestra non si può chiudere; la riga in basso dice allora `Attendere`. Nella versione per terminale la barra sta sotto la riga di stato della panoramica. Anche il caricamento della panoramica (all'apertura e a ogni ritorno) legge le cartelle delle piattaforme in parallelo invece che una dopo l'altra e lavora in background; la finestra continua a disegnarsi, ma per quei secondi non accetta tasti né clic. Così non appare più come “Non risponde”, bianca o rimpicciolita.

**Cartelle senza giochi.** Una cartella come `bios` o `saves` non contiene giochi. `n` segna la cartella evidenziata come `senza giochi`: non viene né scansionata (nemmeno da `Scansiona tutto` e `--scan-all`) né aperta, non conta nel totale e `Nascondi vuote` la nasconde. Ciò che il database sapeva di essa viene cancellato. Un secondo `n` lo annulla; la cartella è allora `non scansionata`. Di proposito non c'è un pulsante per questo.

**Le modifiche a mano** (`k`/`x`) restano salvate, anche dopo la chiusura, finché esegui o scansioni di nuovo la piattaforma. Un file tenuto con `k` resta tenuto anche dopo: dopo l'esecuzione non conta più come modifica in sospeso, perde lo sfondo marrone e porta la nota `Tenuto a mano (resta fino a x)`, anche dopo una nuova scansione e quando l'esecuzione ha tolto il numero davanti al suo nome. Solo `x` lo restituisce alle regole. Se un file cambia, la sua modifica a mano decade. In una cartella singola senza raccolta il programma non ricorda le modifiche a mano.

**Impostazioni per una piattaforma.** Quando una piattaforma è aperta, le impostazioni mostrano in alto `Impostazioni generali` o `Impostazioni specifiche per NES`. Con la scelta specifica, priorità, parole da eliminare e la scelta tra file normale e ZIP valgono solo per questa piattaforma; stanno nel database, e `redundanz_config.json` resta lo standard per tutte le altre. Nuove impostazioni specifiche partono dai valori standard; tornare a `Impostazioni generali` le scarta. La riga sotto il titolo delle impostazioni indica dove vengono salvate: `redundanz_config.json` oppure, con la scelta specifica, il database della raccolta (la lingua resta in `redundanz_config.json`). La lingua vale sempre per tutto. Nella panoramica queste piattaforme hanno un `*` dopo il nome.

**Senza finestra**, `--scan-all` scansiona tutte le piattaforme, per esempio di notte:

```powershell
python rom_cleanup_workbench.py "D:\roms" --scan-all
```

Con `--deep-scan` ogni file viene riletto. In questo modo non viene mai eliminato nulla.

## Finestra di analisi

Poiché i file ZIP devono essere estratti per ottenere dimensione, checksum SHA-256 e nome del loro contenuto, dopo la scelta di una cartella può passare un momento prima che compaiano i risultati.

La riga verde in alto mostra a sinistra `Rom Cleanup Workbench` e a destra la cartella; sotto c'è in verde `Piattaforma:` con il nome della cartella aperta in grassetto, seguito da `*` come nella panoramica se la piattaforma ha impostazioni proprie; poi segue una riga vuota. A destra ci sono i tasti principali della vista, nell'elenco `x Elimina`, `k Mantieni`, `Enter Info gioco`, `F12 Esegui la pulizia` e `F1 / ? Aiuto: altri tasti`, nella panoramica `Enter Apri`, `r Scansiona`, `a Scansiona tutto`, `F1 / ? Aiuto: altri tasti` e dopo `F12 Pulisci tutto`. `F1` o `?` mostra al posto dell'elenco tutti i tasti, ordinati per argomento; `Esc`, `F1` o `?` li chiude di nuovo. Nella panoramica entrambi mostrano i tasti della panoramica e sotto, in `Da sapere`, cosa significano gli stati, la scansione e la scansione profonda. La priorità in vigore la mostrano le impostazioni. Nella panoramica anche la parola `Raccolta` è verde. La penultima riga verde mostra lo stato, durante l'analisi per esempio `Analisi: 120 di 2007 file`. Nel frattempo compare anche una barra di avanzamento al centro. La finestra mostra anche gli errori, per esempio nella configurazione, e finché l'analisi fallisce non si può eliminare nulla. Durante l'eliminazione la barra di avanzamento compare al centro e la riga verde mostra per esempio `Eliminazione: 120 di 500 file`; la finestra non accetta input finché l'eliminazione non è finita. Poi comunica il risultato e toglie i file eliminati dall'elenco senza analizzare di nuovo la cartella; i file che non si sono potuti eliminare restano marcati. `F5` analizza di nuovo la cartella se lo vuoi. In basso a destra ci sono `Impostazioni...`, in una piattaforma della raccolta `Panoramica` (nella panoramica e per una singola cartella `Cartella...`), `Analizza di nuovo` e `Pulisci...`. Un pulsante per chiudere non c'è: `Esc` o `q` porta da una piattaforma alla panoramica, una seconda volta chiude il programma (come la `X` della finestra).

Se in tutta la cartella non è marcato nulla e nessun file è sospettato di essere un file di stato o salvataggio, al centro della finestra lampeggia `Niente da fare.`.

I tre pulsanti di opzione stabiliscono cosa mostra l'elenco:

- `Da eliminare`: i giochi di cui si eliminano file e ne resta almeno uno (predefinito al primo avvio). I giochi di cui non resterebbe nulla stanno solo in `Rimossi del tutto`; la pulizia elimina comunque i loro file marcati, e la riga di stato li conta. Per un gioco problematico la sua riga del titolo indica i motivi nella colonna `Nota`, per esempio `Grafie diverse del nome`; la riga di stato conta i giochi problematici della vista.
- `Rimossi del tutto`: i giochi di cui non resterebbe alcun file, per lo più perché le parole da eliminare colpiscono tutti i loro file (per esempio `Ikaruga (Japan).cdi` con la parola da eliminare `Japan`). Vale la pena controllare se le parole da eliminare prendono troppo. La conferma nomina questi giochi separatamente: quelli rimossi dalle parole da eliminare, come richiesto, e gli altri.
- `Tutti i giochi`: tutti i giochi, per esempio per scorrere le informazioni dei giochi o per ordinarli per genere. I loro file si possono allora marcare anche con `x`, e compaiono anche i casi problematici senza file marcato, come uno ZIP illeggibile.

**Solo nomi dei giochi.** L'interruttore `Solo nomi dei giochi` (nella finestra accanto alle viste, nel terminale a destra del campo filtro) o `z` riduce l'elenco alle righe con i nomi dei giochi, senza linee di separazione: così vedi a colpo d'occhio quali giochi ha la piattaforma, con valutazione, giocatori e anno nelle loro colonne. Filtro, viste e ordinamento per genere continuano a valere. `Tab` salta da un gioco all'altro, `Enter` mostra la vista del gioco del file mantenuto. `x` e `k` agiscono solo sui file; nella finestra un doppio clic o la freccia a destra apre un singolo gioco. Un secondo `z` mostra di nuovo i file; la scelta resta salvata.

La finestra ricorda l'ultima vista scelta e i file di stato o salvataggio confermati (regola 9) in `rom_cleanup_workbench_settings.json` accanto al programma.

| Tasto | Effetto |
| --- | --- |
| Frecce | seleziona una riga, con Maiusc più righe (per esempio tutti i dischi di un gioco) |
| `Tab` / `Maiusc+Tab` | va al gioco successivo / precedente; viene selezionato il primo file del gioco |
| `x` | marca il file per l'eliminazione; si sposta alla fine del suo gioco |
| `k` | mantiene il file; si sposta nella posizione che gli danno le regole |
| `1` `2` `3` | le viste `Da eliminare`, `Rimossi del tutto`, `Tutti i giochi` |
| `z` | mostra solo i nomi dei giochi o di nuovo i file (come l'interruttore `Solo nomi dei giochi`) |
| `Ctrl` + rotellina del mouse | ingrandisce o rimpicciolisce il testo (da 8 a 32 pt, vale finché la finestra resta aperta) |
| `s` | come il pulsante `Impostazioni...`: mostra o nasconde le impostazioni per lingua, priorità, parole da eliminare e ZIP o file normale (vedi [Impostazioni](#impostazioni)) |
| `/` | va al campo del filtro |
| `F12` | come il pulsante `Pulisci...`: con tre caselle di spunta scegli cosa succede (eliminare ROM, togliere il numero davanti ai nomi dei file mantenuti (regola 10) e confermare i presunti file di stato o di salvataggio (regola 9); riscrivere il `gamelist.xml`; eliminare i file multimediali inutilizzati) |
| `f` | sceglie un'altra cartella, dentro la finestra al posto dell'elenco: apri le cartelle con la freccia, scegline una subito con un doppio clic, oppure scrivi un percorso in `Percorso:`, poi `Seleziona` o `Invio`; `Annulla` o `Esc` mantengono la cartella attuale |
| `r` o `F5` | analizza di nuovo, rilegge anche la configurazione |
| `c` | mostra i riconoscimenti |
| `Enter` | in una piattaforma della raccolta: tutto ciò che si sa del gioco evidenziato (anche doppio clic nella finestra); `Enter`, `Esc` o `q` chiude |
| `n` | in una piattaforma della raccolta: segna i file selezionati come `non è un gioco` (per esempio un file BIOS) o lo annulla |
| `g` | in una piattaforma della raccolta: il rapporto gamelist della piattaforma |
| `e` | nella vista del gioco: modifica le informazioni del gioco; `Ctrl+S` salva, `Esc` torna indietro |
| `w` | in una piattaforma della raccolta: scrive il suo `gamelist.xml` dal database (dopo una domanda) |
| `F1` o `?` | mostra o nasconde tutti i tasti |
| `q` o `Esc` | chiude senza eliminare nulla; in una piattaforma di una raccolta entrambi tornano prima alla panoramica; dopo modifiche a mano il programma chiede prima |

Linee orizzontali separano i giochi, e un gioco su due ha lo sfondo grigio scuro. La colonna `Dimensione` mostra la dimensione di ogni file in KB, arrotondata per eccesso come in Esplora file di Windows (`1.234 KB`); `?` significa che non è stato possibile leggere la dimensione. La dimensione viene letta durante l'analisi. I file mantenuti sono mostrati in grassetto verde sotto `Mantieni:`, quelli da eliminare in rosso sotto `Da eliminare`. La finestra mostra testo bianco in Lucida Sans Typewriter 11 pt su sfondo nero. Se il font non è installato, Windows sceglie in silenzio un sostituto. I file spostati a mano hanno lo sfondo marrone e portano la nota `A mano`; mentre la riga è selezionata, appare blu. Le note del programma restano invariate, anche se si riferiscono a un file che hai spostato.

`Rimossi del tutto` nasconde tutti i giochi di cui resta qualcosa, il filtro i giochi che non corrispondono. **I loro file marcati vengono comunque eliminati all'eliminazione**; la conferma ne indica il numero. I giochi che hai modificato a mano restano sempre visibili, a meno che il filtro non li nasconda.

### Filtro

Il campo del filtro a sinistra nella riga in basso restringe la vista attuale ai giochi con un nome di file che contiene il modello. Un gioco resta completo se uno dei suoi file corrisponde. L'elenco si aggiorna poco dopo la digitazione; il contenuto dei file non viene letto.

- `*` sta per un numero qualsiasi di caratteri, `?` per esattamente uno. Tutti gli altri caratteri, compresi `[` e `]`, valgono alla lettera, e maiuscole e minuscole non contano. Gli spazi all'inizio e alla fine contano solo tra virgolette: `" by "` trova `Mario by Mick` ma non `Moby Dick`; senza virgolette `by` li trova entrambi.
- Il modello può comparire in qualsiasi punto del nome: `Beta`, `*Beta*` e `Mario?2` trovano tutti anche `Super Mario 2 (Beta).nes`. Di conseguenza `S*` trova ogni nome che contiene una `S`, non solo i nomi che iniziano con essa.
- `Invio`, `Tab` e la freccia giù tornano all'elenco; `Esc` svuota il filtro e torna all'elenco.
- Finché il cursore è nel campo, i tasti scrivono solo lì: `x`, `k`, `Enter`, `f`, `r`, `F5` ed `Esc` non eseguono le loro funzioni dell'elenco.
- Il filtro resta attivo dopo `F5`, dopo l'eliminazione e dopo la scelta di un'altra cartella. Non viene salvato.

**Il filtro cambia solo la visualizzazione. I file marcati nascosti dal filtro vengono comunque eliminati quando elimini**; la conferma ne indica il numero.

### Impostazioni

Il pulsante `Impostazioni...` nella riga in basso, o `s`, mostra le modifiche più frequenti a `redundanz_config.json` nella finestra principale, al posto dell'elenco dei file. A sinistra ci sono le parole da eliminare e sotto la priorità, perché le parole da eliminare decidono prima della regione; a destra la lingua dell'interfaccia, la scelta tra file normale e file ZIP e i preferiti. `Salva` o `Annulla`, `Esc`, `Ctrl+E` o un altro clic su `Impostazioni...` riportano l'elenco. Nel frattempo il filtro, le viste, `Pulisci...`, `Analizza di nuovo` e `Cartella...` sono bloccati, e `x`, `k`, `Enter` e `F12` non fanno nulla, perché nell'elenco nascosto non cambi niente.

- **Parole da eliminare:** Stabiliscono quali versioni di un gioco vengono eliminate in ogni caso. Separate da virgole, per esempio `Hack, Hacks`. I file che le contengono vengono marcati per l'eliminazione (regola 2).
- **Priorità:** Stabilisce quali versioni regionali hanno la precedenza sulle altre. La regione migliore in alto; le info aggiuntive come `Beta` o `Proto` vanno dopo `none`, così questi file vengono per ultimi (regola 6). Seleziona una voce e spostala con `Su` e `Giù`, rimuovila con `Rimuovi` o con il tasto `Canc`, e aggiungine una nuova con il campo sotto l'elenco e `Aggiungi` (o `Invio`).
- **Lingua dell'interfaccia:** Stabilisce quale lingua parla il programma. Scegli tra le sei lingue. Una nuova lingua vale dal prossimo avvio del programma.
- **Stesso gioco come file normale e come file ZIP:** Stabilisce quale dei due resta quando entrambi sono della stessa versione. `Mantieni il file normale` (predefinito) marca il file ZIP, `Mantieni il file ZIP` marca i file normali (vedi [File ZIP](#file-zip)).
- **Un segno di preferito o di giocato (gamelist.xml) deve prevalere sulla priorità calcolata?** `No, solo un avviso nell'elenco` (predefinito) lascia decidere le regole; un file che deve essere eliminato ed è preferito o ha tempo di gioco secondo il `gamelist.xml` riceve l'avviso `Preferito o giocato – verrà eliminato`. `Sì, tenerli per primi` mantiene, all'interno di un gioco, il file preferito, altrimenti quello con più tempo di gioco; se le regole avevano mantenuto un altro singolo file, questo cede il posto, e i salvataggi seguono il file mantenuto. Vale in generale o per piattaforma (`prefer_played` nella configurazione).

`Salva` scrive il file e analizza di nuovo la cartella se la priorità, le parole o la scelta tra file normale e file ZIP sono cambiate; se hai modificato marcature a mano, il programma chiede prima, perché queste modifiche vanno perse. Tutte le altre voci del file restano come sono. I valori errati, come un elenco di regioni vuoto o la stessa regione due volte, vengono segnalati, non viene scritto nulla e le impostazioni restano aperte. Se il file non si può leggere, le impostazioni non si aprono, così da non poter sovrascrivere voci che non conoscono. Con `--config` le impostazioni modificano quel file; con `--priority` per questa esecuzione resta valida la priorità indicata lì.

È problematico solo ciò per cui qualcosa può andare perso senza volerlo. Ciò che chiedono le parole da eliminare è voluto, e un file il cui contenuto si trova in un file mantenuto (`Contenuto identico a …`) non va perso. Un gioco conta come problematico se

- nessuno dei suoi file verrebbe mantenuto senza che le parole da eliminare lo chiedano (un gioco che se ne va del tutto per le parole da eliminare o come salvataggio senza ROM sta in `Rimossi del tutto`, ma non è problematico),
- il contenuto di uno ZIP marcato non compare altrove (`Il contenuto del gioco differisce dalla versione mantenuta`),
- uno ZIP è danneggiato, cifrato o non leggibile,
- un file viene mantenuto come possibile file di stato o salvataggio (regola 9),
- le regole hanno deciso solo per `Parità` e il file marcato ha un contenuto diverso,
- più ZIP della stessa versione hanno contenuto diverso,
- i nomi dei file scrivono il gioco in modo diverso (`Title 1-2` e `Title 12`) e un file marcato di una grafia diversa da ogni file mantenuto ha un contenuto diverso,
- un file marcato ha un tipo di file diverso da quelli mantenuti (`.nes` e `.sfc`) e il suo contenuto non si trova in nessun file mantenuto.

Se una parola da eliminare marca un file, questo non rende il gioco problematico in nessuno di questi casi.

La finestra usa `tkinter`, che fa parte della normale installazione di Python su Windows. Se manca, il programma lo segnala e non elimina nulla.

## Dopo la pulizia automatica

Anche dopo la pulizia automatica possono restare versioni ridondanti di un gioco. Il modo più semplice per trovarle è il filtro (tasto `/` e poi il nome del gioco). Dopo puoi marcare i file che vanno ancora eliminati.

## Versione per terminale (Linux)

Lo stesso programma funziona anche in un terminale di testo, per esempio tramite SSH (PuTTY, MobaXterm), in `tmux` o sulla console di Linux. Mostra lo stesso elenco, applica le stesse regole e condivide con la finestra `redundanz_config.json`, `rom_cleanup_workbench_settings.json` e `translations.py`.

Su Linux si avvia da sola quando non c'è un display grafico (né `DISPLAY` né `WAYLAND_DISPLAY` sono impostate, come tramite SSH). `--tui` la avvia ovunque altrove, anche su Windows; usalo dove esiste un display grafico ma vuoi il terminale, per esempio in MobaXterm o sotto WSL.

Richiede [Textual](https://textual.textualize.io/) (testato con 8.2.8). Come installarlo e avviare il programma è descritto in [Installazione](#installazione) e [Uso](#uso).

Senza Textual il programma lo dice e non elimina nulla. Lo schermo ha le righe della finestra dall'alto in basso: la riga verde del titolo con la cartella, la piattaforma con i tasti principali, l'elenco, il campo filtro con l'interruttore `Solo nomi dei giochi`, le tre viste e la riga verde di stato. Nell'elenco ogni gioco inizia con il suo nome in grassetto, seguito da trattini fino al bordo destro; un avviso come `Grafie diverse del nome` sta in questa riga. In un terminale stretto, per esempio le 80 colonne di PuTTY, i nomi dei file e gli avvisi lunghi vanno a capo nella loro colonna invece di uscire dallo schermo. `Niente da fare.` lampeggia con il lampeggio proprio del terminale; in PuTTY il testo lampeggiante va forse prima attivato. Domande e messaggi compaiono in una cornice sopra l'elenco, con pulsanti nella lingua del programma; `No` è preselezionato.

A destra della piattaforma ci sono i tasti principali; `F1` o `?` li mostra tutti, ordinati per tema. La finestra e la versione per terminale hanno gli stessi tasti.

| Tasto | Effetto |
| --- | --- |
| Frecce | seleziona una riga, con Maiusc più righe |
| `Tab` / `Maiusc+Tab` | gioco successivo / precedente; viene selezionato il suo primo file |
| `x` / `k` | marca i file selezionati per l'eliminazione / li mantiene |
| `1` `2` `3` | le viste `Da eliminare`, `Rimossi del tutto`, `Tutti i giochi` |
| `z` | mostra solo i nomi dei giochi o di nuovo i file (come l'interruttore `Solo nomi dei giochi`) |
| `/` | va al campo del filtro |
| `F12` | pulire: con tre caselle di spunta scegli cosa succede (come `Pulisci...`; la `barra spaziatrice` spunta o toglie la spunta, `Tab` passa oltre) |
| `f` | sceglie un'altra cartella: `Destra` o `Spazio` apre una cartella, `Sinistra` la chiude, `Invio` o un doppio clic la sceglie; si può anche scrivere un percorso |
| `s` | impostazioni: `Maiusc+Su`/`Maiusc+Giù` spostano una regione, `Canc` la rimuove, `Ctrl+S` salva, `Esc` annulla |
| `r` o `F5` | analizza di nuovo, rilegge anche la configurazione |
| `c` | mostra i riconoscimenti |
| `Enter` | in una piattaforma della raccolta: tutto ciò che si sa del gioco evidenziato (anche doppio clic nella finestra); `Enter`, `Esc` o `q` chiude |
| `n` | in una piattaforma della raccolta: segna i file selezionati come `non è un gioco` (per esempio un file BIOS) o lo annulla |
| `g` | in una piattaforma della raccolta: il rapporto gamelist della piattaforma |
| `e` | nella vista del gioco: modifica le informazioni del gioco; `Ctrl+S` salva, `Esc` torna indietro |
| `w` | in una piattaforma della raccolta: scrive il suo `gamelist.xml` dal database (dopo una domanda) |
| `F1` o `?` | mostra o nasconde tutti i tasti (anche `?`, perché alcuni terminali tengono `F1` per il proprio aiuto) |
| `q` o `Esc` | chiude senza eliminare nulla; in una piattaforma di una raccolta entrambi tornano prima alla panoramica; dopo modifiche a mano il programma chiede prima |
| In una domanda | `Sinistra`/`Destra` scelgono un pulsante, `Invio` lo preme, `Esc` risponde `No` |

Funziona anche il mouse: un clic seleziona una riga, la rotellina scorre, e le viste e i pulsanti si possono cliccare. Le lettere scritte in un campo restano nel campo, anche se digitate velocemente o incollate: una `x` nel filtro non marca mai un file.

**Colori e caratteri.** Con 256 colori o più, la versione per terminale usa i colori della finestra, ma nero dietro ogni gioco (niente strisce). Dove il terminale ha solo 16 colori (`TERM=xterm`, `TERM=linux`), passa a semplici colori ANSI: selezione blu, righe di titolo e di stato verdi, file mantenuti verdi e file marcati rossi, righe marroni con testo nero modificate a mano. Sulla console di Linux, in terminali come `vt100` e quando la locale indica un set di caratteri diverso da UTF-8 (per esempio `en_US` o `de_DE.ISO-8859-1`), disegna solo caratteri ASCII: viste come `(*)`, cornici fatte di `+`, `-` e `|`. `--ascii` lo impone. Se il terminale mostra solo grigio e nero, `echo $TERM` dice come si presenta il terminale. PuTTY si presenta come `xterm` (16 colori); per i colori della finestra imposta *Connection → Data → Terminal-type string* su `xterm-256color`. MobaXterm si presenta come `xterm-r6` (un vecchio xterm con 8 colori); lì scegli `xterm-256color` nella sessione in *Edit session → Terminal settings → Terminal type*, o per le nuove sessioni in *Settings → Configuration → Terminal*, e riapri la sessione. Con qualsiasi terminale funziona anche `export TERM=xterm-256color` nel `~/.bashrc` del computer su cui gira il Workbench. Nomi di file e testi in altre scritture, come il giapponese, richiedono comunque un terminale e un font in grado di mostrarli.

Differenze rispetto alla finestra: niente zoom del testo proprio, perché il font appartiene al terminale; alcuni terminali fanno zoom da soli, MobaXterm per esempio con `Ctrl` e la rotella del mouse, in PuTTY si fa in *Window → Appearance*; e i giochi non sono a strisce ma iniziano con una linea tratteggiata. Con 16 colori le righe verdi hanno testo nero, che resta leggibile su un verde chiaro. Durante l'eliminazione, la versione per terminale elimina in background e mostra la barra di avanzamento; tutti i tasti sono bloccati finché non ha finito. La finestra e la versione per terminale conservano la vista e i file di salvataggio confermati nello stesso `rom_cleanup_workbench_settings.json`.

## Configurazione: `redundanz_config.json`

Il file si trova accanto al programma e viene riletto a ogni analisi. Lingua, priorità, parole da eliminare e la scelta tra file normale e file ZIP si cambiano più facilmente nella finestra con `Impostazioni...` (vedi [Impostazioni](#impostazioni)). Nel file stesso basta cambiare l'ordine in `region_priority` e salvare il file:

```json
"region_priority": ["USA", "Europe", "none", "Japan", "Beta"],
"delete_tags": [],
"prefer_zip": false,
"prefer_played": false,
```

Se il file contiene un errore, per esempio una voce scritta male, non avviene nessuna analisi e non viene eliminato nulla. Il file fornito è così: la lingua è l'inglese, la priorità USA, Europe, none, Japan, Beta, non ci sono parole da eliminare, accanto a un file ZIP resta il file normale e i preferiti e i giochi giocati ricevono solo un avviso. I file senza regione vengono quindi prima di quelli giapponesi. Se manca il file o una voce, valgono gli stessi valori predefiniti.

- `language`: la lingua della finestra, delle note e dell'output nel terminale (vedi sotto).
- `region_priority`: regioni e info aggiuntive, la migliore per prima. `none` sta per i file senza una regione nota; funzionano anche le parole delle altre lingue (`keine`, `nessuna`, `ninguna`, `aucune`, `なし`). Info aggiuntive come `Beta` dopo `none` mettono questi file per ultimi (regola 6); `Beta` vale anche per `Beta 2`.
- `region_aliases`: altre grafie di una regione, per esempio `Europa` per `Europe`. Sono incluse anche le forme brevi `U`, `E` e `J` dei nomi GoodTools come `Title (J) [o1].nes`.
- `delete_tags`: le parole da eliminare, info aggiuntive che portano sempre all'eliminazione (regola 2). Per impostazione predefinita l'elenco è vuoto. Una parola da eliminare conta come parola intera in qualsiasi punto di una parentesi: `Hack` corrisponde a `(Hack)`, `(Hack 2)`, `(Hack by Someone)` e `(Micks Hack)`, ma non a `(Hacks)` o `(Hackers)`, né a una parola fuori dalle parentesi come in `Hack Attack (USA)`; chi vuole eliminare gli hack inserisce quindi sia `Hack` sia `Hacks`.
- `part_tags`: parti di una versione, per esempio `Disc 1`.
- `prefer_zip`: `false` (predefinito) mantiene il file normale quando un gioco esiste come file normale e come file ZIP della stessa versione, `true` mantiene il file ZIP.
- `prefer_played`: `false` (predefinito) lascia decidere le regole per i preferiti e i giochi giocati e dà solo un avviso, `true` preferisce tenere il file preferito o con più tempo di gioco (vedi [Impostazioni](#impostazioni)).

I file più vecchi possono contenere ancora `low_priority_tags`, info aggiuntive con la priorità più bassa. Il programma legge le sue voci come se stessero alla fine di `region_priority`, dopo `none`; le impostazioni le spostano lì quando salvano, e la voce scompare.

### Lingua

```json
"language": "de",
```

| Valore | Lingua |
| --- | --- |
| `en` | inglese (predefinita) |
| `de` | tedesco |
| `it` | italiano |
| `es` | spagnolo |
| `fr` | francese |
| `ja` | giapponese |

La lingua vale per la finestra, le note e l'output nel terminale, e il programma la legge all'avvio: dopo averla cambiata, chiudi il programma e riavvialo. `F5` non cambia la lingua. Un valore sconosciuto conta come errore nella configurazione, come descritto sopra. Le regole decidono allo stesso modo in ogni lingua. I testi si trovano in `translations.py`.

Per il giapponese Windows mostra i caratteri con un font sostitutivo, perché Lucida Sans Typewriter non ha caratteri giapponesi.

## Regole

Alcuni file il programma li ignora del tutto: non compaiono da nessuna parte e non vengono mai eliminati. Contano come parentesi `( )`, `[ ]` e `{ }`, ovunque allo stesso modo: per il nome del gioco, la priorità, le versioni e le parole da eliminare.

- I file il cui nome inizia con `gamelist`, senza distinzione tra maiuscole e minuscole. Non sono file ROM.
- I file nascosti: nomi che iniziano con un punto, come `.xxx` o `.DS_Store`, e file con l'attributo di Windows «nascosto».

1. I file vanno insieme se il testo prima della prima parentesi è uguale. Maiuscole e minuscole, spazi, trattini e trattini bassi non contano, quindi `Pac-Man` = `Pac Man` = `Pac_Man` = `PacMan`. Così vale anche `Title 1-2` = `Title 12`. Inoltre valgono come uguali `und` = `and` = `&` = `&&`, `Sullivan's` = ``Sullivan`s`` = `Sullivan´s` = `Sullivans` (gli apostrofi non contano), i numeri romani da `I` a `IX` come parola intera uguali a `1`-`9` (`Final Fantasy VII` = `Final Fantasy 7`; da `X` in poi restano come sono, perché `Mega Man X` e `Mega Man 10` sono due giochi) e `The Title` = `Title The` = `Title, The` = `Title`. Un `The` in mezzo al nome conta invece. Allo stesso modo vale `vs` = `vs.` = `versus`. Un numero davanti al nome, per esempio da una raccolta numerata, non conta: `057 Robocop vs Terminator` = `057 - Robocop vs Terminator` = `Robocop vs Terminator`. Se il nome è fatto solo del numero (`1942`) o il numero è attaccato alla parola (`2Fast`), resta parte del nome; `4 in 1` e `3 in 1` restano giochi diversi. Poiché i nomi coincidono allora solo grazie al confronto, il gioco conta come problematico (`Grafie diverse del nome`), se un file marcato dell'altra grafia ha un contenuto diverso da quelli mantenuti.
2. I file con una parola da eliminare (`delete_tags`, nessuna come predefinito, per esempio `Hack` e `Hacks`) vengono sempre marcati, anche se è l'unico file del gioco. `k` mantiene comunque un tale file. L'avviso dice allora `Eliminato per la parola da eliminare (Hack) - come richiesto`; per questi file non c'è un avviso sul contenuto, il loro contenuto deve sparire. Eccezione: se una parentesi nomina più regioni e una di esse è esattamente la parola da eliminare, ma un'altra è una regione del tuo elenco di priorità, la parola da eliminare non vale per quella parentesi. `(Japan, USA)` è anche la versione USA: con la parola da eliminare `Japan` e `USA` nell'elenco resta e viene classificata come versione USA; `(Japan)` da solo continua a essere marcato.
3. Tra i file rimanenti viene mantenuto quello con la voce migliore in `region_priority`. All'interno di una parentesi conta la voce migliore: con `(USA, Japan)` la migliore delle due. Tra parentesi diverse conta la peggiore: `(USA) (Beta)` vale come `Beta` (regola 6).
4. Tutti i file della stessa versione vengono mantenuti insieme, per esempio `(Disc 1)` e `(Disc 2)` oppure `.cue` e `.bin`. Tutto il resto viene marcato. Eccezione: se solo una parte di questi file ha un numero davanti al nome (`073 Batman (USA).sfc` e `Batman (USA).sfc`), restano quelli con il numero e gli altri vengono marcati (`Preferito il nome con numero`). Seconda eccezione: se due file normali con la stessa estensione e le stesse parentesi hanno lo stesso contenuto, per esempio `Bard's Tale, The (USA).nes` e `Bard's Tale  The (USA).nes`, ne resta uno solo; l'altro viene marcato (`Contenuto identico a …`). Resta quello con un salvataggio, in una raccolta altrimenti quello con preferito, tempo di gioco, conteggio delle partite o informazioni dal `gamelist.xml`, altrimenti quello senza doppi spazi nel nome, altrimenti il primo secondo la regola 8. `(Disc 1)` e `(Disc 2)` oppure `.cue` e `.bin` non contano mai come copie l'uno dell'altro.
5. Una regione che non è in `region_priority` vale come `none`. Questo vale anche per indicazioni come `(Rev 1)`.
6. Le info aggiuntive come `Beta`, `Proto` o `Alpha` si scrivono in `region_priority` dopo `none`. I file che le contengono vengono dopo tutti gli altri, anche dopo i file senza regione, e nell'ordine dell'elenco: con `none, Beta, Proto` una Beta viene prima di un Proto. Vengono mantenuti solo se non c'è un file migliore del gioco. Tra di loro conta di nuovo la regione, poi la versione della regola 7, poi il numero dopo l'info aggiuntiva: `Beta 2` vince su `Beta 1`, e `Beta 1` su `Beta` senza numero. I numeri sono confrontati numericamente (`Beta 10` prima di `Beta 9`). Il file che perde riceve la nota `Beta precedente`.
7. A parità di priorità vince il numero di versione più alto, confrontato numericamente (`v1.10` prima di `v1.9`). Tra parentesi sono riconosciuti `v1.1`, `Ver 1.1`, `Version 1.1`, `Rev 1` e `Rev A`; nel nome del gioco solo la forma `Title v1.1`, anche con `-` o `_` al posto dello spazio. Un file senza versione perde contro uno con versione. La regione conta prima della versione.
8. Dopo di che vince il file con un numero davanti al nome (`073 Batman` prima di `Batman`), poi quello con meno informazioni aggiuntive, poi un file senza ZIP (con `prefer_zip`: un file ZIP), poi l'ordine alfabetico. Il rapporto mostra allora `Parità`.
9. Un file più piccolo di 1/4 del file più grande del gioco viene messo da parte prima delle regole da 3 a 8 e mantenuto: potrebbe essere un file di stato o di salvataggio. Non può quindi né essere eliminato né scalzare la vera ROM, per esempio `1941.state` il file `1941.zip`. La colonna degli avvisi mostra allora `Possibile file di stato o salvataggio` e il gioco conta come problematico. Un tale gioco compare in `Da eliminare` e `Tutti i giochi`, anche se nessuno dei suoi file è marcato. All'eliminazione il programma conferma tutti gli altri file sospetti come legittimi: restano dove sono, continuano a non essere mai eliminati e non compaiono più in `Da eliminare`, anche dopo `F5` o un riavvio. La conferma ne indica il numero. Il programma li ricorda con percorso e dimensione in `rom_cleanup_workbench_settings.json`; se la dimensione cambia, il file torna sospetto. Se nulla è marcato, `F12` propone di confermarli senza eliminare nulla. Gli ZIP contano con la loro dimensione decompressa. Ciò non vale per un piccolo file normale accanto a un grande file normale della sua stessa versione, per esempio un `.cue` accanto al suo `.bin`, né per un file con la stessa estensione del file più grande (un piccolo `.nes` accanto a un grande `.nes` è una ROM su cui decidono le regole da 3 a 8), né per i file marcati per `delete_tags` o per uno ZIP difettoso. Con `x` puoi comunque marcare il file a mano. I salvataggi con un'estensione tipica (`.srm`, `.sav`, `.eep`, `.mpk`, `.fla`, `.sra`, `.rtc`, `.dsv`, `.mcr`, `.state`, `.state1` …, `.state.auto`, `.st0` …, `.ss0` …) non rientrano in questa regola: un emulatore carica un salvataggio solo se si chiama esattamente come la ROM (senza estensione). Un salvataggio resta quindi solo se un file mantenuto ha esattamente questo nome, per esempio `Mario Kart 64 (USA).srm` accanto a `Mario Kart 64 (USA).n64`. Ogni altro viene marcato, anche uno di un'altra regione o di un'altra versione come `Mario Kart 64 (U) [!].mpk`, con l'avviso `Salvataggio senza un file ROM con lo stesso nome`. Le parole da eliminare valgono anche per i salvataggi.
10. All'esecuzione, dopo l'eliminazione, a ogni file mantenuto viene tolto il numero davanti al nome, con gli spazi, punti, trattini o trattini bassi che seguono: `073 Batman (USA).sfc` diventa `Batman (USA).sfc`, `057 - Robocop.md` diventa `Robocop.md`. La conferma indica prima il numero di file e un esempio; se nulla è marcato, `F12` chiede solo della rinomina. Il numero resta se al gioco appartiene un file `.cue`, `.gdi`, `.m3u`, `.mds`, `.toc` o `.ccd` (nomina i nomi dei file nel suo contenuto) o se il nome senza numero è già occupato; la conferma indica anche questo numero. Il contenuto degli ZIP non viene rinominato. Nella riga del titolo di un gioco il nome compare nella grafia del primo file mantenuto (`Street Fighter II` o `Street Fighter 2`), sempre senza numero; se sposti file con `k` o `x`, il titolo si adegua. Un numero conta come numero di elenco solo quando è chiaro: con uno zero iniziale (`057`), con un separatore dopo (`057 - `, `283. `) o se lo stesso gioco c'è anche senza numero (`283 Dynamite Bowl` accanto a `Dynamite Bowl (J)`); se un numero di un gioco è chiaro, tutti i suoi numeri contano come numeri di elenco. Altrimenti il numero appartiene al titolo e resta, nel nome del file come nella riga del titolo: `1080 Snowboarding`, `720 Degrees`.

## File ZIP

Ogni file ZIP viene letto per intero, anche se è l'unico file di un gioco. Il suo contenuto viene confrontato con gli altri file del gioco tramite SHA-256.

- **Stesso contenuto di un file mantenuto:** il file ZIP viene marcato e il rapporto indica il file con lo stesso contenuto.
- **Se dopo la selezione restano uno ZIP e un file normale:** lo ZIP viene sempre marcato, anche con contenuto diverso, se è l'unico file che contiene una parte come `(Disc 1)` o se non è leggibile.
- **Con `Mantieni il file ZIP` (`prefer_zip`):** È il contrario: accanto a un file ZIP leggibile della stessa versione vengono marcati i file normali (`Preferito il file ZIP`). Se il contenuto di un tale file non compare in nessuno ZIP mantenuto, il rapporto mostra `Il contenuto del gioco differisce dal file ZIP mantenuto` e il gioco è considerato problematico (`Il contenuto di un file normale marcato non viene mantenuto`). Uno ZIP non leggibile non scalza nessun file normale. La priorità viene comunque prima: un file normale `(USA)` vince su uno ZIP `(Japan)`.
- **Più ZIP della stessa versione con contenuto diverso:** vengono mantenuti tutti e il rapporto lo segnala.
- **Marcato, ma il contenuto non compare in nessun file mantenuto:** il rapporto mostra `Il contenuto del gioco differisce dalla versione mantenuta`. Il file resta marcato.
- **Nessuna regione o versione nel nome dello ZIP:** l'informazione viene presa dai file nello ZIP, purché abbiano lo stesso nome del gioco.
- **ZIP danneggiato o cifrato:** il file viene sempre marcato, anche se è l'unico file del gioco. Il contenuto di uno ZIP cifrato non viene verificato.
- **ZIP bloccato o metodo sconosciuto (per esempio Deflate64):** questo non dice nulla sullo stato del file. Senza un file normale del gioco viene mantenuto e indicato nel rapporto.

## Sviluppare il programma con Claude Code

Il programma è software libero: puoi clonare il repository e svilupparlo ulteriormente con [Claude Code](https://claude.com/claude-code), senza programmare di persona. È anche così che è stato scritto.

1. Installa Claude Code. Serve un abbonamento a Claude o un account per l'API di Claude. Su Windows in PowerShell:

   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```

   Su Linux:

   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   ```

2. Clona il repository e avvia Claude Code al suo interno:

   ```bash
   git clone https://github.com/arved9926/rom-cleanup-workbench.git
   cd rom-cleanup-workbench
   claude
   ```

3. Descrivi con parole tue che cosa deve cambiare, per esempio "Aggiungi un'opzione che mostra solo i file ZIP". Claude Code legge il codice, propone modifiche e chiede prima di cambiare file o eseguire comandi. Poi fagli eseguire i test (`python -m unittest` nella cartella `Rom Cleanup Workbench`) e prova la modifica su una copia della tua raccolta.

I piani delle modifiche precedenti si trovano in `docs/`. Chi distribuisce le proprie modifiche deve pubblicarle anch'esse sotto la GPL.

## Licenza ed esclusione di responsabilità

Copyright (C) 2026 M. Kärcher

Rom Cleanup Workbench è software libero: puoi ridistribuirlo e/o modificarlo secondo i termini della GNU General Public License pubblicata dalla Free Software Foundation, nella versione 3 della licenza o (a tua scelta) in qualsiasi versione successiva. Il testo completo si trova in [LICENSE](<../LICENSE>); ha valore legale solo questo testo originale inglese.

**Uso a proprio rischio.** Il programma elimina file e non è prevista alcuna garanzia; chi lo usa si assume tutti i rischi che ne derivano. Consigliamo vivamente di usarlo solo su una copia della propria raccolta di ROM.

## Riconoscimenti

- Idea: M. Kärcher
- Programmazione: Claude Code

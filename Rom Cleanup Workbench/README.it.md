<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

[English](README.md) · [Deutsch](README.de.md) · **Italiano** · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

**Guida per l'utente con schermate:** [PDF](<docs/Rom Cleanup Workbench - Guida utente.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guida utente.docx>)

**Tutorial per iniziare** (undici lezioni su una raccolta di prova creata da `make_tutorial_collection.py`): [PDF](<docs/Rom Cleanup Workbench - Tutorial (Italiano).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Italiano).docx>)


Trova i file ROM doppi in una cartella in base al nome del gioco e mette tutto ciò che deve restare in una copia pulita, la copia master. La tua raccolta viene solo letta.
Richiede Python 3.10 o successivo. La finestra non ha bisogno di pacchetti aggiuntivi; la versione per terminale per Linux richiede Textual (vedi [Versione per terminale (Linux)](#versione-per-terminale-linux)).
Il programma parla inglese, tedesco, italiano, spagnolo, francese e giapponese (vedi [Lingua](#lingua)).

**Importante:** Il programma legge soltanto la tua raccolta; ciò che scrive finisce nel repository di giochi accanto (database, copia master). Unire (`j`), rinominare (`F2`) e uniformare (`v`) vengono solo pianificati ed eseguiti nella copia master; l'arricchimento da altre raccolte annota informazioni e file multimediali nel database. L'esportazione (`b`) legge la copia master. Nella raccolta il programma non scrive nulla.

## Installazione

Non serve un account GitHub. Ogni comando sta in un riquadro a sé; scrivilo così e premi Invio.

### Windows

**Il modo più semplice: il pacchetto di installazione.** In una release accanto al codice sorgente c'è `RomCleanupWorkbench-<versione>-Setup.exe`. Un doppio clic installa la finestra senza Python e senza diritti di amministratore in `%LOCALAPPDATA%\Programs`, con una voce nel menu Start, a richiesta un collegamento sul desktop e una voce in “App installate”; il setup parla le sei lingue del programma. Le impostazioni stanno poi in `%APPDATA%\Rom Cleanup Workbench`; la disinstallazione lascia loro e ogni Game-Repository al loro posto. Senza setup funziona anche con `RomCleanupWorkbench-<versione>.zip`: decomprimilo e avvia `RomCleanupWorkbench.exe`. Al primo avvio Windows avvisa perché il programma non è firmato (“Windows ha protetto il PC”): Ulteriori informazioni, poi Esegui comunque. La versione per terminale non è inclusa; chi la vuole su Windows installa come descritto sotto.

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

**Il modo più semplice: il pacchetto di installazione.** In una release accanto al codice sorgente ci sono due pacchetti per PC con x86_64 (i soliti PC e portatili); funzionano sulle distribuzioni comuni dal 2022 circa in poi (Ubuntu, Mint, Debian, Fedora, openSUSE, Arch …) e non hanno bisogno né di Python né di Textual. Con uno schermo grafico il programma apre la finestra, via SSH o sulla console la versione per terminale. Le impostazioni stanno in `~/.config/rom-cleanup-workbench`.
- `RomCleanupWorkbench-<versione>-x86_64.AppImage`: un unico file. Rendilo eseguibile con `chmod +x RomCleanupWorkbench-*.AppImage`, poi avvialo. Se al sistema manca FUSE (un messaggio con “libfuse.so.2”), installa il pacchetto `libfuse2` (su Ubuntu dalla 24.04 `libfuse2t64`) oppure avvialo con `--appimage-extract-and-run`.
- `rom-cleanup-workbench-<versione>-linux-x86_64.tar.gz`: decomprimilo con `tar -xzf rom-cleanup-workbench-*.tar.gz`, poi avvia `./rom-cleanup-workbench` nella cartella decompressa. `./install.sh` crea una voce nel menu del desktop e il comando `rom-cleanup-workbench`, solo per te e senza sudo; `./install.sh --remove` toglie di nuovo entrambi.

Chi preferisce lavorare con il codice sorgente installa come segue.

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

### Docker (per esempio su un Synology)

Su un NAS con Docker, su Synology il Container Manager, la versione per terminale gira in un proprio container. Allora non servono né Python né Textual sul NAS; il container porta entrambi e vede solo le cartelle che gli dai. I comandi li digiti via SSH; lì Docker ha bisogno di `sudo`.

1. **Portare il programma sul NAS,** con `git clone` come sotto Linux oppure come file ZIP, estratto sotto Windows e copiato in una condivisione. Poi passa alla cartella del programma, per esempio:

   ```bash
   cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

2. **Costruire l'immagine** (una volta, e dopo ogni nuova versione del programma); più breve con `sh rebuild-container.sh`, che costruisce nella cartella del programma da qualsiasi punto, chiede `sudo` e poi elimina la vecchia immagine:

   ```bash
   sudo docker build -t rom-cleanup-workbench .
   ```

3. **Avviare** con lo script `workbench-docker.sh` e la cartella che il programma deve aprire (un Game-Repository o una raccolta). `-m` dà al container altre cartelle, per esempio la cartella in cui raccolte e Game-Repository stanno una accanto all'altra. Più breve: `sh start-container.sh` con gli stessi argomenti; senza argomenti li prende da `start-container.conf` accanto (un argomento per riga, per esempio `-m` e sotto la cartella), che sta solo sul NAS e non va nel repository:

   ```bash
   sudo sh workbench-docker.sh -m /volume1/games/Test /volume1/games/Test/Game-Repository
   ```

Lo script monta ogni cartella sotto il suo stesso percorso, perché il database ricorda percorsi che al prossimo avvio devono tornare a coincidere. Senza cartella il programma apre l'ultima aperta; questa deve allora essere data con `-m`. Le impostazioni e `redundanz_config.json` stanno in `~/.rom-cleanup-workbench` dell'utente che chiama `sudo` (un altro posto con `WORKBENCH_CONFIG=…`), perché il programma stesso sta nell'immagine. Il programma gira con l'ID utente di questo utente, quindi Golden Copy ed esportazioni appartengono a lui e non a `root`. Senza script vale lo stesso: `docker run -it` con `--user`, una cartella per `/config` e ogni cartella sotto il suo stesso percorso.

Un Game-Repository creato sotto Windows non va nel container: conosce la raccolta sotto un percorso Windows (`O:\…`), e il programma lì non lo apre. Creane uno proprio per il container aprendo la raccolta nel container.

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
| `--yes` | senza finestra: aggiorna la copia master del repository di giochi senza chiedere; la raccolta viene solo letta. Una cartella senza repository di giochi riceve un messaggio |
| `--scan-all` | senza finestra: scansiona tutte le cartelle di piattaforma della raccolta nel database del suo repository di giochi (si indica il repository di giochi o la cartella `roms`); non elimina nulla |
| `--deep-scan` | con `--scan-all`: scansione profonda, rilegge ogni file invece dei soli file nuovi e modificati (`--full` funziona ancora) |
| `--all` | con `--report-only`: mostra anche i giochi senza file marcati |
| `--tui` | usa la versione per terminale invece della finestra (automatico su Linux senza display grafico) |
| `--ascii` | versione per terminale solo con caratteri ASCII (automatico sulla console di Linux); implica `--tui` |

Le opzioni della riga di comando e il loro aiuto (`--help`) sono sempre in inglese.

I test si eseguono con `python -m unittest`.

## La raccolta: molte piattaforme e il database

Di solito i giochi stanno in una cartella comune, divisi per piattaforma, come `roms/nes`, `roms/snes`, `roms/n64`. Se scegli questa cartella `roms` o il suo repository di giochi (vedi sotto), il programma mostra la **panoramica** di tutte le piattaforme. Da allora parte senza cartella sempre con la panoramica dell'ultimo repository di giochi usato, anche se per ultima era aperta una piattaforma o hai scelto direttamente una cartella di piattaforma; lo ricorda quando scegli e a ogni chiusura. Una cartella `roms` è una cartella che ha già un repository di giochi o un database della versione 0.24, oppure che non contiene essa stessa file ROM ma sottocartelle. I file di accompagnamento come `info.txt`, immagini o PDF non contano come file ROM. Una cartella di piattaforma il programma la apre solo come parte della sua raccolta. Ogni altra cartella la rifiuta con un messaggio: una cartella singola senza raccolta non la analizza più.

**Il repository di giochi.** Il programma non scrive nulla nella tua raccolta. Tutto ciò che scrive sta in una cartella propria accanto a essa, il repository di giochi:

```
Game-Repository/
+--- Originals/     la tua raccolta (la cartella roms); solo letta, può stare anche altrove
+--- Database/      repository.json (dove sta la raccolta) e il database con scansioni, marcature e piano
+--- Golden Copy/   creata dal programma (F12): solo ciò che resta, nomi standard, un nuovo gamelist.xml
+--- Targets/       solo su richiesta (b): Batocera/roms, Anbernic Linux/Roms, Anbernic Android/ROMs
```

**Il piano.** Ciò che decidi resta come piano nel database e agisce solo nella copia master: marcature (`x`, `k`), unioni (`j`, `v`), nomi (`F2`), sistemi (`t`), informazioni di gioco modificate (`e`) e arricchite. Ogni parte si può annullare: `x`/`k` di nuovo, `j` sulla cartella che confluisce in un'altra, `F2` con il campo vuoto, `t` con il campo vuoto, `Collezioni...` → `Rimuovi` con *Annulla*. `F12` ne crea la copia master, `b` dalla copia master le esportazioni.

Se scegli una cartella `roms` che non ha ancora un repository di giochi, il programma chiede se crearne uno e propone una cartella accanto alla raccolta: `Game-Repository` (o `Game-Repository <nome>` se esiste già). Se la cartella `roms` si chiama `Originals`, è la cartella che la contiene. `Crea` accetta la proposta, `Altrove...` sceglie un'altra cartella, `Annulla` non crea nulla. Poi chiede un nome per il repository di giochi; è proposto il nome della cartella `roms` (o della cartella che la contiene, se si chiama `roms` o `Originals`). Il nome sta in `repository.json`, nella riga del titolo e nel menu per cambiare. Il repository di giochi non può stare dentro la raccolta stessa. Se la raccolta sta nel repository di giochi, il suo percorso è salvato relativo in `repository.json`, altrimenti completo; così può stare anche su un altro disco. La riga del titolo della panoramica nomina entrambe le cartelle: `Repository di giochi: …   Raccolta: …`.

**Un Game-Repository resta sul suo sistema operativo.** `repository.json` annota se è stato creato sotto Windows o sotto Linux; per quelli più vecchi lo si ricava dal percorso della raccolta (`O:\…` o `\\NAS\…` significa Windows, `/volume1/…` significa Linux). I percorsi al suo interno valgono solo sul proprio sistema, e il programma non li traduce. Se apri un Game-Repository dell'altro sistema, il programma lo rifiuta con un messaggio, nella finestra, nella versione per terminale e sulla riga di comando. Al suo posto non ne crea nemmeno uno nuovo, e `repository.json` resta invariato. Se la raccolta sta nel Game-Repository e il suo percorso vi è quindi relativo, funziona su entrambi i sistemi. Per provare sotto Linux, copia la raccolta e crea lì un Game-Repository proprio.

**Più repository di giochi.** Il programma ricorda ogni repository di giochi aperto. Se ne conosce almeno due, `f` (o `Cartella...`) nella panoramica mostra prima un piccolo menu con i loro nomi; un clic apre quello scelto, `Altro...` sceglie una cartella come prima. Un repository di giochi che non esiste più manca dal menu. In una piattaforma `Esc` porta prima alla panoramica; lì si cambia.

**Passaggio dalla 0.24.** Fino alla versione 0.24 il database stava nella cartella nascosta `.rom_cleanup_workbench` della cartella `roms`. Quando si crea il repository di giochi viene copiato per intero in `Database`, con tutte le scansioni, le modifiche a mano e le impostazioni proprie; non serve una nuova scansione. Quello vecchio resta e non viene più usato; un messaggio dice che puoi eliminarlo.

**Il database.** Il database SQLite nella cartella `Database` conserva i risultati di ogni scansione: file, dimensioni, date di modifica, il contenuto degli ZIP con i checksum. Da questi il programma ricalcola in un attimo le decisioni quando apre una piattaforma. Le impostazioni cambiate agiscono quindi subito, senza nuova scansione. Inoltre contiene le modifiche a mano (`k`/`x`), le impostazioni proprie delle singole piattaforme e il piano. Conta la cartella: se una cartella di piattaforma non esiste più, la panoramica all'apertura elimina tutto ciò che il database sapeva di essa, comprese impostazioni proprie e `senza giochi`. Una nuova cartella con lo stesso nome ricomincia da capo. Anche una cartella rinominata in Esplora risorse ricomincia da capo; `F2` stabilisce il nome nella copia master senza rinominare la cartella. Se la cartella `roms` stessa non è raggiungibile, per esempio un disco di rete senza connessione, non viene eliminato nulla.

**La panoramica** mostra per ogni piattaforma: file e giochi; sotto `Eliminare` le ROM in più marcate da eliminare (`ROM extra`) e i giochi di cui non resterebbe alcun file (`gioco intero`); sotto `Metadati` quanto sono complete le informazioni dei giochi (`completi`) e le voci del `gamelist.xml` che non sono state riportate (`orfani`); poi l'ultima scansione e lo stato (`non scansionata`, `aggiornata` o `modificata` se da allora file sono stati aggiunti, tolti o modificati), con il totale sotto. Una linea separa il totale dalle piattaforme; lo stato `modificata` è in giallo (nella finestra l'intera riga). Un clic sull'intestazione `Piattaforma`, `File`, `Giochi`, `ROM extra`, `gioco intero`, `completi` o `orfani` ordina secondo essa, un secondo clic al contrario; una freccia mostra la direzione, il totale resta in fondo, le piattaforme senza numeri vengono per ultime e la scelta resta salvata. Le piattaforme sono raggruppate per produttore: una riga d'intestazione verde nomina il produttore, per esempio Nintendo, Sega o Sony, con le somme delle sue piattaforme, e sotto, rientrate, stanno le sue piattaforme. I produttori seguono l'ordine alfabetico; gli emulatori arcade per molti produttori (MAME, FinalBurn), le console fantasy, il PC e motori e port formano gruppi propri, e le cartelle senza produttore noto vengono per ultime sotto `Altro`. Ordinate per piattaforma, le piattaforme di un produttore seguono l'anno di uscita della loro console, la più vecchia prima (`nes`, `gb`, `snes`, `n64`); un secondo clic inverte l'ordine, e motori e port senza anno seguono per nome. Ordinate per una colonna numerica, il numero vale all'interno di ogni produttore. Nella finestra un produttore si chiude con la freccia davanti al suo nome.

**Ogni piattaforma come gruppo.** Ogni piattaforma sta come riga d'intestazione con il nome che riceve nella copia master e i suoi numeri; sotto, rientrate, stanno le sue cartelle, prima la propria con il nome della sua raccolta, poi quelle che vi confluiscono, per esempio `tg16cd`, sotto `BUDZ71: tg16cd  → tg16cd`, oppure `pcenginecd`, sotto `BUDZ71: pcenginecd  → pcenginecd` e `35XXPro: PCECD  → pcenginecd`. Una cartella propria sta con il nome della cartella `roms`, una di una raccolta inclusa con il nome breve di quella raccolta. La riga della cartella propria mostra, come le cartelle che confluiscono nella piattaforma, i propri file, la sua ultima scansione e il suo stato; giochi, eliminazioni e metadati li decidono le regole su tutte le cartelle della piattaforma, stanno nella riga d'intestazione, come la somma dei file. Tasti come `Invio`, `j`, `n` o `t` agiscono su di essa come sulla riga d'intestazione.

| Pulsante | Tasto | Effetto |
| --- | --- | --- |
| `Apri` | `Invio` | apre la piattaforma evidenziata nel solito elenco (anche doppio clic) |
| `Scansiona` | `r` o `F5` | scansionare la piattaforma evidenziata (con le cartelle che vi confluiscono); la panoramica resta aperta, `Enter` apre la piattaforma |
| `Scansiona tutto` | `a` | scansiona tutte le piattaforme una dopo l'altra; ognuna viene salvata subito e i suoi numeri compaiono subito nella panoramica; `Annulla` tiene quelle finite; non elimina nulla |
| `Scansione profonda` | `d` | interruttore (punto rosso) per Scansiona e Scansiona tutto: rilegge ogni file invece dei soli file nuovi e modificati |
| `Copia master...` | `F12` | creare o aggiornare la copia master di tutte le piattaforme scansionate, dopo un'unica domanda (vedi sotto) |
| `Unisci...` | `j` | pianifica che la piattaforma evidenziata confluisca in un'altra nella copia master: `j` sull'origine, poi `j` sulla destinazione; `Esc` annulla; `j` su una piattaforma che confluisce in un'altra lo annulla (vedi sotto) |
| `Rinomina...` | `F2` | pianifica il nome che una cartella senza sistema riconosciuto riceve nella copia master (vedi sotto) |
| | `t` | stabilire quale sistema contiene la piattaforma evidenziata (vedi sotto) |
| | `v` | far confluire di nuovo in una le cartelle di un sistema che `j` tiene separate, dopo una domanda (vedi sotto) |
| `Esporta...` | `b` | copiare la copia master per un sistema di destinazione in `Targets` nel repository di giochi (vedi sotto); in grigio finché non c'è ancora una copia master |
| `Vedi copia master` | `g` | vedere la copia master, in giallo: una riga per cartella (vedi sotto); `Invio` mostra i giochi di una cartella in colonne ordinabili e in essa ogni gioco, `o` la apre in Esplora file; lì anche i profili di destinazione (`p`, `+`, `e`, `Canc`, `b`) |
| `Collezioni...` | | includere un'altra cartella `roms` con i suoi giochi nella propria raccolta o toglierla di nuovo, solo nel database (vedi sotto) |
| `Nascondi vuote` | `h` | interruttore (punto rosso): nasconde le cartelle senza file di gioco, per esempio `bios` o una cartella con solo `info.txt`; i file di contorno non contano come file di gioco; la scelta viene ricordata |
| `Cartella...` | `f` | scegliere un altro repository di giochi o un'altra cartella `roms`; se se ne conoscono almeno due, prima un menu con i loro nomi |
| | `n` | segnare la cartella evidenziata come `senza giochi`, la seconda volta come `escluso`, la terza di nuovo normale (vedi sotto) |
| | `q` o `Esc` | chiude il programma |

I tasti sono gli stessi nella finestra e nella versione per terminale. La riga sopra la tabella nomina i principali; `F1` o `?` li mostra tutti.

**Scansione.** Una scansione di solito è veloce: legge solo i file nuovi e modificati (riconosciuti da nome, dimensione e data di modifica) e prende tutto il resto dal database. Con `Scansione profonda` ogni file viene riletto. `F5` nell'elenco scansiona velocemente la piattaforma aperta. `Copia master...` registra subito i file eliminati e rinominati; dopo non serve una nuova scansione.

**Tornare alla panoramica**: nell'elenco `Esc`, `q` o il pulsante `Panoramica`, nella versione per terminale anche `o`. `Esc` o `q` nella panoramica chiude il programma; per uscire del tutto si preme quindi due volte. Vale anche se scegli direttamente una cartella di piattaforma: appartiene alla sua raccolta, ed `Esc` porta alla sua panoramica.

**Il gamelist.xml.** Se una cartella di piattaforma contiene un `gamelist.xml` (EmulationStation, RetroPie, Batocera, ES-DE, ARRM), la scansione lo legge e riporta nel database ciò che si può verificare: nome, descrizione, valutazione, data, sviluppatore, editore, genere, giocatori, regione, preferito, tempo di gioco e i riferimenti ai file multimediali come immagini e video, per categoria (`wheel` e `logo` restano distinti anche se puntano allo stesso file). Tutti gli altri campi vengono portati avanti invariati. Il numero in `<genreid>` (per esempio `1538`) viene dall'elenco dei generi di Recalbox: genere principale × 256 più sottogenere, quindi `1538` = `0x0602` = Sport, sottogenere 2 «Simulazione sportiva»; strumenti come ARRM lo scrivono durante lo scraping. La vista del gioco mostra il numero con il suo nome, per esempio «1538 – Simulazione sportiva (Sport)». Non ha nulla a che fare con i numeri di genere di ScreenScraper. Se una piattaforma ha numeri di genere, l'elenco mostra una colonna `Genere`. Un clic sulla sua intestazione ordina i giochi per genere (nell'ordine dell'elenco Recalbox, i giochi senza genere per ultimi, per nome all'interno di un genere), un secondo clic o un clic su `File` di nuovo per nome; la scelta resta salvata. Nel modulo di modifica `Genere (lista Recalbox)` sceglie il numero tra tutti i generi Recalbox; il campo di testo `Genere` resta libero accanto. Un numero scelto a mano resta anche con una nuova importazione. Non vengono riportate, e contano come problemi, le voci la cui ROM non è nella cartella della piattaforma e i riferimenti a file che non esistono. I percorsi di un altro computer come `/home/pi/RetroPie/roms/nes/…` vengono riscritti sulla cartella della piattaforma e contati come avvisi. Il file viene letto solo se è cambiato; un `gamelist.xml` modificato imposta lo stato su `modificata`. Il file stesso non viene modificato. Il deposito è il database, non il `gamelist.xml`: se il file viene cancellato, le informazioni restano; se invece una ROM o un file multimediale sparisce dalla cartella, sparisce anche dal database, e una ROM eliminata porta con sé le sue informazioni. Sotto `Metadati` la panoramica mostra in `completi` quanto sono complete le informazioni dei giochi, e in `orfani` ciò che non è stato riportato. Per `completi` ogni gioco riceve punti: descrizione e immagine 3 ciascuna, valutazione, data, sviluppatore, editore, genere, giocatori, video e boxart 1 ciascuno, 14 in tutto. Come immagine contano `image`, `screenshot`, `snap`, `mix` e le immagini del titolo, come boxart `boxart`, `box`, `cover`, `3dbox` e `thumbnail`. Conta il file del gioco con più punti; la piattaforma mostra i suoi punti in rapporto a tutti quelli possibili, arrotondati per difetto, quindi 100 % solo se ogni gioco ha tutto. Un gioco con solo nome e immagine arriva a 3 punti su 14, il 21 %; dopo il nome della piattaforma un testo grigio dice quante voci sono state riportate. Se il file è rovinato, non si riporta nulla e resta ciò che c'era.

**gamelist.xml e file multimediali fuori dalla cartella della piattaforma.** Se la cartella della piattaforma non ha un proprio `gamelist.xml`, il Workbench cerca dove lo tengono i frontend, in quest'ordine: `~/ES-DE/gamelists/<piattaforma>/` (ES-DE), `~/.emulationstation/gamelists/<piattaforma>/` (EmulationStation, RetroPie) e su Linux `/etc/emulationstation/gamelists/<piattaforma>/`. Il nome della cartella della piattaforma vale come nome del sistema. Percorsi come `%ROMPATH%/nes/…` si riferiscono alla cartella della piattaforma. La riga grigia e il resoconto nominano il luogo. I file multimediali il Workbench li cerca anche in `~/ES-DE/downloaded_media/<piattaforma>/` (o nella cartella dei media scelta nelle impostazioni di ES-DE) e in `~/.emulationstation/downloaded_media/` e `downloaded_images/`. Questi file fuori dalla raccolta vengono mostrati e copiati nella copia master, ma mai modificati.

**Media nelle sottocartelle.** A ogni scansione il Workbench cerca inoltre in tutte le sottocartelle di una piattaforma immagini, video e manuali che il `gamelist.xml` non nomina già. Viene assegnato solo ciò che il nome dice in modo univoco: una cartella per categoria con il nome della ROM (`wheel/10yard.png`, `marquees/10yard.png`) oppure nome della ROM, separatore (`-`, `.` o `_`) e categoria in una cartella qualsiasi (`downloaded_images/10yard-wheel.png`, `game.image.jpg`). Anche le cartelle dei sistemi di destinazione valgono come cartella per categoria: `Imgs` (il Linux di Anbernic, Onion) come immagine, `preview` (muOS) come screenshot; così anche una cartella senza `gamelist.xml`, per esempio un'esportazione per Anbernic Linux, porta con sé le sue immagini quando viene inclusa. Se si adattano più ROM, vince il nome più lungo (`sf2ce-image.png` appartiene a `sf2ce.zip`, non a `sf2.zip`); non c'è un'assegnazione per somiglianza. Ciò che non è univoco resta senza ROM. Ogni ROM di gioco senza voce nel `gamelist.xml` riceve una voce vuota con il nome prima della prima parentesi; i file BIOS (`BIOS` in una parentesi o nomi noti come `neogeo`, `pgm`, `skns`), i file di servizio dei frontend (`Scan_for_new_games.alg` di Batocera e Knulli, `Scan_for_new_games.easyrpg` di ArkOS), gli script di avvio di RetroPie (`+Start Amiberry.sh`, `+Start DOSBox.sh`: avviano l'emulatore senza gioco; a differenza degli altri non entrano nemmeno loro nella copia master), i file vuoti (0 byte, come `menu.ldb` di ArkOS) e i salvataggi e le impostazioni degli emulatori (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` e simili; anche quelli che prima contavano come gioco, alla scansione successiva) non contano come gioco e non ricevono media. Non entrano nel `gamelist.xml` della copia master, il file stesso invece sì, perché il frontend se lo aspetta lì. Una cartella che oltre a tali file di servizio e file vuoti non contiene alcun gioco e file di un emulatore (`easyrpg` con solo `Scan_for_new_games.easyrpg`, un `menu.ldb` vuoto e un file di log; `astrocde` con solo `mame/cfg/astrocde.cfg`) non conta come cartella di giochi: non entra nella copia master, e ciò che un `F12` precedente ne ha copiato lo toglie il successivo. Dopo il nome della piattaforma un testo grigio dice quanti media sono assegnati e quanti sono rimasti senza ROM; i media trovati contano per `completi` come quelli del `gamelist.xml`.

**Media tramite il confronto dei nomi.** Se nessun nome di file corrisponde esattamente, il Workbench assegna un file multimediale con lo stesso confronto dei nomi usato per le ROM (regola 1): `images/PacMan (USA) (Namco)-image.png` appartiene a `Pac-Man (USA).nes`, `Bard's Tale, The (USA)-image.png` a `Bard's Tale  The (USA).nes`. Se un file del gioco ha esattamente le stesse parentesi, il file multimediale appartiene a quello, altrimenti a tutti i file del gioco. Una terminazione come `-video` stabilisce la categoria anche in una cartella di categoria. Questi media non contano mai come inutilizzati nella pulizia, e il rapporto `g` li elenca sotto `Media assegnati confrontando i nomi` per la verifica.

**Creare la copia master.** `Copia master...` nella panoramica o `F12` (nella panoramica come in una piattaforma) non elimina nulla nella tua raccolta. Mette invece tutto ciò che le regole conservano nella cartella `Golden Copy` del repository di giochi, come copie vere:

- I file marcati non vengono copiati; quelli mantenuti perdono il numero davanti al nome (`057 Robocop (USA).nes` arriva come `Robocop (USA).nes`, regola 10). Se il gioco non ha una voce in un `gamelist.xml` né una da un donatore, si chiama come il nuovo file: «Robocop» invece di «057 Robocop». Un nome che hai cambiato con `e` resta.
- I file che hanno solo un numero come nome (`000501.chd`, come in alcuni pacchetti per console portatili) ricevono nella copia master il nome del loro gioco dal `gamelist.xml`, così come vi compare, con la regione se c'è: `Speed Racer.chd`, `Spider-Man 2 - Enter - Electro (USA).chd`. `:` diventa ` -`, gli altri caratteri che Windows non ammette (`? * " < > | /`) spariscono. I file con lo stesso numero (`000501.cue` e `000501.bin`, un salvataggio `000501.srm`) ricevono insieme il nuovo nome, e un file `.cue` o `.m3u` vi nomina i nuovi nomi di file. Se un tale file non ha un nome nel `gamelist.xml`, resta com'è; nelle cartelle arcade (`mame`, `fbneo` …) il numero resta sempre, perché lì `1942.zip` è il nome del gioco per l'emulatore. Se due file ricevessero lo stesso nome, il secondo riceve in più la sua provenienza, come descritto sotto.
- I salvataggi e le impostazioni degli emulatori (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` e simili) entrano anch'essi nella copia master, ma non sono giochi: non stanno nel `gamelist.xml` né nella tabella dei giochi, e la pagina di una cartella li conta sotto «Altri file». Se lo stesso salvataggio o la stessa impostazione (stesso nome, stessa sottocartella) arriva da più cartelle della raccolta, la copia master prende il più recente invece di una seconda copia con `[cartella]` accanto; l'emulatore ne legge comunque uno solo.
- Ogni piattaforma riceve il nome standard del suo sistema come in Knulli e Batocera (`genesis` diventa `megadrive`). Le cartelle dello stesso sistema finiscono in una; lo stesso file entra una sola volta, lo stesso nome con altro contenuto riceve la cartella d'origine aggiunta (`Sonic (USA) [md].gen`). Le cartelle senza sistema noto mantengono il loro nome, le cartelle `senza giochi` (per esempio `bios`) vengono copiate per intero.
- Ogni piattaforma riceve un nuovo `gamelist.xml` dal database, con le tue modifiche (`e`), e un file multimediale per gioco e categoria. Tutti i media di una piattaforma stanno in un'unica cartella `Media`, ovunque si trovassero nella raccolta (`images`, `downloaded_images`, `wheel`, `videos`, ES-DE …); se due hanno lo stesso nome, il secondo riceve ` [2]`. Se il file mantenuto di un gioco non ha un file multimediale in una categoria, prende quello di un file marcato dello stesso gioco.

Prima il programma pianifica in background e chiede una volta: dove, quanti file vanno scritti, quanti sono già aggiornati, quanti dei propri non servono più, lo spazio necessario e quello libero, e quali piattaforme restano escluse. Se lo spazio non basta, non viene scritto nulla. Le piattaforme mai scansionate o cambiate dall'ultima scansione il programma le scansiona prima (rapidamente, solo ciò che è cambiato, come `Scansiona tutto`); la riga in basso mostra allora `Scansione …`. Questo vale anche per `--yes` e per l'aggiornamento prima di un'esportazione.

**Aggiornare.** Il database tiene un elenco di tutti i file che il programma ha scritto nella copia master. Un'ulteriore esecuzione copia solo ciò che è nuovo o cambiato; una nuova marcatura toglie proprio quel file dalla copia master (e la sua voce dal `gamelist.xml`). Lì viene eliminato solo ciò che è nell'elenco: i file che hai messo tu nella copia master restano intatti, anche dove il programma vorrebbe scrivere; la domanda li nomina. La panoramica mostra nella colonna `Copia master` per ogni piattaforma scansionata `manca`, `aggiornata` o `superata` (superata significa: dall'ultima creazione sono cambiati file, marcature, impostazioni o informazioni di gioco).

**Vedere la copia master.** `g` nella panoramica mostra al posto della panoramica l'intera copia master, in giallo: una riga per cartella della copia master con le cartelle della raccolta da cui proviene (`Da`, per esempio `famicom, nes` o `35XXPro: A2600, atari2600`, scritte come nella panoramica), il numero di giochi, la dimensione, i media in `Media`, quanto sono complete le informazioni sui giochi (`completi`, vedi sotto), se ha un `gamelist.xml`, e lo stato (`aggiornata`, `superata`, `integrata`, vedi sotto); in fondo il totale. Le cartelle stanno, come nella panoramica, sotto il loro produttore (un'intestazione con i totali del gruppo), al suo interno per anno di uscita della console, la più vecchia per prima. Intestazione e riga di stato sono gialle invece che verdi in questa pagina; la riga di stato dice il numero di cartelle e di giochi della copia master. `completi` si calcola come nella panoramica della raccolta (descrizione e immagine 3 punti ciascuna, valutazione, data, sviluppatore, editore, genere, giocatori, video e box art 1 ciascuno, 14 in tutto), ma da ciò che c'è davvero nel `gamelist.xml` della copia master, quindi con gli arricchimenti e i dati degli scraper; le righe dei produttori e il totale mostrano la quota dei loro giochi insieme. Conta come gioco ciò che il `gamelist.xml` della cartella nomina, un file per gioco; così il totale corrisponde ai giochi che la raccolta mantiene. Tracce di un gioco, dati e impostazioni degli emulatori, salvataggi e file BIOS vengono copiati anch'essi nella copia master, ma non contano come giochi (vedi sotto); le cartelle senza `gamelist.xml` come `themes`, `ports` o `bezels` non hanno giochi. `Invio` (o un doppio clic) mostra i giochi della cartella evidenziata: in alto, in una riga gialla, giochi, altri file (tracce, dati, salvataggi, impostazioni, BIOS), dimensione, media, voci del `gamelist.xml` e stato; sotto una tabella con le colonne `Nome` (il nome dal `gamelist.xml` della copia master, altrimenti il file con la sua sottocartella), `Media` (quanti), `Descr.` (✓ se c'è una descrizione), `Dimensione`, `Voto` (stelle), `Giocatori` e `Anno`. Un clic sull'intestazione di una colonna ordina per essa (nome e anno in ordine crescente, le altre prima il più o il migliore; i giochi senza valore stanno sempre in fondo), un secondo clic al contrario. Se una piattaforma ha più cartelle nella copia master, i suoi giochi stanno sotto la cartella. `Invio` o un doppio clic su un gioco lo apre come la vista del gioco di una piattaforma: il file nella copia master, da dove proviene (`snes/057 Game (USA).sfc`, anche per i file rinominati o quelli di un'altra cartella), la sua dimensione, tutto ciò che il `gamelist.xml` della copia master dice del gioco, e i suoi media; `Invio`, `g` o `Esc` riportano ai giochi. `x` blocca un gioco per tutte le esportazioni, `k` lo sblocca (vedi *Bloccare i giochi*). `e` apre, nell'elenco dei giochi e nella vista del gioco, il modulo per le informazioni del gioco evidenziato, lo stesso di `e` nella vista del gioco di una piattaforma. Si salva nel database, per il file nella cartella della raccolta da cui il gioco proviene; la raccolta stessa resta invariata, e ciò che è stato modificato a mano resta anche dopo importazioni successive. La pagina mostra subito la modifica, con `✎` sui campi modificati; nel `gamelist.xml` della copia master entra al prossimo `F12`. Sulla pagina con le cartelle della copia master `e` modifica come prima il profilo scelto. `o` apre la cartella evidenziata in Esplora file (sotto Linux nel file manager); `g`, `q` o `Esc` tornano indietro di un livello, fino alla panoramica. Il pulsante `Alla collezione` in fondo alla pagina riporta direttamente alla panoramica della raccolta, così come `Vedi copia master` nella panoramica porta a questa pagina. Se la copia master è ancora vuota, lo dice la riga di stato. Nella versione per terminale vale lo stesso.

**Scraper nella copia master.** La tua raccolta resta intatta; immagini, video e descrizioni li scarichi quindi con uno scraper come ARRM o Skraper nella copia master. Il Workbench li riprende invece di sovrascriverli alla costruzione successiva: se il `gamelist.xml` di una cartella della copia master è cambiato dalla costruzione, la cartella appare come `integrata` nella sua pagina. `F12` legge allora prima questo `gamelist.xml` e annota nel database ciò che è nuovo, come l'arricchimento: solo campi vuoti, mai ciò che hai cambiato a mano (`e`), niente preferiti, tempi di gioco o conteggi delle partite, media solo di una categoria che il gioco non ha ancora. Questi media li mette inoltre nella cartella `Scraped` del repository di giochi, così che anche una copia master costruita da zero li abbia. Poi `F12` riscrive il `gamelist.xml`, con la tua raccolta e ciò che è stato aggiunto; le esportazioni lo ricevono anch'esse. La domanda di `F12` dice cosa è stato ripreso. Nella vista del gioco questi campi portano un ⇐.

**Profili di destinazione.** Nella pagina della copia master (`g`) crei profili per un dispositivo, per esempio *Console prima del 2000 per il portatile* o *Solo giochi di corse, al massimo 32 GB*. Un profilo dice ciò che deve entrare; escludere non può nulla. Ha un nome (la sua cartella sotto `Targets`), un dispositivo e queste indicazioni, ognuna vuota per *tutti*:

- **Piattaforme:** cartelle spuntate della copia master.
- **Anno della console da – a:** l'anno di uscita della console, non del gioco; prende quindi piattaforme intere (il NES uscì nel 1983).
- **Generi:** secondo la lista di Recalbox; un genere principale include i suoi sottogeneri. Conta l'identificativo del genere nel `gamelist.xml`, altrimenti il testo del genere (anche in altre lingue e con sinonimi come *Shoot'em up* per *Shooter*). I giochi senza genere restano fuori non appena un genere è spuntato.
- **Solo giochi con:** descrizione, immagine, video, manuale, valutazione, giocatori; se spuntato, un gioco deve avere ciascuno di essi nel `gamelist.xml` della copia master. Se non è spuntato nulla, non c'è alcuna condizione: ogni gioco va bene, anche uno senza descrizione o immagine. Come immagine contano le stesse categorie di `completi` (`image`, `screenshot`, `snap`, `mix`, immagini del titolo), come valutazione solo una sopra 0.
- **Stelle almeno:** da 0,5 a 5 (anche `3,5`); un gioco deve avere almeno tante stelle quante ne mostra la vista del gioco (la valutazione da 0 a 1 del `gamelist.xml` per 5). I giochi senza valutazione restano fuori non appena qui c'è un valore.
- **Dimensione massima in GB:** riempita a turno tra le piattaforme: ogni piattaforma dà a turno il suo prossimo gioco migliore (per valutazione, poi per nome), finché nessuna ne ha più; i giochi senza valutazione (o con 0) vengono per ultimi. Se un gioco non ci sta più, resta fuori, e la sua piattaforma passa al successivo. Così una piattaforma con molti voti alti non prende tutto il limite. Conta solo ciò che riceve il sistema di destinazione: con Knulli / Batocera tutti i media, con Anbernic Linux un'immagine per gioco, con Android una per cartella di ES-DE.

**Dove esporta un profilo.** Nel modulo ci sono due cartelle. `Cartella per i giochi` accoglie le cartelle delle piattaforme, per esempio `E:\ROMs` su una scheda SD inserita; `Scegli...` dietro il campo apre la scelta delle cartelle propria del programma, nella finestra come nel terminale, sulla cartella scritta o sulla più vicina che esiste già; scrivere il percorso funziona ancora. `Cartella ES-DE` vale solo per Anbernic Android e accoglie `gamelists` e `downloaded_media`, per esempio la cartella `ES-DE` sulla scheda, se ES-DE tiene lì i suoi dati. Se restano vuote, tutto resta come prima: `Targets/<dispositivo>/<profilo>/<ROMs>` e `.../ES-DE` nel repository di giochi. Il programma non cerca una scheda da solo. Copia sempre, e la raccolta viene solo letta.

- In ognuna di queste cartelle l'esportazione annota in `.rcw-export.json` ciò che ha scritto. Solo questo viene tolto da un'esportazione successiva, quando il profilo non lo prende più o un gioco è bloccato; i file estranei sulla scheda restano.
- **Giochi estranei:** Se nelle cartelle delle piattaforme in cui il profilo scrive ci sono già giochi che nessuna esportazione di questo profilo vi ha messo, la prova indica cartelle e numero. Un file che corrisponde esattamente a quello dell'esportazione (stessa dimensione e stessa ora, per esempio una copia a mano da `Targets`) conta come suo. Ci sono poi tre pulsanti: `Svuota le cartelle...` cancella, dopo una seconda domanda, tutto in queste cartelle delle piattaforme, anche i salvataggi, e poi esporta di nuovo (solo queste cartelle, mai l'intera scheda); `Copia comunque` lascia ciò che c'è e sovrascrive solo i file con lo stesso nome; `Annulla`.
- **gamelist.xml:** L'esportazione inserisce le sue voci in un `gamelist.xml` esistente invece di sostituirlo. Le voci dei giochi estranei restano invariate, le proprie vengono sostituite o aggiunte, le proprie di giochi che il profilo non prende più spariscono; a parità di nome file vince la voce dell'esportazione. Ciò che il dispositivo ha scritto in una voce (preferito, nascosto, contatore di partite, ultima partita, tempo di gioco e altri campi di ES-DE e Batocera) resta. Prima di ogni modifica la versione precedente sta accanto come `gamelist.xml.bak` (solo l'ultima). Dopo `Svuota le cartelle` il `gamelist.xml` viene scritto di nuovo. Se in un `gamelist.xml` non resta alcuna voce, viene cancellato.
- Immagini e video dell'esportazione vanno al loro posto; quelli estranei restano.

La lista `Profilo:` sopra le righe (o `p`, che passa al profilo successivo) sceglie un profilo; le righe mostrano allora nella colonna `Nel profilo` quanti giochi prende da ogni cartella (`2 di 5`), la dimensione conta solo questi, le cartelle senza un gioco del profilo sono grigie, e sotto c'è il totale (`Profilo Fino al 1990 (Anbernic Linux): 412 giochi, 18.230 MB di 32.768 MB`). `Invio` su una cartella mostra i suoi giochi; ciò che il profilo non prende è grigio, e la vista del gioco dice il motivo (`non nel profilo: piattaforma`, `anno della console`, `genere`, `mancano metadati`, `troppe poche stelle` o `non entra più nella dimensione`, per un gioco bloccato `bloccato: non va in nessuna esportazione`). Per la scelta il programma legge ogni `gamelist.xml` della copia master; con una raccolta grande ci vogliono alcuni secondi, e intanto in alto c'è una riga rossa `Scelta dei giochi per <sistema di destinazione> secondo il profilo <nome> ...`, e in basso la riga di stato conta le piattaforme lette (`Piattaforma 12 di 119: nes`) con una barra, gialla come la barra della copia master; così anche dopo `Modifica...` e nell'esportazione con profilo; l'elenco `Profilo:` mostra subito il nuovo profilo, e la riga di stato nomina il lavoro in corso invece del messaggio precedente. Nel terminale l'avviso sta in rosso nella riga di stato. Nell'esportazione il programma legge solo le cartelle delle piattaforme che il profilo prende; la riga di avanzamento conta solo queste. Finché il programma lavora (si sceglie un profilo, prova o esportazione), i controlli in alto sono disattivati, e `Esc`, `g`, `q` e `Alla collezione` non fanno nulla; la pagina resta finché il lavoro è finito. Con un profilo si aggiunge la colonna `Nel profilo`; per questo la colonna `Origine` cede spazio, così che `gamelist` e `Stato` restano visibili. `+` (o `Ins`, `Nuovo...`) crea un profilo, `e` (`Modifica...`) cambia quello scelto, `Canc` (`Elimina`) lo elimina dopo una domanda; la sua cartella sotto `Targets` resta. Nel modulo un clic o la barra spaziatrice spuntano piattaforme, generi e metadati; le liste delle piattaforme e dei generi stanno una accanto all'altra, ciascuna larga quanto la sua voce più lunga. Nel terminale ogni etichetta sta su una riga con il suo campo, tutti i campi cominciano nella stessa colonna; anni, dimensione e stelle sono campi corti, ciascuno largo quanto il suo contenuto e, se vuoto, con una parola grigia dentro (`da`, `a`, `GB`, `stelle`), in grigio dietro c'è cosa significa un campo vuoto (per nome e cartelle in grigio nel campo vuoto); righe vuote separano nome e dispositivo, le condizioni e le cartelle; le liste sotto sono più piccole, cominciano nella stessa riga, e il modulo scorre quando il terminale è basso; `Ctrl+S` salva, `Esc` annulla. `b` (`Esporta...`) esporta il profilo scelto nelle sue cartelle (altrimenti in `Targets/<dispositivo>/<profilo>`) come una normale esportazione, con prova e domanda; senza profilo `b` chiede il sistema di destinazione come nella panoramica. Un'ulteriore esportazione dello stesso profilo toglie lì ciò che il profilo non prende più, ma solo i file che ha scritto lei stessa.

**Bloccare i giochi.** Nell'elenco dei giochi di una cartella della copia master (`Invio` sulla cartella, con o senza profilo scelto) `x` blocca il gioco evidenziato, `k` lo sblocca. Un gioco bloccato appare grigio chiaro e in corsivo nell'elenco e resta nella copia master, ma nessuna esportazione lo prende più: nessun profilo e nemmeno l'esportazione dell'intera copia master (`b` nella panoramica). Ciò che un'esportazione precedente ha già portato sul dispositivo lo toglie la prossima esportazione lì (`b`); `F12` non cambia nulla nelle destinazioni. La colonna `Nel profilo` ricalcola dopo il ritorno. I blocchi stanno nel database e valgono per tutti i profili. I profili stanno nel database. Nella versione per terminale vale lo stesso; lì `b` esporta dalla panoramica, che mostra l'avanzamento. Sotto la tabella ci sono gli stessi pulsanti della finestra: `Profilo: <nome> (p)` (passa al profilo successivo), `Nuovo...`, `Modifica...`, `Elimina`, `Esporta...` e `Alla collezione (g)`; in un terminale stretto vanno a capo su un'altra riga. I tasti restano.

**Vista del gioco, nome e rapporto.** Il nome del `gamelist.xml` vale per l'intero gioco, non per un file: l'intestazione di un gioco mostra il nome del file mantenuto e il nostro titolo tra parentesi dopo, per esempio `10-Yard Fight (10yard)`; se sono uguali o non c'è un nome, c'è solo il nostro titolo. Nella riga con il nome di un gioco colonne proprie mostrano la valutazione come stelle una accanto all'altra, a mezzi passi (`★★★★½` per 4,5 su 5, con `--ascii` `****+`), i giocatori (`1-2`) e l'anno di uscita, allineati a destra uno sotto l'altro; una colonna compare solo se la piattaforma ha tali dati, e senza dato la cella resta vuota. Un clic su `Voto`, `Giocatori` o `Anno` ordina i giochi secondo essi (miglior voto, più giocatori, anno più vecchio prima; giochi senza dato per ultimi, uguali per nome), un secondo clic o un clic su `File` di nuovo per nome; la scelta resta salvata, come per il genere. «Per nome» vuol dire per il nome che l'elenco mostra, non per il nome del file: un file `000501.chd` che il `gamelist.xml` chiama «Speed Racer» sta sotto la S e non prima di `007 - …`. I valori vengono dal file mantenuto o, se questo non li ha, da un altro file del gioco; se file con lo stesso nome stanno in più cartelle di una piattaforma (per esempio `Berzerk (USA).zip` nella cartella propria, in Anbernic e in Batocera), elenco e vista del gioco mostrano le informazioni del file dalla sua cartella. Per un file mantenuto la vista del gioco dice anche che cosa ne fa F12: “Entra nella Golden Copy una sola volta: stesso contenuto di …” quando un file con lo stesso nome e lo stesso contenuto di un'altra cartella viene anch'esso mantenuto (F12 lo copia una sola volta), e “Nella Golden Copy informazioni e media vengono da …” quando il file non ha una voce propria e un altro file del gioco ne porta una. I file BIOS e i file segnati con `n` mostrano `non è un gioco` nella colonna `Nota`. `Enter` (nella finestra anche un doppio clic su un file) mostra al posto dell'elenco tutto ciò che si sa del gioco: i suoi file con la loro decisione, i campi come descrizione, valutazione (come x / 5), data, sviluppatore, tempo di gioco e preferito, gli altri campi del `gamelist.xml` e i file multimediali per categoria; le anteprime mancano di proposito. `g` mostra il rapporto gamelist: cosa non è stato riportato e perché, gli avvisi, le ROM senza informazioni, i file multimediali senza ROM e i file che non sono giochi. `n` segna i file selezionati come `non è un gioco` o lo annulla; un `gamelist.xml` successivo non lo cambia. Se un file si mantiene o si elimina lo decidono sempre le regole. Il riepilogo di `gamelist.xml` e file multimediali sta in grigio su una riga propria sotto la riga della piattaforma.

**File multimediali nella copia master.** I file multimediali arrivano nella copia master tramite il `gamelist.xml` e il database: solo quelli dei giochi mantenuti, uno per categoria. I file inutilizzati e doppi restano così semplicemente fuori, senza che nella raccolta venga eliminato nulla.

**Modificare le informazioni del gioco.** Nella vista del gioco `e` apre un modulo per il file: nome, nome per ordinare, descrizione, valutazione (da 0 a 5 stelle, anche 3,5), data di uscita (`AAAA`, `AAAA-MM` o `AAAA-MM-GG`), sviluppatore, editore, genere, giocatori, regione, lingue, oltre a preferito, nascosto e per bambini. Tempo di gioco, numero di partite e l'identificativo restano come li tengono frontend e scraper. `Ctrl+S` o `Salva` salva, `Esc` o `Annulla` torna alla vista del gioco senza salvare; un valore sbagliato viene indicato e il modulo resta aperto. I campi modificati portano una `✎` nella vista del gioco; una nuova importazione del `gamelist.xml` li lascia come sono. Una voce vuota diventa vera con la modifica. Quando si scrive il `gamelist.xml`, le modifiche vi entrano.

**Rinominare file.** Nell'elenco dei giochi della copia master (`g`, poi `Invio` su una cartella) `F2` pianifica il nome che il file del gioco evidenziato riceve nella copia master, per esempio `Captain Saver` per `210 Captain Saver.nes`; l'estensione può mancare. Pianificato vuol dire: il nome sta nel database, la raccolta resta com'è, e solo il prossimo `F12` rinomina il file nella copia master, insieme alla sua voce nel `gamelist.xml`. Un nome che la cartella ha già viene rifiutato. Un nome vuoto annulla la pianificazione. Conta soprattutto per i dispositivi senza `gamelist.xml` (Anbernic Linux, Onion), che mostrano il nome del file.

**Il gamelist.xml della copia master.** Il `gamelist.xml` di ogni piattaforma della copia master viene rifatto dal database a ogni aggiornamento; il `gamelist.xml` della tua raccolta resta com'è. Contiene tutti i giochi mantenuti, anche quelli con voce vuota, ma nessun file BIOS e altri non-giochi; inoltre tutti i campi noti con le tue modifiche (`e`) e ciò che è stato arricchito, un file multimediale per categoria, l'id e tutti gli altri campi come sono stati letti. I valori che corrispondono a quello predefinito mancano, come in EmulationStation. Nel blocco `<provider>` il software è `RCW` (Rom Cleanup Workbench), con la nostra pagina GitHub. Se più giochi mantenuti di una piattaforma portano lo stesso nome, perché uno scraper o un'altra raccolta ha dato un solo nome a file diversi (quattro volte “Angry Birds 2” per `Angry Birds`, `Angry Bird 2`, `Angry bird 3` e `Angry Bird 4`; cinque volte “Destiny of an Emperor” per l'originale e i suoi hack), ognuno il cui nome file dice altro riceve nella copia master il nome dal suo nome file, per esempio “Destiny of an Emperor - Rise of Lu Bu V2”. Restano: un nome modificato a mano (`e`), un nome che differisce dal nome file solo per la punteggiatura, nomi file di sole cifre (`000592.chd`) e le cartelle arcade, dove il nome file è un nome breve. Allo stesso modo un nome fatto solo dell'iniziale e del nome file perde la lettera: un `gamelist.xml` ordinato per lettere (per esempio da `Combined_R1.1`) chiama `AETHER FIGHTER.NES` “A AETHER FIGHTER”, la copia master “AETHER FIGHTER”; un nome modificato a mano resta, e anche “A Boy and His Blob”, perché il nome file ha la “A” di suo. Il database mantiene i nomi come sono.

**Pulire tutte le piattaforme.** `F12` nella panoramica e `F12` in una piattaforma fanno lo stesso: aggiornano la copia master di tutte le piattaforme scansionate. Valgono le impostazioni di ogni piattaforma e le tue modifiche a mano (`k`/`x`), che sono subito nel database. Un errore con un file non ferma gli altri; alla fine il programma nomina ciò che non è riuscito.

**Nome nella copia master.** Nella copia master ogni piattaforma riceve il nome standard del suo sistema, come lo aspettano Batocera e Knulli (`SFC` → `snes`, `genesis` → `megadrive`); un altro sistema lo assegni con `t`. Solo per le cartelle senza sistema riconosciuto, per esempio `I miei giochi`, `F2` (o `Rinomina...`) stabilisce il nome: viene proposto quello attuale; `Invio` lo accetta, `Esc` annulla, un campo vuoto fa tenere di nuovo alla cartella il proprio nome. La cartella nella raccolta mantiene il suo nome; quello pianificato compare nella panoramica dopo una freccia, per esempio `I miei giochi  → handheld`, e vale al prossimo aggiornamento della copia master.

- Il nome non può contenere nessuno dei caratteri `< > : " / \ | ? *`, non può finire con un punto o uno spazio e non può iniziare con un punto o con `gamelist`.
- Se un'altra piattaforma ha già questo nome nella copia master, non viene pianificato nulla; per riunirle c'è `j`.
- Per una cartella con sistema riconosciuto, `F2` indica solo il nome che riceve.

**Il sistema dietro il nome della cartella.** La panoramica riconosce dal nome della cartella quale sistema contiene una piattaforma. Il riferimento sono i nomi delle cartelle di Batocera, che usa anche Knulli. Gli altri nomi vengono ricondotti a questi nomi standard: le maiuscole del firmware Anbernic e Miyoo (`FC` → `nes`, `SFC` → `snes`, `MD` → `megadrive`, `PS` → `psx`), altri frontend (`genesis` → `megadrive`, `sms` → `mastersystem`) e i nomi MinUI con la sigla tra parentesi (`Super Nintendo (SFC)` → `snes`). Maiuscole e minuscole non contano. Se il nome della cartella è diverso dal nome standard, quest'ultimo segue la cartella dopo una freccia, grigio nel terminale: `SFC  → snes`. Produttore, anno di uscita e ordinamento seguono il sistema riconosciuto, così anche `SFC` sta sotto Nintendo nell'anno 1990.

- Hack e varianti come `snesh`, `gbh` o `megadrive-japan` sono sistemi a sé; non vengono assegnati al sistema principale.
- `PICO` significa PICO-8 su Anbernic e Miyoo, e il Pico di Sega in EmulationStation. Decide la maggioranza delle altre cartelle: se per lo più si chiamano come nel firmware originale (`FC`, `SFC`, `MD` …), vale PICO-8.
- `amiga` vale come `amiga500`, `msx` come `msx1`, `pspminis` come `psp` (presso Sony) e `VARCADE` come `arcade`.
- `t` chiede quale sistema contiene la piattaforma evidenziata, per esempio per una cartella come `I miei giochi`. Vale ogni nome noto, `SFC` come `snes`; un campo vuoto fa di nuovo riconoscere il sistema dal nome della cartella. L'assegnazione resta nel database.
- Le cartelle non vengono né rinominate né spostate; nella copia master la piattaforma riceve il nome standard del sistema.

**Cartelle di un sistema.** Se un sistema sta in più cartelle, come `ATOMISWAVE` e `atomiswave`, `sms` e `mastersystem` o `genesis` e `md`, confluiscono da sole in una, come con `j`: la panoramica mostra una riga con le altre cartelle rientrate sotto, e vengono analizzate come una piattaforma (doppioni attraverso le cartelle). Nella copia master finiscono nella cartella con il nome standard. La cartella con il nome standard accoglie le altre anche quando non contiene essa stessa giochi, per esempio solo un `gamelist.xml`: `PCECD` sta allora sotto `pcenginecd`, e `pcenginecd` resta visibile nonostante `Nascondi vuote`. Altre cartelle senza giochi (come `tg16cd` con solo un `gamelist.xml`) restano come sono. La raccolta resta com'è. Anche `arcade` (e `varcade`) conta come `mame` e confluisce da sola in `mame`: sui dispositivi entrambe girano con lo stesso core MAME, e la copia master ha ogni set una sola volta, ogni file BIOS una sola volta. Se un set sta in entrambe le cartelle con contenuto diverso (versioni MAME diverse), resta quello che si adatta meglio a MAME 2003-Plus: il Workbench confronta i file ROM nello ZIP (nome e dimensione) con il DAT che la raccolta porta con sé (`mame2003-plus.dat` o `mame2003.dat` in una cartella `clrmamepro`, `dat` o `dats` di `mame` o `arcade`, per esempio `mame/clrmamepro/mame2003/mame2003.dat`). Se entrambi si adattano ugualmente o non c'è un DAT, decidono le regole come sempre; la vista del gioco dell'altro indica il set che si adatta meglio. Un profilo di destinazione che indica `arcade` prende `mame`.

- Le altre le accoglie la cartella che porta il nome standard (anche scritto diversamente); se non c'è, la prima in ordine alfabetico.
- Varianti come `snesh`, cartelle senza sistema riconosciuto, cartelle con un nome proprio (`F2`) e cartelle che hai integrato altrove a mano restano fuori. Dove il sistema riconosciuto non è giusto (come `amiga`, che vale come `amiga500`), assegnalo con `t`.
- Se una cartella deve restare una piattaforma a sé, `j` su di essa annulla l'unione; resta salvato. `v` (o un nuovo `j`) la fa confluire di nuovo: una domanda nomina ogni cartella tenuta separata con una casella.

**Copiare insieme le raccolte: su Windows tramite Windows.** Se vuoi riunire più raccolte sul NAS in una (come la tua e quella di una scheda Anbernic), copiale con Esplora file attraverso la condivisione di rete, non sul NAS stesso (Linux, File Station, SSH). Il motivo: Windows tratta `MAME` e `mame` come la stessa cartella e le unisce durante la copia. Linux le considera due cartelle e le crea entrambe una accanto all'altra. Sul NAS ci sono allora cartelle e file che differiscono solo per maiuscole e minuscole, e Windows non riesce più a distinguerli (vedi sotto). Se Windows durante la copia chiede se sostituire un file esistente, è proprio un caso del genere; nel dubbio scegli `Scegli per ogni file` e spunta lì entrambi i lati. Allora Windows li tiene entrambi (quello copiato con un numero nel nome), e decide poi il programma secondo le sue regole quale resta. Copiare in rete richiede più tempo, ma risparmia il riordino. Eccezione: se la condivisione sul NAS distingue maiuscole e minuscole (in Samba `case sensitive = yes`), i doppioni nascono anche tramite Windows. Chi li ha già e sa usare una shell sul NAS può risolverli con `fix_case_twins.sh` dalla cartella del programma.

**Cartelle scritte diversamente.** Se sul NAS ci sono due cartelle che differiscono solo per maiuscole e minuscole (come `mame` e `MAME`), Windows non le distingue sull'unità di rete: mostra i file dell'una con la dimensione o la data dell'altra. Per questo tali cartelle risultano cambiate (gialle) dopo ogni scansione, e giochi dell'una possono comparire nell'altra. Lo stesso vale per i file in una cartella, come `Qix (USA).zip` e `QIX (USA).zip`: Windows legge l'uno al posto dell'altro, quindi il loro contenuto non si distingue. Dimensione e data la scansione le prende dall'elenco della cartella, che le nomina entrambe correttamente; così una tale piattaforma non resta gialla dopo la scansione. Su Windows la panoramica lo segnala una volta per avvio del programma e nomina cartelle e file; su Linux, dove tali nomi sono due, no. La copia master non contiene nomi che differiscono solo per la scrittura: le cartelle confluiscono in una, i file uguali vengono copiati una volta, e un file con contenuto diverso riceve ` [2]` prima dell'estensione (`Qix (USA) [2].nes`), con le sue informazioni di gioco e immagini. Così copia master ed esportazioni si possono usare anche su Windows e su schede SD (FAT32, exFAT). Rimedio c'è solo sul NAS: rinominare o eliminare uno di ciascuna coppia, o per le cartelle spostare lì i loro giochi in una. Il programma non modifica la raccolta.

**Esportare.** `b` (o `Esporta...`) prepara la copia master per un sistema di destinazione, come copia nella cartella `Targets` del repository di giochi. La copia master e la raccolta vengono solo lette. Scegli solo il sistema di destinazione; una prova indica poi cosa viene copiato, quanto spazio serve e quanto è libero, e solo `Esporta` copia. Finché la prova calcola, l'avviso rosso dice: `Prova: non viene ancora copiato nulla.` Con un profilo grande può richiedere minuti. Se lo spazio non basta, non viene copiato nulla. Da lì copi la cartella del sistema di destinazione sulla scheda SD. Finché non c'è ancora una copia master, `Esporta...` è in grigio, e `b` dice solo che prima serve la copia master.

| Sistema di destinazione | Cartella in `Targets` | Cartelle di piattaforma |
| --- | --- | --- |
| Knulli / Batocera | `Batocera/roms` | nomi standard (`snes`, `megadrive`) |
| RetroPie | `RetroPie/roms` | come Knulli / Batocera, con i nomi del `platforms.cfg` di RetroPie (`amiga`, `pc`, `wonderswancolor`; CPS e HBMAME in `arcade`, PC Engine CD e SuperGrafx in `pcengine`) |
| Anbernic Linux | `Anbernic Linux/Roms` | maiuscole del firmware originale (`SFC`, `MD`, `PS`) |
| Onion (Miyoo Mini) | `Onion/Roms` | come Anbernic Linux (un'immagine per gioco in `Imgs`), con le cartelle di Onion (`FC`, `PS`, `SEVENTYEIGHTHUNDRED`); non i port e ScummVM, che richiedono collegamenti propri di Onion |
| Anbernic Android | `Anbernic Android/ROMs` e `Anbernic Android/ES-DE` | nomi di ES-DE (`snes`, `genesis`), che usano anche Daijišhō e RGLauncher |
| muOS | `muOS/ROMS` e `muOS/MUOS/info/catalogue` | nomi a cui muOS stesso assegna un core (`snes`, `wsc`); box, anteprima, manuale e descrizione nel catalogo `<sistema>/box`, `preview`, `manual`, `text` |

- Se la copia master di una piattaforma manca o non è aggiornata, `b` chiede prima: *Aggiorna prima* (come `F12`, poi l'esportazione), *Esporta così* o *Annulla*. Senza alcuna copia master non c'è nulla da esportare.
- RetroPie e Onion sono varianti: riprendono struttura, media e informazioni di gioco di Knulli / Batocera o di Anbernic Linux e hanno solo nomi di cartella propri. Nella scelta stanno sotto la loro base.
- I sistemi che la destinazione non conosce (per esempio `ps2` su Anbernic Linux) vengono tralasciati e indicati nella prova, come le cartelle senza sistema riconosciuto.
- Per consultare: come i sistemi di destinazione chiamano le loro cartelle e dove tengono informazioni e media sta nella [ricerca sui sistemi di destinazione](docs/target-systems-research.md) (in inglese); quale estensione appartiene a quale sistema, nella [tabella delle estensioni](docs/extensions-table.md) (in inglese).
- Se la destinazione mette più sistemi in una cartella (Anbernic Linux: `nes` e `famicom` in `FC`, `ngp` e `ngpc` in `NGP`), lì vengono riuniti. Lo stesso file entra una sola volta; lo stesso nome con un altro contenuto riceve in aggiunta il nome della cartella di origine, per esempio `A (USA) [famicom].nes`. La cartella con il nome standard ha la precedenza.
- Vengono copiati i giochi, cioè i file e le cartelle di gioco di ogni piattaforma (per esempio `Game.pc` per DOS), e le loro informazioni sui giochi e i media dal database, nella forma della destinazione:
  - **Knulli / Batocera:** `gamelist.xml` e media nella cartella della piattaforma, come nella copia master (media in `Media`).
  - **Anbernic Linux:** nessun `gamelist.xml`, ma un'immagine per gioco come `Imgs/<nome della ROM>.png`, come le salvano il firmware originale e il suo Tiny Scraper. Si prende la prima presente tra box art, copertina, scatola 3D, immagine, screenshot, miniatura, mix, schermata del titolo, marquee e logo. Il firmware mostra solo PNG; un JPG viene convertito se Pillow è installato (`pip install pillow`), altrimenti viene tralasciato e contato nella prova. Il firmware originale non mostra video.
  - **Anbernic Android:** `ES-DE/gamelists/<sistema>/gamelist.xml` e i media in `ES-DE/downloaded_media/<sistema>/covers`, `screenshots`, `titlescreens`, `marquees`, `videos`, `manuals` e così via, ognuno con il nome della ROM, come li cerca ES-DE.
- Un `gamelist.xml` nella destinazione viene sostituito quando è cambiato qualcosa.
- Anche `snap`, `title` e `thumb` del `gamelist.xml` vanno con i media; il `gamelist.xml` nella destinazione non indica mai un file che lì manca.
- **Solo le sottocartelle che il sistema di destinazione prevede:** le sottocartelle nella cartella della piattaforma di destinazione le crea l'esportazione stessa (`Media`, `Imgs`, il catalogo di muOS). Una raccolta in una sottocartella che non ha voci nel `gamelist.xml` (per esempio `nes/HACKS` in una copia master più vecchia) non viene copiata, con e senza profilo; la prova la nomina. Un gioco che è esso stesso una cartella (DOS `Game.pc`, più dischi) viene copiato. Un profilo non conta queste sottocartelle nemmeno come file di accompagnamento della sua piattaforma.
- Non vengono copiate le cartelle DAT di un gestore di ROM (`clrmamepro`, `dat`, `dats`) né alcun `gamelist.xml` delle sottocartelle; ES-DE non li legge lì e avvisa a ogni avvio.
- **File degli emulatori** (salvataggi come `.srm` e `.state`, `.nv`, `.hi`, `.cfg`, i `.fs` di FinalBurn, tutto nelle cartelle come `cfg`, `hi`, `nvram`, `saves`, `ppsspp` o `SAVEDATA`) non vengono mai copiati, con e senza profilo: vengono da una raccolta, non dal dispositivo. Quelli del dispositivo restano nella destinazione; un'esportazione non li sovrascrive né li cancella mai.
- **Estensioni che la destinazione non avvia:** ES-DE (Anbernic Android) avvia per ogni sistema solo certe estensioni e salta gli altri giochi con il messaggio `extension is not configured in es_systems.xml`; OpenBOR per esempio solo come `.openbor`, non come `.pak`. Questi giochi restano fuori dall'esportazione per Anbernic Android, con la loro voce nel `gamelist.xml` e i loro media; la domanda prima dell'esportazione li nomina. L'elenco viene dal `es_systems.xml` di ES-DE per Android. Per Knulli/Batocera e Anbernic Linux non si controlla nulla.
- **File BIOS** come `neogeo.zip` o `pgm.zip` vanno sempre con un profilo di destinazione non appena prende un gioco della loro cartella, qualunque cosa chieda il profilo (metadati, stelle, genere); non contano come giochi.
- **I set genitori dei cloni arcade** vengono copiati anch'essi: un clone come `mspacman.zip` non parte senza il suo set genitore (`puckman.zip`). Se un profilo prende un clone, prende con sé il suo set genitore dalla stessa cartella, anche se le condizioni o la dimensione del profilo altrimenti lo escluderebbero; uno bloccato con `x` resta bloccato. Quale set è clone di quale sta nei file DAT (clrmamepro, Logiqx XML) nelle cartelle arcade della copia master, per esempio `mame/clrmamepro/mame2003/mame2003.dat`; se versioni diverse di MAME nominano genitori diversi, vale quello che sta nella cartella. La domanda prima dell'esportazione dice quanti set genitori vengono copiati così, e nomina i cloni presi il cui set genitore non è nella copia master: probabilmente non partono.
- Sempre copie vere, anche sullo stesso disco: una modifica a un file nella destinazione non raggiunge mai la copia master.
- Un'ulteriore esportazione nella stessa cartella copia solo ciò che è nuovo o è cambiato (dimensione o ora). I file nella destinazione che l'esportazione non nomina restano dove sono.


**Unire piattaforme.** Se la stessa piattaforma sta in due cartelle, per esempio `A2600` e `atari2600` o `famicom` e `nes`, `j` pianifica che confluiscano in una nella copia master: `j` (o `Unisci...`) sulla piattaforma che confluisce, poi `j` sulla destinazione; `Esc` annulla. Nella raccolta nulla viene spostato, eliminato o rinominato; `j` sulla piattaforma che confluisce annulla l'unione.

- Da allora entrambe sono una piattaforma: la panoramica mostra una riga con i numeri di entrambe le cartelle e, rientrata sotto, la cartella che confluisce. `Invio` su una delle due le apre insieme in un solo elenco.
- Le regole confrontano entrambe le cartelle: se lo stesso file sta in entrambe, viene marcata la copia nella cartella che confluisce. Se un file ha lo stesso nome ma altro contenuto, vale come `Zelda (USA) [famicom].nes` ed è alla pari con l'altro. Nell'elenco i file della cartella che confluisce hanno il suo nome tra parentesi dopo, per esempio `Zelda (USA).nes  [famicom]`.
- `k`, `x`, `e` e `n` valgono per il file nella sua cartella; restano anche se annulli l'unione.
- Nella copia master entrambe finiscono in una cartella con il nome standard della destinazione e un `gamelist.xml` comune. Un file che entrambe le cartelle mantengono riceve, dalla parte della cartella che confluisce, il nome della cartella: `Zelda (USA) [famicom].nes`. Da una copia marcata dello stesso file la voce prende le informazioni e i file multimediali mancanti; di preferito, tempo di gioco e numero di partite vale il valore maggiore.
- Valgono le impostazioni proprie della destinazione.

**Numeri di elenco.** Alcune raccolte numerano i loro giochi di seguito, anche direttamente nella cartella della piattaforma: R36Ultra `nes` ha da `001 Super Mario Bros.nes` a `500 Shatterhand.nes` tra circa 7.000 file senza numero. Questi numeri spariscono nella copia master, nella cartella della piattaforma come nella sottocartella, se valgono tre condizioni: almeno 15 file portano davanti un numero con lo stesso numero di cifre (da `001` a `500`), nessun numero compare due volte, e i numeri coprono almeno il 90 % del loro intervallo; ogni tanto ne può mancare uno (R36Ultra `nes`: 497 su 500). Gli altri numeri restano: `3-D WorldRunner`, `3 in 1 Supergun` o `1942` non fanno parte della sequenza. Nelle cartelle arcade ogni numero resta, lì è il nome del set. Anche il nome nel `gamelist.xml` perde un numero che il nome del file nella copia master non ha più: `001 Super Mario Bros` diventa `Super Mario Bros`. Un nome che hai cambiato con `e` il programma lo lascia com'è. Le piccole cartelle numerate (meno di 15 file) tengono i loro numeri; se serve, rinominali a mano (vedi **Rinominare file**).

**File elenco dei giochi.** Un `.cue`, `.gdi` o `.m3u` nomina gli altri file di un gioco (`track01.bin`); il programma lo legge perché questi file vadano con il gioco. Lo legge solo se è grande al massimo 1 MB e contiene testo. Uno più grande è un'immagine con l'estensione sbagliata (per esempio un `Daytona USA (USA).gdi` di 770 MB): non nomina file e viene copiato come ogni altro file.

**Raccolte nelle sottocartelle.** Alcune cartelle di piattaforma contengono sottocartelle con una propria raccolta di giochi, come `famicom/# PT-BR #` (giochi tradotti) o `famicom/top100` (`001 - Super Mario Bros. 3 (USA).zip` …). Conta come tale una sottocartella con almeno due giochi diversi e solo ROM al suo interno, di qualsiasi tipo: `gb/Featured Games` con file `.gb` ne fa parte, anche se `gb` stessa contiene solo ZIP. Le cartelle di media come `images`, le cartelle di gioco come `Game.pc`, un gioco su più dischi, le cartelle con file di programma (`.exe`, `.dat`, `.hi`, `.nv` …) e le cartelle di un emulatore come `hi`, `nvram`, `cfg`, `saves` o `snap` non contano; le ultime non entrano neppure nella copia master. Le impostazioni di un emulatore per l'intera cartella (`sfc.cfg` e `smc.cfg` in `sfc/Featured Games`) e i salvataggi accanto alle ROM (`.srm`, `.rtc` in `gbc/Featured Games`, un `.srm` in `nes/HACKS`) non disturbano: la sottocartella conta comunque come raccolta, e questi file non entrano nella piattaforma quando viene integrata. Una sottocartella che contiene solo cartelle per lettera (da `A` a `Z`, `0-9`, `#`) conta come una raccolta con i giochi di tutte le lettere, per esempio `gb/GB official game ROM complete works/A/…`.

- La panoramica le mostra rientrate sotto la loro piattaforma, all'inizio con `(non integrata)`, in giallo e corsivo perché si vedano. Così restano fuori dalla copia master finché non le integri espressamente. Vengono scansionate solo all'integrazione; ma la colonna `File` mostra già prima quanti file di gioco contengono (`sfc/GAMES` con 3.406), e `Invio` mostra i loro file di gioco per nome senza integrare nulla: un `✓` davanti a ogni file il cui nome la piattaforma ha già (per `mame/# MK #` tutti e tre).
- `j` su una tale sottocartella la integra nella sua piattaforma e la scansiona subito; la riga mostra allora `top100  → famicom`. Un secondo `j` la lascia di nuovo fuori. Integrata vuol dire: i suoi giochi confluiscono nella piattaforma, non in una sottocartella propria della copia master; le regole tengono una versione per gioco attraverso tutte le cartelle, così da una sottocartella si aggiungono solo i giochi che la piattaforma non ha già in una versione migliore. Se la piattaforma stessa confluisce in un'altra (`sfc` in `snes`), la riga nomina anche la sua cartella: `sfc/Featured Games  → snes` accanto a `Featured Games  → snes` da `snes`; entrambe si possono integrare una per una. `Invio` su una sottocartella integrata apre la piattaforma; `n`, `t` e `F2` non valgono per le sottocartelle.
- Una sottocartella che porta il nome di un emulatore (`fba`, `fbneo`, `mame2003-plus` e simili) confluisce da sola nella sua piattaforma se contiene ROM. Se contiene solo salvataggi, NVRAM e impostazioni dell'emulatore (`aburner.fs`, `sf2.nv`), resta fuori; `j` decide come per ogni altra sottocartella.
- Una sottocartella che si chiama come la sua piattaforma, solo scritta diversamente (come `mame/MAME` o `gb/GB`, dopo aver spostato una cartella nell'altra), non è una raccolta a sé: confluisce da sola nella sua piattaforma. La piattaforma mostra allora `non scansionata` finché non la apri o la scansioni con `r`. `j` la toglie, e resta fuori finché un nuovo `j` non la integra di nuovo.
- Una volta integrata, i suoi giochi vengono analizzati insieme a quelli della piattaforma, come con `j` tra due piattaforme: lo stesso file nella sottocartella e nella piattaforma viene marcato nella sottocartella. Nella copia master finiscono piatti nella cartella della piattaforma, senza la sottocartella e senza cartelle per lettera; se la piattaforma stessa confluisce in un'altra, le sue sottocartelle la seguono. Le sottocartelle con solo file di accompagnamento come `backup/gamelist.xml` o registri non entrano nella copia master.
- Se i file di una sottocartella sono numerati in sequenza, il numero sparisce nella copia master: `001 - Super Mario Bros. 3 (USA).zip` diventa `Super Mario Bros. 3 (USA).zip`, e nel confronto non conta. Altrimenti resta, come per `1943 - The Battle of Midway (U) (PT-BR).zip`. Quando una numerazione conta come sequenza sta sotto **Numeri di elenco** più avanti.

**Arricchire da un'altra raccolta.** Una raccolta che includi sotto `Collezioni...` come «Solo informazioni e media» (vedi sotto), per esempio una seconda raccolta o un vecchio insieme già sottoposto a scraping, riempie da sola a ogni `F12` ciò che manca qui. Viene solo letta, mai modificata. Il pulsante `Arricchisci...` e il tasto `i` per un arricchimento una tantum non ci sono più; ciò che un arricchimento una tantum precedente ha dato resta. Così l'arricchimento abbina:

- Le **piattaforme** vanno insieme se le loro cartelle hanno lo stesso nome (maiuscole e minuscole non contano) o altri nomi comuni dello stesso sistema, per esempio `genesis` e `megadrive`, `a2600` e `atari2600`, `tg16` e `pcengine`. Una cartella dell'altra raccolta arricchisce anche le proprie cartelle che con `j` o `v` confluiscono nel suo partner: `psp` dell'altra raccolta riempie quindi anche `pspminis` e `psp/PSP-`. Ogni cartella propria prende da una sola cartella dell'altra raccolta, prima da quella con lo stesso nome. La domanda nomina le cartelle senza partner.
- I **giochi** vanno insieme, in quest'ordine: 1. stesso contenuto (checksum; per uno ZIP più della metà dei suoi file deve stare in esattamente un gioco dell'altra raccolta, perché i giochi arcade della stessa scheda condividono dei chip, come le stesse PROM in Pac-Man, Ms. Pac-Man e Pengo; un singolo file che due giochi della tua raccolta hanno in comune, come la stessa traccia audio in `Crazy Taxi 2.A1.bin` e `Dead or Alive 2 (USA).A1.bin`, non conta per il contenuto, solo per il nome; lo stesso vale per uno che nell'altra raccolta sta in giochi diversi, mentre le copie dello stesso gioco lì sì; vengono letti solo i file di dimensione adatta; i checksum dei propri file che la scansione non conosceva ancora il database li conserva, un'ulteriore esecuzione non li legge di nuovo), 2. stesso nome di file, 3. lo stesso gioco nella stessa regione, secondo lo stesso confronto dei nomi delle regole (`Pac-Man (USA)` = `PacMan (USA) (Namco)`), ma solo se corrisponde esattamente una voce. Un'altra regione (`Contra (Japan)` per `Contra (USA)`) non vale. Una voce senza ROM nell'altra cartella può corrispondere comunque per nome (passi 2 e 3).
- Vengono **riempiti** solo i campi vuoti: nome, nome per l'ordinamento, descrizione, valutazione, data, sviluppatore, editore, genere, numero del genere, giocatori, regione, lingue, per bambini. Solo per la descrizione vince la più lunga: se quella dell'altra raccolta è più lunga della tua, sostituisce la tua; Annulla riporta la tua. I campi che hai modificato a mano (`✎`) restano. Preferito, nascosto, tempo di gioco, conteggio delle partite e ultima partita non vengono mai presi: descrivono come si è giocato altrove.
- **File multimediali** (immagini, video, manuali) vengono annotati se la ROM qui non ne ha ancora uno di quella categoria, nemmeno tramite il confronto dei nomi. Nell'altra cartella contano anche i file a cui il suo `gamelist.xml` non rimanda, se il nome corrisponde esattamente o tramite il confronto dei nomi (allora solo stesso gioco, stesse parentesi, esattamente una corrispondenza); la prova li conta a parte. Non viene copiato nulla: il database annota dove sta il file nell'altra raccolta, e solo la copia master lo copia (in `images`, `videos` o `manuals`). Se l'altra raccolta allora non è raggiungibile (per esempio un disco mancante), la domanda della copia master nomina i file mancanti; una nuova scansione non li dimentica.
- Nella **vista del gioco** i campi presi portano un `⇐`, e una riga indica da dove vengono. Una nuova importazione del proprio `gamelist.xml` li lascia com'erano finché non ha un valore per quel campo; se ne ha uno, vale quello.
- **Cartelle arcade tra loro:** `F12` fa sì che le cartelle arcade della tua raccolta si arricchiscano a vicenda, da solo e solo se i loro file o le informazioni sono cambiati dall'ultima volta (`mame`, `fbneo`, `neogeo`, `cps1` …, tutto ciò che la panoramica elenca sotto Arcade): lo stesso gioco sta spesso in più di esse, e ciò che una sa, all'altra manca. Stanno insieme i file con lo stesso nome il cui contenuto coincide per più della metà; per questo non si legge nulla, le checksum sono già nel database. Se ci sono più partner, dà quello con la descrizione più lunga, poi quello con più campi e media. Valgono le stesse regole di sopra (campi vuoti, la descrizione più lunga). La domanda di `F12` lo nomina: `Integrato da le proprie cartelle arcade tra loro: 12 giochi …`.
- Entrambe le raccolte restano come sono.

Per l'origine dei campi il database riceve una nuova colonna (versione 6); le versioni precedenti del programma poi non lo aprono più.

**Includere altre raccolte.** `Collezioni...` nella panoramica prende da un'altra raccolta anche i suoi giochi (`Intera`) oppure solo informazioni e media. Un nuovo pacchetto di ROM sul NAS diventa così parte della tua raccolta senza copiarlo: solo nel database, entrambe le cartelle vengono solo lette. Solo la copia master prende da tutte le raccolte il gioco migliore.

- **Aggiungere:** scegli la cartella con la solita scelta delle cartelle del programma e dai un nome breve (viene proposto il nome della cartella, per esempio `Paket2`). La cartella deve stare fuori dalla propria raccolta e dal suo game repository; un game repository proprio dell'altra raccolta non viene considerato.
- **Panoramica:** le sue cartelle vengono scansionate come le proprie e confluiscono da sole nella cartella dello stesso sistema; rientrate sotto di essa stanno come `Paket2: SFC`. Un sistema che ha solo la raccolta inclusa sta come riga propria e si aggiunge senza domanda. I nomi delle cartelle di ogni raccolta vengono letti per sé (`SFC`, `FC` del firmware di serie come `snes`, `nes`).
- **Doppioni:** valgono le tue regole (regione, versione, `delete_tags`) attraverso tutte le raccolte. Se non vedono differenze, vince la propria raccolta, poi quelle incluse nel loro ordine. Nella vista del gioco un file di una raccolta inclusa sta come `Zelda (USA).sfc  [Paket2: SFC]`.
- **Copia master:** se vince un file della raccolta inclusa, prende con sé le informazioni della propria, secondo le regole dell'arricchimento: i campi vuoti vengono riempiti, vince la descrizione più lunga, vince ciò che è stato cambiato a mano (✎). Se tieni (con `k`) due file diversi con lo stesso nome, quello della raccolta inclusa riceve in più il suo nome: `Zelda (USA) [Paket2].sfc`. Una cartella che hai segnato con `n` come «senza giochi» (`bios`, `bezels`) entra intera nella copia master come per la propria raccolta, con il suo nome: `Paket2: bios` finisce in `bios`, e un file che ha anche la propria cartella `bios` resta il proprio.
- **Non raggiungibile** (NAS spento, unità mancante): le sue cartelle spariscono dalla panoramica, ma nulla viene dimenticato, e `F12` lascia i suoi giochi nella copia master; la domanda prima di `F12` nomina la raccolta.
- **Maiuscole e minuscole:** le cartelle di una raccolta inclusa che differiscono solo in questo (`MAME` e `mame` sul NAS) restano fuori finché non vengono corrette sul NAS; l'avviso della panoramica le nomina.
- **Rimuovere:** `Collezioni...` → `Rimuovi`, nome breve, domanda. Le sue piattaforme escono dal database, il prossimo `F12` toglie i suoi giochi dalla copia master; dove allora vince di nuovo un gioco proprio, questo ha le sue informazioni. Nella cartella stessa non cambia nulla.
- **Solo informazioni e media:** dopo il nome breve il programma chiede che cosa deve portare la raccolta: `Intera` (anche i suoi giochi, come sopra) o `Solo informazioni e media`. Una raccolta solo per le informazioni, per esempio un vecchio insieme già sottoposto a scraping come `Combined_R1.1` o la copia master salvata, non porta giochi né righe nella panoramica. Secondo le regole dell'arricchimento (sopra) riempie i campi vuoti, vince la descrizione più lunga, i media si aggiungono, ciò che è stato cambiato a mano resta. Lo fa `F12` da solo prima di pianificare, ma solo se dall'ultima volta è cambiato un `gamelist.xml` della raccolta o sono cambiati i file della propria raccolta; altrimenti costa solo uno sguardo alle cartelle. La domanda di `F12` dice quanti giochi hanno ricevuto qualcosa (`Integrato da R11: 12 giochi …`). L'elenco sotto `Collezioni...` la mostra con `(solo informazioni e media)`. Per essa `Rimuovi` chiede se resta ciò che ha riempito (`Tieni`: descrizioni e media salvati restano, la sua cartella può poi sparire) o se viene annullato (`Annulla`).
- **Salvare i media ripresi:** i media che l'arricchimento (una raccolta «Solo informazioni e media» o un arricchimento una tantum precedente) riprende da un'altra raccolta, `F12` li copia dopo aver scritto la copia master nel game repository, nella cartella `Donor Media` (sotto, il percorso senza unità, per esempio `Donor Media\Software\ArcadeImages\Sicherung\Golden Copy\nes\Media\…`). La domanda di `F12` dice quanti sono, il messaggio dopo quanti sono stati salvati. La copia master non viene riscritta per questo e resta aggiornata. Dopo il programma non ha più bisogno dell'altra raccolta; può sparire. `Rimuovi` con `Annulla` cancella anche i suoi media salvati. La prima esecuzione può durare con molte immagini e video e richiede lo spazio corrispondente; il database viene scritto in blocchi di 500 media, un'interruzione ripete al massimo un blocco.
- **Cartelle con soli media:** se una cartella di sistema dell'altra raccolta non ha un `gamelist.xml` ma sottocartelle, come la cache di uno scraper (Skraper: `downloaded_images` con `Contra (USA)-boxart.png`, `-video.mp4` …, `manuals` con `Contra (USA)_(us).pdf`), l'arricchimento assegna i suoi media ai propri giochi per nome: esattamente o in modo stretto secondo il confronto dei nomi delle regole, solo tipi che un gioco non ha ancora. I manuali (PDF) si aggiungono come tipo `manual`. Se qualcosa è cambiato, `F12` lo riconosce dall'ora delle sottocartelle.
- **Versione per terminale:** lo stesso pulsante `Collezioni...`; la cartella la scegli nella scelta delle cartelle, il nome breve lo digiti.

Le raccolte il database le ricorda in una nuova tabella (versione 15, con il tipo di raccolta versione 16, con i media salvati versione 17, con lo stato del confronto arcade versione 18); le versioni più vecchie del programma poi non lo aprono più.

**Avanzamento.** `F12` per tutte le piattaforme e l'arricchimento lavorano in background: la riga in basso mostra cosa succede (per esempio arricchendo `Lettura di psx: 131 di 131 voci`, poi `Confronto del contenuto in psx: 47 di 131 file`; durante la pulizia prima `Pianifico la copia master: psx (3 di 40)`, poi `Confronto con la copia master: 40000 di 108000 file`, poi `Aggiorno la copia master: 120 di 900 file`; per la pianificazione (se un media c'è, quanto è grande un file) e il confronto il programma legge dimensione e data cartella per cartella, su un'unità di rete molto più in fretta che file per file; con immagini di CD su un'unità di rete questo confronto può durare molti minuti la prima volta), accanto una barra di avanzamento. Mentre si scrive la copia master e durante l'esportazione, dopo i primi 20 secondi compare anche quanto manca circa (`…, ancora circa 2 h 10 min`); il calcolo si basa sui byte già scritti e sul tempo impiegato, non sul numero di file, perché un'immagine di CD è cento volte più grande di una ROM NES. Durante `Scansiona tutto`, la copia master, l'esportazione e l'arricchimento una riga rossa in alto dice che può durare da alcuni minuti ad alcune ore, così come mentre `j` integra e scansiona una sottocartella. Se nel frattempo premi un tasto della panoramica (come `n`, `j`, `F12`), una riga gialla dice per alcuni secondi che agisce solo quando il lavoro è finito; nella versione per terminale lo stesso messaggio appare in basso a destra. La finestra resta utilizzabile, ma la panoramica è bloccata. Mentre i file vengono scritti, la finestra non si può chiudere; la riga in basso dice allora `Attendere`. Nella versione per terminale la barra sta sotto la riga di stato della panoramica. Se torni da una piattaforma con `Esc` o `Panoramica`, il programma ricalcola solo questa piattaforma, con le cartelle che le appartengono; le altre righe restano com'erano (su un NAS con 390 cartelle un secondo invece di 20). Se per le altre è cambiato qualcosa sull'unità, la panoramica lo mostra al prossimo caricamento completo, per esempio dopo `Scansiona tutto`, `F12` o l'apertura della raccolta. Anche il caricamento completo della panoramica legge le cartelle delle piattaforme in parallelo invece che una dopo l'altra, e gira in background; la finestra continua a disegnarsi, ma per quei secondi non accetta tasti né clic. Nel frattempo una riga blu in alto mostra `Leggo la panoramica dal database …` e in basso una barra che scorre; nella versione per terminale il testo sta nella riga di stato all'avvio. Così non appare più come «Non risponde», bianca o rimpicciolita.

**Cartelle senza giochi.** Una cartella come `bios` o `saves` non contiene giochi. `n` segna la cartella evidenziata come `senza giochi`: non viene né scansionata (neanche da `Scansiona tutto` e `--scan-all`) né aperta, non conta nel totale, e `Nascondi vuote` la nasconde; se l'interruttore è attivo, dopo `n` la riga di stato dice che la cartella ora è nascosta e che `h` la mostra. Se la cartella confluiva in un'altra (per esempio `sms` in `mastersystem`), lascia questa unione. Ciò che il database sapeva di lei viene cancellato. Una cartella `senza giochi` entra intera nella copia master, così com'è (`bios`, `bezels`). Lo stesso vale per una cartella con giochi su laserdisc per Daphne (`daphne`): lì un gioco è una cartella `ace.daphne` con la sua ROM in `roms/ace.zip`, e il `gamelist.xml` nomina le cartelle `.daphne`. Entra nella copia master con `roms/`, le cartelle dei media e il `gamelist.xml`; la sua pagina conta ogni cartella `.daphne` come un gioco, e l'esportazione prende le voci con sé. Se non deve entrare affatto, per esempio una cartella con programmi (`kodi`, `teamzt`) o una raccolta per genere di molti sistemi (`shmups`), premi una seconda volta `n`: lo stato diventa `escluso`, la cartella resta fuori dalla copia master, e il prossimo `F12` toglie ciò che uno precedente ne ha copiato. Un terzo `n` la rende di nuovo una cartella normale; è allora `non scansionata` e può di nuovo confluire in un'unione. Un pulsante per questo non c'è, di proposito. Una cartella con lo stato `escluso` sta in giallo e corsivo, come una sottocartella non integrata.

**Distribuire cartelle miste.** Una raccolta per genere o per serie come `Retropie32: shmups` o `Retropie32: collections` contiene giochi di molti sistemi. `j` su una cartella senza sistema noto guarda a quali piattaforme appartengono i suoi giochi; su un NAS ci vogliono alcuni secondi, perché il programma per farlo guarda dentro gli ZIP. Se dei giochi appartengono a una piattaforma, chiede se distribuirli e prima dà i numeri: quanti giochi vanno dove (per esempio `pcengine 41, megadrive 29, snes 24`), quanti file restano fuori e perché (`set arcade 312, immagine CD 13, .bin 3`) e dove starà l'elenco dei file non assegnati. Altrimenti `j` sceglie come sempre la prima cartella di un'unione.
- La piattaforma si riconosce dall'estensione del file, per uno ZIP dall'estensione del file di gioco al suo interno; l'intero ZIP va allora invariato nella cartella. La base è una tabella di tutte le console e gli home computer secondo RetroPie ed ES-DE ([tabella delle estensioni](docs/extensions-table.md), in inglese): estensioni che usa un solo sistema (`.gba`, `.nds`, `.a26`, `.d64`, `.adf` …) e quelle che una console usa di suo e altre solo tramite un emulatore comune (`.sms` Master System, `.md` e `.smd` Mega Drive, `.nes` NES, `.pce` PC Engine).
- Una sottocartella che porta il nome di una piattaforma o di un emulatore (`neogeo`, `fba`, `mame2003`) le dà i suoi ZIP e i file di questa piattaforma. Le cartelle dei media (`downloaded_images`, `snap`, `wheel`) e i salvataggi (`.srm`, `.hi`, `.nv`, `.fs`) non contano.
- Resta fuori ciò che non si può assegnare con chiarezza: `.bin`, immagini CD (`.chd`, `.cue`, `.iso`, `.img`, `.pbp`), estensioni di più sistemi (`.rom`, `.dsk` …) e set arcade (ZIP con molti file di chip; non si vede per quale sistema sono).
- Una sottocartella di una cartella senza sistema i cui file non si possono assegnare tutti (`collections/pacman` con soli set MAME) sta in grigio e corsivo con l'avviso `pacman  (assegnazione impossibile, vedi Non distribuiti.txt)` e lo stato `escluso`. `j` la integrerebbe solo nella cartella senza sistema, che nessuna esportazione prende; per questo su di essa non si può cambiare nulla: `j`, `Invio` e gli altri tasti nominano solo il motivo e l'elenco. I suoi file stanno nell'elenco dei file non distribuiti, anche se la cartella sopra non è distribuita. In cima a questo elenco sta che cosa fare: spostare a mano i file nella raccolta nella cartella della piattaforma giusta (i set arcade di MAME per esempio in `mame`) e scansionare quella piattaforma; il programma stesso non sposta nulla.
- Dopo `Sì` la cartella stessa diventa `escluso`, e per ogni piattaforma compare una cartella con solo i suoi file, per esempio `Retropie32: shmups [pcengine]`. Confluisce da sola nella cartella di questa piattaforma, come una sottocartella integrata; lì le regole decidono come sempre sui doppioni. Se la copia master non ha ancora una cartella per una piattaforma (per esempio `x68000`), la nuova cartella diventa essa stessa questa piattaforma. Nella copia master i giochi finiscono piatti nella cartella della piattaforma, anche dalle sottocartelle (`megaman/Mega Man.nes` diventa `nes/Mega Man.nes`). `Scansiona tutto` o `F12` scansionano le nuove cartelle.
- Ciò che resta fuori sta nel game repository in `Non distribuiti.txt`, per riga il percorso completo, il motivo e, dove noto, la possibile piattaforma; così lo si può copiare a mano nelle cartelle giuste. Il file vale per tutte le cartelle distribuite insieme e viene riscritto a ogni distribuzione.
- `j` su una cartella distribuita chiede se annullare la distribuzione. Allora le cartelle per piattaforma spariscono, e la cartella riprende lo stato di prima.

**Le modifiche a mano** (`k`/`x`) stanno subito nel database in una raccolta; `Esc` per tornare alla panoramica, un'altra cartella o la chiusura quindi non chiedono più se scartarle. Solo per una singola cartella senza raccolta il programma chiede ancora. Restano salvate, anche dopo la chiusura, finché esegui o scansioni di nuovo la piattaforma. Un file tenuto con `k` resta tenuto anche dopo: dopo l'esecuzione non conta più come modifica in sospeso, perde lo sfondo marrone e porta la nota `Tenuto a mano (resta fino a x)`, anche dopo una nuova scansione e quando l'esecuzione ha tolto il numero davanti al suo nome. Solo `x` lo restituisce alle regole. Se un file cambia, la sua modifica a mano decade.

**Impostazioni per una piattaforma.** Quando una piattaforma è aperta, le impostazioni mostrano in alto `Impostazioni generali` o `Impostazioni specifiche per NES`. Con la scelta specifica, priorità, parole da eliminare e la scelta tra file normale e ZIP valgono solo per questa piattaforma; stanno nel database, e `redundanz_config.json` resta lo standard per tutte le altre. Nuove impostazioni specifiche partono dai valori standard; tornare a `Impostazioni generali` le scarta. La riga sotto il titolo delle impostazioni indica dove vengono salvate: `redundanz_config.json` oppure, con la scelta specifica, il database della raccolta (la lingua resta in `redundanz_config.json`). La lingua vale sempre per tutto. Nella panoramica queste piattaforme hanno un `*` dopo il nome.

**Senza finestra**, `--scan-all` scansiona tutte le piattaforme, per esempio di notte:

```powershell
python rom_cleanup_workbench.py "D:\Game-Repository" --scan-all
```

Puoi indicare il repository di giochi o la cartella `roms`, se sta nel repository di giochi. Se la raccolta sta altrove, indica il repository di giochi. Se una cartella `roms` non ha ancora un repository di giochi, `--scan-all` lo dice e non fa nulla; lo si crea nella finestra o nella versione per terminale. Con `--deep-scan` ogni file viene riletto (scansione completa). In questo modo non viene mai eliminato nulla.

## Finestra di analisi

Poiché i file ZIP devono essere estratti per ottenere dimensione, checksum SHA-256 e nome del loro contenuto, dopo la scelta di una cartella può passare un momento prima che compaiano i risultati.

La riga verde in alto mostra a sinistra `Rom Cleanup Workbench` e a destra la cartella; sotto c'è in verde `Piattaforma:` con il nome della cartella aperta in grassetto, seguito da `*` come nella panoramica se la piattaforma ha impostazioni proprie; poi segue una riga vuota. A destra ci sono i tasti principali della vista, nell'elenco `x Elimina`, `k Mantieni`, `Enter Info gioco`, `F12 Esegui la pulizia` e `F1 / ? Aiuto: altri tasti`, nella panoramica `Enter Apri`, `r Scansiona`, `a Scansiona tutto`, `F1 / ? Aiuto: altri tasti` e dopo `F12 Pulisci tutto`. `F1` o `?` mostra al posto dell'elenco tutti i tasti, ordinati per argomento; `Esc`, `F1` o `?` li chiude di nuovo. Nella panoramica entrambi mostrano i tasti della panoramica e sotto, in `Da sapere`, cosa significano gli stati, la scansione e la scansione profonda. La priorità in vigore la mostrano le impostazioni. Nella panoramica anche la parola `Raccolta` è verde. La penultima riga verde mostra lo stato, durante l'analisi per esempio `Analisi: 120 di 2007 file`. Nel frattempo compare anche una barra di avanzamento al centro. La finestra mostra anche gli errori, per esempio nella configurazione, e finché l'analisi fallisce non si può eliminare nulla. Durante l'eliminazione la barra di avanzamento compare al centro e la riga verde mostra per esempio `Eliminazione: 120 di 500 file`; la finestra non accetta input finché l'eliminazione non è finita. Poi comunica il risultato e toglie i file eliminati dall'elenco senza analizzare di nuovo la cartella; i file che non si sono potuti eliminare restano marcati. `F5` analizza di nuovo la cartella se lo vuoi. In basso a destra ci sono `Impostazioni...`, in una piattaforma della raccolta `Panoramica` (nella panoramica `Cartella...`) e `Analizza di nuovo`; la copia master la crei nella panoramica con `Copia master...`. Un pulsante per chiudere non c'è: `Esc` o `q` porta da una piattaforma alla panoramica, una seconda volta chiude il programma (come la `X` della finestra).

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
| `F12` | come il pulsante `Copia master...` della panoramica: creare o aggiornare la copia master, dopo una domanda (vedi [Creare la copia master](#la-raccolta-molte-piattaforme-e-il-database)); nella raccolta non viene eliminato nulla |
| `f` | in una piattaforma solo un avviso: un altro repository di giochi lo scegli nella panoramica (`Esc`, poi `f`) |
| `r` o `F5` | analizza di nuovo, rilegge anche la configurazione |
| `c` | mostra i riconoscimenti |
| `Enter` | in una piattaforma della raccolta: tutto ciò che si sa del gioco evidenziato (anche doppio clic nella finestra); `Enter`, `Esc` o `q` chiude |
| `n` | in una piattaforma della raccolta: segna i file selezionati come `non è un gioco` (per esempio un file BIOS) o lo annulla |
| `g` | in una piattaforma della raccolta: il rapporto gamelist della piattaforma |
| `e` | nella vista del gioco: modifica le informazioni del gioco; `Ctrl+S` salva, `Esc` torna indietro |
| `F1` o `?` | mostra o nasconde tutti i tasti |
| `q` o `Esc` | chiude senza eliminare nulla; in una piattaforma di una raccolta entrambi tornano prima alla panoramica; dopo modifiche a mano il programma chiede prima |

Linee orizzontali separano i giochi, e un gioco su due ha lo sfondo grigio scuro. La colonna `Dimensione` mostra la dimensione di ogni file in KB, arrotondata per eccesso come in Esplora file di Windows (`1.234 KB`); `?` significa che non è stato possibile leggere la dimensione. La dimensione viene letta durante l'analisi. I file mantenuti sono mostrati in grassetto verde sotto `Mantieni:`, quelli da eliminare in rosso sotto `Da eliminare`. La finestra mostra testo bianco in Lucida Sans Typewriter 11 pt su sfondo nero. Se il font non è installato, Windows sceglie in silenzio un sostituto. I file spostati a mano hanno lo sfondo marrone e portano la nota `A mano`; mentre la riga è selezionata, appare blu. Le note del programma restano invariate, anche se si riferiscono a un file che hai spostato.

`Rimossi del tutto` nasconde tutti i giochi di cui resta qualcosa, il filtro i giochi che non corrispondono. **I loro file marcati comunque non arrivano nella copia master.** I giochi che hai cambiato a mano restano sempre visibili, a meno che il filtro non li nasconda.

### Filtro

Il campo del filtro a sinistra nella riga in basso restringe la vista attuale ai giochi con un nome di file che contiene il modello. Un gioco resta completo se uno dei suoi file corrisponde. L'elenco si aggiorna poco dopo la digitazione; il contenuto dei file non viene letto.

- `*` sta per un numero qualsiasi di caratteri, `?` per esattamente uno. Tutti gli altri caratteri, compresi `[` e `]`, valgono alla lettera, e maiuscole e minuscole non contano. Gli spazi all'inizio e alla fine contano solo tra virgolette: `" by "` trova `Mario by Mick` ma non `Moby Dick`; senza virgolette `by` li trova entrambi.
- Il modello può comparire in qualsiasi punto del nome: `Beta`, `*Beta*` e `Mario?2` trovano tutti anche `Super Mario 2 (Beta).nes`. Di conseguenza `S*` trova ogni nome che contiene una `S`, non solo i nomi che iniziano con essa.
- `Invio`, `Tab` e la freccia giù tornano all'elenco; `Esc` svuota il filtro e torna all'elenco.
- Finché il cursore è nel campo, i tasti scrivono solo lì: `x`, `k`, `Enter`, `f`, `r`, `F5` ed `Esc` non eseguono le loro funzioni dell'elenco.
- Il filtro resta attivo dopo `F5`, dopo l'eliminazione e dopo la scelta di un'altra cartella. Non viene salvato.

**Il filtro cambia solo la visualizzazione. I file marcati nascosti dal filtro comunque non arrivano nella copia master.**

### Impostazioni

Il pulsante `Impostazioni...` nella riga in basso, o `s`, mostra le modifiche più frequenti a `redundanz_config.json` nella finestra principale, al posto dell'elenco dei file. A sinistra ci sono le parole da eliminare e sotto la priorità, perché le parole da eliminare decidono prima della regione; a destra la lingua dell'interfaccia, la scelta tra file normale e file ZIP e i preferiti. `Salva` o `Annulla`, `Esc`, `Ctrl+E` o un altro clic su `Impostazioni...` riportano l'elenco. Nella panoramica della raccolta `s` apre le impostazioni generali per tutte le piattaforme; `Salva` o `Annulla` riportano alla panoramica, e le regole cambiate ricontano gli stati delle piattaforme. Nel frattempo il filtro, le viste, `Analizza di nuovo` e `Cartella...` sono bloccati, e `x`, `k`, `Enter` e `F12` non fanno nulla, perché nell'elenco nascosto non cambi niente.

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

Senza Textual il programma lo dice e non elimina nulla. Lo schermo ha le righe della finestra dall'alto in basso: la riga verde del titolo con la cartella (anche nella panoramica della raccolta, come in ogni pagina), la piattaforma con i tasti principali, l'elenco, il campo filtro con l'interruttore `Solo nomi dei giochi`, le tre viste e la riga verde di stato. Nell'elenco ogni gioco inizia con il suo nome in grassetto, seguito da trattini fino al bordo destro; un avviso come `Grafie diverse del nome` sta in questa riga. In un terminale stretto, per esempio le 80 colonne di PuTTY, i nomi dei file e gli avvisi lunghi vanno a capo nella loro colonna invece di uscire dallo schermo. `Niente da fare.` lampeggia con il lampeggio proprio del terminale; in PuTTY il testo lampeggiante va forse prima attivato. Domande e messaggi compaiono in una cornice sopra l'elenco, con pulsanti nella lingua del programma; `No` è preselezionato.

A destra della piattaforma ci sono i tasti principali; `F1` o `?` li mostra tutti, ordinati per tema. La finestra e la versione per terminale hanno gli stessi tasti.

| Tasto | Effetto |
| --- | --- |
| Frecce | seleziona una riga, con Maiusc più righe |
| `Tab` / `Maiusc+Tab` | gioco successivo / precedente; viene selezionato il suo primo file |
| `x` / `k` | marca i file selezionati per l'eliminazione / li mantiene |
| `1` `2` `3` | le viste `Da eliminare`, `Rimossi del tutto`, `Tutti i giochi` |
| `z` | mostra solo i nomi dei giochi o di nuovo i file (come l'interruttore `Solo nomi dei giochi`) |
| `/` | va al campo del filtro |
| `F12` | creare o aggiornare la copia master, dopo una domanda (come `Copia master...` nella panoramica; da una piattaforma si passa per questo alla panoramica) |
| `f` | in una piattaforma solo un avviso: un altro repository di giochi lo scegli nella panoramica (`Esc`, poi `f`) |
| `s` | impostazioni (nella panoramica quelle generali per tutte le piattaforme; poi di nuovo la panoramica): `Maiusc+Su`/`Maiusc+Giù` spostano una regione, `Canc` la rimuove, `Ctrl+S` salva, `Esc` annulla |
| `r` o `F5` | analizza di nuovo, rilegge anche la configurazione |
| `c` | mostra i riconoscimenti |
| `Enter` | in una piattaforma della raccolta: tutto ciò che si sa del gioco evidenziato (anche doppio clic nella finestra); `Enter`, `Esc` o `q` chiude |
| `n` | in una piattaforma della raccolta: segna i file selezionati come `non è un gioco` (per esempio un file BIOS) o lo annulla |
| `g` | in una piattaforma della raccolta: il rapporto gamelist della piattaforma |
| `e` | nella vista del gioco: modifica le informazioni del gioco; `Ctrl+S` salva, `Esc` torna indietro |
| `F1` o `?` | mostra o nasconde tutti i tasti (anche `?`, perché alcuni terminali tengono `F1` per il proprio aiuto) |
| `q` o `Esc` | chiude senza eliminare nulla; in una piattaforma di una raccolta entrambi tornano prima alla panoramica; dopo modifiche a mano il programma chiede prima |
| In una domanda | `Sinistra`/`Destra` scelgono un pulsante, `Invio` lo preme, `Esc` risponde `No`; una domanda con righe lunghe (un percorso, la prova di un'esportazione) diventa più larga, fino a 110 colonne e mai più larga del terminale, e lascia una colonna di spazio prima della barra di scorrimento |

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

1. I file vanno insieme se il testo prima della prima parentesi è uguale. Maiuscole e minuscole, spazi, trattini e trattini bassi non contano, quindi `Pac-Man` = `Pac Man` = `Pac_Man` = `PacMan`. Così vale anche `Title 1-2` = `Title 12`. Inoltre valgono come uguali `und` = `and` = `&` = `&&`, `Sullivan's` = ``Sullivan`s`` = `Sullivan´s` = `Sullivans` (gli apostrofi non contano), i numeri romani da `I` a `IX` come parola intera uguali a `1`-`9` (`Final Fantasy VII` = `Final Fantasy 7`; da `X` in poi restano come sono, perché `Mega Man X` e `Mega Man 10` sono due giochi) e `The Title` = `Title The` = `Title, The` = `Title`. Un `The` in mezzo al nome conta invece. Allo stesso modo vale `vs` = `vs.` = `versus`. Un numero davanti al nome, per esempio da una raccolta numerata, non conta: `057 Robocop vs Terminator` = `057 - Robocop vs Terminator` = `Robocop vs Terminator`. Se il nome è fatto solo del numero (`1942`) o il numero è attaccato alla parola (`2Fast`), resta parte del nome; `4 in 1` e `3 in 1` restano giochi diversi. Poiché i nomi coincidono allora solo grazie al confronto, il gioco conta come problematico (`Grafie diverse del nome`), se un file marcato dell'altra grafia ha un contenuto diverso da quelli mantenuti. Inoltre vanno insieme i file che nel `gamelist.xml` hanno lo stesso nome (dal proprio, da un'altra raccolta, da uno scraper o modificato a mano; le parentesi non contano) e la cui ROM decompressa ha la stessa dimensione, purché i loro nomi file non portino numeri diversi (`Angry Birds` e `Angry Bird 2` restano separati; un numero di lista davanti come `085` non conta): `Adventure Island Classic (Europe).zip` e `Hudson's Adventure Island (USA).zip` sono lo stesso gioco con due titoli. Le altre regole decidono poi come sempre, per lo più in base alla regione. Il nome da solo non basta, perché gli scraper danno spesso lo stesso nome a giochi diversi. Fanno eccezione le cartelle arcade (`mame`, `fbneo` …), dove i cloni si chiamano come l'originale, e il nome `ZZZ(notgame)`, con cui Skraper marca i file che non sono giochi.
2. I file con una parola da eliminare (`delete_tags`, nessuna come predefinito, per esempio `Hack` e `Hacks`) vengono sempre marcati, anche se è l'unico file del gioco. `k` mantiene comunque un tale file. L'avviso dice allora `Eliminato per la parola da eliminare (Hack) - come richiesto`; per questi file non c'è un avviso sul contenuto, il loro contenuto deve sparire. Eccezione: se una parentesi nomina più regioni e una di esse è esattamente la parola da eliminare, ma un'altra è una regione del tuo elenco di priorità, la parola da eliminare non vale per quella parentesi. `(Japan, USA)` è anche la versione USA: con la parola da eliminare `Japan` e `USA` nell'elenco resta e viene classificata come versione USA; `(Japan)` da solo continua a essere marcato. Vengono marcati anche i file che uno scraper indica nel `gamelist.xml` come non gioco: Skraper li chiama `ZZZ(notgame):#NONGAME`, per esempio cartucce di test, demo e cartucce trucchi. L'avviso dice allora `Non è un gioco secondo lo scraper (ZZZ(notgame) nel gamelist.xml)`, e `k` mantiene comunque un tale file, perché il contrassegno colpisce anche qualche vero gioco. Non vengono mai marcati qui i file BIOS (un BIOS noto o “BIOS” nel nome del file o dello scraper) e le cartelle arcade. Ciò che il programma stesso tratta come non gioco, cioè BIOS, file di servizio di Batocera, salvataggi e impostazioni, continua ad andare nella copia master.
3. Tra i file rimanenti viene mantenuto quello con la voce migliore in `region_priority`. All'interno di una parentesi conta la voce migliore: con `(USA, Japan)` la migliore delle due. Tra parentesi diverse conta la peggiore: `(USA) (Beta)` vale come `Beta` (regola 6).
4. Tutti i file della stessa versione vengono mantenuti insieme, per esempio `(Disc 1)` e `(Disc 2)` oppure `.cue` e `.bin`. Tutto il resto viene marcato. Eccezione: se solo una parte di questi file ha un numero davanti al nome (`073 Batman (USA).sfc` e `Batman (USA).sfc`), restano quelli con il numero e gli altri vengono marcati (`Preferito il nome con numero`). Seconda eccezione: se due file normali con la stessa estensione e le stesse parentesi hanno lo stesso contenuto, per esempio `Bard's Tale, The (USA).nes` e `Bard's Tale  The (USA).nes`, ne resta uno solo; l'altro viene marcato (`Contenuto identico a …`). Resta quello con un salvataggio, in una raccolta altrimenti quello con preferito, tempo di gioco, conteggio delle partite o informazioni dal `gamelist.xml`, altrimenti quello senza doppi spazi nel nome, altrimenti il primo secondo la regola 8. `(Disc 1)` e `(Disc 2)` oppure `.cue` e `.bin` non contano mai come copie l'uno dell'altro.
5. Una regione che non è in `region_priority` vale come `none`. Questo vale anche per indicazioni come `(Rev 1)`.
6. Le info aggiuntive come `Beta`, `Proto` o `Alpha` si scrivono in `region_priority` dopo `none`. I file che le contengono vengono dopo tutti gli altri, anche dopo i file senza regione, e nell'ordine dell'elenco: con `none, Beta, Proto` una Beta viene prima di un Proto. Vengono mantenuti solo se non c'è un file migliore del gioco. Tra di loro conta di nuovo la regione, poi la versione della regola 7, poi il numero dopo l'info aggiuntiva: `Beta 2` vince su `Beta 1`, e `Beta 1` su `Beta` senza numero. I numeri sono confrontati numericamente (`Beta 10` prima di `Beta 9`). Il file che perde riceve la nota `Beta precedente`.
7. A parità di priorità vince il numero di versione più alto, confrontato numericamente (`v1.10` prima di `v1.9`). Tra parentesi sono riconosciuti `v1.1`, `Ver 1.1`, `Version 1.1`, `Rev 1` e `Rev A`; nel nome del gioco solo la forma `Title v1.1`, anche con `-` o `_` al posto dello spazio. Un file senza versione perde contro uno con versione. La regione conta prima della versione.
8. Dopo di che vince il file con un numero davanti al nome (`073 Batman` prima di `Batman`), poi quello con meno informazioni aggiuntive, poi un file senza ZIP (con `prefer_zip`: un file ZIP), poi l'ordine alfabetico. Il rapporto mostra allora `Parità`.
9. Un file più piccolo di 1/4 del file più grande del gioco viene messo da parte prima delle regole da 3 a 8 e mantenuto: potrebbe essere un file di stato o di salvataggio. Non può quindi né essere eliminato né scalzare la vera ROM, per esempio `1941.state` il file `1941.zip`. La colonna degli avvisi mostra allora `Possibile file di stato o salvataggio` e il gioco conta come problematico. Un tale gioco compare in `Da eliminare` e `Tutti i giochi`, anche se nessuno dei suoi file è marcato. All'eliminazione il programma conferma tutti gli altri file sospetti come legittimi: restano dove sono, continuano a non essere mai eliminati e non compaiono più in `Da eliminare`, anche dopo `F5` o un riavvio. La conferma ne indica il numero. Il programma li ricorda con percorso e dimensione in `rom_cleanup_workbench_settings.json`; se la dimensione cambia, il file torna sospetto. Se nulla è marcato, `F12` propone di confermarli senza eliminare nulla. Gli ZIP contano con la loro dimensione decompressa. Ciò non vale per un piccolo file normale accanto a un grande file normale della sua stessa versione, per esempio un `.cue` accanto al suo `.bin`, né per un file con la stessa estensione del file più grande (un piccolo `.nes` accanto a un grande `.nes` è una ROM su cui decidono le regole da 3 a 8), né per i file marcati per `delete_tags` o per uno ZIP difettoso. Con `x` puoi comunque marcare il file a mano. I salvataggi con un'estensione tipica (`.srm`, `.sav`, `.eep`, `.mpk`, `.fla`, `.sra`, `.rtc`, `.dsv`, `.mcr`, `.state`, `.state1` …, `.state.auto`, `.st0` …, `.ss0` …) non rientrano in questa regola: un emulatore carica un salvataggio solo se si chiama esattamente come la ROM (senza estensione). Un salvataggio resta quindi solo se un file mantenuto ha esattamente questo nome, per esempio `Mario Kart 64 (USA).srm` accanto a `Mario Kart 64 (USA).n64`. Ogni altro viene marcato, anche uno di un'altra regione o di un'altra versione come `Mario Kart 64 (U) [!].mpk`, con l'avviso `Salvataggio senza un file ROM con lo stesso nome`. Le parole da eliminare valgono anche per i salvataggi.
10. Nella copia master ogni file mantenuto perde il numero davanti al nome, con gli spazi, punti, trattini o trattini bassi che seguono: `073 Batman (USA).sfc` diventa `Batman (USA).sfc`, `057 - Robocop.md` diventa `Robocop.md`. Nella raccolta il nome resta com'è. Il numero resta se al gioco appartiene un file `.cue`, `.gdi`, `.m3u`, `.mds`, `.toc` o `.ccd` (nomina i nomi dei file nel suo contenuto) o se il nome senza numero è già occupato. Il contenuto degli ZIP non viene rinominato. Nella riga del titolo di un gioco il nome compare come lo scrive il primo file mantenuto (`Street Fighter II` o `Street Fighter 2`), sempre senza numero; se sposti file con `k` o `x`, il titolo si adegua. Un numero vale come numero di elenco solo quando è certo: con uno zero iniziale (`057`), con un separatore dopo (`057 - `, `283. `) o se lo stesso gioco c'è anche senza numero (`283 Dynamite Bowl` accanto a `Dynamite Bowl (J)`); se un numero di un gioco è certo, tutti i suoi numeri valgono come numeri di elenco. Altrimenti il numero appartiene al titolo e resta, nel nome del file come nella riga del titolo: `1080 Snowboarding`, `720 Degrees`.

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

**Costruire i pacchetti di installazione.** `installer\build_windows.ps1` costruisce con PyInstaller `RomCleanupWorkbench.exe` (solo la finestra) e da esso, con Inno Setup 6, il Setup.exe e un file ZIP, in `installer\Output`; la versione viene dall'ultimo tag Git o da `-Version`. Servono `python -m pip install pyinstaller pillow` e `winget install JRSoftware.InnoSetup`. Per Linux `sh installer/build_linux.sh [versione]` costruisce l'AppImage e il `.tar.gz`, anch'essi in `installer/Output`, con finestra e versione per terminale. È meglio costruirli su Ubuntu 22.04 (per esempio come secondo sistema in WSL: `wsl --install Ubuntu-22.04`), così il pacchetto funziona anche su distribuzioni più vecchie; lì servono `sudo apt install python3-venv python3-tk binutils` e, in un ambiente virtuale, `pip install pyinstaller textual==8.2.8 pillow`, il cui Python è indicato da `PYTHON=…`. Lo script scarica appimagetool da solo la prima volta.

## Licenza ed esclusione di responsabilità

Copyright (C) 2026 M. Kärcher

Rom Cleanup Workbench è software libero: puoi ridistribuirlo e/o modificarlo secondo i termini della GNU General Public License pubblicata dalla Free Software Foundation, nella versione 3 della licenza o (a tua scelta) in qualsiasi versione successiva. Il testo completo si trova in [LICENSE](<../LICENSE>); ha valore legale solo questo testo originale inglese.

**Uso a proprio rischio.** Il programma scrive ed elimina file nella copia master e in Targets; la tua raccolta la legge soltanto, e non c'è alcuna garanzia; chi lo usa si assume tutti i rischi connessi. Consigliamo vivamente di avere un backup della propria raccolta di ROM.

## Riconoscimenti

- Idea: M. Kärcher
- Programmazione: Claude Code

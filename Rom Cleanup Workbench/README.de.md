<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

[English](README.md) · **Deutsch** · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

**Benutzerhandbuch mit Bildschirmfotos:** [PDF](<docs/Rom Cleanup Workbench - Benutzerhandbuch.pdf>) · [Word](<docs/Rom Cleanup Workbench - Benutzerhandbuch.docx>)

**Tutorial zum Einstieg** (elf Lektionen an einer Übungssammlung, die `make_tutorial_collection.py` anlegt): [PDF](<docs/Rom Cleanup Workbench - Tutorial (Deutsch).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Deutsch).docx>)


Findet doppelte ROM-Dateien in einem Verzeichnis anhand des Spielnamens und legt alles, was bleiben soll, in eine saubere Kopie, die Golden Copy. Deine Sammlung wird dabei nur gelesen.
Braucht Python 3.10 oder neuer. Das Fenster braucht keine zusätzlichen Pakete; die Terminal-Version für Linux braucht Textual (siehe [Terminal-Version (Linux)](#terminal-version-linux)).
Das Programm spricht Englisch, Deutsch, Italienisch, Spanisch, Französisch und Japanisch (siehe [Sprache](#sprache)).

**Wichtig:** Das Programm liest deine Sammlung nur; was es schreibt, landet im Game-Repository daneben (Datenbank, Golden Copy). Zusammenführen (`j`), Umbenennen (`F2`) und Vereinheitlichen (`v`) werden nur geplant und erst in der Golden Copy ausgeführt; Das Ergänzen aus anderen Sammlungen merkt sich Informationen und Medien in der Datenbank. Der Export (`b`) liest die Golden Copy. In die Sammlung schreibt das Programm nichts.

## Installation

Ein GitHub-Konto brauchst du nicht. Jeder Befehl steht in einem eigenen Kasten; gib ihn so ein und drücke Enter.

### Windows

**Am einfachsten: das Installationspaket.** Bei einem Release liegt neben dem Quellcode `RomCleanupWorkbench-<Version>-Setup.exe`. Ein Doppelklick installiert das Fenster ohne Python und ohne Administratorrechte nach `%LOCALAPPDATA%\Programs`, mit Eintrag im Startmenü, auf Wunsch einer Verknüpfung auf dem Desktop und einem Eintrag unter „Apps deinstallieren“; das Setup spricht die sechs Sprachen des Programms. Die Einstellungen liegen dann in `%APPDATA%\Rom Cleanup Workbench`; Deinstallieren lässt sie und jedes Game-Repository stehen. Ohne Setup geht es auch mit `RomCleanupWorkbench-<Version>.zip`: entpacken und `RomCleanupWorkbench.exe` starten. Windows warnt beim ersten Start, weil das Programm nicht signiert ist („Der Computer wurde durch Windows geschützt“): Weitere Informationen, dann Trotzdem ausführen. Die Terminal-Version ist nicht dabei; wer sie unter Windows will, installiert wie unten beschrieben.

Alle Befehle gibst du in PowerShell ein.

1. **Prüfen, ob Python installiert ist:**

   ```powershell
   python --version
   ```

   - **Es erscheint `Python 3.10` oder höher:** Python ist da, weiter mit Schritt 2.
   - **Es erscheint eine Fehlermeldung oder eine ältere Version:** Python 3.10 oder neuer von [python.org/downloads](https://www.python.org/downloads/) herunterladen und installieren. Bietet das Installationsprogramm „Add python.exe to PATH“ an, diese Option anhaken. `tkinter` für das Fenster ist dabei. Danach ein neues PowerShell-Fenster öffnen und die Prüfung wiederholen.

2. **Prüfen, ob Git installiert ist:**

   ```powershell
   git --version
   ```

   - **Es erscheint eine Versionsnummer, zum Beispiel `git version 2.47.0`:** Das Programm mit Git herunterladen:

     ```powershell
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **Es erscheint eine Fehlermeldung:** Das Programm als ZIP-Datei herunterladen. Im Browser geht das auf der [GitHub-Seite](https://github.com/arved9926/rom-cleanup-workbench) mit **Code** und dann **Download ZIP**; danach die Datei mit der rechten Maustaste entpacken (**Alle extrahieren...**) und den Ordner `rom-cleanup-workbench-main` in `rom-cleanup-workbench` umbenennen. Oder in PowerShell, Befehl für Befehl:

     ```powershell
     Invoke-WebRequest https://github.com/arved9926/rom-cleanup-workbench/archive/refs/heads/main.zip -OutFile rom-cleanup-workbench.zip
     ```

     ```powershell
     Expand-Archive rom-cleanup-workbench.zip -DestinationPath .
     ```

     ```powershell
     Rename-Item rom-cleanup-workbench-main rom-cleanup-workbench
     ```

3. **In den Programmordner wechseln:**

   ```powershell
   cd "rom-cleanup-workbench\Rom Cleanup Workbench"
   ```

   Für das Fenster sind keine weiteren Pakete nötig. Nur wer unter Windows die Terminal-Version nutzen will, installiert zusätzlich Textual:

   ```powershell
   python -m pip install textual==8.2.8
   ```

### Linux

**Am einfachsten: das Installationspaket.** Bei einem Release liegen neben dem Quellcode zwei Pakete für PCs mit x86_64 (die üblichen PCs und Laptops); sie laufen auf den gängigen Distributionen ab etwa 2022 (Ubuntu, Mint, Debian, Fedora, openSUSE, Arch …) und brauchen weder Python noch Textual. Mit grafischer Anzeige öffnet das Programm das Fenster, über SSH oder auf der Konsole die Terminal-Version. Die Einstellungen liegen in `~/.config/rom-cleanup-workbench`.
- `RomCleanupWorkbench-<Version>-x86_64.AppImage`: eine einzige Datei. Ausführbar machen mit `chmod +x RomCleanupWorkbench-*.AppImage`, dann starten. Fehlt dem System FUSE (Meldung mit „libfuse.so.2“), entweder das Paket `libfuse2` installieren (auf Ubuntu ab 24.04 `libfuse2t64`) oder mit `--appimage-extract-and-run` starten.
- `rom-cleanup-workbench-<Version>-linux-x86_64.tar.gz`: entpacken mit `tar -xzf rom-cleanup-workbench-*.tar.gz`, dann `./rom-cleanup-workbench` im entpackten Ordner starten. `./install.sh` legt einen Eintrag im Menü des Desktops und den Befehl `rom-cleanup-workbench` an, nur für dich und ohne sudo; `./install.sh --remove` nimmt beides wieder weg.

Wer lieber mit dem Quellcode arbeitet, installiert wie folgt.

Alle Befehle gibst du in einem Terminal ein. Die Beispiele gelten für Debian und Ubuntu.

1. **Prüfen, ob Python installiert ist:**

   ```bash
   python3 --version
   ```

   - **Es erscheint `Python 3.10` oder höher:** Python ist da, weiter mit Schritt 2.
   - **Es erscheint eine Fehlermeldung oder eine ältere Version:** Python installieren:

     ```bash
     sudo apt install python3 python3-venv
     ```

   Das Paket `python3-tk` ist nur nötig, wenn du unter Linux mit grafischer Anzeige das Fenster statt der Terminal-Version nutzen willst.

2. **Prüfen, ob Git installiert ist:**

   ```bash
   git --version
   ```

   - **Es erscheint eine Versionsnummer:** Das Programm mit Git herunterladen:

     ```bash
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **Es erscheint eine Fehlermeldung:** Das Programm als ZIP-Datei herunterladen und entpacken, Befehl für Befehl:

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

3. **In den Programmordner wechseln:**

   ```bash
   cd "rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

4. **Textual in einer virtuellen Umgebung installieren:**

   ```bash
   python3 -m venv ~/venvs/rom-cleanup-workbench
   ```

   ```bash
   ~/venvs/rom-cleanup-workbench/bin/pip install textual==8.2.8
   ```

### Docker (zum Beispiel auf einer Synology)

Auf einem NAS mit Docker, bei Synology der Container Manager, läuft die Terminal-Version in einem eigenen Container. Python und Textual brauchst du dann nicht auf dem NAS; der Container bringt beides mit und sieht nur die Ordner, die du ihm gibst. Die Befehle gibst du über SSH ein; Docker braucht dort `sudo`.

1. **Das Programm auf das NAS bringen,** mit `git clone` wie unter Linux oder als ZIP-Datei, unter Windows entpackt und in eine Freigabe kopiert. Danach in den Programmordner wechseln, zum Beispiel:

   ```bash
   cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

2. **Das Image bauen** (einmal, und nach jeder neuen Version des Programms); kürzer geht es mit `sh rebuild-container.sh`, das von überall aus im Programmordner baut, nach `sudo` fragt und das alte Image danach wegräumt:

   ```bash
   sudo docker build -t rom-cleanup-workbench .
   ```

3. **Starten** mit dem Skript `workbench-docker.sh` und dem Ordner, den das Programm öffnen soll (ein Game-Repository oder eine Sammlung). `-m` gibt dem Container weitere Ordner, etwa den Ordner, in dem Sammlungen und Game-Repository nebeneinander liegen. Kürzer: `sh start-container.sh` mit denselben Angaben; ohne Angaben nimmt es sie aus `start-container.conf` daneben (eine Angabe je Zeile, etwa `-m` und darunter der Ordner), das nur auf dem NAS liegt und nicht ins Repository gehört:

   ```bash
   sudo sh workbench-docker.sh -m /volume1/Spiele/Test /volume1/Spiele/Test/Game-Repository
   ```

Das Skript bindet jeden Ordner unter seinem eigenen Pfad ein, denn die Datenbank merkt sich Pfade, die beim nächsten Start wieder passen müssen. Ohne Ordner öffnet das Programm den zuletzt geöffneten; der muss dann mit `-m` dabei sein. Die Einstellungen und `redundanz_config.json` liegen in `~/.rom-cleanup-workbench` des Benutzers, der `sudo` aufruft (ein anderer Ort mit `WORKBENCH_CONFIG=…`), denn das Programm selbst liegt im Image. Das Programm läuft mit der Benutzer-ID dieses Benutzers, Golden Copy und Exporte gehören also ihm und nicht `root`. Ohne Skript gilt dasselbe: `docker run -it` mit `--user`, einem Ordner für `/config` und jedem Ordner unter seinem eigenen Pfad.

Ein Game-Repository, das unter Windows angelegt wurde, gehört nicht in den Container: Es kennt die Sammlung unter einem Windows-Pfad (`O:\…`), und das Programm öffnet es dort nicht. Lege für den Container ein eigenes an, indem du die Sammlung im Container öffnest.

## Aufruf

### Windows

Ein Terminal (zum Beispiel PowerShell) öffnen, in den Ordner `Rom Cleanup Workbench` wechseln und das Programm mit dem Ordner deiner Spiele starten:

```powershell
cd "rom-cleanup-workbench\Rom Cleanup Workbench"
```

```powershell
python rom_cleanup_workbench.py "D:\Games"
```

Ohne Ordner öffnet das Programm den zuletzt gewählten Ordner wieder, einen `roms`-Ordner mit seiner Übersicht, jeden anderen direkt; beim ersten Mal fragt das Fenster danach. Wer die Terminal-Version will, hängt `--tui` an.

### Linux

In den Ordner `Rom Cleanup Workbench` wechseln und das Programm mit der Python-Version der virtuellen Umgebung und dem Ordner deiner Spiele starten:

```bash
cd "rom-cleanup-workbench/Rom Cleanup Workbench"
```

```bash
~/venvs/rom-cleanup-workbench/bin/python rom_cleanup_workbench.py ~/roms
```

Ohne grafische Anzeige, etwa über SSH, startet von selbst die Terminal-Version. Mit grafischer Anzeige öffnet sich das Fenster (dafür braucht es `python3-tk`); mit `--tui` startet trotzdem die Terminal-Version. Mehr dazu unter [Terminal-Version (Linux)](#terminal-version-linux).

### Was dann passiert

Das Programm öffnet das Analysefenster und zeigt dort alles an; im Terminal gibt es nichts aus und fragt dort nichts. Fragen, Meldungen und die Ordnerwahl erscheinen ebenfalls im Fenster, in der Sprache des Programms, nie als Windows-Popups; Enter wählt die vorgewählte Schaltfläche, Esc antwortet Nein. Ohne Verzeichnis fragt das Fenster nach dem Ordner. Dateien werden erst nach der Bestätigung im Fenster gelöscht. **Gelöschte Dateien landen nicht im Papierkorb.**

| Option | Wirkung |
| --- | --- |
| `--review all` | öffnet das Fenster bei diesem Start mit `Zum Löschen` |
| `--priority USA Europe Japan none` | legt die Priorität für diesen Lauf fest |
| `--delete-tag Hack Hacks Proto` | legt die Löschwörter für diesen Lauf fest |
| `--config file.json` | verwendet eine andere Konfiguration |
| `--report-only` | ohne Fenster: nur den Bericht im Terminal ausgeben |
| `--yes` | ohne Fenster: die Golden Copy des Game-Repositorys ohne Nachfrage aktualisieren; die Sammlung wird nur gelesen. Ein Ordner ohne Game-Repository bekommt eine Meldung |
| `--scan-all` | ohne Fenster: alle Plattform-Ordner der Sammlung scannen und in der Datenbank ihres Game-Repositorys speichern (angegeben wird das Game-Repository oder der `roms`-Ordner); löscht nichts |
| `--deep-scan` | mit `--scan-all`: Tiefenscan, jede Datei neu lesen statt nur neue und geänderte (früher `--full`, das weiter geht) |
| `--all` | mit `--report-only`: auch Spiele ohne markierte Dateien zeigen |
| `--tui` | die Terminal-Version statt des Fensters verwenden (automatisch unter Linux ohne grafische Anzeige) |
| `--ascii` | Terminal-Version nur mit ASCII-Zeichen (automatisch auf der Linux-Konsole); schließt `--tui` ein |

Die Optionen der Befehlszeile und ihre Hilfe (`--help`) sind immer auf Englisch.

Die Tests laufen mit `python -m unittest`.

## Die Sammlung: viele Plattformen und die Datenbank

Meist liegen die Spiele nach Plattformen getrennt in einem gemeinsamen Ordner, etwa `roms/nes`, `roms/snes`, `roms/n64`. Wählst du diesen `roms`-Ordner oder sein Game-Repository (siehe unten), zeigt das Programm die **Übersicht** aller Plattformen. Ab dann startet es ohne Ordner immer mit der Übersicht des zuletzt verwendeten Game-Repositorys, auch wenn zuletzt eine Plattform offen war oder du einen Plattform-Ordner direkt gewählt hast; gemerkt wird es beim Wählen und bei jedem Schließen. Als `roms`-Ordner gilt ein Ordner, der schon ein Game-Repository oder eine Datenbank der Version 0.24 hat oder selbst keine ROM-Dateien, aber Unterordner enthält. Beipack-Dateien wie `info.txt`, Bilder oder PDFs zählen dabei nicht als ROM-Dateien. Einen Plattform-Ordner öffnet das Programm nur als Teil seiner Sammlung. Jeden anderen Ordner lehnt es mit einer Meldung ab: Einen einzelnen Ordner ohne Sammlung analysiert es nicht mehr.

**Das Game-Repository.** Das Programm schreibt nichts in deine Sammlung. Alles, was es schreibt, liegt in einem eigenen Ordner neben ihr, dem Game-Repository:

```
Game-Repository/
+--- Originals/     deine Sammlung (der roms-Ordner); wird nur gelesen, darf auch irgendwo anders liegen
+--- Database/      repository.json (wo die Sammlung liegt) und die Datenbank mit Scans, Markierungen und Plan
+--- Golden Copy/   vom Programm gebaut (F12): nur Behaltenes, Standard-Namen, neue gamelist.xml
+--- Targets/       nur auf Wunsch (b): Batocera/roms, Anbernic Linux/Roms, Anbernic Android/ROMs
```

**Der Plan.** Was du festlegst, steht als Plan in der Datenbank und wirkt erst in der Golden Copy: Markierungen (`x`, `k`), Zusammenführen (`j`, `v`), Namen (`F2`), Systeme (`t`), bearbeitete (`e`) und ergänzte Spielinformationen. Jeder Teil lässt sich zurücknehmen: `x`/`k` erneut, `j` auf dem eingegliederten Ordner, `F2` mit leerem Feld, `t` mit leerem Feld, `Sammlungen...` → `Entfernen` mit *Zurücknehmen*. `F12` baut daraus die Golden Copy, `b` aus ihr die Exporte.

Wählst du einen `roms`-Ordner, der noch kein Game-Repository hat, fragt das Programm, ob es eines anlegen soll, und schlägt einen Ordner neben der Sammlung vor: `Game-Repository` (oder `Game-Repository <Name>`, wenn es den schon gibt). Heißt der `roms`-Ordner `Originals`, ist es der Ordner um ihn herum. `Anlegen` übernimmt den Vorschlag, `Anderswo...` wählt einen anderen Ordner, `Abbrechen` legt nichts an. Danach fragt es nach einem Namen für das Game-Repository; vorgeschlagen ist der Name des `roms`-Ordners (oder des Ordners um ihn, wenn er `roms` oder `Originals` heißt). Der Name steht in `repository.json`, in der Kopfzeile und im Menü zum Wechseln. In der Sammlung selbst darf das Game-Repository nicht liegen. Liegt die Sammlung im Game-Repository, steht ihr Pfad relativ in `repository.json`, sonst vollständig; so kann sie auch auf einem anderen Laufwerk liegen. Die Kopfzeile der Übersicht nennt beide Ordner: `Game-Repository: …   Sammlung: …`.

**Ein Game-Repository bleibt auf seinem Betriebssystem.** `repository.json` vermerkt, ob es unter Windows oder unter Linux angelegt wurde; bei älteren ergibt es sich aus dem Pfad der Sammlung (`O:\…` oder `\\NAS\…` heißt Windows, `/volume1/…` heißt Linux). Die Pfade darin passen nur auf dem eigenen System, und das Programm übersetzt sie nicht. Öffnest du ein Game-Repository des anderen Systems, weist das Programm es mit einer Meldung ab, im Fenster, in der Terminal-Version und auf der Kommandozeile. Es legt an seiner Stelle auch kein neues an, und `repository.json` bleibt unverändert. Liegt die Sammlung im Game-Repository und steht ihr Pfad deshalb relativ darin, geht es auf beiden Systemen. Willst du unter Linux testen, kopiere die Sammlung und lege dort ein eigenes Game-Repository an.

**Mehrere Game-Repositorys.** Jedes geöffnete Game-Repository merkt sich das Programm. Sind mindestens zwei bekannt, zeigt `f` (oder `Ordner...`) in der Übersicht zuerst ein kleines Menü mit ihren Namen; ein Klick öffnet das gewählte, `Anderes...` wählt einen Ordner wie bisher. Ein Game-Repository, das es nicht mehr gibt, fehlt im Menü. In einer Plattform führt `Esc` zuerst zur Übersicht; dort wird gewechselt.

**Umstieg von 0.24.** Bis Version 0.24 lag die Datenbank im versteckten Ordner `.rom_cleanup_workbench` des `roms`-Ordners. Beim Anlegen des Game-Repositorys wird sie vollständig nach `Database` kopiert, mit allen Scans, Änderungen von Hand und eigenen Einstellungen; ein neuer Scan ist nicht nötig. Die alte bleibt liegen und wird nicht mehr benutzt; eine Meldung sagt, dass du sie löschen darfst.

**Die Datenbank.** Die SQLite-Datenbank im Ordner `Database` speichert die Ergebnisse jedes Scans: Dateien, Größen, Änderungszeiten, der Inhalt der ZIPs mit Prüfsummen. Die Entscheidungen rechnet das Programm daraus beim Öffnen in einem Augenblick neu. Geänderte Einstellungen wirken deshalb sofort, ohne neuen Scan. Außerdem stehen dort die Änderungen von Hand (`k`/`x`), die eigenen Einstellungen einzelner Plattformen und der Plan. Maßgeblich ist der Ordner: Gibt es einen Plattform-Ordner nicht mehr, löscht die Übersicht beim Öffnen alles, was die Datenbank über ihn wusste, auch eigene Einstellungen und `keine Spiele`. Ein neuer Ordner mit demselben Namen beginnt dann von vorn. Ein im Explorer umbenannter Ordner beginnt ebenfalls von vorn; den Namen in der Golden Copy legt `F2` fest, ohne den Ordner umzubenennen. Ist der `roms`-Ordner selbst nicht erreichbar, etwa ein Netzlaufwerk ohne Verbindung, wird nichts gelöscht.

**Die Übersicht** zeigt je Plattform: Dateien und Spiele; unter `Löschen` die zusätzlichen ROMs, die zum Löschen markiert sind (`zus. ROMs`), und die Spiele, von denen keine Datei übrig bliebe (`ganzes Spiel`); unter `Metadaten`, wie vollständig die Spielinformationen sind (`vollständig`) und die Einträge der `gamelist.xml`, die nicht übernommen wurden (`verwaist`); dann den letzten Scan und den Stand (`nicht gescannt`, `aktuell` oder `geändert`, wenn seitdem Dateien hinzukamen, wegfielen oder sich geändert haben), darunter die Summe. Ein Strich trennt die Summe von den Plattformen; der Stand `geändert` steht in Gelb (im Fenster die ganze Zeile). Ein Klick auf die Überschrift `Plattform`, `Dateien`, `Spiele`, `zus. ROMs`, `ganzes Spiel`, `vollständig` oder `verwaist` sortiert danach, ein zweiter Klick andersherum; ein Pfeil zeigt die Richtung, die Summe bleibt unten, Plattformen ohne Zahlen kommen zuletzt, und die Wahl bleibt gespeichert. Die Plattformen stehen nach Hersteller gruppiert: Eine grüne Kopfzeile nennt den Hersteller, etwa Nintendo, Sega oder Sony, mit den Summen seiner Plattformen, darunter stehen eingerückt seine Plattformen. Die Hersteller folgen dem Alphabet; Arcade-Emulatoren für viele Hersteller (MAME, FinalBurn), Fantasy-Konsolen, PC sowie Engines und Portierungen bilden eigene Gruppen, Ordner ohne bekannten Hersteller stehen zuletzt unter `Sonstige`. Sortiert nach Plattform, stehen die Plattformen eines Herstellers nach dem Erscheinungsjahr ihrer Konsole, die älteste zuerst (`nes`, `gb`, `snes`, `n64`); ein zweiter Klick dreht das um, Engines und Ports ohne Jahr folgen nach Namen. Sortiert nach einer Zahlenspalte, gilt die Zahl innerhalb jedes Herstellers. Im Fenster lässt sich ein Hersteller mit dem Pfeil vor seinem Namen zuklappen.

**Jede Plattform als Gruppe.** Jede Plattform steht als Kopfzeile mit dem Namen, den sie in der Golden Copy bekommt, und ihren Zahlen; darunter stehen eingerückt ihre Ordner, zuerst der eigene mit dem Namen seiner Sammlung, dann die, die in sie eingehen, etwa `tg16cd`, darunter `BUDZ71: tg16cd  → tg16cd`, oder `pcenginecd`, darunter `BUDZ71: pcenginecd  → pcenginecd` und `35XXPro: PCECD  → pcenginecd`. Ein eigener Ordner steht mit dem Namen des `roms`-Ordners, einer aus einer eingebundenen Sammlung mit deren Kurznamen. Die Zeile des eigenen Ordners zeigt wie die eingegangenen Ordner ihre eigenen Dateien, ihren letzten Scan und ihren Stand; Spiele, Löschungen und Metadaten entscheiden die Regeln über alle Ordner der Plattform hinweg, sie stehen in der Kopfzeile, ebenso die Summe der Dateien. Tasten wie `Enter`, `j`, `n` oder `t` wirken auf ihr wie auf der Kopfzeile.

| Knopf | Taste | Wirkung |
| --- | --- | --- |
| `Öffnen` | `Enter` | die markierte Plattform in der gewohnten Liste öffnen (auch Doppelklick) |
| `Scannen` | `r` oder `F5` | die markierte Plattform scannen (mit den Ordnern, die in sie eingehen); die Übersicht bleibt offen, `Enter` öffnet die Plattform |
| `Alle scannen` | `a` | alle Plattformen nacheinander scannen; jede wird sofort gespeichert und ihre Zahlen erscheinen gleich in der Übersicht; `Abbrechen` behält die fertigen; löscht nichts |
| `Tiefenscan` | `d` | Schalter (roter Punkt) für Scannen und Alle scannen: jede Datei neu lesen statt nur neue und geänderte |
| `Golden Copy...` | `F12` | die Golden Copy aller gescannten Plattformen erzeugen oder aktualisieren, nach einer einzigen Frage (siehe unten) |
| `Zusammenführen...` | `j` | planen, dass die markierte Plattform in der Golden Copy in einer anderen aufgeht: `j` auf der Quelle, dann `j` auf dem Ziel; `Esc` bricht ab; `j` auf einer eingegliederten Plattform nimmt es zurück (siehe unten) |
| `Umbenennen...` | `F2` | den Namen planen, den ein Ordner ohne erkanntes System in der Golden Copy bekommt (siehe unten) |
| | `t` | festlegen, welches System die markierte Plattform enthält (siehe unten) |
| | `v` | Ordner eines Systems, die `j` getrennt hält, wieder in einem aufgehen lassen, nach einer Frage (siehe unten) |
| `Exportieren...` | `b` | die Golden Copy für ein Zielsystem nach `Targets` im Game-Repository kopieren (siehe unten); ausgegraut, solange es noch keine Golden Copy gibt |
| `Golden Copy ansehen` | `g` | die Golden Copy ansehen, in Gelb: eine Zeile je Ordner (siehe unten); `Enter` zeigt die Spiele eines Ordners in sortierbaren Spalten und darin jedes Spiel, `o` öffnet ihn im Explorer; dort auch die Zielprofile (`p`, `+`, `e`, `Entf`, `b`) |
| `Sammlungen...` | | einen anderen `roms`-Ordner mit seinen Spielen in die eigene Sammlung einbinden oder wieder herausnehmen, nur in der Datenbank (siehe unten) |
| `Leere ausblenden` | `h` | Schalter (roter Punkt): Ordner ohne Spieldatei ausblenden, etwa `bios` oder einen Ordner nur mit `info.txt`; Beipack-Dateien zählen nicht als Spieldatei; die Wahl bleibt gespeichert |
| `Ordner...` | `f` | ein anderes Game-Repository oder einen anderen `roms`-Ordner wählen; sind mindestens zwei Game-Repositorys bekannt, zuerst ein Menü mit ihren Namen |
| | `n` | den markierten Ordner als `keine Spiele` kennzeichnen, beim zweiten Mal als `weggelassen`, beim dritten wieder normal (siehe unten) |
| | `q` oder `Esc` | das Programm schließen |

Die Tasten gelten im Fenster und in der Terminal-Version gleich. Die Zeile über der Tabelle nennt die wichtigsten, `F1` oder `?` zeigt alle.

**Scannen.** Ein Scan ist normalerweise schnell: Er liest nur neue und geänderte Dateien (erkannt an Name, Größe und Änderungszeit) und übernimmt alles andere aus der Datenbank. Mit `Tiefenscan` wird jede Datei neu gelesen. `F5` in der Liste scannt die geöffnete Plattform schnell. `Golden Copy...` trägt gelöschte und umbenannte Dateien sofort ein, ein neuer Scan ist danach nicht nötig.

**Zurück zur Übersicht** führt in der Liste `Esc`, `q` oder der Knopf `Übersicht`, in der Terminal-Version auch `o`. `Esc` oder `q` in der Übersicht beendet das Programm; wer ganz hinaus will, drückt also zweimal. Das gilt auch, wenn du einen Plattform-Ordner direkt wählst: Er gehört zu seiner Sammlung, und `Esc` führt zu ihrer Übersicht.

**Die gamelist.xml.** Liegt in einem Plattform-Ordner eine `gamelist.xml` (EmulationStation, RetroPie, Batocera, ES-DE, ARRM), liest der Scan sie ein und übernimmt, was sich prüfen lässt, in die Datenbank: Name, Beschreibung, Bewertung, Datum, Entwickler, Herausgeber, Genre, Spieler, Region, Favorit, Spielzeit und die Verweise auf Medien wie Bilder und Videos, getrennt nach Kategorie (`wheel` und `logo` bleiben verschieden, auch wenn sie auf dieselbe Datei zeigen). Alle übrigen Felder werden unverändert mitgeführt. Die Zahl in `<genreid>` (etwa `1538`) stammt aus der Genre-Liste von Recalbox: Hauptgenre × 256 plus Untergenre, also `1538` = `0x0602` = Sport, Untergenre 2 „Sportsimulation“; Werkzeuge wie ARRM schreiben sie beim Scrapen mit. Die Spielansicht zeigt die Zahl mit ihrem Namen, zum Beispiel „1538 – Sportsimulation (Sport)“. Mit den Genre-Nummern von ScreenScraper hat sie nichts zu tun. Hat eine Plattform Genre-Nummern, zeigt die Liste eine Spalte `Genre`. Ein Klick auf ihre Überschrift sortiert die Spiele nach Genre (in der Reihenfolge der Recalbox-Liste, Spiele ohne Genre zuletzt, innerhalb eines Genres nach Name), ein zweiter Klick oder ein Klick auf `Datei` wieder nach Name; die Wahl bleibt gespeichert. Im Bearbeiten-Formular wählt `Genre (Recalbox-Liste)` die Nummer aus allen Recalbox-Genres; das Textfeld `Genre` bleibt daneben frei. Eine von Hand gewählte Nummer bleibt bei einem neuen Import erhalten. Nicht übernommen und als Problem gezählt werden Einträge, deren ROM nicht im Plattform-Ordner liegt, und Verweise auf Dateien, die es nicht gibt. Pfade eines anderen Rechners wie `/home/pi/RetroPie/roms/nes/…` werden auf den Plattform-Ordner umgeschrieben und als Hinweis gezählt. Gelesen wird die Datei nur, wenn sie sich geändert hat; eine geänderte `gamelist.xml` setzt den Stand auf `geändert`. Die Datei selbst wird nicht verändert. Die Datenbank ist der Speicher, nicht die `gamelist.xml`: Wird sie gelöscht, bleiben die Informationen; verschwindet dagegen ein ROM oder ein Medium aus dem Ordner, verschwindet es auch aus der Datenbank, und mit einem gelöschten ROM gehen seine Informationen. Die Übersicht zeigt unter `Metadaten` in `vollständig`, wie vollständig die Informationen der Spiele sind, und in `verwaist`, was nicht übernommen wurde. Für `vollständig` bekommt jedes Spiel Punkte: Beschreibung und Bild je 3, Bewertung, Datum, Entwickler, Herausgeber, Genre, Spieler, Video und Boxart je 1, zusammen 14. Als Bild zählen `image`, `screenshot`, `snap`, `mix` und Titelbilder, als Boxart `boxart`, `box`, `cover`, `3dbox` und `thumbnail`. Es zählt die Datei des Spiels mit den meisten Punkten; die Plattform zeigt ihre Punkte im Verhältnis zu allen möglichen, abgerundet, also 100 % nur, wenn jedes Spiel alles hat. Ein Spiel nur mit Name und Bild kommt auf 3 von 14 Punkten, 21 %; hinter dem Plattformnamen steht grau, wie viele Einträge übernommen wurden. Ist die Datei kaputt, wird nichts übernommen und das Bisherige bleibt.

**gamelist.xml und Medien außerhalb des Plattform-Ordners.** Hat der Plattform-Ordner keine eigene `gamelist.xml`, sucht der Workbench dort, wo die Frontends sie ablegen, in dieser Reihenfolge: `~/ES-DE/gamelists/<Plattform>/` (ES-DE), `~/.emulationstation/gamelists/<Plattform>/` (EmulationStation, RetroPie) und unter Linux `/etc/emulationstation/gamelists/<Plattform>/`. Der Name des Plattform-Ordners gilt dabei als Systemname. Pfade wie `%ROMPATH%/nes/…` werden auf den Plattform-Ordner bezogen. Die graue Zeile und der Bericht nennen den Ort. Medien sucht der Workbench zusätzlich in `~/ES-DE/downloaded_media/<Plattform>/` (oder dem in den ES-DE-Einstellungen gewählten Medienordner) sowie in `~/.emulationstation/downloaded_media/` und `downloaded_images/`. Solche Medien außerhalb der Sammlung werden angezeigt und in die Golden Copy kopiert, aber nie verändert.

**Medien in den Unterordnern.** Bei jedem Scan sucht der Workbench außerdem in allen Unterordnern einer Plattform nach Bildern, Videos und Handbüchern, die die `gamelist.xml` nicht schon nennt. Zugeordnet wird nur, was der Name eindeutig sagt: ein Ordner je Kategorie mit dem Namen des ROMs (`wheel/10yard.png`, `marquees/10yard.png`) oder ROM-Name, Trennzeichen (`-`, `.` oder `_`) und Kategorie in einem beliebigen Ordner (`downloaded_images/10yard-wheel.png`, `game.image.jpg`). Auch die Ordner der Zielsysteme gelten als Ordner je Kategorie: `Imgs` (das eigene Linux von Anbernic, Onion) als Bild, `preview` (muOS) als Screenshot; so bringt auch ein Ordner ohne `gamelist.xml`, etwa ein Export nach Anbernic Linux, beim Einbinden seine Bilder mit. Passen mehrere ROMs, gewinnt der längste Name (`sf2ce-image.png` gehört zu `sf2ce.zip`, nicht zu `sf2.zip`); eine Zuordnung nach Ähnlichkeit gibt es nicht. Was nicht eindeutig ist, bleibt ohne ROM. Jedes Spiel-ROM ohne Eintrag in der `gamelist.xml` bekommt einen leeren Eintrag mit dem Namen vor der ersten Klammer; BIOS-Dateien (`BIOS` in einer Klammer oder bekannte Namen wie `neogeo`, `pgm`, `skns`), Hilfsdateien der Frontends (`Scan_for_new_games.alg` von Batocera und Knulli, `Scan_for_new_games.easyrpg` von ArkOS), die Startskripte von RetroPie (`+Start Amiberry.sh`, `+Start DOSBox.sh`: sie starten den Emulator ohne Spiel; anders als die übrigen kommen sie auch selbst nicht in die Golden Copy), leere Dateien (0 Byte, etwa `menu.ldb` von ArkOS) sowie Spielstände und Einstellungen der Emulatoren (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` und ähnliche; auch solche, die früher als Spiel galten, beim nächsten Scan) gelten als kein Spiel und bekommen keine Medien. Sie kommen nicht in die `gamelist.xml` der Golden Copy, die Datei selbst aber schon, weil das Frontend sie dort erwartet. Ein Ordner, der außer solchen Hilfs- und leeren Dateien und Dateien eines Emulators kein Spiel enthält (`easyrpg` nur mit `Scan_for_new_games.easyrpg`, einem leeren `menu.ldb` und einer Logdatei; `astrocde` nur mit `mame/cfg/astrocde.cfg`), gilt nicht als Spieleordner: Er kommt nicht in die Golden Copy, und was ein früheres `F12` von ihm kopiert hat, entfernt das nächste. Hinter dem Plattformnamen steht grau, wie viele Medien zugeordnet sind und wie viele ohne ROM blieben; Gefundene Medien zählen für `vollständig` ebenso wie die aus der `gamelist.xml`.

**Medien über den Namensvergleich.** Passt kein Dateiname genau, ordnet der Workbench ein Medium über denselben Namensvergleich zu wie die ROMs (Regel 1): `images/PacMan (USA) (Namco)-image.png` gehört zu `Pac-Man (USA).nes`, `Bard's Tale, The (USA)-image.png` zu `Bard's Tale  The (USA).nes`. Gibt es eine Datei des Spiels mit genau denselben Klammern, gehört das Medium ihr, sonst allen Dateien des Spiels. Eine Endung wie `-video` bestimmt die Kategorie auch in einem Kategorie-Ordner. Solche Medien gelten beim Bereinigen nie als unbenutzt, und der Bericht `g` führt sie unter `Über den Namensvergleich zugeordnete Medien` zum Prüfen auf.

**Die Golden Copy erzeugen.** `Golden Copy...` in der Übersicht oder `F12` (in der Übersicht wie in einer Plattform) löscht nichts in deiner Sammlung. Stattdessen legt es alles, was die Regeln behalten, in den Ordner `Golden Copy` des Game-Repositorys, als echte Kopie:

- Markierte Dateien werden nicht kopiert; bei behaltenen fällt die Nummer vor dem Namen weg (`057 Robocop (USA).nes` kommt als `Robocop (USA).nes` an, Regel 10). Hat das Spiel keinen Eintrag in einer `gamelist.xml` und keinen von einem Spender, heißt es nach der neuen Datei: „Robocop“ statt „057 Robocop“. Ein Name, den du mit `e` geändert hast, bleibt.
- Dateien, die nur eine Nummer als Namen haben (`000501.chd`, wie in manchen Paketen für Handhelds), bekommen in der Golden Copy den Namen ihres Spiels aus der `gamelist.xml`, so wie er dort steht, mit Region, wenn sie dabei ist: `Speed Racer.chd`, `Spider-Man 2 - Enter - Electro (USA).chd`. Aus `:` wird ` -`, die übrigen Zeichen, die Windows nicht erlaubt (`? * " < > | /`), fallen weg. Dateien derselben Nummer (`000501.cue` und `000501.bin`, ein Spielstand `000501.srm`) bekommen gemeinsam den neuen Namen, und eine `.cue`- oder `.m3u`-Datei nennt darin die neuen Dateinamen. Hat eine solche Datei keinen Namen in der `gamelist.xml`, bleibt sie, wie sie ist; in Arcade-Ordnern (`mame`, `fbneo` …) bleibt die Nummer immer, denn dort ist `1942.zip` der Name des Spiels für den Emulator. Bekämen zwei Dateien denselben Namen, bekommt die zweite ihre Herkunft dazu, wie unten beschrieben.
- Spielstände und Einstellungen der Emulatoren (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` und ähnliche) kommen mit in die Golden Copy, sind aber keine Spiele: Sie stehen nicht in der `gamelist.xml` und nicht in der Spieletabelle, die Seite eines Ordners zählt sie unter „Weitere Dateien“. Kommt derselbe Spielstand oder dieselbe Einstellung (gleicher Name, gleicher Unterordner) aus mehreren Ordnern der Sammlung, nimmt die Golden Copy den neuesten statt einer zweiten Kopie mit `[Ordner]` daneben; der Emulator liest ohnehin nur einen.
- Jede Plattform bekommt den Standard-Namen ihres Systems wie bei Knulli und Batocera (`genesis` wird `megadrive`). Ordner desselben Systems landen in einem; dieselbe Datei kommt nur einmal hinein, gleicher Name mit anderem Inhalt bekommt den Quellordner angehängt (`Sonic (USA) [md].gen`). Ordner ohne bekanntes System behalten ihren Namen, Ordner mit `keine Spiele` (etwa `bios`) werden ganz kopiert.
- Jede Plattform bekommt eine neue `gamelist.xml` aus der Datenbank, mit deinen Änderungen (`e`), und je Spiel und Kategorie ein Medium. Alle Medien einer Plattform liegen in einem einzigen Ordner `Media`, gleich wo sie in der Sammlung lagen (`images`, `downloaded_images`, `wheel`, `videos`, ES-DE …); haben zwei denselben Namen, bekommt der zweite ` [2]`. Hat die behaltene Datei eines Spiels in einer Kategorie kein Medium, übernimmt sie das einer markierten Datei desselben Spiels.

Vorher plant das Programm im Hintergrund und fragt einmal: wohin, wie viele Dateien zu schreiben sind, wie viele schon aktuell sind, wie viele eigene nicht mehr gebraucht werden, Platzbedarf und freien Platz, und welche Plattformen ausgelassen werden. Reicht der Platz nicht, wird nichts geschrieben. Plattformen, die nie gescannt wurden oder sich seit dem letzten Scan geändert haben, scannt das Programm dabei zuerst (schnell, nur das Geänderte, wie `Alle scannen`); die Zeile unten zeigt dann `Scanne …`. Das gilt auch für `--yes` und für das Aktualisieren vor einem Export.

**Aktualisieren.** Die Datenbank führt ein Verzeichnis aller Dateien, die das Programm in die Golden Copy geschrieben hat. Ein weiterer Lauf kopiert nur, was neu ist oder sich geändert hat; eine neue Markierung entfernt genau diese Datei aus der Golden Copy (und ihren Eintrag aus der `gamelist.xml`). Gelöscht wird dort nur, was im Verzeichnis steht: Dateien, die du selbst in die Golden Copy gelegt hast, bleiben unberührt, auch wenn das Programm dieselbe Stelle gern beschreiben würde; die Frage nennt sie. Die Übersicht zeigt in der Spalte `Golden Copy` je gescannter Plattform `fehlt`, `aktuell` oder `veraltet` (veraltet heißt: seit dem letzten Aufbau haben sich Dateien, Markierungen, Einstellungen oder Spielinformationen geändert).

**Die Golden Copy ansehen.** `g` in der Übersicht zeigt an Stelle der Übersicht die ganze Golden Copy, in Gelb: eine Zeile je Ordner der Golden Copy mit den Ordnern der Sammlung, aus denen er kommt (`Aus`, etwa `famicom, nes` oder `35XXPro: A2600, atari2600`, geschrieben wie in der Übersicht), der Zahl der Spiele, der Größe, den Medien in `Media`, wie vollständig die Spielinformationen sind (`vollständig`, siehe unten), ob er eine `gamelist.xml` hat, und dem Stand (`aktuell`, `veraltet`, `ergänzt`, siehe unten); unten die Summe. Die Ordner stehen wie in der Übersicht unter ihrem Hersteller (eine Überschrift mit den Summen der Gruppe), darin nach dem Erscheinungsjahr der Konsole, die älteste zuerst. Kopf- und Statuszeile sind auf dieser Seite gelb statt grün; die Statuszeile nennt die Zahl der Ordner und Spiele der Golden Copy. `vollständig` rechnet wie die Übersicht der Sammlung (Beschreibung und Bild je 3 Punkte, Bewertung, Datum, Entwickler, Herausgeber, Genre, Spieler, Video und Boxart je 1, zusammen 14), aber aus dem, was wirklich in der `gamelist.xml` der Golden Copy steht, also mit Ergänzungen und Scraper-Daten; die Hersteller-Zeilen und die Summe zeigen den Anteil ihrer Spiele zusammen. Als Spiel zählt, was die `gamelist.xml` des Ordners nennt, je Spiel eine Datei; so passt die Summe zu den Spielen, die die Sammlung behält. Spuren eines Spiels, Daten und Einstellungen der Emulatoren, Spielstände und BIOS-Dateien kopiert die Golden Copy mit, sie zählen aber nicht als Spiele (siehe unten); Ordner ohne `gamelist.xml` wie `themes`, `ports` oder `bezels` haben keine Spiele. `Enter` (oder ein Doppelklick) zeigt die Spiele des markierten Ordners: oben in einer gelben Zeile Spiele, weitere Dateien (Spuren, Daten, Spielstände, Einstellungen, BIOS), Größe, Medien, Einträge der `gamelist.xml` und Stand, darunter eine Tabelle mit den Spalten `Name` (der Name aus der `gamelist.xml` der Golden Copy, sonst die Datei mit ihrem Unterordner), `Medien` (wie viele), `Beschr.` (✓, wenn es eine Beschreibung gibt), `Größe`, `Bewertung` (Sterne), `Spieler` und `Jahr`. Ein Klick auf eine Spaltenüberschrift sortiert danach (Name und Jahr aufsteigend, die anderen das Meiste oder Beste zuerst; Spiele ohne Wert stehen immer am Ende), ein zweiter Klick andersherum. Hat eine Plattform mehrere Ordner in der Golden Copy, stehen ihre Spiele unter dem Ordner. `Enter` oder ein Doppelklick auf ein Spiel öffnet es wie die Spielansicht einer Plattform: die Datei in der Golden Copy, woher sie kommt (`snes/057 Game (USA).sfc`, auch bei umbenannten Dateien oder solchen aus einem anderen Ordner), ihre Größe, alles, was die `gamelist.xml` der Golden Copy über das Spiel sagt, und seine Medien; `Enter`, `g` oder `Esc` führen zurück zu den Spielen. `x` sperrt ein Spiel für alle Exporte, `k` gibt es frei (siehe *Spiele sperren*). `e` öffnet in der Spieleliste und in der Spielansicht das Formular für die Spielinformationen des markierten Spiels, dasselbe wie `e` in der Spielansicht einer Plattform. Gespeichert wird in der Datenbank, für die Datei in dem Ordner der Sammlung, aus dem das Spiel kommt; die Sammlung selbst bleibt unverändert, und von Hand Geändertes bleibt auch bei späteren Importen. Die Seite zeigt die Änderung sofort, mit `✎` an den geänderten Feldern; in die `gamelist.xml` der Golden Copy kommt sie beim nächsten `F12`. Auf der Seite mit den Ordnern der Golden Copy bearbeitet `e` wie bisher das gewählte Profil. `o` öffnet den markierten Ordner im Explorer (unter Linux im Dateimanager); `g`, `q` oder `Esc` führen eine Ebene zurück, bis zur Übersicht. Der Knopf `Zur Sammlung` unten auf der Seite führt direkt zurück zur Übersicht der Sammlung, so wie `Golden Copy ansehen` in der Übersicht zu dieser Seite. Ist die Golden Copy noch leer, sagt die Statuszeile das. In der Terminal-Version gilt dasselbe.

**Scraper in der Golden Copy.** Deine Sammlung bleibt unberührt; Bilder, Videos und Beschreibungen lädst du mit einem Scraper wie ARRM oder Skraper deshalb in die Golden Copy. Der Workbench übernimmt das, statt es beim nächsten Bau zu überschreiben: Hat sich die `gamelist.xml` eines Ordners der Golden Copy seit dem Bau geändert, steht der Ordner auf ihrer Seite als `ergänzt`. `F12` liest diese `gamelist.xml` dann zuerst und trägt in die Datenbank ein, was neu ist, wie das Ergänzen: nur leere Felder, nie von Hand Geändertes (`e`), keine Favoriten, Spielzeiten oder Spielzähler, Medien nur einer Kategorie, die das Spiel noch nicht hat. Diese Medien legt er außerdem in den Ordner `Scraped` des Game-Repositorys, so dass auch eine ganz neu gebaute Golden Copy sie hat. Danach schreibt `F12` die `gamelist.xml` neu, mit deiner Sammlung und dem Ergänzten; die Exporte bekommen es mit. Die Frage von `F12` nennt, was übernommen wurde. In der Spielansicht tragen solche Felder ein ⇐.

**Zielprofile.** Auf der Seite der Golden Copy (`g`) legst du Profile für ein Gerät an, etwa *Konsolen vor 2000 für den Handheld* oder *Nur Rennspiele, höchstens 32 GB*. Ein Profil nennt, was hinein soll; ausschließen kann es nichts. Es hat einen Namen (sein Ordner unter `Targets`), ein Gerät und diese Angaben, jede leer für *alle*:

- **Plattformen:** angehakte Ordner der Golden Copy.
- **Jahr der Konsole von – bis:** das Erscheinungsjahr der Konsole, nicht des Spiels; es nimmt also ganze Plattformen (die NES erschien 1983).
- **Genres:** nach der Liste von Recalbox; ein Hauptgenre nimmt seine Untergenres mit. Zählt die Kennung des Genres in der `gamelist.xml`, sonst der Text des Genres (auch in anderen Sprachen und mit Synonymen wie *Shoot'em up* für *Shooter*). Spiele ohne Genre bleiben draußen, sobald ein Genre angehakt ist.
- **Nur Spiele mit:** Beschreibung, Bild, Film, Handbuch, Bewertung, Spieler; angehakt, muss ein Spiel jedes davon in der `gamelist.xml` der Golden Copy haben. Ist nichts angehakt, gibt es keine Bedingung: Jedes Spiel kommt in Frage, auch eines ohne Beschreibung oder Bild. Als Bild zählen dieselben Kategorien wie bei `vollständig` (`image`, `screenshot`, `snap`, `mix`, Titelbilder), als Bewertung nur eine über 0.
- **Mindestens Sterne:** von 0,5 bis 5 (auch `3,5`); ein Spiel braucht mindestens so viele Sterne, wie die Spielansicht sie zeigt (die Bewertung 0 bis 1 der `gamelist.xml` mal 5). Spiele ohne Bewertung bleiben draußen, sobald hier etwas steht.
- **Höchstgröße in GB:** reihum über die Plattformen aufgefüllt: Jede Plattform gibt abwechselnd ihr nächstbestes Spiel (nach Bewertung, dann Name), bis keine mehr eins hat; Spiele ohne Bewertung (oder mit 0) kommen zuletzt. Passt ein Spiel nicht mehr, bleibt es draußen, und seine Plattform ist mit dem nächsten dran. So nimmt eine Plattform mit vielen Bestnoten nicht das ganze Limit. Gezählt wird nur, was das Zielsystem bekommt: bei Knulli / Batocera alle Medien, bei Anbernic Linux ein Bild je Spiel, bei Android je Ordner von ES-DE eines.

**Wohin ein Profil exportiert.** Im Formular stehen zwei Ordner. `Ordner für die Spiele` nimmt die Plattform-Ordner auf, etwa `E:\ROMs` auf einer eingesteckten SD-Karte; `Wählen...` hinter dem Feld öffnet die eigene Ordnerwahl des Programms, im Fenster wie im Terminal, beim eingetippten Ordner oder dem nächsten, den es davon schon gibt; eintippen geht weiter. `ES-DE-Ordner` gilt nur für Anbernic Android und nimmt `gamelists` und `downloaded_media` auf, etwa den Ordner `ES-DE` auf der Karte, wenn ES-DE seine Daten dort hat. Leer bleibt alles wie bisher: `Targets/<Gerät>/<Profil>/<ROMs>` und `.../ES-DE` im Game-Repository. Das Programm sucht keine Karte von sich aus. Es wird immer kopiert, und die Sammlung wird nur gelesen.

- In jedem dieser Ordner merkt sich der Export in `.rcw-export.json`, was er geschrieben hat. Nur das räumt ein späterer Export wieder weg, wenn das Profil es nicht mehr nimmt oder ein Spiel gesperrt ist; fremde Dateien auf der Karte bleiben.
- **Fremde Spiele:** Liegen in den Plattform-Ordnern, in die das Profil schreibt, schon Spiele, die kein Export dieses Profils dorthin gelegt hat, nennt der Probelauf Ordner und Anzahl. Eine Datei, die genau der des Exports entspricht (gleiche Größe und Zeit, etwa eine Kopie von Hand aus `Targets`), zählt als seine. Dann gibt es drei Knöpfe: `Ordner leeren...` löscht nach einer zweiten Frage alles in diesen Plattform-Ordnern, auch Spielstände, und exportiert dann neu (nur diese Ordner, nie die ganze Karte); `Trotzdem kopieren` lässt liegen, was dort ist, und überschreibt nur gleichnamige Dateien; `Abbrechen`.
- **gamelist.xml:** Der Export mischt seine Einträge in eine vorhandene `gamelist.xml` ein, statt sie zu ersetzen. Einträge fremder Spiele bleiben unverändert, eigene werden ersetzt oder angefügt, eigene von Spielen, die das Profil nicht mehr nimmt, fallen weg; bei gleichem Dateinamen gewinnt der Eintrag des Exports. Was das Gerät in einen Eintrag geschrieben hat (Favorit, Ausgeblendet, Spielzähler, zuletzt gespielt, Spielzeit und weitere Felder von ES-DE und Batocera), bleibt erhalten. Vor jeder Änderung liegt die vorige Fassung als `gamelist.xml.bak` daneben (nur die letzte). Nach `Ordner leeren` wird die `gamelist.xml` neu geschrieben. Bleibt in einer `gamelist.xml` kein Eintrag übrig, wird sie gelöscht.
- Bilder und Videos des Exports kommen an ihre Stellen; fremde bleiben.

Die Liste `Profil:` über den Zeilen (oder `p`, das zum nächsten Profil weiterschaltet) wählt ein Profil; die Zeilen zeigen dann in der Spalte `Im Profil`, wie viele Spiele es aus jedem Ordner nimmt (`2 von 5`), die Größe zählt nur diese, Ordner ohne ein Spiel des Profils sind grau, und darunter steht die Summe (`Profil Bis 1990 (Anbernic Linux): 412 Spiele, 18.230 MB von 32.768 MB`). `Enter` auf einem Ordner zeigt seine Spiele; was das Profil nicht nimmt, ist grau, und die Spielansicht nennt den Grund (`nicht im Profil: Plattform`, `Jahr der Konsole`, `Genre`, `Metadaten fehlen`, `zu wenige Sterne` oder `passt nicht mehr in die Größe`, bei einem gesperrten Spiel `gesperrt: geht in keinen Export`). Für die Auswahl liest das Programm jede `gamelist.xml` der Golden Copy; bei einer großen Sammlung dauert das einige Sekunden, und solange steht oben eine rote Zeile `Spiele für <Zielsystem> nach dem Profil <Name> auswählen ...`, und unten zählt die Statuszeile die gelesenen Plattformen (`Plattform 12 von 119: nes`) mit einem Balken, gelb wie die Leiste der Golden Copy; so auch nach `Bearbeiten...` und beim Export mit Profil; die Liste `Profil:` zeigt sofort das neue Profil, und die Statuszeile nennt die laufende Arbeit statt der Meldung der vorigen. Im Terminal steht der Hinweis rot in der Statuszeile. Beim Export liest das Programm nur die Ordner der Plattformen, die das Profil nimmt; die Fortschrittszeile zählt nur diese. Solange das Programm arbeitet (ein Profil wird gewählt, Probelauf oder Export), sind die Bedienelemente oben ausgegraut, und `Esc`, `g`, `q` und `Zurück` tun nichts; die Seite bleibt, bis die Arbeit fertig ist. Mit einem Profil kommt die Spalte `Im Profil` dazu; dafür gibt die Spalte `Herkunft` Platz ab, sodass `gamelist` und `Stand` sichtbar bleiben. `+` (oder `Einfg`, `Neu...`) legt ein Profil an, `e` (`Bearbeiten...`) ändert das gewählte, `Entf` (`Löschen`) löscht es nach einer Frage; sein Ordner unter `Targets` bleibt dabei. Im Formular haken ein Klick oder die Leertaste Plattformen, Genres und die Metadaten an; die Listen der Plattformen und Genres stehen nebeneinander, jede so breit wie ihr längster Eintrag. Passt das Formular nicht ins Fenster, rollt es (Rollbalken, Mausrad oder `Tab` zum nächsten Feld); `Speichern` und `Abbrechen` bleiben darunter sichtbar. Im Terminal steht jede Beschriftung in einer Zeile mit ihrem Feld, alle Felder beginnen in derselben Spalte; Jahre, Größe und Sterne sind kurze Felder, jedes so breit wie sein Inhalt und leer mit einem grauen Wort darin (`von`, `bis`, `GB`, `Sterne`), grau dahinter steht, was ein leeres Feld bedeutet (bei Name und Ordnern grau im leeren Feld); Leerzeilen trennen Name und Gerät, die Bedingungen und die Ordner; die Listen darunter sind kleiner, beginnen in derselben Zeile, und das Formular rollt, wenn das Terminal niedrig ist; `Strg+S` speichert, `Esc` bricht ab. `b` (`Exportieren...`) exportiert das gewählte Profil in seine Ordner (sonst nach `Targets/<Gerät>/<Profil>`) wie ein normaler Export, mit Probelauf und Frage; ohne Profil fragt `b` wie in der Übersicht nach dem Zielsystem. Ein weiterer Export desselben Profils entfernt dort, was das Profil nicht mehr nimmt, aber nur Dateien, die er selbst geschrieben hat.

**Spiele sperren.** In der Spieleliste eines Ordners der Golden Copy (`Enter` auf dem Ordner, mit oder ohne gewähltes Profil) sperrt `x` das markierte Spiel, `k` gibt es wieder frei. Ein gesperrtes Spiel steht hellgrau und kursiv in der Liste und bleibt in der Golden Copy, aber kein Export nimmt es mehr: kein Profil und auch nicht der Export der ganzen Golden Copy (`b` in der Übersicht). Was ein früherer Export schon auf das Gerät gebracht hat, entfernt der nächste Export dorthin (`b`); `F12` ändert an den Zielen nichts. Die Spalte `Im Profil` zählt nach dem Zurückgehen neu. Die Sperren stehen in der Datenbank und gelten für alle Profile. Die Profile stehen in der Datenbank. In der Terminal-Version gilt dasselbe; dort exportiert `b` aus der Übersicht heraus, die den Fortschritt zeigt. Unter der Tabelle stehen dort dieselben Schaltflächen wie im Fenster: `Profil: <Name> (p)` (schaltet zum nächsten Profil), `Neu...`, `Bearbeiten...`, `Löschen`, `Exportieren...` und `Zur Sammlung (g)`; ist das Terminal schmal, brechen sie in eine weitere Zeile um. Die Tasten bleiben.

**Spielansicht, Name und Bericht.** Der Name aus der `gamelist.xml` gilt für das ganze Spiel, nicht für eine Datei: Die Überschrift eines Spiels zeigt den Namen der behaltenen Datei und unseren Titel in Klammern dahinter, etwa `10-Yard Fight (10yard)`; sind beide gleich oder gibt es keinen, steht nur unser Titel. In der Zeile mit dem Namen eines Spiels stehen in eigenen Spalten die Bewertung als Sterne nebeneinander, in halben Schritten (`★★★★½` für 4,5 von 5, mit `--ascii` `****+`), die Spieler (`1-2`) und das Erscheinungsjahr, rechtsbündig untereinander; eine Spalte erscheint nur, wenn die Plattform solche Angaben hat, und ohne Angabe bleibt die Zelle leer. Ein Klick auf `Bewertung`, `Spieler` oder `Jahr` sortiert die Spiele danach (beste Bewertung, meiste Spieler, ältestes Jahr zuerst; Spiele ohne Angabe zuletzt, gleiche nach Name), ein zweiter Klick oder ein Klick auf `Datei` wieder nach Name; die Wahl bleibt gespeichert, wie beim Genre. „Nach Name“ heißt nach dem Namen, den die Liste zeigt, nicht nach dem Dateinamen: Eine Datei `000501.chd`, die die `gamelist.xml` „Speed Racer“ nennt, steht unter S und nicht vor `007 - …`. Die Werte stammen aus der behaltenen Datei oder, hat diese keine, aus einer anderen Datei des Spiels; liegen gleichnamige Dateien in mehreren Ordnern einer Plattform (etwa `Berzerk (USA).zip` im eigenen Ordner, bei Anbernic und bei Batocera), zeigen Liste und Spielansicht die Angaben der Datei aus ihrem eigenen Ordner. Bei einer behaltenen Datei sagt die Spielansicht außerdem, was F12 daraus macht: „Kommt nur einmal in die Golden Copy: gleicher Inhalt wie …“, wenn eine gleichnamige Datei gleichen Inhalts aus einem anderen Ordner ebenfalls behalten wird (F12 kopiert sie nur einmal), und „In der Golden Copy kommen Angaben und Medien aus …“, wenn die Datei selbst keinen Eintrag hat und ihn eine andere Datei des Spiels mitbringt. BIOS-Dateien und mit `n` gekennzeichnete Dateien tragen in der Spalte `Hinweis` `kein Spiel`. `Enter` (im Fenster auch ein Doppelklick auf eine Datei) zeigt an Stelle der Liste alles, was über das Spiel bekannt ist: seine Dateien mit ihrer Entscheidung, die Felder wie Beschreibung, Bewertung (als x / 5), Datum, Entwickler, Spielzeit und Favorit, die übrigen Felder der `gamelist.xml` und die Medien nach Kategorie; Vorschaubilder gibt es bewusst nicht. `g` zeigt den Gamelist-Bericht: was nicht übernommen wurde und warum, die Hinweise, ROMs ohne Informationen, Medien ohne ROM und die Dateien, die kein Spiel sind. `n` kennzeichnet die markierten Dateien als `kein Spiel` oder hebt das auf; eine spätere `gamelist.xml` ändert daran nichts. Ob eine Datei behalten oder gelöscht wird, entscheiden weiter die Regeln. Die Zusammenfassung von `gamelist.xml` und Medien steht grau in einer eigenen Zeile unter der Plattformzeile.

**Medien in der Golden Copy.** Medien kommen über die `gamelist.xml` und die Datenbank in die Golden Copy: nur die der behaltenen Spiele, je Kategorie eines. Unbenutzte und doppelte Medien bleiben so einfach draußen, ohne dass in der Sammlung etwas gelöscht wird.

**Spielinformationen bearbeiten.** In der Spielansicht öffnet `e` ein Formular für die Datei: Name, Sortiername, Beschreibung, Bewertung (0 bis 5 Sterne, auch 3,5), Erscheinungsdatum (`JJJJ`, `JJJJ-MM` oder `JJJJ-MM-TT`), Entwickler, Herausgeber, Genre, Spieler, Region, Sprachen sowie Favorit, Ausgeblendet und Für Kinder. Spielzeit, Spielzähler und die Kennung bleiben, wie Frontend und Scraper sie führen. `Strg+S` oder `Speichern` speichert, `Esc` oder `Abbrechen` geht ohne Speichern zur Spielansicht zurück; ein falscher Wert wird genannt, und das Formular bleibt offen. Geänderte Felder tragen in der Spielansicht ein `✎`; ein neuer Import der `gamelist.xml` lässt sie, wie sie sind. Ein leerer Eintrag wird durch das Bearbeiten zu einem richtigen. Beim Schreiben der `gamelist.xml` kommen die Änderungen mit hinein.

**Dateien umbenennen.** In der Spieleliste der Golden Copy (`g`, dann `Enter` auf einem Ordner) plant `F2` den Namen, den die Datei des markierten Spiels in der Golden Copy bekommt, etwa `Captain Saver` für `210 Captain Saver.nes`; die Endung darf fehlen. Geplant heißt: Der Name steht in der Datenbank, die Sammlung bleibt, wie sie ist, und erst das nächste `F12` benennt die Datei in der Golden Copy um, samt ihres Eintrags in der `gamelist.xml`. Ein Name, den es im Ordner schon gibt, wird abgelehnt. Ein leerer Name nimmt die Planung zurück. Das ist vor allem für Geräte ohne `gamelist.xml` wichtig (Anbernic Linux, Onion), die den Dateinamen zeigen.

**Die gamelist.xml der Golden Copy.** Die `gamelist.xml` jeder Plattform der Golden Copy entsteht bei jedem Aktualisieren neu aus der Datenbank; die `gamelist.xml` deiner Sammlung bleibt, wie sie ist. Sie enthält alle behaltenen Spiele, auch die mit leerem Eintrag, aber keine BIOS-Dateien und anderen Nicht-Spiele; dazu alle bekannten Felder mit deinen Änderungen (`e`) und den Ergänzungen, je Kategorie ein Medium, die Kennung und alle übrigen Felder, wie sie gelesen wurden. Werte, die dem Standard entsprechen, fehlen wie bei EmulationStation. Im `<provider>`-Block steht als Software `RCW` (Rom Cleanup Workbench) mit unserer GitHub-Seite. Tragen mehrere behaltene Spiele einer Plattform denselben Namen, weil ein Scraper oder eine andere Sammlung verschiedenen Dateien einen Namen gab (viermal „Angry Birds 2“ für `Angry Birds`, `Angry Bird 2`, `Angry bird 3` und `Angry Bird 4`; fünfmal „Destiny of an Emperor“ für das Original und seine Hacks), bekommt jedes, dessen Dateiname etwas anderes sagt, in der Golden Copy den Namen aus seinem Dateinamen, etwa „Destiny of an Emperor - Rise of Lu Bu V2“. Es bleiben: ein von Hand geänderter Name (`e`), ein Name, der nur in Satzzeichen vom Dateinamen abweicht, Dateinamen aus bloßen Ziffern (`000592.chd`) und die Arcade-Ordner, wo der Dateiname ein Kurzname ist. Ebenso verliert ein Name, der nur aus dem Anfangsbuchstaben und dem Dateinamen besteht, den Buchstaben: Eine nach Buchstaben sortierte `gamelist.xml` (etwa aus `Combined_R1.1`) nennt `AETHER FIGHTER.NES` „A AETHER FIGHTER“, die Golden Copy „AETHER FIGHTER“; ein von Hand geänderter Name bleibt, und „A Boy and His Blob“ auch, weil der Dateiname das „A“ selbst hat. Die Datenbank behält die Namen, wie sie sind.

**Alle Plattformen bereinigen.** `F12` in der Übersicht und `F12` in einer Plattform tun dasselbe: Sie aktualisieren die Golden Copy aller gescannten Plattformen. Es gelten die Einstellungen jeder Plattform und deine Änderungen von Hand (`k`/`x`), die sofort in der Datenbank stehen. Ein Fehler bei einer Datei hält die anderen nicht auf; am Ende nennt das Programm, was nicht ging.

**Name in der Golden Copy.** In der Golden Copy bekommt jede Plattform den Standard-Namen ihres Systems, so wie Batocera und Knulli ihn erwarten (`SFC` → `snes`, `genesis` → `megadrive`); ein anderes System ordnest du mit `t` zu. Nur für Ordner ohne erkanntes System, etwa `Meine Spiele`, legt `F2` (oder `Umbenennen...`) den Namen fest: Vorgeschlagen ist der jetzige; `Enter` übernimmt ihn, `Esc` bricht ab, ein leeres Feld lässt den Ordner wieder seinen eigenen Namen behalten. Der Ordner in der Sammlung behält seinen Namen; der geplante steht in der Übersicht nach einem Pfeil hinter ihm, etwa `Meine Spiele  → handheld`, und gilt beim nächsten Aktualisieren der Golden Copy.

- Der Name darf keines der Zeichen `< > : " / \ | ? *` enthalten, nicht mit einem Punkt oder Leerzeichen enden und nicht mit einem Punkt oder `gamelist` beginnen.
- Hat eine andere Plattform in der Golden Copy schon diesen Namen, wird nichts geplant; um beide zu vereinen, gibt es `j`.
- Für einen Ordner mit erkanntem System nennt `F2` nur, welchen Namen er bekommt.

**Das System hinter dem Ordnernamen.** Die Übersicht erkennt am Ordnernamen, welches System eine Plattform enthält. Maßstab sind die Ordnernamen von Batocera, die auch Knulli verwendet. Andere Namen werden auf diese Standard-Namen zurückgeführt: die Großbuchstaben der Anbernic- und Miyoo-Firmware (`FC` → `nes`, `SFC` → `snes`, `MD` → `megadrive`, `PS` → `psx`), andere Frontends (`genesis` → `megadrive`, `sms` → `mastersystem`) und MinUI-Namen mit dem Kürzel in Klammern (`Super Nintendo (SFC)` → `snes`). Groß- und Kleinschreibung zählen nicht. Weicht der Ordnername vom Standard-Namen ab, steht dieser nach einem Pfeil hinter dem Ordner, im Terminal grau: `SFC  → snes`. Hersteller, Erscheinungsjahr und Sortierung richten sich nach dem erkannten System, so steht auch `SFC` bei Nintendo im Jahr 1990.

- Hacks und Varianten wie `snesh`, `gbh` oder `megadrive-japan` sind eigene Systeme; sie werden nicht dem Hauptsystem zugeordnet.
- `PICO` bedeutet bei Anbernic und Miyoo PICO-8, bei EmulationStation Segas Pico. Den Ausschlag gibt die Mehrheit der übrigen Ordner: Heißen sie überwiegend wie bei der Stock-Firmware (`FC`, `SFC`, `MD` …), gilt PICO-8.
- `amiga` gilt als `amiga500`, `msx` als `msx1`, `pspminis` als `psp` (bei Sony) und `VARCADE` als `arcade`.
- `t` fragt, welches System die markierte Plattform enthält, etwa für einen Ordner wie `Meine Spiele`. Es gilt jeder bekannte Name, `SFC` ebenso wie `snes`; ein leeres Feld lässt das System wieder am Ordnernamen erkennen. Die Zuordnung bleibt in der Datenbank gespeichert.
- Ordner werden dabei weder umbenannt noch verschoben; in der Golden Copy bekommt die Plattform den Standard-Namen des Systems.

**Ordner eines Systems.** Liegt ein System in mehreren Ordnern, etwa `ATOMISWAVE` und `atomiswave`, `sms` und `mastersystem` oder `genesis` und `md`, gehen sie von selbst in einem auf, wie mit `j`: Die Übersicht zeigt eine Zeile, die übrigen Ordner eingerückt darunter, und sie werden als eine Plattform analysiert (Doppel über die Ordner hinweg). In der Golden Copy landen sie im Ordner mit dem Standard-Namen. Der Ordner mit dem Standard-Namen nimmt die anderen auch dann auf, wenn er selbst keine Spiele enthält, etwa nur eine `gamelist.xml`: `PCECD` steht dann unter `pcenginecd`, und `pcenginecd` bleibt trotz `Leere ausblenden` sichtbar. Andere Ordner ohne Spiele (etwa `tg16cd` mit nur einer `gamelist.xml`) bleiben, wie sie sind. Die Sammlung bleibt, wie sie ist. Auch `arcade` (und `varcade`) gilt als `mame` und geht von selbst in `mame` auf: Auf den Geräten laufen beide mit demselben MAME-Kern, und die Golden Copy hat jedes Set nur einmal, jede BIOS-Datei nur einmal. Liegt ein Set in beiden Ordnern mit verschiedenem Inhalt (verschiedene MAME-Versionen), bleibt das, das besser zu MAME 2003-Plus passt: Der Workbench vergleicht die ROM-Dateien im ZIP (Name und Größe) mit dem DAT, das die Sammlung mitbringt (`mame2003-plus.dat` oder `mame2003.dat` in einem Ordner `clrmamepro`, `dat` oder `dats` von `mame` oder `arcade`, etwa `mame/clrmamepro/mame2003/mame2003.dat`). Passen beide gleich gut oder gibt es kein DAT, entscheiden die Regeln wie sonst; die Spielansicht des anderen nennt das Set, das besser passt. Ein Zielprofil, das `arcade` nennt, nimmt `mame`.

- Die anderen nimmt der Ordner auf, der den Standard-Namen trägt (auch in anderer Schreibweise); gibt es keinen, der erste nach dem Alphabet.
- Varianten wie `snesh`, Ordner ohne erkanntes System, Ordner mit eigenem Namen (`F2`) und Ordner, die du von Hand anderswo eingegliedert hast, bleiben außen vor. Wo das erkannte System nicht stimmt (etwa `amiga`, das als `amiga500` gilt), ordne es mit `t` zu.
- Soll ein Ordner eine eigene Plattform bleiben, nimmt `j` auf ihm das Zusammenführen zurück; das bleibt gespeichert. `v` (oder ein neues `j`) lässt ihn wieder aufgehen: Eine Frage nennt jeden getrennt gehaltenen Ordner mit einem Häkchen.

**Sammlungen zusammenkopieren: unter Windows über Windows.** Wir raten davon ab, Sammlungen selbst zusammenzukopieren; binde sie besser mit `Sammlungen...` ein. Wenn du es doch tust und mit Windows arbeitest, dann ausschließlich mit Windows-Mitteln wie dem Datei-Explorer. Willst du mehrere Sammlungen auf dem NAS zu einer zusammenführen (etwa eine eigene und die einer Anbernic-Karte), kopiere sie mit dem Windows-Explorer über die Netzwerkfreigabe, nicht auf dem NAS selbst (Linux, File Station, SSH). Der Grund: Windows behandelt `MAME` und `mame` als denselben Ordner und führt sie beim Kopieren zusammen. Linux hält sie für zwei Ordner und legt beide nebeneinander an. Auf dem NAS gibt es dann Ordner und Dateien, die sich nur in Groß- und Kleinschreibung unterscheiden, und die kann Windows nicht mehr auseinanderhalten (siehe unten). Fragt Windows beim Kopieren, ob eine vorhandene Datei ersetzt werden soll, ist das genau so ein Fall; im Zweifel `Info für jede Datei auswählen` wählen und dort beide Seiten anhaken. Dann behält Windows beide (die kopierte mit einer Nummer im Namen), und es entscheidet das Programm später nach seinen Regeln, welche bleibt. Kopieren über das Netz dauert länger, erspart aber das Aufräumen. Ausnahme: Ist die Freigabe auf dem NAS auf Groß- und Kleinschreibung eingestellt (bei Samba `case sensitive = yes`), entstehen die Doppel auch über Windows. Wer sie schon hat und sich auf dem NAS mit einer Shell auskennt, kann sie mit `fix_case_twins.sh` aus dem Programmordner auflösen.

**Ordner in anderer Schreibweise.** Gibt es auf dem NAS zwei Ordner, die sich nur in Groß- und Kleinschreibung unterscheiden (etwa `mame` und `MAME`), hält Windows sie auf dem Netzlaufwerk nicht auseinander: Es zeigt die Dateien des einen mit Größe oder Datum des anderen. Solche Ordner gelten deshalb nach jedem Scan als geändert (gelb), und Spiele des einen können im anderen auftauchen. Dasselbe gilt für Dateien in einem Ordner, etwa `Qix (USA).zip` und `QIX (USA).zip`: Windows liest die eine an Stelle der anderen, ihr Inhalt lässt sich also nicht auseinanderhalten. Größe und Datum nimmt der Scan aus der Ordnerliste, die beide richtig nennt; deshalb bleibt eine solche Plattform nach dem Scan nicht gelb. Unter Windows weist die Übersicht einmal je Programmstart darauf hin und nennt die Ordner und Dateien; unter Linux, wo solche Namen zwei sind, nicht. Die Golden Copy enthält keine Namen, die sich nur in der Schreibweise unterscheiden: Ordner gehen in einem auf, gleiche Dateien werden einmal kopiert, und eine Datei mit anderem Inhalt bekommt ` [2]` vor der Endung (`Qix (USA) [2].nes`), mit ihren eigenen Spielinformationen und Bildern. So lassen sich Golden Copy und Exporte auch unter Windows und auf SD-Karten (FAT32, exFAT) verwenden. Abhilfe gibt es nur auf dem NAS: je einen umbenennen, löschen oder bei Ordnern ihre Spiele dort in einen verschieben. Das Programm ändert die Sammlung nicht.

**Exportieren.** `b` (oder `Exportieren...`) legt die Golden Copy für ein Zielsystem neu an, als Kopie im Ordner `Targets` des Game-Repositorys. Golden Copy und Sammlung werden dabei nur gelesen. Du wählst nur das Zielsystem; ein Probelauf nennt danach, was kopiert wird, wie viel Platz das braucht und wie viel frei ist, und erst `Exportieren` kopiert. Solange der Probelauf rechnet, sagt der rote Hinweis: `Probelauf: Noch wird nichts kopiert.` Die Statuszeile zählt dabei die Plattformen, auch beim Prüfen der Medien und des Ziels (`Medien werden geprüft: nes (12 von 80)`). Bei einem großen Profil kann das etwas dauern. Reicht der Platz nicht, wird nichts kopiert. Von dort kopierst du den Ordner des Zielsystems auf die SD-Karte. Solange es noch keine Golden Copy gibt, ist `Exportieren...` ausgegraut, und `b` sagt nur, dass zuerst die Golden Copy nötig ist.

| Zielsystem | Ordner in `Targets` | Plattform-Ordner |
| --- | --- | --- |
| Knulli / Batocera | `Batocera/roms` | Standard-Namen (`snes`, `megadrive`) |
| RetroPie | `RetroPie/roms` | wie Knulli / Batocera, mit den Namen aus RetroPies `platforms.cfg` (`amiga`, `pc`, `wonderswancolor`; CPS und HBMAME in `arcade`, PC-Engine-CD und SuperGrafx in `pcengine`) |
| Anbernic Linux | `Anbernic Linux/Roms` | Großbuchstaben der Stock-Firmware (`SFC`, `MD`, `PS`) |
| Onion (Miyoo Mini) | `Onion/Roms` | wie Anbernic Linux (ein Bild je Spiel in `Imgs`), mit Onions Ordnern (`FC`, `PS`, `SEVENTYEIGHTHUNDRED`); Ports und ScummVM nicht, sie brauchen Onions eigene Verknüpfungen |
| Anbernic Android | `Anbernic Android/ROMs` und `Anbernic Android/ES-DE` | ES-DE-Namen (`snes`, `genesis`), die auch Daijišhō und der RGLauncher nehmen |
| muOS | `muOS/ROMS` und `muOS/MUOS/info/catalogue` | Namen, denen muOS selbst einen Kern zuordnet (`snes`, `wsc`); Box, Vorschau, Handbuch und Beschreibung im Katalog `<System>/box`, `preview`, `manual`, `text` |

- Fehlt die Golden Copy einer Plattform oder ist sie veraltet, fragt `b` zuerst: *Erst aktualisieren* (wie `F12`, danach der Export), *So exportieren* oder *Abbrechen*. Ohne jede Golden Copy gibt es nichts zu exportieren.
- RetroPie und Onion sind Varianten: Sie übernehmen Aufbau, Medien und Spielinformationen von Knulli / Batocera bzw. Anbernic Linux und haben nur eigene Ordnernamen. In der Auswahl stehen sie unter ihrer Basis.
- Systeme, die das Ziel nicht kennt (etwa `ps2` bei Anbernic Linux), werden ausgelassen und im Probelauf genannt, ebenso Ordner ohne erkanntes System.
- Nachschlagen: Wie die Zielsysteme ihre Ordner nennen und wo sie Informationen und Medien ablegen, steht in der [Zielsysteme-Recherche](docs/zielsysteme-recherche.md); welche Dateiendung zu welchem System gehört, in der [Endungen-Tabelle](docs/endungen-tabelle.md).
- Legt das Ziel mehrere Systeme in einen Ordner (Anbernic Linux: `nes` und `famicom` in `FC`, `ngp` und `ngpc` in `NGP`), werden sie dort zusammengelegt. Dieselbe Datei kommt nur einmal hinein; gleicher Name mit anderem Inhalt bekommt den Namen des Quellordners angehängt, etwa `A (USA) [famicom].nes`. Der Ordner mit dem Standard-Namen hat Vorrang.
- Kopiert werden die Spiele, also die Dateien und Spielordner jeder Plattform (etwa `Game.pc` bei DOS), und ihre Spielinformationen und Medien aus der Datenbank, in der Form des Ziels:
  - **Knulli / Batocera:** `gamelist.xml` und Medien im Plattform-Ordner, wie in der Golden Copy (Medien in `Media`).
  - **Anbernic Linux:** keine `gamelist.xml`, dafür ein Bild je Spiel als `Imgs/<ROM-Name>.png`, so wie es die Stock-Firmware und ihr Tiny Scraper ablegen. Genommen wird das erste vorhandene von Boxart, Cover, 3D-Box, Bild, Screenshot, Thumbnail, Mix, Titelbild, Marquee und Logo. Die Firmware zeigt nur PNG; ein JPG wird umgewandelt, wenn Pillow installiert ist (`pip install pillow`), sonst ausgelassen und im Probelauf gezählt. Videos zeigt die Stock-Firmware nicht.
  - **Anbernic Android:** `ES-DE/gamelists/<System>/gamelist.xml` und die Medien in `ES-DE/downloaded_media/<System>/covers`, `screenshots`, `titlescreens`, `marquees`, `videos`, `manuals` und so weiter, jeweils mit dem Namen der ROM, wie ES-DE sie sucht.
- Eine `gamelist.xml` im Ziel wird ersetzt, wenn sich etwas geändert hat.
- Auch `snap`, `title` und `thumb` aus der `gamelist.xml` gehen als Medien mit; die `gamelist.xml` im Ziel nennt nie eine Datei, die dort fehlt.
- **Nur die Unterordner, die das Zielsystem vorsieht:** Die Unterordner im Plattform-Ordner des Ziels legt der Export selbst an (`Media`, `Imgs`, der Katalog von muOS). Eine Sammlung in einem Unterordner, die keinen Eintrag in der `gamelist.xml` hat (etwa `nes/HACKS` in einer älteren Golden Copy), geht nicht mit, mit und ohne Profil; der Probelauf nennt sie. Ein Spiel, das selbst ein Ordner ist (DOS `Game.pc`, mehrere Discs), geht mit. Ein Profil zählt solche Unterordner auch nicht als Begleitdateien seiner Plattform.
- Nicht kopiert werden die DAT-Ordner eines ROM-Managers (`clrmamepro`, `dat`, `dats`) und keine `gamelist.xml` aus Unterordnern; ES-DE liest sie dort nicht und warnt bei jedem Start.
- **Emulator-Dateien** (Spielstände wie `.srm` und `.state`, `.nv`, `.hi`, `.cfg`, FinalBurns `.fs`, alles in Ordnern wie `cfg`, `hi`, `nvram`, `saves`, `ppsspp` oder `SAVEDATA`) gehen nie mit, mit und ohne Profil: Sie stammen aus einer Sammlung, nicht vom Gerät. Die des Geräts bleiben im Ziel; ein Export überschreibt und löscht sie nie.
- **Endungen, die das Ziel nicht startet:** ES-DE (Anbernic Android) startet je System nur bestimmte Endungen und überspringt andere Spiele mit der Meldung `extension is not configured in es_systems.xml`; OpenBOR etwa nur als `.openbor`, nicht als `.pak`. Solche Spiele bleiben beim Export für Anbernic Android draußen, mit ihrem Eintrag in der `gamelist.xml` und ihren Medien; die Frage vor dem Export nennt sie. Die Liste stammt aus der `es_systems.xml` von ES-DE für Android. Für Knulli/Batocera und Anbernic Linux wird nichts geprüft.
- **BIOS-Dateien** wie `neogeo.zip` oder `pgm.zip` gehen bei einem Zielprofil immer mit, sobald es ein Spiel ihres Ordners nimmt, ganz gleich, was das Profil verlangt (Metadaten, Sterne, Genre); sie zählen nicht als Spiel.
- **Eltern-Sets von Arcade-Klonen** gehen ebenso mit: Ein Klon wie `mspacman.zip` startet ohne sein Eltern-Set (`puckman.zip`) nicht. Nimmt ein Profil einen Klon, nimmt es sein Eltern-Set aus demselben Ordner mit, auch wenn die Bedingungen oder die Größe des Profils es sonst ausließen; ein mit `x` gesperrtes bleibt gesperrt. Welches Set wessen Klon ist, steht in den DAT-Dateien (clrmamepro, Logiqx-XML) in den Arcade-Ordnern der Golden Copy, etwa `mame/clrmamepro/mame2003/mame2003.dat`; nennen verschiedene MAME-Versionen verschiedene Eltern, gilt das, das im Ordner liegt. Die Frage vor dem Export nennt, wie viele Eltern-Sets so mitgehen, und die genommenen Klone, deren Eltern-Set nicht in der Golden Copy liegt: Sie starten vermutlich nicht.
- Immer echte Kopien, auch auf demselben Laufwerk: Eine Änderung an einer Datei im Ziel erreicht die Golden Copy nie.
- Ein weiterer Export in denselben Ordner kopiert nur, was neu ist oder sich geändert hat (Größe oder Zeit). Dateien im Ziel, die der Export nicht nennt, bleiben liegen.


**Plattformen zusammenführen.** Liegt dieselbe Plattform in zwei Ordnern, etwa `A2600` und `atari2600` oder `famicom` und `nes`, plant `j`, dass sie in der Golden Copy in einem aufgehen: `j` (oder `Zusammenführen...`) auf der Plattform, die aufgeht, dann `j` auf dem Ziel; `Esc` bricht ab. In der Sammlung wird nichts verschoben, gelöscht oder umbenannt; `j` auf der eingegliederten Plattform nimmt das Zusammenführen zurück.

- Von da an sind beide eine Plattform: Die Übersicht zeigt eine Zeile mit den Zahlen beider Ordner, den eingegliederten Ordner eingerückt darunter. `Enter` auf einem der beiden öffnet beide zusammen in einer Liste.
- Die Regeln vergleichen über beide Ordner hinweg: Liegt dieselbe Datei in beiden, wird die Kopie im eingegliederten Ordner markiert. Hat eine Datei denselben Namen, aber anderen Inhalt, gilt sie als `Zelda (USA) [famicom].nes` und steht gleichauf mit der anderen. In der Liste steht hinter den Dateien des eingegliederten Ordners sein Name in Klammern, etwa `Zelda (USA).nes  [famicom]`.
- `k`, `x`, `e` und `n` gelten der Datei in ihrem eigenen Ordner; sie bleiben, auch wenn du das Zusammenführen zurücknimmst.
- In der Golden Copy landen beide in einem Ordner mit dem Standard-Namen des Ziels und einer gemeinsamen `gamelist.xml`. Eine Datei, die beide Ordner behalten, bekommt beim eingegliederten den Ordnernamen angehängt: `Zelda (USA) [famicom].nes`. Von einer markierten Kopie derselben Datei übernimmt der Eintrag fehlende Informationen und Medien; von Favorit, Spielzeit und Spielzähler gilt der größere Wert.
- Es gelten die eigenen Einstellungen des Ziels.

**Listennummern.** Manche Sammlungen nummerieren ihre Spiele durch, auch direkt im Plattform-Ordner: R36Ultra `nes` hat `001 Super Mario Bros.nes` bis `500 Shatterhand.nes` zwischen gut 7.000 Dateien ohne Nummer. Solche Nummern fallen in der Golden Copy weg, im Plattform-Ordner wie im Unterordner, wenn drei Bedingungen gelten: mindestens 15 Dateien tragen vorn eine Nummer derselben Stellenzahl (`001` bis `500`), keine Nummer kommt doppelt vor, und die Nummern decken mindestens 90 % ihres Bereichs ab; hin und wieder darf eine fehlen (R36Ultra `nes`: 497 von 500). Andere Zahlen bleiben: `3-D WorldRunner`, `3 in 1 Supergun` oder `1942` gehören nicht zur Folge. In Arcade-Ordnern bleibt jede Zahl, dort ist sie der Name des Sets. Auch der Name in der `gamelist.xml` verliert eine Nummer, die der Dateiname in der Golden Copy nicht mehr hat: aus `001 Super Mario Bros` wird `Super Mario Bros`. Einen Namen, den du mit `e` geändert hast, lässt das Programm, wie er ist. Kleine nummerierte Ordner (unter 15 Dateien) behalten ihre Nummern; die benennst du bei Bedarf von Hand um (siehe **Dateien umbenennen**).

**Listen-Dateien von Spielen.** Eine `.cue`, `.gdi` oder `.m3u` nennt die übrigen Dateien eines Spiels (`track01.bin`); das Programm liest sie, damit diese Dateien mit dem Spiel gehen. Es liest sie nur, wenn sie höchstens 1 MB groß ist und Text enthält. Eine größere ist ein Abbild unter falscher Endung (etwa eine 770 MB große `Daytona USA (USA).gdi`): Sie nennt keine Dateien und wird wie jede andere Datei kopiert.

**Sammlungen in Unterordnern.** Manche Plattform-Ordner enthalten Unterordner mit einer eigenen Spielesammlung, etwa `famicom/# PT-BR #` (übersetzte Spiele) oder `famicom/top100` (`001 - Super Mario Bros. 3 (USA).zip` …). Als solche gilt ein Unterordner mit mindestens zwei verschiedenen Spielen und nur ROMs darin, gleich welcher Art: `gb/Featured Games` mit `.gb`-Dateien gehört dazu, auch wenn `gb` selbst nur ZIPs enthält. Medienordner wie `images`, Spielordner wie `Game.pc`, ein Spiel auf mehreren Discs, Ordner mit Programmdateien (`.exe`, `.dat`, `.hi`, `.nv` …) und Ordner eines Emulators wie `hi`, `nvram`, `cfg`, `saves` oder `snap` zählen nicht; die letzten kommen auch nicht in die Golden Copy. Einstellungen eines Emulators für den ganzen Ordner (`sfc.cfg` und `smc.cfg` in `sfc/Featured Games`) und Spielstände neben den ROMs (`.srm`, `.rtc` in `gbc/Featured Games`, ein `.srm` in `nes/HACKS`) stören nicht: Der Unterordner gilt trotzdem als Sammlung, und diese Dateien kommen beim Eingliedern nicht mit in die Plattform. Ein Unterordner, der selbst nur Buchstabenordner enthält (`A` bis `Z`, `0-9`, `#`), gilt als eine Sammlung mit den Spielen aller Buchstaben, etwa `gb/GB official game ROM complete works/A/…`.

- Die Übersicht zeigt sie eingerückt unter ihrer Plattform, zuerst mit `(nicht eingegliedert)`, in Gelb und kursiv, damit man sie sieht. So bleiben sie aus der Golden Copy draußen, bis du sie ausdrücklich eingliederst. Gescannt werden sie erst beim Eingliedern; die Spalte `Dateien` zeigt aber schon vorher, wie viele Spieldateien darin liegen (`sfc/GAMES` mit 3.406), und `Enter` zeigt ihre Spieldateien mit Namen, ohne etwas einzugliedern: ein `✓` vor jeder Datei, deren Name die Plattform schon hat (bei `mame/# MK #` alle drei).
- `j` auf einem solchen Unterordner gliedert ihn in seine Plattform ein und scannt ihn sofort; die Zeile zeigt dann `top100  → famicom`. Ein zweites `j` lässt ihn wieder draußen. Eingegliedert heißt: Seine Spiele gehen in der Plattform auf, nicht in einen eigenen Unterordner der Golden Copy; die Regeln behalten je Spiel eine Fassung über alle Ordner hinweg, so kommen von einem Unterordner nur die Spiele dazu, die die Plattform noch nicht besser hat. Geht die Plattform selbst in eine andere auf (`sfc` in `snes`), nennt die Zeile ihren Ordner mit: `sfc/Featured Games  → snes` neben `Featured Games  → snes` aus `snes`; beide lassen sich einzeln eingliedern. `Enter` öffnet bei einem eingegliederten Unterordner die Plattform; `n`, `t` und `F2` gelten für Unterordner nicht.
- Ein Unterordner, der nach einem Emulator heißt (`fba`, `fbneo`, `mame2003-plus` und ähnliche), geht von selbst in seine Plattform ein, wenn ROMs darin liegen. Liegen darin nur Spielstände, NVRAM und Einstellungen des Emulators (`aburner.fs`, `sf2.nv`), bleibt er draußen; `j` entscheidet wie bei jedem anderen Unterordner.
- Ein Unterordner, der wie seine Plattform heißt, nur in anderer Schreibweise (etwa `mame/MAME` oder `gb/GB`, nach dem Verschieben des einen Ordners in den anderen), ist keine eigene Sammlung: Er geht von selbst in seine Plattform ein. Die Plattform zeigt dann `nicht gescannt`, bis du sie öffnest oder mit `r` scannst. `j` nimmt ihn heraus, und er bleibt draußen, bis ein neues `j` ihn wieder eingliedert.
- Eingegliedert werden seine Spiele zusammen mit denen der Plattform analysiert, wie bei `j` zwischen zwei Plattformen: Dieselbe Datei im Unterordner und in der Plattform wird im Unterordner markiert. In der Golden Copy landen sie flach im Ordner der Plattform, ohne den Unterordner und ohne Buchstabenordner; geht die Plattform selbst in einer anderen auf, gehen ihre Unterordner mit. Unterordner nur mit Beipack wie `backup/gamelist.xml` oder Protokollen kommen nicht in die Golden Copy.
- Sind die Dateien eines Unterordners fortlaufend nummeriert, fällt die Nummer in der Golden Copy weg: `001 - Super Mario Bros. 3 (USA).zip` wird `Super Mario Bros. 3 (USA).zip`, und beim Vergleich zählt sie nicht. Sonst bleibt sie, etwa bei `1943 - The Battle of Midway (U) (PT-BR).zip`. Wann eine Nummerierung fortlaufend ist, steht unter **Listennummern** weiter unten.

**Aus einer anderen Sammlung ergänzen.** Eine Sammlung, die du unter `Sammlungen...` als „Nur Informationen und Medien“ einbindest (siehe unten), etwa eine zweite Sammlung oder ein alter gescrapter Bestand, füllt bei jedem `F12` von selbst, was hier fehlt. Sie wird nur gelesen, nie verändert. Den Knopf `Ergänzen...` und die Taste `i` für ein einmaliges Ergänzen gibt es nicht mehr; was ein früheres einmaliges Ergänzen gegeben hat, bleibt. So ordnet das Ergänzen zu:

- **Plattformen** gehören zusammen, wenn ihre Ordner gleich heißen (Groß- und Kleinschreibung zählen nicht) oder gängige andere Namen desselben Systems tragen, etwa `genesis` und `megadrive`, `a2600` und `atari2600`, `tg16` und `pcengine`. Ein Ordner der anderen Sammlung ergänzt auch die eigenen Ordner, die mit `j` oder `v` in seinen Partner aufgehen: `psp` der anderen Sammlung füllt also auch `pspminis` und `psp/PSP-`. Jeder eigene Ordner nimmt dabei aus nur einem Ordner der anderen Sammlung, zuerst aus dem gleichnamigen. Ordner ohne Partner nennt die Frage.
- **Spiele** gehören zusammen, in dieser Reihenfolge: 1. gleicher Inhalt (Prüfsumme; bei einem ZIP muss mehr als die Hälfte seiner Dateien in genau einem Spiel der anderen Sammlung stecken, denn Arcade-Spiele derselben Platine teilen sich Chips, etwa dieselben PROMs in Pac-Man, Ms. Pac-Man und Pengo; eine einzelne Datei, die zwei Spiele deiner Sammlung gemeinsam haben, etwa dieselbe Audiospur in `Crazy Taxi 2.A1.bin` und `Dead or Alive 2 (USA).A1.bin`, zählt nicht über den Inhalt, nur über ihren Namen; ebenso eine, die in der anderen Sammlung in verschiedenen Spielen steckt, Kopien desselben Spiels dort aber schon; gelesen werden nur Dateien mit passender Größe; die Prüfsummen eigener Dateien, die der Scan noch nicht kannte, behält die Datenbank, ein weiterer Lauf liest sie nicht noch einmal), 2. gleicher Dateiname, 3. dasselbe Spiel in derselben Region, nach demselben Namensvergleich wie die Regeln (`Pac-Man (USA)` = `PacMan (USA) (Namco)`), aber nur, wenn genau ein Eintrag passt. Eine andere Region (`Contra (Japan)` zu `Contra (USA)`) gilt nicht. Ein Eintrag ohne ROM im anderen Ordner kann über den Namen (Schritte 2 und 3) trotzdem passen.
- **Gefüllt** werden nur leere Felder: Name, Sortiername, Beschreibung, Bewertung, Datum, Entwickler, Herausgeber, Genre, Genre-Nummer, Spieler, Region, Sprachen, Für Kinder. Nur bei der Beschreibung gewinnt die längere: Ist die der anderen Sammlung länger als deine, ersetzt sie deine; Zurücknehmen bringt deine zurück. Felder, die du von Hand geändert hast (`✎`), bleiben. Favorit, Ausgeblendet, Spielzeit, Spielzähler und Zuletzt gespielt werden nie übernommen: Sie beschreiben, wie anderswo gespielt wurde.
- **Medien** (Bilder, Videos, Handbücher) werden vorgemerkt, wenn das ROM hier noch keines dieser Kategorie hat, auch keines über den Namensvergleich. Im anderen Ordner zählen auch Medien, auf die seine `gamelist.xml` nicht verweist, wenn ihr Name genau oder über den Namensvergleich passt (dann nur gleiches Spiel, gleiche Klammern, genau ein Treffer); der Probelauf zählt diese gesondert. Kopiert wird nichts: Die Datenbank merkt sich, wo die Datei in der anderen Sammlung liegt, und erst die Golden Copy kopiert sie (nach `images`, `videos` oder `manuals`). Ist die andere Sammlung dann nicht erreichbar (etwa ein fehlendes Laufwerk), nennt die Frage der Golden Copy die fehlenden Medien; ein neuer Scan vergisst sie nicht.
- In der **Spielansicht** tragen übernommene Felder ein `⇐`, und eine Zeile nennt, woher sie kommen. Ein neuer Import der eigenen `gamelist.xml` lässt sie stehen, solange diese für das Feld keinen Wert hat; hat sie einen, gilt der.
- **Arcade-Ordner untereinander:** `F12` lässt die Arcade-Ordner deiner Sammlung sich gegenseitig ergänzen, von selbst und nur, wenn sich ihre Dateien oder Informationen seit dem letzten Mal geändert haben (`mame`, `fbneo`, `neogeo`, `cps1` …, alles, was die Übersicht unter Arcade führt): Dasselbe Spiel liegt oft in mehreren davon, und was einer weiß, fehlt dem anderen. Zusammen gehören Dateien gleichen Namens, deren Inhalt zu mehr als der Hälfte übereinstimmt; gelesen wird dafür nichts, die Prüfsummen stehen schon in der Datenbank. Gibt es mehrere Partner, gibt der mit der längsten Beschreibung, dann der mit den meisten Feldern und Medien. Es gelten dieselben Regeln wie oben (leere Felder, die längere Beschreibung). Die Frage von `F12` nennt es: `Ergänzt aus den eigenen Arcade-Ordnern untereinander: 12 Spiel(e) …`.
- Beide Sammlungen bleiben dabei, wie sie sind.

Für die Herkunft der Felder bekommt die Datenbank eine neue Spalte (Version 6); ältere Programmversionen öffnen sie danach nicht mehr.

**Weitere Sammlungen einbinden.** `Sammlungen...` in der Übersicht holt aus einer anderen Sammlung auch ihre Spiele (`Ganz`) oder nur Informationen und Medien. Ein neues ROM-Paket auf der NAS wird so Teil deiner Sammlung, ohne dass du es kopierst: nur in der Datenbank, beide Ordner werden nur gelesen. Erst die Golden Copy holt aus allen Sammlungen das jeweils beste Spiel.

- **Hinzufügen:** Ordner mit der gewohnten Ordnerwahl des Programms wählen und einen Kurznamen vergeben (vorgeschlagen ist der Ordnername, etwa `Paket2`). Der Ordner muss außerhalb der eigenen Sammlung und ihres Game-Repositorys liegen; ein eigenes Game-Repository der anderen Sammlung wird nicht beachtet.
- **Übersicht:** Ihre Ordner werden gescannt wie die eigenen und gehen von selbst im Ordner desselben Systems auf; eingerückt darunter stehen sie als `Paket2: SFC`. Ein System, das nur die eingebundene Sammlung hat, steht als eigene Zeile und kommt ohne Rückfrage dazu. Die Ordnernamen jeder Sammlung werden für sich gelesen (`SFC`, `FC` der Standard-Firmware ebenso wie `snes`, `nes`).
- **Doppel:** Es gelten deine Regeln (Region, Version, `delete_tags`) über alle Sammlungen hinweg. Sehen sie keinen Unterschied, gewinnt die eigene Sammlung, dann die eingebundenen in ihrer Reihenfolge. In der Spielansicht steht eine Datei einer eingebundenen Sammlung als `Zelda (USA).sfc  [Paket2: SFC]`.
- **Golden Copy:** Gewinnt eine Datei der eingebundenen Sammlung, nimmt sie die Informationen der eigenen mit, nach den Regeln des Ergänzens: leere Felder werden gefüllt, die längere Beschreibung gewinnt, von Hand Geändertes (✎) gewinnt. Behältst du (mit `k`) zwei verschiedene Dateien gleichen Namens, bekommt die der eingebundenen Sammlung ihren Namen angehängt: `Zelda (USA) [Paket2].sfc`. Ein Ordner, den du mit `n` als „keine Spiele“ gekennzeichnet hast (`bios`, `bezels`), kommt wie bei der eigenen Sammlung ganz in die Golden Copy, unter seinem eigenen Namen: `Paket2: bios` landet in `bios`, und eine Datei, die der eigene `bios`-Ordner auch hat, bleibt die eigene.
- **Nicht erreichbar** (NAS aus, Laufwerk fehlt): Ihre Ordner verschwinden aus der Übersicht, aber nichts wird vergessen, und `F12` lässt ihre Spiele in der Golden Copy stehen; die Frage vor `F12` nennt die Sammlung.
- **Groß und klein:** Ordner einer eingebundenen Sammlung, die sich nur darin unterscheiden (`MAME` und `mame` auf der NAS), bleiben draußen, bis sie auf der NAS behoben sind; der Hinweis der Übersicht nennt sie.
- **Entfernen:** `Sammlungen...` → `Entfernen`, Kurzname, Rückfrage. Ihre Plattformen gehen aus der Datenbank, der nächste `F12` nimmt ihre Spiele aus der Golden Copy; wo dann wieder ein eigenes Spiel gewinnt, hat es seine Informationen. Am Ordner selbst ändert sich nichts.
- **Nur Informationen und Medien:** Nach dem Kurznamen fragt das Programm, was die Sammlung bringen soll: `Ganz` (auch ihre Spiele, wie oben) oder `Nur Informationen und Medien`. Eine Sammlung nur für Informationen, etwa ein alter gescrapter Bestand wie `Combined_R1.1` oder die gesicherte Golden Copy, bringt keine Spiele und keine Zeilen in der Übersicht. Sie füllt nach den Regeln des Ergänzens (oben) leere Felder, die längere Beschreibung gewinnt, Medien kommen dazu, von Hand Geändertes bleibt. Das macht `F12` von selbst, bevor er plant, aber nur, wenn sich seit dem letzten Mal eine `gamelist.xml` der Sammlung oder die Dateien der eigenen Sammlung geändert haben; sonst kostet es nur einen Blick auf die Ordner. Die Frage von `F12` nennt, wie viele Spiele dabei etwas bekamen (`Ergänzt aus R11: 12 Spiel(e) …`). Die Liste unter `Sammlungen...` zeigt sie mit `(nur Informationen und Medien)`. `Entfernen` fragt bei ihr, ob bleibt, was sie gefüllt hat (`Behalten`: Beschreibungen und gesicherte Medien bleiben, ihr Ordner darf danach weg), oder ob es zurückgenommen wird (`Zurücknehmen`).
- **Übernommene Medien sichern:** Medien, die das Ergänzen (eine Sammlung „Nur Informationen und Medien“ oder ein früheres einmaliges Ergänzen) aus einer anderen Sammlung übernimmt, kopiert `F12` nach dem Schreiben der Golden Copy ins Game-Repository, in den Ordner `Donor Media` (darunter der Pfad ohne Laufwerk, etwa `Donor Media\Software\ArcadeImages\Sicherung\Golden Copy\nes\Media\…`). Die Frage von `F12` nennt, wie viele es sind, die Meldung danach, wie viele gesichert wurden. Die Golden Copy wird dafür nicht neu geschrieben und bleibt aktuell. Danach braucht das Programm die andere Sammlung nicht mehr; sie darf weg. `Entfernen` mit `Zurücknehmen` löscht auch ihre gesicherten Medien. Der erste Lauf kann bei vielen Bildern und Videos dauern und braucht entsprechend Platz; die Datenbank wird dabei in Blöcken von 500 Medien festgeschrieben, ein Abbruch wiederholt höchstens einen Block.
- **Ordner nur mit Medien:** Hat ein Systemordner der anderen Sammlung keine `gamelist.xml`, aber Unterordner, wie der Zwischenspeicher eines Scrapers (Skraper: `downloaded_images` mit `Contra (USA)-boxart.png`, `-video.mp4` …, `manuals` mit `Contra (USA)_(us).pdf`), ordnet das Ergänzen seine Medien über den Namen den eigenen Spielen zu: genau oder streng nach dem Namensvergleich der Regeln, nur Arten, die ein Spiel noch nicht hat. Handbücher (PDF) kommen als Art `manual` dazu. Ob sich etwas geändert hat, erkennt `F12` an der Zeit der Unterordner.
- **Terminal-Version:** derselbe Knopf `Sammlungen...`; den Ordner wählst du in der Ordnerwahl, den Kurznamen tippst du.

Die Sammlungen merkt sich die Datenbank in einer neuen Tabelle (Version 15, mit der Art der Sammlung Version 16, mit den gesicherten Medien Version 17, mit dem Stand des Arcade-Abgleichs Version 18); ältere Programmversionen öffnen sie danach nicht mehr.

**Fortschritt.** `F12` für alle Plattformen und das Ergänzen arbeiten im Hintergrund: Die Zeile unten zeigt, was gerade geschieht (etwa beim Ergänzen `Lese psx: 131 von 131 Einträgen`, dann `Vergleiche Inhalt in psx: 47 von 131 Dateien`; beim Bereinigen erst `Plane die Golden Copy: psx (3 von 40)`, dann `Vergleiche mit der Golden Copy: 40000 von 108000 Dateien`, dann `Aktualisiere die Golden Copy: 120 von 900 Dateien`; für die Planung (ob ein Medium da ist, wie groß eine Datei ist) und den Vergleich liest das Programm Größe und Zeit ordnerweise, auf einem Netzlaufwerk viel schneller als Datei für Datei; bei CD-Abbildern auf einem Netzlaufwerk kann dieser Vergleich beim ersten Lauf viele Minuten dauern), daneben ein Fortschrittsbalken. Beim Schreiben der Golden Copy und beim Exportieren steht nach den ersten 20 Sekunden dahinter, wie lange es noch etwa dauert (`…, noch etwa 2 h 10 min`); gerechnet wird aus den schon geschriebenen Bytes und der Zeit dafür, nicht aus der Zahl der Dateien, denn ein CD-Abbild ist hundertmal so groß wie ein NES-ROM. Bei `Alle scannen`, der Golden Copy, dem Exportieren und dem Ergänzen steht oben eine rote Zeile, dass es einige Minuten bis Stunden dauern kann, ebenso, solange `j` einen Unterordner eingliedert und scannt. Drückst du währenddessen eine Taste der Übersicht (etwa `n`, `j`, `F12`), sagt eine gelbe Zeile für einige Sekunden, dass sie erst wirkt, wenn die Arbeit fertig ist; in der Terminal-Version erscheint dieselbe Nachricht unten rechts. Das Fenster bleibt dabei bedienbar, die Übersicht ist aber gesperrt. Solange Dateien verschoben oder gelöscht werden, lässt sich das Fenster nicht schließen; die Zeile unten sagt dann `Bitte warten`. In der Terminal-Version steht der Balken unter der Statuszeile der Übersicht. Kommst du mit `Esc` oder `Übersicht` aus einer Plattform zurück, rechnet das Programm nur diese Plattform neu, mit den Ordnern, die zu ihr gehören; die übrigen Zeilen bleiben, wie sie waren (auf einer NAS mit 390 Ordnern eine Sekunde statt 20). Ob sich bei den anderen auf dem Laufwerk etwas geändert hat, zeigt die Übersicht beim nächsten vollständigen Laden, etwa nach `Alle scannen`, `F12` oder dem Öffnen der Sammlung. Auch das vollständige Laden der Übersicht liest die Plattform-Ordner nebeneinander statt nacheinander und läuft im Hintergrund; das Fenster zeichnet dabei weiter, nimmt aber für diese Sekunden keine Tasten und Klicks an. Solange zeigt eine blaue Zeile oben `Lese die Übersicht aus der Datenbank …` und unten ein laufender Balken; in der Terminal-Version steht der Text beim Start in der Statuszeile. So erscheint es nicht mehr als „Keine Rückmeldung“, weiß oder verkleinert.

**Ordner ohne Spiele.** Ein Ordner wie `bios` oder `saves` enthält keine Spiele. `n` kennzeichnet den markierten Ordner als `keine Spiele`: Er wird weder gescannt (auch nicht von `Alle scannen` und `--scan-all`) noch geöffnet, zählt nicht in der Summe, und `Leere ausblenden` blendet ihn aus; ist der Schalter an, sagt die Statuszeile nach `n`, dass der Ordner jetzt ausgeblendet ist und `h` ihn zeigt. Ging der Ordner in einen anderen ein (etwa `sms` in `mastersystem`), verlässt er diese Zusammenführung. Was die Datenbank über ihn wusste, wird gelöscht. Ein Ordner `keine Spiele` kommt ganz in die Golden Copy, so wie er ist (`bios`, `bezels`). Ebenso ein Ordner mit Laserdisc-Spielen für Daphne (`daphne`): Ein Spiel ist dort ein Ordner `ace.daphne` mit seinem ROM in `roms/ace.zip`, und die `gamelist.xml` nennt die `.daphne`-Ordner. Er kommt mit `roms/`, Medienordnern und `gamelist.xml` in die Golden Copy; ihre Seite zählt jeden `.daphne`-Ordner als ein Spiel, und der Export nimmt die Einträge mit. Soll er gar nicht hinein, etwa ein Ordner mit Programmen (`kodi`, `teamzt`) oder eine Genre-Sammlung aus vielen Systemen (`shmups`), drückst du ein zweites `n`: Der Stand heißt dann `weggelassen`, der Ordner bleibt aus der Golden Copy draußen, und der nächste `F12` entfernt, was ein früherer von ihm kopiert hat. Ein drittes `n` macht ihn wieder zu einem normalen Ordner; er ist dann `nicht gescannt` und kann wieder in eine Zusammenführung eingehen. Einen Knopf dafür gibt es bewusst nicht. Ein `weggelassener` Ordner steht in Gelb und kursiv, wie ein nicht eingegliederter Unterordner.

**Gemischte Ordner verteilen.** Eine Sammlung nach Genre oder Serie wie `Retropie32: shmups` oder `Retropie32: collections` enthält Spiele vieler Systeme. `j` auf einem Ordner ohne bekanntes System sieht nach, zu welchen Plattformen seine Spiele gehören; das dauert auf einem NAS einige Sekunden, weil das Programm dafür in die ZIPs schaut. Gehören Spiele zu einer Plattform, fragt es, ob es sie verteilen soll, und nennt vorher die Zahlen: wie viele Spiele wohin gehen (etwa `pcengine 41, megadrive 29, snes 24`), wie viele Dateien draußen bleiben und warum (`Arcade-Set 312, CD-Abbild 13, .bin 3`) und wo die Liste der nicht zugeordneten Dateien liegen wird. Sonst wählt `j` wie immer den ersten Ordner einer Zusammenführung.
- Erkannt wird die Plattform an der Dateiendung, bei einer ZIP an der Endung der Spieldatei darin; die ganze ZIP geht dann unverändert in den Ordner. Grundlage ist eine Tabelle aller Konsolen und Heimcomputer nach RetroPie und ES-DE ([Endungen-Tabelle](docs/endungen-tabelle.md)): Endungen, die nur ein System nutzt (`.gba`, `.nds`, `.a26`, `.d64`, `.adf` …), und solche, die eine Konsole von Haus aus nutzt und andere nur über einen gemeinsamen Emulator (`.sms` Master System, `.md` und `.smd` Mega Drive, `.nes` NES, `.pce` PC Engine).
- Ein Unterordner, der nach einer Plattform oder einem Emulator heißt (`neogeo`, `fba`, `mame2003`), gibt seine ZIPs und die Dateien dieser Plattform an sie. Medienordner (`downloaded_images`, `snap`, `wheel`) und Spielstände (`.srm`, `.hi`, `.nv`, `.fs`) zählen nicht.
- Draußen bleibt, was sich nicht klar zuordnen lässt: `.bin`, CD-Abbilder (`.chd`, `.cue`, `.iso`, `.img`, `.pbp`), Endungen mehrerer Systeme (`.rom`, `.dsk` …) und Arcade-Sets (ZIPs mit vielen Chip-Dateien; ihnen sieht man nicht an, für welches System sie sind).
- Ein Unterordner eines Ordners ohne System, dessen Dateien sich alle nicht zuordnen lassen (`collections/pacman` nur mit MAME-Sets), steht grau und kursiv mit dem Hinweis `pacman  (Zuordnung nicht möglich, siehe Nicht verteilt.txt)` und dem Stand `weggelassen`. `j` würde ihn nur in den Ordner ohne System eingliedern, den kein Export nimmt; deshalb lässt sich an ihm nichts ändern: `j`, `Enter` und die übrigen Tasten nennen nur den Grund und die Liste. Seine Dateien stehen in der Liste der nicht verteilten Dateien, auch wenn der Ordner darüber nicht verteilt ist. Oben in dieser Liste steht, was zu tun ist: die Dateien in der Sammlung von Hand in den Ordner der richtigen Plattform verschieben (Arcade-Sets von MAME etwa nach `mame`) und diese Plattform scannen; das Programm selbst verschiebt nichts.
- Nach `Ja` wird der Ordner selbst `weggelassen`, und je Plattform erscheint ein Ordner mit nur ihren Dateien, etwa `Retropie32: shmups [pcengine]`. Er geht von selbst in den Ordner dieser Plattform ein, wie ein eingegliederter Unterordner; die Regeln entscheiden dort wie immer über Doppel. Hat die Golden Copy für eine Plattform noch keinen Ordner (etwa `x68000`), wird der neue Ordner selbst diese Plattform. In der Golden Copy landen die Spiele flach im Ordner der Plattform, auch aus Unterordnern (`megaman/Mega Man.nes` wird `nes/Mega Man.nes`). `Alle scannen` oder `F12` scannen die neuen Ordner.
- Was draußen bleibt, steht im Game-Repository in `Nicht verteilt.txt`, je Zeile der volle Pfad, der Grund und, wo bekannt, die mögliche Plattform; so kann man es von Hand in die passenden Ordner kopieren. Die Datei gilt für alle verteilten Ordner zusammen und wird bei jedem Verteilen neu geschrieben.
- `j` auf einem verteilten Ordner fragt, ob das Verteilen zurückgenommen werden soll. Dann verschwinden die Ordner je Plattform, und der Ordner bekommt seinen Stand von vorher.

**Änderungen von Hand** (`k`/`x`) stehen in einer Sammlung sofort in der Datenbank; `Esc` zurück zur Übersicht, ein anderer Ordner oder das Schließen fragen deshalb nicht mehr, ob sie verworfen werden sollen. Nur bei einem einzelnen Ordner ohne Sammlung fragt das Programm noch. Sie bleiben gespeichert, auch nach dem Schließen, bis du ausführst oder die Plattform neu scannst. Eine Datei, die du mit `k` behalten hast, bleibt auch danach behalten: Nach dem Ausführen zählt sie nicht mehr als offene Änderung, hat keinen braunen Hintergrund mehr und trägt den Hinweis `Von Hand behalten (bleibt bis x)`, auch nach einem neuen Scan und wenn das Ausführen ihre Nummer vor dem Namen entfernt hat. Erst `x` gibt sie wieder den Regeln. Ändert sich eine Datei, verfällt ihre Änderung von Hand.

**Eigene Einstellungen je Plattform.** Ist eine Plattform geöffnet, zeigen die Einstellungen oben `Allgemeine Einstellungen` oder `Plattformspezifische Einstellungen für NES`. Mit der plattformspezifischen Wahl gelten Priorität, Löschwörter und die Wahl zwischen normaler Datei und ZIP nur für diese Plattform; sie liegen in der Datenbank, `redundanz_config.json` bleibt der Standard für alle anderen. Eine neue eigene Einstellung beginnt mit den Werten des Standards; zurück auf `Allgemeine Einstellungen` verwirft sie. Die Zeile unter der Überschrift der Einstellungen nennt, wo gespeichert wird: `redundanz_config.json` oder, bei der plattformspezifischen Wahl, die Datenbank der Sammlung (die Sprache bleibt in `redundanz_config.json`). Die Sprache gilt immer für alles. In der Übersicht steht hinter solchen Plattformen ein `*`.

**Ohne Fenster** scannt `--scan-all` alle Plattformen, etwa über Nacht:

```powershell
python rom_cleanup_workbench.py "D:\Game-Repository" --scan-all
```

Angeben kannst du das Game-Repository oder den `roms`-Ordner, wenn er im Game-Repository liegt. Liegt die Sammlung anderswo, gib das Game-Repository an. Hat ein `roms`-Ordner noch kein Game-Repository, meldet `--scan-all` das und tut nichts; angelegt wird es im Fenster oder in der Terminal-Version. Mit `--deep-scan` wird jede Datei neu gelesen (Tiefenscan). Gelöscht wird dabei nie etwas.

## Analysefenster

Da die ZIP-Dateien entpackt werden müssen, um Größe, SHA-256-Prüfsumme und Namen ihres Inhalts zu erhalten, kann es nach der Auswahl eines Verzeichnisses einen Moment dauern, bis die Ergebnisse angezeigt werden.

Die grüne Zeile oben zeigt links `Rom Cleanup Workbench` und rechts den Ordner; darunter steht in Grün `Plattform:` mit dem Namen des geöffneten Ordners in Fett, bei eigenen Einstellungen der Plattform mit `*` dahinter wie in der Übersicht; danach folgt eine Leerzeile. Rechts daneben stehen die wichtigsten Tasten der Ansicht, in der Liste `x Löschen`, `k Behalten`, `Enter Spiel-Infos`, `F12 Bereinigung durchführen` und `F1 / ? Hilfe: weitere Tasten`, in der Übersicht `Enter Öffnen`, `r Scannen`, `a Alle scannen`, `F1 / ? Hilfe: weitere Tasten` und dahinter `F12 Alle bereinigen`. `F1` oder `?` zeigt an der Stelle der Liste alle Tasten, nach Themen geordnet; `Esc`, `F1` oder `?` schließt sie wieder. In der Übersicht zeigen beide die Tasten der Übersicht und darunter unter `Gut zu wissen`, was die Stände, Scannen und Tiefenscan bedeuten. Die geltende Priorität zeigen die Einstellungen. In der Übersicht steht das Wort `Sammlung` ebenfalls in Grün. Die grüne vorletzte Zeile zeigt den Status, während der Analyse zum Beispiel `Analysiere: 120 von 2007 Dateien`. Solange erscheint auch ein Fortschrittsbalken in der Mitte. Das Fenster zeigt auch Fehler, etwa in der Konfiguration, und solange die Analyse scheitert, lässt sich nichts löschen. Beim Löschen erscheint der Fortschrittsbalken in der Mitte, und die grüne Zeile zeigt zum Beispiel `Lösche: 120 von 500 Dateien`; das Fenster nimmt keine Eingaben an, bis das Löschen fertig ist. Danach meldet es das Ergebnis und entfernt die gelöschten Dateien aus der Liste, ohne den Ordner neu zu analysieren; Dateien, die sich nicht löschen ließen, bleiben markiert. `F5` analysiert den Ordner neu, wenn du das willst. Unten rechts stehen `Einstellungen...`, in einer Plattform der Sammlung `Übersicht` (in der Übersicht `Ordner...`) und `Neu analysieren`; die Golden Copy erzeugst du in der Übersicht mit `Golden Copy...`. Einen Knopf zum Schließen gibt es nicht: `Esc` oder `q` führt aus einer Plattform zur Übersicht, ein zweites Mal schließt es das Programm (ebenso das `X` des Fensters).

Ist im ganzen Ordner nichts markiert und keine Datei als Status- oder Spielstanddatei verdächtig, blinkt `Nichts zu tun.` in der Mitte des Fensters.

Die drei Optionsfelder bestimmen, was die Liste zeigt:

- `Zum Löschen`: die Spiele, von denen Dateien gelöscht werden und mindestens eine bleibt (Vorgabe beim ersten Start). Spiele, von denen nichts übrig bliebe, stehen nur in `Ganz entfernt`; ihre markierten Dateien löscht die Bereinigung trotzdem mit, und die Statuszeile zählt sie mit. Bei einem problematischen Spiel nennt seine Titelzeile in der Spalte `Hinweis` die Gründe, etwa `Unterschiedliche Schreibweisen des Namens`; die Statuszeile zählt die problematischen Spiele der Ansicht.
- `Ganz entfernt`: die Spiele, von denen keine Datei übrig bliebe, meist weil Löschwörter alle ihre Dateien treffen (etwa `Ikaruga (Japan).cdi` mit dem Löschwort `Japan`). Hier lohnt ein Blick, ob die Löschwörter zu viel erwischen. Die Bestätigung nennt diese Spiele getrennt: die durch Löschwörter, wie gewünscht, und die übrigen.
- `Alle Spiele`: alle Spiele, etwa zum Durchsehen der Spielinformationen oder zum Sortieren nach Genre. Ihre Dateien lassen sich dann auch mit `x` markieren, und problematische Fälle ohne markierte Datei, etwa ein nicht lesbares ZIP, erscheinen ebenfalls.

**Nur Spielnamen.** Der Schalter `Nur Spielnamen` (im Fenster neben den Ansichten, im Terminal rechts neben dem Filterfeld) oder `z` klappt die Liste auf die Zeilen mit den Spielnamen zusammen, ohne Trennlinien: So siehst du auf einen Blick, welche Spiele die Plattform hat, mit Bewertung, Spielern und Jahr in ihren Spalten. Filter, Ansichten und das Sortieren nach Genre gelten weiter. `Tab` springt von Spiel zu Spiel, `Enter` zeigt die Spielansicht der behaltenen Datei. `x` und `k` wirken nur auf Dateien; im Fenster klappt ein Doppelklick oder die Pfeiltaste nach rechts ein einzelnes Spiel auf. Ein zweites `z` zeigt die Dateien wieder; die Wahl bleibt gespeichert.

Das Fenster merkt sich die zuletzt gewählte Ansicht und die bestätigten Status- oder Spielstanddateien (Regel 9) in `rom_cleanup_workbench_settings.json` neben dem Programm.

| Taste | Wirkung |
| --- | --- |
| Pfeiltasten | eine Zeile wählen, mit Umschalt mehrere (zum Beispiel alle Discs eines Spiels) |
| `Tab` / `Umschalt+Tab` | zum nächsten / vorigen Spiel; die erste Datei des Spiels wird gewählt |
| `x` | die Datei zum Löschen markieren; sie rückt ans Ende ihres Spiels |
| `k` | die Datei behalten; sie rückt an die Stelle, die die Regeln ihr geben |
| `1` `2` `3` | die Ansichten `Zum Löschen`, `Ganz entfernt`, `Alle Spiele` |
| `z` | nur die Spielnamen zeigen oder wieder die Dateien (wie der Schalter `Nur Spielnamen`) |
| `Strg` + Mausrad, `Strg` + `+`/`-`, `Strg` + `0` | Schrift vergrößern oder verkleinern (8 bis 32 pt), mit `0` wieder die übliche Größe; die gewählte Größe gilt auch beim nächsten Start |
| `s` | wie die Schaltfläche `Einstellungen...`: die Einstellungen für Sprache, Priorität, Löschwörter und ZIP oder normale Datei zeigen oder ausblenden (siehe [Einstellungen](#einstellungen)) |
| `/` | ins Filterfeld wechseln |
| `F12` | wie die Schaltfläche `Golden Copy...` der Übersicht: die Golden Copy erzeugen oder aktualisieren, nach einer Frage (siehe [Die Golden Copy erzeugen](#die-sammlung-viele-plattformen-und-die-datenbank)); in der Sammlung wird nichts gelöscht |
| `f` | in einer Plattform nur ein Hinweis: Ein anderes Game-Repository wählst du in der Übersicht (`Esc`, dann `f`) |
| `r` oder `F5` | neu analysieren, liest auch die Konfiguration neu |
| `c` | die Credits zeigen |
| `Enter` | in einer Plattform der Sammlung: alles, was über das markierte Spiel bekannt ist (auch Doppelklick im Fenster); `Enter`, `Esc` oder `q` schließt |
| `n` | in einer Plattform der Sammlung: die markierten Dateien als `kein Spiel` kennzeichnen (etwa eine BIOS-Datei) oder das aufheben |
| `g` | in einer Plattform der Sammlung: der Gamelist-Bericht der Plattform |
| `e` | in der Spielansicht: die Informationen des Spiels bearbeiten; `Strg+S` speichert, `Esc` geht zurück |
| `F1` oder `?` | alle Tasten zeigen oder wieder ausblenden |
| `q` oder `Esc` | schließen, ohne etwas zu löschen; in einer Plattform der Sammlung führen beide erst zurück zur Übersicht; nach Änderungen von Hand fragt das Programm vorher |

Waagerechte Linien trennen die Spiele, und jedes zweite Spiel hat einen dunkelgrauen Hintergrund. Dateien, die erhalten bleiben, stehen in Grün, Dateien, die zum Löschen markiert sind, in Rot. Die Spalte `Größe` zeigt die Größe jeder Datei in KB, aufgerundet wie im Windows-Explorer (`1.234 KB`); `?` heißt, dass sich die Größe nicht lesen ließ. Die Größe wird bei der Analyse gelesen. Behaltene Dateien stehen fett unter `Bleibt erhalten:`, zu löschende Dateien in normaler Schrift unter `Zum Löschen markiert`. Das Fenster zeigt weiße Schrift in Lucida Sans Typewriter 11 pt auf schwarzem Grund. Ist die Schrift nicht installiert, nimmt Windows stillschweigend einen Ersatz. Von Hand verschobene Dateien haben einen braunen Hintergrund und tragen den Hinweis `Von Hand`; solange die Zeile gewählt ist, erscheint sie blau. Die Hinweise des Programms bleiben unverändert, auch wenn sie sich auf eine Datei beziehen, die du verschoben hast.

`Ganz entfernt` blendet alle Spiele aus, von denen etwas übrig bleibt, der Filter die Spiele, die nicht passen. **Ihre markierten Dateien kommen trotzdem nicht in die Golden Copy.** Spiele, die du von Hand geändert hast, bleiben immer sichtbar, außer der Filter blendet sie aus.

### Filter

Das Filterfeld links in der unteren Zeile schränkt die aktuelle Ansicht auf Spiele ein, deren Dateiname das Muster enthält. Ein Spiel bleibt vollständig, wenn eine seiner Dateien passt. Die Liste folgt kurz nach dem Tippen; der Inhalt der Dateien wird nicht gelesen.

- `*` steht für beliebig viele Zeichen, `?` für genau eines. Alle anderen Zeichen, auch `[` und `]`, zählen wörtlich, und Groß- und Kleinschreibung zählt nicht. Leerzeichen am Anfang und am Ende zählen nur in Anführungszeichen: `" by "` findet `Mario by Mick`, aber nicht `Moby Dick`; ohne Anführungszeichen findet `by` beide.
- Das Muster darf irgendwo im Namen stehen: `Beta`, `*Beta*` und `Mario?2` finden alle auch `Super Mario 2 (Beta).nes`. Entsprechend findet `S*` jeden Namen, der ein `S` enthält, nicht nur Namen, die damit beginnen.
- `Enter`, `Tab` und der Pfeil nach unten führen zurück in die Liste; `Esc` leert den Filter und führt zurück in die Liste.
- Solange der Cursor im Feld steht, schreiben Tasten nur dort: `x`, `k`, `Enter`, `f`, `r`, `F5` und `Esc` führen ihre Listenfunktionen nicht aus.
- Der Filter bleibt nach `F5`, nach dem Löschen und nach der Wahl eines anderen Ordners aktiv. Er wird nicht gespeichert.

**Der Filter ändert nur die Anzeige. Markierte Dateien, die der Filter ausblendet, kommen trotzdem nicht in die Golden Copy.**

### Einstellungen

Die Schaltfläche `Einstellungen...` in der unteren Zeile oder `s` zeigt die häufigsten Änderungen an `redundanz_config.json` im Hauptfenster, an der Stelle der Dateiliste. Links stehen die Löschwörter und darunter die Priorität, weil die Löschwörter vor der Region entscheiden; rechts die Sprache der Oberfläche, die Wahl zwischen normaler Datei und ZIP-Datei und die Favoriten. `Speichern` oder `Abbrechen`, `Esc`, `Strg+E` oder ein weiterer Klick auf `Einstellungen...` bringen die Liste zurück. In der Übersicht der Sammlung öffnet `s` die allgemeinen Einstellungen für alle Plattformen; `Speichern` oder `Abbrechen` führen zurück zur Übersicht, und geänderte Regeln zählen die Stände der Plattformen neu. Solange sind der Filter, die Ansichten, `Neu analysieren` und `Ordner...` gesperrt, und `x`, `k`, `Enter` und `F12` tun nichts, damit sich in der verdeckten Liste nichts ändern kann.

- **Löschwörter:** Legt fest, welche Versionen eines Programms in jedem Fall gelöscht werden. Durch Kommas getrennt, zum Beispiel `Hack, Hacks`. Dateien damit werden zum Löschen markiert (Regel 2).
- **Priorität:** Legt fest, welche Länderversionen Vorrang vor anderen haben. Die beste Region oben; Zusatzinfos wie `Beta` oder `Proto` gehören hinter `none`, damit solche Dateien zuletzt kommen (Regel 6). Einen Eintrag wählen und mit `Hoch` und `Runter` verschieben, mit `Entfernen` oder der Taste `Entf` entfernen, einen neuen mit dem Feld unter der Liste und `Hinzufügen` (oder `Enter`) hinzufügen.
- **Sprache der Oberfläche:** Legt fest, welche Sprache das Programm spricht. Eine der sechs Sprachen wählen. Eine neue Sprache gilt ab dem nächsten Start des Programms.
- **Gleiches Spiel als normale Datei und als ZIP-Datei:** Legt fest, welche der beiden erhalten bleibt, wenn beide dieselbe Version sind. `Normale Datei behalten` (Vorgabe) markiert die ZIP-Datei, `ZIP-Datei behalten` markiert die normalen Dateien (siehe [ZIP-Dateien](#zip-dateien)).
- **Soll eine Markierung als Favorit oder als gespielt (gamelist.xml) die berechnete Priorität übersteuern?** `Nein, nur ein Hinweis in der Liste` (Vorgabe) lässt die Regeln entscheiden; eine Datei, die gelöscht werden soll und laut `gamelist.xml` Favorit ist oder Spielzeit hat, bekommt den Hinweis `Favorit oder gespielt – wird gelöscht`. `Ja, bevorzugt behalten` behält innerhalb eines Spiels die Datei mit Favorit, sonst die mit der meisten Spielzeit; hatten die Regeln eine andere einzelne Datei behalten, weicht diese, und die Spielstände folgen der behaltenen Datei. Gilt allgemein oder je Plattform (`prefer_played` in der Konfiguration).

`Speichern` schreibt die Datei und analysiert den Ordner neu, wenn sich die Priorität, die Löschwörter oder die Wahl zwischen normaler Datei und ZIP-Datei geändert haben; hast du Markierungen von Hand geändert, fragt das Programm vorher, weil diese Änderungen verloren gehen. Alle anderen Einträge der Datei bleiben, wie sie sind. Falsche Werte, etwa eine leere Regionsliste oder dieselbe Region zweimal, werden gemeldet, es wird nichts geschrieben, und die Einstellungen bleiben offen. Lässt sich die Datei nicht lesen, öffnen sich die Einstellungen nicht, damit sie keine Einträge überschreiben können, die sie nicht kennen. Mit `--config` bearbeiten die Einstellungen diese Datei; mit `--priority` gilt für diesen Lauf weiter die dort angegebene Priorität.

Problematisch ist nur, wobei etwas ungewollt verloren gehen kann. Was die Löschwörter verlangen, ist gewollt, und eine Datei, deren Inhalt in einer behaltenen Datei steckt (`Inhalt identisch mit …`), geht nicht verloren. Ein Spiel gilt als problematisch, wenn

- keine seiner Dateien erhalten bliebe, ohne dass Löschwörter das verlangen (ein Spiel, das ganz durch Löschwörter oder als Spielstand ohne Rom geht, steht in `Ganz entfernt`, ist aber nicht problematisch),
- ein markiertes ZIP (oder, mit `ZIP-Datei behalten`, eine markierte normale Datei) dieselbe Fassung ist wie eine behaltene Datei, aber einen anderen Inhalt hat (`Gleiche Fassung wie die behaltene Datei, aber anderer Inhalt`): Welcher Dump ist der richtige?,
- ein ZIP defekt, verschlüsselt oder nicht lesbar ist,
- eine Datei als vermutete Status- oder Spielstanddatei erhalten bleibt (Regel 9),
- die Regeln nur durch einen `Gleichstand` entschieden haben und die markierte Datei einen anderen Inhalt hat,
- mehrere ZIPs derselben Version unterschiedlichen Inhalt haben,
- die Dateinamen das Spiel unterschiedlich schreiben (`Title 1-2` und `Title 12`) und eine markierte Datei einer anderen Schreibweise als jede behaltene einen anderen Inhalt hat,
- eine markierte Datei einen anderen Dateityp hat als die behaltenen (`.nes` und `.sfc`) und ihr Inhalt in keiner behaltenen Datei steckt.

Markiert ein Löschwort eine Datei, macht sie das Spiel in keinem dieser Fälle problematisch.

Das Fenster verwendet `tkinter`, das zur üblichen Python-Installation unter Windows gehört. Fehlt es, meldet das Programm das und löscht nichts.

## Nach der maschinellen Bereinigung

Auch nach der maschinellen Bereinigung können noch redundante Spielversionen vorhanden sein. Diese kannst du am einfachsten über die Filterfunktion finden (Taste `/` und dann den Namen des Spiels). Danach kannst du dann die noch zu löschenden Dateien markieren.

## Terminal-Version (Linux)

Dasselbe Programm läuft auch in einem Textterminal, zum Beispiel über SSH (PuTTY, MobaXterm), in `tmux` oder auf der Linux-Konsole. Es zeigt dieselbe Liste, wendet dieselben Regeln an und teilt `redundanz_config.json`, `rom_cleanup_workbench_settings.json` und `translations.py` mit dem Fenster.

Unter Linux startet sie von selbst, wenn es keine grafische Anzeige gibt (weder `DISPLAY` noch `WAYLAND_DISPLAY` ist gesetzt, wie über SSH). `--tui` startet sie überall sonst, auch unter Windows; nimm es, wo es eine grafische Anzeige gibt, du aber das Terminal willst, zum Beispiel in MobaXterm oder unter WSL.

Sie braucht [Textual](https://textual.textualize.io/) (getestet mit 8.2.8). Wie du es installierst und das Programm startest, steht unter [Installation](#installation) und [Aufruf](#aufruf).

Ohne Textual sagt das Programm das und löscht nichts. Der Bildschirm hat die Zeilen des Fensters von oben nach unten: die grüne Titelzeile mit dem Ordner (auch in der Übersicht der Sammlung, wie auf jeder Seite), die Plattform mit den wichtigsten Tasten, die Liste, das Filterfeld mit dem Schalter `Nur Spielnamen`, die drei Ansichten und die grüne Statuszeile. In der Liste beginnt jedes Spiel mit seinem Namen in Fettschrift, gefolgt von Strichen bis zum rechten Rand; ein Hinweis wie `Unterschiedliche Schreibweisen des Namens` steht in dieser Zeile. In einem schmalen Terminal, etwa den 80 Spalten von PuTTY, brechen lange Dateinamen und Hinweise in ihrer Spalte um, statt den Bildschirm zu verlassen. `Nichts zu tun.` blinkt mit dem eigenen Blinken des Terminals; in PuTTY muss blinkender Text eventuell erst eingeschaltet werden. Fragen und Meldungen erscheinen in einem Rahmen über der Liste, mit Schaltflächen in der Sprache des Programms; `Nein` ist vorgewählt.

Rechts neben der Plattform stehen die wichtigsten Tasten, `F1` oder `?` zeigt alle, nach Themen geordnet. Fenster und Terminal-Version haben dieselben Tasten.

| Taste | Wirkung |
| --- | --- |
| Pfeiltasten | eine Zeile wählen, mit Umschalt mehrere |
| `Tab` / `Umschalt+Tab` | nächstes / voriges Spiel; seine erste Datei wird gewählt |
| `x` / `k` | die gewählten Dateien zum Löschen markieren / behalten |
| `1` `2` `3` | die Ansichten `Zum Löschen`, `Ganz entfernt`, `Alle Spiele` |
| `z` | nur die Spielnamen zeigen oder wieder die Dateien (wie der Schalter `Nur Spielnamen`) |
| `/` | ins Filterfeld wechseln (`Enter`, `Tab` oder der Pfeil nach unten führen zurück, `Esc` leert) |
| `F12` | die Golden Copy erzeugen oder aktualisieren, nach einer Frage (wie `Golden Copy...` in der Übersicht; aus einer Plattform geht es dafür zur Übersicht) |
| `f` | in einer Plattform nur ein Hinweis: Ein anderes Game-Repository wählst du in der Übersicht (`Esc`, dann `f`) |
| `s` | Einstellungen (in der Übersicht die allgemeinen für alle Plattformen; danach wieder die Übersicht): `Umschalt+Hoch`/`Umschalt+Runter` verschieben eine Region, `Entf` entfernt sie, `Strg+S` speichert, `Esc` bricht ab |
| `r` oder `F5` | neu analysieren |
| `c` | die Credits zeigen |
| `Enter` | in einer Plattform der Sammlung: alles, was über das markierte Spiel bekannt ist (auch Doppelklick im Fenster); `Enter`, `Esc` oder `q` schließt |
| `n` | in einer Plattform der Sammlung: die markierten Dateien als `kein Spiel` kennzeichnen (etwa eine BIOS-Datei) oder das aufheben |
| `g` | in einer Plattform der Sammlung: der Gamelist-Bericht der Plattform |
| `e` | in der Spielansicht: die Informationen des Spiels bearbeiten; `Strg+S` speichert, `Esc` geht zurück |
| `F1` oder `?` | alle Tasten zeigen oder wieder ausblenden (auch `?`, weil manche Terminals `F1` für ihre eigene Hilfe behalten) |
| `q` oder `Esc` | schließen, ohne etwas zu löschen; in einer Plattform der Sammlung führen beide erst zurück zur Übersicht; nach Änderungen von Hand fragt das Programm vorher |
| In einer Frage | `Links`/`Rechts` wählen eine Schaltfläche, `Enter` drückt sie, `Esc` antwortet `Nein`; eine Frage mit langen Zeilen (ein Pfad, der Probelauf eines Exports) wird breiter, bis 110 Spalten und nie breiter als das Terminal, und lässt eine Spalte Abstand zum Rollbalken |

Die Maus geht auch: Ein Klick wählt eine Zeile, das Rad scrollt, und die Ansichten und Schaltflächen lassen sich anklicken. Buchstaben, die in ein Feld getippt werden, bleiben im Feld, auch schnell getippt oder eingefügt: Ein `x` im Filter markiert nie eine Datei.

**Farben und Zeichen.** Mit 256 Farben oder mehr verwendet die Terminal-Version die Farben des Fensters, aber schwarz hinter jedem Spiel (keine Streifen). Hat das Terminal nur 16 Farben (`TERM=xterm`, `TERM=linux`), wechselt sie zu einfachen ANSI-Farben: blaue Auswahl, grüne Titel- und Statuszeile, grüne behaltene und rote markierte Dateien, braune Zeilen mit schwarzer Schrift, die von Hand geändert wurden. Auf der Linux-Konsole, in Terminals wie `vt100` und wenn das Locale einen anderen Zeichensatz als UTF-8 nennt (zum Beispiel `en_US` oder `de_DE.ISO-8859-1`), zeichnet sie nur ASCII-Zeichen: Ansichten als `(*)`, Rahmen aus `+`, `-` und `|`. `--ascii` erzwingt das. Siehst du im Terminal nur Grau und Schwarz, zeigt `echo $TERM`, wie sich das Terminal meldet. PuTTY meldet sich als `xterm` (16 Farben); für die Farben des Fensters *Connection → Data → Terminal-type string* auf `xterm-256color` stellen. MobaXterm meldet sich als `xterm-r6` (ein altes xterm mit 8 Farben); dort in der Sitzung *Edit session → Terminal settings → Terminal type* oder für neue Sitzungen unter *Settings → Configuration → Terminal* `xterm-256color` wählen und die Sitzung neu öffnen. Bei jedem Terminal geht auch `export TERM=xterm-256color` in der `~/.bashrc` des Rechners, auf dem der Workbench läuft. Dateinamen und Texte in anderen Schriften, etwa Japanisch, brauchen weiterhin ein Terminal und eine Schrift, die sie zeigen können.

Unterschiede zum Fenster: kein eigener Schriftzoom, weil die Schrift dem Terminal gehört; manche Terminals zoomen selbst, MobaXterm etwa mit `Strg` und dem Mausrad, in PuTTY geht es über *Window → Appearance*; und die Spiele sind nicht gestreift, sondern beginnen mit einer Strichlinie. Mit 16 Farben haben die grünen Zeilen schwarze Schrift, die auch auf hellem Grün lesbar bleibt. Beim Löschen löscht die Terminal-Version im Hintergrund und zeigt den Fortschrittsbalken; alle Tasten sind gesperrt, bis sie fertig ist. Das Fenster und die Terminal-Version halten ihre Ansicht und die bestätigten Spielstanddateien in derselben `rom_cleanup_workbench_settings.json`.

## Konfiguration: `redundanz_config.json`

Die Datei liegt neben dem Programm und wird bei jeder Analyse neu gelesen. Sprache, Priorität, Löschwörter und die Wahl zwischen normaler Datei und ZIP-Datei änderst du am einfachsten im Fenster mit `Einstellungen...` (siehe [Einstellungen](#einstellungen)). In der Datei selbst genügt es, die Reihenfolge in `region_priority` umzustellen und die Datei zu speichern:

```json
"region_priority": ["USA", "Europe", "none", "Japan", "Beta"],
"delete_tags": [],
"prefer_zip": false,
"prefer_played": false,
```

Enthält die Datei einen Fehler, etwa einen falsch geschriebenen Eintrag, findet keine Analyse statt, und es wird nichts gelöscht. So sieht die mitgelieferte Datei aus: Die Sprache ist Englisch, die Priorität USA, Europe, none, Japan, Beta, es gibt keine Löschwörter, neben einer ZIP-Datei bleibt die normale Datei erhalten, und Favoriten und gespielte Spiele bekommen nur einen Hinweis. Dateien ohne Region kommen also vor japanischen. Fehlt die Datei oder ein Eintrag, gelten dieselben Vorgaben.

- `language`: die Sprache des Fensters, der Hinweise und der Terminalausgabe (siehe unten).
- `region_priority`: Regionen und Zusatzinfos, die besten zuerst. `none` steht für Dateien ohne bekannte Region; die Wörter der anderen Sprachen (`keine`, `nessuna`, `ninguna`, `aucune`, `なし`) gehen ebenso. Zusatzinfos wie `Beta` hinter `none` setzen solche Dateien ans Ende (Regel 6); `Beta` passt auch zu `Beta 2`.
- `region_aliases`: andere Schreibweisen einer Region, zum Beispiel `Europa` für `Europe`. Mitgeliefert sind auch die Kurzformen `U`, `E` und `J` aus GoodTools-Namen wie `Title (J) [o1].nes`.
- `delete_tags`: die Löschwörter, Zusatzinfos, die immer zum Löschen führen (Regel 2). Als Vorgabe ist die Liste leer. Ein Löschwort zählt als ganzes Wort irgendwo in einer Klammer: `Hack` passt zu `(Hack)`, `(Hack 2)`, `(Hack by Someone)` und `(Micks Hack)`, aber nicht zu `(Hacks)` oder `(Hackers)` und nicht zu einem Wort außerhalb der Klammern wie in `Hack Attack (USA)`; wer Hacks löschen will, trägt deshalb `Hack` und `Hacks` ein.
- `part_tags`: Teile einer Version, zum Beispiel `Disc 1`.
- `prefer_zip`: `false` (Vorgabe) behält die normale Datei, wenn es ein Spiel als normale Datei und als ZIP-Datei derselben Version gibt, `true` behält die ZIP-Datei.
- `prefer_played`: `false` (Vorgabe) lässt bei Favoriten und gespielten Spielen die Regeln entscheiden und gibt nur einen Hinweis, `true` behält bevorzugt die Datei mit Favorit oder der meisten Spielzeit (siehe [Einstellungen](#einstellungen)).

Ältere Dateien können noch `low_priority_tags` enthalten, Zusatzinfos mit der niedrigsten Priorität. Das Programm liest deren Einträge, als stünden sie am Ende von `region_priority`, hinter `none`; die Einstellungen verschieben sie beim Speichern dorthin, und der Eintrag verschwindet.

### Sprache

```json
"language": "de",
```

| Wert | Sprache |
| --- | --- |
| `en` | Englisch (Vorgabe) |
| `de` | Deutsch |
| `it` | Italienisch |
| `es` | Spanisch |
| `fr` | Französisch |
| `ja` | Japanisch |

Die Sprache gilt für das Fenster, die Hinweise und die Terminalausgabe, und das Programm liest sie beim Start: Nach einer Änderung das Programm schließen und neu starten. `F5` wechselt die Sprache nicht. Ein unbekannter Wert gilt als Fehler in der Konfiguration, wie oben beschrieben. Die Regeln entscheiden in jeder Sprache gleich. Die Texte stehen in `translations.py`.

Für Japanisch zeigt Windows die Zeichen in einer Ersatzschrift, weil Lucida Sans Typewriter keine japanischen Zeichen hat.

## Regeln

Manche Dateien übergeht das Programm ganz: Sie erscheinen nirgends und werden nie gelöscht. Als Klammern zählen `( )`, `[ ]` und `{ }`, überall gleich: für den Spielnamen, die Priorität, die Versionen und die Löschwörter.

- Dateien, deren Name mit `gamelist` beginnt, unabhängig von Groß- und Kleinschreibung. Sie sind keine ROM-Dateien.
- Versteckte Dateien: Namen, die mit einem Punkt beginnen, etwa `.xxx` oder `.DS_Store`, und Dateien mit dem Windows-Attribut „Versteckt“.

1. Dateien gehören zusammen, wenn der Text vor der ersten Klammer gleich ist. Groß- und Kleinschreibung, Leerzeichen, Bindestriche und Unterstriche zählen nicht, also `Pac-Man` = `Pac Man` = `Pac_Man` = `PacMan`. Damit gilt auch `Title 1-2` = `Title 12`. Außerdem gelten `und` = `and` = `&` = `&&`, `Sullivan's` = ``Sullivan`s`` = `Sullivan´s` = `Sullivans` (Apostrophe zählen nicht), die römischen Zahlen `I` bis `IX` als ganzes Wort gleich `1` bis `9` (`Final Fantasy VII` = `Final Fantasy 7`; ab `X` bleiben sie, wie sie sind, denn `Mega Man X` und `Mega Man 10` sind zwei Spiele) sowie `The Title` = `Title The` = `Title, The` = `Title` als gleich. Ein `The` mitten im Namen zählt dagegen. Ebenso gilt `vs` = `vs.` = `versus`. Eine Nummer vor dem Namen, etwa aus einer durchnummerierten Sammlung, zählt nicht: `057 Robocop vs Terminator` = `057 - Robocop vs Terminator` = `Robocop vs Terminator`. Besteht der Name nur aus der Zahl (`1942`) oder hängt sie am Wort (`2Fast`), bleibt sie Teil des Namens; `4 in 1` und `3 in 1` bleiben verschiedene Spiele. Weil die Namen dann nur durch den Vergleich übereinstimmen, gilt das Spiel als problematisch (`Unterschiedliche Schreibweisen des Namens`), sofern eine markierte Datei der anderen Schreibweise einen anderen Inhalt hat als die behaltenen. Außerdem gehören Dateien zusammen, die in der `gamelist.xml` gleich heißen (aus der eigenen, von einer anderen Sammlung, einem Scraper oder von Hand geändert; die Klammern zählen nicht) und deren entpacktes ROM gleich groß ist, sofern ihre Dateinamen keine verschiedenen Nummern tragen (`Angry Birds` und `Angry Bird 2` bleiben getrennt, eine Listennummer vorn wie `085` zählt nicht): `Adventure Island Classic (Europe).zip` und `Hudson's Adventure Island (USA).zip` sind dasselbe Spiel unter zwei Titeln. Die übrigen Regeln entscheiden dann wie sonst, meist über die Region. Der Name allein genügt nicht, denn Scraper geben verschiedenen Spielen oft denselben Namen. Ausgenommen sind Arcade-Ordner (`mame`, `fbneo` …), wo Klone wie ihr Original heißen, und der Name `ZZZ(notgame)`, mit dem Skraper Dateien markiert, die kein Spiel sind.
2. Dateien mit einem Löschwort (`delete_tags`, als Vorgabe keine, zum Beispiel `Hack` und `Hacks`) werden immer markiert, auch wenn es die einzige Datei des Spiels ist. `k` behält eine solche Datei trotzdem. Der Hinweis lautet dann `Gelöscht wegen Löschwort (Hack) - wie gewünscht`; eine Warnung zum Inhalt gibt es für solche Dateien nicht, ihr Inhalt soll ja weg. Ausnahme: Nennt eine Klammer mehrere Regionen und ist eine davon genau das Löschwort, eine andere aber eine Region aus deiner Prioritätenliste, gilt das Löschwort für diese Klammer nicht. `(Japan, USA)` ist auch die USA-Fassung: Mit dem Löschwort `Japan` und `USA` in der Liste bleibt sie und wird als USA-Fassung einsortiert; `(Japan)` allein wird weiter markiert. Ebenso markiert werden Dateien, die ein Scraper in der `gamelist.xml` als kein Spiel kennzeichnet: Skraper nennt sie `ZZZ(notgame):#NONGAME`, etwa Testmodule, Demos und Mogelmodule. Der Hinweis lautet dann `Kein Spiel laut Scraper (ZZZ(notgame) in der gamelist.xml)`, und `k` behält eine solche Datei trotzdem, denn die Kennzeichnung trifft auch manches echte Spiel. Nie markiert werden dabei BIOS-Dateien (ein bekanntes BIOS oder „BIOS“ im Datei- oder Scraper-Namen) und die Arcade-Ordner. Was das Programm selbst als kein Spiel führt, also BIOS, Hilfsdateien von Batocera, Spielstände und Einstellungen, kommt weiter in die Golden Copy.
3. Von den übrigen Dateien bleibt die mit dem besten Eintrag in `region_priority` erhalten. Innerhalb einer Klammer zählt der beste Eintrag: bei `(USA, Japan)` der bessere der beiden. Über Klammern hinweg zählt der schlechteste: `(USA) (Beta)` zählt als `Beta` (Regel 6). Eine Datei, die so verliert, bekommt den Hinweis `Priorität: USA nach Europe`: zuerst ihr eigener Eintrag, dann der, der gewonnen hat; ohne Region steht dort `none`.
4. Alle Dateien derselben Version bleiben gemeinsam erhalten, zum Beispiel `(Disc 1)` und `(Disc 2)` oder `.cue` und `.bin`. Alles andere wird markiert. Ausnahme: Hat nur ein Teil dieser Dateien eine Nummer vor dem Namen (`073 Batman (USA).sfc` und `Batman (USA).sfc`), bleiben die mit Nummer erhalten, die anderen werden markiert (`Name mit Nummer bevorzugt`). Zweite Ausnahme: Haben zwei normale Dateien mit derselben Endung und denselben Klammern den gleichen Inhalt, etwa `Bard's Tale, The (USA).nes` und `Bard's Tale  The (USA).nes`, bleibt nur eine; die andere wird markiert (`Inhalt identisch mit …`). Es bleibt die mit Spielstand, in einer Sammlung sonst die mit Favorit, Spielzeit, Spielzähler oder Spielinformationen aus der `gamelist.xml`, sonst die ohne doppelte Leerzeichen im Namen, sonst die erste nach Regel 8. `(Disc 1)` und `(Disc 2)` oder `.cue` und `.bin` gelten nie als Kopien voneinander. Bei jeder anderen markierten normalen Datei nennt der Bericht, ob ihr Inhalt in einer behaltenen Datei steckt (`Inhalt identisch mit …`) oder nicht (`Spielinhalt weicht von der behaltenen Version ab`). Das ist nur ein Hinweis: Das Spiel wird dadurch nicht problematisch, denn eine andere Regionsfassung hat meist einen anderen Inhalt. Verglichen wird zuerst die Größe; eine Prüfsumme wird nur bei gleicher Größe berechnet.
5. Eine Region, die nicht in `region_priority` steht, zählt als `none`. Das gilt auch für Angaben wie `(Rev 1)`.
6. Zusatzinfos wie `Beta`, `Proto` oder `Alpha` werden in `region_priority` hinter `none` geschrieben. Dateien damit kommen nach allen anderen, auch nach Dateien ohne Region, und in der Reihenfolge der Liste: Bei `none, Beta, Proto` kommt eine Beta vor einem Proto. Sie bleiben nur erhalten, wenn es keine bessere Datei des Spiels gibt. Untereinander zählt wieder die Region, dann die Version aus Regel 7, dann die Nummer hinter der Zusatzinfo: `Beta 2` gewinnt gegen `Beta 1` und `Beta 1` gegen `Beta` ohne Nummer. Die Nummern werden numerisch verglichen (`Beta 10` vor `Beta 9`). Die unterlegene Datei bekommt den Hinweis `Ältere Beta`.
7. Bei gleicher Priorität gewinnt die höchste Versionsnummer, numerisch verglichen (`v1.10` vor `v1.9`). Erkannt werden in Klammern `v1.1`, `Ver 1.1`, `Version 1.1`, `Rev 1` und `Rev A`; im Spielnamen nur die Form `Title v1.1`, auch mit `-` oder `_` statt eines Leerzeichens. Eine Datei ohne Version verliert gegen eine mit Version. Die Region zählt vor der Version.
8. Danach gewinnt die Datei mit einer Nummer vor dem Namen (`073 Batman` vor `Batman`), dann die mit weniger Zusatzinformationen, dann eine Datei ohne ZIP (mit `prefer_zip`: eine ZIP-Datei), dann das Alphabet. Der Bericht zeigt dann `Gleichstand`.
9. Eine Datei, die kleiner ist als 1/4 der größten Datei des Spiels, wird vor den Regeln 3 bis 8 beiseitegelegt und behalten: Sie könnte eine Status- oder Spielstanddatei sein. Sie kann daher weder gelöscht werden noch das echte ROM verdrängen, etwa `1941.state` die Datei `1941.zip`. Die Hinweisspalte zeigt dann `Verdacht auf Status- oder Spielstanddatei`, und das Spiel gilt als problematisch. Ein solches Spiel erscheint in `Zum Löschen` und `Alle Spiele`, auch wenn keine seiner Dateien markiert ist. Beim Löschen bestätigt das Programm alle übrigen vermuteten Dateien als legitim: Sie bleiben, wo sie sind, werden weiterhin nie gelöscht und erscheinen nicht mehr in `Zum Löschen`, auch nach `F5` oder einem Neustart. Die Bestätigung nennt ihre Anzahl. Das Programm merkt sie sich mit Pfad und Größe in `rom_cleanup_workbench_settings.json`; ändert sich die Größe, steht die Datei wieder unter Verdacht. Ist nichts markiert, bietet `F12` an, sie zu bestätigen, ohne etwas zu löschen. ZIPs zählen mit ihrer entpackten Größe. Das gilt nicht für eine kleine normale Datei neben einer großen normalen Datei ihrer eigenen Version, etwa eine `.cue` neben ihrer `.bin`, nicht für eine Datei mit derselben Endung wie die größte Datei (eine kleine `.nes` neben einer großen `.nes` ist ein ROM, über das die Regeln 3 bis 8 entscheiden) und nicht für Dateien, die wegen `delete_tags` oder eines defekten ZIPs markiert sind. Mit `x` kannst du die Datei trotzdem von Hand markieren. Spielstände mit typischer Endung (`.srm`, `.sav`, `.eep`, `.mpk`, `.fla`, `.sra`, `.rtc`, `.dsv`, `.mcr`, `.state`, `.state1` …, `.state.auto`, `.st0` …, `.ss0` …) fallen nicht unter diese Regel: Ein Emulator lädt einen Spielstand nur, wenn er genau so heißt wie das ROM (ohne Endung). Ein Spielstand bleibt deshalb nur erhalten, wenn eine behaltene Datei genau diesen Namen hat, etwa `Mario Kart 64 (USA).srm` neben `Mario Kart 64 (USA).n64`. Jeder andere wird markiert, auch einer anderer Region oder anderer Fassung wie `Mario Kart 64 (U) [!].mpk`, mit dem Hinweis `Spielstand ohne ROM-Datei gleichen Namens`. Löschwörter gelten auch für Spielstände.
10. In der Golden Copy verliert jede behaltene Datei die Nummer vor dem Namen, mit den Leerzeichen, Punkten, Bindestrichen oder Unterstrichen danach: `073 Batman (USA).sfc` wird `Batman (USA).sfc`, `057 - Robocop.md` wird `Robocop.md`. In der Sammlung bleibt der Name, wie er ist. Die Nummer bleibt, wenn zum Spiel eine `.cue`-, `.gdi`-, `.m3u`-, `.mds`-, `.toc`- oder `.ccd`-Datei gehört (sie nennt die Dateinamen in ihrem Inhalt) oder wenn der Name ohne Nummer schon vergeben ist. Der Inhalt von ZIPs wird nicht umbenannt. In der Titelzeile eines Spiels steht der Name in der Schreibweise der ersten behaltenen Datei (`Street Fighter II` oder `Street Fighter 2`), immer ohne Nummer; verschiebst du Dateien mit `k` oder `x`, passt sich der Titel an. Als Listennummer gilt eine Zahl nur, wenn es eindeutig ist: mit führender Null (`057`), mit Trennzeichen danach (`057 - `, `283. `) oder wenn dasselbe Spiel auch ohne Nummer vorliegt (`283 Dynamite Bowl` neben `Dynamite Bowl (J)`); ist eine Nummer eines Spiels eindeutig, gelten alle seine Nummern als Listennummern. Sonst gehört die Zahl zum Titel und bleibt, im Dateinamen wie in der Titelzeile: `1080 Snowboarding`, `720 Degrees`.

## ZIP-Dateien

Jede ZIP-Datei wird vollständig gelesen, auch wenn sie die einzige Datei eines Spiels ist. Ihr Inhalt wird mit SHA-256 mit den anderen Dateien des Spiels verglichen.

- **Gleicher Inhalt wie eine behaltene Datei:** Die ZIP-Datei wird markiert, und der Bericht nennt die Datei mit demselben Inhalt.
- **Bleiben nach der Auswahl ein ZIP und eine normale Datei übrig:** Das ZIP wird immer markiert, auch bei anderem Inhalt, wenn es die einzige Datei mit einem Teil wie `(Disc 1)` ist oder wenn es nicht lesbar ist.
- **Mit `ZIP-Datei behalten` (`prefer_zip`):** Umgekehrt: Neben einer lesbaren ZIP-Datei derselben Version werden die normalen Dateien markiert (`ZIP-Datei bevorzugt`). Kommt der Inhalt einer solchen Datei in keinem behaltenen ZIP vor, zeigt der Bericht `Spielinhalt weicht von der behaltenen Version ab`, und das Spiel gilt als problematisch (`Gleiche Fassung wie die behaltene Datei, aber anderer Inhalt`). Ein nicht lesbares ZIP verdrängt keine normale Datei. Die Priorität geht weiterhin vor: Eine normale `(USA)`-Datei gewinnt gegen ein `(Japan)`-ZIP.
- **Mehrere ZIPs derselben Version mit anderem Inhalt:** Alle bleiben erhalten, und der Bericht weist darauf hin.
- **Markiert, aber der Inhalt kommt in keiner behaltenen Datei vor:** Der Bericht zeigt `Spielinhalt weicht von der behaltenen Version ab`. Die Datei bleibt markiert. Ist das ZIP dieselbe Fassung wie eine behaltene Datei, gilt das Spiel als problematisch (`Gleiche Fassung wie die behaltene Datei, aber anderer Inhalt`). Verliert es dagegen wegen der Priorität oder als ältere Version, ist ein anderer Inhalt zu erwarten: Dann ist es nur ein Hinweis. ZIPs, die wegen eines Löschworts markiert sind, bekommen keinen solchen Hinweis.
- **Keine Region oder Version im ZIP-Namen:** Die Angabe wird den Dateien im ZIP entnommen, sofern sie denselben Spielnamen haben.
- **Defektes oder verschlüsseltes ZIP:** Die Datei wird immer markiert, auch wenn sie die einzige Datei des Spiels ist. Der Inhalt eines verschlüsselten ZIPs wird nicht geprüft.
- **Gesperrtes ZIP oder unbekannte Methode (zum Beispiel Deflate64):** Das sagt nichts über den Zustand der Datei. Ohne normale Datei des Spiels bleibt es erhalten und wird im Bericht genannt.

## Weiterentwickeln mit Claude Code

Das Programm ist freie Software: Du kannst das Repository klonen und es mit [Claude Code](https://claude.com/claude-code) weiterentwickeln, ganz ohne selbst zu programmieren. So wurde es auch geschrieben.

1. Claude Code installieren. Es braucht ein Claude-Abo oder ein Konto bei der Claude-API. Unter Windows in PowerShell:

   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```

   Unter Linux:

   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   ```

2. Das Repository klonen und Claude Code darin starten:

   ```bash
   git clone https://github.com/arved9926/rom-cleanup-workbench.git
   cd rom-cleanup-workbench
   claude
   ```

3. In eigenen Worten beschreiben, was sich ändern soll, zum Beispiel „Füge eine Option hinzu, die nur ZIP-Dateien zeigt“. Claude Code liest den Code, schlägt Änderungen vor und fragt, bevor es Dateien ändert oder Befehle ausführt. Lass es danach die Tests laufen (`python -m unittest` im Ordner `Rom Cleanup Workbench`) und probiere die Änderung auf einer Kopie deiner Sammlung aus.

Die Pläne früherer Änderungen stehen in `docs/`. Wer seine Änderungen weitergibt, muss sie ebenfalls unter der GPL veröffentlichen.

**Das Installationspaket bauen.** `installer\build_windows.ps1` baut mit PyInstaller `RomCleanupWorkbench.exe` (nur das Fenster) und mit Inno Setup 6 daraus die Setup.exe und eine ZIP-Datei, nach `installer\Output`; die Version kommt aus dem letzten Git-Tag oder aus `-Version`. Nötig sind `python -m pip install pyinstaller pillow` und `winget install JRSoftware.InnoSetup`. Für Linux baut `sh installer/build_linux.sh [Version]` das AppImage und die `.tar.gz`, ebenfalls nach `installer/Output`, mit Fenster und Terminal-Version. Gebaut wird am besten auf Ubuntu 22.04 (etwa als zweites System in WSL: `wsl --install Ubuntu-22.04`), damit das Paket auch auf älteren Distributionen läuft; nötig sind dort `sudo apt install python3-venv python3-tk binutils` und in einer virtuellen Umgebung `pip install pyinstaller textual==8.2.8 pillow`, deren Python `PYTHON=…` nennt. appimagetool lädt das Skript beim ersten Mal selbst.

## Lizenz und Haftungsausschluss

Copyright (C) 2026 M. Kärcher

Rom Cleanup Workbench ist freie Software: Du kannst sie unter den Bedingungen der GNU General Public License, wie von der Free Software Foundation veröffentlicht, weitergeben und/oder verändern, entweder gemäß Version 3 der Lizenz oder (nach deiner Wahl) jeder späteren Version. Der vollständige Text steht in [LICENSE](<../LICENSE>); rechtlich gilt nur dieser englische Originaltext.

**Nutzung auf eigenes Risiko.** Das Programm schreibt und löscht Dateien in der Golden Copy und in Targets; deine Sammlung liest es nur, und es gibt keinerlei Gewährleistung; wer es verwendet, trägt alle damit verbundenen Risiken selbst. Wir empfehlen dringend, eine Sicherung der eigenen ROM-Sammlung zu haben.

## Credits

- Idee: M. Kärcher
- Programmierung: Claude Code

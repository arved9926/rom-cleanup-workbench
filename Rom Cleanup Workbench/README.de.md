<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

[English](README.md) · **Deutsch** · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

Macht aus mehreren ROM-Sammlungen eine saubere Kopie, die Golden Copy, und daraus die passende Fassung für jedes Gerät. Worum es geht und der Weg als Bild: [Startseite des Projekts](../README.md) (Englisch).

> **Alpha-Version:** Das Programm liest deine Sammlungen nur. Halte trotzdem eine Sicherung bereit und prüfe einen Export, bevor du dich darauf verlässt.

**Auf dieser Seite:** [Installation](#installation) · [Erste Schritte](#erste-schritte) · [Was das Programm kann](#was-das-programm-kann) · [Zielsysteme](#zielsysteme) · [Wichtige Tasten](#wichtige-tasten) · [Hilfe](#hilfe)

**Zum Nachlesen:** Tutorial ([PDF](<docs/Rom Cleanup Workbench - Tutorial (Deutsch).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Deutsch).docx>)) · Benutzerhandbuch ([PDF](<docs/Rom Cleanup Workbench - Benutzerhandbuch.pdf>) · [Word](<docs/Rom Cleanup Workbench - Benutzerhandbuch.docx>)) · [Referenz](docs/referenz.md) mit allen Regeln, Tasten und Einstellungen

## Installation

Die fertigen Pakete stehen beim [neuesten Release](https://github.com/arved9926/rom-cleanup-workbench/releases/latest) unter **Assets**. Python brauchst du dafür nicht. `<Version>` steht für die Nummer, etwa `0.50`.

### Windows

1. `RomCleanupWorkbench-<Version>-Setup.exe` herunterladen und doppelklicken.
2. Windows warnt beim ersten Mal, weil das Programm nicht signiert ist: **Weitere Informationen**, dann **Trotzdem ausführen**.
3. Rom Cleanup Workbench aus dem Startmenü starten.

Administratorrechte sind nicht nötig. Ohne Setup geht es auch: `RomCleanupWorkbench-<Version>.zip` entpacken und `RomCleanupWorkbench.exe` starten.

### Linux

Die Pakete laufen auf PCs mit x86_64, unter den gängigen Distributionen ab etwa 2022. Fenster und Terminal-Version sind beide enthalten.

**AppImage, eine einzige Datei:**

```bash
chmod +x RomCleanupWorkbench-*.AppImage
./RomCleanupWorkbench-*.AppImage
```

Fehlt `libfuse.so.2`, installiere `libfuse2` (auf Ubuntu ab 24.04 `libfuse2t64`) oder starte mit `--appimage-extract-and-run`.

**tar.gz, mit Eintrag im Menü:**

```bash
tar -xzf rom-cleanup-workbench-*.tar.gz
./rom-cleanup-workbench/install.sh
```

Über SSH startet von selbst die Terminal-Version, sonst mit `--tui`.

### Docker auf einem NAS

Im Container läuft die Terminal-Version. Ein fertiges Image gibt es noch nicht, du baust es aus dem Quellcode:

```bash
cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
sudo docker build -t rom-cleanup-workbench .
sudo sh workbench-docker.sh -m /volume1/Spiele/Test /volume1/Spiele/Test/Game-Repository
```

- `-m` nennt den Ordner, in dem Sammlungen und Game-Repository liegen. Der Container sieht nur die Ordner, die du ihm gibst.
- **ScreenScraper** geht hier nur mit eigenen Entwickler-Zugangsdaten, denn der Zugang des Programms steckt nur in den fertigen Paketen.
- Ein unter Windows angelegtes Game-Repository öffnet das Programm im Container nicht. Lege dort ein eigenes an.

### Neue Version

Unter Windows das neue Setup ausführen, unter Linux die alte Datei oder den Ordner ersetzen. Einstellungen und Game-Repositorys bleiben.

## Erste Schritte

Am besten lernst du das Programm mit dem **Tutorial** kennen: Der Startmenü-Eintrag `Rom Cleanup Workbench - Tutorial` (unter Linux `--tutorial`) legt Übungssammlungen mit erfundenen Spielen an. Danach mit deinen eigenen Spielen:

1. **Öffnen:** Wähle den Ordner mit deinen Plattform-Ordnern (`nes`, `snes`, `psx` …). Daneben legt das Programm ein *Game-Repository* an; dort landet alles, was es schreibt.
2. **Weitere Sammlungen einbinden:** mit `Sammlungen...`, zum Beispiel die Karte eines Geräts.
3. **Scannen:** mit `Scannen ▾` → `Alle`. Das erste Mal dauert am längsten, danach liest das Programm nur Neues und Geändertes.
4. **Prüfen:** Mit `Enter` öffnest du eine Plattform und siehst, was verworfen wird. `k` behält ein Spiel, `x` verwirft es.
5. **Golden Copy bauen:** `F12`. Deine Sammlungen bleiben unverändert.
6. **Bilder und Beschreibungen laden:** `g` zeigt die Golden Copy, dort auf `Scrapen...`. Danach bringt `F12` das Neue in die Golden Copy.
7. **Exportieren:** auf derselben Seite `Exportieren...`. Ein Probelauf zeigt vorher, was kopiert wird und wie viel Platz es braucht.

## Was das Programm kann

### Doppelte Spiele

- Es erkennt dasselbe Spiel trotz verschiedener Schreibweisen: `Pac-Man` und `Pac Man`, `Final Fantasy VII` und `Final Fantasy 7`.
- Es wählt nach Region, Sprache und Versionsnummer. Die Reihenfolge legst du fest, voreingestellt ist USA, Europa, ohne Region, Japan, Beta.
- Auf Wunsch verwirft es auch Dateien mit bestimmten Wörtern im Namen, etwa `Hack` oder `Proto`.
- Was zusammengehört, bleibt zusammen: mehrere Discs eines Spiels oder `.cue` und `.bin`.

Es prüft keine Sets gegen DAT-Dateien; dafür sind Programme wie RomVault oder clrmamepro da.

### Golden Copy

- Plattformen, die in mehreren Ordnern liegen (`genesis` und `megadrive`), kommen in einen.
- Spielinfos und Medien aus mehreren Sammlungen ergänzen sich.
- Ein weiterer Lauf kopiert nur, was neu ist oder sich geändert hat.

### Bilder und Beschreibungen

- **ScreenScraper.fr:** Du brauchst ein eigenes, kostenloses Konto; trage es unter `Einstellungen...` → `ScreenScraper...` ein. Gefüllt werden nur Lücken, deine eigenen Angaben bleiben. Du kannst jederzeit anhalten, später weitermachen und alles wieder zurücknehmen.
- **Andere Quellen** unterstützt das Programm derzeit nicht. Richte dafür einen eigenen Scraper wie Skraper oder ARRM auf den Ordner `Golden Copy` aus. Das nächste `F12` übernimmt, was er dort ergänzt hat.

### Profile für deine Geräte

- Ein Profil wählt aus, was auf ein Gerät kommt: nach Plattform, Genre, Baujahr der Konsole, Sternen oder Höchstgröße, zum Beispiel *Konsolen vor 2000, höchstens 32 GB*.
- BIOS-Dateien und die Eltern-Sets von Arcade-Klonen gehen von selbst mit.
- Einzelne Spiele schließt du in der Spielansicht mit `Vom Export ausschließen` aus.
- Spielstände auf dem Gerät überschreibt der Export nicht.

## Zielsysteme

| System | Ordnernamen | Bilder und Spielinfos |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` und `Media` |
| **RetroPie** | wie Batocera, mit RetroPies eigenen Namen | `gamelist.xml` und `Media` |
| **muOS** | `snes`, `wsc` | Katalog von muOS: Box, Vorschau, Anleitung, Text |
| **Onion (Miyoo Mini)** | `FC`, `PS` | ein Bild je Spiel in `Imgs`; keine Ports, kein ScummVM |
| **Anbernic Linux** (Stock-Firmware) | `SFC`, `MD`, `PS` | ein Bild je Spiel in `Imgs` |
| **Anbernic Android** | Namen von ES-DE: `snes`, `genesis` | `gamelists` und `downloaded_media` von ES-DE |

Die Ordner von Anbernic Android nehmen auch Daijišhō und der RGLauncher. Einzelheiten stehen in der [Zielsysteme-Recherche](docs/zielsysteme-recherche.md) und in der [Endungen-Tabelle](docs/endungen-tabelle.md).

## Wichtige Tasten

| Wo | Taste | Wirkung |
| :--- | :--- | :--- |
| überall | `F1` oder `?` | alle Tasten zeigen |
| Übersicht | `Enter` | Plattform öffnen |
| Übersicht | `r` / `a` / `d` | eine Plattform scannen / alle scannen / Tiefenscan |
| Übersicht | `F12` | Golden Copy bauen oder aktualisieren |
| Übersicht | `g` | Golden Copy ansehen |
| Plattform | `k` / `x` | behalten / verwerfen |
| Plattform | `1` / `2` / `3` | verworfene Alternativen / nicht übernommene Spiele / alle Spiele |
| Golden Copy | `p` / `+` / `e` | Profil wechseln / neu / bearbeiten |
| Golden Copy | `b` | exportieren |

Alle Tasten, Optionen der Befehlszeile und Regeln stehen in der [Referenz](docs/referenz.md).

## Hilfe

- **Fragen:** [Discussions, Q&A](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/q-a)
- **Ideen und fehlende Systeme:** [Discussions, Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas)
- **Fehler:** [Issue anlegen](https://github.com/arved9926/rom-cleanup-workbench/issues), bitte mit System, Version, Zielgerät und den Schritten bis zum Fehler

Bitte teile dort keine ROMs oder BIOS-Dateien und keine Links dazu.

## Weiterentwickeln

Das Programm wurde mit [Claude Code](https://claude.com/claude-code) programmiert, und so kannst du es auch weiterentwickeln: Repository klonen, `claude` darin starten und beschreiben, was sich ändern soll. Die Tests laufen mit `python -m unittest` im Ordner `Rom Cleanup Workbench`. Wie du aus dem Quellcode startest und die Pakete baust, steht in der [Referenz](docs/referenz.md).

## Lizenz und Dank

Copyright (C) 2026 M. Kärcher. Freie Software unter der GNU General Public License, Version 3 oder später, siehe [LICENSE](../LICENSE). Nutzung auf eigenes Risiko, ohne Gewährleistung. Halte eine Sicherung deiner Sammlung bereit.

- Idee: M. Kärcher
- Programmierung: Claude Code
- Spielinfos und Medien auf Wunsch - von [ScreenScraper.fr](https://www.screenscraper.fr) und seinen Nutzern

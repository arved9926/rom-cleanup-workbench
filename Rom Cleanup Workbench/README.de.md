<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

<h1 align="center">Rom Cleanup Workbench</h1>

<h3 align="center"><em>Clean up once, scrape once, export everywhere.</em></h3>

[English](README.md) · **Deutsch** · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

Macht aus mehreren ROM-Sammlungen eine saubere Kopie, die Golden Copy, und daraus die passende Fassung für jedes Gerät. Worum es geht und der Weg als Bild: [Startseite des Projekts](../README.md) (Englisch).

> **Beta-Version:** Das Programm liest deine Sammlungen nur, ist aber noch im Test. Halte deshalb eine Sicherung bereit und prüfe einen Export, bevor du dich darauf verlässt.

**Auf dieser Seite:** [Installation](#installation) · [Erste Schritte](#erste-schritte) · [Was das Programm kann](#was-das-programm-kann) · [Zielsysteme](#zielsysteme) · [Wichtige Tasten](#wichtige-tasten) · [Hilfe](#hilfe)

**Zum Nachlesen:** Tutorial ([PDF](<docs/Rom Cleanup Workbench - Tutorial (Deutsch).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Deutsch).docx>)) · Benutzerhandbuch ([PDF](<docs/Rom Cleanup Workbench - Benutzerhandbuch.pdf>) · [Word](<docs/Rom Cleanup Workbench - Benutzerhandbuch.docx>)) · [Cheat-Sheet](docs/cheat-sheet.de.pdf) · [Referenz](docs/referenz.md) mit allen Regeln, Tasten und Einstellungen

## Installation

Die fertigen Pakete stehen beim [neuesten Release](https://github.com/arved9926/rom-cleanup-workbench/releases/latest) unter **Assets**. Python brauchst du dafür nicht. `<Version>` steht für die Nummer, etwa `0.55.1`.

### Windows

1. `RomCleanupWorkbench-<Version>-Setup.exe` herunterladen und doppelklicken.
2. Windows warnt beim ersten Mal, weil das Programm nicht signiert ist: **Weitere Informationen**, dann **Trotzdem ausführen**.
3. Rom Cleanup Workbench aus dem Startmenü starten.

Administratorrechte sind nicht nötig. Ohne Setup geht es auch: `RomCleanupWorkbench-<Version>.zip` entpacken und `RomCleanupWorkbench.exe` starten.

### Linux

Das AppImage ist eine einzige Datei und läuft auf PCs mit x86_64, unter den gängigen Distributionen ab etwa 2022 ([welche genau](docs/referenz.md#installation)). Fenster und Terminal-Version sind beide enthalten. Lege die Datei in einen Ordner, in dem sie bleiben soll, öffne dort ein Terminal und starte sie, hier für die Version 0.55.1:

```bash
chmod +x RomCleanupWorkbench-0.55.1-x86_64.AppImage
./RomCleanupWorkbench-0.55.1-x86_64.AppImage
```

Beim ersten Start fragt das Programm, ob es sich in das Menü des Desktops eintragen soll.

Über SSH startet von selbst die Terminal-Version, sonst mit `--tui`.

### Docker auf einem NAS

Auf einem NAS läuft die Terminal-Version in einem Container, den du aus dem Quellcode baust. ScreenScraper.fr wird im Container derzeit nicht unterstützt, denn der Zugang dafür steckt nur in den fertigen Paketen. Die Schritte stehen im [Benutzerhandbuch](<docs/Rom Cleanup Workbench - Benutzerhandbuch.pdf>), Abschnitt 6.3, und in der [Referenz](docs/referenz.md#docker-zum-beispiel-auf-einer-synology).

### Neue Version

Unter Windows das neue Setup ausführen, unter Linux die neue Datei einmal starten: Der Eintrag im Menü zieht von selbst nach. Einstellungen und Game-Repositorys bleiben.

## Erste Schritte

Am besten lernst du das Programm mit dem **Tutorial** kennen: Der Startmenü-Eintrag `Rom Cleanup Workbench - Tutorial` (unter Linux `--tutorial`) legt Übungssammlungen mit erfundenen Spielen an. Danach mit deinen eigenen Spielen:

1. **Öffnen:** Wähle den Ordner mit deinen Plattform-Ordnern (`nes`, `snes`, `psx` …). Auf derselben Seite bestimmst du, wohin das *Game-Repository* kommt; dort landet alles, was das Programm schreibt.
2. **Weitere Sammlungen einbinden:** mit `Weitere Sammlungen einbinden...`, zum Beispiel die Karte eines Geräts.
3. **Scannen:** mit `Scannen ▾` → `Alle`. Das erste Mal dauert am längsten, danach liest das Programm nur Neues und Geändertes.
4. **Prüfen:** Mit `Enter` öffnest du eine Plattform und siehst, was verworfen wird. `k` behält ein Spiel, `x` verwirft es.
5. **Golden Copy bauen:** `F12`. Deine Sammlungen bleiben unverändert.
6. **Bilder und Beschreibungen laden:** `g` zeigt die Golden Copy, dort auf `Scrapen...`. Danach bringt `F12` das Neue in die Golden Copy.
7. **Exportieren:** Lege auf der dritten Seite, `Geräte` (`b`), mit `Neues Gerät` ein Gerät an und klicke auf `Aktualisieren`. Die Export-Vorbereitung zeigt vorher, was kopiert wird und wie viel Platz es braucht.

## Was das Programm kann

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/overview-de-dark.jpg">
  <img src="docs/logo/overview-de.jpg" alt="Der Weg auf einen Blick: Mehrere Sammlungen kommen in einer Ansicht zusammen, daraus baut das Programm eine Golden Copy und aus ihr eine Fassung für jede Zielplattform">
</picture>

### Doppelte Spiele

- Es erkennt dasselbe Spiel trotz verschiedener Schreibweisen: `Pac-Man` und `Pac Man`, `Final Fantasy VII` und `Final Fantasy 7`, `The Simpsons` und `Simpsons, The`.
- Es wählt nach Region, Sprache und Versionsnummer. Die Priorität legst du fest, voreingestellt ist USA > Europa > ohne Region > Japan > Beta. Version 2.1 eines Spiels gewinnt gegen Version 1.0.
- Auf Wunsch verwirft es auch Dateien mit bestimmten Wörtern im Namen, etwa `Hack`, `Chinese` oder `Proto`, und damit manchmal ein ganzes Spiel.
- Was zusammengehört, bleibt zusammen: mehrere Discs eines Spiels oder `.cue` und `.bin`.
- Mit den Listen von No-Intro, die du selbst holst, prüft es Modulspiele und zieht bei gleich guten Dateien die geprüfte vor.

### Golden Copy

- Plattformen, die in mehreren Ordnern liegen (`genesis` und `megadrive`), kommen in einen.
- Spielinfos und Medien aus mehreren Sammlungen ergänzen sich.
- Ein weiterer Lauf kopiert nur, was neu ist oder sich geändert hat.

### Bilder und Beschreibungen

- **ScreenScraper.fr:** Du brauchst ein eigenes, kostenloses Konto beim Anbieter; trage es unter `Einstellungen...` → `ScreenScraper...` ein. Gefüllt werden nur Lücken, deine eigenen Angaben bleiben. Du kannst jederzeit anhalten, später weitermachen und alles wieder zurücknehmen.
- **Andere Scraping-Quellen** unterstützt das Programm derzeit nicht. Richte dafür einen eigenen Scraper wie Skraper oder ARRM auf den Ordner `Golden Copy` aus. Das nächste `F12` übernimmt, was er dort ergänzt hat.

### Deine Geräte

- Jedes deiner Geräte, also eine Karte oder eine Konsole, hat eigene Regeln, was es aus der Golden Copy bekommt: nach Plattform, Genre, Baujahr der Konsole, Sternen oder Höchstgröße, zum Beispiel *Konsolen vor 2000, Genre Adventure, ab 3 Sterne, höchstens 32 GB*.
- Die Seite `Geräte` zeigt zu jedem Gerät, ob es verbunden ist, wie viel Platz frei ist und was sich beim nächsten Export ändert.
- Eine Karte erkennt das Programm an einer Kennung im Ordner `.rcw`, auch an einem anderen Laufwerksbuchstaben. Auf die Karte eines anderen Geräts schreibt es nichts.
- BIOS-Dateien und die Eltern-Sets von Arcade-Klonen gehen von selbst mit.
- `x` in der Golden Copy sperrt ein Spiel für alle Geräte, `x` bei den Spielen eines Geräts lässt es nur dort weg.
- Spielstände auf dem Gerät überschreibt der Export nicht.

## Zielsysteme

| System | Ordnernamen | Bilder und Spielinfos |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` und `Media` |
| **RetroPie** | wie Batocera, mit RetroPies eigenen Namen | `gamelist.xml` und `Media` |
| **muOS** | `snes`, `wsc` | Katalog von muOS: Box, Vorschau, Text |
| **Onion (Miyoo Mini)** | `FC`, `PS` | ein Bild je Spiel in `Imgs`; keine Ports, kein ScummVM |
| **Anbernic Linux** (Stock-Firmware) | `SFC`, `MD`, `PS` | ein Bild je Spiel in `Imgs` |
| **Anbernic Android** | Namen von ES-DE: `snes`, `genesis` | `gamelists` und `downloaded_media` von ES-DE |
| **Anbernic Android (RGLauncher)** | wie Anbernic Android | `gamelist.xml` und `images` im Plattform-Ordner |

Die Ordner von Anbernic Android nimmt auch Daijišhō. Einzelheiten stehen in der [Zielsysteme-Recherche](docs/zielsysteme-recherche.md) und in der [Endungen-Tabelle](docs/endungen-tabelle.md).

Was `[!]`, `(Rev A)` oder ein Ordner wie `fbneo` bedeuten, erklärt [Was die Namen von ROMs und Ordnern bedeuten](docs/rom-names.de.md).

## Wichtige Tasten

| Wo | Taste | Wirkung |
| :--- | :--- | :--- |
| überall | `F1` oder `?` | alle Tasten zeigen |
| Sammlung | `Enter` | Plattform öffnen |
| Sammlung | `r` / `a` / `d` | eine Plattform scannen / alle scannen / Tiefenscan |
| Sammlung | `F12` | Golden Copy abgleichen |
| Sammlung | `g` | Golden Copy ansehen |
| Sammlung | `/` / `L` | Spiele auf allen Plattformen suchen / Filter |
| Plattform | `k` / `x` | behalten / verwerfen |
| Plattform | `t` | Fassung tauschen: die markierte Datei statt der behaltenen |
| Plattform | `1` / `2` / `3` | verworfene Alternativen / nicht übernommene Spiele / alle Spiele |
| Golden Copy | `x` / `k` | ein Spiel für jeden Export sperren / freigeben |
| Golden Copy | `z` | Bilder oder Liste |
| Geräte | `+` / `e` / `b` | neu / bearbeiten / aktualisieren |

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

- Idee, Konzept: M. Kärcher
- Programmierung: Claude Code
- Spielinfos und Medien auf Wunsch - von [ScreenScraper.fr](https://www.screenscraper.fr) und seinen Nutzern

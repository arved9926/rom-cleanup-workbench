# Zielsysteme: Ordnernamen und Medien-Ablage

Recherche vom 2026-12-11, Stand des Programms: 0.50.1 (2026-12-20). Ergänzt die Recherche vom 2026-11-30, die nur die **Ordnernamen** in vier Familien geteilt hat. Hier kommt die **Ablage von Informationen und Medien** dazu. Ein Zielsystem ist erst durch beides bestimmt.

## Achse 1: Ordnernamen (Recherche 2026-11-30)

| Familie | Beispiel | Vertreter |
|---|---|---|
| N1 Kurze Kleinbuchstaben | `snes`, `megadrive` | Batocera, Knulli, RetroBat, REG-Linux, RetroPie, ES-DE, EmuDeck, RetroDECK, Recalbox, ArkOS, AmberELEC, ROCKNIX |
| N2 Großbuchstaben-Kürzel | `SFC`, `MD`, `PS` | Anbernic Stock-Linux, Miyoo Stock, Onion, GarlicOS, TrimUI Stock, CrossMix |
| N3 Anzeigename mit Kürzel | `Super Nintendo (SFC)` | MinUI, NextUI |
| N4 Frei | beliebig | muOS, Daijišhō, Pegasus, LaunchBox, Beacon |

## Achse 2: Ablage von Informationen und Medien

| Art | Wie | Vertreter |
|---|---|---|
| M1 `gamelist.xml` im Plattform-Ordner, Medien in Unterordnern daneben, Pfade in der XML | `snes/gamelist.xml`, `snes/images/…`, `snes/videos/…`, `snes/manuals/…` | Batocera, Knulli, RetroBat, REG-Linux, ArkOS, AmberELEC, ROCKNIX; Recalbox (Unterordner `media/`); RetroPie wahlweise |
| M2 Zentrale Ablage getrennt von den ROMs, nach System und Medienart, Zuordnung über den Dateinamen | `ES-DE/gamelists/snes/gamelist.xml`, `ES-DE/downloaded_media/snes/covers/<ROM>.png` | ES-DE (Desktop und Android), EmuDeck, RetroDECK; RetroPie (`~/.emulationstation/gamelists`) |
| M3 Ein Bild je Spiel in einem Unterordner des Plattform-Ordners, Zuordnung über den Dateinamen, keine Texte | `SFC/Imgs/<ROM>.png` | Anbernic Stock-Linux, GarlicOS, Onion (dazu wahlweise `miyoogamelist.xml`), MinUI (`.res/<ROM mit Endung>.png`), NextUI (`.media/`) |
| M4 Zentraler Katalog je System, getrennt nach Bild, Vorschau, Text | `MUOS/info/catalogue/<System>/box/<ROM>.png`, `…/preview/`, `…/text/<ROM>.txt` | muOS |
| M5 Eigene Textdatei plus Medienordner je Spiel | `metadata.pegasus.txt`, `media/<Spiel>/boxFront.png`, `video.mp4` | Pegasus |
| M6 Datenbank in der App, keine Dateiablage für uns | Import je Plattform im Menü | Daijišhō, LaunchBox, Beacon |

Die Angaben zu MinUI (`.res`) und NextUI (`.media`) sind aus Nutzerberichten, nicht aus einer offiziellen Doku bestätigt.

## Was der Workbench heute abdeckt

| Zielsystem im Programm | Namen | Medien |
|---|---|---|
| Knulli / Batocera | N1 | M1 |
| RetroPie | N1 (Namen aus RetroPies `platforms.cfg`) | M1 |
| Anbernic Linux | N2 | M3 |
| Onion (Miyoo Mini) | N2 (Onions eigene Ordner) | M3 |
| Anbernic Android (ES-DE) | N1 (ES-DE-Namen) | M2 |
| muOS | N4 (Namen, denen muOS selbst einen Kern zuordnet) | M4 (`box`, `preview`, `text`, `manual`) |

RetroPie und Onion sind Varianten von Knulli / Batocera und Anbernic Linux: gleicher Aufbau, eigene Ordnernamen. Was der Export je Zielsystem genau schreibt, steht in der [Referenz](referenz.md) unter „Exportieren“.

## Was noch fehlt, nach Nutzen geordnet

1. **MinUI / NextUI** (N3 + M3): nur ein Bild je Spiel, wie Anbernic Linux, aber Ordnernamen `Anzeigename (KÜRZEL)` und andere Bildablage. Als Variante von Anbernic Linux machbar.
2. **GarlicOS / Miyoo Stock** (N2 + M3): wie Anbernic Linux und Onion, mit eigenen Kürzeln. Wahrscheinlich nur eine weitere Namenstabelle.
3. **ArkOS, Recalbox** (N1 + M1): passen fast auf Knulli / Batocera. Unterschiede: einzelne Ordnernamen; Recalbox legt die Medien in `media/`. Die Namenslisten der beiden sind noch nicht geprüft.
4. **Pegasus** (N4 + M5): eigenes Textformat. Nur bei Bedarf.
5. **Daijišhō, LaunchBox, Beacon** (M6): kein eigenes Zielsystem sinnvoll, ihre Datenbank liegt in der App. Daijišhō nimmt die Ordner des Exports für Anbernic Android.

## Ergebnis

Die vier Familien der Ordnernamen stimmen. Bei der Medien-Ablage gibt es sechs Arten, von denen zwei (M5, M6) für uns kaum zählen. Die übrigen vier (M1 bis M4) deckt der Workbench mit sechs Zielsystemen ab. Was noch fehlt, sind bis auf Pegasus Varianten der vorhandenen.

## Quellen

- [muOS: Artwork](https://muos.dev/help/artwork), [muOS: Struktur](https://muos.dev/help/structure)
- [muOS: Katalog](https://muos.dev/installation/catalogue)
- [Onion: Scraping](https://onionui.github.io/docs/advanced/scraping), [Onion: FAQ](https://onionui.github.io/docs/faq)
- [MinUI Starter Guide](https://retrogamecorps.com/2025/10/24/minui-starter-guide/)
- [ES-DE General Guide (RetroDECK)](https://retrodeck.readthedocs.io/en/latest/wiki_frontend_guides/es-de/esde-guide/), [RetroDECK Ordner](https://retrodeck.readthedocs.io/en/latest/wiki_management/retrodeck-folders/)
- [Pegasus: Asset searching](https://pegasus-frontend.org/docs/user-guide/meta-assets/), [Pegasus: Metadata file format](https://pegasus-frontend.org/docs/dev/meta-syntax/)
- [Garlic/Onion Skraper-Mix](https://github.com/ebzero/garlic-onion-skraper-mix)
- Recherche 2026-11-30 (Ordnernamen) mit ihren Quellen

# Zielsysteme: Ordnernamen und Medien-Ablage

Stand 2026-12-11. Ergänzt die Recherche vom 2026-11-30, die nur die **Ordnernamen** in vier Familien geteilt hat. Hier kommt die **Ablage von Informationen und Medien** dazu. Ein Zielsystem ist erst durch beides bestimmt.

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
| Anbernic Linux | N2 | M3 |
| Anbernic Android (ES-DE) | N1 (ES-DE-Namen) | M2 |

## Was noch fehlt, nach Nutzen geordnet

1. **muOS** (N4 + M4; Katalog je System mit `box`, `grid`, `preview`, `splash`, `text`, `manual`; 127 bekannte Ordnernamen in `share/info/name/folder.json` des Quellcodes MustardOS/internal): verbreitet auf Anbernic-Geräten (RG35XX-Familie, RG40XX, RG CubeXX). Freie Namen, die muOS über eine Liste einem Kern zuordnet; Bilder, Vorschau und Beschreibung zentral im Katalog. Eigenes Zielsystem nötig.
2. **MinUI / NextUI** (N3 + M3): nur ein Bild je Spiel, wie Anbernic Linux, aber Ordnernamen `Anzeigename (KÜRZEL)` und andere Bildablage. Als Variante von Anbernic Linux machbar.
3. **Onion / GarlicOS / Miyoo Stock** (N2 + M3): wie Anbernic Linux, mit eigenen Kürzeln (Onion etwa `PS` statt `PSX` je nach Version). Wahrscheinlich nur eine weitere Namenstabelle.
4. **RetroPie, ArkOS, Recalbox** (N1 + M1/M2): passen fast auf Knulli / Batocera. Unterschiede: einzelne Ordnernamen; RetroPie legt die gamelists standardmäßig zentral ab, Recalbox die Medien in `media/`. Kleine Varianten.
5. **Pegasus** (N4 + M5): eigenes Textformat. Nur bei Bedarf.
6. **Daijišhō, LaunchBox, Beacon** (M6): nicht sinnvoll; auf Android nutzen sie ohnehin die ES-DE-Ablage, die wir schon schreiben.

## Ergebnis

Die vier Familien der Ordnernamen stimmen. Bei der Medien-Ablage gibt es sechs Arten, von denen zwei (M5, M6) für uns kaum zählen. Mit drei Zielsystemen deckt der Workbench die drei häufigsten Paare ab. Der wirklich fehlende vierte Grundtyp ist **muOS** (freie Namen, zentraler Katalog). Alles andere sind Varianten der drei vorhandenen.

## Quellen

- [muOS: Artwork](https://muos.dev/help/artwork), [muOS: Struktur](https://muos.dev/help/structure)
- [Onion: Scraping](https://onionui.github.io/docs/advanced/scraping), [Onion: FAQ](https://onionui.github.io/docs/faq)
- [MinUI Starter Guide](https://retrogamecorps.com/2025/10/24/minui-starter-guide/)
- [ES-DE General Guide (RetroDECK)](https://retrodeck.readthedocs.io/en/latest/wiki_frontend_guides/es-de/esde-guide/), [RetroDECK Ordner](https://retrodeck.readthedocs.io/en/latest/wiki_management/retrodeck-folders/)
- [Pegasus: Asset searching](https://pegasus-frontend.org/docs/user-guide/meta-assets/), [Pegasus: Metadata file format](https://pegasus-frontend.org/docs/dev/meta-syntax/)
- [Garlic/Onion Skraper-Mix](https://github.com/ebzero/garlic-onion-skraper-mix)
- Recherche 2026-11-30 (Ordnernamen) mit ihren Quellen

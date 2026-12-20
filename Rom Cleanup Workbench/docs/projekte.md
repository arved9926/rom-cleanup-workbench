# Mögliche Projekte

Größere Vorhaben für die Zeit nach der Public Beta. Hier stehen Ideen, keine Zusagen: Gebaut wird erst, wenn ein Projekt ausdrücklich beschlossen ist und ein eigenes Konzept hat. Bugs und kleine Punkte stehen in der [Merkliste](merkliste.md), ebenso das schon für 0.60 Angekündigte (Container-Image und ARM-Paket, Nr. 189).

| Nr. | Eingetragen | Projekt | Wann | Stand |
| --- | --- | --- | --- | --- |
| P1 | 2026-12-20 | [Prüfung gegen DAT-Dateien](#p1-prüfung-gegen-dat-dateien) | mittelfristig | Idee |

## P1: Prüfung gegen DAT-Dateien

**Worum es geht:** DAT-Dateien von No-Intro (Module), Redump (CDs und DVDs) oder MAME (Arcade) nennen zu jedem bekannten Spiel Name, Größe und Prüfsummen. Das Programm könnte die Sammlung damit vergleichen, wie es RomVault und ClrMamePro tun.

**Was es bringt**

- Beschädigte oder veränderte Dateien erkennen, bevor sie in die Golden Copy kommen.
- Bei mehreren Fassungen eines Spiels die geprüfte bevorzugen, als zusätzliche Regel.
- Spiele mit falschem Dateinamen sicher erkennen.
- Auf Wunsch zeigen, was zu einem vollständigen Set fehlt.

**Mögliche Schritte**

1. Der Nutzer lädt eine DAT-Datei selbst herunter und ordnet sie einer Plattform zu. Das Programm liest sie ein.
2. Die Prüfung zeigt je Datei: geprüft, geprüft mit anderem Namen, nicht in der Liste. Sie schreibt nichts in die Sammlung.
3. „Geprüft“ wird eine Regel bei der Auswahl, und die Golden Copy kann auf Wunsch den Namen aus der DAT-Datei nehmen.
4. Bericht über fehlende Spiele.

**Was dabei gilt**

- Die Sammlung wird weiter nur gelesen. Umbenannt oder umgepackt wird höchstens in der Golden Copy.
- „Nicht in der Liste“ heißt nicht „kaputt“: Übersetzungen, Hacks und Homebrew fehlen dort meist. Solche Spiele dürfen deshalb nicht von selbst verworfen werden.

**Vorher zu klären**

- **Dauer:** Der Scan speichert SHA-256, und nicht für jede Datei. DAT-Dateien nennen vor allem CRC32, MD5 und SHA-1. Für die Prüfung müsste jede Datei einmal ganz gelesen werden, außer bei ZIP-Dateien, die den CRC32 schon enthalten. Bausteine gibt es: Für ScreenScraper berechnet das Programm diese drei Prüfsummen bereits.
- **NES und andere mit Header:** Je nach DAT-Datei zählt der Vorspann der Datei mit oder nicht.
- **CDs:** Redump prüft `.bin`/`.cue`; für `.chd` und `.pbp` braucht es einen eigenen Weg, oder sie bleiben ungeprüft.
- **Arcade:** Die DAT-Datei muss zur MAME-Version des Zielgeräts passen, und ein Set besteht aus mehreren Dateien mit Abhängigkeiten. Vorschlag: mit Modulen anfangen, Arcade zuletzt.
- **Rechte:** DAT-Dateien nicht mitliefern, bevor die Bedingungen der Projekte geklärt sind.

**Abgrenzung:** Kein Ersatz für RomVault. Das Reparieren und Vervollständigen ganzer Sets bleibt dort.

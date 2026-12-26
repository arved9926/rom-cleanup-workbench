# Mögliche Projekte

Backlog für größere Vorhaben nach der Public Beta. Hier stehen Ideen, keine Zusagen und keine Termine (Ausnahme: P1 ist für 0.60 angekündigt): Wann ein Projekt drankommt, wird laufend entschieden, und die Nummer sagt nichts über die Reihenfolge. Gebaut wird erst, wenn ein Projekt ausdrücklich beschlossen ist und ein eigenes Konzept hat. Bugs und kleine Punkte stehen in der [Merkliste](merkliste.md), ebenso das schon für 0.60 Angekündigte (Container-Image und ARM-Paket, Nr. 189).

| Nr. | Eingetragen | Projekt | Stand |
| --- | --- | --- | --- |
| P1 | 2026-12-20 | [Prüfung gegen DAT-Dateien](#p1-prüfung-gegen-dat-dateien) | auf der Roadmap für 0.60, zuerst nur No-Intro (User 2026-12-21), Konzept fehlt noch |
| P2 | 2026-12-20 | [Karte mit Medien auffüllen, bis sie voll ist](#p2-karte-mit-medien-auffüllen-bis-sie-voll-ist) | Idee |
| P3 | 2026-12-26 | [Testsuite für alle wesentlichen Plattformen](#p3-testsuite-für-alle-wesentlichen-plattformen) | Idee, Konzept fehlt noch |
| P4 | 2026-12-26 | [Spiele in der ganzen Sammlung suchen](#p4-spiele-in-der-ganzen-sammlung-suchen) | Idee |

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

## P2: Karte mit Medien auffüllen, bis sie voll ist

**Worum es geht** (User 2026-12-20): Beim Export für ein Gerät soll das Programm den freien Speicher mit zusätzlichen Informationen und Medien füllen, bis er voll ist.

- **Immer dabei, zählt zum Spiel:** Bewertung, Genre, Jahr, Spieler, Bild und Text (Beschreibung).
- **Alles andere,** etwa Logo, Video, Anleitung und weitere Medien, kommt der Reihe nach dazu, bis die Karte voll ist.

**Wie es heute ist:** Ein Profil kennt eine Höchstgröße in GB und eine feste Auswahl, was übertragen wird. Alle gewählten Medien zählen dabei zum Spiel. Große Videos verdrängen deshalb Spiele: Wer viele Spiele will, muss Videos ganz abwählen, auch wenn am Ende noch Platz bleibt.

**Was es bringt:** Erst kommen alle Spiele, die passen, dann so viele Videos und Anleitungen, wie der Rest der Karte hergibt. Niemand muss vorher ausrechnen, was passt.

**Mögliche Schritte**

1. Spiele mit ihrem festen Teil auswählen, wie heute bei der Höchstgröße.
2. Den Rest des Platzes mit den übrigen Medien füllen, in einer Reihenfolge, die im Profil steht.
3. Der Probelauf zeigt vorher, was mitkommt, etwa „Videos für 800 von 2.000 Spielen“.

**Vorher zu klären**

- **Reihenfolge:** erst eine Art für alle Spiele (alle Logos, dann alle Videos) oder Spiel für Spiel alles? Vorschlag: nach Art, und innerhalb einer Art die bestbewerteten Spiele zuerst.
- **Grenze:** der freie Platz der Karte, die Höchstgröße des Profils oder beides. Vorschlag: was zuerst erreicht ist, mit etwas Reserve für Spielstände.
- **Nächster Export:** Kommen neue Spiele dazu, müssen zusätzliche Medien wieder weichen können. Entfernt wird dabei nur, was das Programm selbst auf die Karte geschrieben hat.
- **Geräte:** Nicht jedes zeigt alles an. Aufgefüllt wird nur, was das Zielsystem auch nutzt.
- **Ohne festes Bild:** Was als „Bild“ zählt, wenn ein Spiel nur eine Boxart oder nur einen Screenshot hat.

## P3: Testsuite für alle wesentlichen Plattformen

**Worum es geht** (User 2026-12-26): Wir machen uns Gedanken zu einer Testsuite, die alle wesentlichen Plattformen abdeckt.

**Anlass:** Auf welchem Gerät und mit welcher muOS-Version der Export geprüft wurde, ist nicht mehr bekannt. Änderungen an der Ordnerstruktur oder den XML-Dateien der Zielsysteme hält der User für unwahrscheinlich; wenn sie kommen, wohl mit einer automatischen Umstellung.

**Vorher zu klären**

- **Was „Plattform“ meint:** die Zielsysteme des Exports (etwa Batocera, muOS, Knulli), die Spielplattformen (etwa nes, psx, mame) oder beides.
- **Was geprüft wird:** nur Ordner, Dateinamen und XML-Dateien am PC, oder auch, ob die Spiele auf dem Gerät starten.
- **Was festgehalten wird:** Vorschlag: je Prüfung auf einem Gerät das Gerät, die Version des Systems und das Datum.

## P4: Spiele in der ganzen Sammlung suchen

**Worum es geht** (User 2026-12-26): Wer in der Übersicht der Sammlung (Collection View) einen Suchbegriff eingibt, etwa „Prince of Persia“, soll eine Liste sehen: wo das Spiel vorkommt und die Spiele selbst.

**Wie es heute ist:** Das Feld heißt dort `Plattformnamen filtern` und findet nur Plattformen nach Name, Hersteller und Ordner. Bei einem Spielnamen bleibt die Liste leer. Spiele findet nur der Filter innerhalb einer geöffneten Plattform; wer nicht weiß, wo ein Spiel liegt, muss jede Plattform einzeln öffnen.

**Was es bringt:** Ein Spiel über alle Plattformen hinweg finden und direkt dorthin springen.

**Mögliche Schritte**

1. Das Feld findet Plattformen wie bisher und dazu Spiele. Jede Plattform mit Treffern steht in der Liste, darunter ihre gefundenen Spiele.
2. `Enter` auf einem Spiel öffnet seine Plattform an dieser Stelle.

**Vorher zu klären**

- **Wonach gesucht wird:** nur im Dateinamen, wie beim Filter einer Plattform, oder auch im Titel aus der `gamelist.xml`. Vorschlag: beides.
- **Welche Spiele:** alle oder nur behaltene. Vorschlag: alle, verworfene wie in der Spieleliste gekennzeichnet.
- **Tempo:** Bei großen Sammlungen muss die Liste beim Tippen flüssig bleiben.
- **Noch nicht gescannte Plattformen:** Dort kennt das Programm keine Spiele; ein Hinweis sollte das sagen.
- **Seite der Golden Copy:** Sie hat dasselbe Feld. Soll es dort genauso suchen?

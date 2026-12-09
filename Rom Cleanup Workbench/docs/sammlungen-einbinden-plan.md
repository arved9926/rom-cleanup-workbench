# Weitere Sammlungen einbinden – Plan

Stand: 2026-12-09, Merkliste 50. alle fünf Abschnitte gebaut (siehe „Stand der Bauabschnitte“); technische Befunde siehe unten.

## Ziel

Eine zweite Sammlung (etwa ein neues ROM-Paket, das auf die NAS kopiert wurde) wird Teil der eigenen Sammlung, **nur in der Datenbank**. Beide Ordner bleiben unangetastet; erst die Golden Copy holt sich aus allen Quellen das jeweils beste Spiel.

Heute holt Ergänzen (`i`) aus einer anderen Sammlung nur Metadaten und Medien. Einbinden holt auch die Spiele.

## Grundregeln

1. **Jede Quelle wird nur gelesen**, die eigene Sammlung wie jede eingebundene.
2. **Eine Datenbank, eine Golden Copy, ein `Targets`**, alles im Game-Repository der Hauptsammlung. Ein eigenes Game-Repository der eingebundenen Sammlung wird ignoriert (siehe Entscheidung 3).
3. **Eine Quelle, die nicht erreichbar ist (NAS aus, Laufwerk fehlt), kostet nichts:** F12 löscht keine Spiele aus der Golden Copy, die von ihr stammen, und die Frage vor F12 nennt die fehlende Quelle.

## Ablauf für den Nutzer

1. **Einstellungen → Sammlungen → Hinzufügen…:** Ordner wählen und einen Kurznamen vergeben (etwa `Paket2`). Die Reihenfolge der Liste ist der Vorrang bei Gleichstand; die Hauptsammlung steht oben.
2. **Scan:** Die neue Sammlung wird gescannt wie die eigene (Prüfsummen, `gamelist.xml`).
3. **Übersicht:** Ordner desselben Systems gehen über die Sammlungen hinweg von selbst in einer Zeile auf, wie heute `sfc` in `snes`; eingerückt darunter steht `Paket2: SFC`. Eine Spalte oder ein Filter zeigt die Herkunft.
4. **Analyse:** Doppel werden über alle Quellen hinweg gesucht, mit denselben Regeln (Region, Version, `delete_tags`, gleicher Inhalt).
   - Gleicher Inhalt: Die Datei der vorrangigen Quelle bleibt.
   - Verschiedene Fassungen: Es entscheiden die Regeln, nicht die Herkunft.
   - Gleichstand: Es entscheidet der Vorrang.
5. **Spielansicht:** Sie nennt die Herkunft (`Paket2: SFC/Spiel.zip`) und die verworfenen Doppel aus der anderen Quelle.
6. **F12:** Die Golden Copy wird aus allen Quellen gebaut. Kollidieren zwei verschiedene Dateien gleichen Namens in einem Ordner, bekommt eine den Namen ihrer Quelle angehängt, wie heute beim Export.
7. **Export und Zielprofile** bleiben, wie sie sind: Sie lesen nur die Golden Copy.

## Metadaten und Medien

- Jedes Spiel bringt die Metadaten seiner Quelle mit.
- Gewinnt eine Datei aus `Paket2`, die eigene hat aber die besseren Metadaten (Beschreibung, Bilder, Videos, Handänderungen `✎`), werden sie zusammengeführt. Es gelten die Regeln des Ergänzens: leere Felder füllen, die längere Beschreibung gewinnt, Handänderungen bleiben.
- Medien werden nur vermerkt; F12 kopiert sie in die Golden Copy.

## Entfernen einer Sammlung

**Einstellungen → Sammlungen → Entfernen:** Nach einer Frage nimmt der nächste F12 ihre Spiele aus der Golden Copy. Wo dann wieder ein Spiel der eigenen Sammlung gewinnt, bekommt es seine Metadaten zurück. An den Quellordnern ändert sich nichts.

## Groß- und Kleinschreibung

Drei Welten mit verschiedenen Regeln:

| Wo | Groß/klein |
| --- | --- |
| NAS (Linux-Dateisystem) | unterscheidet: `SFC` und `sfc` können zwei Ordner sein |
| Windows, auch über SMB auf die NAS | unterscheidet nicht, merkt sich aber die Schreibweise; von zwei solchen Ordnern sieht oder öffnet es nur einen |
| SD-Karte (FAT32/exFAT) | wie Windows |
| Batocera/Knulli intern, `gamelist.xml` auf dem Gerät | unterscheidet: `./game.zip` findet `Game.zip` nicht |

Regeln:

1. **Jede Quelle ist ein eigener Raum.** `Paket2/SFC` und die eigene `sfc` kollidieren nie als Ordner; beide gehen über die Systemerkennung (ohne Groß/klein) in `snes` auf.
2. **Gespeichert wird die echte Schreibweise, verglichen ohne Groß/klein.** Benennt jemand auf der NAS `SFC` in `sfc` um, erkennt der nächste Scan denselben Ordner, statt alles zu löschen und neu einzulesen.
3. **In der Golden Copy gibt es nie zwei Namen, die sich nur im Groß/klein unterscheiden** (Windows und die SD-Karte könnten sie nicht anlegen). Gleicher Inhalt: ein Doppel, das vorrangige bleibt. Anderer Inhalt: Eines bekommt den Namen seiner Quelle angehängt, etwa `zelda (usa) [Paket2].zip`.
4. **`gamelist.xml` immer mit der echten Schreibweise der Datei**, nie mit der des Eintrags aus der Quelle; sonst findet Batocera das Spiel auf dem Gerät nicht.
5. **Zwillinge innerhalb einer Quelle** (`MAME` und `mame` auf der NAS) lassen sich unter Windows nicht verlässlich lesen. Wie bisher nennt ein Hinweis beide Ordner; behoben wird es auf der NAS. Neu: Die Quelle wird trotzdem eingebunden, aber die Zwillingsordner bleiben draußen, bis sie behoben sind, damit nicht je nach Rechner mal der eine, mal der andere gelesen wird.
6. **Ordnernamen am Ziel** kommen weiter aus der Tabelle der Zielsysteme (`snes` für Batocera, `SFC` für Anbernic Linux, `snes` für ES-DE). Wie die Quelle ihren Ordner schreibt, spielt dort keine Rolle.

## Technisch

- **Neue Tabelle `sources`:** Nummer, Name, Pfad, Vorrang, zuletzt gesehen. Datei- und Spieleinträge bekommen die Nummer ihrer Quelle; Pfade gelten relativ zur Quelle. Die eigene Sammlung ist Quelle 1; bestehende Datenbanken werden einmal umgestellt, ohne neuen Scan.
- **Golden-Copy-Stempel** merken sich die Quelle jeder Datei, damit F12 bei einer fehlenden Quelle weiß, was stehen bleiben muss.
- **Ergänzen (`i`)** wird ein Sonderfall: „nur Metadaten einbinden“. Die heutige Funktion bleibt.
- **Terminal-Version:** dasselbe, die Pfade werden getippt.

## Bauabschnitte

1. Datenmodell mit Quellen, Scan einer zweiten Sammlung, Anzeige in der Übersicht (noch ohne Analyse).
2. Doppel und Regeln über die Quellen hinweg; Herkunft in der Spielansicht.
3. Golden Copy aus mehreren Quellen: Namenskollisionen, Groß/klein, Schutz bei fehlender Quelle.
4. Metadaten zusammenführen.
5. Entfernen einer Quelle, Doku, Terminal.

### Stand der Bauabschnitte

- **Abschnitt 1, erledigt 2026-12-09.** Tabelle `sources` (Datenbank-Version 15). Schlüssel der Ordner einer eingebundenen Sammlung: `+Paket2|SFC`, Unterordner `+Paket2|SFC/Hacks`. Abweichend vom Vorschlag unten steht `|` statt `/` hinter dem Namen: `/` bedeutet im Programm schon „Unterordner“, und `|` kann unter Windows kein Ordnername sein. `folder_path` und `folder_key` lösen die Schlüssel in beide Richtungen auf. Die Übersicht zeigt `Paket2: SFC` eingerückt unter `snes`; ein System, das nur die eingebundene Sammlung hat, steht als eigene Zeile und heißt in der Golden Copy wie sein Ordner. Die Ordnernamen jeder Sammlung werden in ihrer eigenen Familie gelesen (`SFC`, `FC` der Standard-Firmware neben `snes`, `nes`). Fenster: Knopf `Sammlungen...` in der Übersicht (hinzufügen, entfernen). Schon mit drin aus Abschnitt 3 und 5: Ist eine Sammlung nicht erreichbar, bleiben ihre Plattformen in der Datenbank und ihre Dateien in der Golden Copy; Entfernen nimmt ihre Plattformen aus der Datenbank, der nächste F12 ihre Spiele aus der Golden Copy.
- **Abschnitt 2, erledigt 2026-12-09.** Sehen die Regeln keinen Unterschied, gewinnt die eigene Sammlung, dann die eingebundenen in ihrer Reihenfolge (`Entry.precedence` in der Sortierung, vor der Ordnertiefe; die Tiefe allein hätte die Sammlung mit dem kürzeren Pfad gewinnen lassen). Gleicher Inhalt: Die Datei der vorrangigen Sammlung bleibt. Die Spielansicht zeigt eine Datei einer eingebundenen Sammlung als `Zelda (USA).sfc  [Paket2: SFC]`, auch wenn beide Sammlungen den Ordner gleich nennen. Befund 2 ist behoben: `collection_root` kennt die eingebundenen Ordner, so finden Spielansicht, `n`, Bearbeiten, Einstellungen je Plattform und Ergänzen die Datenbank der Hauptsammlung.
- **Abschnitt 3, erledigt 2026-12-09.** Behalten beide Sammlungen eine Datei gleichen Namens und anderen Inhalts (bei Gleichstand markieren die Regeln die der eingebundenen; mit `k` bleiben beide), bekommt die der eingebundenen Sammlung deren Namen angehängt: `Zelda (USA) [Paket2].sfc`, in den Regeln wie in der Golden Copy. Vorher hätte die Golden Copy `[+Paket2|SFC]` angehängt, mit einem unter Windows verbotenen Zeichen. Namen in der Golden Copy werden ohne Groß/klein verglichen (Regel 3), die `gamelist.xml` nimmt den Namen der geschriebenen Datei (Regel 4). Die Frage vor F12 nennt eine Sammlung, die nicht erreichbar ist, mit ihrem Ordner (`GoldenPlan.away`). Zwillingsordner einer eingebundenen Sammlung (`MAME` und `mame`) bleiben draußen und stehen im Groß/klein-Hinweis der Übersicht (Regel 5). Nicht gebaut: Regel 2 (eine auf der NAS nur in der Schreibweise umbenannte Plattform wiedererkennen); das gilt heute auch für die eigene Sammlung.
- **Abschnitt 4, erledigt 2026-12-09.** Gewinnt die Datei einer Sammlung über die einer anderen (etwa `Paket2: SFC/Zelda (USA).sfc` über die eigene `snes/Zelda (Japan).sfc`), gibt die verlorene in der Golden Copy ihre Metadaten mit, nach den Regeln des Ergänzens: leere Felder füllen, die längere Beschreibung gewinnt (`LONGER_WINS` aus `workbench_enrich`), Handänderungen `✎` gewinnen. Hat die gewinnende Datei gar keinen Eintrag, übernimmt sie den der verlorenen. Gebaut in `_fill_from_twin` der Golden Copy, das bisher nur gleichnamige Dateien eines anderen Ordners zusammenführte; innerhalb einer Sammlung bleibt es dabei. Die Datenbank ändert sich nicht: F12 führt jedes Mal neu zusammen, darum bekommt nach dem Entfernen einer Sammlung ein wieder gewinnendes eigenes Spiel seine Metadaten von selbst zurück. Die Vereinheitlichung mit dem Ergänzen steht als Merkliste 54.
- **Abschnitt 5, erledigt 2026-12-09.** Entfernen war schon in Abschnitt 1 gebaut. Die Terminal-Version hat denselben Knopf `Sammlungen...` (Ordnerwahl, Kurzname getippt, Entfernen mit Rückfrage). README und Benutzerhandbuch (Deutsch) beschreiben das Einbinden; die übrigen Sprachen folgen mit dem Push.

## Entschieden (2026-12-08)

1. **Vorrang bei Gleichstand:** immer die Hauptsammlung. Die Reihenfolge der übrigen Sammlungen ist die der Liste.
2. **Regeln:** Die eigenen Regeln, vor allem `delete_tags`, gelten für alle Sammlungen. Es gibt keine eigenen Regeln je Sammlung.
3. **Eigenes Game-Repository der eingebundenen Sammlung:** wird ignoriert. Die Sammlung wird gelesen, als hätte sie nie jemand mit der Workbench bearbeitet. Handänderungen daraus zu übernehmen, lässt sich später nachrüsten.
4. **Systeme, die nur die eingebundene Sammlung hat:** Sie kommen ohne Rückfrage dazu. Rückgängig macht man das über „Entfernen einer Sammlung“ (siehe oben).

## Technische Befunde (2026-12-09)

Beim Durchsehen des Codes vor dem Bau; sie bestimmen, wie Bauabschnitt 1 aussehen muss.

1. **Ordner werden überall als `root / Schlüssel` gebildet.** Der Schlüssel eines Ordners in der Datenbank ist sein Pfad relativ zum `roms`-Ordner (`nes`, `famicom/top100`; `folder_key`). Rund 50 Stellen in `workbench_db`, `workbench_golden`, `workbench_enrich`, `workbench_export` und beiden Oberflächen setzen den Pfad so zusammen. Vorschlag: Ordner einer eingebundenen Sammlung bekommen einen Schlüssel mit Vorsilbe, etwa `+Paket2/SFC`, und **eine** Funktion `folder_path(root, key)` löst jeden Schlüssel in seinen Pfad auf (ohne Vorsilbe wie heute `root / key`, mit Vorsilbe über die Tabelle `sources`). Alle Stellen gehen dann über diese Funktion; das ist der größte, aber rein mechanische Teil. Kein `:` im Schlüssel: Unter Windows wäre `root / "Paket2:SFC"` ein anderer Pfad.
2. **`root_of` findet die Datenbank über den Ordner darüber.** Funktionen, die nur einen Plattformordner bekommen (`open_platform`, `load_game_info` …), suchen die Sammlung, indem sie vom Ordner nach oben gehen. Ein Ordner einer eingebundenen Sammlung liegt woanders; diese Funktionen brauchen die Hauptsammlung ausdrücklich als Argument.
3. **`forget_missing` verwirft Plattformen, deren Ordner fehlt**, mit ihren Handänderungen. Geschützt ist heute nur der Fall, dass der ganze `roms`-Ordner fehlt. Für jede eingebundene Sammlung braucht es denselben Schutz: Ist ihr Ordner nicht erreichbar, bleiben ihre Plattformen stehen (Grundregel 3).
4. **Die Golden Copy löscht, was kein Spiel mehr liefert.** Dieselbe Prüfung muss vor F12 laufen: Fehlt eine Quelle, bleiben ihre Dateien in der Golden Copy, und die Frage nennt sie.
5. **Was sich schon fügt:** Ordner desselben Systems gehen heute von selbst zusammen (`join_systems`), Doppel werden über alle Ordner eines Systems gesucht, und gleichnamige verschiedene Dateien bekommen in der Golden Copy den Namen ihres Ordners angehängt (`Adventure Island 2 [Featured Games].gb`). Sobald Schlüssel und Pfade aufgelöst werden, tragen diese Teile die eingebundenen Sammlungen ohne eigene Logik.

Reihenfolge daraus: zuerst `folder_path` einführen und alle Stellen umstellen, ohne dass sich etwas ändert (die ganze Testreihe bleibt grün); dann die Tabelle `sources`, die Einstellungen und der Schutz bei fehlender Quelle (Befunde 3 und 4) in einem Schritt, damit es nie einen Stand gibt, in dem eine fehlende Quelle Daten kostet.

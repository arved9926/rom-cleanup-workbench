# Weitere Sammlungen einbinden – Plan

Stand: 2026-12-08, Merkliste 50. Noch nicht gebaut.

## Ziel

Eine zweite Sammlung (etwa ein neues ROM-Paket, das auf die NAS kopiert wurde) wird Teil der eigenen Sammlung, **nur in der Datenbank**. Beide Ordner bleiben unangetastet; erst die Golden Copy holt sich aus allen Quellen das jeweils beste Spiel.

Heute holt Ergänzen (`i`) aus einer anderen Sammlung nur Metadaten und Medien. Einbinden holt auch die Spiele.

## Grundregeln

1. **Jede Quelle wird nur gelesen**, die eigene Sammlung wie jede eingebundene.
2. **Eine Datenbank, eine Golden Copy, ein `Targets`**, alles im Game-Repository der Hauptsammlung. Ein eigenes Game-Repository der eingebundenen Sammlung wird nicht benutzt (siehe offene Frage 3).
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

## Entschieden (2026-12-08)

1. **Vorrang bei Gleichstand:** immer die Hauptsammlung. Die Reihenfolge der übrigen Sammlungen ist die der Liste.
2. **Regeln:** Die eigenen Regeln, vor allem `delete_tags`, gelten für alle Sammlungen. Es gibt keine eigenen Regeln je Sammlung.
4. **Systeme, die nur die eingebundene Sammlung hat:** Sie kommen ohne Rückfrage dazu. Rückgängig macht man das über „Entfernen einer Sammlung“ (siehe oben).

## Noch offen

3. **Eigenes Game-Repository der eingebundenen Sammlung:** Bringt die neue Sammlung schon ein eigenes Game-Repository mit (eine Datenbank aus einer anderen Workbench, mit Handänderungen `✎` oder ausgeschlossenen Spielen), dann wird es entweder ignoriert, oder seine Handänderungen werden einmal übernommen (nur gelesen). Das betrifft nur Sammlungen, die schon jemand mit der Workbench bearbeitet hat. Eine Sammlung ohne eigenes Game-Repository betrifft es nicht.

# Konzept: Profile für die Targets

Stand: 2026-12-04, besprochen, noch nicht gebaut (Merkliste Punkt 8).

## Ziel

Für ein Zielgerät (Knulli/Batocera, Anbernic Linux, Anbernic Android) lassen sich mehrere Profile einrichten. Jedes Profil wählt Spiele aus der **Golden Copy** aus und legt sie in einen eigenen Ordner, den man aufs Gerät kopiert. Beispiele für ein Anbernic-Linux-Gerät:

| Profil | Auswahl |
| --- | --- |
| Action-Adventure | nur die Genres Action und Adventure |
| Bis 1999 | alle Plattformen, deren Konsole vor 2000 erschien |
| 32 GB | nur bestimmte Plattformen, nach Bewertung geordnet, so viele, wie in 32 GB passen |

## Entscheidungen (2026-12-04)

| Frage | Entscheidung |
| --- | --- |
| Grundlage | die Golden Copy (Spiele, `gamelist.xml`, Medien in `Media`) |
| Jahr bei „vor 2000“ | das Erscheinungsjahr der **Konsole** (aus dem Katalog, `workbench_platforms`); ganze Plattformen |
| Spiele ohne Angabe | bleiben **draußen**: ein Genre-Filter nimmt nur Spiele mit passendem Genre; beim Auffüllen bis zu einer Größe kommen Spiele ohne Bewertung zuletzt |
| Ablage | `Targets/<Gerät>/<Profil>/…`, etwa `Targets/Anbernic Linux/Action-Adventure/Roms/SFC/…` |
| Anlegen und Ändern | im Programm, mit einem Formular beim Export; gespeichert in der Datenbank des Game-Repositorys |

## Ein Profil

- Name (wird zum Ordnernamen) und Zielgerät
- Plattformen: alle oder eine Auswahl
- Konsolen-Jahre: von – bis (z. B. bis 1999)
- Genres: alle oder eine Auswahl (aus den Genres der Golden Copy; Recalbox-Genre-Nummern und Genre-Text)
- Höchstgröße: keine oder z. B. 32 GB
- Reihenfolge beim Auffüllen: nach Bewertung (beste zuerst), dann nach Name
- Alle Bedingungen gelten zusammen (und).

## Ablauf

1. `b` (Exportieren) fragt nach dem Zielgerät, dann nach dem Profil: ein bestehendes, „Ganze Golden Copy“ (wie heute) oder „Neues Profil…“.
2. Der Probelauf nennt je Plattform, wie viele Spiele das Profil auswählt, die Größe und was wegen der Höchstgröße nicht mehr passt.
3. Kopiert wird wie beim Export heute: in der Form des Geräts (Ordnernamen, Bilder, `gamelist.xml`), nur die ausgewählten Spiele mit ihren Medien; ein weiterer Lauf kopiert nur, was neu oder geändert ist, und entfernt, was das Profil nicht mehr auswählt (nur eigene Dateien, wie bei der Golden Copy).

## Offen

- Wie genau die Genres zusammengefasst werden (Recalbox-Hauptgenre wie „Action“ mit allen Untergenres?).
- Ob eine Bewertung von 0 als „keine Bewertung“ zählt.
- Ob Profile auch Spiele ausschließen können (z. B. „ohne Sport“).

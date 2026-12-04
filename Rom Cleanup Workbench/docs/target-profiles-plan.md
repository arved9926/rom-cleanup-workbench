# Konzept: Profile für die Targets

Stand: 2026-12-04, besprochen, noch nicht gebaut (Merkliste Punkt 8, nach 9 bis 11: erst die Golden-Copy-Seite, dann die Profile darauf).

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
| Anlegen und Ändern | im Programm, **auf der Golden-Copy-Seite** (`g` in der Übersicht), mit einem Formular; gespeichert in der Datenbank des Game-Repositorys (geändert 2026-12-04, vorher: beim Export) |
| Bewertung 0 | gilt als **keine Bewertung** (kommt beim Auffüllen zuletzt) |
| Ausschließen | gibt es nicht: ein Profil nennt nur positiv, was hineinkommt |
| Genres | nach der Genre-Liste von Recalbox, wie unten vorgeschlagen (2026-12-04) |

## Ein Profil

- Name (wird zum Ordnernamen) und Zielgerät
- Plattformen: alle oder eine Auswahl
- Konsolen-Jahre: von – bis (z. B. bis 1999)
- Genres: alle oder eine Auswahl (siehe „Genres“)
- Höchstgröße: keine oder z. B. 32 GB
- Reihenfolge beim Auffüllen: nach Bewertung (beste zuerst), dann nach Name
- Alle Bedingungen gelten zusammen (und).

## Die Golden-Copy-Seite mit Profilen

Die Profile leben auf der Golden-Copy-Seite (`g` in der Übersicht, gelb, eine Zeile je Ordner der Golden Copy):

- Oben eine Auswahl **Profil**: „Ganze Golden Copy“ (wie heute) oder eines der Profile. Daneben die Knöpfe `Neu...`, `Bearbeiten...`, `Löschen` und `Exportieren...`; Tasten `p` (nächstes Profil), `Einfg`/`+` neu, `e` bearbeiten, `Entf` löschen (nach einer Frage), `b` exportieren.
- Ist ein Profil gewählt, zeigt die Tabelle, was es auswählt: je Ordner die ausgewählten Spiele, ihre Größe und ihre Medien; Ordner, aus denen es nichts nimmt, sind grau. Die Summenzeile nennt die Größe gegen die Höchstgröße (etwa `31,8 von 32 GB`). So sieht man vor dem Export, was das Profil ergibt.
- `Enter` auf einem Ordner zeigt dessen Dateien; mit gewähltem Profil sind die Spiele, die das Profil nicht nimmt, grau, mit dem Grund (Genre, Jahr der Konsole, passt nicht mehr in die Größe).
- `Neu...`/`Bearbeiten...` öffnen das Formular des Profils an Stelle der Tabelle: Name, Zielgerät, Plattformen (Haken je Ordner der Golden Copy), Konsolen-Jahre von–bis, Genres (Baum, siehe unten), Höchstgröße; `Speichern` oder `Abbrechen`.
- `b` auf der Golden-Copy-Seite exportiert das gewählte Profil (mit „Ganze Golden Copy“ wie bisher); `b` in der Übersicht bleibt der Export der ganzen Golden Copy.

## Ablauf eines Exports

1. `b` auf der Golden-Copy-Seite exportiert das gewählte Profil in sein Zielgerät; das Zielgerät steht im Profil.
2. Der Probelauf nennt je Plattform, wie viele Spiele das Profil auswählt, die Größe und was wegen der Höchstgröße nicht mehr passt.
3. Kopiert wird wie beim Export heute: in der Form des Geräts (Ordnernamen, Bilder, `gamelist.xml`), nur die ausgewählten Spiele mit ihren Medien; ein weiterer Lauf kopiert nur, was neu oder geändert ist, und entfernt, was das Profil nicht mehr auswählt (nur eigene Dateien, wie bei der Golden Copy).

## Genres (Vorschlag, 2026-12-04)

Grundlage ist die Genre-Liste von Recalbox, die das Programm schon kennt (`workbench_genres.py`): 17 Hauptgenres mit Untergenres, etwa Action (Plattform, Shoot'em up, Beat'em up, Kampf …), Abenteuer, Rollenspiel, Simulation, Strategie, Sport (Rennen, Sportsimulation …), Flipper, Brettspiel, Gelegenheitsspiel, Puzzle und Logik, Party, Quiz, Casino, Sammlung, Lernspiel.

- **Auswahl im Formular als Baum:** Ein Haken beim Hauptgenre nimmt alle seine Untergenres mit; einzelne Untergenres lassen sich auch allein wählen (etwa nur „Rennen“ aus Sport). Neben jedem Eintrag steht, wie viele Spiele der Golden Copy (der gewählten Plattformen) dazu gehören, und unten „ohne Genre: N“, damit man sieht, wie viel die Auswahl erfasst.
- **Genre eines Spiels:** zuerst die Nummer `<genreid>` aus der `gamelist.xml`. Fehlt sie, der Genre-Text (`<genre>`): Er wird mit den Namen der Recalbox-Liste in allen sechs Sprachen und üblichen Scraper-Schreibweisen verglichen (Groß- und Kleinschreibung egal; „Shoot'em Up“, „Shmup“, „Platform“, „Role Playing Game“, „Fighting“, „Racing“ …). Nennt der Text mehrere Genres („Action / Platform“), zählt das genaueste, das passt (Untergenre vor Hauptgenre).
- **Kein erkennbares Genre:** Das Spiel hat keines und bleibt bei einer Genre-Auswahl draußen (Entscheidung oben). Ohne Genre-Auswahl kommen alle Spiele in Frage.
- Die Zuordnung von Text zu Genre steht in einer Tabelle im Programm, die sich leicht erweitern lässt; der Gamelist-Bericht (`g`) nennt Genre-Texte, die das Programm nicht zuordnen konnte.

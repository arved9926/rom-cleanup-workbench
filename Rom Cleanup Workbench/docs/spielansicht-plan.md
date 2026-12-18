# Spielansicht: Kurzkonzept

Stand 2026-12-18, Merkliste 165. Vorschlag, noch nichts gebaut.

## Worum es geht

Heute ist die Spielansicht ein langer Text: Dateien, Angaben, und die Medien nur als Pfade. Bilder zeigt das Programm nirgends. Ob das Boxart zum Spiel passt, sieht man erst auf dem Gerät. Die neue Ansicht soll auf einen Blick beantworten:

- Ist es das richtige Spiel, und passen Bild und Beschreibung dazu?
- Was fehlt noch?
- Woher kommt was?

## Bildschirmaufbau

![Entwurf der neuen Spielansicht](spielansicht-entwurf.png)

*Entwurf mit einem erfundenen Spiel, kein Bildschirmfoto.*

## Die Bereiche

| Bereich | Inhalt |
| --- | --- |
| Links oben | das gewählte Medium groß, beim Öffnen das Boxart; gibt es keins, der Screenshot, sonst das nächste vorhandene Bild |
| Links unten | Kacheln: Boxart, Screenshot, Logo, Video und Anleitung stehen immer da, weitere (Modul, Karte, Fanart) nur, wenn es sie gibt |
| Rechts oben | Name, Datei, Sterne und die wichtigsten Angaben in zwei Spalten; leere Angaben bleiben weg |
| Rechts Mitte | die Beschreibung, darunter `Es fehlt` |
| Rechts unten | die Dateien des Spiels und die Herkunft; seltene Angaben (Spielzeit, Id, weitere Felder) stehen darunter und sind durch Rollen erreichbar |
| Fußzeile | `Bearbeiten...`, `Bei ScreenScraper suchen...`, `Ordner öffnen`, voriges und nächstes Spiel |

## So verhält sie sich

- **Überall gleich:** dieselbe Ansicht in der Sammlung und in der Golden Copy. In der Golden Copy bleibt die Leiste gelb.
- **Medien:** `←` und `→` oder ein Klick wählen die Kachel. `Enter` oder ein Doppelklick öffnet das Medium im Programm, das Windows oder Linux dafür vorsieht. `Enter` schließt die Ansicht dann nicht mehr, das macht `Esc`.
- **Blättern:** `Bild↑` und `Bild↓` zeigen das vorige und nächste Spiel der Liste, in ihrer Reihenfolge und mit ihrem Filter. So lässt sich eine Plattform nach dem Scrapen schnell durchsehen.
- **Es fehlt:** gezählt wird, was in den Einstellungen unter `ScreenScraper...` als Lücke gewählt ist. Andere leere Kacheln bleiben grau, ohne Hinweis.
- **Herkunft:** `⇐` und `✎` bleiben an den Angaben. Eine Zeile nennt die Quelle.
- **Kleines Fenster:** Die Bilder werden kleiner, die rechte Seite rollt.

## Grenzen

- **Video und Anleitung** zeigt das Programm nicht selbst, es öffnet sie. Abspielen und PDF-Seiten anzeigen bräuchte große Zusatzpakete.
- **Bildformate:** Das Fenster selbst kann PNG und GIF. JPG und WebP brauchen Pillow; es steckt in den Paketen. Wer ohne Pillow aus dem Quelltext startet, sieht dort nur den Namen der Datei.
- **Tempo:** Bilder werden im Hintergrund geladen, damit das Blättern auf der NAS nicht hängt.
- **Terminal-Version:** gleiche Reihenfolge, `Es fehlt` und Blättern, aber keine Bilder. Medien stehen als Liste da.

## Bauabschnitte

| Nr. | Inhalt |
| --- | --- |
| 1 | neuer Aufbau mit Angaben, Beschreibung, `Es fehlt` und Dateien, für Sammlung und Golden Copy |
| 2 | Bilder und Kacheln, Öffnen von Video und Anleitung |
| 3 | Blättern, Terminal-Version, Texte in sechs Sprachen, Handbuch |

Am besten nach der ScreenScraper-Anbindung, denn beides ändert dieselbe Ansicht.

## Zu entscheiden

1. `Enter` öffnet das Medium statt die Ansicht zu schließen. Vorschlag: ja.
2. `Bild↑` und `Bild↓` blättern zum nächsten Spiel statt im Text zu rollen. Vorschlag: ja, rollen geht mit `↑`, `↓` und dem Mausrad.
3. Die verworfenen Versionen auch in der Golden Copy zeigen; heute steht dort nur die eine Datei. Vorschlag: ja.

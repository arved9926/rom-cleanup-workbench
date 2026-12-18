# ScreenScraper anbinden – Konzept

Stand: 2026-12-18, Merkliste 163. Die Grundfragen sind am 2026-12-18 entschieden. Der Entwicklerzugang ist da. Alle sechs Bauabschnitte sind fertig, im Fenster und in der Terminal-Version: die Einstellungen, der Knopf `Scrapen...`, die Suche nach Namen und das Verwerfen. Veröffentlicht ist es noch nicht; Handbuch und README gibt es bisher auf Deutsch.

## Ziel

Das Programm holt fehlende Beschreibungen, Angaben und Medien selbst von ScreenScraper.fr. Bisher braucht es dafür ein zweites Werkzeug (ARRM, Skraper).

ScreenScraper kommt **zuletzt**: Erst gilt, was die eigenen und die eingebundenen Sammlungen hergeben. Abgefragt wird nur, was danach noch fehlt.

## Was als Lücke gilt

Das legt der Nutzer in den Einstellungen fest: Er wählt an, welche Angaben und Medien ScreenScraper füllen soll. Fehlt einem Spiel eine davon, wird es abgefragt, und geholt wird nur, was angewählt ist **und** fehlt.

| Vorgabe | Angaben | Medien |
| --- | --- | --- |
| an | Beschreibung, Bewertung, Spielerzahl, Publisher, Erscheinungsjahr | Boxart, Video |
| aus, aber wählbar | Entwickler, Genre | Screenshot, Logo, Anleitung |

## Grundregeln

1. **Nur auf Wunsch.** Das Programm fragt ScreenScraper nie von selbst, auch nicht bei `F12` oder beim Scan.
2. **Nur Lücken.** Nichts wird überschrieben, auch keine kürzere Beschreibung. Handänderungen (`e`) gehen immer vor.
3. **Nur behaltene Spiele.** Verworfene Versionen werden nicht abgefragt.
4. **Jeder mit seinem eigenen Konto.** So steht es im Antrag, und nur so gelten die Quoten des Nutzers.
5. **Jede Antwort wird gemerkt**, auch „nicht gefunden“. Ein Spiel wird nicht zweimal gefragt.
6. **Die Sammlung bleibt unberührt.** Angaben gehen in die Datenbank, Medien ins Game-Repository, `F12` bringt beides in die Golden Copy.

## Ablauf für den Nutzer

1. **Einmalig: Einstellungen → `ScreenScraper...`.** Benutzername und Passwort eingeben, `Verbindung prüfen`. Das Programm zeigt, was das Konto heute noch erlaubt. Dazu: bevorzugte Sprachen für die Beschreibung und die Auswahl, welche Angaben und Medien gefüllt werden.
2. **Seite der Golden Copy (`g`): Knopf `Scrapen...`.** Er gilt für die gewählte Plattform oder für alle.
3. **Die Frage vorher** nennt die Zahl der Spiele je Plattform, was ihnen fehlt, wie viele Abfragen das etwa kostet und wie viele heute noch frei sind. Die Frage selbst schickt noch keine Spiele ab.
4. **Der Lauf** zeigt Fortschritt und Restzeit und lässt sich jederzeit anhalten. Was bis dahin geholt ist, bleibt.
5. **Ist das Tageskontingent verbraucht,** hält der Lauf sauber an. Am nächsten Tag macht derselbe Knopf dort weiter.
6. **Der Bericht** nennt gefüllte Spiele, geholte Medien und die Spiele, die ScreenScraper nicht kennt. Danach steht die Golden Copy auf `veraltet`, und `F12` übernimmt das Neue.

**Einzelnes Spiel:** In der Spielansicht sucht `Bei ScreenScraper suchen...` nach dem Namen und zeigt die Treffer zur Auswahl. Das ist der Weg für Spiele, die über die Datei nicht gefunden werden oder falsch erkannt wurden:

- Eine Suche kostet eine Abfrage, dazu kommt eine je Medium. Unter der Trefferliste steht, was das gewählte Spiel füllen würde, und seine Beschreibung.
- Gefüllt wird auch hier nur, was fehlt und in den Einstellungen angewählt ist. Hat das Spiel schon etwas von einem **anderen** ScreenScraper-Spiel, wird das ersetzt. Schlägt das Laden fehl, bleibt alles, wie es war.
- Die Auswahl wird als Antwort zur Datei gemerkt, wenn deren Prüfsumme schon bekannt ist. Ein späterer Lauf fragt dann nicht noch einmal.

**Zurücknehmen:** `Alles von ScreenScraper verwerfen...` steht in den Einstellungen unter `ScreenScraper...`. Es entfernt nach einer Frage alle Angaben und Medien von dort, auch die Kennzeichnung als `notgame`, und löscht die heruntergeladenen Dateien. Die gemerkten Antworten bleiben: Ein neuer Lauf kostet dann nur noch die Medien.

In der Spielansicht tragen geholte Felder wie heute das `⇐`; die graue Zeile nennt `ScreenScraper` als Quelle.

## Wie ein Spiel erkannt wird

| Schritt | Abfrage | Übernahme |
| --- | --- | --- |
| 1. Inhalt | `jeuInfos` mit Prüfsummen, Größe, System und Dateiname | von selbst |
| 2. Name | `jeuRecherche` (bis zu 30 Treffer) | nur nach Auswahl von Hand |

- **Prüfsummen:** ScreenScraper will CRC32, MD5 oder SHA-1, am liebsten alle drei, und immer die Größe. Wir speichern nur SHA-256. Die drei anderen werden erst berechnet, wenn ein Spiel abgefragt wird, und dann gemerkt. Der normale Scan wird dadurch nicht langsamer.
- **ZIP:** Meist liegt genau eine Datei darin. **Geprüft 2026-12-18:** Bei Konsolen zählt der Inhalt. Die Prüfsumme der ZIP-Datei selbst kennt ScreenScraper nur manchmal. Bei Arcade wird die ZIP-Datei über ihren Namen gefunden, auch wenn die Prüfsumme unbekannt ist. ScreenScraper selbst empfiehlt immer die Prüfsumme der ZIP-Datei. Wir fragen bei Konsolen zuerst nach dem Inhalt und nur ohne sicheren Treffer noch nach der ZIP-Datei, bei Arcade gleich nach der ZIP-Datei.
- **Passt die Antwort?** Schritt 1 kann auch über den Dateinamen treffen, und das oft falsch: Aus „x.zip“ wurde in der Prüfung ein Spiel namens „X“. Stimmt keine der zurückgelieferten Prüfsummen, zählt der Treffer nur, wenn auch der Name nach unseren Regeln passt. Sonst kommt das Spiel in den Bericht.
- **`notgame` (kein Spiel):** ScreenScraper kennzeichnet so etwa Testmodule und Demos. Das steht erst in der Antwort zu jeder Datei, also **während des Scrapens**. Die Frage vorher kann es nicht wissen: Ein Testlauf müsste jedes Spiel schon abfragen und würde das Kontingent verbrauchen. Das gilt **nur, wenn die Prüfsumme passt**: Auch unbekannte Dateien kommen manchmal als `notgame` zurück, und die dürfen nicht verworfen werden. Für solche Dateien werden keine Medien geladen, und der Bericht führt sie eigens auf. Sie gelten wie heute bei Skraper als verworfen, mit dem Grund „Kein Spiel laut Scraper“, und fallen beim nächsten `F12` aus der Golden Copy. `k` holt einzelne zurück, BIOS-Dateien bleiben immer.
- **Systeme:** Jedes System hat dort eine Nummer (`systemesListe`, 250 Systeme). Zu vielen nennt die Liste auch die Ordnernamen von Recalbox und RetroPie. Wir brauchen eine feste Zuordnung zu unseren Standardnamen in `workbench_platforms.py`. Plattformen ohne Nummer (`ports`, `collections`) bleiben außen vor.

## Was übernommen wird

| ScreenScraper | bei uns | Hinweis |
| --- | --- | --- |
| `synopsis` | `description` | erste vorhandene Sprache aus der Liste des Nutzers, Vorgabe: Sprache des Programms, dann Englisch |
| `note` (0–20) | `rating` (0–1) | geteilt durch 20 |
| `dates` | `release_date` | nach der Region der Datei, sonst die früheste; ist nur das Jahr bekannt, gilt der 1. Januar |
| `developpeur`, `editeur`, `joueurs` | `developer`, `publisher`, `players` | |
| `genres` | `genre` | eigene Nummern, nicht die `genreid` von Recalbox (siehe `workbench_genres.py`); wir nehmen nur den Text |
| `noms` | nur gemerkt, in `scraper_answers` | alle Namen mit ihrer Region; der eigene Name bleibt, die Verwendung ist noch offen |
| Screenshot | `image` | nur, wenn das Spiel noch kein solches Bild hat |
| Schachtel 2D | `boxart` | nach der Region der Datei; hat das Spiel gar kein Bild, dient dieselbe Datei auch als `image` |
| Logo (`wheel`) | `wheel` | |
| Video | `video` | es gibt das Original und eine kleinere Fassung (`video-normalized`); genommen wird die kleinere |
| Anleitung | `manual` | große PDF-Dateien |

Was davon geholt wird, bestimmt die Auswahl unter „Was als Lücke gilt“.

**Boxart auch als `image`:** Batocera und Knulli zeigen das Feld `image`, und auch das Zielprofil („mit Bild“) und die Spalte `vollständig` zählen eine Boxart allein nicht als Bild. Ohne diese Regel blieben Spiele ohne jedes Bild dort trotz Boxart leer. Die Datei wird nur einmal gespeichert.

## Zugangsdaten

**Die Entwickler-Zugangsdaten** (`devid`, `devpassword`) gehören zum Programm, nicht zum Nutzer. Unser Quelltext ist öffentlich, deshalb:

- Sie stehen **nie im Git**. Der Bau der Pakete liest sie aus einer Datei außerhalb des Repositorys, die die Umgebungsvariable `ROM_CLEANUP_WORKBENCH_SCREENSCRAPER` nennt, und übernimmt daraus nur `devid` und `devpassword`. Seit 0.50.1 stecken sie im Programm selbst und nicht als Text (`installer/developer_access.py`); in 0.50 lagen sie als Textdatei im Paket.
- Auch in den fertigen Paketen sind sie nicht wirklich geheim, denn wer sucht, findet sie. ScreenScraper ist mit diesem Weg ausdrücklich einverstanden.
- Wer das Programm aus dem Quelltext startet, hat die Funktion nicht, es sei denn, dieselbe Umgebungsvariable nennt eine Datei mit eigenen Zugangsdaten.

**Das Passwort des Nutzers:**

- Unter Windows verschlüsselt mit den Mitteln des Systems (DPAPI), unter Linux in einer Datei, die nur der Nutzer lesen darf.
- Im Einstellungsordner des Nutzers, **nie** im Game-Repository (liegt oft auf dem NAS) und nie in `redundanz_config.json`.

ScreenScraper erwartet alle Zugangsdaten in der Adresse der Abfrage. Adressen dürfen deshalb nie in Meldungen, Protokollen oder Fehlertexten erscheinen, und es gibt nur `https`. Medien-Adressen aus den Antworten werden ohne Zugangsdaten gespeichert.

## Quoten und Fehler

Die Grenzen hängen vom Konto ab und kommen mit den Antworten (`maxthreads`, `maxrequestspermin`, `maxrequestsperday`, `maxrequestskoperday`). Das Programm rechnet damit und rät nicht. Feste Zahlen nennt die API-Seite keine.

**Geprüft 2026-12-18 mit einem normalen Konto:** 20.000 Abfragen am Tag, davon höchstens 2.000 für unbekannte Spiele, eine Abfrage zur Zeit, Medien mit 128 KB/s. **Jedes geladene Medium zählt als Abfrage.** Ein Spiel mit Boxart und Video kostet also drei. Die meisten Antworten kamen nach 1 bis 7 Sekunden, bei `notgame` dauerte es manchmal über 70. Der Zähler des Servers hinkt um einige Abfragen nach, deshalb zählt das Programm selbst mit.

Die Dauer bestimmen die Videos: Das Original hat im Mittel 4,6 MB (etwa 36 Sekunden), die kleinere Fassung 1,9 MB (etwa 15 Sekunden).

Es gibt eine eigene Grenze für **nicht gefundene** Spiele. Das kann die engere Stelle sein, weil gerade Hacks oft ohne Angaben sind. Deshalb kommen Spiele mit Region im Namen zuerst und erkennbare Hacks zuletzt.

| Antwort | Verhalten |
| --- | --- |
| 404 nicht gefunden | merken, weiter; nur wenn die Meldung wirklich von ScreenScraper stammt |
| 429 zu schnell | langsamer werden, erneut versuchen |
| 430 Tageskontingent verbraucht | anhalten, morgen weiter |
| 431 zu viele unbekannte Spiele | anhalten, morgen weiter |
| 401 Server überlastet | anhalten, später erneut |
| 403 Entwickler-Zugang falsch | anhalten, Hinweis auf eine neue Programmversion |
| 403 Benutzerdaten falsch | anhalten, Konto prüfen; es gilt der Benutzername, nicht die E-Mail-Adresse |
| 423 API geschlossen | anhalten, später erneut |
| 426 Programm gesperrt | anhalten, nicht wieder versuchen, Hinweis auf eine neue Version |
| kein Netz, Serverfehler | nach 5 Sekunden noch einmal versuchen; antwortet der Server sonst noch, dieses Spiel überspringen, sonst anhalten; nichts als „nicht gefunden“ merken |
| unverständliche Antwort | Spiel überspringen und im Bericht nennen; nach drei solchen Spielen nacheinander anhalten |

Erlaubt das Konto mehrere Abfragen gleichzeitig, nutzt das Programm sie, höchstens vier. Mit dem echten ScreenScraper ließ sich das nicht prüfen, weil das Konto nur eine zur Zeit erlaubt; die Tests prüfen es am nachgestellten Server.

## Technisch

ScreenScraper wird behandelt wie eine Sammlung, die `Nur Informationen und Medien` gibt. Vieles gibt es dafür schon:

- **Füllen:** `Collection.enrich` (`workbench_db.py`) füllt Felder und merkt sich die Herkunft, hier `ScreenScraper/<System>/<Spielnummer>`.
- **Zurücknehmen:** `discard_enrichment` entfernt alles aus einer Quelle wieder. Damit geht `Alles von ScreenScraper verwerfen` ohne neue Logik.
- **Medien:** direkt nach `Game-Repository/Donor Media/ScreenScraper/<System>/`, mit der Herkunft `donor`. Benannt nach der Spielnummer, damit mehrere Versionen eines Spiels dieselbe Datei nutzen und sie nur einmal geladen wird. `F12` kopiert sie von dort.

Neu:

- **`workbench_scrape_run.py`**: Konto, Auswahl, Suche nach Lücken, der Lauf über viele Spiele und der Bericht, die Suche nach Namen und das Verwerfen.
- **`workbench_scrape.py`**: Zuordnung der Systeme, Prüfung, ob eine Antwort zur Datei passt, Übersetzung in unsere Felder und Füllen der Lücken.
- **`workbench_screenscraper.py`**: Abfragen, Quoten und Fehler. Nur Standardbibliothek (`urllib`, `json`), keine neue Abhängigkeit. Es ist das erste Modul, das ins Internet geht; alle Netzzugriffe bleiben in dieser einen Datei.
- **Tabelle `scraper_checksums`**: SHA-256 → CRC32, MD5, SHA-1, Größe.
- **Tabelle `scraper_answers`**: Inhalt und System → Spielnummer oder „nicht gefunden“, Datum und die ganze Antwort mit allen Namen (ohne Zugangsdaten und ohne die Liste aller bekannten ROMs). So lassen sich die Felder später neu übersetzen, ohne noch einmal zu fragen. „Nicht gefunden“ gilt 90 Tage, dann darf erneut gefragt werden.
- Beide Tabellen entstehen erst bei der ersten Abfrage. Bis dahin bleibt die Datenbank, wie sie ist, und Version 0.45 kann sie weiter öffnen.
- **Medien** werden erst unter einem vorläufigen Namen geladen und dann umbenannt. Geprüft wird, ob wirklich ein Bild oder Video ankam; `NOMEDIA` ist Text.
- **Datenbank:** je Spiel eine kurze Transaktion, kein Schreiben während einer Abfrage.
- **Paket:** Für `https` gelten die Zertifikate des Systems. Windows stellt sie bereit; unter Linux sucht das Programm sie an den Stellen der üblichen Distributionen, nicht nur dort, wo Ubuntu sie ablegt.

**Tests** laufen gegen einen kleinen nachgestellten Server auf dem eigenen Rechner, nie gegen ScreenScraper.

## Bauabschnitte

| Nr. | Inhalt | Braucht Zugangsdaten |
| --- | --- | --- |
| 1 | Abfragemodul mit Quoten und Fehlern, Prüfsummen, Tabellen, nachgestellter Server – **gebaut 2026-12-18** | nein |
| 2 | Zuordnung der Systeme, Übersetzung der Felder, Laden der Medien, zweite Abfrage bei ZIP-Dateien | ja; **gebaut 2026-12-18**, an Kopien von acht Spielen mit dem echten ScreenScraper geprüft |
| 3 | **Prüfung an ScreenScraper mit etwa 20 Spielen:** ZIP-Frage, Antwortformat, Wortlaut der Fehler, Zählweise der Quote – **erledigt 2026-12-18** | **ja** |
| 4 | Einstellungen mit Konto und Auswahl, `Scrapen...` im Fenster, Bericht – **gebaut 2026-12-18**, im Fenster mit kopierten Spielen und dem echten ScreenScraper geprüft | ja |
| 5 | Suche nach Namen in der Spielansicht, `Alles von ScreenScraper verwerfen` – **gebaut 2026-12-18**, im Fenster mit kopierten Spielen und dem echten ScreenScraper geprüft | ja |
| 6 | Terminal-Version, mehrere Abfragen gleichzeitig, Handbuch und README auf Deutsch, Testpakete mit Entwickler-Zugang – **gebaut 2026-12-18**; tar.gz und AppImage in der Terminal-Version mit dem echten ScreenScraper geprüft | ja |

Handbuch, README und Tutorial beschreiben es in allen sechs Sprachen; es erscheint mit v0.50.

## Nicht vorgesehen

- **Zurückmelden an ScreenScraper** (`botNote`, `botProposition`): Bewertungen oder Bilder hochzuladen wäre möglich, ist aber ein eigenes Thema.
- **Automatisch abfragen** bei Scan oder `F12`.
- **Vorhandene Bilder durch bessere ersetzen.**

## Nutzungsregeln

- Nur in vollständig kostenlosen, verteilten Programmen. Das trifft zu.
- Die Website stellt ihre Inhalte unter **CC BY-NC-SA 4.0**. Ob das genauso für Daten aus der API gilt, steht dort nicht ausdrücklich; wir behandeln sie so: ScreenScraper wird in den Credits, in der Spielansicht und im Handbuch genannt.
- Für die Übungssammlung und für Bilder im Handbuch wird nichts von ScreenScraper verwendet.

## Entscheidungen (2026-12-18)

| Nr. | Frage | Entscheidung |
| --- | --- | --- |
| 1 | Wo steht der Knopf? | Seite der Golden Copy, weil dort nur behaltene Spiele stehen und `F12` direkt folgt |
| 2 | Was gilt als Lücke? | Legt der Nutzer in den Einstellungen fest |
| 3 | Welche Sprache hat die Beschreibung? | Sprache des Programms, dann Englisch |
| 4 | Was ist voreingestellt? | Beschreibung, Bewertung, Spielerzahl, Publisher, Boxart, Video, Erscheinungsjahr |
| 5 | Was geschieht mit `notgame`? | Verwerfen wie bisher bei Skraper (Merkliste 25) |
| 6 | Was ist außerdem wählbar? | Genre, Logo und Anleitung; dazu Entwickler und Screenshot |
| 7 | Was geschieht mit dem Namen bei ScreenScraper? | Wird zu jedem gefundenen Spiel gespeichert, aber noch nicht verwendet |

## Antworten von ScreenScraper (Discord, 2026-12-18)

1. **Zugangsdaten bei quelloffenen Programmen:** genau so wie geplant. Sie stehen in einer eigenen Datei, die nur beim Bau der Pakete dazukommt.
2. **Zählweise:** Jeder Aufruf zählt, auch jedes Medium.
3. **ZIP-Dateien:** Es gilt die Prüfsumme der ZIP-Datei, bei allen Systemen. In unserer Prüfung traf bei Konsolen aber meist nur die des Inhalts. Deshalb fragen wir beides (siehe „Wie ein Spiel erkannt wird“).

Quelle: [WebAPI v2 von ScreenScraper](https://www.screenscraper.fr/webapi2.php), gelesen am 2026-12-18. Die Seite nennt sich Beta; Änderungen sind jederzeit möglich.

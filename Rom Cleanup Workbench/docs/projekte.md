# Mögliche Projekte

Backlog für größere Vorhaben nach der Public Beta. Hier stehen Ideen, keine Zusagen und keine Termine (Ausnahme: P1 ist für 0.60 angekündigt): Wann ein Projekt drankommt, wird laufend entschieden, und die Nummer sagt nichts über die Reihenfolge. Gebaut wird erst, wenn ein Projekt ausdrücklich beschlossen ist und ein eigenes Konzept hat. Für 0.60 schon angekündigt sind außerdem ein Container-Image und ein ARM-Paket.

| Nr. | Eingetragen | Projekt | Stand |
| --- | --- | --- | --- |
| P1 | 2026-12-20 | [Prüfung gegen DAT-Dateien](#p1-prüfung-gegen-dat-dateien) | auf der Roadmap für 0.60, zuerst nur No-Intro (User 2026-12-21); Konzept fertig, für 0.60 entschieden (2026-12-29); Schritte 1 bis 6 von 7 (einlesen, prüfen, Seite, Filter und Spielansicht, geprüfte Dateien bevorzugen, Gerät nur mit geprüften Spielen) gebaut 2026-12-30 im Zweig `development` |
| P2 | 2026-12-20 | [Karte mit Medien auffüllen, bis sie voll ist](#p2-karte-mit-medien-auffüllen-bis-sie-voll-ist) | Idee |
| P3 | 2026-12-26 | [Testsuite für alle wesentlichen Plattformen](#p3-testsuite-für-alle-wesentlichen-plattformen) | Idee, Konzept fehlt noch |
| P4 | 2026-12-26 | [Spiele in der ganzen Sammlung suchen](#p4-spiele-in-der-ganzen-sammlung-suchen) | gebaut 2026-12-27 im Zweig `new-interface` (P6, Schritt 2) |
| P5 | 2026-12-27 | [Spiele als Bilderraster](#p5-spiele-als-bilderraster) | Idee |
| P6 | 2026-12-27 | [Neue Oberfläche: Weg, Suche, Filter](#p6-neue-oberfläche-weg-suche-filter) | beschlossen, wird vor der Beta gebaut (User 2026-12-28) |
| P7 | 2026-12-28 | [Spiele und Angaben von einem Gerät übernehmen](#p7-spiele-und-angaben-von-einem-gerät-übernehmen) | Idee für später, nicht zum Launch (User 2026-12-28) |
| P8 | 2026-12-28 | [Mehrere Geräte in einem Zug aktualisieren](#p8-mehrere-geräte-in-einem-zug-aktualisieren) | Idee |
| P10 | 2026-12-29 | [Spiele auf zwei Speicher eines Geräts verteilen](#p10-spiele-auf-zwei-speicher-eines-geräts-verteilen) | Idee für später, nicht zum Go-Live (User 2026-12-29) |

## P1: Prüfung gegen DAT-Dateien

**Worum es geht:** DAT-Dateien von No-Intro (Module), Redump (CDs und DVDs) oder MAME (Arcade) nennen zu jedem bekannten Spiel Name, Größe und Prüfsummen. Das Programm könnte die Sammlung damit vergleichen, wie es RomVault und ClrMamePro tun.

**Was es bringt**

- Beschädigte oder veränderte Dateien erkennen, bevor sie in die Golden Copy kommen.
- Bei mehreren Fassungen eines Spiels die geprüfte bevorzugen, als zusätzliche Regel.
- Spiele mit falschem Dateinamen sicher erkennen.
- Auf Wunsch zeigen, was zu einem vollständigen Set fehlt.

**Aussortieren beim Übertragen** (User 2026-12-27): Wenn das Programm weiß, welche Spiele Originale sind, kann es anbieten, alle anderen spätestens beim Übertragen auf das Handheld wegzulassen. Die Löschwörter (`Hack`, `Remix`) erkennen Hacks nur, wenn das Wort im Namen steht.

- **Drei Gruppen (Vorschlag):** geprüft (Inhalt steht in der Liste); bekannter Name, anderer Inhalt (vermutlich ein Original in schlechter oder veränderter Kopie); unbekannt (Hacks, Übersetzungen, Eigenentwicklungen).
- **Auswahl im Profil (Vorschlag):** „nur geprüfte Spiele“ oder „ohne unbekannte“. In der Golden Copy bleibt alles, jeder entscheidet je Gerät.
- **Plattformen ohne Liste** (am Anfang Arcade und CDs): Der Filter gilt dort nicht und sagt das vor dem Export, sonst fehlen ganze Plattformen auf dem Gerät.

**Mögliche Schritte**

1. Der Nutzer lädt eine DAT-Datei selbst herunter und ordnet sie einer Plattform zu. Das Programm liest sie ein.
2. Die Prüfung zeigt je Datei: geprüft, geprüft mit anderem Namen, nicht in der Liste. Sie schreibt nichts in die Sammlung.
3. „Geprüft“ wird eine Regel bei der Auswahl, und die Golden Copy kann auf Wunsch den Namen aus der DAT-Datei nehmen.
4. Bericht über fehlende Spiele.

**Für später: Schalter für die geprüften Namen** (User 2026-12-29): Ein Schalter in den Einstellungen legt fest, ob die Golden Copy den Namen aus der Liste übernimmt. Vorgabe ist ja.

- **An:** Eine Datei, deren Inhalt unter anderem Namen in der Liste steht, bekommt den Namen der Liste und heißt „Geprüft“.
- **Aus:** Sie behält ihren Namen und heißt „Geprüft, anderer Name“.
- **Vorher zu klären:** Emulatoren suchen Spielstände oft unter dem Namen der Spieldatei. Der Export muss Favorit und Spielzeit beim Umbenennen mitnehmen, und für Spielstände auf dem Gerät braucht es eine Lösung oder einen Hinweis.

**Was dabei gilt**

- Die Sammlung wird weiter nur gelesen. Umbenannt oder umgepackt wird höchstens in der Golden Copy.
- „Nicht in der Liste“ heißt nicht „kaputt“: Übersetzungen, Hacks und Homebrew fehlen dort meist. Solche Spiele dürfen deshalb nicht von selbst verworfen werden.

**Vorher zu klären**

- **Dauer:** Der Scan speichert SHA-256, und nicht für jede Datei. DAT-Dateien nennen vor allem CRC32, MD5 und SHA-1. Für die Prüfung müsste jede Datei einmal ganz gelesen werden, außer bei ZIP-Dateien, die den CRC32 schon enthalten. Bausteine gibt es: Für ScreenScraper berechnet das Programm diese drei Prüfsummen bereits.
- **NES und andere mit Header:** Je nach DAT-Datei zählt der Vorspann der Datei mit oder nicht.
- **CDs:** Redump prüft `.bin`/`.cue`; für `.chd` und `.pbp` braucht es einen eigenen Weg, oder sie bleiben ungeprüft.
- **Arcade:** Die DAT-Datei muss zur MAME-Version des Zielgeräts passen, und ein Set besteht aus mehreren Dateien mit Abhängigkeiten. Vorschlag: mit Modulen anfangen, Arcade zuletzt.
- **Rechte:** entschieden (User 2026-12-29): Das Programm gibt keine DAT-Dateien weiter. Ein Hinweis, wo man sie bekommt, genügt.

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

**So gebaut** (2026-12-27, Fenster und Terminal)

- **Gesucht wird** im Dateinamen, auch in dem verworfener Fassungen, und im Namen aus der `gamelist.xml`.
- **Alle Spiele:** auch verworfene, diese in Rot.
- **Tempo:** Die Suche liest nur die Datenbank, keine Ordner. Gemessen mit 25.000 Spielen auf 50 Plattformen: rund 0,1 Sekunden je Buchstabe. Ab 500 Treffern zeigt jede Plattform nur ihre ersten 20.
- **Noch nicht gescannte Plattformen:** Die Statuszeile nennt ihre Zahl.
- **Golden Copy:** Dort sucht das Feld genauso, in den Spielen der Golden Copy.
- **Noch offen:** Tempo mit einer Datenbank auf der NAS.

## P5: Spiele als Bilderraster

**Stand:** gebaut 2026-12-27 im Zweig `new-interface` als Teil von [P6](#p6-neue-oberfläche-weg-suche-filter), Schritt 4: nur im Fenster und nur in der Golden Copy. Auf der Karte steht die Boxart, sonst der Screenshot, sonst das nächste Bild; ohne Bild der Name. Gemessen mit 1.049 Arcade-Spielen: Seite öffnen 0,8 s, Blättern unter 0,1 s.

**Worum es geht** (User 2026-12-27): Spiele als Karten mit Bild und Namen nebeneinander zeigen, umschaltbar zur Liste. Das macht Lust auf die fertige Sammlung und erhöht den „Haben-wollen“-Faktor. Anregung: die Spieleseite des [muOS Anbernic Manager](https://github.com/aaronns87/muos-anbernic-manager). Übernommen wird nur die Idee, kein Code und keine Symbole (das Projekt steht unter AGPL, unseres unter GPLv3).

**Wie es heute ist:** Spiele stehen in Listen. Bilder zeigt nur die Ansicht eines einzelnen Spiels.

**Entschieden** (User 2026-12-27): Das Programm bleibt bei Python; eine Oberfläche mit TypeScript und Server ist dafür zu aufwendig. Das Raster entsteht also im vorhandenen Fenster.

**Mögliche Schritte**

1. Auf der Seite der Golden Copy ein Knopf, der zwischen Liste und Raster umschaltet.
2. Jede Karte zeigt Bild, Name und wenige Angaben, etwa Jahr und Bewertung. `Enter` oder ein Doppelklick öffnet die Spielansicht.
3. Größe der Karten einstellbar.

**Vorher zu klären**

- **Wo:** Vorschlag: zuerst nur in der Golden Copy. Zum Aussortieren in der Sammlung ist die Liste besser, weil sie alle Fassungen mit ihren Hinweisen zeigt.
- **Welches Bild:** Cover, Screenshot oder das gemischte Bild, und was eine Karte ohne Bild zeigt.
- **Tempo:** Bei Tausenden von Spielen dürfen nur die sichtbaren Bilder geladen werden, auch von einer NAS. Vorher an einer großen Plattform messen.
- **Terminal-Version:** Vorschlag: dort bei der Liste bleiben.

## P6: Neue Oberfläche: Weg, Suche, Filter

**Worum es geht** (User 2026-12-27): Die Oberfläche wird überarbeitet, ohne klassische Menüstruktur, und zwar noch vor dem Start der Beta in den Foren (User 2026-12-28): Ein so großer Umbau kurz danach käme bei den Nutzern vielleicht nicht gut an, und getestet werden muss er ohnehin. Sammlung (Collections View), Plattform (Platform View) und Golden Copy bekommen denselben Rahmen. Das Konzept mit gezeichneten Entwürfen liegt als PDF beim User („UI-Konzept“, 2026-12-27).

**Der Rahmen**

1. **Weg:** drei Stationen, Sammlung → Golden Copy → Geräte, jede mit ihrer wichtigsten Zahl und dem, was offen ist.
2. **Suche:** immer an derselben Stelle, findet Spiele und Plattformen.
3. **Filter:** Plattform, Genre, Bewertung, Jahr, Zustand. Sie ändern nur die Anzeige.
4. **Ein farbiger Knopf** für den nächsten sinnvollen Schritt, Selteneres unter „Mehr“.
5. **Liste** und Statuszeile wie heute. Die Tasten behalten ihre Bedeutung.

**Schritte,** jeder einzeln zu veröffentlichen:

1. Rahmen auf allen drei Seiten: gebaut 2026-12-27 im Zweig `new-interface`, mit der neuen Schrift (Merkliste 202) und „Abgleichen“ (209); vom User getestet
2. Suche über alle Plattformen ([P4](#p4-spiele-in-der-ganzen-sammlung-suchen)): gebaut 2026-12-27 im Zweig `new-interface`; vom User getestet
3. Filter statt der drei Ansichten; Tausch-Taste (Merkliste 208): gebaut 2026-12-27 im Zweig `new-interface`; vom User getestet
4. Golden Copy: mehrere Spiele auf einmal sperren, „Andere Fassung“ wählen, Bilderraster ([P5](#p5-spiele-als-bilderraster)), Suche und Filter bei den Spielen: gebaut 2026-12-27 im Zweig `new-interface`; vom User getestet
5. Eigene Seite „Geräte“ mit Profilen und Export: alle Geräte mit ihrem Stand, was der nächste Export ändern würde, und der Platz auf der Karte. Entwurf vom User bestätigt (2026-12-27); dazu die Anzeige, ob das Gerät online ist (Merkliste 260). Gebaut 2026-12-28 im Zweig `new-interface`; der User probiert es aus

**Entschieden** (User 2026-12-27)

- **Eigene Seite „Geräte“:** ja, in Schritt 5.
- **Start:** mit der Sammlung wie heute, keine eigene Startseite.
- **Golden Copy:** Plattformen als Liste, Spiele als Bilder; das Programm merkt sich die letzte Wahl.
- **Bilderraster:** unter dem Namen Jahr und Bewertung, in derselben Zeile rechtsbündig die Anzahl der Spieler.
- **Die drei Ansichten** unter der Spieleliste entfallen, der Filter „Zustand“ ersetzt sie; `1`, `2` und `3` setzen ihn.

**Vorher zu klären**

- **Tempo:** Suche und Bilder an einer großen Sammlung messen, auch auf einer NAS.
- **Dokumentation:** Fast alle Bilder in Handbüchern und Tutorials werden neu. Die Videos entstehen erst mit der neuen Oberfläche.

## P7: Spiele und Angaben von einem Gerät übernehmen

**Idee** (User 2026-12-28): Wird ein neues Gerät angeschlossen, bietet das Programm an, was es dort findet und noch nicht kennt, zu übernehmen: ROMs und Informationen. Zum Launch gibt es das nicht.

**Vorher zu klären**

- **Wohin:** Die Sammlung wird nur gelesen. Die ROMs brauchen also einen eigenen Platz, etwa im Game-Repository, der als weitere Sammlung eingebunden ist.
- **Unbekannt:** am Inhalt erkannt, nicht nur am Namen; andere Fassungen eines vorhandenen Spiels getrennt nennen.
- **Informationen:** was dazugehört (Beschreibungen, Bewertungen, Medien) und ob auch Favoriten, Spielzeiten und Spielstände. Vorhandene Angaben bleiben, das Gerät füllt nur Lücken.
- **Auswahl:** erst zeigen, was gefunden wurde, je Plattform wählbar; auf dem Gerät ändert sich nichts.

## P8: Mehrere Geräte in einem Zug aktualisieren

**Idee** (User 2026-12-28): Mehrere Handhelds gleichzeitig auf den Stand der Golden Copy bringen. Heute läuft ein Export nach dem anderen, und jeder wird einzeln gestartet.

**Zwei Stufen**

1. **Alle aktualisieren:** ein Knopf für alle Geräte, die online sind. Alle Fragen kommen vorher, danach laufen die Exporte ohne weiteres Zutun nacheinander.
2. **Gleichzeitig:** Exporte auf verschiedene Karten und Netzgeräte laufen nebeneinander. Das spart Zeit, wenn die Karten selbst die langsamste Stelle sind; an einem gemeinsamen Kartenleser, USB-Hub oder im selben WLAN bringt es wenig.

**Vorher zu klären**

- **Messen:** wie viel zwei und drei Karten gleichzeitig bringen, an einem gemeinsamen und an getrennten USB-Anschlüssen. Davon hängt ab, ob sich Stufe 2 lohnt.
- **Fehler:** Eine volle oder gezogene Karte hält nur den eigenen Export an, die anderen laufen weiter.
- **Anzeige:** entschieden (User 2026-12-28): keine Gesamtübersicht. Die Seite Geräte bleibt, wie sie ist; wer ein Gerät in der Tabelle wählt, sieht darunter dessen Export.
- **Sicherheit:** nie zwei Exporte auf dieselbe Karte; die Fragen zu fremden Karten und vielen entfallenden Spielen bleiben je Gerät.

## P10: Spiele auf zwei Speicher eines Geräts verteilen

**Idee** (User 2026-12-29): Manche Handhelds haben zwei Speicher, etwa einen internen und eine SD-Karte, oder zwei Kartenschächte. Das Programm soll die Spiele eines Geräts über beide verteilen, damit der ganze Platz genutzt wird. Nicht für den Go-Live, irgendwann später.

**Wie es heute ist:** Ein Gerät hat ein Ziel. Wer beide Speicher füllen will, legt zwei Geräte an und teilt die Plattformen von Hand auf.

**Vorschlag**

- **Ein Gerät, mehrere Ziele:** Jedes Ziel hat seinen Ordner und eine Grenze, wie viel frei bleiben soll.
- **Ganze Plattformen verteilen**, nicht einzelne Spiele: Ein Ordner bleibt mit gamelist.xml, Medien und Spielständen zusammen. Eine Plattform, die auf keinen Speicher ganz passt, wird vorher genannt.
- **Verteilung mit Vorschau:** Das Programm schlägt vor, welche Plattform wohin kommt; jede lässt sich fest einem Speicher zuordnen.
- **Stabil bleiben:** Beim nächsten Export bleibt jede Plattform, wo sie ist, auch wenn eine andere Aufteilung besser passte. Umziehen nur nach Rückfrage, und erst löschen, wenn die Kopie geprüft ist.

**Vorher zu klären**

- **Was die Geräte können:** Welche Systeme und Frontends lesen Spiele aus zwei Speichern, und wie heißen die Ordner dort? Können sie es nicht, nützt die Verteilung nichts.
- **Erreichbarkeit:** Der interne Speicher eines Android-Geräts hat am USB-Kabel (MTP) keinen Laufwerksbuchstaben. Es braucht einen Weg dorthin, etwa über das Netzwerk.
- **Nur ein Speicher ist da:** Ein Export muss auch mit einem der beiden laufen, ohne die Spiele auf dem anderen für gelöscht zu halten.
- **Spielstände:** Zieht eine Plattform um, müssen Spielstände, Favoriten und Spielzeit mit.

**Verwandt:** P2 (Karte mit Medien auffüllen) rechnet ebenfalls mit dem freien Platz, P8 (mehrere Geräte) ebenfalls mit mehreren Zielen.

# Konzept: Golden Copy statt Löschen

Stand: am 2026-12-01 entschieden, noch nicht umgesetzt. Ausführliche Fassung mit Bild: Claude Docs, „Konzept: Golden Copy statt Löschen“.

## Ziel

Die Sammlung des Nutzers wird nur noch gelesen: Das Programm löscht, verschiebt und benennt dort nichts mehr. Bereinigen heißt künftig, alles Behaltene in eine saubere Kopie zu legen, die **Golden Copy**. Aus ihr entstehen die Exporte für Knulli, Batocera und Anbernic.

Grund: Wer übersieht, dass er nur eine Kopie bereinigen soll, verliert mit `F12` Dateien, die nicht im Papierkorb landen. Mit der Golden Copy kann ein Fehler höchstens die Kopie treffen.

## Ordnerstruktur

```
Game-Repository/
+--- Originals/        die Sammlung, wie sie ist; wird nur gelesen (darf auch auf einen Ordner anderswo zeigen)
+--- Golden Copy/      vom Programm gebaut: nur Behaltenes, Standard-Namen
+--- Targets/          nur auf Wunsch, je Zielsystem
|    +--- Batocera/roms/            (auch für Knulli)
|    +--- Anbernic Linux/Roms/
|    +--- Anbernic Android/ROMs/ und ES-DE/
+--- Database/         Datenbank: Scans, Markierungen, Plan, Verzeichnis der Golden Copy
```

## Entscheidungen

| Frage | Entscheidung |
| --- | --- |
| Was darf das Programm in der Sammlung? | Nur lesen. Zusammenführen, Umbenennen, Vereinheitlichen, Ergänzen wirken erst in der Golden Copy. |
| Aufbau der Golden Copy | Standard-Namen von Batocera/Knulli (`snes`, `megadrive`), Zusammenführungen erledigt, neue gamelist.xml mit Medien |
| Hardlinks oder Kopien | Immer echte Kopien, für Golden Copy und Targets (Hardlinks zu kompliziert; ein Patch träfe sonst das Original) |
| Woher liest der Export? | Aus der Golden Copy, schreibt nach `Targets/<Zielsystem>` |
| Datenbank | im Ordner `Database`, Pfade relativ |
| Sammlung anderswo | `Originals` darf auf einen Ordner an beliebiger Stelle zeigen, auch auf einem anderen Laufwerk |
| Platz | Der Probelauf nennt Bedarf und freien Platz und hält an, wenn er nicht reicht. |
| `v` | bleibt als Taste: plant das Zusammenführen von Ordnern desselben Systems (`genesis` + `md`); kein Knopf mehr in der Übersicht |
| `F2` | nur für Ordner ohne erkanntes System; sonst bestimmt das System den Namen, `t` ändert ihn |
| `w` | entfällt; die gamelist.xml entsteht bei jedem Aktualisieren der Golden Copy |
| Medien | eines je Spiel und Kategorie, wie heute nach dem Bereinigen |

## Was heute schreibt, und was es künftig tut

| Funktion | Taste | Heute in der Sammlung | Künftig |
| --- | --- | --- | --- |
| `Review.delete`, `delete_files` | `F12` | löscht ROMs, benennt `057 Robocop` um | Gelöschtes wird nicht kopiert; Umbenennen beim Kopieren |
| `delete_unused_media`, `delete_duplicate_media` | `F12` | löscht Medien | nur benutzte Medien, je Kategorie eines |
| `write_gamelist` | `w`, `F12` | ersetzt gamelist.xml (+ `.bak`) | nur in der Golden Copy |
| `rename_media` | beim Bereinigen | benennt Bilder um | beim Kopieren |
| `run_merge` | `j` | verschiebt, löscht Doppel und leere Ordner | Plan: Ordner A geht in B auf |
| `run_rename` | `F2` | benennt Ordner um, auch bei ES-DE/RetroPie | Plan: neuer Name in der Golden Copy |
| Vereinheitlichen | `v` | Umbenennen + Zusammenführen | Plan |
| `workbench_enrich` | `i` | kopiert Medien in die Sammlung | Infos und Medienpfade in die Datenbank; Medien beim Aufbau kopieren |
| `Collection` | immer | versteckter Datenbank-Ordner im `roms`-Ordner | Datenbank in `Database` |

## Die Golden Copy

- Behaltene ROMs und Spielordner mit Beipack (`.cue`/`.bin`, M3U) unter dem Standard-Namen; Zusammenführungen erledigt, gleicher Name mit anderem Inhalt bekommt `[Quellordner]`.
- Geplante Umbenennungen wie `057 Robocop (USA).nes` → `Robocop (USA).nes`.
- Neue gamelist.xml mit allen Infos der Datenbank (auch `e` und ergänzte).
- Je Spiel und Kategorie ein Medium in `images`, `videos`, `manuals`, auch von außerhalb (ES-DE, RetroPie).
- Ordner ohne erkanntes System und Varianten (`snesh`) behalten ihren Namen oder bekommen den per `F2` geplanten. „Keine Spiele“-Ordner wie `bios` werden ganz kopiert.
- Echte Kopien; eine ältere Datei wird vor dem Ersetzen gelöscht.
- Verzeichnis eigener Dateien in der Datenbank (Pfad, Größe, Zeit, Herkunft). Aktualisieren: neu/geändert → kopieren, unverändert → nichts, nicht mehr gewünscht → in der Golden Copy löschen, nicht im Verzeichnis → nie anfassen. Vorher Probelauf mit Zahlen und Platz.

## Der Plan in der Datenbank

| Eintrag | Inhalt | Zurücknehmen |
| --- | --- | --- |
| Markierung | `x`/`k` je Datei | `x`/`k` erneut |
| Zusammenführen | Ordner A geht in B auf | `j` auf A erneut |
| Umbenennen | Ordner A heißt in der Golden Copy B | `F2` mit leerem Feld |
| System | Ordner A enthält System S (`t`) | `t` mit leerem Feld |
| Bearbeitet | Infos nach `e` | `e` |
| Ergänzt | Infos und Medienpfade einer anderen Sammlung | `i` auf dieselbe Sammlung bietet an, ihre Ergänzungen zu verwerfen |

Eine Plattform mit geplanter Zusammenführung wird als eine gelesen: Analyse über alle Ordner (Doppel über Ordner hinweg, wie Tutorial-Lektion 2 `famicom` in `nes`), eine Zeile in der Übersicht, Herkunftsordner je Datei in der Liste. Das ist der größte Umbau.

## Übergang

- Alte Datenbank im `roms`-Ordner wird nach `Database` **kopiert**, die alte bleibt liegen (Meldung: darf gelöscht werden).
- Neues Schema für Plan und Verzeichnis der Golden Copy.
- Was mit 0.24 schon bereinigt wurde, bleibt so; der Plan beginnt leer.
- Einstellungen (`redundanz_config.json`, Sprache) bleiben.

## Arbeitsplan

Acht Schritte (0 bis 7), jeder lauffähig, getestet, lokal committet; nach jedem Schritt deutsche README und Handbuch, die anderen Sprachen und Tutorials einmal am Ende. Push und Veröffentlichung erst nach Schritt 7 und nur nach Rücksprache. Kein Test und keine Aufnahme auf der echten Sammlung (`O:`), nur Testordner in TEMP. Jeder Schritt endet mit der ganzen Testsuite (heute 781 Tests).

### Schritt 0: Sicherheitsnetz

- Test-Helfer „Sammlung unverändert“: jede Datei mit Pfad, Größe, Zeit, Prüfsumme vorher/nachher, auch versteckte Ordner.
- Ab Schritt 1 nach jeder Funktion, die eine Sammlung öffnet, scannt, plant oder baut, im Fenster und im Terminal.
- Fertig, wenn: der Helfer heute die bekannten Schreibstellen meldet (Datenbank-Ordner, Bereinigen, `j`, `F2`, `v`, `i`, `w`).
- **Erledigt (2026-12-01):** `CollectionSnapshot` und `assert_collection_unchanged` in der Testdatei; `KnownWritePathsTests` zeigt je Schreibstelle, dass der Helfer sie meldet. Die späteren Schritte drehen diese Tests nacheinander auf „unverändert“ um.

### Schritt 1: Game-Repository und Datenbank

- Einstellung Game-Repository statt letztem `roms`-Ordner; `Originals` Unterordner oder Verweis.
- `workbench_db.Collection` legt die Datenbank in `Database` an, Pfade relativ; kein versteckter Ordner im `roms`-Ordner.
- Übernahme einer alten Datenbank (Kopie, Meldung).
- „Ordner...“ (`f`) wählt/legt ein Game-Repository an und fragt nach `Originals`; Kopfzeile nennt beide Pfade; `--scan-all` entsprechend.
- Fertig, wenn: Öffnen, Scannen, Markieren, `e` die Sammlung unverändert lassen und eine 0.24-Datenbank vollständig übernommen wird.
- **Erledigt (2026-12-01):** `workbench_db.Repository`, `create_repository`, `repository_of`; `Database/repository.json` nennt die Sammlung (relativ im Repository, sonst absolut). `Collection` weigert sich ohne Game-Repository (`NoRepository`). Fenster und Terminal fragen bei einem `roms`-Ordner ohne Repository: Anlegen (neben der Sammlung) / Anderswo... / Abbrechen. Gemerkt wird das Repository. `--scan-all`/`--write-gamelists` nehmen Repository oder `roms`-Ordner. `make_tutorial_collection.py` macht den Übungsordner zum Repository (Originals heißt dort noch `roms`, Umbau in Schritt 6). Das Übersichtsbild im Handbuch zeigt noch die alte Kopfzeile (neue Bilder in Schritt 7).

### Schritt 2: Golden Copy bauen

- Neues Modul `workbench_golden.py`: `golden_plan()` (neu, geändert, wegfallend, unberührt, Platz) und `run_golden()` (Kopieren mit Fortschritt); Ordnernamen, gamelist.xml und Medien-Ablage aus dem Export (Knulli/Batocera-Form), der dazu aufgeteilt wird.
- Tabelle für das Verzeichnis der Golden Copy; gelöscht wird nur, was darin steht.
- Inhalt wie oben unter „Die Golden Copy“.
- `F12` und `Bereinigen...` bauen die Golden Copy; die drei Häkchen und die Löschwege in der Sammlung entfallen (`Review.delete`, `delete_files`, `delete_unused_media`, `delete_duplicate_media`, `rename_media`, `write_gamelist` auf die Sammlung).
- Übersicht: Stand der Golden Copy je Plattform (fehlt, aktuell, veraltet).
- Fertig, wenn: nur Behaltenes drin ist, ein zweiter Lauf nichts kopiert, eine neue Markierung genau eine Datei entfernt, fremde Dateien bleiben, der Platz geprüft wird, die Sammlung unverändert ist.
- **Erledigt (2026-12-01):** `workbench_golden.py` (`golden_plan`, `run_golden`, `golden_states`), Schema 10 (`golden_files`, `golden_platforms`), Spalte `Golden Copy` in der Übersicht (fehlt/aktuell/veraltet). `F12`/`Bereinigen...` in Übersicht und Liste bauen die Golden Copy (Terminal: aus der Liste über die Übersicht); `--yes` aktualisiert sie ohne Frage. Entfernt: `Review.delete`, `delete_files`, `confirm_message`, `save_file_keys`, `remember_save_files`, `cleanup_plan`/`run_cleanup`, `tidy` und Co., `delete_unused_media`, `delete_duplicate_media`, `record_changes`, `media_heirs`/`media_to_delete` (Erbe der Medien jetzt in der Golden Copy), das Bestätigen von Spielstanddateien (gelesen werden alte Bestätigungen weiter). Abweichungen vom Plan: Export noch nicht aufgeteilt, die Golden Copy nutzt Teile von `workbench_export` (`_game_files`, `_source_of`); Ordner desselben Systems werden schon jetzt in einem Golden-Copy-Ordner zusammengelegt (wie beim Export), Doppel über Ordner hinweg folgen in Schritt 3; jede Plattform mit Spielen bekommt eine gamelist.xml. Rund 85 Tests, die nur das Löschen prüften, sind entfallen, Regel-Tests prüfen jetzt den Plan statt der Platte (743 Tests). Bilder im Handbuch (Löschen-Frage, Übersicht) zeigen noch 0.24, neu in Schritt 7.

### Schritt 3: Plan statt Ausführen

- Tabelle für den Plan: Ordner → geht auf in, Ordner → neuer Name.
- `j` plant und nimmt zurück; `F2` nur für Ordner ohne System; `v` plant Zusammenführen desselben Systems und verliert seinen Knopf.
- Analyse einer zusammengeführten Plattform über alle Ordner; Liste zeigt Herkunftsordner; gleicher Name, anderer Inhalt → `[Ordner]`.
- Übersicht: eine Zeile je geplanter Plattform, Ordner darunter.
- `run_merge` und `run_rename` auf der Platte entfallen.
- Fertig, wenn: das Tutorial-Beispiel (`famicom` in `nes`) dieselben Doppel findet wie mit 0.24 und die Golden Copy dasselbe Ergebnis hat, ohne dass sich die Sammlung ändert.
- **Erledigt (2026-12-02):** Schema 11 (`platforms.merge_into`, `platforms.golden_name`); `plan_merge`/`unplan_merge` (keine Ketten: wer in einen eingegliederten Ordner geht, geht ans Ziel), `plan_name` (nur ohne System; Namenskonflikt mit einem anderen Golden-Copy-Namen wird abgelehnt), `normalize_plan`/`run_normalize` planen nur Zusammenführungen desselben Systems (Ziel: Ordner mit Standard-Namen, sonst der erste). `open_platform` entscheidet die Gruppe gemeinsam (`decide_parts`); gleicher Name mit anderem Inhalt bekommt in der Analyse das Etikett `[Ordner]` (wie die Umbenennung in 0.24, also Gleichstand), dieselbe Datei in beiden wird im eingegliederten Ordner markiert (0.24 löschte sie). `k`/`x`/`e`/`n` gelten dem eigenen Ordner der Datei; die Liste zeigt `Name  [Ordner]`. Übersicht: Zahlen der Gruppe in der Zeile des Ziels, eingegliederte Ordner eingerückt darunter, `→ Name` für geplante Namen; Knopf Vereinheitlichen entfällt. Golden Copy: eine Gruppe in einem Ordner, Infos einer markierten gleichnamigen Kopie aus dem anderen Ordner füllen Lücken (Favorit/Spielzeit: größerer Wert). Entfallen: `merge_plan`/`run_merge`, `rename_plan`/`run_rename`, das alte `run_normalize`, `Collection.merge_platform`/`rename_platform`. Nebenbei: `.md` gilt in Plattform-Ordnern als Mega-Drive-ROM, nicht als Beipack (sonst fehlte `megadrive` in Golden Copy und Export). 734 Tests.

### Schritt 4: Ergänzen, Bearbeiten, `w`

- `i` kopiert nichts mehr: Infos und Medienpfade der anderen Sammlung in die Datenbank; die Golden Copy kopiert die Medien und nennt fehlende.
- `i` auf dieselbe Sammlung bietet an, ihre Ergänzungen zu verwerfen.
- `w` entfällt mit Knopf, Hilfe, Übersetzungen; `e` bleibt und wirkt in der gamelist.xml der Golden Copy.
- Fertig, wenn: ergänzte und bearbeitete Infos in der Golden Copy stehen und auch die andere Sammlung unverändert bleibt.
- **Erledigt (2026-12-02):** `apply_enrich` kopiert nichts; Medien stehen mit absolutem Pfad in der anderen Sammlung und Herkunft `donor` in `media` (ein Scan vergisst sie nicht, auch wenn das Laufwerk fehlt). Die Golden Copy kopiert sie (nach `images`/`videos`/`manuals`, Dateiname der Quelle) und nennt fehlende in ihrer Frage (`GoldenPlan.missing`). `enriched_from`/`discard_enrichment`: `i` auf eine schon genutzte Sammlung fragt Erneut ergänzen / Verwerfen / Abbrechen; Verwerfen leert ihre Felder (von Hand geänderte bleiben; ein Name kam nur bei angelegten Einträgen und wird wieder der Dateititel) und entfernt ihre Medien. `w`, `--write-gamelists`, `write_gamelist`, `writable_entries`, `write_all_gamelists`, `mark_gamelist_written` und das Angebot nach dem Ergänzen entfallen; `e` wirkt über die Datenbank in der Golden Copy. 731 Tests.

### Schritt 5: Export aus der Golden Copy

- `workbench_export` liest die Golden Copy und schreibt nach `Targets/<Zielsystem>`; die Wahl des Zielordners entfällt.
- Keine Hardlinks mehr, nur Kopien; Platzprüfung.
- Fehlt die Golden Copy oder ist sie veraltet, bietet `b` an, sie zuerst zu aktualisieren.
- Fertig, wenn: die drei Zielsysteme dieselben Ordner, Bilder und gamelists bekommen wie mit 0.24, nur ohne Gelöschtes.
- **Erledigt (2026-12-02):** `export_plan(root, backend, config)` liest die Golden Copy (`golden_platforms`: je Golden-Copy-Ordner das System; Infos aus ihrer `gamelist.xml`, `_golden_info`) und schreibt nach `Targets/Batocera/roms`, `Targets/Anbernic Linux/Roms`, `Targets/Anbernic Android/ROMs` (+ `ES-DE`). Keine Hardlinks, Platzprüfung wie bei der Golden Copy. `b` fragt nur das Zielsystem; fehlt die Golden Copy einer gescannten Plattform oder ist sie veraltet, fragt es: Erst aktualisieren / So exportieren / Abbrechen. Nebenbei: Plattformen nur mit Spielordnern (DOS `Game.pc`) kommen jetzt in die Golden Copy. 732 Tests.

### Schritt 6: Texte und Hinweise

- Alle Fragen, Meldungen und die Hilfe in sechs Sprachen auf „Golden Copy“ umstellen; Warnungen zum Löschen in der Sammlung entfernen.
- `make_tutorial_collection.py` legt ein Game-Repository mit `Originals` an.
- Fertig, wenn: kein Text mehr sagt, dass in der Sammlung gelöscht, verschoben oder umbenannt wird.
- **Erledigt (2026-12-02):** 57 Texte des alten Löschens (`confirm.*`, `cleanup.*`, `cleanup_all.*`, Lösch- und Medienmeldungen) in allen sechs Sprachen entfernt; umformuliert: `x` (Datei markieren: bleibt aus der Golden Copy draußen), `F12`, `j`, `F2`, „Bitte warten: Dateien werden geschrieben“, der Hinweis bei gespielten markierten Dateien. Die Tastenhilfe der Übersicht nennt jetzt auch `t`, `v` und `b`. `make_tutorial_collection.py` legt das Game-Repository mit `Originals` an (dazu `Database`; `Golden Copy` und `Targets` entstehen im Tutorial). Geblieben ist das Wort „markiert“/„Zum Löschen“ für Dateien, die die Golden Copy nicht bekommt. 732 Tests.

### Schritt 7: Dokumentation und Veröffentlichung

- README und Handbuch auf Deutsch neu fassen (Ordnerstruktur, Golden Copy, Plan), neue Bilder per PrintWindow auf Testdaten.
- Dann README, Handbücher, Präsentation in den anderen fünf Sprachen; Tutorials neu schreiben (Lektionen 2, 7, 9) und in allen Sprachen bauen; jedes Bild ansehen.
- Veröffentlichung als 0.30 und Push nach Rücksprache.
- **Stand (2026-12-02):** README und Handbuch auf Deutsch neu gefasst (Ordnerbaum mit Golden Copy und Targets, Abschnitt „Der Plan“), neue Bilder der Golden-Copy-Frage und der Übersicht per PrintWindow auf Demodaten (`%TEMP%\docs21\guide_shots_025.py`). READMEs und Handbücher in allen sechs Sprachen nachgezogen (je Sprache 45 README-Änderungen und 46 Handbuch-Operationen seit 545c67e, Bilder geprüft). **Offen:** die Tutorials (fast jede Lektion beschreibt noch das Löschen; die Bildskripte `tut_shots.py`/`tut_tui.py` nutzen das alte Zusammenführen), die Präsentation, dann die Veröffentlichung 0.30 nach Rücksprache.
- **Stand (2026-12-02, später):** Tutorials in allen sechs Sprachen neu (docx und pdf, elf Lektionen 0 bis 10): Lektion 0 Game-Repository, 1 Datenbank und Spalte `Golden Copy`, 2 `j` plant nur (nes danach 18 Dateien, 10 Spiele, 7 markiert), 3 Hinweis und `[famicom]`, 6 Medien über die Golden Copy, 7 `F12` baut sie (23 Dateien), 8 `i` merkt Medien nur vor, 9 erneutes `F12` (4 neu, 22 aktuell) und Export mit `b` nach `Targets\Batocera\roms`, 10 keine Kopie der Sammlung mehr nötig. Neue Bildskripte `tut_shots_025.py`/`tut_tui_025.py` in `%TEMP%\docs21` (Übungssammlung in TEMP, Pfade als `C:\RCW-Tutorial` maskiert), alle 84 Bilder angesehen. Präsentation (nicht im Repository) mit `pres/update_pres_026.py`: Texte der Folien 1, 2, 4, 5, 6, 8, 9, 10, 12 auf die Golden Copy, Übersichtsbild mit Spalte `Golden Copy`. Nebenbei behoben: In einer zusammengeführten Plattform überschrieb die Prüfsumme einer gleichnamigen Datei die des anderen Ordners (0f23462). **Offen:** Veröffentlichung 0.30 und Push nach Rücksprache.

## Nächster Entwicklungsschritt (vorgemerkt 2026-12-02)

- **Ordner desselben Systems von selbst vereinen.** Wenn `sms` in der Golden Copy zu `mastersystem` wird, muss auch `ATOMISWAVE` mit `atomiswave` vereint werden; alles andere ergibt keinen Sinn (Wunsch des Nutzers). Heute landen beide zwar im selben Golden-Copy-Ordner, werden aber nur nach `j` oder `v` gemeinsam analysiert (Doppel über die Ordner hinweg). Künftig sollen Ordner, die auf denselben Standard-Namen führen, ohne eigenen Schritt als eine Plattform gelten (Ziel: der Ordner mit dem Standard-Namen, sonst der erste); `v` wird dann für diesen Fall überflüssig. Offen: ob man das für einen Ordner abschalten kann (eigene Plattform bleiben).
- **Erledigt (2026-12-02):** `join_systems` plant beim Laden der Übersicht die Ordner, die auf denselben Standard-Namen führen, in den Ordner mit diesem Namen (sonst den ersten). Abschalten: `j` nimmt es zurück und merkt sich `platforms.apart` (Schema 12); `v` oder ein neues `j` hebt das auf. Dazu im Katalog `pspminis` → `psp` (Sony) und `VARCADE` → `arcade`. Das Tutorial (Lektion 2 erklärt noch `j` für famicom → nes) wird beim nächsten Doku-Abgleich nachgezogen. 739 Tests.

## Ordnerwahl und Hinweise (2026-12-02)

- **Keine Analyse einzelner Ordner mehr.** Ein Ordner ohne Sammlung wird mit einer Meldung abgelehnt (`folder.no_collection`); gemerkt werden beim Schließen nur noch Game-Repositorys.
- **Name des Game-Repositorys.** Beim Anlegen fragt das Programm nach einem Namen (Vorschlag: der `roms`-Ordner bzw. der Ordner um `roms`/`Originals`); er steht in `repository.json` (`name`).
- **Wechseln.** Jedes geöffnete Game-Repository steht in den Einstellungen (`repositories`); ab zwei bekannten zeigt `f` in der Übersicht ein Menü mit den Namen und `Anderes...`.
- **Ordner in anderer Schreibweise.** `mame`/`MAME`, `fbneo`/`FBNEO`, `atomiswave`/`ATOMISWAVE` auf dem NAS: Windows (SMB) hält sie nicht auseinander und mischt Größe und Datum, sodass sie nach jedem Scan gelb sind. Abhilfe nur auf dem NAS; die Übersicht weist einmal je Start und Repository darauf hin (`case_twins`).

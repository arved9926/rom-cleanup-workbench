# Merkliste

Punkte, die später umgesetzt werden. Erledigte Punkte bekommen den Commit dazu.

| Nr. | Eingetragen | Punkt | Stand |
| --- | --- | --- | --- |
| 1 | 2026-12-04 | Bei `Alle scannen`, `Golden Copy...` (auch `F12`) und `Exportieren...` (`b`) das rote Banner zeigen, dass es etwas länger dauern kann (wie heute beim Ergänzen; `_in_background(..., banner=...)` im Fenster). | erledigt 2026-12-04 (714d0be) |
| 2 | 2026-12-04 | Beim Start dauert es einige Sekunden, bis die Datenbank gelesen ist. Solange soll sich etwas drehen oder eine Nachricht erscheinen, im Fenster und in der Terminal-Version. | erledigt 2026-12-04 (676b2f1) |
| 3 | 2026-12-04 | `j` auf einem Unterordner (eingliedern, mit sofortigem Scan) zeigt bisher nicht deutlich, dass es dauert. Eine Anzeige soll das sagen (Fortschritt, rote Zeile oder Ähnliches). | erledigt 2026-12-04 (676b2f1) |
| 4 | 2026-12-04 | `Golden Copy...`/`F12` scannt vorher die Plattformen, die nicht aktuell sind (nicht gescannt oder geändert), wie `Alle scannen`, statt sie auszulassen. | erledigt 2026-12-04 (676b2f1) |
| 5 | 2026-12-04 | Nach `n` in der Übersicht verschwindet der Ordner ohne Hinweis, wenn `Leere ausblenden` an ist. Die Statuszeile soll sagen, dass er jetzt „keine Spiele“ ist und ausgeblendet wird, und dass `h` ihn zeigt (im Fenster und in der Terminal-Version). | erledigt 2026-12-04 (1ec5e5d) |
| 6 | 2026-12-04 | Ordner desselben Systems: Ein Ordner mit dem Standard-Namen nimmt die anderen auch auf, wenn er selbst keine Spiele hat (etwa nur eine `gamelist.xml`). Beispiel: `pcenginecd` enthält nur eine `gamelist.xml`, `PCECD` steht deshalb allein als `PCECD → pcenginecd` statt darunter wie `PCE → pcengine`. Ziel in der Übersicht: `pcenginecd`, darunter `PCECD → pcenginecd`; `pcenginecd` bleibt dann trotz `Leere ausblenden` sichtbar. Die Golden Copy ändert sich nicht. | erledigt 2026-12-04 (1ec5e5d) |
| 7 | 2026-12-04 | Eine Ansicht der Golden Copy im Programm: je Plattform der Ordnername in der Golden Copy, Zahl der Spiele, Größe, Medien in `Media`, Stand der `gamelist.xml`; je Spiel die Datei unter ihrem Golden-Copy-Namen, Herkunft (Ordner/Unterordner), Umbenennung und Medien. Dazu eine Taste, die den Golden-Copy-Ordner der markierten Plattform im Explorer öffnet. Im Fenster und in der Terminal-Version. | erledigt 2026-12-04 (9296fe9) |
| 8 | 2026-12-04 | Profile für die Targets: je Zielgerät mehrere Profile, die aus der Golden Copy auswählen (Genres, Konsolen-Jahre, Plattformen, Höchstgröße nach Bewertung), abgelegt in `Targets/<Gerät>/<Profil>`, angelegt im Programm beim Export. Konzept und Entscheidungen: `docs/target-profiles-plan.md`. | offen |

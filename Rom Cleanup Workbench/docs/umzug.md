# Ein Game-Repository an einen anderen Ort umziehen

[English](moving.md)

Diese Anleitung zeigt, wie du ein Game-Repository von Hand in einen anderen Ordner oder auf ein anderes Laufwerk bringst, etwa von der Festplatte auf ein NAS. Du kopierst, vergleichst, passt die Pfade in der Datenbank an und prüfst das Ergebnis mit `F12`. Das alte Game-Repository bleibt bis zum Schluss unverändert liegen, du kannst also jederzeit zurück.

**Warum Kopieren allein nicht reicht:** Die Datenbank merkt sich für Bilder, Videos und Anleitungen aus dem Ordner `Donor Media` den vollständigen Pfad. Ohne Anpassung sucht das Programm sie weiter am alten Ort.

**Wofür die Anleitung gilt:**

- Alter und neuer Ort gehören zum selben Betriebssystem. Ein Game-Repository, das unter Windows angelegt wurde, öffnet sich nicht unter Linux und umgekehrt.
- Deine Sammlung (der `roms`-Ordner) und eingebundene Sammlungen bleiben, wo sie sind. Nur eine Sammlung, die im Game-Repository selbst liegt (`Originals`), zieht mit um.
- Der neue Ordner liegt nicht in der Sammlung.

In den Beispielen ist `C:\Spiele\Game-Repository` der alte und `D:\Spiele\Game-Repository` der neue Ordner. Setze überall deine eigenen ein.

## Was du brauchst

- Am neuen Ort so viel freien Platz, wie das Game-Repository groß ist.
- Ein Programm, das SQL-Befehle in einer SQLite-Datenbank ausführt, zum Beispiel den kostenlosen [DB Browser for SQLite](https://sqlitebrowser.org/) (ab Version 3.12.2).

## 1. Vorbereiten

1. Drücke im alten Game-Repository noch einmal `F12`, bis die Golden Copy aktuell ist. Dann ist jede spätere Abweichung eine Folge des Umzugs.
2. Beende Rom Cleanup Workbench und lass es bis Schritt 5 geschlossen.
3. Lege den neuen Ordner an. Er muss leer sein.

## 2. Kopieren

Die Dateien müssen ihr Änderungsdatum behalten, denn daran erkennt das Programm, was aktuell ist.

**Windows (PowerShell):**

```powershell
robocopy "C:\Spiele\Game-Repository" "D:\Spiele\Game-Repository" /E /COPY:DAT /DCOPY:DAT /MT:16 /R:3 /W:5 /NP /NFL /NDL
```

In der Zusammenfassung am Ende muss unter `FEHLER` überall 0 stehen.

**Linux:**

```sh
rsync -a "/spiele/Game-Repository/" "/nas/Game-Repository/"
```

Die Schrägstriche am Ende gehören bei `rsync` dazu.

## 3. Vergleichen

**Windows (PowerShell):** Das Skript liest jede Datei an beiden Orten und nennt jede, die fehlt oder einen anderen Inhalt hat. Bei einem großen Game-Repository kann das Stunden dauern.

```powershell
$alt = 'C:\Spiele\Game-Repository'
$neu = 'D:\Spiele\Game-Repository'
Get-ChildItem -LiteralPath $alt -Recurse -File -Force | ForEach-Object {
    $kopie = $neu + $_.FullName.Substring($alt.Length)
    if (-not (Test-Path -LiteralPath $kopie)) { "fehlt:  $kopie" }
    elseif ((Get-FileHash -LiteralPath $_.FullName).Hash -ne (Get-FileHash -LiteralPath $kopie).Hash) { "anders: $kopie" }
}
'Vergleich fertig'
```

Schreibe die beiden Ordner hier ohne Schrägstrich am Ende.

**Linux:**

```sh
rsync -a --checksum --dry-run --itemize-changes "/spiele/Game-Repository/" "/nas/Game-Repository/"
```

Nennt der Vergleich keine Datei, ist die Kopie vollständig. Sonst wiederhole Schritt 2 und vergleiche noch einmal.

## 4. Pfade in der Datenbank anpassen

Geändert wird nur die **Kopie**, also `Database\rom_cleanup_workbench.sqlite` im **neuen** Ordner. Geht etwas schief, kopierst du diese eine Datei noch einmal vom alten Ort und beginnst Schritt 4 von vorn.

1. Öffne die Datei im DB Browser mit `Datenbank öffnen` und wechsle zum Reiter `SQL ausführen`.
2. Füge die folgenden Befehle ein. Trage in der Zeile mit `VALUES` deinen alten und deinen neuen Ordner ein, **beide mit Schrägstrich am Ende**. Enthält ein Ordnername ein `'`, schreibe es doppelt (`''`).
3. Führe alles zusammen aus.
4. Speichere mit `Änderungen schreiben`.

```sql
CREATE TEMP TABLE umzug (alt TEXT, neu TEXT);
INSERT INTO umzug VALUES ('C:\Spiele\Game-Repository\', 'D:\Spiele\Game-Repository\');

-- Dieselben Ordner mit / statt \ : die Datenbank kann beide Schreibweisen enthalten.
INSERT INTO umzug SELECT replace(alt, '\', '/'), replace(neu, '\', '/')
  FROM umzug WHERE instr(alt, '\') > 0;

UPDATE media SET path = u.neu || substr(path, length(u.alt) + 1)
  FROM umzug AS u WHERE substr(path, 1, length(u.alt)) = u.alt COLLATE NOCASE;

UPDATE media SET kept_from = u.neu || substr(kept_from, length(u.alt) + 1)
  FROM umzug AS u WHERE substr(kept_from, 1, length(u.alt)) = u.alt COLLATE NOCASE;

UPDATE golden_files SET source = u.neu || substr(source, length(u.alt) + 1)
  FROM umzug AS u WHERE substr(source, 1, length(u.alt)) = u.alt COLLATE NOCASE;
```

Unter Linux stehen in der Zeile mit `VALUES` Pfade mit `/`, etwa `'/spiele/Game-Repository/'`. Alles andere bleibt gleich.

**Prüfen, ob noch etwas auf den alten Ort zeigt.** Führe danach diese Abfrage aus, wieder mit deinem alten Ordner in der ersten Zeile, diesmal mit `/` statt `\`:

```sql
WITH alt(ordner) AS (VALUES ('C:/Spiele/Game-Repository/'))
SELECT 'media.path' AS stelle, count(*) AS anzahl FROM media, alt
  WHERE instr(lower(replace(path, '\', '/')), lower(ordner)) = 1
UNION ALL SELECT 'media.kept_from', count(*) FROM media, alt
  WHERE instr(lower(replace(kept_from, '\', '/')), lower(ordner)) = 1
UNION ALL SELECT 'golden_files.source', count(*) FROM golden_files, alt
  WHERE instr(lower(replace(source, '\', '/')), lower(ordner)) = 1;
```

Jede Zeile muss 0 zeigen. Schließe danach die Datenbank im DB Browser.

## 5. Am neuen Ort öffnen und prüfen

1. Benenne den alten Ordner um, etwa in `Game-Repository-alt`. So fällt sofort auf, wenn noch etwas dort gesucht wird.
2. Starte Rom Cleanup Workbench und wähle den neuen Ordner, in der Übersicht mit `f` oder `Ordner...`. Das Programm merkt ihn sich für den nächsten Start.
3. Sieh dir einige Spiele an, die Bilder haben.
4. Drücke `F12`. Weil sich die Pfade geändert haben, vergleicht das Programm dieses eine Mal mehr Dateien als sonst; das kann einige Minuten dauern. Am Ende sollte stehen, dass die Golden Copy aktuell ist.

Will `F12` stattdessen viele Dateien kopieren oder entfernen, antworte mit Nein. Dann stimmt meist ein Pfad aus Schritt 4 nicht, oder die Dateien haben beim Kopieren ihr Änderungsdatum verloren.

## 6. Das alte Game-Repository löschen

Lösche den alten Ordner erst, wenn Schritt 5 ohne Auffälligkeiten durch ist. Das lässt sich nicht rückgängig machen. Arbeite bis dahin nicht mehr im alten Ordner, sonst laufen die beiden Fassungen auseinander.

**Zurück zum alten Ort:** Solange der alte Ordner da ist, gib ihm seinen alten Namen und öffne ihn wieder. An ihm wurde nichts geändert.

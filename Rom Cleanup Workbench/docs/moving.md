# Moving a game repository to another place

[Deutsch](umzug.md)

This guide shows how to move a game repository by hand to another folder or another drive, for example from the hard disk to a NAS. You copy it, compare the copy, adjust the paths in the database and check the result with `F12`. The old game repository stays unchanged until the very end, so you can go back at any time.

**Why copying alone is not enough:** the database keeps the full path of the pictures, videos and manuals in the folder `Donor Media`. Without the adjustment the program goes on looking for them in the old place.

**What the guide applies to:**

- The old and the new place belong to the same operating system. A game repository created under Windows does not open under Linux, and the other way round.
- Your collection (the `roms` folder) and included collections stay where they are. Only a collection that lies in the game repository itself (`Originals`) moves with it.
- The new folder does not lie in the collection.

In the examples `C:\Games\Game-Repository` is the old folder and `D:\Games\Game-Repository` the new one. Put your own folders in their place everywhere.

## What you need

- As much free space in the new place as the game repository takes up.
- A program that runs SQL commands in an SQLite database, for example the free [DB Browser for SQLite](https://sqlitebrowser.org/) (version 3.12.2 or later).

## 1. Prepare

1. Press `F12` in the old game repository once more until the golden copy is up to date. Any difference later on then comes from the move.
2. Close Rom Cleanup Workbench and leave it closed until step 5.
3. Create the new folder. It must be empty.

## 2. Copy

The files must keep their modification dates, because the program uses them to tell what is up to date.

**Windows (PowerShell):**

```powershell
robocopy "C:\Games\Game-Repository" "D:\Games\Game-Repository" /E /COPY:DAT /DCOPY:DAT /MT:16 /R:3 /W:5 /NP /NFL /NDL
```

In the summary at the end, every number under `FAILED` must be 0.

**Linux:**

```sh
rsync -a "/games/Game-Repository/" "/nas/Game-Repository/"
```

With `rsync` the slashes at the end are needed.

## 3. Compare

**Windows (PowerShell):** the script reads every file in both places and names each one that is missing or has other content. With a large game repository this can take hours.

```powershell
$old = 'C:\Games\Game-Repository'
$new = 'D:\Games\Game-Repository'
Get-ChildItem -LiteralPath $old -Recurse -File -Force | ForEach-Object {
    $copy = $new + $_.FullName.Substring($old.Length)
    if (-not (Test-Path -LiteralPath $copy)) { "missing:   $copy" }
    elseif ((Get-FileHash -LiteralPath $_.FullName).Hash -ne (Get-FileHash -LiteralPath $copy).Hash) { "different: $copy" }
}
'Comparison finished'
```

Write the two folders without a slash at the end here.

**Linux:**

```sh
rsync -a --checksum --dry-run --itemize-changes "/games/Game-Repository/" "/nas/Game-Repository/"
```

If the comparison names no file, the copy is complete. Otherwise repeat step 2 and compare again.

## 4. Adjust the paths in the database

Only the **copy** is changed, that is `Database\rom_cleanup_workbench.sqlite` in the **new** folder. If something goes wrong, copy this one file from the old place again and start step 4 from the beginning.

1. Open the file in DB Browser with `Open Database` and go to the tab `Execute SQL`.
2. Paste the following commands. In the line with `VALUES`, enter your old and your new folder, **both with a slash at the end**. If a folder name contains a `'`, write it twice (`''`).
3. Run everything together.
4. Save with `Write Changes`.

```sql
CREATE TEMP TABLE move (old TEXT, new TEXT);
INSERT INTO move VALUES ('C:\Games\Game-Repository\', 'D:\Games\Game-Repository\');

-- The same folders with / instead of \ : the database may contain both spellings.
INSERT INTO move SELECT replace(old, '\', '/'), replace(new, '\', '/')
  FROM move WHERE instr(old, '\') > 0;

UPDATE media SET path = m.new || substr(path, length(m.old) + 1)
  FROM move AS m WHERE substr(path, 1, length(m.old)) = m.old COLLATE NOCASE;

UPDATE media SET kept_from = m.new || substr(kept_from, length(m.old) + 1)
  FROM move AS m WHERE substr(kept_from, 1, length(m.old)) = m.old COLLATE NOCASE;

UPDATE golden_files SET source = m.new || substr(source, length(m.old) + 1)
  FROM move AS m WHERE substr(source, 1, length(m.old)) = m.old COLLATE NOCASE;
```

Under Linux the line with `VALUES` holds paths with `/`, such as `'/games/Game-Repository/'`. Everything else stays the same.

**Check whether anything still points to the old place.** Then run this query, again with your old folder in the first line, this time with `/` instead of `\`:

```sql
WITH old(start) AS (VALUES ('C:/Games/Game-Repository/'))
SELECT 'media.path' AS place, count(*) AS number FROM media, old
  WHERE instr(lower(replace(path, '\', '/')), lower(start)) = 1
UNION ALL SELECT 'media.kept_from', count(*) FROM media, old
  WHERE instr(lower(replace(kept_from, '\', '/')), lower(start)) = 1
UNION ALL SELECT 'golden_files.source', count(*) FROM golden_files, old
  WHERE instr(lower(replace(source, '\', '/')), lower(start)) = 1;
```

Every line must show 0. Then close the database in DB Browser.

## 5. Open it in the new place and check

1. Rename the old folder, for example to `Game-Repository-old`. If something is still looked for there, you notice at once.
2. Start Rom Cleanup Workbench and choose the new folder, in the overview with `f` or `Folder...`. The program remembers it for the next start.
3. Look at some games that have pictures.
4. Press `F12`. Because the paths have changed, the program compares more files than usual this one time; this can take a few minutes. At the end it should say that the golden copy is up to date.

If `F12` wants to copy or remove many files instead, answer No. Then usually a path from step 4 is wrong, or the files lost their modification dates while being copied.

## 6. Delete the old game repository

Delete the old folder only after step 5 has gone through without anything unusual. This cannot be undone. Until then, do not work in the old folder any more, or the two versions drift apart.

**Back to the old place:** as long as the old folder is there, give it its old name and open it again. Nothing in it was changed.

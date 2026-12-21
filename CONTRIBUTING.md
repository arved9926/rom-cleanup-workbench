# Contributing / Mitwirken

[English](#english) · [Deutsch](#deutsch)

## English

Thank you for helping to improve **Rom Cleanup Workbench**! It is in public beta, so reports from real collections and real devices help most.

### Errors, ideas and questions

- **Found an error?** Open a [bug report](https://github.com/arved9926/rom-cleanup-workbench/issues/new?template=bug_report.yml). The form asks for what is needed to reproduce it.
- **An idea or a device you are missing?** Post it under [Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas).
- **Need help?** Ask under [Q&A](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/q-a).
- **An export works on your device?** Tell us under [Show and tell](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/show-and-tell). Onion (Miyoo Mini) has not been tested on a device yet.

You can write in English or German. Please never post ROMs, BIOS files or links to them.

### What happens to a report

Errors come first during the beta; new features have to wait. Fixed errors are named in the notes of the next [release](https://github.com/arved9926/rom-cleanup-workbench/releases).

### Changing the code

Please open an issue or a discussion before a larger change. You need Python 3.10 or newer, and on Linux the package `python3-tk` for the window.

```bash
git clone https://github.com/arved9926/rom-cleanup-workbench.git
cd "rom-cleanup-workbench/Rom Cleanup Workbench"
python -m pip install textual==8.2.8 pillow
python run_tests.py --quick
```

`--quick` leaves out the tests of the terminal version, `--full` runs all of them (about 13 minutes). For every pull request GitHub runs all of them on Windows and Linux.

- The program only **reads** the user's collections. A change must never write, rename or delete anything there.
- New behavior needs a test. Tests only use made-up files, never real games.
- Contributions are licensed under the [GPL-3.0](LICENSE), like the program.

## Deutsch

Danke, dass du hilfst, die **Rom Cleanup Workbench** zu verbessern! Sie ist in der öffentlichen Beta. Am meisten helfen deshalb Berichte von echten Sammlungen und echten Geräten.

### Fehler, Ideen und Fragen

- **Fehler gefunden?** Erstelle eine [Fehlermeldung](https://github.com/arved9926/rom-cleanup-workbench/issues/new?template=bug_report.yml). Das Formular fragt ab, was zum Nachstellen nötig ist.
- **Eine Idee, oder dir fehlt ein Gerät?** Schreib es unter [Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas).
- **Du brauchst Hilfe?** Frag unter [Q&A](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/q-a).
- **Ein Export läuft auf deinem Gerät?** Erzähl es unter [Show and tell](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/show-and-tell). Onion (Miyoo Mini) ist noch auf keinem Gerät geprüft.

Du kannst auf Deutsch oder Englisch schreiben. Bitte niemals ROMs, BIOS-Dateien oder Links dazu posten.

### Was mit einer Meldung passiert

In der Beta gehen Fehler vor, neue Funktionen müssen warten. Behobene Fehler stehen im Text des nächsten [Releases](https://github.com/arved9926/rom-cleanup-workbench/releases).

### Am Code mitarbeiten

Bitte eröffne vor einer größeren Änderung ein Issue oder eine Discussion. Du brauchst Python 3.10 oder neuer, unter Linux für das Fenster auch das Paket `python3-tk`.

```bash
git clone https://github.com/arved9926/rom-cleanup-workbench.git
cd "rom-cleanup-workbench/Rom Cleanup Workbench"
python -m pip install textual==8.2.8 pillow
python run_tests.py --quick
```

`--quick` lässt die Tests der Terminal-Version aus, `--full` nimmt alle (etwa 13 Minuten). Bei jedem Pull Request lässt GitHub alle unter Windows und Linux laufen.

- Das Programm **liest** die Sammlungen der Nutzer nur. Eine Änderung darf dort nie etwas schreiben, umbenennen oder löschen.
- Neues Verhalten braucht einen Test. Tests arbeiten nur mit erfundenen Dateien, nie mit echten Spielen.
- Beiträge stehen wie das Programm unter der [GPL-3.0](LICENSE).

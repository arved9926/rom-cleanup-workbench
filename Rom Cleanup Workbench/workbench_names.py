# Rom Cleanup Workbench
# Copyright (C) 2026 M. Kärcher
#
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License along with this program.
# If not, see <https://www.gnu.org/licenses/>.

"""What the names in game collections mean (Merkliste 266): the subfolders (# PT-BR #, top100, HACKS) and the
tags in brackets (Rev A, [b1], SGB Enhanced).

Everything here explains and decides nothing: which file stays is up to the priority list. The texts stand
here in English and German, those of the other languages in workbench_names_texts.
"""
from __future__ import annotations

import re

from translations import current_language
from workbench_names_texts import TEXTS

_BRACKETS = re.compile(r"\(([^()]*)\)|\[([^\[\]]*)\]")
_OTHERS = ("it", "es", "fr", "ja")  # their order in TEXTS
_COMMON = 0.8  # what this share of a folder's games has in common stands above the list, not in every line


def _text(texts) -> str:
    """texts: (English, German); the other languages by the English text."""
    language = current_language()
    if language == "de":
        return texts[1]
    others = TEXTS.get(texts[0])
    return others[_OTHERS.index(language)] if others and language in _OTHERS else texts[0]


# Folder name without # and spaces around it, in small letters -> (short text, what else is known); each
# (English, German).
_FOLDERS = {
    "dynavision": (
        ("a Brazilian NES clone", "brasilianischer NES-Nachbau"),
        ("Mostly for collectors: many of these games are in the NES collection under their real names. The Dynavision "
         "by Dynacom was sold in Brazil; the real name stands behind a game where it is known.",
         "Vor allem für Sammler: Viele der Spiele gibt es unter ihrem richtigen Namen auch für das NES. Die "
         "Dynavision von Dynacom wurde in Brasilien verkauft; der eigentliche Name steht hinter dem Spiel, soweit er "
         "bekannt ist.")),
    "pt-br": (
        ("Brazilian translations", "brasilianische Übersetzungen"),
        ("Only for those who read Portuguese; everybody else takes the originals. Fans translated these games, not "
         "into Spanish.",
         "Nur für Leute, die Portugiesisch lesen; alle anderen nehmen die Originale. Übersetzt haben Fans, und nicht "
         "ins Spanische.")),
    "super famicom (jp)": (
        ("Japanese games of the SNES", "japanische SNES-Spiele"),
        ("Worth it for games that only came out in Japan, where the SNES is called Super Famicom. With (T) in the "
         "name they are probably translated, without it mostly in Japanese.",
         "Lohnt sich für Spiele, die nur in Japan erschienen; dort heißt das SNES Super Famicom. Mit (T) im Namen "
         "sind sie vermutlich übersetzt, ohne meist auf Japanisch.")),
    "hacks": (
        ("games changed by fans", "von Fans veränderte Spiele"),
        ("For fans who know the originals already: other levels, characters or rules. Whoever only wants the classics "
         "can leave the folder out.",
         "Für Fans, die die Originale schon kennen: andere Level, Figuren oder Regeln. Wer nur die Klassiker möchte, "
         "kann den Ordner draußen lassen.")),
    "top100": (
        ("a list of 100 recommended games", "eine Liste mit 100 empfohlenen Spielen"),
        ("A good start for those who do not know what to play. "
         "Such lists usually name good games, but that is no guarantee. "
         "The games are usually in the platform's own folder as well.",
         "Ein guter Einstieg, wenn man nicht weiß, was man spielen soll. "
         "Solche Listen nennen in der Regel gute Spiele, eine Garantie ist das nicht. "
         "Die Spiele liegen meist auch im Ordner der Plattform.")),
    "featured games": (
        ("a selection, usually good games", "eine Auswahl, meist gute Spiele"),
        ("A good start for those who do not know what to play. "
         "Such lists usually name good games, but that is no guarantee.",
         "Ein guter Einstieg, wenn man nicht weiß, was man spielen soll. "
         "Solche Listen nennen in der Regel gute Spiele, eine Garantie ist das nicht.")),
    "classic game": (
        ("a selection of classics", "eine Auswahl von Klassikern"),
        ("A good start. Such lists usually name good games, but that is no guarantee. "
         "Some names are loosely translated: the game then has another title.",
         "Ein guter Einstieg. Solche Listen nennen in der Regel gute Spiele, eine Garantie ist das nicht. "
         "Manche Namen sind frei übersetzt, das Spiel heißt dann eigentlich anders.")),
    "gb official game rom complete works": (
        ("all official Game Boy games", "alle offiziellen Game-Boy-Spiele"),
        ("The most complete folder, with many versions of the same game. Cleaning up pays off most here.",
         "Der umfassendste Ordner, mit vielen Fassungen desselben Spiels. Hier lohnt das Aufräumen am meisten.")),
    "gbc official game rom complete works": (
        ("all official Game Boy Color games", "alle offiziellen Game-Boy-Color-Spiele"),
        ("The most complete folder, with many versions of the same game. Cleaning up pays off most here.",
         "Der umfassendste Ordner, mit vielen Fassungen desselben Spiels. Hier lohnt das Aufräumen am meisten.")),
    "games": (
        ("the platform's games", "die Spiele der Plattform"),
        ("Best integrated: the main part of the collection often lies here.",
         "Am besten eingliedern: Hier liegt oft der Hauptteil der Sammlung.")),
    "the king of fighter": (
        ("the King of Fighters series", "die Reihe The King of Fighters"),
        ("Fighting games by SNK with teams of three, a new one every year from 1994 to 2003, fewer since. Changed "
         "editions often lie beside the originals.",
         "Prügelspiele von SNK mit Dreier-Teams, von 1994 bis 2003 jedes Jahr ein neues, danach seltener. Neben den "
         "Originalen liegen oft veränderte Ausgaben.")),
    "metal slug": (
        ("the Metal Slug series", "die Reihe Metal Slug"),
        ("Run and shoot by SNK, since 1996: soldiers, tanks and a lot of humor.",
         "Laufen und Schießen von SNK, seit 1996: Soldaten, Panzer und viel Humor.")),
    "samurai shadow": (
        ("the Samurai Shodown series", "die Reihe Samurai Shodown"),
        ("Fighting games with swords by SNK, since 1993. “Shadow” is a spelling mistake in the folder's name.",
         "Prügelspiele mit Schwertern von SNK, seit 1993. „Shadow“ ist ein Schreibfehler im Namen des Ordners.")),
    "samourai": (
        ("games with samurai and swords", "Spiele mit Samurai und Schwertern"),
        ("Different games on one theme, not a series. The name is the French spelling.",
         "Verschiedene Spiele zu einem Thema, keine Reihe. Der Name ist die französische Schreibweise.")),
    "fatal fury": (
        ("the Fatal Fury series", "die Reihe Fatal Fury"),
        ("Fighting games by SNK, since 1991. Real Bout and Garou belong to it as well.",
         "Prügelspiele von SNK, seit 1991. Auch Real Bout und Garou gehören dazu.")),
    "art of fighting": (
        ("the Art of Fighting series", "die Reihe Art of Fighting"),
        ("Fighting games by SNK, since 1992. Its fighters return in The King of Fighters.",
         "Prügelspiele von SNK, seit 1992. Die Figuren kehren in The King of Fighters wieder.")),
    "mortal kombat": (
        ("the Mortal Kombat series", "die Reihe Mortal Kombat"),
        ("Fighting games by Midway, since 1992, known for filmed fighters and brutal finishing moves.",
         "Prügelspiele von Midway, seit 1992, bekannt für gefilmte Kämpfer und brutale Schlussszenen.")),
    "tmnt": (
        ("the Teenage Mutant Ninja Turtles games", "Spiele mit den Teenage Mutant Ninja Turtles"),
        ("Mostly the arcade games by Konami, for up to four players side by side. In Europe the turtles were first "
         "called Hero Turtles.",
         "Meist die Arcade-Spiele von Konami, bei denen bis zu vier Spieler zusammen kämpfen. In Europa hießen die "
         "Schildkröten anfangs Hero Turtles.")),
    "simpsons": (
        ("games with the Simpsons", "Spiele mit den Simpsons"),
        ("Best known is the arcade game by Konami from 1991, for up to four players.",
         "Am bekanntesten ist das Arcade-Spiel von Konami von 1991 für bis zu vier Spieler.")),
    "streetfighter": (
        ("the Street Fighter series", "die Reihe Street Fighter"),
        ("Fighting games by Capcom, since 1987. Many editions of the second part, the Alpha games and meetings with "
         "other series belong to it.",
         "Prügelspiele von Capcom, seit 1987. Dazu gehören viele Ausgaben von Teil 2, die Alpha-Spiele und Treffen "
         "mit anderen Reihen.")),
    "megaman": (
        ("the Mega Man series", "die Reihe Mega Man"),
        ("Jump and shoot by Capcom, since 1987: whoever beats a boss gets its weapon. Mega Man X and Zero are series "
         "that grew out of it. He is called Rockman in Japan.",
         "Springen und Schießen von Capcom, seit 1987: Wer einen Endgegner besiegt, bekommt dessen Waffe. Mega Man X "
         "und Zero sind Ableger. In Japan heißt er Rockman.")),
    "bomberman": (
        ("the Bomberman series", "die Reihe Bomberman"),
        ("All parts go back to the same basic game by Hudson Soft from 1983: you lay bombs in a maze to blow up walls "
         "and opponents. Best known for its rounds with several players.",
         "Alle Teile gehen auf dasselbe Grundspiel von Hudson Soft aus dem Jahr 1983 zurück: Man legt Bomben in einem "
         "Labyrinth und sprengt Mauern und Gegner. Beliebt vor allem zu mehreren.")),
    "donkey": (
        ("the Donkey Kong series", "die Reihe Donkey Kong"),
        ("It goes back to Nintendo's arcade game from 1981, in which Mario climbs up to the ape. Later the ape became "
         "the hero himself, in Donkey Kong Country and Donkey Kong Land.",
         "Sie geht auf Nintendos Arcade-Spiel von 1981 zurück, in dem Mario zum Affen hinaufklettert. Später wurde "
         "der Affe selbst zum Helden, in Donkey Kong Country und Donkey Kong Land.")),
    "19xx": (
        ("the shooters 1942, 1943 and so on", "die Reihe 1942, 1943 und so weiter"),
        ("Shooters by Capcom with planes of the Second World War, since 1984. The similar Strikers 1945 by Psikyo "
         "often lies there too.",
         "Ballerspiele von Capcom mit Flugzeugen des Zweiten Weltkriegs, seit 1984. Oft liegt auch das ähnliche "
         "Strikers 1945 von Psikyo dabei.")),
    "pacman": (
        ("Pac-Man and similar maze games", "Pac-Man und ähnliche Labyrinthspiele"),
        ("The basic game is Pac-Man by Namco from 1980: eat dots, avoid ghosts. Many other makers built on that idea.",
         "Das Grundspiel ist Pac-Man von Namco von 1980: Punkte fressen, Geistern ausweichen. Viele andere Hersteller "
         "bauten auf dieser Idee auf.")),
    "galaga": (
        ("Galaga and similar space shooters", "Galaga und ähnliche Weltraumspiele"),
        ("Named after Galaga by Namco from 1981: a ship at the bottom shoots at rows of attackers above, as in Space "
         "Invaders.",
         "Benannt nach Galaga von Namco von 1981: Ein Schiff am unteren Rand schießt auf Reihen von Angreifern "
         "darüber, wie in Space Invaders.")),
    "pang": (
        ("Pang and similar games of skill", "Pang und ähnliche Geschicklichkeitsspiele"),
        ("In Pang from 1989 you shoot bouncing balls into ever smaller ones. It is called Pomping World in Japan and "
         "Buster Bros. in the USA. Ball and block games such as Arkanoid often lie there too.",
         "In Pang von 1989 zerschießt man springende Bälle in immer kleinere. Es heißt in Japan Pomping World, in den "
         "USA Buster Bros. Oft liegen auch Ball- und Blockspiele wie Arkanoid dabei.")),
    "pinball": (
        ("pinball games", "Flipperspiele"),
        ("Different pinball games on one theme, not a series.",
         "Verschiedene Flipper zu einem Thema, keine Reihe.")),
    "superheroes": (
        ("games with superheroes", "Spiele mit Superhelden"),
        ("Different games on one theme, not a series: comic and film heroes such as Batman, Superman or the Punisher.",
         "Verschiedene Spiele zu einem Thema, keine Reihe: Helden aus Comic und Film wie Batman, Superman oder der "
         "Punisher.")),
    "runandgun": (
        ("run and shoot", "Laufen und Schießen"),
        ("Different action games of one kind, not a series: you run through the level and shoot at everything, as in "
         "Contra or Metal Slug.",
         "Verschiedene Actionspiele einer Art, keine Reihe: Man läuft durch das Level und schießt auf alles, wie in "
         "Contra oder Metal Slug.")),
    "shmups": (
        ("shooters with spaceships or planes", "Ballerspiele mit Raumschiff oder Flugzeug"),
        ("Different games of one kind, not a series. Whoever likes Galaga is right here.",
         "Verschiedene Spiele einer Art, keine Reihe. Wer Galaga mag, ist hier richtig.")),
    "mame2003": (
        ("for the emulator MAME 2003", "für den Emulator MAME 2003"),
        ("Arcade games often only run with the emulator they were made for, so better not mix them with other arcade "
         "folders.",
         "Arcade-Spiele laufen oft nur mit dem Emulator, für den sie gemacht sind. Darum besser nicht mit anderen "
         "Arcade-Ordnern mischen.")),
    "mame2003-plus": (
        ("for the emulator MAME 2003-Plus", "für den Emulator MAME 2003-Plus"),
        ("Arcade games often only run with the emulator they were made for, so better not mix them with other arcade "
         "folders.",
         "Arcade-Spiele laufen oft nur mit dem Emulator, für den sie gemacht sind. Darum besser nicht mit anderen "
         "Arcade-Ordnern mischen.")),
    "mame2010": (
        ("for the emulator MAME 2010", "für den Emulator MAME 2010"),
        ("Arcade games often only run with the emulator they were made for, so better not mix them with other arcade "
         "folders.",
         "Arcade-Spiele laufen oft nur mit dem Emulator, für den sie gemacht sind. Darum besser nicht mit anderen "
         "Arcade-Ordnern mischen.")),
    "advmame": (
        ("for the emulator AdvanceMAME", "für den Emulator AdvanceMAME"),
        ("Arcade games often only run with the emulator they were made for, so better not mix them with other arcade "
         "folders.",
         "Arcade-Spiele laufen oft nur mit dem Emulator, für den sie gemacht sind. Darum besser nicht mit anderen "
         "Arcade-Ordnern mischen.")),
    "fba": (
        ("for the emulator Final Burn Alpha", "für den Emulator Final Burn Alpha"),
        ("Arcade games often only run with the emulator they were made for, so better not mix them with other arcade "
         "folders. Its successor is FinalBurn Neo.",
         "Arcade-Spiele laufen oft nur mit dem Emulator, für den sie gemacht sind. Darum besser nicht mit anderen "
         "Arcade-Ordnern mischen. Der Nachfolger heißt FinalBurn Neo.")),
    "fbneo": (
        ("for the emulator FinalBurn Neo", "für den Emulator FinalBurn Neo"),
        ("Arcade games often only run with the emulator they were made for, so better not mix them with other arcade "
         "folders.",
         "Arcade-Spiele laufen oft nur mit dem Emulator, für den sie gemacht sind. Darum besser nicht mit anderen "
         "Arcade-Ordnern mischen.")),
    "daphne": (
        ("laserdisc games such as Dragon's Lair", "Laserdisc-Spiele wie Dragon's Lair"),
        ("Nice to look at, but special: you only react to a film at the right moment. Each game needs its whole "
         "folder.",
         "Schön anzusehen, aber eigen: Man reagiert nur im richtigen Moment auf einen Film. Jedes Spiel braucht "
         "seinen ganzen Ordner.")),
}
# Other names of the same folders
_FOLDERS |= {other: _FOLDERS[name] for other, name in {
    "kof": "the king of fighter", "metal": "metal slug", "fatalfury": "fatal fury", "mk": "mortal kombat"}.items()}
_LETTER = (("games by their first letter", "Spiele nach dem Anfangsbuchstaben"),
           ("Best integrated: the letters only keep the list tidy.",
            "Am besten eingliedern: Die Buchstaben dienen nur der Übersicht."))

# A country or region written out or in its old short form -> (English, German)
_COUNTRIES = {
    "USA": ("USA", "USA"), "Japan": ("Japan", "Japan"), "Europe": ("Europe", "Europa"),
    "World": ("worldwide", "weltweit"), "Asia": ("Asia", "Asien"), "Germany": ("Germany", "Deutschland"),
    "France": ("France", "Frankreich"), "Spain": ("Spain", "Spanien"), "Italy": ("Italy", "Italien"),
    "Korea": ("Korea", "Korea"), "China": ("China", "China"), "Brazil": ("Brazil", "Brasilien"),
    "Australia": ("Australia", "Australien"), "Canada": ("Canada", "Kanada"), "Taiwan": ("Taiwan", "Taiwan"),
    "J": ("Japan", "Japan"), "U": ("USA", "USA"), "E": ("Europe", "Europa"), "W": ("worldwide", "weltweit"),
    "JU": ("Japan, USA", "Japan, USA"), "UE": ("USA, Europe", "USA, Europa"),
}
_LANGUAGES = {
    "En": ("English", "Englisch"), "Fr": ("French", "Französisch"), "De": ("German", "Deutsch"),
    "Es": ("Spanish", "Spanisch"), "It": ("Italian", "Italienisch"), "Nl": ("Dutch", "Niederländisch"),
    "Sv": ("Swedish", "Schwedisch"), "Pt": ("Portuguese", "Portugiesisch"), "Ja": ("Japanese", "Japanisch"),
    "Da": ("Danish", "Dänisch"), "No": ("Norwegian", "Norwegisch"), "Pt-BR": ("Brazilian Portuguese",
                                                                              "brasilianisches Portugiesisch"),
}
# The tag as it stands in round brackets, case ignored -> (English, German)
_ROUND = {
    "pt-br": ("translated into Brazilian Portuguese", "ins brasilianische Portugiesisch übersetzt"),
    "br": ("Brazilian: translation or release, in Portuguese",
           "brasilianisch: Übersetzung oder Ausgabe, auf Portugiesisch"),
    "t": ("probably translated, often into English", "vermutlich übersetzt, oft ins Englische"),
    "translated en": ("translated into English", "ins Englische übersetzt"),
    "chinese version": ("Chinese version", "chinesische Fassung"),
    "ch": ("China", "China"),
    "unknown": ("country unknown, usually a curiosity", "Land unbekannt, meist eine Kuriosität"),
    "sgb enhanced": ("frame and colors on the Super Game Boy, otherwise the same",
                     "Rahmen und Farben am Super Game Boy, sonst gleich"),
    "gb compatible": ("ran on the old Game Boy too, no matter today",
                      "lief auch auf dem alten Game Boy, heute ohne Bedeutung"),
    "rumble version": ("cartridge with vibration, plays as usual", "Modul mit Vibration, spielt sich normal"),
    "pal": ("PAL, 50 Hz: hardly matters today", "PAL, 50 Hz: heute kaum noch von Bedeutung"),
    "ntsc": ("NTSC, 60 Hz: hardly matters today", "NTSC, 60 Hz: heute kaum noch von Bedeutung"),
    "unl": ("sold without a licence, quality varies", "ohne Lizenz verkauft, Qualität schwankt"),
    "pirate": ("illicit edition, better take the original", "unerlaubte Ausgabe, besser das Original nehmen"),
    "pd": ("by hobbyists, often only a small demonstration", "von Hobby-Entwicklern, oft nur eine kleine Vorführung"),
    "hack": ("changed by fans, for those who know the original", "von Fans verändert, für Kenner des Originals"),
    "np": ("from a Japanese loading service, a normal game", "aus einem japanischen Ladedienst, ein normales Spiel"),
    "virtual console": ("later Nintendo download, plays like the original",
                        "späterer Nintendo-Download, spielt sich wie das Original"),
    "switch online": ("later Nintendo edition, plays like the original",
                      "spätere Nintendo-Ausgabe, spielt sich wie das Original"),
    "gamecube edition": ("from a GameCube game, plays like the original",
                         "aus einem GameCube-Spiel, spielt sich wie das Original"),
    "pc10": ("arcade edition, better take the normal one", "Automaten-Ausgabe, besser die normale nehmen"),
    "enhancement chip": ("no game, but some emulators need it: keep it",
                         "kein Spiel, aber manche Emulatoren brauchen es: behalten"),
    "sachen": ("by Sachen, Taiwan", "von Sachen, Taiwan"),
    "gluk video": ("by Gluk Video, Spain", "von Gluk Video, Spanien"),
    "vtech": ("by VTech", "von VTech"),
    "sample": ("sample, usually only a part of the game", "Muster, meist nur ein Teil des Spiels"),
    "demo": ("demo, only a part of the game", "Demo, nur ein Teil des Spiels"),
    "prototype": ("never released, often the only version: keep it",
                  "nie erschienen, oft die einzige Fassung: behalten"),
    "prg0": ("first edition, PRG1 is better", "Erstausgabe, PRG1 ist besser"),
    "prg1": ("revised, the better choice", "überarbeitet, die bessere Wahl"),
}
_SQUARE = {  # letter -> meaning; a number behind it only counts the copies
    "!": ("verified copy, the best choice", "geprüfte Kopie, die beste Wahl"),
    "!p": ("best copy known so far", "beste bisher bekannte Kopie"),
    "b": ("faulty copy, better take another", "fehlerhafte Kopie, besser eine andere nehmen"),
    "o": ("file too big, plays normally", "Datei unnötig groß, spielt sich normal"),
    "a": ("other original version, no fault", "andere Originalfassung, kein Fehler"),
    "p": ("copy of a pirate edition, usually playable", "Kopie einer Raubkopie, meist spielbar"),
    "h": ("changed copy, better take the original", "veränderte Kopie, besser das Original nehmen"),
    "t": ("with a cheat menu", "mit Schummelmenü"),
    "f": ("adapted so that it runs", "angepasst, damit es läuft"),
    "bios": ("system file, no game: keep it", "Systemdatei, kein Spiel: behalten"),
}
_TRANSLATED = {"chi": ("Chinese", "Chinesisch"), "rus": ("Russian", "Russisch"),
               "bra": ("Brazilian Portuguese", "brasilianisches Portugiesisch"),
               "por": ("Portuguese", "Portugiesisch"), "eng": ("English", "Englisch"),
               "fre": ("French", "Französisch"), "ger": ("German", "Deutsch"), "spa": ("Spanish", "Spanisch"),
               "ita": ("Italian", "Italienisch"), "br": ("Brazilian Portuguese", "brasilianisches Portugiesisch")}
# Names on Dynacom's cartridges -> the game: the first six proved by the same checksum
_DYNAVISION = {
    "skiing": "Slalom", "spar": "Urban Champion", "duck": "Duck Maze", "surface fire": "Millipede",
    "skate board wood": "Town & Country Surf Designs - Wood & Water Rage", "tetris ii": "Tetris",
}
_DYNAVISION_PROBABLE = {
    "bookyman": "Brush Roller", "rogebrer": "Mario Bros.", "bomb": "Chack'n Pop", "wars": "Penguin-Kun Wars",
    "space et": "Space Invaders", "rescue kuck": "Donkey Kong Jr.", "wrestle": "Kinnikuman - Muscle Tag Match",
    "cobra of sky": "Raid on Bungeling Bay", "milk & nuts": "Nuts & Milk", "chall enger": "Challenger",
}


def _folder(key: str):
    name = key.rsplit("/", 1)[-1].strip("# ").casefold()
    return _LETTER if re.fullmatch("[a-z]", name) else _FOLDERS.get(name)


def folder_note(key: str) -> str:
    """What stands beside a subfolder in the overview: famicom/HACKS -> "games changed by fans"; "" if unknown."""
    known = _folder(key)
    return _text(known[0]) if known else ""


def folder_details(key: str) -> str:
    """The short text as a sentence, and what else is known about the folder."""
    known = _folder(key)
    if not known:
        return ""
    short = _text(known[0])
    stop = "。" if current_language() == "ja" else ". "  # Japanese sentences stand without a space between them
    return (short[0].upper() + short[1:] + stop + (_text(known[1]) if known[1] else "")).rstrip()


def tag_notes(filename: str) -> list[str]:
    """The meanings of the tags in a file's name, in their order; what is unknown is left out."""
    notes = []
    for match in _BRACKETS.finditer(filename):
        note = _round(match[1].strip()) if match[1] is not None else _square(match[2].strip())
        if note and note not in notes:
            notes.append(note)
    return notes


def _round(tag: str) -> str:
    parts = [part.strip() for part in tag.split(",")]
    if all(part in _COUNTRIES for part in parts):
        return _text(("release: ", "Ausgabe: ")) + ", ".join(_text(_COUNTRIES[part]) for part in parts)
    if all(part in _LANGUAGES for part in parts):
        return ", ".join(_text(_LANGUAGES[part]) for part in parts)
    low = tag.casefold()
    if low in _ROUND:
        return _text(_ROUND[low])
    if found := re.fullmatch(r"(beta|proto)(?: (\d+))?", low):
        text = (("unfinished, better take the released game", "unfertig, besser die fertige Fassung nehmen")
                if found[1] == "beta"
                else _ROUND["prototype"])
        return (f"{found[1].capitalize()} {found[2]}: " if found[2] else "") + _text(text)
    if found := re.fullmatch(r"rev ?([0-9]+|[a-z])", low):
        return _text(("revised edition {}, the highest is the best",
                      "überarbeitete Ausgabe {}, die höchste ist die beste")).format(
            found[1].upper())
    if found := re.fullmatch(r"(\d+)mb", low):  # 8Mb: megabit
        size = int(found[1]) / 8
        return _text(("{} MB on the cartridge", "{} MB auf dem Modul")).format(
            f"{size:g}".replace(".", _text((".", ","))))
    if found := re.fullmatch(r"(.+) hack", low):
        return _text(("changed by fans, from {}", "von Fans verändert, aus {}")).format(tag[:-5])
    return ""


def _square(tag: str) -> str:
    low = tag.casefold()
    if found := re.match(r"t[+-]([a-z]{2,3})(?![a-z])", low):  # [T-Balboa ...] names the translator
        if language := _TRANSLATED.get(found[1]):
            return _text(("translated: ", "übersetzt: ")) + _text(language)
        return _text(("translated", "übersetzt"))
    if low == "hffe" or re.fullmatch(r"hm\d+", low):
        return _text(("converted for old copying devices, better take the original",
                      "für alte Kopiergeräte umgebaut, besser das Original nehmen"))
    found = re.fullmatch(r"(!p?|bios|[boapfth])\d*", low) if tag == low or tag == "BIOS" else None  # [C] is color
    return _text(_SQUARE[found[1]]) if found else ""


def game_notes(key: str, filename: str) -> list[str]:
    """tag_notes and, in the folder of the Dynavision, the game's real name."""
    notes = tag_notes(filename)
    if key.rsplit("/", 1)[-1].strip("# ").casefold() == "dynavision":
        title = _BRACKETS.sub("", re.sub(r"\.[A-Za-z0-9]{1,4}$", "", filename)).strip().casefold()
        if title in _DYNAVISION:
            notes.insert(0, "= " + _DYNAVISION[title])
        elif title in _DYNAVISION_PROBABLE:
            notes.insert(0, _text(("probably ", "wohl ")) + _DYNAVISION_PROBABLE[title])
    return notes


def shared_notes(notes: list[list[str]]) -> list[tuple[str, int]]:
    """[(meaning, how many games)] of what nearly all games of a folder have in common, the most frequent first."""
    if len(notes) < 3:
        return []
    counts: dict[str, int] = {}
    for own in notes:
        for note in own:
            counts[note] = counts.get(note, 0) + 1
    return sorted(((note, count) for note, count in counts.items() if count >= _COMMON * len(notes)),
                  key=lambda item: -item[1])


def numbered(names: list[str]) -> bool:
    """Whether nearly all names start with a list number (001 Super Mario Land.gb)."""
    return len(names) > 2 and sum(bool(re.match(r"\d{2,4}[ .)_-]", name)) for name in names) >= _COMMON * len(names)

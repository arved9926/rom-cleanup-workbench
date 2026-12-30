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

"""Rom Cleanup Workbench: finds duplicate ROM files in a directory and deletes them on request.

File names: <game name> (region or extra info) (...).<file type>
For each game name the file with the highest region priority is kept, all
others are marked for deletion. Details are in docs/reference.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
import zlib
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath

from translations import DEFAULT_LANGUAGE, LANGUAGES, NO_REGION_WORDS, current_language, set_language, tr
from workbench_regions import BELONGS_TO, LANGUAGES as LANGUAGES_OF_REGIONS, REGIONS, with_letters
from workbench_state import config_folder

NO_REGION = "none"
REVIEW_ALL = "all"
# The state filter a list opens with (workbench_filter.LIST_STATES); without --review it shows every game.
_REVIEW_SCOPES = {REVIEW_ALL: "marked"}
DEFAULT_CONFIG_PATH = config_folder() / "redundanz_config.json"  # next to the program, or in the Docker container's /config
DEFAULT_CONFIG = {
    # Entries after "none", such as "Beta", push a file back (see Config.rank). Japan stays a
    # region there, because it has other spellings: Japanese files come after files without region.
    "region_priority": ["USA", "Europe", NO_REGION, "Japan", "Beta"],
    # Own spellings of a region, beside those the program knows (workbench_regions).
    "region_aliases": {},
    # Extra info that marks a file for deletion (rule 2); none by default, the settings can add some.
    "delete_tags": [],
    "part_tags": ["Disc", "Disk", "CD", "Side", "Seite", "Part", "Teil", "Track"],
    "language": DEFAULT_LANGUAGE,
    # The same game as a plain file and as a ZIP file: false keeps the plain file, true the ZIP.
    "prefer_zip": False,
    # Favorites and played games (gamelist.xml): false only notes them in the list, true keeps them.
    "prefer_played": False,
}

# Brackets with extra information: (USA), [!] and {Hack}.
_TAG_RE = re.compile(r"\(([^()]*)\)|\[([^\[\]]*)\]|\{([^{}]*)\}")
_EXT_RE = re.compile(r"\.[A-Za-z0-9]+$")
# A colon only in a name of the gamelist.xml: "SimAnt : The Electronic Ant Colony" (Merkliste 154).
_SEPARATOR_RE = re.compile("[-_:\uff1a]")
_AND_RE = re.compile(r"\b(?:und|and)\b")
# Apostrophes do not count: Sullivan's = Sullivan`s = Sullivan´s = Sullivan’s = Sullivans.
_APOSTROPHE_RE = re.compile("['`\u00b4\u2019]")
# Roman numerals I to IX as whole words count as numbers: "Final Fantasy VII" = "Final Fantasy 7".
# Not X: "Mega Man X" and "Mega Man 10" are two games.
_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9"}
_ROMAN_RE = re.compile(r"\b(?:viii|vii|vi|iv|ix|v|iii|ii|i)\b")
_AMPERSANDS_RE = re.compile("&+")  # "&&" = "&"
_VERSUS_RE = re.compile(r"\b(?:versus|vs)\b\.?")
# A number in front of the name, such as the "057" of a numbered collection, is no part of it:
# "057 Robocop", "057 - Robocop", "057. Robocop" = "Robocop". Not in "4 in 1", which names the game.
# Two digits and more may stand without a space: "003.Aero Blasters" (Handheld pcengine/Featured Games), but not
# before an extension: "1942.zip.cfg" and "005.state.auto" are files of the games 1942 and 005.
_POINT_NUMBER = (r"\d{2,}\.(?=[^\W\d_])(?!(?i:zip|rar|chd|cue|bin|iso|img|ccd|sub|gdi|m3u|pbp|state\d*|srm|sav|nv|hi|fs|"
                 r"cfg|eep|rtc|mcr|mcd|nes|fds|sfc|smc|gb|gbc|gba|nds|z64|n64|v64|md|gen|smd|sms|gg|pce|sgx|lnx|ngc|ngp|"
                 r"ws|wsc|col|rom|txt|xml|png|jpg|mp4)(?:\.|$))")
_LEADING_NUMBER_RE = re.compile(r"^(?:\d+\.?\s+(?!in\s*\d)(?=\S)|" + _POINT_NUMBER + ")")
_THE_RE = re.compile(r"^the\s+|(?:,\s*|\s+)the,?$")
# In the game name only the form v1.1 counts, so that "Title V2" stays a title of its own.
_NAME_VERSION_RE = re.compile(r"[\s_-]+(v\d+(?:\.\d+)+)$", re.IGNORECASE)
_VERSION_TAG_RE = re.compile(
    r"(?:v|ver\.?|version|rev\.?|revision)\s*(\d+(?:\.\d+)*)|rev(?:ision)?\s+([a-z])",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)*")
_CHUNK_SIZE = 1024 * 1024
_NO_ROM_PREFIX = "gamelist"  # Metadata of frontends such as gamelist.xml: No ROM, so never marked.
_SAVE_FILE_RATIO = 4  # A marked file below 1/4 of the largest file of the game is kept.
_HIDDEN_ATTRIBUTE = 0x2  # FILE_ATTRIBUTE_HIDDEN, the same value as stat.FILE_ATTRIBUTE_HIDDEN.
_ZIP_DEFECT_ERRORS = (zipfile.BadZipFile, EOFError, zlib.error)
# These errors say nothing about the archive: The file may be locked or use a
# method Python does not know, such as Deflate64 in large Windows ZIPs.
_ZIP_READ_ERRORS = (RuntimeError, NotImplementedError, OSError)


def settle_kept_by_hand(entry) -> None:
    """A file kept by hand that stays kept: no longer a pending change, but named as such."""
    entry.kept_by_hand = True
    if not _has_note(entry.notes, "kept_by_hand"):
        entry.notes.insert(0, Note("kept_by_hand"))


class Note(str):
    """A note as shown, in the current language; kind is the same in every language.

    The rules ask for the kind, never for the text, so that every language decides the same way.
    """

    kind: str

    def __new__(cls, kind: str, **values) -> "Note":
        note = super().__new__(cls, tr("note." + kind, **values))
        note.kind = kind
        note.values = values  # kept, so that a note can be stored and shown again
        return note


def _has_note(notes, *kinds: str) -> bool:
    return any(getattr(note, "kind", None) in kinds for note in notes)


def normalize(text: str) -> str:
    """Unifies text for comparisons (MaME = MAME = mame)."""
    return " ".join(text.split()).casefold()


def game_key(game: str) -> str:
    """Comparison key: "&" = "&&" = "und" = "and", "vs" = "vs." = "versus", "Sullivan's" = "Sullivans",
    "The X" = "X The" = "X, The" = "X", "057 X" = "X", "X VII" = "X 7" (I to IX) and
    "Pac-Man" = "Pac Man" = "Pac_Man" = "PacMan"; "Ultima : Exodus" = "Ultima - Exodus".

    "und" becomes "&" so that "H & M" does not turn into "Hund M" once the spaces are removed.
    """
    text = normalize(_SEPARATOR_RE.sub(" ", _AMPERSANDS_RE.sub(" & ", _APOSTROPHE_RE.sub("", game))))
    text = _LEADING_NUMBER_RE.sub("", text)
    # After the number in front: "I Robot" is a name, not the number 1 in front of "Robot".
    text = _ROMAN_RE.sub(lambda match: _ROMAN[match.group()], text)
    key = _VERSUS_RE.sub("vs", text)
    key = _AND_RE.sub("&", key)
    key = _THE_RE.sub("", key) or key
    # Names made only of separators stay titles of their own instead of collapsing into an empty name.
    return key.replace(" ", "") or normalize(game)


# The same number with what separates it from the name: "073 ", "073 - ", "073_", "073.". In a game's name or title,
# and in a file name, where "720.nv" and "005.state.auto" are a number and an extension.
_GAME_NUMBER_RE = re.compile(r"^(?:\d+\.?[\s_-]+|" + _POINT_NUMBER + ")")
_FILE_NUMBER_RE = re.compile(r"^(?:\d+\.?[\s_-]+|" + _POINT_NUMBER + r"(?!\w+$))")
# Files that name other files in their content: renaming those files would break them.
_INDEX_SUFFIXES = {".cue", ".gdi", ".m3u", ".mds", ".toc", ".ccd"}


def has_leading_number(game: str) -> bool:
    """True for "073 Batman": the number in front of the name that game_key ignores."""
    return bool(_LEADING_NUMBER_RE.match(normalize(_SEPARATOR_RE.sub(" ", game))))


# Evidently a list number: with a leading zero ("057 Robocop", "057 - Robocop") or with a point or a single
# underscore after it ("283. Dynamite Bowl", "283_Dynamite Bowl"). A hyphen alone says nothing: "10-Yard Fight" and
# "1943 - The Battle of Midway" are titles, and so is "007 - NightFire" in spite of its zeros (Merkliste 174); in a
# folder numbered through those numbers go all the same (workbench_golden.list_number_width).
_LIST_NUMBER_RE = re.compile(r"^(?!007(?!\d))(?:0\d*\s|0\d+-(?![^\W\d_]\b)|\d+\s*\.|0\d+_|\d+_(?=[^_]*\s[^_]*$))")


def list_numbered(entries: list["Entry"]) -> list["Entry"]:
    """The files of a game whose number in front of the name is a list number, not part of the title.

    They are if the same game also has a file without the number ("283 Dynamite Bowl" next to
    "Dynamite Bowl (J)"), or if one of the numbers looks like one (a leading zero, a point or an
    underscore after it: "073 Batman" next to "112 Batman"). Otherwise the number belongs to the
    title: "1080 Snowboarding", "720 Degrees", "10-Yard Fight".
    """
    numbered = [entry for entry in entries if has_leading_number(entry.game)]
    if len(numbered) < len(entries) or any(_LIST_NUMBER_RE.match(entry.game) for entry in numbered):
        return numbered
    return []


def game_title(entry: "Entry", group: list["Entry"] | None = None) -> str:
    """The name shown for a game: without a list number in front ("073 Batman" -> "Batman").

    group: all files of the game, to tell a list number from a number of the title (list_numbered).
    """
    if any(other is entry for other in list_numbered(group if group is not None else [entry])):
        return _GAME_NUMBER_RE.sub("", entry.game, count=1)
    return entry.game


def parse_filename(filename: str) -> tuple[str, list[str]]:
    """Splits a file name into the game name and the bracket contents."""
    game, groups = parse_tag_groups(filename)
    return game, [tag for group in groups for tag in group]


def parse_tag_groups(filename: str) -> tuple[str, list[list[str]]]:
    """Like parse_filename, but keeps the parts of each bracket together.

    "(USA, Japan)" is one group with two parts, "(USA) (Beta)" two groups: the priority list
    counts the best entry within a group and the worst group (see Config.rank).
    A version in the game name ("Title v1.1") is a group of its own.
    """
    ext_match = _EXT_RE.search(filename)
    ext = ext_match.group() if ext_match else ""
    stem = filename[: -len(ext)] if ext else filename

    first_tag = _TAG_RE.search(stem)
    game = (stem[: first_tag.start()] if first_tag else stem).strip()
    # "Katz und Maus.abc (Japan).abc": The file type also appears before the bracket.
    if ext and game.casefold().endswith(ext.casefold()):
        game = game[: -len(ext)].strip()

    groups = []
    name_version = _NAME_VERSION_RE.search(game)
    if name_version:
        groups.append([name_version.group(1)])
        game = game[: name_version.start()].strip()

    for match in _TAG_RE.finditer(stem):
        content = next(group for group in match.groups() if group is not None)
        parts = [part.strip() for part in content.split(",") if part.strip()]
        if parts:
            groups.append(parts)
    return game or stem.strip(), groups


def _matches_tag(tag: str, names: list[str]) -> bool:
    """Checks for the same word at the start: "Proto 2" matches "Proto", "Protocol" does not."""
    tag = normalize(tag)
    for name in names:
        name = normalize(name)
        if tag.startswith(name) and not tag[len(name):len(name) + 1].isalpha():
            return True
    return False


def _contains_word(tag: str, name: str) -> bool:
    """The word anywhere in the bracket part: "Micks Hack" and "Hack 2" contain "Hack", "Hackers" does not."""
    tag, name = normalize(tag), normalize(name)
    if not name:
        return False
    start = tag.find(name)
    while start >= 0:
        end = start + len(name)
        if not tag[start - 1:start].isalpha() and not tag[end:end + 1].isalpha():
            return True
        start = tag.find(name, start + 1)
    return False


def version_number(tags: list[str]) -> tuple[int, ...]:
    """Returns the highest version number: v1.10 > v1.9 and v1.0 = v1; without a version ()."""
    best: tuple[int, ...] = ()
    for tag in tags:
        match = _VERSION_TAG_RE.fullmatch(normalize(tag))
        if not match:
            continue
        if match.group(1):
            parts = [int(part) for part in match.group(1).split(".")]
        else:
            parts = [ord(match.group(2)) - ord("a") + 1]
        while parts and parts[-1] == 0:
            parts.pop()
        best = max(best, tuple(parts))
    return best


def _newest_first(tags: list[str]) -> tuple[int, ...]:
    """Sort key: higher versions first, v1.1 also before v1."""
    return tuple(-part for part in version_number(tags)) + (1,)


def _plain_canonical(tag: str) -> str:
    """Without the aliases of a configuration: only the words for "none" of every language."""
    text = normalize(tag)
    return NO_REGION if text in {normalize(word) for word in NO_REGION_WORDS} else text


def with_old_low_priority(regions: list[str], low_priority: list[str], canonical=_plain_canonical) -> list[str]:
    """The priority list with the low priority tags of an old file appended as keywords.

    They go after "none", which is added if missing; tags already in the list stay where they are.
    """
    merged = list(regions)
    if low_priority and not any(canonical(entry) == NO_REGION for entry in merged):
        merged.append(NO_REGION)
    known = {canonical(entry) for entry in merged}
    for tag in low_priority:
        if canonical(tag) not in known:
            merged.append(tag)
            known.add(canonical(tag))
    return merged


# Entries of old files that are still read; the settings drop them when they save.
LEGACY_CONFIG_KEYS = {"low_priority_tags": list}


@dataclass
class Config:
    region_priority: list[str]
    region_aliases: dict[str, list[str]]
    delete_tags: list[str]
    part_tags: list[str]
    low_priority_tags: list[str] = field(default_factory=list)
    language: str = DEFAULT_LANGUAGE
    prefer_zip: bool = False
    prefer_played: bool = False
    _canonical: dict[str, str] = field(init=False, repr=False)

    def __post_init__(self):
        self._canonical = {normalize(alias): normalize(region)
                           for region, aliases in REGIONS.items() for alias in aliases}
        for code, (_region, names) in LANGUAGES_OF_REGIONS.items():
            self._canonical.update({normalize(name): code for name in names})
        self._languages = {code: normalize(region) for code, (region, _names) in LANGUAGES_OF_REGIONS.items()}
        # The own ones are added. One that only repeats the language ("DE" for Germany) leaves it a language;
        # one for another region makes it that region's.
        for region, aliases in self.region_aliases.items():
            region = self._region(region)
            for alias in aliases:
                if self._region(alias) != region:
                    self._canonical[normalize(alias)] = region
                    self._languages.pop(normalize(alias), None)
        # "keine", "aucune" and so on mean the same as "none" in region_priority.
        for word in NO_REGION_WORDS:
            self._canonical.setdefault(normalize(word), NO_REGION)
        # Old low priority tags become keywords at the end of the list, after "none".
        if self.low_priority_tags:
            self.region_priority = with_old_low_priority(self.region_priority, self.low_priority_tags,
                                                         self.canonical)
            self.low_priority_tags = []
        self._ranks = {}
        for index, region in enumerate(self.region_priority):
            self._ranks.setdefault(self._region(region), index)
        self._none_rank = self._ranks.get(NO_REGION, len(self.region_priority))
        # Regions with other spellings stay regions wherever they stand (for ZIP contents).
        self._aliased = {self._region(region) for region in (*REGIONS, *self.region_aliases)}

    @classmethod
    def load(cls, path: Path | None) -> "Config":
        """Loads the configuration; missing entries come from the defaults."""
        values = dict(DEFAULT_CONFIG)
        if path is not None:
            # utf-8-sig: Some Windows editors save with a BOM.
            with open(path, encoding="utf-8-sig") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError(tr("config.not_object"))
            # A typo must not silently fall back to the defaults.
            unknown = sorted(set(loaded) - set(DEFAULT_CONFIG) - set(LEGACY_CONFIG_KEYS))
            if unknown:
                raise ValueError(tr("config.unknown_entries", names=", ".join(unknown)))
            for key, value in loaded.items():
                expected = LEGACY_CONFIG_KEYS.get(key) or type(DEFAULT_CONFIG[key])
                if not isinstance(value, expected):
                    raise ValueError(tr("config.wrong_type", key=key))
            values.update(loaded)
        if values["language"] not in LANGUAGES:
            raise ValueError(
                tr("config.unknown_language", language=values["language"], languages=", ".join(LANGUAGES))
            )
        # An old file's low priority tags become keywords after "none" (see __post_init__).
        return cls(**{key: values[key] for key in DEFAULT_CONFIG},
                   low_priority_tags=list(values.get("low_priority_tags", [])))

    def canonical(self, tag: str) -> str:
        normalized = normalize(tag)
        return self._canonical.get(normalized, normalized)

    def _region(self, name: str) -> str:
        """canonical, but for a language its region: "Deutsch" in the priority list means Germany."""
        tag = self.canonical(name)
        return self._languages.get(tag, tag)

    def fingerprint(self) -> dict:
        """What decides about regions, whichever way it is written (for workbench_db.config_key)."""
        return {"priority": [self._region(entry) for entry in self.region_priority],
                "names": self._canonical, "languages": self._languages}

    def is_region(self, tag: str) -> bool:
        """A region of the list: an entry before "none", or one with other spellings anywhere.

        Keywords such as "Beta" after "none" are no regions: a ZIP does not lend them its name.
        """
        if tag == normalize(NO_REGION) or tag not in self._ranks:
            return False
        return self._ranks[tag] < self._none_rank or tag in self._aliased

    def names_region(self, tag: str) -> bool:
        """is_region, or a mark that belongs to one: "(World)", "(NP)"."""
        return self.is_region(tag) or any(self.is_region(self._region(name)) for name in BELONGS_TO.get(tag, ()))

    def _position(self, tag: str) -> int | None:
        """The place of a bracket part in the priority list; a keyword also matches "Beta 2"."""
        tag = self.canonical(tag)
        if tag == NO_REGION or tag in self._languages:
            return None
        if tag in self._ranks:
            return self._ranks[tag]
        if tag in BELONGS_TO:  # a region that is not in the list counts as "none", so it is never pushed back
            place = min(self._ranks.get(self._region(name), self._none_rank) for name in BELONGS_TO[tag])
            return place if place != self._none_rank else None
        positions = [index for index, entry in enumerate(self.region_priority)
                     if self.canonical(entry) != NO_REGION and _matches_tag(tag, [entry])]
        return min(positions) if positions else None

    def _spoken(self, groups: list[list[str]], has_place: bool) -> float | None:
        """The place of the best language of a file: just behind its region's. It only lifts a file, so a region
        after "none" does not count, but for a file that names that one language and no region: "Title (Ja)"."""
        spoken = [self._ranks[self._languages[tag]] for group in groups for tag in map(self.canonical, group)
                  if self._languages.get(tag) in self._ranks]
        lists = [group for group in groups
                 if any(self.canonical(tag) in self._languages or normalize(tag) == "en" for tag in group)]
        alone = not has_place and len(lists) == 1 and len(lists[0]) == 1
        spoken = [place for place in spoken if place < self._none_rank or alone]
        return min(spoken) + 0.5 if spoken else None

    def rank(self, tags: list[str], groups: list[list[str]] | None = None) -> tuple[float, float]:
        """Smaller is better: (the file's place, its best entry).

        Within one bracket the best entry counts ("(USA, Japan)" counts as USA), across
        brackets the worst ("(USA) (Beta)" counts as Beta): so an entry at the end of the list,
        such as Beta after "none", pushes a file back. Without any entry of the list, "none"
        applies. Among files in the same place, the best entry decides, but never better than
        "none": a Beta without region and a Beta from a region placed after "none" are equal.
        A language lifts a file to half a place behind its region: with Germany first, "(Germany)" comes
        before "(Europe) (En,Fr,De)", and that before "(Europe)"; but it does not lift a Beta.
        groups: the brackets; without them every tag counts as a bracket of its own.
        """
        groups = groups if groups is not None else [[tag] for tag in tags]
        bracket_places = []
        best = self._none_rank
        for group in groups:
            places = [place for place in map(self._position, group) if place is not None]
            if places:
                bracket_places.append(min(places))
                best = min(best, min(places))
        place = max(bracket_places) if bracket_places else self._none_rank
        spoken = self._spoken(groups, bool(bracket_places))
        if spoken is not None:
            if spoken > self._none_rank:
                place = spoken
            elif place <= self._none_rank:
                place = min(place, spoken)
            else:
                best = min(best, spoken)
        return place, best

    def rank_label(self, index: float) -> str:
        """The entry of the priority list at this place, as written there; "none" past its end. Half a place
        behind it: the language of that region, "Germany (De)"."""
        if index != int(index):
            entry = self.region_priority[int(index)]
            code = next(code for code, region in self._languages.items() if region == self._region(entry))
            return f"{entry} ({code.capitalize()})"
        return self.region_priority[index] if index < len(self.region_priority) else NO_REGION

    def with_regions(self, regions: list[str]) -> list[str]:
        """--priority: these regions; without "none" in them, "none" and the keywords after it stay.

        So "--priority USA Europe Japan" still puts Betas last, as the configuration says.
        """
        if any(self.canonical(region) == NO_REGION for region in regions):
            return list(regions)
        keywords = self.region_priority[self._none_rank:] if self._none_rank < len(self.region_priority) else []
        given = {self.canonical(region) for region in regions}
        return list(regions) + [entry for entry in keywords if self.canonical(entry) not in given]

    def keyword_number(self, tags: list[str]) -> tuple[int, ...]:
        """Returns the highest number after an entry of the list: Beta 2 > Beta 1 > Beta; else ()."""
        best: tuple[int, ...] = ()
        for tag in tags:
            text = normalize(tag)
            for name in self.region_priority:
                if self.canonical(name) == NO_REGION or not _matches_tag(text, [name]):
                    continue
                match = _NUMBER_RE.fullmatch(text[len(normalize(name)):].strip())
                if match:
                    parts = [int(part) for part in match.group().split(".")]
                    while parts and parts[-1] == 0:
                        parts.pop()
                    best = max(best, tuple(parts))
        return best

    def delete_reason(self, tags: list[str], groups: list[list[str]] | None = None) -> str | None:
        """The first delete keyword found as a whole word anywhere in a bracket.

        Exception: in a bracket of several entries, an entry that is just the keyword does not count
        if the bracket also names a region of the priority list. "(Japan, USA)" is the USA release
        too, so the keyword Japan leaves it alone when USA is in the list; "(Japan)" still goes.
        groups: the brackets; without them every tag counts as a bracket of its own.
        """
        groups = groups if groups is not None else [[tag] for tag in tags]
        for name in self.delete_tags:
            for group in groups:
                hits = [part for part in group if _contains_word(part, name) or self._means(part, name, group)]
                if not hits:
                    continue
                only_the_word = all(self.canonical(part) == self.canonical(name) for part in hits)
                listed = [part for part in group if part not in hits and self.is_region(self.canonical(part))]
                if only_the_word and listed:
                    continue
                return name
        return None

    def _means(self, part: str, name: str, group: list[str]) -> bool:
        """The keyword in another spelling: "Deutschland" means "(Germany)". A language counts only alone in its
        bracket: the keyword "Deutsch" means "(German)", never "(En,Fr,De)"."""
        part = self.canonical(part)
        if BELONGS_TO.get(part) == (next((region for region in REGIONS if normalize(region) == self.canonical(name)),
                                         None),):
            return True  # "(NP)" is Japanese
        if part != self.canonical(name):
            return False
        return part in self._aliased or (part in self._languages and len(group) == 1)

    def version_key(self, tags: list[str]) -> frozenset[str]:
        """Files with the same key belong together (Disc 1 + 2, .cue + .bin)."""
        return frozenset(tag for tag in tags if not _matches_tag(tag, self.part_tags))


# The entries the settings may change; all others stay as they are.
EDITABLE_CONFIG_KEYS = ("language", "region_priority", "delete_tags", "prefer_zip", "prefer_played")


def _format_json(value, indent: int = 0) -> str:
    """Like json.dumps with indent, but lists stay on one line, as in a hand-written file."""
    if isinstance(value, dict) and value:
        pad = " " * indent
        items = (f'{pad}  {json.dumps(key, ensure_ascii=False)}: {_format_json(item, indent + 2)}'
                 for key, item in value.items())
        return "{\n" + ",\n".join(items) + f"\n{pad}}}"
    return json.dumps(value, ensure_ascii=False)


@dataclass
class ConfigFile:
    """The configuration file as the settings dialog reads and changes it."""

    path: Path
    own: Path | None = None  # one's own settings; None with --config: then the file never changes

    def follow(self, folder: Path) -> None:
        """The settings that belong to the folder: the tutorial's for its practice collection, else one's own
        (Merkliste 157)."""
        from workbench_state import practice_settings_of

        if self.own is not None:
            self.path = practice_settings_of(folder) or self.own

    def existing(self) -> Path | None:
        """The file to load; None (the defaults) while one's own settings do not exist yet."""
        return None if self.path == self.own and not self.path.exists() else self.path

    def _load_raw(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            with open(self.path, encoding="utf-8-sig") as handle:
                raw = json.load(handle)
        except (OSError, ValueError) as error:
            raise ValueError(tr("config.unreadable", error=error)) from error
        if not isinstance(raw, dict):
            raise ValueError(tr("config.unreadable", error=tr("config.not_object")))
        return raw

    def read(self) -> dict:
        """The editable entries; missing ones come from the defaults.

        The low priority tags of an old file appear as keywords at the end of the priority
        list, as the analysis uses them; saving then writes them there.
        """
        raw = self._load_raw()
        values = {key: raw.get(key, DEFAULT_CONFIG[key]) for key in EDITABLE_CONFIG_KEYS}
        if not self.path.exists():  # the first start speaks the system's language: saving keeps it (Merkliste 160)
            values["language"] = current_language()
        old = raw.get("low_priority_tags")
        if isinstance(old, list) and isinstance(values["region_priority"], list):
            values["region_priority"] = with_old_low_priority(values["region_priority"], old)
        return values

    def write(self, language: str, region_priority: list[str], delete_tags: list[str],
              prefer_zip: bool | None = None, prefer_played: bool | None = None) -> None:
        """Checks the values and saves them; the file stays unchanged if anything is wrong.

        An old entry low_priority_tags is dropped: read() has put its tags into the priority list.
        prefer_zip None leaves that entry as it is.
        """
        regions = _clean_names(region_priority)
        if not regions:
            raise ValueError(tr("settings.no_regions"))
        tags = _clean_names(delete_tags)
        raw = self._load_raw()
        raw.pop("low_priority_tags", None)
        raw.update({"language": language, "region_priority": regions, "delete_tags": tags})
        if prefer_zip is not None:
            raw["prefer_zip"] = bool(prefer_zip)
        if prefer_played is not None:
            raw["prefer_played"] = bool(prefer_played)
        # The same checks as when loading, before anything is written.
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(_format_json(raw) + "\n", encoding="utf-8")
        try:
            Config.load(temporary)
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)


def _clean_names(names: list[str]) -> list[str]:
    """Drops empty entries and refuses the same name twice, regardless of case."""
    cleaned = []
    for name in (name.strip() for name in names):
        if not name:
            continue
        if any(normalize(name) == normalize(other) for other in cleaned):
            raise ValueError(tr("settings.duplicate", name=name))
        cleaned.append(name)
    return cleaned


@dataclass
class ZipMember:
    name: str
    size: int
    sha256: str


@dataclass
class Entry:
    path: Path
    game: str
    tags: list[str]
    members: list[ZipMember] | None = None
    zip_error: Note | None = None
    zip_defective: bool = False
    notes: list[str] = field(default_factory=list)
    moved: bool = False  # Moved by hand during the review, against the program's decision.
    # Kept by hand (k) in a collection and carried out by a cleanup: it stays kept, until x.
    kept_by_hand: bool = False
    # The tags bracket by bracket, for the priority list (Config.rank); None: each tag on its own.
    tag_groups: list[list[str]] | None = None
    _sha256: str | None = None
    _size: int | None = None
    zip_read: bool = False  # True once the ZIP contents (or its error) are known
    # The precedence of its collection on a tie: 0 the own one, then the included ones in their order (Merkliste 50).
    precedence: int = 0
    # What the lists of known games say (workbench_dat.Verdict); None: no list, or no game file. Only shown;
    # the rules go by listed.
    checked: object = field(default=None, compare=False)
    # What of it the rules use (decide_parts): "good", "bad" or "other"; None: the lists say nothing about it.
    listed: str | None = None

    def content_size(self) -> int | None:
        """Size of the content: For a ZIP the unpacked size, so that packing counts for nothing.

        None for a ZIP that could not be read: Its archive size says nothing about the content.
        """
        if self.is_zip:
            return sum(member.size for member in self.members) if self.members is not None else None
        return self.size()

    def size(self) -> int | None:
        """File size in bytes, read once; None if the file cannot be read."""
        if self._size is None:
            try:
                self._size = self.path.stat().st_size
            except OSError:
                return None
        return self._size

    @property
    def is_zip(self) -> bool:
        return self.path.suffix.casefold() == ".zip"

    def sha256(self) -> str | None:
        if self._sha256 is None:
            digest = hashlib.sha256()
            try:
                with open(self.path, "rb") as handle:
                    while chunk := handle.read(_CHUNK_SIZE):
                        digest.update(chunk)
            except OSError:
                return None
            self._sha256 = digest.hexdigest()
        return self._sha256

    def contains(self, member: ZipMember) -> bool:
        """Checks whether the content of the ZIP member appears in this entry."""
        if self.is_zip:
            return any(other.sha256 == member.sha256 for other in self.members or [])
        try:
            if self.path.stat().st_size != member.size:
                return False
        except OSError:
            return False
        return self.sha256() == member.sha256


@dataclass
class GroupResult:
    title: str
    keep: list[Entry]
    marked: list[Entry]
    problems: list[str] = field(default_factory=list)
    by_list: bool = False  # the lists of known games had a say, so without them another file might stay
    # The files as the rules placed them, noted at the first k or x, so that taking it back restores the place.
    ruled: list[Entry] | None = field(default=None, repr=False, compare=False)

    def place(self, entry: Entry) -> int:
        """Where the rules had the file in the game; noted now, if nothing was moved yet."""
        if self.ruled is None:
            self.ruled = self.keep + self.marked
        return next((index for index, other in enumerate(self.ruled) if other is entry), len(self.ruled))

    def retitle(self) -> None:
        """After k or x: the spelling of the first kept file; if none is kept, of the one the rules had first."""
        first = self.keep[0] if self.keep else min(self.marked, key=self.place)
        self.title = game_title(first, self.keep + self.marked)


def read_zip(entry: Entry) -> None:
    """Reads the ZIP contents once and remembers their size and checksum."""
    if entry.zip_read:
        return
    entry.zip_read = True
    _read_zip(entry)


def _read_zip(entry: Entry) -> None:
    """Reads the ZIP contents and remembers their size and checksum.

    The contents are hashed directly while reading. This gives the same result
    as temporary extraction, but needs no disk space and rules out harmful
    paths in the archive.
    """
    members = []
    try:
        with zipfile.ZipFile(entry.path) as archive:
            infos = archive.infolist()
            if any(info.flag_bits & 0x1 for info in infos):
                entry.zip_error = Note("zip_encrypted")
                entry.zip_defective = True
                return
            for info in infos:
                if info.is_dir():
                    continue
                digest = hashlib.sha256()
                size = 0
                with archive.open(info) as handle:
                    while chunk := handle.read(_CHUNK_SIZE):
                        digest.update(chunk)
                        size += len(chunk)
                members.append(ZipMember(info.filename, size, digest.hexdigest()))
    except _ZIP_DEFECT_ERRORS as error:
        entry.zip_error = Note("zip_defective", error=str(error) or type(error).__name__)
        entry.zip_defective = True
        return
    except _ZIP_READ_ERRORS as error:
        entry.zip_error = Note("zip_unreadable", error=str(error) or type(error).__name__)
        return
    entry.members = members


def _adopt_tags_from_zip(entry: Entry, config: Config) -> None:
    """Takes over the region and version of the ZIP contents if the ZIP name does not state them."""
    regions = []
    versions = []
    for member in entry.members or []:
        inner = PurePosixPath(member.name).name
        game, groups = parse_tag_groups(inner)
        tags = [tag for group in with_letters(inner, groups) for tag in group]
        if game_key(game) != game_key(entry.game):
            continue
        for tag in map(config.canonical, tags):
            if config.names_region(tag) and tag not in regions:
                regions.append(tag)
            elif version_number([tag]):
                versions.append(tag)
    if regions and not any(config.names_region(tag) for tag in entry.tags):
        entry.tags.extend(regions)
        if entry.tag_groups is not None:
            entry.tag_groups.append(list(regions))  # like one bracket "(USA, Europe)"
        entry.notes.append(Note("region_from_zip", regions=", ".join(regions)))
    if versions and not version_number(entry.tags):
        newest = max(versions, key=lambda tag: version_number([tag]))
        entry.tags.append(newest)
        if entry.tag_groups is not None:
            entry.tag_groups.append([newest])
        entry.notes.append(Note("version_from_zip", version=newest))


def _covering_entries(entry: Entry, others: list[Entry]) -> list[Entry]:
    """Returns the entries that cover the whole ZIP content, otherwise an empty list."""
    if not entry.members:
        return []
    covering = []
    for member in entry.members:
        source = next((other for other in others if other.contains(member)), None)
        if source is None:
            return []
        if source not in covering:
            covering.append(source)
    return covering


def _plain_covered_by(entry: Entry, kept: list[Entry]) -> list[Entry] | None:
    """The kept files that hold the content of a plain file; None if it cannot be read.

    Sizes are compared first, so that a checksum is only computed when a kept file (or a file
    inside a kept ZIP) has the same size: large collections stay fast.
    """
    size = entry.size()
    if size is None:
        return None
    candidates = [
        other for other in kept
        if (other.is_zip and any(member.size == size for member in other.members or []))
        or (not other.is_zip and other.size() == size)
    ]
    if not candidates:
        return []
    digest = entry.sha256()
    if digest is None:
        return None
    content = ZipMember(entry.path.name, size, digest)
    return [other for other in candidates if other.contains(content)]


def _names(entries: list[Entry]) -> str:
    return ", ".join(entry.path.name for entry in entries)


def _rank(entry: Entry, config: Config) -> tuple[int, int]:
    return config.rank(entry.tags, entry.tag_groups)


# The marks of old collections, only in square brackets: "(B)" stands for Brazil.
_BAD_COPY_RE = re.compile(r"\[b\d*(?: [^\]]*)?\]")
_CHANGED_COPY_RE = re.compile(r"\[(?:[hopft]\d*|T[-+])[^\]]*\]")


def _is_bad_copy(entry: Entry) -> bool:
    """A faulty copy, as the lists know it or by its name ([b], [b1]); it stays only where the game has no other one
    (Merkliste 268). Of a verified file the content counts, not the name."""
    if entry.listed in ("good", "bad"):
        return entry.listed == "bad"
    return _BAD_COPY_RE.search(entry.path.name) is not None


def _is_verified(entry: Entry) -> bool:
    """[!]: a copy checked to be faithful (Merkliste 268)."""
    return "[!]" in entry.path.name


def _sort_key(entry: Entry, config: Config):
    place, best = _rank(entry, config)
    verified = _is_verified(entry)
    return (
        _is_bad_copy(entry),
        place,
        best,
        _newest_first(entry.tags),
        # Like a version: The higher number wins, a Beta without a number loses to Beta 1.
        tuple(-part for part in config.keyword_number(entry.tags)) + (1,),
        entry.listed != "good",  # of two that fit equally well, the one No-Intro's lists hold (P1)
        # Then the one its name calls verified; but no verified pirate copy "[p1][!]" before the original.
        not verified or _CHANGED_COPY_RE.search(entry.path.name) is not None,
        # In a tie the name with a number in front wins ("073 Batman" before "Batman").
        not has_leading_number(entry.game),
        len(config.version_key(entry.tags) - {"!"}),
        not verified,
        entry.is_zip != config.prefer_zip,  # the preferred form first (prefer_zip)
        # Where the rules see no difference, the own collection wins, then the included ones in their order.
        entry.precedence,
        # The platform's own file before the copy in an integrated collection subfolder (famicom/top100).
        len(entry.path.parts),
        entry.path.name.casefold(),
    )


def _goes_as_requested(entry: Entry) -> bool:
    """Marked by a delete keyword, as no game or a save file without its ROM: meant to go, whatever it holds."""
    return _has_note(entry.notes, "extra_info", "not_a_game", "save_orphan")


def _may_be_lost(entry: Entry) -> bool:
    """A marked file whose content no kept file holds and that no delete keyword asked for."""
    return not _goes_as_requested(entry) and not _has_note(entry.notes, "identical")


def removes_whole_game(result) -> bool:
    """Nothing of the game remains: all its files are marked."""
    return bool(result.marked) and not result.keep


def content_differs(result) -> bool:
    """A file of the game holds something else than the file that is kept instead."""
    notes = [note for entry in result.keep + result.marked for note in entry.notes]
    return _has_note(notes, "content_differs", "differs", "warning", "warning_plain")


def find_problems(keep: list[Entry], marked: list[Entry]) -> list[str]:
    """Names the reasons why a person should look at this decision.

    A problem is only what may get lost unintentionally. What the delete keywords ask for and a
    file whose content a kept file holds are no reason to look closer, so a game that goes as a
    whole through its delete keywords is no problem (it shows in the view "removed completely").
    """
    entries = keep + marked
    notes = [note for entry in entries for note in entry.notes]
    at_risk = [entry for entry in marked if _may_be_lost(entry)]
    problems = []
    if not keep and at_risk:
        problems.append(tr("problem.nothing_kept"))
    # Same version as a kept file, but other content: which dump is the right one?
    if _has_note(notes, "warning", "warning_plain"):
        problems.append(tr("problem.same_version_differs"))
    if any(entry.zip_defective for entry in entries):
        problems.append(tr("problem.zip_defective"))
    if any(entry.zip_error and not entry.zip_defective for entry in entries):
        problems.append(tr("problem.zip_unreadable"))
    if _has_note(notes, "save_suspected"):
        problems.append(tr("problem.save_file"))
    if any(_has_note(entry.notes, "tie") for entry in at_risk):
        problems.append(tr("problem.tie"))
    if _has_note(notes, "differs"):
        problems.append(tr("problem.zip_differs"))
    # If names only match through the comparison, they may be two games ("Title 1-2", "Title 12"):
    # a problem when a file of another spelling than every kept one may get lost.
    kept_names = {normalize(entry.game) for entry in keep}
    if len({normalize(entry.game) for entry in entries}) > 1 and any(
            normalize(entry.game) not in kept_names for entry in at_risk):
        problems.append(tr("problem.spellings"))
    # Same name, different file type: This may be the same game for another system.
    kept_types = set()
    for entry in keep:
        if entry.is_zip:
            kept_types.update(PurePosixPath(member.name).suffix.casefold() for member in entry.members or [])
        else:
            kept_types.add(entry.path.suffix.casefold())
    # Save files always have another type than their ROM: they are no reason to look closer.
    if keep and any(not entry.is_zip and save_file_stem(entry.path) is None
                    and entry.path.suffix.casefold() not in kept_types for entry in at_risk):
        problems.append(tr("problem.file_type"))
    return problems


def _content_type(entry: Entry) -> str | None:
    """The extension of what the file holds: of the largest file in a ZIP, else its own. None for an empty or
    unread ZIP and for a save file in it."""
    if not entry.is_zip:
        return entry.path.suffix.casefold()
    if not entry.members:
        return None
    path = PurePosixPath(max(entry.members, key=lambda member: member.size).name)
    return None if save_file_stem(path) is not None else path.suffix.casefold()


def _suspected_save_files(entries: list[Entry], config: Config) -> list[Entry]:
    """Finds files far smaller than another file of the game: maybe a status or save file.

    They are set aside before the selection, so that they neither get deleted nor push out
    the real ROM, for example a plain 1941.state the ZIP 1941.zip. A small plain file next to
    a large plain file of its own version, such as a .cue next to its .bin, is part of that
    version and is not suspected; a ZIP has no such companions outside. Neither is a file of the
    same type as the largest file (.nes next to .nes) or as the content of a ZIP (.gb next to a ZIP
    with a .gb, user test 2026-12-30): it is a ROM. Files with delete_tags
    or a defective ZIP are not suspected: these rules always apply.
    """
    suspected = []
    for entry in entries:
        size = entry.content_size()
        if size is None or config.delete_reason(entry.tags, entry.tag_groups) or entry.zip_defective:
            continue
        others = [other for other in entries if other is not entry and other.content_size() is not None]
        if not others:
            continue
        largest = max(others, key=lambda other: other.content_size())
        if size * _SAVE_FILE_RATIO >= largest.content_size():
            continue
        # The same file type as the largest file (.nes next to .nes): a ROM, not a save file.
        if entry.path.suffix.casefold() == largest.path.suffix.casefold():
            continue
        own_type = _content_type(entry)
        if own_type and any(own_type == _content_type(other) for other in others if other is largest or other.is_zip):
            continue
        own_version = config.version_key(entry.tags)
        if any(
            not other.is_zip
            and config.version_key(other.tags) == own_version
            and size * _SAVE_FILE_RATIO < other.content_size()
            for other in others
        ):
            continue
        entry.notes.append(Note("save_suspected", ratio=_SAVE_FILE_RATIO, name=largest.path.name))
        suspected.append(entry)
    return suspected


def save_file_key(path: Path) -> str:
    """Key under which a confirmed save file is remembered; the same file always gets the same key."""
    return os.path.normcase(os.path.abspath(path))


def has_suspected_save_file(result: GroupResult) -> bool:
    """Such games stay visible in every view, even without a marked file."""
    return any(_has_note(entry.notes, "save_suspected") for entry in result.keep + result.marked)


# Save files of emulators. An emulator loads a save only if it has exactly the name of the ROM
# (without the extension), so a save without such a kept ROM can never be used.
SAVE_FILE_EXTENSIONS = frozenset({".srm", ".sav", ".eep", ".mpk", ".fla", ".sra", ".rtc", ".dsv", ".mcr"})
_SAVE_FILE_RE = re.compile(r"(\.state(\d+|\.auto)?|\.st\d|\.ss\d)$", re.IGNORECASE)


def save_file_stem(path: Path) -> str | None:
    """The name a save file belongs to ("Title (USA).srm" -> "Title (USA)"); None for any other file."""
    name = path.name
    if path.suffix.casefold() in SAVE_FILE_EXTENSIONS:
        return name[:-len(path.suffix)]
    match = _SAVE_FILE_RE.search(name)
    return name[:match.start()] if match else None


def _bare_name(entry: Entry, listed: list[Entry]) -> str:
    """The file's name without its list number: one of listed (list_numbered), or of a folder numbered through,
    where decide_parts took the number off entry.game."""
    name = entry.path.name
    bare = _FILE_NUMBER_RE.sub("", name, count=1) or name
    if bare != name and (any(entry is other for other in listed)
                         or parse_filename(name)[0] != entry.game == parse_filename(bare)[0]):
        return bare
    return name


def analyze_group(entries: list[Entry], config: Config, not_games=()) -> GroupResult:
    """Decides for all files of a game: keep or delete.

    not_games: entries a scraper marked as no game in the gamelist.xml: they go like those of a delete keyword."""
    # Single ZIPs are read too, otherwise a defect would go unnoticed.
    for entry in entries:
        if entry.is_zip:
            read_zip(entry)
            _adopt_tags_from_zip(entry, config)

    # Save files are no ROMs: they never compete with them (a delete keyword still applies).
    saves = [entry for entry in entries
             if save_file_stem(entry.path) is not None and not config.delete_reason(entry.tags, entry.tag_groups)]
    entries = [entry for entry in entries if not any(entry is save for save in saves)]
    suspected = _suspected_save_files(entries, config)
    entries = [entry for entry in entries if not any(entry is other for other in suspected)]

    marked: list[Entry] = []
    candidates: list[Entry] = []
    unreadable: list[Entry] = []
    for entry in entries:
        reason = config.delete_reason(entry.tags, entry.tag_groups)
        if reason:
            entry.notes.append(Note("extra_info", reason=reason))
            marked.append(entry)
        elif any(entry is other for other in not_games):
            entry.notes.append(Note("not_a_game"))
            marked.append(entry)
        elif entry.zip_defective:
            entry.notes.append(entry.zip_error)
            marked.append(entry)
        elif entry.zip_error:
            # An unreadable ZIP must neither push out a good file nor silently disappear.
            entry.notes.append(entry.zip_error)
            unreadable.append(entry)
        else:
            candidates.append(entry)

    def sort_key(entry: Entry):
        return _sort_key(entry, config)

    keep: list[Entry] = []
    by_list = _order_by_list(candidates, config)
    if candidates:
        best = min(candidates, key=sort_key)
        best_version = config.version_key(best.tags)
        for entry in sorted(candidates, key=sort_key):
            if config.version_key(entry.tags) == best_version:
                keep.append(entry)
            else:
                if _is_bad_copy(entry) and not _is_bad_copy(best):
                    entry.notes.append(Note("listed_bad" if entry.listed == "bad" else "bad_copy"))
                elif _rank(entry, config) == _rank(best, config):
                    if version_number(entry.tags) < version_number(best.tags):
                        entry.notes.append(Note("older_version"))
                    elif (
                        version_number(entry.tags) == version_number(best.tags)
                        and config.keyword_number(entry.tags) < config.keyword_number(best.tags)
                    ):
                        entry.notes.append(Note("older_beta"))
                    elif best.listed == "good" and entry.listed != "good":
                        entry.notes.append(Note("listed_preferred"))
                    elif _is_verified(best) and not _is_verified(entry):
                        entry.notes.append(Note("verified_preferred"))
                    else:
                        entry.notes.append(Note("tie"))
                else:
                    # Lost through the priority list: name its own entry and the one that won.
                    own, kept = _rank(entry, config), _rank(best, config)
                    index = 0 if own[0] != kept[0] else 1
                    entry.notes.append(Note("priority", own=config.rank_label(own[index]),
                                            kept=config.rank_label(kept[index])))
                marked.append(entry)

    # Same version and same tags, one file in the lists and one not: the verified one is enough. Before the number
    # and the ZIP file, which would otherwise push it out. Never Disc 1 for Disc 2, and never a file the lists say
    # nothing about (.cue, .ips).
    def alike(entry: Entry) -> frozenset[str]:
        return frozenset(tag.casefold() for tag in entry.tags)

    verified = {alike(entry) for entry in keep if entry.listed == "good"}
    for entry in [e for e in keep if e.listed in ("bad", "other") and alike(e) in verified]:
        entry.notes.append(Note("listed_bad" if entry.listed == "bad" else "listed_preferred"))
        keep.remove(entry)
        marked.append(entry)
        by_list = True

    # Same version, one name with a number in front ("073 Batman"), one without: the number wins.
    numbered = [entry for entry in keep if has_leading_number(entry.game)]
    if numbered and len(numbered) < len(keep):
        for entry in [e for e in keep if not has_leading_number(e.game)]:
            entry.notes.append(Note("number_preferred"))
            marked.append(entry)
        keep = numbered

    zip_files = [entry for entry in keep if entry.is_zip]
    plain_files = [entry for entry in keep if not entry.is_zip]
    replaced_plain: list[Entry] = []
    if config.prefer_zip:
        # Next to a readable ZIP file a plain file of the same version does not remain.
        # An unreadable ZIP pushes out nothing: it stays, and so does the plain file.
        if zip_files and plain_files:
            for entry in plain_files:
                entry.notes.append(Note("zip_preferred"))
                marked.append(entry)
                replaced_plain.append(entry)
            keep = zip_files
    elif plain_files:
        # Next to a plain file a ZIP file never remains, not even with different content.
        for entry in zip_files + unreadable:
            entry.notes.append(Note("plain_preferred"))
            marked.append(entry)
        keep = plain_files
        unreadable = []

    # Several ZIP files of the same version are only duplicates if their content is the same.
    for entry in [e for e in keep if e.is_zip]:
        others = [other for other in keep if other is not entry]
        covering = _covering_entries(entry, others)
        if covering:
            entry.notes.append(Note("identical", names=_names(covering)))
            keep.remove(entry)
            marked.append(entry)
        elif any(sorted(other.tags) == sorted(entry.tags) for other in others):
            entry.notes.append(Note("differs"))

    # Several plain files of the same version with the same content: one of them is enough. It is the
    # one with a save file, else the one without double spaces in its name, else the first by the rules.
    # (In a collection a copy with game information or play time is preferred afterwards.)
    def has_save(entry: Entry) -> bool:
        return any(save_file_stem(save.path).casefold() == entry.path.stem.casefold() for save in saves)

    # Only files of the same kind and the same tags are copies: never Disc 1 and Disc 2, or .cue and .bin.
    by_size: dict[tuple, list[Entry]] = {}
    for entry in keep:
        size = None if entry.is_zip else entry.size()
        if size is not None:
            key = (size, entry.path.suffix.casefold(), tuple(sorted(tag.casefold() for tag in entry.tags)))
            by_size.setdefault(key, []).append(entry)
    for same_size in (group for group in by_size.values() if len(group) > 1):
        by_digest: dict[str, list[Entry]] = {}
        for entry in same_size:
            digest = entry.sha256()
            if digest:
                by_digest.setdefault(digest, []).append(entry)
        for twins in (group for group in by_digest.values() if len(group) > 1):
            keeper = min(twins, key=lambda entry: (not has_save(entry), "  " in entry.path.name, sort_key(entry)))
            for entry in twins:
                if entry is not keeper:
                    entry.notes.append(Note("identical", names=keeper.path.name, twin=True))
                    keep.remove(entry)
                    marked.append(entry)

    for entry in marked:
        if not entry.is_zip or entry.zip_error or not entry.members:
            continue
        # Marked by a delete keyword: deleted as requested, its content is meant to go.
        if _has_note(entry.notes, "extra_info", "not_a_game"):
            continue
        if _has_note(entry.notes, "identical"):
            continue
        covering = _covering_entries(entry, keep)
        if covering:
            entry.notes.append(Note("identical", names=_names(covering)))
        elif _has_note(entry.notes, "priority", "older_version", "older_beta", "bad_copy", "verified_preferred",
                       "listed_bad", "listed_preferred"):
            # Another region or an older version: other content is expected, no problem.
            entry.notes.append(Note("content_differs"))
        else:
            entry.notes.append(Note("warning"))

    # A plain file that gave way to a ZIP: is its content in a kept ZIP?
    for entry in replaced_plain:
        size, digest = entry.size(), entry.sha256()
        content = ZipMember(entry.path.name, size, digest) if size is not None and digest else None
        covering = [other for other in keep if content and other.contains(content)]
        if covering:
            entry.notes.append(Note("identical", names=_names(covering[:1])))
        else:
            entry.notes.append(Note("warning_plain"))

    # Every other marked plain file: is its content kept? Information only, no problem:
    # a regional version usually differs. Files marked by a delete keyword go as requested.
    for entry in marked:
        if entry.is_zip or entry in replaced_plain or _has_note(entry.notes, "extra_info", "not_a_game", "identical"):
            continue
        covering = _plain_covered_by(entry, keep)
        if covering:
            entry.notes.append(Note("identical", names=_names(covering[:1])))
        elif covering is not None:
            entry.notes.append(Note("content_differs"))

    keep.extend(unreadable)
    # A save file stays only next to a kept file of exactly its name; any other one can never be
    # used (another region, another dump such as "(U) [!]"), so it is marked.
    kept_names = {entry.path.stem.casefold() for entry in keep}
    own = [save for save in saves if save_file_stem(save.path).casefold() in kept_names]
    # Without a list number in front, which the golden copy drops: "1942 (USA).srm" is the save of
    # "057 1942 (USA).nes", unless that one has its own (Merkliste 176).
    listed = ([] if any(entry.path.suffix.casefold() in _INDEX_SUFFIXES for entry in keep)  # those keep their number
              else list_numbered(keep + marked + saves))
    bare_names = {Path(_bare_name(entry, listed)).stem.casefold() for entry in keep}
    taken = {_bare_name(save, listed).casefold() for save in own}
    for save in saves:
        if any(save is other for other in own):
            keep.append(save)
            continue
        bare = _bare_name(save, listed)
        if save_file_stem(Path(bare)).casefold() in bare_names and bare.casefold() not in taken:
            taken.add(bare.casefold())
            keep.append(save)
            continue
        save.notes.append(Note("save_orphan", name=save_file_stem(save.path)))
        marked.append(save)
    keep.extend(suspected)
    marked.sort(key=sort_key)
    title = game_title((keep or marked)[0], keep + marked)
    return GroupResult(title, keep, marked, find_problems(keep, marked), by_list)


def _order_by_list(candidates: list[Entry], config: Config) -> bool:
    """Whether the lists of known games put the files of a game in another order than the rules alone."""
    if len(candidates) < 2 or not any(entry.listed in ("good", "bad") for entry in candidates):
        return False
    ordered = sorted(candidates, key=lambda entry: _sort_key(entry, config))
    without = sorted(candidates, key=lambda entry: _sort_key(replace(entry, listed=None), config))
    return any(first is not second for first, second in zip(ordered, without))


def _is_hidden(path: Path) -> bool:
    """Hidden are names starting with a dot and, on Windows, files with the attribute "hidden"."""
    if path.name.startswith("."):
        return True
    try:
        attributes = getattr(path.stat(), "st_file_attributes", 0)
    except OSError:
        return False
    return bool(attributes & _HIDDEN_ATTRIBUTE)


def _is_rom_candidate(path: Path) -> bool:
    """Only these files are analyzed; all others are never shown and never deleted."""
    return path.is_file() and not path.name.casefold().startswith(_NO_ROM_PREFIX) and not _is_hidden(path)


@dataclass
class FileFacts:
    """What the scan learns about one file, independent of the configuration.

    Reading these is the slow part (ZIPs are unpacked and hashed); the database keeps them,
    so that the rules can decide again at once without reading the folder.
    """

    name: str
    size: int | None
    mtime_ns: int | None
    members: list[ZipMember] | None = None
    zip_error_kind: str | None = None  # zip_encrypted, zip_defective or zip_unreadable
    zip_error_text: str = ""
    sha256: str | None = None  # of a plain file, once known

    @property
    def is_zip(self) -> bool:
        return Path(self.name).suffix.casefold() == ".zip"


def rom_files(directory: Path) -> list[Path]:
    """The files of a folder the program looks at, sorted by name."""
    return [path for path, _stat in rom_files_with_stat(directory)]


# The subfolders of a folder sorted by initial: A, B ... Z, 0-9, #, A-C. A folder that holds only these
# ("GB official game ROM complete works/A/...") is read as one: its files are those of the letters.
_INDEX_FOLDER_RE = re.compile(r"^(?:[0-9a-z#]|0-9|[0-9a-z]\s*-\s*[0-9a-z]|123|misc|others?)$", re.IGNORECASE)


def rom_name(directory: Path, path: Path) -> str:
    """A file's name within its folder: "Game.zip", or "A/Game.zip" in a folder sorted by initial."""
    return Path(path).relative_to(directory).as_posix()


def rom_files_with_stat(directory: Path) -> list[tuple[Path, os.stat_result]]:
    """rom_files with each file's size and change time, from one reading of the folder.

    On Windows the folder listing already holds sizes, times and attributes, so this needs no call
    per file; that keeps the overview fast on large and slow drives. A folder without files of its own
    whose subfolders are all initials (A to Z, 0-9, #) gives the files of those subfolders. A mixed folder's
    files of one platform (Merkliste 68): those of the folder and its subfolders that belong there.
    """
    if getattr(directory, "platform", None):
        from workbench_distribute import files_of

        found = []
        for name in files_of(directory):
            path = Path(directory) / name
            try:
                found.append((path, path.stat()))
            except OSError:
                continue
        return found
    found, folders = _listing(directory)
    if not found and len(folders) >= 2 and all(_INDEX_FOLDER_RE.match(name) for name in folders):
        for name in folders:
            try:
                found += _listing(Path(directory) / name)[0]
            except OSError:
                continue
    from workbench_ports import PORTS_NAMES, is_start_file

    if Path(directory).name.casefold() in PORTS_NAMES:  # only the start files are games (Merkliste 144)
        found = [item for item in found if is_start_file(item[0].name)] or found
    found.sort(key=lambda item: rom_name(directory, item[0]).casefold())
    return found


def _is_launcher(name: str) -> bool:
    from workbench_gamelist import is_launcher

    return is_launcher(name)


def _listing(directory: Path) -> tuple[list[tuple[Path, os.stat_result]], list[str]]:
    """The visible files of one folder with their stat, and its visible subfolders."""
    found, folders = [], []
    with os.scandir(directory) as entries:
        for entry in entries:
            name = entry.name
            if name.startswith(".") or name.casefold().startswith(_NO_ROM_PREFIX) or _is_launcher(name):
                continue
            try:
                is_file = entry.is_file()
                if not is_file and not entry.is_dir():
                    continue
                stat = entry.stat()
            except OSError:
                continue
            if getattr(stat, "st_file_attributes", 0) & _HIDDEN_ATTRIBUTE:
                continue
            if is_file:
                found.append((Path(directory) / name, stat))
            else:
                folders.append(name)
    return found, folders


def read_facts(path: Path, stat: os.stat_result | None = None, name: str | None = None) -> FileFacts:
    """Reads one file: size, change time and, for a ZIP, its contents. stat: from the folder listing, which
    keeps files apart that differ only in case (on Windows a call by name finds either of them). name: its
    name within the folder (rom_name), if it lies in a subfolder by initial."""
    try:
        stat = stat or path.stat()
        size, mtime = stat.st_size, stat.st_mtime_ns
    except OSError:
        size, mtime = None, None
    facts = FileFacts(name or path.name, size, mtime)
    if facts.is_zip:
        entry = Entry(path, "", [])
        read_zip(entry)
        facts.members = entry.members
        if entry.zip_error is not None:
            facts.zip_error_kind = entry.zip_error.kind
            facts.zip_error_text = str(entry.zip_error.values.get("error", ""))
    return facts


def scan_facts(directory: Path, progress=None, files: list[Path] | None = None) -> list[FileFacts]:
    """Reads the facts of all files of the folder; progress(done, total) counts files."""
    listed = rom_files_with_stat(directory) if files is None else [(path, None) for path in files]
    if progress:
        progress(0, len(listed))
    facts = []
    for done, (path, stat) in enumerate(listed, 1):
        facts.append(read_facts(path, stat, rom_name(directory, path)))
        if progress:
            progress(done, len(listed))
    return facts


def _entry_from_facts(directory: Path, facts: FileFacts, config: Config) -> Entry:
    name = PurePosixPath(facts.name).name  # A/Alleyway.zip: the letter is no name
    game, tag_groups = parse_tag_groups(name)
    tag_groups = [[config.canonical(tag) for tag in group] for group in with_letters(name, tag_groups)]
    entry = Entry(directory / facts.name, game, [tag for group in tag_groups for tag in group],
                  tag_groups=tag_groups)
    entry._size = facts.size
    entry._sha256 = facts.sha256
    if facts.is_zip:
        entry.zip_read = True
        entry.members = None if facts.zip_error_kind else list(facts.members or [])
        if facts.zip_error_kind:
            entry.zip_error = Note(facts.zip_error_kind, error=facts.zip_error_text)
            entry.zip_defective = facts.zip_error_kind in ("zip_encrypted", "zip_defective")
    return entry


def decide(directory: Path, facts: list[FileFacts], config: Config) -> list[GroupResult]:
    """Applies the rules to the facts of a folder; reads no ZIP again."""
    return decide_parts([(directory, facts)], config)


def decide_parts(parts: list[tuple[Path, list[FileFacts]]], config: Config, unnumbered=(),
                 titles: dict[str, str] | None = None, not_games=frozenset(),
                 precedence: dict[Path, int] | None = None, labels: dict[Path, str] | None = None,
                 listed: dict[Path, dict[str, str]] | None = None) -> list[GroupResult]:
    """Applies the rules to the facts of several folders at once, as one platform: a planned merge
    (famicom into nes) finds the duplicates across the folders. Each entry keeps the path of its folder.
    unnumbered: folders numbered through (a "top 100" collection subfolder): the number in front of a name
    is no part of it there, it neither wins a tie nor reaches the golden copy.
    titles: file name -> its name in the gamelist.xml. Files whose names there are the same and whose
    unpacked ROMs have the same size are one game, even if their file names differ: "Adventure Island
    Classic (Europe)" and "Hudson's Adventure Island (USA)".
    not_games: file names a scraper marked as no game ("ZZZ(notgame)"); they are marked to go.
    precedence: folder -> the precedence of its collection on a tie (Entry.precedence); missing: 0.
    labels: folder -> what its file gets where another folder's file has the same name and other content;
    missing: the folder's name. A folder of an included collection gets the collection's name (Merkliste 50).
    listed: folder -> file -> what No-Intro's lists say (Entry.listed; workbench_dat.listed_of), "open" where it
    was not checked yet. A game with such a file is decided without the lists, so that a check stopped halfway
    does not prefer what happened to be read first."""
    groups: dict[str, list[Entry]] = {}
    marked_no_game: list[Entry] = []
    same_title: dict[str, list[tuple[str, bool]]] = {}  # (title, size, numbers) -> (group key, has a region)
    joined: dict[str, str] = {}  # group key -> a group key it is one game with (union-find)
    seen: dict[str, tuple[Path, FileFacts]] = {}  # name -> the first folder's file of that name
    for directory, facts in parts:
        for item in facts:
            entry = _entry_from_facts(directory, item, config)
            entry.precedence = (precedence or {}).get(directory, 0)
            entry.listed = (listed or {}).get(directory, {}).get(item.name)
            if directory in unnumbered:  # only numbers of the list's width: "3-D WorldRunner" keeps its 3
                width = unnumbered[directory] if isinstance(unnumbered, dict) else None
                match = _GAME_NUMBER_RE.match(entry.game)
                if match and (width is None or len(match.group().strip(" ._-")) == width):
                    entry.game = entry.game[match.end():] or entry.game
            first = seen.setdefault(PurePosixPath(item.name).name.casefold(), (directory, item))
            if first[0] != directory and not _same_file(first[0] / first[1].name, first[1], entry.path, item):
                # Same name, other content: in the golden copy it gets "[folder]" in its name (as merging
                # did in 0.24), and the rules treat it so: "Gradius (Japan) [famicom].nes" ties with the other.
                label = (labels or {}).get(directory, directory.name)
                entry.tags.append(label)
                entry.tag_groups.append([label])
            key = game_key(entry.game)
            groups.setdefault(key, []).append(entry)
            if item.name in not_games:
                marked_no_game.append(entry)
            title = (titles or {}).get(item.name)
            size = unpacked_size(item)
            if title and size:
                same_title.setdefault(f"{game_key(title_without_tags(title))}	{size}	{sequel_numbers(entry.game)}",
                                      []).append((key, any(config.names_region(tag) for tag in entry.tags)))
    for alike in same_title.values():
        # Regions of one game: at least one of them names a region. Files without any ("Destiny of an Emperor -
        # Rise of Lu Bu V2", "... - Yuan Shaos Revenge") are hacks or editions of their own, however a scraper names them.
        if len(alike) < 2 or not any(has_region for _key, has_region in alike):
            continue
        for key, _has_region in alike[1:]:
            first_root, root = _joined_root(joined, alike[0][0]), _joined_root(joined, key)
            if first_root != root:
                joined[root] = first_root
    for key in list(groups):
        target = _joined_root(joined, key)
        if target != key and key in groups:
            groups.setdefault(target, []).extend(groups.pop(key))
    for entries in groups.values():
        if any(entry.listed == "open" for entry in entries):
            for entry in entries:
                entry.listed = None
    results = [analyze_group(entries, config, marked_no_game) for entries in groups.values()]
    return sorted(results, key=lambda result: result.title.casefold())


def _joined_root(joined: dict[str, str], key: str) -> str:
    while key in joined:
        key = joined[key]
    return key


def sequel_numbers(game: str) -> str:
    """The numbers in a file's game name, without 1 and without a list number in front: "Angry Bird 2" -> "2",
    "Rockman 1", "Mega Man" and "048.Splatterhouse" -> "", a name of only digits ("000578") -> "". Files whose
    numbers differ are no regions of one game even if a gamelist names them alike: a scraper gives "Angry Birds"
    and "Angry Bird 2" the same name."""
    title = re.sub(r"^\d+[.\s_-]*(?=\D)", "", game.strip())
    if title.isdigit():
        return ""
    return ",".join(sorted({number.lstrip("0") for number in re.findall(r"\d+", game_key(title))} - {"1", ""}))


def title_without_tags(title: str) -> str:
    """A name of the gamelist.xml without brackets: "Adventure Island (USA)" -> "Adventure Island"."""
    first = _TAG_RE.search(title)
    return (title[:first.start()] if first else title).strip()


def unpacked_size(facts: FileFacts) -> int | None:
    """The size of the ROM itself: of a ZIP the size of its contents; None for an unreadable ZIP."""
    if facts.is_zip:
        return sum(member.size for member in facts.members) if facts.members and not facts.zip_error_kind else None
    return facts.size


def _same_file(first: Path, first_facts: FileFacts, second: Path, second_facts: FileFacts) -> bool:
    """Two files of the same name in two folders of a planned merge: the same content?"""
    if first_facts.size != second_facts.size:
        return False
    if first_facts.sha256 and second_facts.sha256:
        return first_facts.sha256 == second_facts.sha256
    if first_facts.is_zip and first_facts.members is not None and second_facts.members is not None:
        return [(member.name, member.sha256) for member in first_facts.members] == \
            [(member.name, member.sha256) for member in second_facts.members]
    digests = []
    for path in (first, second):
        digest = hashlib.sha256()
        try:
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError:
            return False
        digests.append(digest.hexdigest())
    return digests[0] == digests[1]


def known_checksums(results: list[GroupResult]) -> dict[str, str]:
    """Checksums of plain files computed while deciding, by file name, to keep them with the facts."""
    return {
        entry.path.name: entry._sha256
        for result in results for entry in result.keep + result.marked
        if not entry.is_zip and entry._sha256
    }


def scan_directory(directory: Path, config: Config, progress=None) -> list[GroupResult]:
    """Analyzes the folder; progress(done, total) reports the state in files."""
    return decide(directory, scan_facts(directory, progress), config)


def _format_entry(entry: Entry) -> str:
    return entry.path.name + (f"  [{'; '.join(entry.notes)}]" if entry.notes else "")


def render_report(results: list[GroupResult], show_all: bool = False) -> str:
    """Creates the tree display."""
    blocks = []
    for result in results:
        if not result.marked and not show_all:
            continue
        lines = [tr("report.game", title=result.title)]
        lines.extend(f"+ {_format_entry(entry)}" for entry in result.keep)
        if result.marked:
            lines.append("  + " + tr("report.marked"))
            lines.extend(f"    - {_format_entry(entry)}" for entry in result.marked)
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def marked_paths(results: list[GroupResult]) -> list[Path]:
    return [entry.path for result in results for entry in result.marked]


def rename_plan(results: list[GroupResult]) -> tuple[list[tuple[Entry, Path]], list[Entry]]:
    """Kept files with a number in front of the name and their new name without it.

    Returns (renames, skipped). Skipped are files of a game with a .cue, .gdi or .m3u file
    (it names the files in its content) and files whose name without number is taken by a file
    that stays, or by another file of the plan.
    """
    marked = {os.path.normcase(os.path.abspath(entry.path)) for result in results for entry in result.marked}
    renames, skipped, taken = [], [], set()
    for result in results:
        listed = list_numbered(result.keep + result.marked)
        numbered = [entry for entry in result.keep if any(entry is other for other in listed)]
        if not numbered:
            continue
        if any(entry.path.suffix.casefold() in _INDEX_SUFFIXES for entry in result.keep):
            skipped.extend(numbered)
            continue
        for entry in numbered:
            target = entry.path.with_name(_FILE_NUMBER_RE.sub("", entry.path.name, count=1))
            key = os.path.normcase(os.path.abspath(target))
            if key in taken or (target.exists() and key not in marked):
                skipped.append(entry)
                continue
            taken.add(key)
            renames.append((entry, target))
    return renames, skipped


def matches_search(result: GroupResult, pattern: str) -> bool:
    """True if a file name of the game contains the pattern (text_matches)."""
    return text_matches((entry.path.name for entry in result.keep + result.marked), pattern)


def text_matches(texts, pattern: str) -> bool:
    """True if one of the texts contains the pattern; an empty pattern matches everything.

    Only * and ? are wildcards: ROM names often contain square brackets such as [!], so
    they stay ordinary characters here, unlike in fnmatch. Case does not count.
    Spaces at the start and the end do not count, unless the pattern is in quotation marks:
    " by " finds "Game by Mick" but not "Moby".
    """
    pattern = pattern.strip()
    if len(pattern) >= 2 and pattern[0] == pattern[-1] == '"':
        pattern = pattern[1:-1]  # exactly as typed, spaces included
    if not pattern:
        return True
    parts = (".*" if char == "*" else "." if char == "?" else re.escape(char) for char in pattern)
    regex = re.compile("".join(parts), re.IGNORECASE | re.DOTALL)
    return any(regex.search(text) for text in texts)


@dataclass
class Review:
    """State of the review; the window only displays it and contains no rules itself."""

    results: list[GroupResult]
    config: Config
    source: str = ""
    # Set when the folder is a platform of a collection: deleting and renaming update its database.
    collection_root: Path | None = None
    directory: Path | None = None
    # What t did last to a game, until k or x changes it: (game, file kept, file discarded or None).
    _swaps: dict[int, tuple[GroupResult, Entry, Entry | None]] = field(default_factory=dict, repr=False)

    def priority_text(self) -> str:
        return tr(
            "review.priority",
            regions=" > ".join(self.config.region_priority),
            source=self.source or tr("review.defaults"),
        )

    def has_work(self) -> bool:
        """Something for Proceed: marked files or names to shorten."""
        return any(result.marked for result in self.results) or bool(rename_plan(self.results)[0])

    def confirmed_saves(self, settings_path: Path) -> dict[str, int]:
        """The confirmed status or save files: from the database of a collection, else the settings file."""
        from workbench_state import load_confirmed_saves

        confirmed = load_confirmed_saves(settings_path)
        if self.collection_root is None or self.directory is None:
            return confirmed
        from workbench_db import confirmed_saves_of

        return confirmed_saves_of(self.collection_root, self.directory, confirmed)

    def confirm_save_files(self, confirmed: dict[str, int]) -> None:
        """Treats remembered files as legitimate, as long as their size has not changed.

        They stay kept, but no longer make their game visible or problematic.
        """
        for result in self.results:
            changed = False
            for entry in result.keep:
                if confirmed.get(save_file_key(entry.path)) != entry.size() or entry.size() is None:
                    continue
                notes = [note for note in entry.notes if not _has_note([note], "save_suspected")]
                if len(notes) != len(entry.notes):
                    entry.notes = notes + [Note("save_confirmed")]
                    changed = True
            if changed:
                result.problems = find_problems(result.keep, result.marked)

    def promote(self, result: GroupResult, entry: Entry) -> bool:
        """Keeps the file and sorts it in where the rules place it."""
        if entry not in result.marked:
            return False
        self._swaps.pop(id(result), None)
        place = result.place(entry)
        result.marked.remove(entry)
        entry.moved = not entry.moved
        if entry.moved:
            key = _sort_key(entry, self.config)
            position = next(
                (index for index, other in enumerate(result.keep) if key < _sort_key(other, self.config)),
                len(result.keep),
            )
        else:  # taken back: where it was (Merkliste 206)
            position = next((index for index, other in enumerate(result.keep)
                             if not other.moved and place < result.place(other)), len(result.keep))
        result.keep.insert(position, entry)
        result.retitle()
        self._record_move(entry, kept=True)
        return True

    def demote(self, result: GroupResult, entry: Entry) -> bool:
        """Marks the file for deletion and puts it at the end of the game; a k taken back goes where it was."""
        if entry not in result.keep:
            return False
        self._swaps.pop(id(result), None)
        result.place(entry)  # before the first move: notes the places
        result.keep.remove(entry)
        entry.moved = not entry.moved
        result.marked.append(entry)
        # The files of the rules in their places, then those marked by hand: the same after opening again.
        result.marked.sort(key=lambda other: (other.moved, result.place(other)))
        result.retitle()
        self._record_move(entry, kept=False)
        return True

    def swap(self, result: GroupResult, entry: Entry | None = None) -> tuple[Entry | None, Entry | None] | str:
        """t (Merkliste 208): keeps this discarded file and discards the one kept so far, in one step; on the kept
        file or the game's row (entry None) what t did last to this game is taken back, else the only discarded one is
        kept. Returns (kept, discarded), None where there is no such file, or why it cannot say which: "pick" (no or
        several discarded files), "several" (several kept)."""
        if entry is None or entry in result.keep:
            _game, kept, discarded = self._swaps.get(id(result), (None, None, None))
            if kept is not None and discarded is None:  # nothing was kept before: so again
                self.demote(result, kept)
                return None, kept
            if kept is not None:
                return self.swap(result, discarded)
            if len(result.marked) != 1:
                return "pick"
            entry = result.marked[0]
        if entry not in result.marked:
            return "pick"
        if len(result.keep) > 1:
            return "several"
        before = result.keep[0] if result.keep else None
        self.promote(result, entry)
        if before is not None:
            self.demote(result, before)
        self._swaps[id(result)] = (result, entry, before)
        return entry, before

    def _record_move(self, entry: Entry, kept: bool) -> None:
        """In a collection, k and x are kept in the database until Proceed or a new scan."""
        if self.collection_root is not None and self.directory is not None:
            from workbench_db import record_move

            record_move(self.collection_root, self.directory, entry, kept)

    def is_visible(self, result: GroupResult, show_all: bool = False, pattern: str = "",
                   only_removed: bool = False) -> bool:
        """Shows games of which some files are marked and some remain ("Discarded alternatives"), with show_all every
        game; only_removed shows only the games of which nothing remains: they have a view of their own and
        are not repeated under "Discarded alternatives".

        Games changed by hand stay visible unless the search excludes them; with only_removed only those the
        rules leave nothing of, so that k does not take the row away. A game of which x and k only swapped the
        kept file is not "not included" (Merkliste 161).
        """
        if not matches_search(result, pattern):
            return False
        if only_removed:
            return removes_whole_game(result) or (
                all(entry.moved for entry in result.keep) and not any(entry.moved for entry in result.marked))
        if self._moved_count([result]) > 0:
            return True
        if show_all:
            return True
        return (bool(result.marked) and not removes_whole_game(result)) or has_suspected_save_file(result)

    def nothing_to_do(self) -> bool:
        return (
            not marked_paths(self.results)
            and not self.moved_count()
            and not any(has_suspected_save_file(result) for result in self.results)
        )

    @staticmethod
    def _moved_count(results: list[GroupResult]) -> int:
        return sum(entry.moved for result in results for entry in result.keep + result.marked)

    def moved_count(self) -> int:
        return self._moved_count(self.results)

    def unsaved_moves(self) -> int:
        """k and x that leaving would lose: none in a collection, where each is in the database at once
        (Merkliste 62); a folder on its own keeps them only until it is closed."""
        if self.collection_root is not None and self.directory is not None:
            return 0
        return self.moved_count()

    def status(self, show_all: bool = False, pattern: str = "", only_removed: bool = False,
               visible: int | None = None) -> str:
        """visible: how many games are shown, where filters leave out more than the view and the text do."""
        if visible is None:
            visible = sum(self.is_visible(result, show_all, pattern, only_removed) for result in self.results)
        marked = len(marked_paths(self.results))
        problems = sum(
            bool(result.problems and (result.marked or show_all or has_suspected_save_file(result)))
            for result in self.results
        )
        return tr(
            "review.status", visible=visible, total=len(self.results), marked=marked,
            problems=problems, moved=self.moved_count(),
        )

def build_parser() -> argparse.ArgumentParser:
    # The options stay in English: The language is only known once --config has been read.
    parser = argparse.ArgumentParser(
        prog="rom_cleanup_workbench.py",
        description="Rom Cleanup Workbench: finds duplicate ROM files in a directory.",
        epilog="Copyright (C) 2026 M. Kärcher. Free software under the GNU General Public License, "
               "version 3 or later (see LICENSE). Use at your own risk: there is no warranty. We recommend "
               "running the program on a copy of your own ROM collection.",
    )
    parser.add_argument("directory", type=Path, nargs="?", help="directory to check (otherwise chosen in the window)")
    parser.add_argument("--tutorial", type=Path, nargs="?", const=Path(), metavar="FOLDER",
                        help="open the practice collection of the tutorial; the first time the program asks where to "
                             "put it (proposed: RCW-Tutorial in your home folder) and makes it")
    parser.add_argument("--config", type=Path, help="JSON configuration (default: redundanz_config.json)")
    parser.add_argument(
        "--priority", nargs="+", metavar="REGION",
        help=f'regions, best first, e.g. USA Europe Japan {NO_REGION} ("{NO_REGION}" = no region)',
    )
    parser.add_argument(
        "--delete-tag", nargs="*", metavar="INFO",
        help="extra info that always leads to deletion, e.g. Proto Beta",
    )
    parser.add_argument("--all", action="store_true", help="with --report-only: also show games without marked files")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--report-only", action="store_true", help="without window: only print the report in the terminal")
    mode.add_argument("--yes", action="store_true",
                      help="without window: update the golden copy of the game repository without asking (the "
                           "collection is only read)")
    mode.add_argument("--scan-all", action="store_true",
                      help="without window: scan every platform folder of the collection into the database of its "
                           "game repository (give the game repository or the roms folder)")
    mode.add_argument(
        "--review", choices=[REVIEW_ALL],
        help="open the list with only the games that have discarded alternatives",
    )
    parser.add_argument("--deep-scan", "--full", dest="full", action="store_true",
                        help="with --scan-all: read every file again (deep scan)")
    mode.add_argument("--remove-menu-entry", action="store_true",
                      help="Linux: take the menu entry of the AppImage away again")
    parser.add_argument(
        "--tui", action="store_true",
        help="use the terminal version instead of the window (automatic on Linux without a graphical display)",
    )
    parser.add_argument(
        "--ascii", action="store_true",
        help="terminal version with ASCII characters only, for terminals without UTF-8 "
             "(automatic on the Linux console); implies --tui",
    )
    parser.add_argument(
        "--colors", choices=("auto", "16", "256"), default="auto",
        help="colors of the terminal version (default: auto); 16 if a terminal shows the 256 colors wrong",
    )
    return parser


def _use_terminal_version(args: argparse.Namespace) -> bool:
    """--tui or --ascii, or Linux without a graphical display, for example over SSH or on the console."""
    if args.tui or args.ascii:
        return True
    if not sys.platform.startswith("linux"):
        return False
    return not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _run_in_terminal(args: argparse.Namespace, parser: argparse.ArgumentParser, analyze) -> int:
    """Runs only with --report-only, for example for scripts: the report, nothing is changed."""
    if args.directory is None:
        parser.error(tr("terminal.need_directory"))
    try:
        review = analyze(args.directory)
    except (OSError, ValueError, TypeError) as error:
        parser.error(str(error))

    print(review.priority_text())
    print()
    report = render_report(review.results, args.all)
    if report:
        print(report)
        print()

    paths = marked_paths(review.results)
    if not review.has_work():
        print(tr("terminal.no_duplicates"))
        return 0
    print(tr("terminal.summary", games=len(review.results), files=len(paths)))
    print(tr("terminal.nothing_deleted"))
    return 0


def _golden_in_terminal(args: argparse.Namespace, parser: argparse.ArgumentParser, load_config) -> int:
    """--yes: the golden copy of the game repository brought up to date, without a question."""
    from workbench_db import collection_root
    from workbench_golden import golden_plan, run_golden

    if args.directory is None:
        parser.error(tr("terminal.need_directory"))
    from workbench_db import is_collection, originals_of, other_system_message

    folder = args.directory
    refused = other_system_message(folder)
    if refused is not None:
        print(refused, file=sys.stderr)
        return 1
    if folder.is_dir() and collection_root(folder) is None and originals_of(folder) is None \
            and not is_collection(folder):
        print(tr("golden.only_repository"), file=sys.stderr)  # a folder on its own
        return 1
    roms = collection_root(folder) or _collection_in_terminal(folder)
    if roms is None or _in_use_in_terminal(roms):
        return 1
    try:
        plan = golden_plan(roms, load_config(), scan=True)
    except (OSError, ValueError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    if plan.problem:
        print(plan.problem, file=sys.stderr)
        return 1
    for line in plan.left_alone():
        print(line)
    if not plan.has_work():
        print(tr("golden.nothing"))
        return 0
    outcome = run_golden(plan)
    print(outcome.message(plan))
    return 1 if outcome.errors else 0


def _in_use_in_terminal(folder: Path) -> bool:
    """Whether another program has the game repository open; says so. Else it is this program's until the end."""
    from workbench_db import in_use_message

    message = in_use_message(folder)
    if message is not None:
        print(message, file=sys.stderr)
    return message is not None


def _collection_in_terminal(folder: Path) -> Path | None:
    """The roms folder of a game repository, or a roms folder that has one; else a message and None.

    Without a window nothing asks, so a roms folder without a game repository gets none here.
    """
    from workbench_db import is_collection, originals_of, other_system_message

    refused = other_system_message(folder)  # created under the other operating system (Merkliste 98)
    if refused is not None:
        print(refused, file=sys.stderr)
        return None
    roms = originals_of(folder) if folder.is_dir() else None
    if roms is not None and roms.is_dir():
        return roms
    if roms is not None:
        print(tr("repository.no_originals", originals=roms), file=sys.stderr)
    elif folder.is_dir() and is_collection(folder):
        print(tr("repository.missing", roms=folder), file=sys.stderr)
    else:
        print(tr("terminal.not_collection", directory=folder), file=sys.stderr)
    return None


def _scan_all_in_terminal(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """--scan-all: every platform of the roms folder into its database; prints one line per platform."""
    from workbench_db import scan_all

    if args.directory is None:
        parser.error("--scan-all needs the game repository or the roms folder")
    roms = _collection_in_terminal(args.directory)
    if roms is None or _in_use_in_terminal(roms):
        return 1
    finished = scan_all(roms, full=args.full)
    for platform, files, read in finished:
        print(tr("terminal.scan_platform", platform=platform, files=files, read=read))
    print(tr("terminal.scan_done", count=len(finished)))
    return 0


def _config_path(args: argparse.Namespace) -> Path | None:
    if args.config is not None:
        return args.config
    return DEFAULT_CONFIG_PATH if DEFAULT_CONFIG_PATH.exists() else None


def _apply_language(args: argparse.Namespace) -> None:
    """Sets the language once at the start: that of one's own settings, the system's without any (Merkliste 160). A
    broken configuration is reported later by the analysis."""
    from make_tutorial_collection import system_language

    path = _config_path(args)
    try:
        set_language(Config.load(path).language if path is not None else system_language())
    except (OSError, ValueError, TypeError):
        set_language(DEFAULT_LANGUAGE)


def _open_tutorial(args: argparse.Namespace) -> str | None:
    """--tutorial: the practice collection (Merkliste 135, 159). args.tutorial becomes its folder, or stays Path()
    where the program still has to ask for the place. Returns the error; None if all went well."""
    from make_tutorial_collection import default_folder, find_practice, open_practice, practice_repository
    from workbench_state import SETTINGS_PATH, known_repositories, save_practice

    if args.tutorial == Path():
        found = find_practice(SETTINGS_PATH)
        if found is None and (args.scan_all or args.yes or args.report_only):
            found = default_folder()  # without a window nothing asks
        if found is None:
            return None
        args.tutorial = found
    try:
        args.tutorial = open_practice(args.tutorial, tutorial_language(_config_path(args)))
        save_practice(SETTINGS_PATH, args.tutorial)
    except ValueError as error:
        return tr("tutorial.not_empty", folder=error)
    except OSError as error:
        return str(error)
    args.directory = practice_repository(args.tutorial, known_repositories(SETTINGS_PATH))
    return None


def tutorial_language(own: Path | None) -> str | None:
    """The language of a new practice collection: that of one's own settings; None (the system's) without them."""
    return current_language() if own is not None and own.exists() else None


def _show_start_error(text: str) -> None:
    """The packaged Windows program has no terminal: there the message gets a window."""
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        import tkinter
        from tkinter import messagebox

        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror("Rom Cleanup Workbench", text, parent=root)
        root.destroy()
    else:
        print(text, file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)
    _apply_language(args)
    if args.remove_menu_entry:
        from workbench_menu import remove_entry

        print(tr("menu.removed" if remove_entry() else "menu.none"))
        return 0
    if args.tutorial is not None:
        error = _open_tutorial(args)
        if error is not None:
            _show_start_error(error)
            return 1
    # The settings change the file the analysis reads; without one they create redundanz_config.json.
    config_file = ConfigFile(args.config) if args.config is not None else ConfigFile(DEFAULT_CONFIG_PATH,
                                                                                    DEFAULT_CONFIG_PATH)
    if args.directory is not None:
        config_file.follow(args.directory)
    elif args.tutorial is not None and args.tutorial != Path():
        config_file.follow(args.tutorial)

    def load_config() -> Config:
        """The configuration as the analysis uses it, also for the numbers of the overview."""
        try:
            config = Config.load(config_file.existing())
        except (OSError, ValueError, TypeError) as error:
            raise ValueError(tr("config.unreadable", error=error)) from error
        if args.priority:
            config = replace(config, region_priority=config.with_regions(args.priority))
        if args.delete_tag is not None:
            config = replace(config, delete_tags=args.delete_tag)
        return config

    def analyze(directory: Path, progress=None, rescan: bool = False, full: bool = False) -> Review:
        """Reads the configuration again for every analysis and examines the folder.

        A platform of a collection is decided from its database; rescan (F5) reads it again.
        A changed language only takes effect at the next start, so that window and notes match.
        """
        if not directory.is_dir():
            raise ValueError(tr("error.directory_not_found", directory=directory))
        config_path = config_file.existing()
        try:
            config = Config.load(config_path)
        except (OSError, ValueError, TypeError) as error:
            raise ValueError(tr("config.unreadable", error=error)) from error
        if args.priority:
            config = replace(config, region_priority=config.with_regions(args.priority))
        if args.delete_tag is not None:
            config = replace(config, delete_tags=args.delete_tag)
        source = "--priority" if args.priority else str(config_path or "")
        from workbench_db import collection_root, open_platform, platform_config

        root = collection_root(directory)
        if root is None:
            raise ValueError(tr("folder.no_collection", folder=directory))
        config = platform_config(root, directory, config)  # a platform's own settings, if it has them
        results = open_platform(root, directory, config, progress, rescan=rescan, full=full)
        return Review(results, config, source, collection_root=root, directory=directory)

    if args.report_only:  # reads only, beside an open window too
        return _run_in_terminal(args, parser, analyze)
    if args.scan_all or args.yes:
        import workbench_lock

        try:
            if args.scan_all:
                return _scan_all_in_terminal(args, parser)
            return _golden_in_terminal(args, parser, load_config)
        finally:
            workbench_lock.release()

    scope = _REVIEW_SCOPES.get(args.review)
    if _use_terminal_version(args):
        # Loaded only here: The window does not need Textual, the terminal version not tkinter.
        try:
            from rom_cleanup_workbench_tui import run_tui
        except ImportError as error:
            print(tr("terminal.no_textual", error=error), file=sys.stderr)
            print(tr("terminal.nothing_deleted"))
            return 1
        # None: the terminal version finds out itself whether it may draw more than ASCII.
        return run_tui(analyze, args.directory, scope, config_file, True if args.ascii else None,
                       config_loader=load_config, practice=args.tutorial, colors=args.colors)

    # Loaded only here: Without the window the program also runs without tkinter.
    try:
        from rom_cleanup_workbench_window import run_window

        return run_window(analyze, args.directory, scope, config_file, load_config, args.tutorial)
    except (ImportError, RuntimeError) as error:
        print(tr("terminal.no_window", error=error), file=sys.stderr)
        print(tr("terminal.nothing_deleted"))
        return 1


if __name__ == "__main__":
    sys.exit(main())

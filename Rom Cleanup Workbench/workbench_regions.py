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


"""Names and short forms of the regions and languages in file names (Merkliste 142), in the six languages of the
program, as No-Intro ("(Germany)", "(En,Fr,De)"), GoodTools ("(G)") and people write them. The settings' own
region_aliases are added to them.

A region and a language are two things: "(Germany)" is the German release, "(Europe) (En,Fr,De)" a European one
that speaks German as well."""

from __future__ import annotations

# region -> its names and short forms
REGIONS = {
    "USA": ("US", "U", "United States", "America", "Vereinigte Staaten", "Amerika", "Stati Uniti", "Estados Unidos",
            "États-Unis", "Etats-Unis", "アメリカ", "米国"),
    "Europe": ("Europa", "EU", "EUR", "E", "ヨーロッパ", "欧州"),
    "Japan": ("JP", "JPN", "JAP", "J", "Japon", "Japón", "Giappone", "日本"),
    "Germany": ("Deutschland", "Germania", "Alemania", "Allemagne", "ドイツ", "GER", "DEU"),
    "France": ("Frankreich", "Francia", "フランス", "FRA"),
    "Italy": ("Italien", "Italia", "Italie", "イタリア", "ITA"),
    "Spain": ("Spanien", "Spagna", "España", "Espana", "Espagne", "スペイン", "ESP", "SPA"),
}

# language code -> (the region it speaks for, its names). English speaks for none: USA and Europe both have it.
LANGUAGES = {
    "de": ("Germany", ("German", "Deutsch", "Tedesco", "Alemán", "Aleman", "Allemand", "ドイツ語")),
    "fr": ("France", ("French", "Französisch", "Francese", "Francés", "Frances", "Français", "Francais", "Fre",
                      "フランス語")),
    "it": ("Italy", ("Italian", "Italienisch", "Italiano", "イタリア語")),
    "es": ("Spain", ("Spanish", "Spanisch", "Spagnolo", "Español", "Espanol", "Espagnol", "Castellano",
                     "スペイン語")),
    "ja": ("Japan", ("Japanese", "Japanisch", "Giapponese", "Japonés", "Japones", "Japonais", "日本語")),
}

# GoodTools' letters for these regions count only as a bracket of their own, round and in capitals: [f] is a fixed
# dump, [S] a Super Game Boy game. (U, E and J are unmistakable and stand among the short forms above.)
LETTERS = {"G": "Germany", "F": "France", "I": "Italy", "S": "Spain", "W": "World"}

# Marks that are no other name of a region, but say where a release belongs (Merkliste 277): "(World)" is the same
# release in all three, Nintendo Power ("(NP)") loaded games in Japanese shops. They only take the place of the best
# of these regions: "(J)" and "(J) (NP)" stay two versions. An entry of their own in the priority list goes first.
BELONGS_TO = {"world": ("Japan", "USA", "Europe"), "np": ("Japan",)}


def with_letters(filename: str, groups: list[list[str]]) -> list[list[str]]:
    """The bracket contents of filename, with "(G)" named "Germany"."""
    return [[LETTERS[group[0]]] if len(group) == 1 and group[0] in LETTERS and f"({group[0]})" in filename else group
            for group in groups]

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

import contextlib
import gc
import hashlib
import importlib.util
import io
import json
import os
import sys
import queue
import re
import tempfile
import threading
import time
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest import mock

# ES-DE and RetroPie keep gamelists and media in the home folder; the tests never look at the real one.
os.environ["RCW_FRONTEND_HOME"] = str(Path(tempfile.gettempdir()) / "rcw-tests-no-frontend-home")

import rom_cleanup_workbench as rf
import translations


class CollectionSnapshot:
    """Every file and folder below a collection, hidden ones too: path, size, time and checksum.

    The safety net of the golden copy: the program only reads the collection, so a snapshot
    before and after anything it does must be the same (see docs/golden-copy-plan.md).
    """

    def __init__(self, root: Path):
        self.root = Path(root)
        self.files: dict[str, tuple[int, int, str]] = {}
        self.folders: set[str] = set()
        for folder, folders, files in os.walk(self.root):
            here = Path(folder)
            for name in folders:
                self.folders.add((here / name).relative_to(self.root).as_posix())
            for name in files:
                path = here / name
                status = path.stat()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.files[path.relative_to(self.root).as_posix()] = (status.st_size, status.st_mtime_ns, digest)

    def changes(self, later: "CollectionSnapshot") -> list[str]:
        """What happened between this snapshot and a later one, one line per path, sorted."""
        lines = [f"folder added: {path}" for path in later.folders - self.folders]
        lines += [f"folder removed: {path}" for path in self.folders - later.folders]
        lines += [f"file added: {path}" for path in later.files.keys() - self.files.keys()]
        lines += [f"file removed: {path}" for path in self.files.keys() - later.files.keys()]
        for path in self.files.keys() & later.files.keys():
            (size, mtime, digest), (new_size, new_mtime, new_digest) = self.files[path], later.files[path]
            if digest != new_digest or size != new_size:
                lines.append(f"file changed: {path}")
            elif mtime != new_mtime:
                lines.append(f"file touched: {path}")
        return sorted(lines)


def assert_collection_unchanged(test: unittest.TestCase, before: CollectionSnapshot) -> None:
    """Fails with the list of changes if anything below the collection differs from the snapshot."""
    changes = before.changes(CollectionSnapshot(before.root))
    if changes:
        test.fail("The collection was changed:\n" + "\n".join(changes))


def make_repository(test: unittest.TestCase, roms: Path, folder: Path | None = None):
    """The game repository of a test collection: by default the folder around roms (roms is its Originals)."""
    import workbench_db

    test.addCleanup(workbench_db.forget_repositories)
    repository, _taken_over = workbench_db.create_repository(folder or Path(roms).parent, roms)
    return repository


def workbench_db_repository(platform: Path):
    import workbench_db

    return workbench_db.repository_of(Path(platform).parent)


def drop_repository(repository) -> None:
    """For the tests of a folder on its own: the roms folder loses its game repository."""
    import shutil

    import workbench_db

    shutil.rmtree(repository.database)
    workbench_db.forget_repositories()


def suspected_save_keys(review) -> dict[str, int]:
    """The suspected status or save files of a review with their size, as confirmed files are stored."""
    return {rf.save_file_key(entry.path): entry.size() for result in review.results for entry in result.keep
            if rf._has_note(entry.notes, "save_suspected") and entry.size() is not None}


def rules_config():
    """The configuration the rule tests were written for: the earlier defaults.

    Priority USA > Europe > Japan > none > Beta, and Hack and Hacks as delete words. The program's
    own defaults (USA > Europe > none > Japan > Beta, no delete words) have tests of their own.
    """
    values = dict(rf.DEFAULT_CONFIG, region_priority=["USA", "Europe", "Japan", "none", "Beta"],
                  delete_tags=["Hack", "Hacks"])
    return rf.Config(**values)


class RedundanzTestCase(unittest.TestCase):
    def setUp(self):
        # The texts below are English; a test that switches the language switches it back.
        translations.set_language("en")
        self.addCleanup(translations.set_language, "en")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.config = rules_config()

    def write(self, name, content=b"data"):
        (self.dir / name).write_bytes(content)

    def write_zip(self, name, members):
        with zipfile.ZipFile(self.dir / name, "w") as archive:
            for member, content in members.items():
                archive.writestr(member, content)

    def scan(self):
        return rf.scan_directory(self.dir, self.config)

    def single(self):
        results = self.scan()
        self.assertEqual(len(results), 1)
        return results[0]

    @staticmethod
    def names(entries):
        return [entry.path.name for entry in entries]


class ParseFilenameTests(unittest.TestCase):
    def test_name_and_tags(self):
        self.assertEqual(rf.parse_filename("Title (USA) (Proto).bin"), ("Title", ["USA", "Proto"]))

    def test_no_brackets(self):
        self.assertEqual(rf.parse_filename("Title.zip"), ("Title", []))

    def test_extension_before_bracket(self):
        self.assertEqual(rf.parse_filename("Title.abc (Japan).abc"), ("Title", ["Japan"]))

    def test_several_regions_in_one_bracket(self):
        self.assertEqual(rf.parse_filename("Title (USA, Europe).md"), ("Title", ["USA", "Europe"]))

    def test_dot_in_game_name(self):
        self.assertEqual(rf.parse_filename("Dr. Mario (USA).nes"), ("Dr. Mario", ["USA"]))

    def test_version_in_game_name(self):
        self.assertEqual(rf.parse_filename("Title v1.1 (USA).bin"), ("Title", ["v1.1", "USA"]))

    def test_version_after_separator_in_game_name(self):
        self.assertEqual(rf.parse_filename("Title_v1.1 (USA).bin"), ("Title", ["v1.1", "USA"]))
        self.assertEqual(rf.parse_filename("Title - v1.1.bin"), ("Title", ["v1.1"]))

    def test_number_without_dot_stays_part_of_game_name(self):
        self.assertEqual(rf.parse_filename("Title V2.bin"), ("Title V2", []))


class GameKeyTests(unittest.TestCase):
    def assert_same(self, *names):
        self.assertEqual(len({rf.game_key(name) for name in names}), 1, names)

    def assert_different(self, first, second):
        self.assertNotEqual(rf.game_key(first), rf.game_key(second))

    def test_und_equals_ampersand(self):
        self.assert_same("Katz und Maus", "Katz & Maus", "Katz&Maus", "KATZ UND MAUS")

    def test_and_equals_und_and_ampersand(self):
        self.assert_same("Tom and Jerry", "Tom AND Jerry", "Tom & Jerry", "Tom&Jerry", "Tom und Jerry")

    def test_und_only_as_whole_word(self):
        self.assert_different("Hund", "H&")
        self.assert_different("Katz Hund Maus", "Katz H & Maus")

    def test_and_only_as_whole_word(self):
        self.assert_different("Andy", "& y")
        self.assert_different("Band Hero", "B & Hero")
        self.assert_different("Land", "L und")

    def test_the_at_start_or_end(self):
        self.assert_same("The Title", "Title The", "Title, The", "Title,The", "Title The,", "the title")

    def test_the_may_be_missing(self):
        self.assert_same("The Game", "Game, The", "Game The", "Game", "game")

    def test_the_only_as_whole_word(self):
        self.assert_different("Bathe", "The Ba")

    def test_the_inside_name_stays(self):
        self.assert_different("Title the Game", "Title Game")

    def test_only_the(self):
        self.assertEqual(rf.game_key("The"), "the")
        self.assertEqual(rf.game_key(", The"), ",the")

    def test_both_rules_combined(self):
        self.assert_same("The Katz und Maus", "Katz & Maus, The")

    def test_spaces_hyphens_and_underscores_are_ignored(self):
        self.assert_same("Pac-Man", "Pac Man", "Pac_Man", "PacMan", "pac - man", "PAC__MAN")

    def test_word_rules_work_with_separators(self):
        self.assert_same("Tom_and_Jerry", "Tom-und-Jerry", "Tom & Jerry", "Tom&Jerry")
        self.assert_same("The_Game", "The-Game", "Game-The", "Game_The", "Game")

    def test_vs_equals_versus_and_vs_with_dot(self):
        self.assert_same("Robocop vs Terminator", "Robocop vs. Terminator", "Robocop versus Terminator",
                         "Robocop VS Terminator", "Robocop Versus Terminator", "Robocop_vs._Terminator")

    def test_roman_numerals_one_to_nine_equal_numbers(self):
        for number, roman in enumerate(("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"), 1):
            self.assert_same(f"Final Fantasy {roman}", f"Final Fantasy {number}", f"final fantasy {roman.lower()}")
        self.assert_same("Street Fighter II - The World Warrior", "Street Fighter 2: The World Warrior".replace(":", ""))
        self.assert_same("Rocky IV (Part)", "Rocky 4 (Part)")

    def test_roman_numerals_only_as_whole_words(self):
        self.assert_different("Vivi", "5vi")
        self.assert_different("Mega Man X", "Mega Man 10")  # only I to IX
        self.assert_different("Final Fantasy XI", "Final Fantasy 11")
        self.assert_different("Final Fantasy VII", "Final Fantasy 6")
        self.assert_different("Xevious", "10evious")

    def test_roman_i_in_front_is_no_number(self):
        self.assert_different("I Robot", "Robot")
        self.assertFalse(rf.has_leading_number("I Robot"))

    def test_double_ampersand_equals_and(self):
        self.assert_same("Tom && Jerry", "Tom&&Jerry", "Tom & Jerry", "Tom and Jerry", "Tom und Jerry")

    def test_apostrophes_do_not_count(self):
        self.assert_same("Sullivan's Island", "Sullivan`s Island", "Sullivan´s Island", "Sullivan’s Island",
                         "Sullivans Island", "sullivans island")
        self.assert_same("Rock 'n' Roll Racing", "Rock n Roll Racing")

    def test_vs_only_as_whole_word(self):
        self.assert_different("Canvas Hero", "Canvs Hero")
        self.assert_different("Vsat", "Versusat")

    def test_number_in_front_of_the_name_is_ignored(self):
        self.assert_same("057 Robocop vs Terminator", "Robocop vs Terminator", "057 - Robocop versus Terminator",
                         "057. Robocop vs. Terminator", "1 Robocop vs Terminator", "057_Robocop_vs_Terminator")

    def test_number_rule_works_with_the(self):
        self.assert_same("057 The Game", "Game, The", "Game")

    def test_a_name_of_only_a_number_stays(self):
        self.assertEqual(rf.game_key("1942"), "1942")
        self.assert_different("1942", "1943")
        self.assert_different("057", "Robocop")

    def test_number_inside_or_attached_stays(self):
        self.assert_different("Robocop 3", "Robocop")
        self.assert_different("2Fast Racer", "Fast Racer")

    def test_n_in_1_collections_stay_apart(self):
        self.assert_different("4 in 1 Fun Pak", "3 in 1 Fun Pak")
        self.assert_different("4-in-1 Fun Pak", "3-in-1 Fun Pak")

    def test_name_of_only_separators_stays_own_title(self):
        self.assert_different("---", "___")


class VersionNumberTests(unittest.TestCase):
    def test_compares_numerically(self):
        self.assertGreater(rf.version_number(["v1.10"]), rf.version_number(["v1.9"]))

    def test_trailing_zero_does_not_matter(self):
        self.assertEqual(rf.version_number(["v1.0"]), rf.version_number(["v1"]))

    def test_other_notations(self):
        for tag in ("V1.1", "Ver 1.1", "Version 1.1", "Rev 1.1"):
            self.assertEqual(rf.version_number([tag]), (1, 1), tag)

    def test_revision_letters(self):
        self.assertGreater(rf.version_number(["Rev B"]), rf.version_number(["Rev A"]))

    def test_other_tags_are_no_version(self):
        for tag in ("USA", "vs", "Vera", "Revenge", "Disc 1"):
            self.assertEqual(rf.version_number([tag]), (), tag)


class AnalyzeTests(RedundanzTestCase):
    def test_example_from_specification(self):
        self.write("Katz und Maus (USA).abc", b"usa")
        self.write("Katz und Maus (Europa).abc", b"eur")
        self.write("Katz und Maus.abc (Japan).abc", b"jap")
        self.write_zip("Katz und Maus.zip", {"Katz und Maus.abc": b"usa"})

        report = rf.render_report(self.scan())

        self.assertEqual(
            report,
            "Katz und Maus (game name)\n"
            "+ Katz und Maus (USA).abc\n"
            "  + Discarded\n"
            "    - Katz und Maus (Europa).abc  [Priority: Europe after USA; Game content deviates from the kept version]\n"
            "    - Katz und Maus.abc (Japan).abc  [Priority: Japan after USA; Game content deviates from the kept version]\n"
            "    - Katz und Maus.zip  [Priority: none after USA; Content identical to Katz und Maus (USA).abc]",
        )

    def test_comparison_ignores_case(self):
        self.write("MaME (usa).bin")
        self.write("MAME (EUROPE).bin")
        self.write("mame.BIN")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["MaME (usa).bin"])
        self.assertEqual(len(result.marked), 2)

    def test_equivalent_names_form_one_group(self):
        self.write("The Katz und Maus (Japan).bin")
        self.write("Katz & Maus, The (USA).bin")
        self.write("Katz und Maus The (Europe).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Katz & Maus, The (USA).bin"])
        self.assertEqual(len(result.marked), 2)

    def test_file_without_the_belongs_to_same_group(self):
        self.write("The Game (Japan).bin")
        self.write("Game, The (Europe).bin")
        self.write("Game (USA).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Game (USA).bin"])
        self.assertEqual(len(result.marked), 2)

    def test_names_with_different_separators_form_one_group(self):
        self.write("Pac-Man (Japan).bin")
        self.write("Pac_Man (USA).bin")
        self.write("Pac Man (Europe).bin")
        self.write("PacMan.bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Pac_Man (USA).bin"])
        self.assertEqual(len(result.marked), 3)

    def test_falls_back_to_next_region(self):
        self.write("Title (Japan).bin")
        self.write("Title (Europe).bin")
        self.write("Title.bin")
        self.assertEqual(self.names(self.single().keep), ["Title (Europe).bin"])

    def test_custom_priority(self):
        self.config = rf.Config(["Japan", "none", "USA"], {}, [], [])
        self.write("Title (USA).bin")
        self.write("Title.bin")
        self.assertEqual(self.names(self.single().keep), ["Title.bin"])

    def test_best_region_of_combined_bracket_counts(self):
        self.write("Title (Japan, USA).bin")
        self.write("Title (Europe).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (Japan, USA).bin"])

    def test_delete_tag_marks_even_single_file(self):
        self.write("Title (USA) (Hack).bin")
        result = self.single()
        self.assertEqual(result.keep, [])
        self.assertEqual(self.names(result.marked), ["Title (USA) (Hack).bin"])

    def test_delete_tag_never_wins_over_other_files(self):
        self.write("Title (USA) (Hack 2).bin")
        self.write("Title (Japan).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Japan).bin"])

    def test_no_delete_words_and_japan_after_none_by_default(self):
        self.assertEqual(rf.DEFAULT_CONFIG["delete_tags"], [])
        self.assertEqual(rf.DEFAULT_CONFIG["region_priority"], ["USA", "Europe", "none", "Japan", "Beta"])
        self.config = rf.Config.load(None)
        for name in ("Title (USA) (Hack).bin", "Title (Japan).bin", "Title.bin"):
            self.write(name)
        result = self.single()
        # Without delete words the hack counts as USA and wins; a file without region beats Japan.
        self.assertEqual(self.names(result.keep), ["Title (USA) (Hack).bin"])
        self.assertEqual(sorted(self.names(result.marked)), ["Title (Japan).bin", "Title.bin"])

    def test_shipped_configuration_matches_the_defaults(self):
        shipped = json.loads(rf.DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
        for key in ("language", "region_priority", "delete_tags"):
            self.assertEqual(shipped[key], rf.DEFAULT_CONFIG[key], key)

    def test_hack_and_hacks_are_deleted_when_configured(self):
        self.write("Title (USA).bin")
        for name in ("Title (USA) (Hack).bin", "Title (USA) (Hacks).bin", "Title (Japan) (Hack 2).bin",
                     "Title (Hack by Someone).bin"):
            self.write(name)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).bin"])
        self.assertEqual(sorted(self.names(result.marked)), [
            "Title (Hack by Someone).bin", "Title (Japan) (Hack 2).bin", "Title (USA) (Hack).bin",
            "Title (USA) (Hacks).bin",
        ])
        notes = {entry.path.name: entry.notes for entry in result.marked}
        self.assertIn("Discarded according to delete keyword (Hack) - as requested", notes["Title (USA) (Hack).bin"])
        self.assertIn("Discarded according to delete keyword (Hacks) - as requested", notes["Title (USA) (Hacks).bin"])

    def test_proto_is_no_longer_deleted_by_default(self):
        self.write("Title (USA) (Proto).bin")
        self.write("Other (Hackers).bin")  # a word that only starts with Hack
        results = self.scan()
        self.assertEqual([result.marked for result in results], [[], []])

    def test_delete_tag_matches_whole_word_only(self):
        self.write("Title (Hackers).bin")
        self.assertEqual(self.single().marked, [])

    def test_all_discs_of_best_version_are_kept(self):
        self.write("Title (USA) (Disc 1).bin")
        self.write("Title (USA) (Disc 2).bin")
        self.write("Title (Europe) (Disc 1).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA) (Disc 1).bin", "Title (USA) (Disc 2).bin"])
        self.assertEqual(self.names(result.marked), ["Title (Europe) (Disc 1).bin"])

    def test_cue_and_bin_stay_together(self):
        self.write("Title (USA).bin")
        self.write("Title (USA).cue")
        self.assertEqual(self.single().marked, [])

    def test_tie_is_reported(self):
        self.write("Title (USA).bin")
        self.write("Title (USA) (Alt).bin", b"new")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).bin"])
        self.assertIn("Tie at priority", result.marked[0].notes)

    def test_highest_version_wins(self):
        self.write("Title (USA) (v1.0).bin")
        self.write("Title (USA) (v1.1).bin")
        self.write("Title (USA) (v1.10).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA) (v1.10).bin"])
        self.assertEqual(result.marked[0].notes, ["Older version", "Content identical to Title (USA) (v1.10).bin"])

    def test_versions_in_game_name_are_grouped(self):
        self.write("Title v1.0.bin")
        self.write("Title v1.1.bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title v1.1.bin"])

    def test_version_beats_file_without_version(self):
        self.write("Title (USA).bin")
        self.write("Title (USA) (Rev 1).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (USA) (Rev 1).bin"])

    def test_region_counts_before_version(self):
        self.write("Title (USA) (v1.0).bin")
        self.write("Title (Japan) (v2.0).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (USA) (v1.0).bin"])

    def test_beta_with_higher_version_still_loses(self):
        self.write("Title (USA) (v1.0).bin")
        self.write("Title (USA) (v2.0) (Beta).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (USA) (v1.0).bin"])

    def test_all_discs_of_highest_version_are_kept(self):
        self.write("Title (USA) (v1.1) (Disc 1).bin")
        self.write("Title (USA) (v1.1) (Disc 2).bin")
        self.write("Title (USA) (v1.0) (Disc 1).bin")
        result = self.single()
        self.assertEqual(len(result.keep), 2)
        self.assertEqual(self.names(result.marked), ["Title (USA) (v1.0) (Disc 1).bin"])

    def test_beta_loses_even_against_file_without_region(self):
        self.write("Title (USA) (Beta).bin")
        self.write("Title.bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title.bin"])
        self.assertEqual(self.names(result.marked), ["Title (USA) (Beta).bin"])

    def test_beta_is_kept_if_nothing_else_exists(self):
        self.write("Title (Beta 2).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Beta 2).bin"])
        self.assertEqual(result.marked, [])

    def test_betas_are_ordered_by_region(self):
        self.write("Title (Japan) (Beta).bin")
        self.write("Title (USA) (Beta).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (USA) (Beta).bin"])

    def test_highest_beta_number_wins(self):
        self.write("Title (USA) (Beta 1).bin")
        self.write("Title (USA) (Beta 2).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA) (Beta 2).bin"])
        self.assertEqual(self.names(result.marked), ["Title (USA) (Beta 1).bin"])
        self.assertIn("Older beta", result.marked[0].notes)
        self.assertEqual(result.problems, [])

    def test_beta_numbers_are_compared_numerically(self):
        self.write("Title (Beta 9).bin")
        self.write("Title (Beta 10).bin")
        self.write("Title (Beta).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Beta 10).bin"])
        self.assertEqual(self.names(result.marked), ["Title (Beta 9).bin", "Title (Beta).bin"])

    def test_region_counts_before_beta_number(self):
        self.write("Title (Japan) (Beta 2).bin")
        self.write("Title (USA) (Beta 1).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (USA) (Beta 1).bin"])

    def test_beta_number_does_not_beat_a_release(self):
        self.write("Title (Japan).bin")
        self.write("Title (USA) (Beta 3).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (Japan).bin"])

    def test_all_discs_of_highest_beta_are_kept(self):
        for name in ("(Beta 1) (Disc 1)", "(Beta 1) (Disc 2)", "(Beta 2) (Disc 1)", "(Beta 2) (Disc 2)"):
            self.write(f"Title (USA) {name}.bin")
        result = self.single()
        self.assertEqual(
            self.names(result.keep), ["Title (USA) (Beta 2) (Disc 1).bin", "Title (USA) (Beta 2) (Disc 2).bin"],
        )

    def test_keyword_number(self):
        for tags, expected in (
            (["Beta 2"], (2,)), (["beta2"], (2,)), (["Beta 1.10"], (1, 10)), (["Beta"], ()),
            (["Beta 2.0"], (2,)), (["Betamax 3"], ()), (["Beta v2"], ()), (["USA", "Beta 4"], (4,)),
        ):
            self.assertEqual(self.config.keyword_number(tags), expected, tags)

    # Keywords in the priority list (docs/keywords-plan.md, step 1) --------------------------

    def use_priority(self, *entries, **options):
        self.config = rf.Config(list(entries), dict(rf.DEFAULT_CONFIG["region_aliases"], **options.get(
            "aliases", {})), [], list(rf.DEFAULT_CONFIG["part_tags"]))

    def test_beta_at_the_end_of_the_list_loses_to_a_worse_region(self):
        self.use_priority("USA", "Europe", "Japan", "none", "Beta")
        self.write("Title (USA) (Beta).bin")
        self.write("Title (Japan).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Japan).bin"])
        self.assertEqual(self.names(result.marked), ["Title (USA) (Beta).bin"])

    def test_several_regions_in_one_bracket_still_count_with_the_best(self):
        # The user's own list puts Japan after "none": (USA, Japan) must still count as USA.
        self.use_priority("Germany", "Europe", "USA", "none", "Japan", "Beta")
        self.write("Title (USA, Japan).bin")
        self.write("Title (Europe) (Beta).bin")
        self.write("Title.bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA, Japan).bin"])
        self.assertEqual(self.config.rank(["USA", "Japan"], [["USA", "Japan"]]), (2, 2))
        self.assertEqual(self.config.rank(["Japan"]), (4, 3))  # after "none", and no better than it

    def test_region_after_none_loses_to_a_file_without_region(self):
        self.use_priority("Germany", "Europe", "USA", "none", "Japan")
        self.write("Title (Japan).bin")
        self.write("Title (Rev 1).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (Rev 1).bin"])

    def test_order_of_the_keywords_counts(self):
        self.use_priority("USA", "Europe", "none", "Beta", "Proto")
        self.write("Title (USA) (Proto).bin")
        self.write("Title (Europe) (Beta).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (Europe) (Beta).bin"])
        self.use_priority("USA", "Europe", "none", "Proto", "Beta")
        self.assertEqual(self.names(self.single().keep), ["Title (USA) (Proto).bin"])

    def test_keywords_match_whole_words_with_numbers(self):
        self.use_priority("USA", "none", "Alpha")
        self.write("Title (USA) (Alpha 2).bin")
        self.write("Title (USA) (Alpha 1).bin")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA) (Alpha 2).bin"])
        self.assertIn("Older beta", result.marked[0].notes)
        self.write("Title (USA) (Alphabet).bin")  # no keyword: an ordinary USA file
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA) (Alphabet).bin"])
        self.assertEqual(self.names(result.marked), ["Title (USA) (Alpha 2).bin", "Title (USA) (Alpha 1).bin"])

    # Names of regions and languages (Merkliste 142) -------------------------------------------

    def test_every_name_of_a_region_counts_as_that_region(self):
        self.use_priority("Germany", "France", "Italy", "Spain", "Europe", "USA", "none", "Japan")
        for place, names in enumerate((
                ("Deutschland", "Germania", "Alemania", "Allemagne", "ドイツ", "GER"), ("Frankreich", "Francia"),
                ("Italien", "Italia", "Italie"), ("Spanien", "España", "Espagne"), ("Europa", "EU", "E"),
                ("US", "U", "États-Unis"))):
            for name in names:
                self.assertEqual(self.config.rank([name]), (place, place), name)
        self.assertEqual(self.config.rank(["J"])[0], 7)

    def test_the_region_comes_before_its_language_and_that_before_the_rest(self):
        self.use_priority("Germany", "Europe", "USA", "none", "Japan", "Beta")
        names = ["Title (Germany).bin", "Title (De).bin", "Title (Europe) (En,Fr,De).bin", "Title (USA) (En,De).bin",
                 "Title (Europe) (En,Fr).bin", "Title (USA).bin", "Title (Europe) (En,De) (Beta).bin"]
        ranks = [self.config.rank([], rf.parse_tag_groups(name)[1]) for name in names]
        self.assertEqual([place for place, _best in ranks], [0, 0.5, 0.5, 0.5, 1, 2, 5])
        self.assertLess(ranks[2], ranks[3])  # Europe before USA, both with German
        for name in names[2:]:
            self.write(name)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Europe) (En,Fr,De).bin"])
        notes = [str(note) for entry in result.marked for note in entry.notes]
        self.assertTrue(any("Germany (De)" in note for note in notes), notes)

    def test_a_language_never_pushes_a_file_back(self):
        self.use_priority("USA", "Europe", "none", "Japan")
        self.assertEqual(self.config.rank([], [["USA"], ["En", "Ja"]]), (0, 0))
        self.assertEqual(self.config.rank([], [["En", "Ja"]]), (2, 2))
        self.assertEqual(self.config.rank([], [["World"], ["En"], ["Ja"]]), (2, 2))
        self.assertEqual(self.config.rank([], [["Ja"]])[0], 3.5)  # in Japanese only

    def test_single_letters_count_only_in_round_brackets(self):
        self.use_priority("Germany", "France", "none")
        for name, expected in (("Title (F).bin", "france"), ("Title [f].bin", "f"), ("Title [F].bin", "f"),
                               ("Title (f).bin", "f"), ("Title (G) [!].bin", "germany")):
            entry = rf._entry_from_facts(Path("."), rf.FileFacts(name, 1, 1), self.config)
            self.assertEqual(entry.tags[0], expected, name)

    def test_own_names_are_added_and_may_take_a_name_over(self):
        self.use_priority("Germany", "Asia", "none", aliases={"Germany": ["DE", "Bundesrepublik"], "Asia": ["JP"]})
        self.assertEqual(self.config.rank(["Bundesrepublik"])[0], 0)
        self.assertEqual(self.config.rank(["Allemagne"])[0], 0)
        self.assertEqual(self.config.rank([], [["En", "De"]])[0], 0.5)  # stays a language
        self.assertEqual(self.config.rank(["JP"])[0], 1)

    def test_delete_keywords_find_the_other_names_of_a_region_but_no_language_list(self):
        config = rf.Config(["USA", "none"], {}, ["Deutschland", "Deutsch"], [])
        self.assertEqual(config.delete_reason(["germany"]), "Deutschland")
        self.assertEqual(config.delete_reason([], [["de"]]), "Deutsch")
        self.assertIsNone(config.delete_reason([], [["europe"], ["en", "fr", "de"]]))

    def test_the_same_settings_written_differently_need_no_new_count(self):
        from workbench_db import config_key

        one = rf.Config(["Germany", "none"], {"Germany": ["DE", "GER"]}, ["Hack", "Beta"], ["Disc"])
        other = rf.Config(["Deutschland", "keine"], {}, ["beta", "Hack"], ["Disc"])
        self.assertEqual(config_key(one), config_key(other))
        self.assertNotEqual(config_key(one), config_key(rf.Config(["USA", "none"], {}, ["Hack", "Beta"], ["Disc"])))

    def test_old_low_priority_tags_become_keywords_after_none(self):
        config = rf.Config(["USA", "none", "Japan"], {}, [], [], ["Beta", "Proto", "japan"])
        self.assertEqual(config.region_priority, ["USA", "none", "Japan", "Beta", "Proto"])
        self.assertEqual(config.low_priority_tags, [])
        without_none = rf.Config(["USA", "Europe"], {}, [], [], ["Beta"])
        self.assertEqual(without_none.region_priority, ["USA", "Europe", "none", "Beta"])

    def test_old_configuration_file_with_low_priority_tags_still_loads(self):
        temp = tempfile.TemporaryDirectory()  # not in the game folder: it would count as a game
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "old.json"
        path.write_text('{"region_priority": ["Germany", "Europe", "USA", "none", "Japan"], '
                        '"low_priority_tags": ["Beta", "Proto", "Alpha"], "delete_tags": []}', encoding="utf-8")
        self.config = rf.Config.load(path)
        self.assertEqual(self.config.region_priority,
                         ["Germany", "Europe", "USA", "none", "Japan", "Beta", "Proto", "Alpha"])
        self.write("Title (USA) (Beta).bin")
        self.write("Title (Japan).bin")
        self.assertEqual(self.names(self.single().keep), ["Title (Japan).bin"])

    def test_priority_option_keeps_the_keywords_of_the_configuration(self):
        config = rf.Config(["USA", "Europe", "none", "Beta", "Proto"], {}, [], [])
        self.assertEqual(config.with_regions(["Japan", "USA"]), ["Japan", "USA", "none", "Beta", "Proto"])
        self.assertEqual(config.with_regions(["Japan", "none"]), ["Japan", "none"])  # given whole
        self.assertEqual(config.with_regions(["Beta", "USA"]), ["Beta", "USA", "none", "Proto"])

    def test_keyword_inside_a_zip_is_no_region_for_its_name(self):
        self.use_priority("USA", "Europe", "none", "Beta")
        self.write_zip("Title.zip", {"Title (Beta).bin": b"zip"})
        self.write("Title (Europe).bin", b"plain")
        result = self.single()
        zip_entry = next(entry for entry in result.keep + result.marked if entry.is_zip)
        self.assertNotIn("beta", zip_entry.tags)
        self.assertFalse(any("Beta" in note for note in zip_entry.notes))

    def test_much_smaller_file_is_kept_as_suspected_save_file(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title.cht", b"x" * 100)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).sfc", "Title.cht"])
        self.assertEqual(result.marked, [])
        [note] = [note for note in result.keep[1].notes if note.startswith("Suspected")]
        self.assertEqual(note, "Suspected status or save file: less than 1/4 of the size of Title (USA).sfc")
        self.assertIn("Suspected status or save file", result.problems)

    def test_file_of_exactly_a_quarter_is_marked_as_usual(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title (Japan).sfc", b"x" * 250)
        result = self.single()
        self.assertEqual(self.names(result.marked), ["Title (Japan).sfc"])
        self.assertEqual(result.problems, [])

    def test_files_of_similar_size_are_marked_as_usual(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title (Japan).sfc", b"x" * 900)
        self.assertEqual(self.names(self.single().marked), ["Title (Japan).sfc"])

    def test_small_file_next_to_a_large_file_of_its_version_stays_marked(self):
        self.write("Title (USA).cue", b"x" * 10)
        self.write("Title (USA).bin", b"x" * 1000)
        self.write("Title (Japan).cue", b"x" * 10)
        self.write("Title (Japan).bin", b"x" * 1000)
        result = self.single()
        self.assertEqual(self.names(result.marked), ["Title (Japan).bin", "Title (Japan).cue"])
        self.assertEqual(result.problems, [])

    def test_delete_tag_still_marks_a_small_file(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title (USA) (Hack).sfc", b"x" * 10)
        self.assertEqual(self.names(self.single().marked), ["Title (USA) (Hack).sfc"])

    def test_zip_is_compared_by_its_unpacked_size(self):
        self.write("Title (USA).sfc", b"x" * 4000)
        with zipfile.ZipFile(self.dir / "Title (Japan).zip", "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("Title (Japan).sfc", b"x" * 3000)
        result = self.single()
        self.assertTrue((self.dir / "Title (Japan).zip").stat().st_size * 4 < 4000)
        self.assertEqual(self.names(result.marked), ["Title (Japan).zip"])

    def test_save_state_next_to_zip_does_not_push_out_the_rom(self):
        """The case from the window: 1941.cht was kept and 1941.zip marked."""
        self.write("1941.cht", b"x" * 500)
        self.write_zip("1941.zip", {"1941.bin": b"x" * 100_000})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["1941.zip", "1941.cht"])
        self.assertEqual(result.marked, [])
        self.assertTrue(any(note.startswith("Suspected") for note in result.keep[1].notes))
        self.assertFalse(any(note.startswith("WARNING") for entry in result.keep for note in entry.notes))

    def test_save_file_with_better_region_does_not_push_out_the_rom(self):
        self.write("Title (USA).cht", b"x" * 100)
        self.write("Title (Japan).sfc", b"x" * 1000)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Japan).sfc", "Title (USA).cht"])
        self.assertEqual(result.marked, [])

    def test_save_file_does_not_hide_a_real_duplicate(self):
        self.write("Title.cht", b"x" * 100)
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title (Japan).sfc", b"x" * 1000)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).sfc", "Title.cht"])
        self.assertEqual(self.names(result.marked), ["Title (Japan).sfc"])

    def test_small_plain_file_next_to_a_zip_of_its_version_is_suspected(self):
        self.write("Title (USA).cht", b"x" * 100)
        self.write_zip("Title (USA).zip", {"Title (USA).sfc": b"x" * 1000})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).zip", "Title (USA).cht"])
        self.assertEqual(result.marked, [])

    def test_small_file_of_a_marked_version_is_marked_with_it(self):
        """Dead or Alive 2: The small .A1.bin belongs to the [RDC] version and goes with it."""
        self.write("Dead or Alive 2 (USA).cdi", b"x" * 8000)
        self.write("Dead or Alive 2 (USA)[RDC].A1.bin", b"x" * 100)
        self.write("Dead or Alive 2 (USA)[RDC].cdi", b"x" * 8000)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Dead or Alive 2 (USA).cdi"])
        self.assertEqual(
            self.names(result.marked), ["Dead or Alive 2 (USA)[RDC].A1.bin", "Dead or Alive 2 (USA)[RDC].cdi"],
        )

    def test_small_track_of_its_version_stays_marked(self):
        self.write("Title (USA) (Track 1).bin", b"x" * 8000)
        self.write("Title (USA) (Track 2).bin", b"x" * 100)
        self.write("Title (Japan) (Track 1).bin", b"x" * 8000)
        self.write("Title (Japan) (Track 2).bin", b"x" * 100)
        result = self.single()
        self.assertEqual(self.names(result.marked), ["Title (Japan) (Track 1).bin", "Title (Japan) (Track 2).bin"])
        self.assertEqual(result.problems, [])

    def test_small_gdi_of_its_version_stays_marked(self):
        self.write("Title (USA).gdi", b"x" * 10)
        self.write("Title (USA) (Track 1).bin", b"x" * 8000)
        self.write("Title (Japan).gdi", b"x" * 10)
        self.write("Title (Japan) (Track 1).bin", b"x" * 8000)
        result = self.single()
        self.assertEqual(self.names(result.marked), ["Title (Japan) (Track 1).bin", "Title (Japan).gdi"])

    def test_much_smaller_file_can_still_be_demoted_by_hand(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title.cht", b"x" * 100)
        result = self.single()
        review = rf.Review([result], self.config)
        self.assertTrue(review.demote(result, result.keep[1]))
        self.assertEqual(self.names(result.marked), ["Title.cht"])

    def test_delete_tag_wins_over_low_priority_tag(self):
        self.config = rf.Config(["USA", "none"], {}, ["Beta"], [], ["Beta"])
        self.write("Title (Beta).bin")
        self.assertEqual(self.names(self.single().marked), ["Title (Beta).bin"])


class PreferZipTests(RedundanzTestCase):
    """prefer_zip: the same game as a plain file and as a ZIP file, the ZIP file remains."""

    def setUp(self):
        super().setUp()
        self.config = replace(self.config, prefer_zip=True)

    def test_default_keeps_the_plain_file(self):
        self.assertFalse(rf.DEFAULT_CONFIG["prefer_zip"])
        self.assertFalse(rf.Config.load(None).prefer_zip)

    def test_zip_with_the_same_content_remains_and_the_plain_file_is_marked(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (USA).zip", {"Title (USA).bin": b"rom"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).zip"])
        self.assertEqual(self.names(result.marked), ["Title (USA).bin"])
        notes = result.marked[0].notes
        self.assertIn("ZIP file preferred", notes)
        self.assertIn("Content identical to Title (USA).zip", notes)
        self.assertEqual(result.problems, [])

    def test_plain_file_with_other_content_gets_a_warning_and_a_problem(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (USA).zip", {"Title (USA).bin": b"different"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).zip"])
        self.assertEqual(self.names(result.marked), ["Title (USA).bin"])
        self.assertEqual(result.marked[0].notes[-1], "Game content deviates from the kept version")
        self.assertIn("Same version as the kept file, but different content", result.problems)

    def test_all_plain_files_of_the_version_give_way(self):
        self.write("Title (USA).cue", b"cue" * 10)
        self.write("Title (USA).bin", b"bin" * 10)
        self.write_zip("Title (USA).zip", {"Title (USA).cue": b"cue" * 10, "Title (USA).bin": b"bin" * 10})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).zip"])
        self.assertEqual(sorted(self.names(result.marked)), ["Title (USA).bin", "Title (USA).cue"])
        self.assertEqual(result.problems, [])

    def test_the_priority_still_comes_first(self):
        self.write("Title (USA).bin", b"usa")
        self.write_zip("Title (Japan).zip", {"a.bin": b"jap"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).bin"])
        self.assertEqual(self.names(result.marked), ["Title (Japan).zip"])

    def test_an_unreadable_zip_pushes_out_no_plain_file(self):
        self.write("Title (USA).bin", b"rom")
        self.write("Title (USA).zip", b"not a zip")
        result = self.single()
        self.assertIn("Title (USA).bin", self.names(result.keep))
        self.assertNotIn("Title (USA).bin", self.names(result.marked))

    def test_off_the_plain_file_remains_as_before(self):
        self.config = replace(self.config, prefer_zip=False)
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (USA).zip", {"Title (USA).bin": b"rom"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).bin"])
        self.assertIn("Plain file preferred", result.marked[0].notes)

    def test_the_configuration_file_switches_it(self):
        path = self.dir.parent / f"{self.dir.name}-config.json"
        self.addCleanup(path.unlink, missing_ok=True)
        path.write_text('{"prefer_zip": true}', encoding="utf-8")
        self.assertTrue(rf.Config.load(path).prefer_zip)
        path.write_text('{"prefer_zip": "yes"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            rf.Config.load(path)


class EquivalenceTests(RedundanzTestCase):
    def test_numbered_and_vs_spellings_are_one_game(self):
        self.write("057 Robocop vs Terminator (USA).md", b"usa")
        self.write("Robocop versus Terminator (Europe).md", b"eur")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["057 Robocop vs Terminator (USA).md"])
        self.assertEqual(self.names(result.marked), ["Robocop versus Terminator (Europe).md"])
        self.assertIn("Different spellings of the name", result.problems)


class NumberInFrontTests(RedundanzTestCase):
    """073 Batman: in a tie the name with the number wins; region and delete keywords come first."""

    def test_same_version_the_numbered_name_remains(self):
        self.write("073 Batman (USA).sfc", b"rom")
        self.write("Batman (USA).sfc", b"rom")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["073 Batman (USA).sfc"])
        self.assertEqual(self.names(result.marked), ["Batman (USA).sfc"])
        self.assertIn("Name with number preferred", result.marked[0].notes)

    def test_numbered_name_wins_a_tie_in_extra_info(self):
        # The number comes before "fewer extra info", which would favor the other file.
        self.write("073 Batman (USA) (Alt).sfc", b"one")
        self.write("Batman (USA).sfc", b"two")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["073 Batman (USA) (Alt).sfc"])
        self.assertEqual(self.names(result.marked), ["Batman (USA).sfc"])

    def test_region_wins_over_the_number(self):
        self.write("073 Batman (Europe).sfc", b"eur")
        self.write("Batman (USA).sfc", b"usa")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Batman (USA).sfc"])
        self.assertEqual(self.names(result.marked), ["073 Batman (Europe).sfc"])

    def test_delete_keyword_wins_over_the_number(self):
        self.write("073 Batman (USA) (Hack).sfc", b"hack")
        self.write("Batman (USA).sfc", b"usa")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Batman (USA).sfc"])
        self.assertIn("Discarded according to delete keyword (Hack) - as requested", result.marked[0].notes)

    def test_newer_version_wins_over_the_number(self):
        self.write("073 Batman (USA).sfc", b"old")
        self.write("Batman (USA) (Rev 1).sfc", b"new")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Batman (USA) (Rev 1).sfc"])

    def test_all_parts_of_the_numbered_version_remain(self):
        self.write("073 Batman (USA).cue", b"c" * 10)
        self.write("073 Batman (USA).bin", b"b" * 10)
        self.write("Batman (USA).cue", b"c" * 10)
        self.write("Batman (USA).bin", b"b" * 10)
        result = self.single()
        self.assertEqual(sorted(self.names(result.keep)), ["073 Batman (USA).bin", "073 Batman (USA).cue"])
        self.assertEqual(sorted(self.names(result.marked)), ["Batman (USA).bin", "Batman (USA).cue"])

    def test_numbered_zip_beats_plain_file_without_number(self):
        self.write("Batman (USA).sfc", b"rom")
        self.write_zip("073 Batman (USA).zip", {"Batman (USA).sfc": b"rom"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["073 Batman (USA).zip"])
        self.assertIn("Name with number preferred", result.marked[0].notes)

    def test_two_numbers_stay_together_as_before(self):
        self.write("073 Batman (USA).sfc", b"one")
        self.write("112 Batman (USA).sfc", b"two")
        self.assertEqual(self.single().marked, [])

    def test_number_alone_or_n_in_1_counts_as_no_number(self):
        self.assertTrue(rf.has_leading_number("073 Batman"))
        self.assertTrue(rf.has_leading_number("073 - Batman"))
        self.assertFalse(rf.has_leading_number("1942"))
        self.assertFalse(rf.has_leading_number("4 in 1 Fun Pak"))
        self.assertFalse(rf.has_leading_number("Batman 2"))


class RenameNumberTests(RedundanzTestCase):
    """The golden copy drops the number in front of the kept names: 073 Batman (USA).sfc -> Batman (USA).sfc."""

    def review(self):
        return rf.Review(self.scan(), self.config)

    def kept(self, review):
        """The names the kept files get in the golden copy (rename_plan); the folder itself stays as it is."""
        renames = {entry.path.name: target.name for entry, target in rf.rename_plan(review.results)[0]}
        return sorted(renames.get(entry.path.name, entry.path.name)
                      for result in review.results for entry in result.keep)

    def test_the_numbered_file_is_marked_and_the_kept_one_loses_its_number(self):
        self.write("073 Batman (USA).sfc", b"rom")
        self.write("Batman (USA).sfc", b"rom")
        review = self.review()
        self.assertEqual(self.names(review.results[0].keep), ["073 Batman (USA).sfc"])  # its copy is marked
        self.assertEqual(self.kept(review), ["Batman (USA).sfc"])

    def test_every_separator_after_the_number_goes(self):
        for name in ("057 - Robocop (USA).md", "058. Contra (USA).nes", "059_Zelda (USA).sfc", "060 Tetris.gb"):
            self.write(name)
        self.assertEqual(self.kept(self.review()),
                         ["Contra (USA).nes", "Robocop (USA).md", "Tetris.gb", "Zelda (USA).sfc"])

    def test_names_that_are_numbers_stay(self):
        for name in ("1942 (Japan).bin", "4 in 1 Fun Pak (USA).gb", "2Fast (USA).gba"):
            self.write(name)
        review = self.review()
        self.assertFalse(review.has_work())
        self.assertEqual(self.kept(review), ["1942 (Japan).bin", "2Fast (USA).gba", "4 in 1 Fun Pak (USA).gb"])

    def test_nothing_marked_still_has_the_renames_as_work(self):
        self.write("073 Batman (USA).sfc", b"rom")
        review = self.review()
        self.assertTrue(review.has_work())
        self.assertEqual(self.kept(review), ["Batman (USA).sfc"])

    def test_games_with_a_cue_file_keep_their_number(self):
        self.write("073 Batman (USA).cue", b'FILE "073 Batman (USA).bin" BINARY')
        self.write("073 Batman (USA).bin", b"b" * 100)
        review = self.review()
        self.assertFalse(review.has_work())
        self.assertEqual(len(rf.rename_plan(review.results)[1]), 2)  # skipped: the cue file names them
        self.assertIn("073 Batman (USA).cue", self.kept(review))
        self.assertIn("073 Batman (USA).bin", self.kept(review))

    def test_a_name_taken_by_a_kept_file_is_not_taken_twice(self):
        self.write("073 Batman (USA).sfc", b"one")
        self.write("Batman (USA).sfc", b"two")
        review = self.review()
        result = review.results[0]
        review.promote(result, result.marked[0])  # k: both stay
        self.assertFalse(review.has_work())
        self.assertEqual(self.kept(review), ["073 Batman (USA).sfc", "Batman (USA).sfc"])

    def test_a_number_of_the_title_stays(self):
        self.write("1080 Snowboarding (Japan, USA) (En,Ja).n64", b"rom")
        self.write("720 Degrees (USA).nes", b"rom")
        review = self.review()
        self.assertEqual(sorted(result.title for result in review.results), ["1080 Snowboarding", "720 Degrees"])
        self.assertEqual(rf.rename_plan(review.results), ([], []))

    def test_an_evident_list_number_is_removed_alone_too(self):
        for name in ("057 Robocop (USA).md", "058 - Contra (USA).nes", "283. Dynamite Bowl (J).nes", "0 Zero (USA).nes"):
            self.write(name, b"rom")
        review = self.review()
        self.assertEqual(sorted(result.title for result in review.results),
                         ["Contra", "Dynamite Bowl", "Robocop", "Zero"])
        self.assertEqual(self.kept(review), ["Contra (USA).nes", "Dynamite Bowl (J).nes", "Robocop (USA).md",
                                             "Zero (USA).nes"])

    def test_two_numbers_for_the_same_name_rename_only_one(self):
        self.write("073 Batman (USA).sfc", b"one")
        self.write("112 Batman (USA).sfc", b"two")
        review = self.review()
        self.assertEqual(len(rf.rename_plan(review.results)[1]), 1)
        self.assertEqual(self.kept(review), ["112 Batman (USA).sfc", "Batman (USA).sfc"])


class PriorityNoteTests(RedundanzTestCase):
    """A file that loses through the priority list names its own entry and the one that won."""

    def test_addams_family_usa_loses_to_europe(self):
        self.config = replace(self.config, region_priority=["Germany", "Europe", "USA", "none", "Japan", "Beta"])
        self.write_zip("Addams Family The (Europe) (En Fr De).zip", {"a.nes": b"e" * 3000})
        self.write_zip("Addams Family The (USA).zip", {"a.nes": b"u" * 3000})
        marked = self.single().marked[0]
        self.assertEqual(marked.notes, ["Priority: USA after Europe", "Game content deviates from the kept version"])

    def test_extra_info_names_its_keyword(self):
        self.write("Title (USA).bin", b"usa")
        self.write("Title (USA) (Beta).bin", b"beta!")
        self.assertEqual(self.single().marked[0].notes[0], "Priority: Beta after USA")

    def test_the_note_speaks_the_language(self):
        translations.set_language("de")
        self.write("Title (USA).bin", b"usa")
        self.write("Title (Europe).bin", b"eur!")
        self.assertEqual(self.single().marked[0].notes[0], "Priorität: Europe nach USA")

    def test_same_priority_gets_no_priority_note(self):
        self.write("Title (USA) (v1.1).bin", b"new")
        self.write("Title (USA) (v1.0).bin", b"old")
        self.assertEqual(self.single().marked[0].notes[0], "Older version")


class PlainContentNoteTests(RedundanzTestCase):
    """A marked plain file says whether its content is kept elsewhere (information, no problem)."""

    def test_athena_numbered_file_names_the_identical_kept_zip(self):
        self.config = replace(self.config, prefer_zip=True)
        rom = b"athena" * 1000
        self.write_zip("Athena (USA).zip", {"Athena (USA).nes": rom})
        self.write("Athena (USA).nes", rom)
        self.write("168 Athena.nes", rom)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Athena (USA).zip"])
        notes = {entry.path.name: list(entry.notes) for entry in result.marked}
        self.assertIn("Content identical to Athena (USA).zip", notes["168 Athena.nes"])
        self.assertIn("Content identical to Athena (USA).zip", notes["Athena (USA).nes"])

    def test_a_different_region_says_its_content_differs_without_a_problem(self):
        self.write("Title (USA).bin", b"usa!")
        self.write("Title (Europe).bin", b"eur!")
        result = self.single()
        self.assertEqual(list(result.marked[0].notes), ["Priority: Europe after USA", "Game content deviates from the kept version"])
        self.assertEqual(result.problems, [])

    def test_the_same_content_under_another_region_is_named(self):
        self.write("Title (USA).bin", b"same")
        self.write("Title (World).bin", b"same")
        result = self.single()
        self.assertEqual(list(result.marked[0].notes), ["Priority: none after USA", "Content identical to Title (USA).bin"])

    def test_no_checksum_without_a_kept_file_of_the_same_size(self):
        self.write("Title (USA).bin", b"usa")
        self.write("Title (Europe).bin", b"europe")
        with mock.patch.object(rf.Entry, "sha256", side_effect=AssertionError("checksum computed")):
            result = self.single()
        self.assertEqual(list(result.marked[0].notes), ["Priority: Europe after USA", "Game content deviates from the kept version"])


class DeleteKeywordNoteTests(RedundanzTestCase):
    def test_a_game_only_of_keyword_files_gets_no_content_warning(self):
        self.write_zip("Bubble Bobble by John's Program (Bubble Bobble Hack).zip", {"a.nes": b"hack"})
        result = self.single()
        self.assertEqual(result.keep, [])
        self.assertEqual(list(result.marked[0].notes),
                         ["Discarded according to delete keyword (Hack) - as requested"])
        self.assertEqual(result.problems, [])  # goes as a whole, as the delete keyword asks

    def test_a_keyword_zip_next_to_kept_files_gets_no_warning_either(self):
        self.write("Title (USA).bin", b"usa")
        self.write_zip("Title (USA) (Hack).zip", {"a.bin": b"hack"})
        result = self.single()
        self.assertEqual(list(result.marked[0].notes),
                         ["Discarded according to delete keyword (Hack) - as requested"])
        self.assertEqual(result.problems, [])


class DeleteKeywordAnywhereTests(RedundanzTestCase):
    """A delete keyword counts as a whole word anywhere inside a bracket."""

    def test_keyword_inside_the_bracket_marks_the_file(self):
        self.write("Title (USA).nes", b"u")
        for name in ("Title (Micks Hack).nes", "Title (USA) [Super Hack 2].nes", "Title (Hack by Mick).nes",
                     "Title (Mick's HACK).nes"):
            self.write(name, name.encode())
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).nes"])
        self.assertEqual(len(result.marked), 4)
        for entry in result.marked:
            self.assertIn("Discarded according to delete keyword (Hack) - as requested", entry.notes)

    def test_only_the_whole_word_counts(self):
        self.write("Title (USA).nes", b"u")
        self.write("Title (Hackers Edition).nes", b"h")
        self.write("Title (Shack).nes", b"s")
        result = self.single()
        notes = [note for entry in result.keep + result.marked for note in entry.notes]
        self.assertFalse(any(note.startswith("Discarded according to delete keyword") for note in notes))

    def test_outside_brackets_nothing_counts(self):
        self.write("Hack Attack (USA).nes", b"h")
        self.assertEqual(self.single().marked, [])


class ShortRegionTests(RedundanzTestCase):
    """(U), (E) and (J): the short forms of GoodTools names."""

    def test_short_forms_count_as_their_regions(self):
        self.write("Title (J).nes", b"j")
        self.write("Title (U).nes", b"u")
        self.write("Title (E).nes", b"e")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (U).nes"])
        self.assertEqual(self.names(result.marked), ["Title (E).nes", "Title (J).nes"])

    def test_short_forms_with_the_shipped_priority(self):
        self.config = rf.Config.load(None)  # USA, Europe, none, Japan, Beta
        self.write("Title (J).nes", b"j")
        self.write("Title.nes", b"n")
        self.assertEqual(self.names(self.single().keep), ["Title.nes"])

    def test_only_the_whole_bracket_counts(self):
        self.write("Title (Jumbo).nes", b"j")
        self.write("Title (E).nes", b"e")
        self.assertEqual(self.names(self.single().keep), ["Title (E).nes"])

    def test_shipped_file_has_the_short_forms(self):
        shipped = json.loads(rf.DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
        for region, aliases in rf.DEFAULT_CONFIG["region_aliases"].items():
            self.assertEqual(shipped["region_aliases"][region], aliases, region)


class MultiRegionKeywordTests(RedundanzTestCase):
    """A delete keyword does not remove a release that is also one of the listed regions."""

    def setUp(self):
        super().setUp()
        self.config = rf.replace(self.config, delete_tags=["Japan", "Hack"])

    def test_japan_and_usa_stays_japan_alone_goes(self):
        self.write("1080 Snowboarding (Japan, USA) (En,Ja).n64", b"a" * 4096)
        self.write("Other (Japan).n64", b"b" * 4096)
        results = self.scan()
        by_title = {result.title: result for result in results}
        snowboarding = next(result for title, result in by_title.items() if "Snowboarding" in title)
        self.assertEqual(self.names(snowboarding.keep), ["1080 Snowboarding (Japan, USA) (En,Ja).n64"])
        self.assertEqual(self.names(by_title["Other"].marked), ["Other (Japan).n64"])

    def test_the_other_region_must_be_in_the_list(self):
        self.write("Title (Japan, Korea).n64", b"a" * 4096)  # Korea is not in the priority list
        self.assertEqual(self.names(self.single().marked), ["Title (Japan, Korea).n64"])

    def test_an_alias_counts_and_the_order_does_not_matter(self):
        self.write("Title (U, Japan).n64", b"a" * 4096)
        self.assertEqual(self.names(self.single().keep), ["Title (U, Japan).n64"])

    def test_a_keyword_inside_a_longer_entry_still_applies(self):
        self.write("Title (USA, Japan Hack).n64", b"a" * 4096)
        self.assertEqual(self.names(self.single().marked), ["Title (USA, Japan Hack).n64"])

    def test_the_japan_and_usa_release_counts_as_usa(self):
        self.write("Title (Japan, USA).n64", b"a" * 4096)
        self.write("Title (Europe).n64", b"b" * 4096)
        result = self.single()  # USA > Europe > Japan > none in the test configuration
        self.assertEqual(self.names(result.keep), ["Title (Japan, USA).n64"])


class CurlyBracketTests(RedundanzTestCase):
    """{} counts like () and []: for the game name, the priority and the delete keywords."""

    def test_curly_brackets_are_brackets(self):
        self.assertEqual(rf.parse_filename("Title {Hack by Mick} (USA).sfc"), ("Title", ["Hack by Mick", "USA"]))
        self.write("Title (USA).sfc", b"u" * 4096)
        self.write("Title {Hack by Mick} (USA).sfc", b"h" * 4096)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).sfc"])
        self.assertEqual(result.marked[0].notes[0].kind, "extra_info")


class SaveFileTests(RedundanzTestCase):
    """An emulator loads a save only with exactly the ROM's name: other saves are marked."""

    def orphan_names(self, result):
        return [entry.path.name for entry in result.marked
                if any(getattr(note, "kind", "") == "save_orphan" for note in entry.notes)]

    def test_the_mario_kart_case(self):
        self.write("Mario Kart 64 (USA).n64", b"r" * 64 * 1024)
        self.write("Mario Kart 64 (USA).srm", b"s" * 2 * 1024)
        self.write("Mario Kart 64 (U) [!].mpk", b"m" * 1024)
        self.write("Mario Kart 64 (U) [!].eep", b"e" * 64)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Mario Kart 64 (USA).n64", "Mario Kart 64 (USA).srm"])
        self.assertEqual(sorted(self.orphan_names(result)), ["Mario Kart 64 (U) [!].eep", "Mario Kart 64 (U) [!].mpk"])
        note = next(note for entry in result.marked for note in entry.notes if note.kind == "save_orphan")
        self.assertEqual(note.values["name"], "Mario Kart 64 (U) [!]")
        self.assertFalse(result.problems)  # clear: no file to ask about

    def test_a_save_of_another_region_is_marked(self):
        self.write("Title (USA).sfc", b"u" * 4096)
        self.write("Title (Japan).sav", b"s" * 100)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).sfc"])
        self.assertEqual(self.orphan_names(result), ["Title (Japan).sav"])

    def test_the_save_of_a_marked_rom_is_marked_too(self):
        self.write("Title (USA).sfc", b"u" * 4096)
        self.write("Title (Japan).sfc", b"j" * 4096)
        self.write("Title (Japan).srm", b"s" * 100)
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).sfc"])
        self.assertIn("Title (Japan).srm", self.orphan_names(result))

    def test_states_and_case_follow_the_rom_name(self):
        self.write("Title (USA).sfc", b"u" * 4096)
        for name in ("title (usa).srm", "Title (USA).state", "Title (USA).state1", "Title (USA).state.auto",
                     "Title (USA).st0"):
            self.write(name, b"s" * 100)
        result = self.single()
        self.assertEqual(len(result.keep), 6)
        self.assertEqual(result.marked, [])

    def test_a_delete_keyword_still_applies_to_a_save(self):
        self.config = rf.replace(self.config, delete_tags=["Hack"])
        self.write("Title (USA).sfc", b"u" * 4096)
        self.write("Title (USA) (Hack).srm", b"s" * 100)
        result = self.single()
        self.assertEqual(self.names(result.marked), ["Title (USA) (Hack).srm"])
        self.assertEqual(result.marked[0].notes[0].kind, "extra_info")

    def test_save_file_names(self):
        self.assertEqual(rf.save_file_stem(Path("A (USA).SRM")), "A (USA)")
        self.assertEqual(rf.save_file_stem(Path("A (USA).state.auto")), "A (USA)")
        self.assertEqual(rf.save_file_stem(Path("A (USA).ss9")), "A (USA)")
        self.assertIsNone(rf.save_file_stem(Path("A (USA).sfc")))
        self.assertIsNone(rf.save_file_stem(Path("A (USA).cht")))


class SameTypeSmallFileTests(RedundanzTestCase):
    """A small file of the same type as the largest file is a ROM, not a status or save file."""

    def test_small_files_of_the_same_type_are_decided_by_the_rules(self):
        self.config = rf.Config.load(None)  # the shipped priority: none before Japan
        self.write("Dynamite Bowl (J) [o2].nes", b"o" * 577 * 1024)
        self.write("283 Dynamite Bowl.nes", b"a" * 65 * 1024)
        self.write("Dynamite Bowl (J) [o1].nes", b"b" * 65 * 1024)
        self.write("Dynamite Bowl (J) [p1][!].nes", b"c" * 65 * 1024)
        self.write("Dynamite Bowl (J).nes", b"d" * 65 * 1024)
        result = self.single()
        self.assertEqual(result.title, "Dynamite Bowl")
        self.assertEqual(self.names(result.keep), ["283 Dynamite Bowl.nes"])
        self.assertEqual(len(result.marked), 4)
        self.assertIn("Dynamite Bowl (J) [o2].nes", self.names(result.marked))
        notes = [note for entry in result.keep + result.marked for note in entry.notes]
        self.assertFalse(any(getattr(note, "kind", "") == "save_suspected" for note in notes))

    def test_with_japan_before_none_the_plain_j_file_wins(self):
        self.write("Dynamite Bowl (J) [o2].nes", b"o" * 577 * 1024)
        self.write("283 Dynamite Bowl.nes", b"a" * 65 * 1024)
        self.write("Dynamite Bowl (J).nes", b"d" * 65 * 1024)
        result = self.single()  # USA > Europe > Japan > none: (J) is Japan now
        self.assertEqual(self.names(result.keep), ["Dynamite Bowl (J).nes"])

    def test_a_small_file_of_another_type_is_still_suspected(self):
        self.write_zip("1941.zip", {"1941.bin": b"r" * 64 * 1024})
        self.write("1941.cht", b"s" * 1024)
        result = self.single()
        self.assertEqual(sorted(self.names(result.keep)), ["1941.cht", "1941.zip"])
        state = next(entry for entry in result.keep if entry.path.name == "1941.cht")
        self.assertTrue(any(getattr(note, "kind", "") == "save_suspected" for note in state.notes))


class GameTitleTests(RedundanzTestCase):
    def test_the_title_uses_the_spelling_of_the_first_kept_file(self):
        self.write("Street Fighter 2 (Japan).sfc", b"j")
        self.write("Street Fighter II (USA).sfc", b"u")
        review = rf.Review(self.scan(), self.config)
        result = review.results[0]
        self.assertEqual(result.title, "Street Fighter II")
        review.promote(result, result.marked[0])
        review.demote(result, next(e for e in result.keep if "USA" in e.path.name))
        self.assertEqual(result.title, "Street Fighter 2")  # k and x: the new first kept file
        review.demote(result, result.keep[0])
        self.assertEqual(result.title, "Street Fighter II")  # nothing kept: the first marked file (USA)

    def test_the_title_leaves_out_the_number_in_front(self):
        self.write("073 Batman (USA).sfc", b"rom")
        self.write("Batman (Japan).sfc", b"jap")
        self.assertEqual(self.single().title, "Batman")

    def test_names_that_are_numbers_keep_their_title(self):
        self.write("1942 (Japan).bin")
        self.assertEqual(self.single().title, "1942")


class CollectionDatabaseBase(unittest.TestCase):
    """The database of a roms folder (workbench_db): created on opening, keeps the facts of a scan."""

    def setUp(self):
        translations.set_language("en")
        self.addCleanup(translations.set_language, "en")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.roms = Path(temp.name) / "roms"
        (self.roms / "nes").mkdir(parents=True)
        (self.roms / "snes").mkdir()
        self.repository = make_repository(self, self.roms)
        self.config = rules_config()

    def open(self):
        import workbench_db

        collection = workbench_db.Collection(self.roms)
        self.addCleanup(collection.close)
        return collection

    def write(self, platform, name, content=b"data"):
        (self.roms / platform / name).write_bytes(content)

    def write_zip(self, platform, name, members):
        with zipfile.ZipFile(self.roms / platform / name, "w") as archive:
            for member, content in members.items():
                archive.writestr(member, content)

    @staticmethod
    def summary(results):
        return [(result.title, [e.path.name for e in result.keep], [e.path.name for e in result.marked],
                 [[str(note) for note in e.notes] for e in result.keep + result.marked], list(result.problems))
                for result in results]


class CollectionDatabaseTests(CollectionDatabaseBase):

    def test_opening_creates_the_database_in_the_game_repository(self):
        import workbench_db

        collection = self.open()
        folder = self.repository.database
        self.assertTrue((folder / "rom_cleanup_workbench.sqlite").is_file())
        self.assertEqual(collection.path, folder / "rom_cleanup_workbench.sqlite")
        self.assertFalse((self.roms / ".rom_cleanup_workbench").exists())  # nothing in the collection
        self.assertEqual(workbench_db.SCHEMA_VERSION, 18)

    def test_platforms_are_the_visible_subfolders(self):
        (self.roms / ".git").mkdir()
        (self.roms / "gamelists").mkdir()
        (self.roms / "readme.txt").write_text("x")
        collection = self.open()
        self.assertEqual([folder.name for folder in collection.platform_folders()], ["nes", "snes"])

    def test_facts_survive_closing_and_decide_as_a_fresh_scan(self):
        self.write("nes", "Title (USA).nes", b"rom")
        self.write("nes", "Title (Europe).nes", b"eur")
        self.write_zip("nes", "Title (USA).zip", {"Title (USA).nes": b"rom"})
        self.write_zip("nes", "Other (Japan).zip", {"a.nes": b"jap", "b.txt": b"readme"})
        (self.roms / "nes" / "Broken (USA).zip").write_bytes(b"no zip")
        directory = self.roms / "nes"
        fresh = rf.scan_directory(directory, self.config)
        facts = rf.scan_facts(directory)
        self.open().save_facts("nes", facts)
        loaded = self.open().load_facts("nes")
        self.assertEqual([item.name for item in loaded], [item.name for item in facts])
        broken = next(item for item in loaded if item.name == "Broken (USA).zip")
        self.assertEqual(broken.zip_error_kind, "zip_defective")
        other = next(item for item in loaded if item.name == "Other (Japan).zip")
        self.assertEqual([member.name for member in other.members], ["a.nes", "b.txt"])
        with mock.patch.object(rf, "_read_zip", side_effect=AssertionError("ZIP read again")):
            again = rf.decide(directory, loaded, self.config)
        self.assertEqual(self.summary(again), self.summary(fresh))

    def test_a_platform_never_scanned_has_no_facts(self):
        collection = self.open()
        self.assertIsNone(collection.load_facts("snes"))
        self.assertIsNone(collection.platform("snes").last_scan)

    def test_scanning_again_replaces_the_facts(self):
        self.write("nes", "A (USA).nes")
        collection = self.open()
        collection.save_facts("nes", rf.scan_facts(self.roms / "nes"))
        (self.roms / "nes" / "A (USA).nes").unlink()
        self.write("nes", "B (USA).nes")
        collection.save_facts("nes", rf.scan_facts(self.roms / "nes"))
        self.assertEqual([item.name for item in collection.load_facts("nes")], ["B (USA).nes"])
        self.assertEqual(collection.platform("nes").files, 1)

    def test_checksums_computed_while_deciding_are_kept(self):
        self.write("nes", "Title (USA).nes", b"same")
        self.write("nes", "Title (World).nes", b"same")
        collection = self.open()
        collection.save_facts("nes", rf.scan_facts(self.roms / "nes"))
        results = rf.decide(self.roms / "nes", collection.load_facts("nes"), self.config)
        collection.update_checksums("nes", rf.known_checksums(results))
        loaded = {item.name: item.sha256 for item in collection.load_facts("nes")}
        self.assertTrue(loaded["Title (USA).nes"] and loaded["Title (World).nes"])

    def test_deleted_and_renamed_files_are_updated(self):
        for name in ("073 Batman (USA).nes", "Batman (Europe).nes"):
            self.write("nes", name)
        collection = self.open()
        collection.save_facts("nes", rf.scan_facts(self.roms / "nes"))
        collection.remove_files("nes", ["Batman (Europe).nes"])
        collection.rename_file("nes", "073 Batman (USA).nes", "Batman (USA).nes")
        self.assertEqual([item.name for item in collection.load_facts("nes")], ["Batman (USA).nes"])
        self.assertEqual(collection.platform("nes").files, 1)

    def test_summary_and_own_config(self):
        collection = self.open()
        collection.save_summary("nes", games=10, marked=3, removed=1, key="k1")
        row = collection.platform("nes")
        self.assertEqual((row.games, row.marked, row.removed, row.summary_key), (10, 3, 1, "k1"))
        self.assertFalse(row.has_own_config)
        collection.set_own_config("nes", {"region_priority": ["Japan", "none"]})
        self.assertEqual(collection.own_config("nes"), {"region_priority": ["Japan", "none"]})
        self.assertTrue(collection.platform("nes").has_own_config)
        self.assertIsNone(collection.platform("nes").summary_key)  # the numbers must be computed again
        collection.set_own_config("nes", None)
        self.assertIsNone(collection.own_config("nes"))

    def test_a_newer_database_is_refused(self):
        import sqlite3

        import workbench_db

        self.open().close()
        db = sqlite3.connect(self.repository.database / "rom_cleanup_workbench.sqlite")
        with db:
            db.execute("UPDATE schema_info SET version = 99")
        db.close()
        with self.assertRaises(ValueError):
            workbench_db.Collection(self.roms)


class PlatformFromDatabaseBase(CollectionDatabaseBase):
    """Step 2: a platform of a collection is decided from its database; F5 scans again."""

    def open_platform(self, platform="nes", config=None, rescan=False):
        import workbench_db

        return workbench_db.open_platform(self.roms, self.roms / platform, config or self.config, rescan=rescan)


class PlatformFromDatabaseTests(PlatformFromDatabaseBase):

    def test_without_a_game_repository_a_folder_stays_on_its_own(self):
        import workbench_db

        drop_repository(self.repository)
        self.assertIsNone(workbench_db.collection_root(self.roms / "nes"))
        make_repository(self, self.roms)
        self.assertEqual(workbench_db.collection_root(self.roms / "nes"), self.roms)

    def test_the_first_opening_scans_the_second_reads_the_database(self):
        self.write("nes", "Title (USA).nes", b"usa")
        self.write_zip("nes", "Title (Europe).zip", {"a.nes": b"eur"})
        first = self.open_platform()
        with mock.patch.object(rf, "read_facts", side_effect=AssertionError("folder read again")):
            second = self.open_platform()
        self.assertEqual(self.summary(second), self.summary(first))
        row = self.open().platform("nes")
        self.assertEqual((row.files, row.games, row.marked, row.removed), (2, 1, 1, 0))
        self.assertTrue(row.last_scan)

    def test_new_settings_decide_again_without_a_scan(self):
        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")
        self.open_platform()
        japan_first = replace(self.config, region_priority=["Japan", "USA", "none"])
        with mock.patch.object(rf, "read_facts", side_effect=AssertionError("folder read again")):
            results = self.open_platform(config=japan_first)
        self.assertEqual([e.path.name for e in results[0].keep], ["Title (Japan).nes"])

    def test_rescan_reads_the_folder_again(self):
        self.write("nes", "Title (USA).nes", b"usa")
        self.open_platform()
        self.write("nes", "Title (Japan).nes", b"jap")
        self.assertEqual(len(self.open_platform()[0].marked), 0)  # still the old facts
        self.assertEqual(len(self.open_platform(rescan=True)[0].marked), 1)
        self.assertEqual(self.open().platform("nes").files, 2)

    def test_main_uses_the_database_of_a_collection(self):
        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")
        self.open().close()
        config = self.roms.parent / "config.json"
        config.write_text("{}", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rf.main([str(self.roms / "nes"), "--report-only", "--config", str(config)])
        self.assertEqual(self.open().platform("nes").files, 2)


class SameNameInTheGamelistTests(PlatformFromDatabaseBase):
    """Merkliste 24: files that the gamelist.xml gives the same name and whose ROMs are of the same size
    are one game, even if their file names differ (a European and an American title)."""

    def write_gamelist(self, platform, names):
        games = "".join(f"<game><path>./{path}</path><name>{name}</name></game>" for path, name in names.items())
        (self.roms / platform / "gamelist.xml").write_text(f"<gameList>{games}</gameList>", encoding="utf-8")

    def test_same_name_and_size_is_one_game_the_region_decides(self):
        self.write_zip("nes", "Adventure Island Classic (Europe).zip", {"a.nes": b"e" * 4096})
        self.write_zip("nes", "Hudson's Adventure Island (USA).zip", {"a.nes": b"u" * 4096})
        self.write_gamelist("nes", {"Adventure Island Classic (Europe).zip": "Adventure Island Classic",
                                    "Hudson's Adventure Island (USA).zip": "Adventure Island Classic"})
        results = self.open_platform()
        self.assertEqual(len(results), 1)
        self.assertEqual([e.path.name for e in results[0].keep], ["Hudson's Adventure Island (USA).zip"])
        self.assertEqual([e.path.name for e in results[0].marked], ["Adventure Island Classic (Europe).zip"])

    def test_same_name_but_another_size_stays_apart(self):
        self.write_zip("nes", "Super Mario All-Stars (USA).zip", {"a.nes": b"m" * 8192})
        self.write_zip("nes", "Super Smash T.V. (USA).zip", {"a.nes": b"s" * 4096})
        self.write_gamelist("nes", {"Super Mario All-Stars (USA).zip": "Super Mario All-Stars",
                                    "Super Smash T.V. (USA).zip": "Super Mario All-Stars"})
        results = self.open_platform()
        self.assertEqual(len(results), 2)
        self.assertFalse(any(result.marked for result in results))

    def test_same_name_and_size_but_another_number_stays_apart(self):
        self.write("nes", "084 Angry Birds.nes", b"a" * 4096)
        self.write("nes", "085 Angry Bird 2.nes", b"b" * 4096)
        self.write("nes", "029 Rockman 1.nes", b"r" * 8192)
        self.write("nes", "Mega Man (USA).nes", b"m" * 8192)
        self.write_gamelist("nes", {"084 Angry Birds.nes": "Angry Birds 2", "085 Angry Bird 2.nes": "Angry Birds 2",
                                    "029 Rockman 1.nes": "Mega Man", "Mega Man (USA).nes": "Mega Man"})
        titles = sorted(len(result.keep) + len(result.marked) for result in self.open_platform())
        self.assertEqual(titles, [1, 1, 2])  # the two Angry Birds apart, Rockman 1 and Mega Man one game

    def test_same_name_and_size_without_any_region_stays_apart(self):
        self.write_zip("nes", "Destiny of an Emperor - Rise of Lu Bu V2.zip", {"a.nes": b"l" * 4096})
        self.write_zip("nes", "Destiny of an Emperor - Yuan Shaos Revenge.zip", {"a.nes": b"y" * 4096})
        self.write_gamelist("nes", {"Destiny of an Emperor - Rise of Lu Bu V2.zip": "Destiny of an Emperor",
                                    "Destiny of an Emperor - Yuan Shaos Revenge.zip": "Destiny of an Emperor"})
        results = self.open_platform()
        self.assertEqual(len(results), 2)
        self.assertFalse(any(result.marked for result in results))

    def test_files_skraper_marks_as_no_game_stay_apart(self):
        self.write("nes", "NES Audio Tester (PD).nes", b"a" * 4096)
        self.write("nes", "PICUnreal (PD).nes", b"p" * 4096)
        self.write_gamelist("nes", {"NES Audio Tester (PD).nes": "ZZZ(notgame):#NONGAME",
                                    "PICUnreal (PD).nes": "ZZZ(notgame):#NONGAME"})
        self.assertEqual(len(self.open_platform()), 2)

    def test_files_a_scraper_marks_as_no_game_go_except_a_bios(self):
        self.write("nes", "Raster Demo (PD).nes", b"r" * 4096)
        self.write("nes", "Famicom Disk System BIOS (J).nes", b"b" * 8192)
        self.write("nes", "Contra (USA).nes", b"c" * 2048)
        self.write_gamelist("nes", {"Raster Demo (PD).nes": "ZZZ(notgame):#NONGAME",
                                    "Famicom Disk System BIOS (J).nes": "ZZZ(notgame):#NONGAME",
                                    "Contra (USA).nes": "Contra"})
        results = {result.title: result for result in self.open_platform()}
        demo = results["Raster Demo"]
        self.assertEqual(demo.keep, [])
        self.assertEqual([note.kind for note in demo.marked[0].notes], ["not_a_game"])
        self.assertEqual(demo.problems, [])
        self.assertEqual(len(results["Famicom Disk System BIOS"].keep), 1)
        self.assertEqual(len(results["Contra"].keep), 1)

    def test_k_keeps_a_file_a_scraper_marks_as_no_game(self):
        import workbench_db

        self.write("nes", "SD Gundam (J).nes", b"g" * 4096)
        self.write_gamelist("nes", {"SD Gundam (J).nes": "ZZZ(notgame):#NONGAME"})
        entry = self.open_platform()[0].marked[0]
        stat = entry.path.stat()
        self.open().save_move("nes", entry.path.name, stat.st_size, stat.st_mtime_ns, "keep")
        self.assertEqual([e.path.name for e in self.open_platform()[0].keep], ["SD Gundam (J).nes"])

    def test_arcade_sets_of_the_same_name_stay_apart(self):
        (self.roms / "mame").mkdir()
        self.write_zip("mame", "sf2.zip", {"a.bin": b"w" * 4096})
        self.write_zip("mame", "sf2j.zip", {"a.bin": b"j" * 4096})
        self.write_gamelist("mame", {"sf2.zip": "Street Fighter II", "sf2j.zip": "Street Fighter II"})
        results = self.open_platform("mame")
        self.assertEqual(len(results), 2)

    def test_a_new_name_counts_the_overview_anew(self):
        import workbench_db

        self.write_zip("nes", "Adventure Island Classic (Europe).zip", {"a.nes": b"e" * 4096})
        self.write_zip("nes", "Hudson's Adventure Island (USA).zip", {"a.nes": b"u" * 4096})
        self.write_gamelist("nes", {"Adventure Island Classic (Europe).zip": "Adventure Island Classic"})
        self.open_platform()
        collection = self.open()
        before = workbench_db.summary_key(collection, "nes", self.config)
        self.write_gamelist("nes", {"Adventure Island Classic (Europe).zip": "Adventure Island Classic",
                                    "Hudson's Adventure Island (USA).zip": "Adventure Island Classic"})
        self.assertEqual(len(self.open_platform(rescan=True)), 1)
        self.assertNotEqual(workbench_db.summary_key(self.open(), "nes", self.config), before)


class DistinctGoldenNamesTests(unittest.TestCase):
    """Merkliste 26: games of a golden folder that share a name are named after their files."""

    def names(self, entries):
        from workbench_golden import _distinct_names

        return [entry["name"] for entry in _distinct_names(entries)]

    def test_games_of_the_same_name_take_their_file_names(self):
        entries = [{"rom": "./Destiny of an Emperor (USA).zip", "name": "Destiny of an Emperor"},
                   {"rom": "./Destiny of an Emperor - Rise of Lu Bu V2.zip", "name": "Destiny of an Emperor"},
                   {"rom": "./San Guo Zhi (Ch).nes", "name": "Destiny of an Emperor"},
                   {"rom": "./Angry Bird 3.nes", "name": "Angry Birds 2"},
                   {"rom": "./Angry Birds 2.nes", "name": "Angry Birds 2"}]
        self.assertEqual(self.names(entries), ["Destiny of an Emperor", "Destiny of an Emperor - Rise of Lu Bu V2",
                                               "San Guo Zhi", "Angry Bird 3", "Angry Birds 2"])

    def test_a_single_name_a_hand_edit_and_discs_stay(self):
        entries = [{"rom": "./Hudson's Adventure Island (USA).zip", "name": "Adventure Island Classic"},
                   {"rom": "./Twin A.zip", "name": "Twin", "edited": {"name"}},
                   {"rom": "./Twin B.zip", "name": "Twin", "edited": {"name"}},
                   {"rom": "./000592.chd", "name": "Twisted Metal 2"},
                   {"rom": "./000593.chd", "name": "Twisted Metal 2"}]
        self.assertEqual(self.names(entries), ["Adventure Island Classic", "Twin", "Twin",
                                               "Twisted Metal 2", "Twisted Metal 2"])

    def test_a_letter_in_front_of_the_file_name_goes(self):
        """Merkliste 27: a donor sorted by letter named AETHER FIGHTER.NES "A AETHER FIGHTER"."""
        entries = [{"rom": "./AETHER FIGHTER.NES", "name": "A AETHER FIGHTER"},
                   {"rom": "./BOX WORLD.NES", "name": "B BOX WORLD"},
                   {"rom": "./A Boy and His Blob (USA).nes", "name": "A Boy and His Blob"},
                   {"rom": "./ARCHER.NES", "name": "A ARCHER", "edited": {"name"}},
                   {"rom": "./Contra (USA).nes", "name": "C Something"}]
        self.assertEqual(self.names(entries), ["AETHER FIGHTER", "BOX WORLD", "A Boy and His Blob", "A ARCHER",
                                               "C Something"])


class EnrichFromItselfTextTests(unittest.TestCase):
    """Merkliste 22: the dry run of the collection enriching itself has texts of its own."""

    def test_the_collection_itself_and_another_one(self):
        from workbench_enrich import EnrichPlan, PlatformPlan

        root = Path("roms")
        from types import SimpleNamespace

        match = SimpleNamespace(values={"description": "x"}, genreid=None, media=[], replaces=["x"], step=1)
        mame = PlatformPlan(root / "mame", root / "fbneo", matches=[match], unmatched=0)
        text = EnrichPlan(root, root, [mame]).message()
        self.assertTrue(text.startswith("Enrich the collection from itself?"))
        self.assertIn("a longer description replaces a shorter one", text)
        self.assertIn("Only the database changes", text)
        self.assertNotIn("Both collections", text)
        self.assertNotIn("without a match", text)
        self.assertIn("mame ← fbneo: 1 game(s)", text)
        other = EnrichPlan(root, Path("donor"), [])
        self.assertIn("nothing else is overwritten", other.message())
        self.assertNotIn("Only empty fields", other.message())


class PlatformStateAndQuickScanTests(CollectionDatabaseBase):
    """Step 3: changed since the last scan; the quick scan reads only changes, the full scan everything."""

    def scan(self, full=False):
        import workbench_db

        with workbench_db.Collection(self.roms) as collection:
            return workbench_db.scan_platform(collection, self.roms / "nes", full=full)

    def state(self):
        import workbench_db

        with workbench_db.Collection(self.roms) as collection:
            return collection.state(self.roms / "nes")

    def test_states(self):
        self.write("nes", "A (USA).nes", b"a")
        self.assertEqual(self.state(), "not_scanned")
        self.scan()
        self.assertEqual(self.state(), "current")
        self.write("nes", "B (USA).nes", b"b")
        self.assertEqual(self.state(), "changed")
        self.scan()
        self.assertEqual(self.state(), "current")
        (self.roms / "nes" / "A (USA).nes").unlink()
        self.assertEqual(self.state(), "changed")

    def test_a_changed_size_or_time_counts_as_changed(self):
        self.write("nes", "A (USA).nes", b"a")
        self.scan()
        path = self.roms / "nes" / "A (USA).nes"
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000_000))
        self.assertEqual(self.state(), "changed")

    def test_the_quick_scan_reads_only_new_and_changed_files(self):
        self.write_zip("nes", "A (USA).zip", {"a.nes": b"a"})
        self.write_zip("nes", "B (USA).zip", {"b.nes": b"b"})
        self.assertEqual(self.scan(), 2)
        self.write_zip("nes", "C (USA).zip", {"c.nes": b"c"})
        (self.roms / "nes" / "B (USA).zip").unlink()
        reads = []
        original = rf.read_facts
        with mock.patch("workbench_db.read_facts", side_effect=lambda path, stat=None, name=None:
                        reads.append(path.name) or original(path, stat, name)):
            self.assertEqual(self.scan(), 1)
        self.assertEqual(reads, ["C (USA).zip"])
        names = [item.name for item in self.open().load_facts("nes")]
        self.assertEqual(names, ["A (USA).zip", "C (USA).zip"])

    def test_the_full_scan_reads_everything(self):
        self.write("nes", "A (USA).nes", b"a")
        self.write("nes", "B (USA).nes", b"b")
        self.scan()
        self.assertEqual(self.scan(full=True), 2)

    def test_the_quick_scan_keeps_known_checksums(self):
        import workbench_db

        self.write("nes", "Title (USA).nes", b"same")
        self.write("nes", "Title (World).nes", b"same")
        workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        self.write("nes", "Other (USA).nes", b"o")
        self.scan()
        loaded = {item.name: item.sha256 for item in self.open().load_facts("nes")}
        self.assertTrue(loaded["Title (USA).nes"])


class OverviewWindowBase(CollectionDatabaseBase):
    """Step 4: the overview of a collection is the window's start page."""

    def analyze(self, directory, progress=None, rescan=False, full=False):
        import workbench_db

        root = workbench_db.collection_root(directory)
        if root is None:
            return rf.Review(rf.scan_directory(directory, self.config, progress), self.config)
        results = workbench_db.open_platform(root, directory, self.config, progress, rescan=rescan, full=full)
        return rf.Review(results, self.config, collection_root=root, directory=directory)

    def make_window(self, directory, settings=None):
        try:
            import tkinter

            import rom_cleanup_workbench_window
            window = rom_cleanup_workbench_window.ReviewWindow(
                self.analyze, directory, "all", settings or self.roms.parent / "settings.json",
                config_loader=lambda: self.config,
            )
        except (ImportError, RuntimeError) as error:
            self.skipTest(f"No window possible: {error}")

        def close():
            with contextlib.suppress(tkinter.TclError):
                window.root.destroy()
            for worker in list(window._workers):  # a picture or the versions of a game still being read
                worker.join(10)

        self.addCleanup(close)
        window.root.withdraw()
        return window

    def wait(self, window):
        deadline = time.monotonic() + 10
        while window._analysis is not None and time.monotonic() < deadline:
            window.root.update()
            time.sleep(0.01)
        for worker in list(window._workers):
            worker.join(10)
        window.root.update()

    def fill(self):
        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")
        self.write("snes", "Game (USA).sfc", b"g")

    def finish(self, window):
        """Waits until merge, enrich or F12 for all platforms are done in the background."""
        deadline = time.monotonic() + 10
        while window._busy is not None and time.monotonic() < deadline:
            window.root.update()
            time.sleep(0.01)
        self.assertIsNone(window._busy)
        window.root.update()


class OverviewWindowTests(OverviewWindowBase):

    def test_a_roms_folder_opens_its_overview(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        self.assertIsNotNone(panel)
        self.assertEqual(list(panel.rows), ["nes", "snes"])
        self.assertEqual(panel.tree.item("nes", "values")[-2], "not scanned")
        self.assertTrue((self.repository.database / "rom_cleanup_workbench.sqlite").is_file())
        self.assertFalse((self.roms / ".rom_cleanup_workbench").exists())

    def test_ctrl_and_the_mouse_wheel_change_the_font_size_in_the_overview(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        tree = window.overview_panel.tree
        before, width = window.font_size, tree.column("files", "width")
        tree.event_generate("<Control-MouseWheel>", delta=120, when="now")
        self.assertEqual(window.font_size, before + 1)
        self.assertGreater(tree.column("files", "width"), width)  # the columns fit the new size

    def test_escape_goes_from_a_platform_to_the_overview_and_then_closes(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.open()
        self.wait(window)
        self.assertIsNone(window.overview_panel)
        with mock.patch.object(window, "close") as close:
            window._on_escape()
            self.assertIsNotNone(window.overview_panel)
            close.assert_not_called()
            window._on_escape()
            close.assert_called_once()

    def test_back_from_a_platform_only_its_row_is_computed_again(self):
        import workbench_db

        self.fill()
        workbench_db.scan_all(self.roms)
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.open()  # nes
        self.wait(window)
        self.write("snes", "Other (USA).sfc", b"o")  # changed behind the overview's back
        self.write("nes", "Third (USA).nes", b"t")
        with mock.patch.object(workbench_db, "overview", side_effect=AssertionError("all again")):
            window._on_escape()  # Merkliste 61
        rows = window.overview_panel.rows
        self.assertEqual(rows["nes"].state, "changed")  # the platform it came from: computed again
        self.assertEqual(rows["snes"].state, "current")  # the others: as they were
        window.show_overview()  # anything else: the whole overview
        self.assertEqual(window.overview_panel.rows["snes"].state, "changed")

    def test_refresh_rows_computes_only_the_platform_and_its_folders(self):
        import workbench_db

        self.fill()
        (self.roms / "famicom").mkdir()
        self.write("famicom", "Famicom Game (Japan).nes", b"f")
        workbench_db.scan_all(self.roms)
        rows = workbench_db.overview(self.roms, self.config)
        self.write("snes", "Other (USA).sfc", b"o")
        self.write("famicom", "Second (Japan).nes", b"s")
        fresh = {row.folder: row for row in workbench_db.refresh_rows(self.roms, self.config, rows, self.roms / "nes")}
        self.assertEqual([row.folder for row in rows], list(fresh))  # the same rows in the same order
        self.assertEqual(fresh["famicom"].merged_into, "nes")
        self.assertEqual(fresh["famicom"].state, "changed")  # goes into nes: computed with it
        self.assertEqual(fresh["snes"].state, "current")

    def test_the_short_key_line_follows_the_view(self):
        def shown(window):
            return [label.cget("text") for label in window.short_keys.winfo_children()]

        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        self.assertEqual(shown(window), ["Enter", "Open", "r", "Scan", "a", "Scan all", "F1 / ?", "Help: more keys",
                                         "F12", "Update golden copy"])
        window.overview_panel.open()
        self.wait(window)
        self.assertEqual(shown(window), ["x", "Discard", "k", "Keep", "Enter", "Game info", "F12", "Update the golden copy",
                                         "F1 / ?", "Help: more keys"])
        self.assertEqual(window.info.get(), "nes")

    def test_f1_and_question_mark_show_all_keys_of_the_view(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        self.assertTrue(window.root.bind("<F1>") and window.root.bind("<question>"))
        window.toggle_keys()  # in the overview: its keys
        panel = window.keys_panel
        self.assertEqual(panel.context, "overview")
        self.assertIn(("d", "Deep Scan: one, all or only outdated"), panel.key_labels)
        self.assertEqual(len(panel.notes), 7)  # the overview's explanation lives here now, one point each
        self.assertEqual(panel.notes[1].split(":")[0], "State “changed”")
        self.assertFalse(window._overview_keys_work())  # nothing acts behind the keys
        window._on_escape()
        self.assertIsNone(window.keys_panel)
        self.assertTrue(window.overview_panel.frame.winfo_manager())
        window.overview_panel.open()
        self.wait(window)
        window.toggle_keys()  # in the list: its keys, F12 runs the cleanup
        self.assertIn(("F12", "Update the golden copy"), window.keys_panel.key_labels)
        self.assertIn(("q  Esc", "Back to the overview / close"), window.keys_panel.key_labels)
        self.assertTrue(window._list_locked())
        window.toggle_keys()
        self.assertIsNone(window.keys_panel)
        self.assertFalse(window._list_locked())

    def test_the_keys_of_the_help_line_work_in_the_overview(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        tree = window.overview_panel.tree
        # Tk sends keys only to a window with the focus, which a test cannot rely on: the list passes
        # its keys on to the window's bindings, and those call these methods.
        self.assertIn(str(window.root), tree.bindtags())
        keys = {"<KeyPress-d>": "_deep_scan_key", "<KeyPress-a>": "_scan_all_key", "<KeyPress-c>": "show_credits",
                "<KeyPress-q>": "_quit_key", "<Escape>": "_on_escape", "<KeyPress-r>": "reanalyze",
                "<KeyPress-s>": "toggle_settings", "<KeyPress-f>": "choose_directory"}

        def press(key):
            getattr(window, keys[key])()  # looked up now, so that the mocks below take effect
            window.root.update()

        with mock.patch.object(window.overview_panel, "show_scan_menu") as menu:
            press("<KeyPress-d>")
        menu.assert_called_once_with(full=True)
        with mock.patch.object(window, "scan_all") as scan_all:
            press("<KeyPress-a>")
        scan_all.assert_called_once()
        with mock.patch.object(window, "show_credits") as credits:
            press("<KeyPress-c>")
        credits.assert_called_once()
        with mock.patch.object(window, "close") as close:
            press("<KeyPress-q>")
            press("<Escape>")
        self.assertEqual(close.call_count, 2)
        with mock.patch.object(window, "scan_all") as scan_all, \
                mock.patch.object(window, "open_platform", side_effect=AssertionError("opened")):
            press("<KeyPress-r>")
        scan_all.assert_called_once_with(only="nes", full=False)  # scanned in the overview, not opened
        press("<KeyPress-s>")  # no settings without a configuration file (with one: the general ones, Merkliste 102)
        self.assertIsNone(window.settings_panel)
        press("<KeyPress-f>")
        self.assertIsNotNone(window.folder_panel)

    def test_q_goes_one_step_back_like_escape(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.open()
        self.wait(window)
        with mock.patch.object(window, "close") as close:
            window._quit_key()
            self.assertIsNotNone(window.overview_panel)
            close.assert_not_called()
            window._quit_key()
            close.assert_called_once()

    def empty_folders(self):
        (self.roms / "bios").mkdir()
        (self.roms / "docs").mkdir()
        (self.roms / "docs" / "info.txt").write_bytes(b"side")  # a side file is no game file

    def test_rows_know_whether_their_folder_holds_a_game_file(self):
        import workbench_db

        self.fill()
        self.empty_folders()
        rows = {row.folder: row.has_games for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(rows, {"bios": False, "docs": False, "nes": True, "snes": True})

    def test_h_hides_the_folders_without_a_game_file_and_is_remembered(self):
        self.fill()
        self.empty_folders()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        tree = window.overview_panel.tree
        self.assertEqual(window.overview_panel.shown()[:-2], ("nes", "snes", "bios", "docs"))  # Nintendo, Other
        tree.selection_set("snes")
        window._hide_empty_key()
        self.assertEqual(window.overview_panel.shown(), ("nes", "snes", "*line*", "*total*"))
        self.assertEqual(tree.selection(), ("snes",))
        self.assertEqual(window.status.get(), "2 platform(s), 0 file(s) scanned")
        self.assertIn("hide_empty_folders", (self.roms.parent / "settings.json").read_text(encoding="utf-8"))
        window.show_overview()  # remembered
        self.assertEqual(window.overview_panel.shown(), ("nes", "snes", "*line*", "*total*"))
        window._hide_empty_key()
        self.assertEqual(len(window.overview_panel.shown()), 6)

    def test_a_click_on_a_heading_sorts_and_a_second_turns_round(self):
        self.fill()
        self.write("snes", "More (USA).sfc", b"m")
        self.write("snes", "Again (USA).sfc", b"a")
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        panel.open(rescan=True)
        self.wait(window)
        window.show_overview()
        panel = window.overview_panel
        self.assertEqual(panel.shown(), ("nes", "snes", "*line*", "*total*"))
        self.assertTrue(panel.tree.heading("#0", "text").endswith(" ▲"))
        panel.sort_by("files")  # snes: never scanned, no numbers: last
        self.assertEqual(panel.shown()[:2], ("nes", "snes"))
        panel.sort_by("platform")
        panel.sort_by("platform")  # the other way round
        self.assertEqual(panel.shown(), ("snes", "nes", "*line*", "*total*"))
        self.assertTrue(panel.tree.heading("#0", "text").endswith(" ▼"))
        window.show_overview()  # remembered
        self.assertEqual(window.overview_panel.shown()[:2], ("snes", "nes"))

    def test_sort_rows_puts_rows_without_numbers_last(self):
        import workbench_db

        rows = [workbench_db.OverviewRow("a", "not_scanned"), workbench_db.OverviewRow("b", "current", 5),
                workbench_db.OverviewRow("c", "current", 9)]
        self.assertEqual([row.folder for row in workbench_db.sort_rows(rows, "files", False)], ["b", "c", "a"])
        self.assertEqual([row.folder for row in workbench_db.sort_rows(rows, "files", True)], ["c", "b", "a"])

    def test_a_changed_platform_is_yellow(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.open()
        self.wait(window)
        self.write("nes", "New (USA).nes", b"n")
        window.show_overview()
        tree = window.overview_panel.tree
        self.assertEqual(tree.item("nes", "values")[-2], "changed")
        self.assertEqual(tree.item("nes", "tags"), ("changed",))
        self.assertEqual(str(tree.tag_configure("changed", "foreground")), "#e3b341")

    def test_n_marks_a_folder_without_games(self):
        import workbench_db

        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.open(rescan=True)  # nes is scanned
        self.wait(window)
        window.show_overview()
        panel = window.overview_panel
        panel.tree.selection_set("nes")
        window._no_games_key()
        panel = window.overview_panel
        self.assertEqual(panel.tree.item("nes", "values")[-2], "no games")
        self.assertEqual(panel.tree.item("nes", "values")[0], "–")  # what the database knew is gone
        with workbench_db.Collection(self.roms) as collection:
            self.assertIsNone(collection.load_facts("nes"))
        with mock.patch.object(window, "open_platform") as open_platform:
            panel.open()
            panel.open(rescan=True)
        open_platform.assert_not_called()
        self.assertIn("no games", window.status.get())
        panel.toggle_hide_empty()  # hidden like an empty folder
        self.assertFalse(panel.tree.exists("nes"))
        panel.toggle_hide_empty()
        panel.tree.selection_set("nes")
        window._no_games_key()  # left out of the golden copy (Merkliste 64)
        self.assertEqual(window.overview_panel.tree.item("nes", "values")[-2], "left out")
        window.overview_panel.tree.selection_set("nes")
        window._no_games_key()  # and back
        self.assertEqual(window.overview_panel.tree.item("nes", "values")[-2], "not scanned")

    def test_scan_all_and_opening_skip_a_folder_without_games(self):
        import workbench_db

        self.fill()
        with workbench_db.Collection(self.roms) as collection:
            collection.set_no_games("nes", True)
        finished = workbench_db.scan_all(self.roms)
        self.assertEqual([name for name, _files, _read in finished], ["snes"])
        with self.assertRaises(ValueError):
            workbench_db.open_platform(self.roms, self.roms / "nes", self.config)

    def test_an_older_database_gets_the_new_column(self):
        import sqlite3

        import workbench_db

        folder = self.repository.database
        db = sqlite3.connect(folder / "rom_cleanup_workbench.sqlite")
        db.executescript(workbench_db._SCHEMA.replace(",\n    no_games INTEGER NOT NULL DEFAULT 0", ""))
        db.execute("INSERT INTO schema_info (version) VALUES (1)")
        db.execute("INSERT INTO platforms (folder, last_scan) VALUES ('nes', '2026-11-24T10:00:00')")
        db.commit()
        db.close()
        with workbench_db.Collection(self.roms) as collection:
            self.assertFalse(collection.is_no_games("nes"))
            self.assertEqual(collection.platform("nes").last_scan, "2026-11-24T10:00:00")
            collection.set_no_games("nes", True)
            self.assertTrue(collection.is_no_games("nes"))
            version = collection._db.execute("SELECT version FROM schema_info").fetchone()[0]
            tables = {name for (name,) in collection._db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertEqual(version, 18)  # and the tables of versions 3 and 4 are there as well
        self.assertTrue({"game_info", "media", "gamelist_files"} <= tables)

    def test_a_deleted_folder_is_dropped_from_the_database(self):
        import shutil

        import workbench_db

        self.fill()
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            collection.set_own_config("nes", {"delete_tags": ["Beta"]})
        shutil.rmtree(self.roms / "nes")
        rows = workbench_db.overview(self.roms, self.config)
        self.assertEqual([row.folder for row in rows], ["snes"])
        with workbench_db.Collection(self.roms) as collection:
            folders = [folder for (folder,) in collection._db.execute("SELECT folder FROM platforms")]
            files = collection._db.execute("SELECT COUNT(*) FROM files f JOIN platforms p ON p.id = f.platform_id "
                                           "WHERE p.folder = 'nes'").fetchone()[0]
            orphans = collection._db.execute("SELECT COUNT(*) FROM files WHERE platform_id NOT IN "
                                             "(SELECT id FROM platforms)").fetchone()[0]
        self.assertEqual(folders, ["snes"])
        self.assertEqual((files, orphans), (0, 0))
        (self.roms / "nes").mkdir()  # a new folder of the same name starts from scratch
        row = next(row for row in workbench_db.overview(self.roms, self.config) if row.folder == "nes")
        self.assertEqual((row.state, row.has_own_config), ("not_scanned", False))

    def test_a_folder_in_another_spelling_is_gone(self):
        import workbench_db

        self.fill()
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            collection.plan_merge("NES", "snes")  # NES was moved into nes on Linux; Windows finds nes for it
            collection.plan_merge("nes/Hacks", "snes")  # a subfolder that is not there
            self.assertEqual(sorted(collection.forget_missing()), ["NES", "nes/Hacks"])
            self.assertEqual(collection.members("snes"), ["snes"])
            self.assertIsNotNone(collection.platform("nes").last_scan)  # the real one stays

    def test_nothing_is_dropped_while_the_roms_folder_is_out_of_reach(self):
        import workbench_db

        self.fill()
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            with mock.patch.object(Path, "is_dir", return_value=False):
                self.assertEqual(collection.forget_missing(), [])
            self.assertEqual(len(collection._db.execute("SELECT folder FROM platforms").fetchall()), 2)

    def test_a_folder_on_its_own_is_not_opened(self):
        self.fill()
        drop_repository(self.repository)
        window = self.make_window(None)
        with mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window.open_folder(self.roms / "nes")
        self.assertIn("is no roms folder and no game repository", info.call_args.args[1])
        self.assertIsNone(window.review)
        self.assertIsNone(window.overview_panel)
        self.assertIsNone(window.collection_root)
        self.assertNotEqual(self.tui_state(), self.roms / "nes")
        self.assertFalse((self.roms / ".rom_cleanup_workbench").exists())

    def tui_state(self):
        from workbench_state import load_last_collection

        return load_last_collection(self.roms.parent / "settings.json")

    def test_closing_remembers_the_roms_folder_in_use(self):
        import workbench_db

        self.fill()
        workbench_db.scan_all(self.roms)
        window = self.make_window(None)
        window.open_folder(self.roms)
        self.wait(window)
        window.open_platform("nes")
        self.wait(window)
        (self.roms.parent / "settings.json").unlink(missing_ok=True)  # whatever was remembered before
        with mock.patch.object(window.root, "destroy"):
            window.close()
        self.assertEqual(self.tui_state(), self.roms.parent)  # the game repository, not the platform

    def test_a_platform_of_a_known_collection_opened_on_its_own_returns_to_its_overview(self):
        import workbench_db

        self.fill()
        workbench_db.scan_all(self.roms)  # the roms folder has its database
        window = self.make_window(None)
        window.open_folder(self.roms / "nes")
        self.wait(window)
        self.assertEqual(window.collection_root, self.roms)
        self.assertTrue(window.overview_button.winfo_manager())
        with mock.patch.object(window, "close") as close:
            window._on_escape()
        close.assert_not_called()
        self.assertIsNotNone(window.overview_panel)

    def test_side_files_do_not_hide_a_roms_folder(self):
        import workbench_db

        self.fill()
        drop_repository(self.repository)  # with a game repository it is a roms folder anyway
        for name in ("info.txt", "Readme.PDF", "cover.jpg"):
            (self.roms / name).write_bytes(b"side")
        self.assertTrue(workbench_db.is_collection(self.roms))
        (self.roms / "Lost (USA).nes").write_bytes(b"rom")  # a ROM: a folder on its own, as before
        self.assertFalse(workbench_db.is_collection(self.roms))

    def test_opening_a_platform_scans_it_and_the_overview_shows_the_numbers(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("nes")
        window.overview_panel.open()
        self.wait(window)
        self.assertIsNone(window.overview_panel)
        self.assertEqual(window.directory, self.roms / "nes")
        self.assertEqual(len(window.review.results), 1)
        self.assertTrue(window.overview_button.winfo_manager())
        window.show_overview()
        values = window.overview_panel.tree.item("nes", "values")
        self.assertEqual(values[:4], ("2", "1", "1", "0"))
        self.assertEqual(values[-2:], ("current", "missing"))  # scanned; no golden copy yet
        total = window.overview_panel.tree.item(window.overview_panel._TOTAL, "values")
        self.assertEqual(total[0], "2")

    def test_the_last_collection_opens_at_the_start(self):
        self.fill()
        settings = self.roms.parent / "settings.json"
        window = self.make_window(self.roms, settings)
        window.open_folder(self.roms)
        window.root.destroy()
        window = self.make_window(None, settings)
        window.root.after(200, window.root.quit)
        window.run()
        self.assertIsNotNone(window.overview_panel)
        self.assertEqual(window.collection_root, self.roms)

    def test_full_scan_reads_every_file_again(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("nes")
        window.overview_panel.open()
        self.wait(window)
        window.show_overview()
        reads = []
        original = rf.read_facts
        with mock.patch("rom_cleanup_workbench.read_facts", side_effect=lambda path, stat=None, name=None:
                        reads.append(path.name) or original(path, stat, name)):
            window.overview_panel.tree.selection_set("nes")
            window.overview_panel.open(rescan=True, full=True)
            self.wait(window)
        self.assertEqual(sorted(reads), ["Title (Japan).nes", "Title (USA).nes"])


class ScanAllTests(OverviewWindowBase):
    """Step 5: scan every platform (window and --scan-all), quick or full; nothing is deleted."""

    def test_scan_all_saves_every_platform(self):
        import workbench_db

        self.fill()
        seen = []
        finished = workbench_db.scan_all(self.roms, progress=lambda *args: seen.append(args[:3]))
        self.assertEqual([name for name, _files, _read in finished], ["nes", "snes"])
        self.assertIn(("snes", 2, 2), seen)
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.state(self.roms / "nes"), "current")
            self.assertEqual(collection.platform("snes").files, 1)
        self.assertEqual(sorted(path.name for path in (self.roms / "nes").iterdir()),
                         ["Title (Japan).nes", "Title (USA).nes"])  # nothing deleted

    def test_a_quick_scan_all_reads_only_changes_a_full_one_everything(self):
        import workbench_db

        self.fill()
        workbench_db.scan_all(self.roms)
        self.write("snes", "New (USA).sfc", b"n")
        self.assertEqual([read for _n, _f, read in workbench_db.scan_all(self.roms)], [0, 1])
        self.assertEqual([read for _n, _f, read in workbench_db.scan_all(self.roms, full=True)], [2, 2])

    def test_cancel_keeps_the_finished_platforms(self):
        import workbench_db

        self.fill()

        def stop_in_snes(platform, *_rest):
            if platform == "snes":
                raise workbench_db.ScanCancelled

        with self.assertRaises(workbench_db.ScanCancelled):
            workbench_db.scan_all(self.roms, progress=stop_in_snes)
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.state(self.roms / "nes"), "current")
            self.assertEqual(collection.state(self.roms / "snes"), "not_scanned")

    def test_a_narrow_window_wraps_the_overview_buttons_instead_of_cutting_them_off(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        widgets = [panel.hide_box, *panel.buttons]
        for width in (1900, 900):
            window.root.geometry(f"{width}x700")
            for _ in range(5):
                window.root.update()
            right = panel.controls.winfo_width()
            for widget in widgets:
                self.assertTrue(widget.winfo_manager(), (width, widget.cget("text")))
                self.assertGreaterEqual(widget.winfo_x(), 0, (width, widget.cget("text")))
                self.assertLessEqual(widget.winfo_x() + widget.winfo_reqwidth(), right, (width, widget.cget("text")))
            lines = panel.controls.lines(right)
            self.assertEqual([widget for line in lines for widget in line], widgets)  # the order stays
            if width == 900:
                self.assertGreater(len(lines), 1)
                self.assertGreater(panel.controls.winfo_height(), panel.buttons[0].winfo_reqheight() * 2)

    def test_the_filter_finds_platforms_in_the_overview_and_the_golden_copy(self):
        """Merkliste 143."""
        import workbench_db
        import workbench_golden

        self.fill()
        (self.roms / "PORTS").mkdir()
        self.write("PORTS", "Quake.sh", b"q")
        (self.roms / "mastersystem").mkdir()
        self.write("mastersystem", "Alex (USA).sms", b"a")
        (self.roms / "sms").mkdir()
        self.write("sms", "Bubble (USA).sms", b"b")
        workbench_db.scan_all(self.roms, config=self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        self.assertNotIn("disabled", window.search_entry.state())
        self.assertEqual(window.filter_label.cget("text"), "Filter platform names:")
        self.assertEqual(window.focus_search(), "break")

        def shown(text):
            window._filter_text().set(text)
            window.leave_search()
            return [row.folder for row in panel.visible()]

        self.assertEqual(shown("port"), ["PORTS"])
        self.assertEqual(panel.selected(), "PORTS")
        self.assertEqual(shown("sms"), ["mastersystem"])  # by a folder below it
        self.assertEqual(shown("sega"), ["mastersystem"])  # by its manufacturer
        self.assertEqual(shown("nothing like it"), [])
        self.assertIsNone(panel.selected())
        shown("port")
        window.open_golden()
        golden = window.golden_panel
        self.assertEqual(len(golden.order), 4)  # a filter of its own
        window._filter_text().set("nintendo")
        window.leave_search()
        self.assertEqual(sorted(golden.order), ["nes", "snes"])
        window._on_escape()  # clears the filter first
        self.assertEqual(len(golden.order), 4)
        window._on_escape()
        self.assertIsNone(window.golden_panel)
        self.assertEqual(window.platform_search.get(), "port")  # still there
        with mock.patch.object(window, "close") as close:
            window._on_escape()
            self.assertEqual(len(panel.visible()), 4)
            close.assert_not_called()
            window._on_escape()
        close.assert_called_once()

    def test_the_scan_button_offers_one_all_and_only_outdated_and_the_same_for_deep_scan(self):
        """Merkliste 141, 167."""
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        panel.select("nes")
        self.assertEqual([button.cget("text") for button in panel.buttons if "Scan" in button.cget("text")],
                         ["Scan ▾"])
        labels = lambda menu: [menu.entrycget(index, "label") for index in range(menu.index("end") + 1)
                               if menu.type(index) != "separator"]
        main = panel.scan_menu()
        self.assertEqual(labels(main), ["One", "All", "Only Outdated", "Deep Scan"])
        deep = main.nametowidget(main.entrycget(4, "menu"))
        for menu, full in ((main, False), (deep, True)):
            self.assertEqual(labels(menu)[:3], ["One", "All", "Only Outdated"])
            with mock.patch.object(window, "scan_all") as scan_all:
                for index in range(3):
                    menu.invoke(index)
            self.assertEqual(scan_all.call_args_list, [
                mock.call(only="nes", full=full), mock.call(full=full), mock.call(full=full, outdated=True)])
        self.assertEqual(labels(panel.scan_menu(True)), ["One", "All", "Only Outdated"])  # d

    def test_only_outdated_scans_what_changed_or_was_never_scanned(self):
        import workbench_db

        self.fill()
        self.assertEqual({name for name, _files, _read in workbench_db.scan_all(self.roms, outdated=True)},
                         {"nes", "snes"})
        self.assertEqual(workbench_db.scan_all(self.roms, outdated=True), [])
        self.write("snes", "New (USA).sfc", b"new")
        self.assertEqual([name for name, _files, _read in workbench_db.scan_all(self.roms, outdated=True)], ["snes"])

    def test_the_window_scans_all_and_shows_the_numbers(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.scan_all()
        self.assertTrue(window.overview_panel.cancel_button.winfo_manager())
        self.assertEqual(window.bottom_progress.place_info()["in"], window.status_label)  # not over the list
        deadline = time.monotonic() + 10
        while window._batch is not None and time.monotonic() < deadline:
            window.root.update()
            time.sleep(0.01)
        self.assertIsNone(window._batch)
        self.assertEqual(window.status.get(), "2 platform(s) scanned.")
        self.assertEqual(window.overview_panel.tree.item("nes", "values")[-2], "current")
        self.assertFalse(window.overview_panel.cancel_button.winfo_manager())

    def test_each_finished_platform_reports_its_numbers_at_once(self):
        import workbench_db

        self.fill()
        rows = []
        workbench_db.scan_all(self.roms, config=self.config, finished_row=rows.append)
        self.assertEqual([(r.folder, r.state, r.files, r.games, r.marked, r.removed) for r in rows],
                         [("nes", "current", 2, 1, 1, 0), ("snes", "current", 1, 1, 0, 0)])
        with workbench_db.Collection(self.roms) as collection:  # the overview needs no new decision
            key = collection.platform("nes").summary_key
            self.assertEqual(key, workbench_db.summary_key(collection, "nes", self.config))
            self.assertTrue(key.startswith(workbench_db.config_key(self.config)))

    def test_the_window_fills_in_a_row_and_the_total(self):
        import workbench_db

        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        panel.set_row(workbench_db.OverviewRow("nes", "current", 2, 1, 1, "2026-11-24T20:15:00", removed=0))
        self.assertEqual(panel.tree.item("nes", "values")[:4], ("2", "1", "1", "0"))
        self.assertEqual(panel.tree.item("nes", "values")[-3:-1], ("2026-11-24 20:15", "current"))
        self.assertEqual(panel.tree.item(panel._TOTAL, "values")[:4], ("2", "1", "1", "0"))
        panel.set_row(workbench_db.OverviewRow("snes", "current", 1, 1, 0, "2026-11-24T20:16:00", removed=0))
        self.assertEqual(panel.tree.item(panel._TOTAL, "values")[:4], ("3", "2", "1", "0"))

    def test_scan_all_on_the_command_line(self):
        self.fill()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = rf.main([str(self.roms), "--scan-all"])
        self.assertEqual(code, 0)
        self.assertEqual(output.getvalue().splitlines(), [
            "nes: 2 file(s), 2 read", "snes: 1 file(s), 1 read", "2 platform(s) scanned; nothing was deleted."])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rf.main([str(self.roms), "--scan-all", "--full"])
        self.assertIn("nes: 2 file(s), 2 read", output.getvalue())

    def test_deep_scan_on_the_command_line(self):
        self.fill()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rf.main([str(self.roms), "--scan-all"])
            rf.main([str(self.roms), "--scan-all", "--deep-scan"])
        self.assertEqual(output.getvalue().splitlines()[-3], "nes: 2 file(s), 2 read")

    def test_scan_all_refuses_a_platform_folder(self):
        self.fill()
        error = io.StringIO()
        with contextlib.redirect_stderr(error), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rf.main([str(self.roms / "nes"), "--scan-all"]), 1)
        self.assertIn("is no roms folder", error.getvalue())


class OverviewTerminalBase(unittest.IsolatedAsyncioTestCase):
    """Step 6: the overview and the scan of all platforms in the terminal version."""

    def setUp(self):
        try:
            import rom_cleanup_workbench_tui as tui
        except ImportError as error:
            self.skipTest(f"Textual missing: {error}")
        self.tui = tui
        translations.set_language("en")
        self.addCleanup(translations.set_language, "en")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.roms = Path(temp.name) / "roms"
        for platform, names in {"nes": {"Title (USA).nes": b"u", "Title (Japan).nes": b"j"},
                                "snes": {"Game (USA).sfc": b"g"}}.items():
            (self.roms / platform).mkdir(parents=True)
            for name, content in names.items():
                (self.roms / platform / name).write_bytes(content)
        self.repository = make_repository(self, self.roms)
        self.config = rules_config()
        self.settings = Path(temp.name) / "settings.json"

    def analyze(self, directory, progress=None, rescan=False, full=False):
        import workbench_db

        root = workbench_db.collection_root(directory)
        if root is None:
            return rf.Review(rf.scan_directory(directory, self.config, progress), self.config)
        results = workbench_db.open_platform(root, directory, self.config, progress, rescan=rescan, full=full)
        return rf.Review(results, self.config, collection_root=root, directory=directory)

    def app(self, directory):
        return self.tui.WorkbenchApp(self.analyze, directory, "all", settings_path=self.settings,
                                     config_loader=lambda: self.config)

    async def settle(self, app, pilot):
        for _ in range(3):
            await app.workers.wait_for_complete()
            await pilot.pause()

    def overview_rows(self, app):
        table = app.screen.query_one("#overview-table")
        # The cells carry a space on either side (the table has no padding of its own).
        from workbench_db import OWN_ROW

        # the platforms, without their manufacturers' headings and the rows of their own folders (Merkliste 72)
        return {key.value: [str(cell).strip() for cell in table.get_row(key)] for key in table.rows
                if not key.value.startswith(("*maker*", OWN_ROW))}


class OverviewTerminalTests(OverviewTerminalBase):

    async def test_a_narrow_terminal_wraps_the_overview_buttons_instead_of_cutting_them_off(self):
        translations.set_language("de")  # the longest labels
        for width, wrapped in ((240, False), (100, True)):
            app = self.app(self.roms)
            async with app.run_test(size=(width, 30)) as pilot:
                await self.settle(app, pilot)
                row = app.screen.query_one("#overview-buttons")
                shown = [widget for widget in row.children if widget.display]
                self.assertEqual(len(shown), 8)  # seven buttons and a switch (no Enrich since Merkliste 65); Cancel only while scanning
                for widget in shown:
                    region = widget.region
                    self.assertGreaterEqual(region.x, row.region.x, (width, widget.id))
                    self.assertLessEqual(region.right, row.region.right, (width, widget.id))
                    self.assertLess(region.y, row.region.bottom, (width, widget.id))
                self.assertEqual(row.region.height > 1, wrapped, width)

    def test_the_button_columns_fit_the_width(self):
        columns = self.tui.OverviewScreen.button_columns
        self.assertEqual(columns([5, 5, 5], 19), 3)  # 15 and two gaps of 2
        self.assertEqual(columns([5, 5, 5], 18), 2)
        self.assertEqual(columns([5, 9, 5, 3], 16), 2)  # the widest of each column: 5 and 9, one gap
        self.assertEqual(columns([30], 10), 1)

    async def test_long_work_shows_its_progress_at_the_bottom_of_the_overview(self):
        import threading

        from textual.widgets import ProgressBar

        app = self.app(self.roms)
        release, results = threading.Event(), []
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            screen = app.screen

            def work(report):
                report("Step 3 of 10", 3, 10)
                release.wait(10)
                return "done"

            app._in_background(screen, work, lambda result, error: results.append((result, error)))
            for _ in range(50):
                await pilot.pause(0.05)
                if self.text_of(screen, "#overview-status") == "Step 3 of 10":
                    break
            bar = screen.query_one("#overview-progress", ProgressBar)
            self.assertEqual(self.text_of(screen, "#overview-status"), "Step 3 of 10")
            self.assertTrue(bar.display)
            self.assertEqual((bar.progress, bar.total), (3, 10))
            self.assertTrue(app.deleting)
            release.set()
            await self.settle(app, pilot)
            self.assertEqual(results, [("done", None)])
            self.assertFalse(bar.display)
            self.assertFalse(app.deleting)

    async def test_a_long_question_scrolls_and_keeps_its_buttons_visible(self):
        app = self.app(self.roms)
        async with app.run_test(size=(100, 30)) as pilot:
            await self.settle(app, pilot)
            app.ask("question", "Enrich", "\n".join(f"platform {number}" for number in range(200)))
            await pilot.pause()
            buttons = list(app.screen.query("#question-buttons Button"))
            self.assertEqual(len(buttons), 2)
            self.assertTrue(all(button.region.bottom <= 30 and button.region.height for button in buttons))
            await pilot.press("tab")
            self.assertIn(app.focused, buttons)  # Tab stays on the buttons

    async def test_f12_builds_the_golden_copy_and_leaves_the_collection(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        before = CollectionSnapshot(self.roms)
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertEqual(self.overview_rows(app)["nes"][-1], "missing")
            await pilot.press("f12")
            await self.settle(app, pilot)
            self.assertTrue(app.question_open())
            self.assertIn("Update the golden copy in", self.text_of(app.screen, "#question-text"))
            await pilot.press("left", "enter")  # Yes
            await self.settle(app, pilot)
            self.assertIn("Golden copy updated", self.text_of(app.screen, "#question-text"))
            await pilot.press("enter")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            self.assertEqual(self.overview_rows(app)["nes"][-1], "current")
        golden = self.repository.folder / "Golden Copy"
        self.assertTrue((golden / "nes" / "Title (USA).nes").is_file())
        self.assertFalse((golden / "nes" / "Title (Japan).nes").exists())
        assert_collection_unchanged(self, before)

    def text_of(self, screen, selector):
        return str(screen.query_one(selector).render())

    async def test_a_roms_folder_starts_with_the_overview(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            rows = self.overview_rows(app)
            self.assertEqual(list(rows), ["nes", "snes", "*line*", "*total*"])
            self.assertEqual(rows["nes"][-2], "not scanned")

    async def test_enter_opens_a_platform_and_o_comes_back(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("enter")
            await self.settle(app, pilot)
            self.assertFalse(app.overview_open())
            self.assertEqual(app.directory, self.roms / "nes")
            self.assertEqual(len(app.review.results), 1)
            await pilot.press("o")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            rows = self.overview_rows(app)
            self.assertEqual(rows["nes"][1:5], ["2", "1", "1", "0"])
            self.assertEqual(rows["nes"][-2], "current")

    async def test_escape_goes_back_to_the_overview_and_ends_there(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("enter")
            await self.settle(app, pilot)
            self.assertFalse(app.overview_open())
            await pilot.press("escape")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            self.assertTrue(app.is_running)
            await pilot.press("escape")
            await pilot.pause()
            self.assertFalse(app.is_running)

    async def test_q_goes_back_to_the_overview_and_ends_there(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("enter")
            await self.settle(app, pilot)
            await pilot.press("q")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            self.assertTrue(app.is_running)
            await pilot.press("q")
            await pilot.pause()
            self.assertFalse(app.is_running)

    async def test_h_hides_the_folders_without_a_game_file(self):
        (self.roms / "bios").mkdir()
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertEqual(list(self.overview_rows(app)), ["nes", "snes", "bios", "*line*", "*total*"])  # Nintendo, Other
            await pilot.press("h")
            await pilot.pause()
            self.assertEqual(list(self.overview_rows(app)), ["nes", "snes", "*line*", "*total*"])
            self.assertTrue(self.tui.load_hide_empty(self.settings))
            await pilot.press("h")
            await pilot.pause()
            self.assertEqual(list(self.overview_rows(app)), ["nes", "snes", "bios", "*line*", "*total*"])  # Nintendo, Other

    async def test_d_asks_what_the_deep_scan_reads_and_the_title_is_green(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            for key, button, full in (("d", None, True), (None, "#overview-scan", False),
                                      ("deep", "#overview-scan", True)):
                with mock.patch.object(app, "scan_all") as scan_all:
                    if button is None:
                        await pilot.press(key)
                    else:
                        await pilot.click(button)
                        await pilot.pause()
                        self.assertEqual([str(item) for item in app.screen.labels],
                                         ["One", "All", "Only Outdated", "Deep Scan", "Cancel"])
                    if key == "deep":  # Scan, then Deep Scan: the same question for it
                        await pilot.press("right", "right", "right", "enter")
                    await pilot.pause()
                    if full:
                        self.assertEqual([str(item) for item in app.screen.labels],
                                         ["One", "All", "Only Outdated", "Cancel"])
                    await pilot.press("right", "right", "enter")
                    await pilot.pause()
                    self.assertEqual(scan_all.call_args.args[1:], (full,))
                    self.assertEqual(scan_all.call_args.kwargs, {"outdated": True})
            title = app.screen.query_one("#overview-title")
            self.assertEqual(title.styles.color.hex.lower(), "#3fb950")
            await pilot.press("enter")  # a platform: "Platform: nes" below the help
            await self.settle(app, pilot)
            info = app.query_one("#info").render()
            self.assertEqual(str(info), "Platform: nes")

    async def test_the_filter_finds_platforms(self):
        """Merkliste 143."""
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("slash", *"snes")
            await pilot.pause()
            self.assertEqual(list(self.overview_rows(app)), ["snes", "*line*", "*total*"])
            await pilot.press("enter")  # to the table, opens nothing
            await pilot.pause()
            self.assertTrue(app.overview_open())
            self.assertEqual(app.focused.id, "overview-table")
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(list(self.overview_rows(app)), ["nes", "snes", "*line*", "*total*"])
            self.assertTrue(app.is_running)

    async def test_a_click_on_a_heading_sorts(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            screen = app.screen
            screen.sort_by("platform")  # the second time: the other way round
            await pilot.pause()
            self.assertEqual(list(self.overview_rows(app)), ["snes", "nes", "*line*", "*total*"])
            self.assertTrue(str(screen.query_one("#overview-table").columns["platform"].label).rstrip().endswith(" ▼"))
            self.assertEqual(self.tui.load_overview_sort(self.settings), ("platform", True))
            self.assertTrue(self.overview_rows(app)["*line*"][0].startswith("─"))

    async def test_n_marks_a_folder_without_games(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("n")  # nes, the first row
            await pilot.pause()
            self.assertEqual(self.overview_rows(app)["nes"][-2], "no games")
            await pilot.press("enter")
            await pilot.pause()
            self.assertTrue(app.overview_open())  # not opened
            self.assertIn("no games", str(app.screen.query_one("#overview-status").render()))

    async def test_a_folder_on_its_own_is_not_opened(self):
        drop_repository(self.repository)
        app = self.app(self.roms / "nes")
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertIn("is no roms folder and no game repository", app.screen.message)
            self.assertIsNone(app.review)
            self.assertIsNone(app.collection_root)
        self.assertNotEqual(self.tui.load_last_collection(self.settings), self.roms / "nes")
        self.assertFalse((self.roms / ".rom_cleanup_workbench").exists())

    async def test_a_scans_all_platforms(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("a")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            self.assertIsNone(app._batch)
            rows = self.overview_rows(app)
            self.assertEqual((rows["nes"][-2], rows["snes"][-2]), ("current", "current"))
            self.assertEqual(str(app.screen.query_one("#overview-status").render()), "2 platform(s) scanned.")

    async def test_a_finished_platform_is_filled_in_with_the_total(self):
        import workbench_db

        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            app.screen.set_row(workbench_db.OverviewRow("nes", "current", 2, 1, 1, "2026-11-24T20:15:00", removed=0))
            await pilot.pause()
            rows = self.overview_rows(app)
            self.assertEqual(rows["nes"][1:-1], ["2", "1", "1", "0", "–", "–", "2026-11-24 20:15", "current"])
            self.assertEqual(rows["*total*"][1:5], ["2", "1", "1", "0"])

    async def test_the_last_collection_opens_at_the_start(self):
        self.tui.save_last_collection(self.settings, self.roms)
        app = self.app(None)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            self.assertEqual(app.collection_root, self.roms)

    async def test_a_start_without_a_folder_opens_the_overview_not_the_platform_last_open(self):
        import workbench_db

        workbench_db.scan_all(self.roms)  # the roms folder has its database
        self.tui.save_last_collection(self.settings, self.roms / "nes")  # remembered by an older version
        app = self.app(None)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            self.assertEqual(app.collection_root, self.roms)
        app = self.app(self.roms / "nes")  # named at the start: the platform opens, the collection is remembered
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertFalse(app.overview_open())
            await pilot.press("escape")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
        self.assertEqual(self.tui.load_last_collection(self.settings), self.roms.parent)  # its game repository


class ManualMovesTests(PlatformFromDatabaseBase):
    """Step 7: k and x stay in the database, also over scans and F12; a changed file forgets them."""

    def review(self):
        directory = self.roms / "nes"
        return rf.Review(self.open_platform(), self.config, collection_root=self.roms, directory=directory)

    def two_files(self):
        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")

    def moved(self, review):
        return {entry.path.name: (entry in result.keep) for result in review.results
                for entry in result.keep + result.marked if entry.moved}

    def test_k_survives_closing(self):
        self.two_files()
        review = self.review()
        result = review.results[0]
        review.promote(result, result.marked[0])
        again = self.review()
        self.assertEqual(self.moved(again), {"Title (Japan).nes": True})
        self.assertEqual(again.moved_count(), 1)

    def test_x_survives_closing_and_k_back_forgets_it(self):
        self.two_files()
        review = self.review()
        result = review.results[0]
        usa = result.keep[0]
        review.demote(result, usa)
        self.assertEqual(self.moved(self.review()), {"Title (USA).nes": False})
        review.promote(result, usa)  # back where the rules put it
        self.assertEqual(self.moved(self.review()), {})

    def test_a_changed_file_forgets_its_move(self):
        self.two_files()
        review = self.review()
        result = review.results[0]
        review.promote(result, result.marked[0])
        path = self.roms / "nes" / "Title (Japan).nes"
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000_000))
        self.open().save_facts("nes", rf.scan_facts(self.roms / "nes"))  # facts with the new time
        self.assertEqual(self.moved(self.review()), {})

    def swap(self):
        """x on the kept USA file, k on the Japanese one."""
        review = self.review()
        result = review.results[0]
        usa, japan = result.keep[0], result.marked[0]
        review.demote(result, usa)
        review.promote(result, japan)
        return review, result

    def test_k_and_x_survive_every_scan(self):
        import workbench_db

        swapped = {"Title (Japan).nes": True, "Title (USA).nes": False}
        self.two_files()
        self.swap()
        self.open_platform(rescan=True)
        self.assertEqual(self.moved(self.review()), swapped)
        workbench_db.open_platform(self.roms, self.roms / "nes", self.config, rescan=True, full=True)
        self.assertEqual(self.moved(self.review()), swapped)
        self.write("nes", "Other (USA).nes", b"other")
        workbench_db.scan_all(self.roms, config=self.config, outdated=True)
        self.assertEqual(self.moved(self.review()), swapped)

    def test_the_scan_of_f12_keeps_k_and_x(self):
        import workbench_golden

        self.two_files()
        self.swap()
        self.write("nes", "Other (USA).nes", b"other")  # the folder changed: F12 scans it first
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        golden = [path.name for path in self.roms.parent.rglob("Golden Copy/nes/*.nes")]
        self.assertEqual(sorted(golden), ["Other (USA).nes", "Title (Japan).nes"])

    def test_a_scan_forgets_k_and_x_of_changed_and_missing_files(self):
        self.two_files()
        self.swap()
        self.write("nes", "Title (Japan).nes", b"another content")
        (self.roms / "nes" / "Title (USA).nes").unlink()
        self.open_platform(rescan=True)
        self.assertEqual(self.open().moves("nes"), {})

    def test_a_swapped_game_is_not_shown_as_not_included(self):
        self.two_files()
        review, result = self.swap()
        self.assertFalse(review.is_visible(result, False, "", True))
        self.assertTrue(review.is_visible(result))
        review.demote(result, result.keep[0])  # now nothing remains
        self.assertTrue(review.is_visible(result, False, "", True))

    def test_k_on_a_game_not_included_keeps_its_row_there(self):
        import dataclasses

        self.write("nes", "Title (USA) (Beta).nes", b"beta")
        self.config = dataclasses.replace(self.config, delete_tags=["Beta"])
        review = self.review()
        result = review.results[0]
        self.assertEqual(result.keep, [])
        self.assertTrue(review.is_visible(result, False, "", True))
        review.promote(result, result.marked[0])
        self.assertTrue(review.is_visible(result, False, "", True))


class OwnPlatformSettingsTests(OverviewWindowBase):
    """Step 7: a default configuration plus, if wished, a platform's own priority, keywords and ZIP choice."""

    def config_file(self):
        path = self.roms.parent / "redundanz_config.json"
        if not path.exists():
            path.write_text('{"language": "en", "region_priority": ["USA", "none", "Japan"]}', encoding="utf-8")
        return rf.ConfigFile(path)

    def test_own_settings_are_stored_for_the_platform_only(self):
        import workbench_db

        self.fill()
        config_file = self.config_file()
        workbench_db.Collection(self.roms).close()
        values, own = workbench_db.settings_for(config_file, self.roms, "nes")
        self.assertFalse(own)
        workbench_db.save_settings_for(config_file, self.roms, "nes", True, "en", ["Japan", "none", "USA"], [], False)
        self.assertEqual(config_file.read()["region_priority"], ["USA", "none", "Japan"])  # the default stays
        values, own = workbench_db.settings_for(config_file, self.roms, "nes")
        self.assertTrue(own)
        self.assertEqual(values["region_priority"], ["Japan", "none", "USA"])
        self.assertEqual(workbench_db.settings_for(config_file, self.roms, "snes")[0]["region_priority"],
                         ["USA", "none", "Japan"])
        # back to the default: the own values are gone
        workbench_db.save_settings_for(config_file, self.roms, "nes", False, "en", ["USA", "none", "Japan"], [], False)
        self.assertFalse(workbench_db.settings_for(config_file, self.roms, "nes")[1])

    def test_a_new_own_configuration_starts_from_the_default(self):
        import workbench_db

        config_file = self.config_file()
        workbench_db.Collection(self.roms).close()
        values, own = workbench_db.settings_for(config_file, self.roms, "nes", own=True)
        self.assertTrue(own)
        self.assertEqual(values["region_priority"], ["USA", "none", "Japan"])

    def test_the_platform_and_the_overview_decide_with_the_own_settings(self):
        import workbench_db

        self.fill()
        with workbench_db.Collection(self.roms) as collection:
            collection.set_own_config("nes", {"region_priority": ["Japan", "none", "USA"]})
        config = workbench_db.platform_config(self.roms, self.roms / "nes", self.config)
        results = workbench_db.open_platform(self.roms, self.roms / "nes", config)
        self.assertEqual([e.path.name for e in results[0].keep], ["Title (Japan).nes"])
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertTrue(rows["nes"].has_own_config)
        self.assertFalse(rows["snes"].has_own_config)

    def test_the_window_offers_default_or_own_and_saves_own(self):
        self.fill()
        window = self.make_window(self.roms)
        window.config_file = self.config_file()
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("nes")
        window.overview_panel.open()
        self.wait(window)
        window.open_settings()
        panel = window.settings_panel
        self.assertEqual(panel.platform, "nes")
        self.assertEqual([button.cget("text") for button in panel.scope_buttons], ["General settings", "NES platform-specific settings"])
        self.assertTrue(panel.location_label.cget("text").startswith("File: "))
        panel.own.set(True)
        panel._scope_changed()
        self.assertEqual(panel.location_label.cget("text"),
                         "Saved in: the collection's database (the language in redundanz_config.json)")
        panel.regions.delete(0, "end")
        for region in ("Japan", "none", "USA"):
            panel.regions.insert("end", region)
        with mock.patch.object(window, "start_analysis") as analysis:
            window.save_settings(panel)
        analysis.assert_called_once()
        import workbench_db

        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.own_config("nes")["region_priority"], ["Japan", "none", "USA"])
        self.assertEqual(window.config_file.read()["region_priority"], ["USA", "none", "Japan"])
        window.show_overview()
        self.assertEqual(window.overview_panel.tree.item("nes", "text"), "nes *")
        window.overview_panel.open()  # the platform page shows the * as well
        self.wait(window)
        self.assertEqual(window.info.get(), "nes *")


class OwnPlatformSettingsTerminalTests(OverviewTerminalBase):
    async def test_the_terminal_settings_offer_default_or_own(self):
        import workbench_db

        config = self.roms.parent / "redundanz_config.json"
        config.write_text('{"language": "en", "region_priority": ["USA", "none", "Japan"]}', encoding="utf-8")
        app = self.tui.WorkbenchApp(self.analyze, self.roms, "all", config_file=rf.ConfigFile(config),
                                    settings_path=self.settings, config_loader=lambda: self.config)
        async with app.run_test(size=(140, 40)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("enter")  # open nes
            await self.settle(app, pilot)
            await pilot.press("s")
            await self.settle(app, pilot)
            screen = app.screen
            self.assertEqual(screen.platform, "nes")
            self.assertTrue(str(screen.query_one("#settings-file").render()).startswith("File: "))
            screen.query_one("#scope-own").value = True
            await pilot.pause()
            self.assertTrue(screen.own)
            self.assertTrue(str(screen.query_one("#settings-file").render()).startswith(
                "Saved in: the collection's database"))
            screen.regions = ["Japan", "none", "USA"]
            await pilot.press("ctrl+s")
            await self.settle(app, pilot)
            with workbench_db.Collection(self.roms) as collection:
                self.assertEqual(collection.own_config("nes")["region_priority"], ["Japan", "none", "USA"])
            self.assertEqual(rf.ConfigFile(config).read()["region_priority"], ["USA", "none", "Japan"])


class GeneralSettingsInOverviewTests(OverviewWindowBase):
    """Merkliste 102: s in the overview opens the general settings; closing them brings the overview back."""

    def test_s_in_the_overview_opens_the_general_settings(self):
        config = self.roms.parent / "redundanz_config.json"
        config.write_text('{"language": "en", "region_priority": ["USA", "none", "Japan"]}', encoding="utf-8")
        window = self.make_window(self.roms)
        window.config_file = rf.ConfigFile(config)
        window.open_folder(self.roms)
        self.assertIsNotNone(window.overview_panel)
        window.toggle_settings()
        self.assertIsNotNone(window.settings_panel)
        self.assertIsNone(window.overview_panel)
        self.assertIsNone(window.settings_panel.platform)  # the general settings, for all platforms
        window.toggle_settings()  # closed: the overview again
        self.assertIsNone(window.settings_panel)
        self.assertIsNotNone(window.overview_panel)
        window.toggle_settings()
        with mock.patch.object(window, "start_analysis", side_effect=AssertionError("analysed")):
            window.save_settings(window.settings_panel)
        self.assertIsNotNone(window.overview_panel)
        self.assertEqual(window.directory, self.roms)


class GeneralSettingsInOverviewTerminalTests(OverviewTerminalBase):
    """Merkliste 102 and 105 in the terminal version: s opens the general settings, and the overview has the
    title row of the program like every other page."""

    async def test_s_in_the_overview_and_the_title_row(self):
        config = self.roms.parent / "redundanz_config.json"
        config.write_text('{"language": "en", "region_priority": ["USA", "none", "Japan"]}', encoding="utf-8")
        app = self.tui.WorkbenchApp(self.analyze, self.roms, "all", config_file=rf.ConfigFile(config),
                                    settings_path=self.settings, config_loader=lambda: self.config)
        async with app.run_test(size=(140, 40)) as pilot:
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            self.assertEqual(str(app.screen.query_one("#title").render()), "Rom Cleanup Workbench")
            self.assertIn(str(self.roms), str(app.screen.query_one("#folder").render()))
            await pilot.press("s")
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.SettingsScreen)
            self.assertIsNone(app.screen.platform)  # the general settings
            await pilot.press("escape")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            await pilot.press("s")
            await self.settle(app, pilot)
            await pilot.press("ctrl+s")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())  # back in the overview, no platform analysed


class LongQuestionTerminalTests(OverviewTerminalBase):
    """Merkliste 101: a long question grows wider (up to 110 columns, never beyond the terminal) and keeps a
    column of air before the scroll bar."""

    def test_the_width_follows_the_longest_line(self):
        width = self.tui.QuestionScreen.width_for
        self.assertEqual(width("Delete it?", 200), 72)  # short: the usual width
        path = "Export into /volume1/orange/Software/WorkbenchTest/muOS/MuOSExport/Game-Repository/Targets"
        self.assertEqual(width(path, 200), len(path) + 12)
        self.assertEqual(width("x" * 300, 200), 110)  # a long paragraph: at most 110
        self.assertEqual(width("x" * 300, 90), 86)  # never beyond the terminal
        self.assertEqual(width("x" * 300, 40), 72)  # a narrow terminal: max-width 100% takes over

    async def test_a_long_question_is_shown_wider(self):
        app = self.app(self.roms)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            app.show_message("info", "Export", "into /volume1/" + "folder/" * 12 + "Roms: 571 file(s)")
            await pilot.pause()
            box = app.screen.query_one("#question")
            self.assertGreater(box.size.width, 72)
            self.assertEqual(app.screen.query_one("#question-text").styles.margin.right, 1)


class RescanFlagTests(unittest.TestCase):
    """F5 asks for a new scan; analyses without the parameter (as in many tests) still work."""

    def test_both_front_ends_pass_rescan_only_where_it_is_known(self):
        import rom_cleanup_workbench_window as window_module

        modules = [window_module]
        try:
            import rom_cleanup_workbench_tui as tui_module
            modules.append(tui_module)
        except ImportError:
            pass
        for module in modules:
            calls = []

            def knows(directory, progress=None, rescan=False):
                calls.append(rescan)

            module._call_analyze(knows, Path("."), None, True)
            module._call_analyze(lambda d, p=None: calls.append("old"), Path("."), None, True)
            self.assertEqual(calls, [True, "old"], module.__name__)


class ZipTests(RedundanzTestCase):
    def test_zip_with_same_tags_and_same_content_is_redundant(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (USA).zip", {"Title (USA).bin": b"rom"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).bin"])
        self.assertEqual(self.names(result.marked), ["Title (USA).zip"])

    def test_zip_next_to_plain_file_is_marked_even_with_other_content(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (USA).zip", {"Title (USA).bin": b"different"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).bin"])
        self.assertEqual(self.names(result.marked), ["Title (USA).zip"])
        self.assertIn("Plain file preferred", result.marked[0].notes)
        self.assertEqual(result.marked[0].notes[-1], "Game content deviates from the kept version")

    def test_all_zips_next_to_plain_file_are_marked(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (USA).zip", {"a.bin": b"different"})
        self.write_zip("Title [USA].zip", {"a.bin": b"different"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).bin"])
        for entry in result.marked:
            self.assertEqual(entry.notes[-1], "Game content deviates from the kept version")

    def test_zip_with_better_region_stays_without_plain_file_of_same_version(self):
        self.write("Title (Japan).bin", b"jap")
        self.write_zip("Title (USA).zip", {"a.bin": b"usa"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).zip"])
        self.assertEqual(self.names(result.marked), ["Title (Japan).bin"])

    def test_zip_with_only_copy_of_a_disc_is_marked_with_warning(self):
        self.write("Title (USA) (Disc 2).bin", b"two")
        self.write_zip("Title (USA) (Disc 1).zip", {"a.bin": b"one"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA) (Disc 2).bin"])
        self.assertEqual(result.marked[0].notes[-1], "Game content deviates from the kept version")

    def test_zips_of_all_discs_stay_without_plain_file(self):
        self.write_zip("Title (USA) (Disc 1).zip", {"a.bin": b"one"})
        self.write_zip("Title (USA) (Disc 2).zip", {"a.bin": b"two"})
        self.assertEqual(self.single().marked, [])

    def test_zip_of_a_disc_with_plain_copy_is_marked(self):
        self.write("Title (USA) (Disc 1).bin", b"one")
        self.write("Title (USA) (Disc 2).bin", b"two")
        self.write_zip("Title (USA) (Disc 1).zip", {"a.bin": b"one"})
        result = self.single()
        self.assertEqual(len(result.keep), 2)
        self.assertEqual(self.names(result.marked), ["Title (USA) (Disc 1).zip"])

    def test_marked_zip_with_unique_content_gets_warning(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (Europe).zip", {"a.bin": b"unique"})
        marked = self.single().marked[0]
        self.assertEqual(marked.notes, ["Priority: Europe after USA", "Game content deviates from the kept version"])

    def test_two_identical_zips_leave_one(self):
        self.write_zip("Title (USA).zip", {"a.bin": b"rom"})
        self.write_zip("Title [USA].zip", {"a.bin": b"rom"})
        result = self.single()
        self.assertEqual(len(result.keep), 1)
        self.assertEqual(len(result.marked), 1)

    def test_region_is_taken_from_zip_content(self):
        self.write("Title (Europe).bin", b"eur")
        self.write_zip("Title.zip", {"Title (USA).bin": b"usa"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title.zip"])
        self.assertEqual(self.names(result.marked), ["Title (Europe).bin"])

    def test_region_is_taken_from_zip_content_with_other_separators(self):
        self.write("Pac Man (Japan).bin", b"jap")
        self.write_zip("Pac-Man.zip", {"Pac_Man (USA).bin": b"usa"})
        self.assertEqual(self.names(self.single().keep), ["Pac-Man.zip"])

    def test_region_is_taken_from_zip_content_with_equivalent_name(self):
        self.write("Katz und Maus, The (Japan).bin", b"jap")
        self.write_zip("The Katz & Maus.zip", {"Katz und Maus, The (USA).bin": b"usa"})
        self.assertEqual(self.names(self.single().keep), ["The Katz & Maus.zip"])

    def test_version_is_taken_from_zip_content(self):
        self.write("Title (USA) (v1.0).bin", b"old")
        self.write_zip("Title (USA).zip", {"Title (USA) (v1.1).bin": b"new"})
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).zip"])
        self.assertEqual(self.names(result.marked), ["Title (USA) (v1.0).bin"])

    def patch_zip(self, name, local_offset, central_offset, value):
        """Changes a field in the local and the central header of the archive."""
        path = self.dir / name
        data = bytearray(path.read_bytes())
        data[data.index(b"PK\x03\x04") + local_offset] = value
        data[data.index(b"PK\x01\x02") + central_offset] = value
        path.write_bytes(data)

    def test_defective_zip_is_marked(self):
        self.write("Title (USA).zip", b"not a zip")
        self.write("Title (Japan).bin", b"rom")
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Japan).bin"])
        self.assertEqual(self.names(result.marked), ["Title (USA).zip"])
        self.assertIn("ZIP defective", result.marked[0].notes[0])

    def test_single_defective_zip_is_marked(self):
        self.write("Title (USA).zip", b"not a zip")
        result = self.single()
        self.assertEqual(result.keep, [])
        self.assertEqual(self.names(result.marked), ["Title (USA).zip"])

    def test_zip_with_damaged_content_is_marked(self):
        self.write_zip("Title (USA).zip", {"a.bin": b"intact-bytes content"})
        path = self.dir / "Title (USA).zip"
        path.write_bytes(path.read_bytes().replace(b"intact-bytes", b"damaged-byte"))
        self.assertEqual(self.names(self.single().marked), ["Title (USA).zip"])

    def test_encrypted_zip_is_marked(self):
        self.write_zip("Title (USA).zip", {"a.bin": b"rom"})
        self.patch_zip("Title (USA).zip", 6, 8, 0x1)
        result = self.single()
        self.assertEqual(self.names(result.marked), ["Title (USA).zip"])
        self.assertIn("encrypted", result.marked[0].notes[0])

    def test_zip_with_unknown_compression_next_to_plain_file_is_marked(self):
        self.write("Title (Japan).bin", b"rom")
        self.write_zip("Title (USA).zip", {"a.bin": b"rom"})
        self.patch_zip("Title (USA).zip", 8, 10, 9)  # 9 = Deflate64
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Japan).bin"])
        self.assertEqual(self.names(result.marked), ["Title (USA).zip"])
        self.assertIn("please check yourself", result.marked[0].notes[0])

    def test_unreadable_zip_takes_no_part_in_the_size_comparison(self):
        self.write("Title (Japan).bin", b"x" * 10)
        self.write_zip("Title (USA).zip", {"a.bin": b"x" * 10_000})
        self.patch_zip("Title (USA).zip", 8, 10, 9)  # 9 = Deflate64
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (Japan).bin"])
        self.assertFalse(any(note.startswith("Suspected") for note in result.keep[0].notes))

    def test_single_zip_with_unknown_compression_is_kept(self):
        self.write_zip("Title (USA).zip", {"a.bin": b"rom"})
        self.patch_zip("Title (USA).zip", 8, 10, 9)  # 9 = Deflate64
        result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).zip"])
        self.assertEqual(result.marked, [])

    def test_locked_zip_is_kept(self):
        self.write_zip("Title (USA).zip", {"a.bin": b"rom"})
        with mock.patch("zipfile.ZipFile", side_effect=PermissionError("locked")):
            result = self.single()
        self.assertEqual(self.names(result.keep), ["Title (USA).zip"])
        self.assertEqual(result.marked, [])

    def test_malicious_member_path_writes_nothing(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title.zip", {"../../evil.bin": b"rom"})
        result = self.single()
        self.assertEqual(self.names(result.marked), ["Title.zip"])
        self.assertFalse((self.dir.parent.parent / "evil.bin").exists())


class ProblemTests(RedundanzTestCase):
    def test_clear_decision_is_no_problem(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        self.assertEqual(self.single().problems, [])

    def assert_problem(self, text):
        self.assertTrue(any(text in problem for problem in self.single().problems), self.single().problems)

    def test_nothing_left(self):
        self.write("Title (USA).zip", b"not a zip")
        self.assert_problem("No file")

    def test_nothing_left_by_delete_keywords_is_no_problem(self):
        self.write("Title (USA) (Hack).bin")
        self.write("Title (Japan) (Hack).bin", b"other")
        self.write("Title (Japan).srm", b"save")  # its ROM goes: the save file is of no use
        result = self.single()
        self.assertEqual(result.keep, [])
        self.assertEqual(result.problems, [])
        self.assertTrue(rf.removes_whole_game(result))

    def test_a_file_whose_content_is_kept_is_no_problem(self):
        # Tie, spelling and file type only count when content may get lost.
        for names in (("Title (USA) (Foo).bin", "Title (USA) (Bar).bin"),
                      ("Title 1-2 (USA).bin", "Title 12 (Japan).bin"),
                      ("Title (USA).nes", "Title (Japan).sfc")):
            for name in names:
                self.write(name, b"same")
            self.assertEqual(self.single().problems, [], names)
            for name in names:
                (self.dir / name).unlink()

    def test_zip_of_the_same_version_with_other_content(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (USA).zip", {"a.bin": b"other"})
        self.assert_problem("Same version as the kept file, but different content")

    def test_zip_of_another_region_with_other_content_is_no_problem(self):
        self.write("Title (USA).bin", b"rom")
        self.write_zip("Title (Europe).zip", {"a.bin": b"unique"})
        result = self.single()
        self.assertEqual(result.problems, [])
        self.assertEqual(result.marked[0].notes,
                         ["Priority: Europe after USA", "Game content deviates from the kept version"])

    def test_arch_rivals_only_names_the_spellings(self):
        self.config = replace(self.config, region_priority=["Germany", "Europe", "USA", "none", "Japan", "Beta"],
                              prefer_zip=True)
        eur, usa = b"e" * 4000, b"u" * 4000
        self.write_zip("Arch Rivals - A Basketbrawl! (Europe).zip", {"a.nes": eur})
        self.write("Arch Rivals - A Basketbrawl! (Europe).nes", eur)
        self.write_zip("Arch Rivals - A Basketbrawl! (USA).zip", {"a.nes": usa})
        self.write("Arch Rivals - A Basketbrawl! (USA).nes", usa)
        self.write("160 Arch Rivals-A Basket Brawl!.nes", b"n" * 4000)
        self.assertEqual(self.single().problems, ["Different spellings of the name"])

    def test_defective_zip(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).zip", b"not a zip")
        self.assert_problem("ZIP defective")

    def test_unreadable_zip_that_is_kept(self):
        self.write_zip("Title (USA).zip", {"a.bin": b"rom"})
        with mock.patch("zipfile.ZipFile", side_effect=PermissionError("locked")):
            result = self.single()
        self.assertIn("ZIP unreadable", result.problems)

    def test_tie(self):
        self.write("Title (USA) (Foo).bin", b"foo")
        self.write("Title (USA) (Bar).bin", b"bar")
        self.assert_problem("Tie")

    def test_zips_with_different_content(self):
        self.write_zip("Title (USA).zip", {"a.bin": b"one"})
        self.write_zip("Title [USA].zip", {"a.bin": b"two"})
        self.assert_problem("ZIPs with different content")

    def test_different_spelling(self):
        self.write("Title 1-2 (USA).bin", b"usa")
        self.write("Title 12 (Japan).bin", b"jap")
        self.assert_problem("spellings")

    def test_case_alone_is_no_different_spelling(self):
        self.write("TITLE (USA).bin")
        self.write("title (Japan).bin")
        self.assertEqual(self.single().problems, [])

    def test_other_file_type(self):
        self.write("Title (USA).nes", b"usa")
        self.write("Title (Japan).sfc", b"jap")
        self.assert_problem("Different file type")

    def test_file_type_inside_kept_zip_counts(self):
        self.write_zip("Title (USA).zip", {"Title (USA).nes": b"usa"})
        self.write("Title (Japan).nes", b"jap")
        self.assertEqual(self.single().problems, [])


class ReviewTests(RedundanzTestCase):
    def review(self):
        results = self.scan()
        return rf.Review(results, self.config), results

    def test_promote_moves_file_to_its_place_among_kept_files(self):
        self.write("Title (USA) (Disc 2).bin")
        self.write("Title (USA) (Disc 3).bin")
        self.write("Title (USA) (Disc 1).zip", b"not a zip")
        review, [result] = self.review()
        self.write("Title (USA) (Disc 1).bin")
        entry = rf.Entry(self.dir / "Title (USA) (Disc 1).bin", "Title", ["usa", "Disc 1"])
        result.marked.append(entry)
        self.assertTrue(review.promote(result, entry))
        self.assertEqual(
            self.names(result.keep),
            ["Title (USA) (Disc 1).bin", "Title (USA) (Disc 2).bin", "Title (USA) (Disc 3).bin"],
        )
        self.assertNotIn(entry, result.marked)

    def test_demote_moves_file_to_the_bottom(self):
        self.write("Title (USA).bin")
        self.write("Title (Europe).bin")
        self.write("Title (Japan).bin")
        review, [result] = self.review()
        kept = result.keep[0]
        self.assertTrue(review.demote(result, kept))
        self.assertEqual(result.keep, [])
        self.assertEqual(result.marked[-1], kept)
        self.assertEqual(len(result.marked), 3)

    def test_moving_in_wrong_direction_changes_nothing(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        review, [result] = self.review()
        self.assertFalse(review.promote(result, result.keep[0]))
        self.assertFalse(review.demote(result, result.marked[0]))
        self.assertEqual(review.moved_count(), 0)

    def test_moving_back_is_no_manual_change(self):
        self.write("Title (USA).bin")
        review, [result] = self.review()
        entry = result.keep[0]
        review.demote(result, entry)
        self.assertEqual(review.moved_count(), 1)
        review.promote(result, entry)
        self.assertEqual(review.moved_count(), 0)

    def test_game_without_marked_file_is_hidden(self):
        self.write("Clear (USA).bin")
        review, [result] = self.review()
        self.assertFalse(review.is_visible(result))

    def test_problem_without_marked_file_is_hidden_and_not_counted(self):
        self.write_zip("Title (USA).zip", {"a.bin": b"one"})
        self.write_zip("Title [USA].zip", {"a.bin": b"two"})
        review, [result] = self.review()
        self.assertTrue(result.problems)
        self.assertFalse(review.is_visible(result))
        self.assertIn("Problematic: 0", review.status())
        self.assertTrue(review.is_visible(result, True))
        self.assertIn("Problematic: 1", review.status(True))

    def test_manual_changes_stay_visible(self):
        self.write("Clear (USA).bin")
        review, [clear] = self.review()
        self.assertFalse(review.is_visible(clear))
        review.demote(clear, clear.keep[0])
        self.assertTrue(review.is_visible(clear))

    def write_save_file_game(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title.cht", b"x" * 100)

    def test_confirmed_save_file_is_kept_but_no_longer_shown(self):
        self.write_save_file_game()
        review, [result] = self.review()
        keys = suspected_save_keys(review)
        self.assertEqual(keys, {rf.save_file_key(self.dir / "Title.cht"): 100})
        review.confirm_save_files(keys)
        self.assertEqual(self.names(result.keep), ["Title (USA).sfc", "Title.cht"])
        self.assertEqual(result.keep[1].notes, ["Status or save file, confirmed"])
        self.assertEqual(result.problems, [])
        self.assertFalse(review.is_visible(result))
        self.assertTrue(review.is_visible(result, True))
        self.assertTrue(review.nothing_to_do())
        self.assertEqual(suspected_save_keys(review), {})

    def test_save_file_with_changed_size_is_suspected_again(self):
        self.write_save_file_game()
        review, [result] = self.review()
        review.confirm_save_files({rf.save_file_key(self.dir / "Title.cht"): 99})
        self.assertIn("Suspected status or save file", result.problems)
        self.assertFalse(review.nothing_to_do())

    def test_confirmed_save_file_is_still_never_deleted(self):
        self.write_save_file_game()
        self.write("Title (Japan).sfc", b"x" * 1000)
        review, [result] = self.review()
        review.confirm_save_files(suspected_save_keys(review))
        self.assertEqual(rf.marked_paths(review.results), [self.dir / "Title (Japan).sfc"])

    def test_save_file_key_ignores_case_and_relative_paths_on_windows(self):
        key = rf.save_file_key(self.dir / "Title.cht")
        self.assertEqual(key, rf.save_file_key(Path(str(self.dir / "Title.cht"))))
        self.assertTrue(Path(key).is_absolute())

    def test_suspected_save_file_is_visible_in_every_view(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title.cht", b"x" * 100)
        review, [result] = self.review()
        self.assertEqual(result.marked, [])
        self.assertTrue(review.is_visible(result))
        self.assertFalse(review.is_visible(result, False, "", True))  # not in "removed completely"
        self.assertFalse(review.nothing_to_do())
        self.assertIn("Showing: 1 of 1 games", review.status())
        self.assertIn("Problematic: 1", review.status())
        self.assertIn("Discarded: 0 file(s)", review.status())

    def test_search_finds_text_anywhere_and_ignores_case(self):
        self.write("Super Mario (USA).bin")
        _, [result] = self.review()
        for pattern in ("mario", "MARIO", "(usa)", ".bin", "", "   "):
            self.assertTrue(rf.matches_search(result, pattern), pattern)
        self.assertFalse(rf.matches_search(result, "Zelda"))

    def test_search_knows_star_and_question_mark(self):
        self.write("Super Mario 2 (USA).bin")
        _, [result] = self.review()
        self.assertTrue(rf.matches_search(result, "*Mario*"))
        self.assertTrue(rf.matches_search(result, "Super*(USA)"))
        self.assertTrue(rf.matches_search(result, "Mario?2"))
        self.assertFalse(rf.matches_search(result, "Mario?3"))
        self.assertFalse(rf.matches_search(result, "Mario??2"))

    def test_search_treats_other_characters_literally(self):
        self.write("Title [!].bin")
        _, [result] = self.review()
        self.assertTrue(rf.matches_search(result, "[!]"))
        self.assertFalse(rf.matches_search(result, "[abc]"))
        self.assertFalse(rf.matches_search(result, "T.tle"))

    def test_search_in_quotation_marks_counts_exactly(self):
        self.write("Moby Dick (USA).bin")
        self.write("Mario by Mick (USA).bin")
        _, results = self.review()
        by, moby = sorted(results, key=lambda result: result.title)
        self.assertTrue(rf.matches_search(moby, " by "))  # without quotation marks the spaces do not count
        self.assertFalse(rf.matches_search(moby, '" by "'))
        self.assertTrue(rf.matches_search(by, '" by "'))
        self.assertTrue(rf.matches_search(by, '" BY "'))  # case still does not count
        self.assertTrue(rf.matches_search(by, '"Mario * Mick"'))  # * and ? still work
        self.assertTrue(rf.matches_search(moby, '""'))  # empty: everything
        self.assertFalse(rf.matches_search(moby, '"'))  # a single quotation mark is just a character

    def test_search_looks_at_every_file_of_the_game(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        _, [result] = self.review()
        self.assertTrue(rf.matches_search(result, "Japan"))
        self.assertTrue(rf.matches_search(result, "USA"))

    def test_search_narrows_the_view_and_the_status(self):
        self.write("One (USA).bin")
        self.write("One (Japan).bin")
        self.write("Two (USA).bin")
        self.write("Two (Japan).bin")
        review, results = self.review()
        one, two = results
        self.assertTrue(review.is_visible(one, False, "One"))
        self.assertFalse(review.is_visible(two, False, "One"))
        self.assertIn("Showing: 1 of 2 games", review.status(False, "One"))
        self.assertIn("Discarded: 2 file(s)", review.status(False, "One"))

    def test_search_also_hides_games_changed_by_hand(self):
        self.write("One (USA).bin")
        self.write("Two (USA).bin")
        review, results = self.review()
        one, two = results
        review.demote(one, one.keep[0])
        self.assertTrue(review.is_visible(one))
        self.assertTrue(review.is_visible(one, False, "One"))
        self.assertFalse(review.is_visible(one, False, "Two"))


class LanguageTests(RedundanzTestCase):
    @staticmethod
    def fields(text):
        import string

        return {name for _, name, _, _ in string.Formatter().parse(text) if name}

    def test_every_language_has_every_text_with_the_same_fields(self):
        english = translations.LANGUAGES["en"]
        self.assertEqual(set(translations.LANGUAGES), {"en", "de", "it", "es", "fr", "ja"})
        for language, texts in translations.LANGUAGES.items():
            self.assertEqual(set(texts), set(english), language)
            for key, text in texts.items():
                self.assertEqual(self.fields(text), self.fields(english[key]), f"{language} {key}")
                self.assertTrue(text, f"{language} {key}")

    def test_every_text_can_be_filled_in_every_language(self):
        for language in translations.LANGUAGES:
            translations.set_language(language)
            for key, text in translations.LANGUAGES[language].items():
                translations.tr(key, **{name: "1" for name in self.fields(text)})

    def test_unknown_language_is_refused(self):
        with self.assertRaises(ValueError):
            translations.set_language("xx")
        self.assertEqual(translations.current_language(), "en")

    def test_language_comes_from_the_configuration(self):
        path = self.dir.with_name(self.dir.name + "-config.json")
        self.addCleanup(path.unlink, missing_ok=True)
        self.assertEqual(rf.Config.load(None).language, "en")
        path.write_text('{"language": "ja"}', encoding="utf-8")
        self.assertEqual(rf.Config.load(path).language, "ja")
        path.write_text('{"language": "xx"}', encoding="utf-8")
        with self.assertRaises(ValueError) as error:
            rf.Config.load(path)
        self.assertIn("en, de, it, es, fr, ja", str(error.exception))
        # The text has a field called "key": It must not collide with the parameter of tr().
        path.write_text('{"part_tags": "Disc"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, 'Wrong type for "part_tags"'):
            rf.Config.load(path)

    def test_no_region_word_of_every_language_works(self):
        for word in translations.NO_REGION_WORDS:
            config = rf.Config(["USA", word, "Japan"], {}, [], [])
            self.assertEqual(config.rank([]), (1, 1), word)  # (place, best entry): both "none"
            self.assertFalse(config.is_region(config.canonical(word)), word)

    def test_rules_decide_the_same_in_every_language(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title (Japan).sfc", b"x" * 1000)
        self.write("Title.cht", b"x" * 100)
        self.write("Other (USA) (Beta 1).bin")
        self.write("Other (USA) (Beta 2).bin")
        self.write("Tie (USA).bin")
        self.write("Tie [USA].bin")
        decisions = {}
        for language in translations.LANGUAGES:
            translations.set_language(language)
            review = rf.Review(self.scan(), self.config)
            decisions[language] = [
                (self.names(result.keep), self.names(result.marked), len(result.problems)) for result in review.results
            ]
            review.confirm_save_files(suspected_save_keys(review))
            self.assertTrue(review.nothing_to_do() is False)
            self.assertEqual(suspected_save_keys(review), {}, language)
        self.assertEqual(len({str(value) for value in decisions.values()}), 1, decisions)

    def test_notes_and_problems_are_shown_in_the_chosen_language(self):
        translations.set_language("de")
        self.write("Title (USA) (Beta 1).bin")
        self.write("Title (USA) (Beta 2).bin")
        self.write("Save (USA).sfc", b"x" * 1000)
        self.write("Save.cht", b"x" * 100)
        save, other = self.scan()
        self.assertEqual(save.title, "Save")
        self.assertIn("Ältere Beta", other.marked[0].notes)
        self.assertIn("Verdacht auf Status- oder Spielstanddatei", save.problems)
        review = rf.Review([save], self.config)
        review.confirm_save_files(suspected_save_keys(review))
        self.assertEqual(save.keep[1].notes, ["Status- oder Spielstanddatei, bestätigt"])
        self.assertIn("Angezeigt: 0 von 1 Spielen", review.status())

    def test_format_kb_uses_the_separator_of_the_language(self):
        import rom_cleanup_workbench_window as window_module

        for language, expected in (
            ("en", "1,234 KB"), ("de", "1.234 KB"), ("it", "1.234 KB"),
            ("es", "1.234 KB"), ("fr", "1 234 Ko"), ("ja", "1,234 KB"),
        ):
            translations.set_language(language)
            self.assertEqual(window_module.format_kb(1234 * 1024), expected, language)

    def test_megabytes_use_the_separator_of_the_language(self):
        # Merkliste 124: "420,573 MB" read like a fraction in German.
        import workbench_export
        import workbench_golden

        size = 420573 * 1024 * 1024
        for language, expected, small in (
            ("en", "420,573 MB", "257 KB"), ("de", "420.573 MB", "257 KB"), ("it", "420.573 MB", "257 KB"),
            ("es", "420.573 MB", "257 KB"), ("fr", "420\u202f573 Mo", "257 Ko"), ("ja", "420,573 MB", "257 KB"),
        ):
            translations.set_language(language)
            for text in (workbench_golden.megabytes, workbench_export._megabytes):
                self.assertEqual((text(size), text(257 * 1024)), (expected, small), language)


class ConfigFileTests(RedundanzTestCase):
    def config_file(self, content=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "redundanz_config.json"
        if content is not None:
            path.write_text(content, encoding="utf-8")
        return rf.ConfigFile(path)

    def test_missing_file_shows_the_defaults(self):
        values = self.config_file().read()
        self.assertEqual(values, {
            "language": "en", "region_priority": ["USA", "Europe", "none", "Japan", "Beta"],
            "delete_tags": [], "prefer_zip": False, "prefer_played": False,
        })

    def test_write_keeps_other_entries_and_their_order(self):
        config = self.config_file(
            '{\n  "region_priority": ["USA"],\n  "region_aliases": {"Germany": ["DE"]},\n  "delete_tags": []\n}\n'
        )
        config.write("de", ["Germany", "Europe", "none"], ["Hack", "Hacks"])
        text = config.path.read_text(encoding="utf-8")
        self.assertEqual(text, (
            '{\n  "region_priority": ["Germany", "Europe", "none"],\n'
            '  "region_aliases": {\n    "Germany": ["DE"]\n  },\n'
            '  "delete_tags": ["Hack", "Hacks"],\n  "language": "de"\n}\n'
        ))
        loaded = rf.Config.load(config.path)
        self.assertEqual(loaded.region_aliases, {"Germany": ["DE"]})
        self.assertEqual(config.read()["region_priority"], ["Germany", "Europe", "none"])

    def test_write_saves_prefer_zip_and_none_leaves_it(self):
        config = self.config_file('{"prefer_zip": true}')
        self.assertTrue(config.read()["prefer_zip"])
        config.write("en", ["USA"], [])
        self.assertTrue(rf.Config.load(config.path).prefer_zip)
        config.write("en", ["USA"], [], False)
        self.assertFalse(rf.Config.load(config.path).prefer_zip)
        self.assertFalse(config.read()["prefer_zip"])

    def test_write_creates_a_missing_file(self):
        config = self.config_file()
        config.write("ja", ["Japan", "USA"], [])
        self.assertEqual(rf.Config.load(config.path).language, "ja")
        self.assertEqual(config.read()["delete_tags"], [])

    def test_write_drops_empty_entries_and_spaces(self):
        config = self.config_file()
        config.write("en", [" USA ", "", "Japan"], [" Hack ", " "])
        self.assertEqual(config.read()["region_priority"], ["USA", "Japan"])
        self.assertEqual(config.read()["delete_tags"], ["Hack"])

    def test_old_file_shows_its_low_priority_tags_in_the_list_and_saving_drops_them(self):
        old = ('{\n  "region_priority": ["Germany", "Europe", "USA", "none", "Japan"],\n'
               '  "delete_tags": [],\n  "low_priority_tags": ["Beta", "Proto", "Alpha"]\n}\n')
        config = self.config_file(old)
        values = config.read()
        self.assertEqual(values["region_priority"],
                         ["Germany", "Europe", "USA", "none", "Japan", "Beta", "Proto", "Alpha"])
        self.assertEqual(values["delete_tags"], [])  # the user's own value stays
        config.write("en", values["region_priority"], ["Hack", "Hacks"])
        text = config.path.read_text(encoding="utf-8")
        self.assertNotIn("low_priority_tags", text)
        self.assertIn('"region_priority": ["Germany", "Europe", "USA", "none", "Japan", "Beta", "Proto", "Alpha"]',
                      text)
        loaded = rf.Config.load(config.path)
        self.assertEqual(loaded.delete_tags, ["Hack", "Hacks"])
        self.assertEqual(loaded.region_priority,
                         ["Germany", "Europe", "USA", "none", "Japan", "Beta", "Proto", "Alpha"])

    def test_old_file_without_none_gets_none_before_the_keywords(self):
        config = self.config_file('{"region_priority": ["USA", "Europe"], "low_priority_tags": ["Beta"]}')
        self.assertEqual(config.read()["region_priority"], ["USA", "Europe", "none", "Beta"])

    def test_low_priority_tags_of_the_wrong_type_are_reported(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "c.json"
        path.write_text('{"low_priority_tags": "Beta"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, 'Wrong type for "low_priority_tags"'):
            rf.Config.load(path)

    def test_wrong_values_leave_the_file_unchanged(self):
        original = '{"region_priority": ["USA"], "language": "en"}'
        config = self.config_file(original)
        for language, regions, tags, message in (
            ("en", [], [], "at least one region"),
            ("en", [" "], [], "at least one region"),
            ("en", ["USA", "usa"], [], '"usa" appears more than once'),
            ("en", ["USA"], ["Beta", "beta"], '"beta" appears more than once'),
            ("xx", ["USA"], [], 'Unknown language "xx"'),
        ):
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                config.write(language, regions, tags)
            self.assertEqual(config.path.read_text(encoding="utf-8"), original)
        self.assertEqual(sorted(path.name for path in config.path.parent.iterdir()), ["redundanz_config.json"])

    def test_broken_file_is_neither_read_nor_overwritten(self):
        for content in ("{not json", "[1, 2]"):
            config = self.config_file(content)
            with self.subTest(content):
                with self.assertRaises(ValueError):
                    config.read()
                with self.assertRaises(ValueError):
                    config.write("en", ["USA"], [])
                self.assertEqual(config.path.read_text(encoding="utf-8"), content)


class ProgressTests(RedundanzTestCase):
    def test_scan_ignores_files_starting_with_gamelist(self):
        for name in ("gamelist.xml", "gamelist.xml.old", "GameList (USA).txt", "gamelist2 (Proto).bin"):
            self.write(name)
        self.write("Title (USA).bin")
        self.write("My gamelist (USA).bin")
        reports = []
        results = rf.scan_directory(self.dir, self.config, lambda done, total: reports.append((done, total)))
        self.assertEqual([result.title for result in results], ["My gamelist", "Title"])
        self.assertEqual(reports[-1], (2, 2))
        self.assertEqual(rf.marked_paths(results), [])

    def test_scan_ignores_names_starting_with_a_dot(self):
        for name in (".xxx", ".Title (Japan).bin", "._Title (USA).bin", ".DS_Store"):
            self.write(name)
        self.write("Title (USA).bin")
        self.write("Title.v1 (USA).bin")
        reports = []
        results = rf.scan_directory(self.dir, self.config, lambda done, total: reports.append((done, total)))
        self.assertEqual(
            sorted(entry.path.name for result in results for entry in result.keep + result.marked),
            ["Title (USA).bin", "Title.v1 (USA).bin"],
        )
        self.assertEqual(reports[-1], (2, 2))

    @unittest.skipUnless(hasattr(__import__("ctypes"), "windll"), "Windows only")
    def test_scan_ignores_files_with_the_windows_hidden_attribute(self):
        import ctypes

        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        hidden = self.dir / "Title (Japan).bin"
        self.assertTrue(ctypes.windll.kernel32.SetFileAttributesW(str(hidden), 0x2))
        self.addCleanup(ctypes.windll.kernel32.SetFileAttributesW, str(hidden), 0x80)
        results = rf.scan_directory(self.dir, self.config)
        self.assertEqual([self.names(result.keep) for result in results], [["Title (USA).bin"]])
        self.assertEqual(rf.marked_paths(results), [])

    def test_unreadable_attributes_do_not_hide_a_file(self):
        self.write("Title (USA).bin")
        with mock.patch.object(Path, "stat", side_effect=OSError("locked")):
            self.assertFalse(rf._is_hidden(self.dir / "Title (USA).bin"))

    def test_scan_reports_every_file_up_to_the_total(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        self.write("Another (USA).bin")
        reports = []
        rf.scan_directory(self.dir, self.config, lambda done, total: reports.append((done, total)))
        self.assertEqual(reports[0], (0, 3))
        self.assertEqual(reports[-1], (3, 3))
        self.assertEqual({total for _, total in reports}, {3})

    def test_empty_folder_reports_zero(self):
        reports = []
        rf.scan_directory(self.dir, self.config, lambda done, total: reports.append((done, total)))
        self.assertEqual(reports, [(0, 0)])


class ReviewWindowTests(RedundanzTestCase):
    def settings_file(self):
        """Outside the test folder, so that the file does not count as a game there."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        return Path(temp.name) / "settings.json"

    def open_window(self, settings_path=None, scope="marked"):
        """Most tests need the games with marks; scope=None uses the saved state."""
        try:
            import tkinter

            import rom_cleanup_workbench_window
            window = rom_cleanup_workbench_window.ReviewWindow(
                lambda _directory, _progress=None: rf.Review(self.scan(), self.config), self.dir,
                scope,
                settings_path or self.settings_file(),
            )
        except (ImportError, RuntimeError) as error:
            self.skipTest(f"No window possible: {error}")
        def close():
            with contextlib.suppress(tkinter.TclError):
                window.root.destroy()

        self.addCleanup(close)
        window.root.withdraw()
        window.analyze_now()
        return window

    def wait_for_analysis(self, window):
        deadline = time.monotonic() + 10
        while window._analysis is not None and time.monotonic() < deadline:
            window.root.update()
            time.sleep(0.01)
        self.assertIsNone(window._analysis)
        # Garbage collection may only run again once all threads have finished.
        for worker in list(window._workers):
            worker.join(10)
        window._enable_gc_when_idle()
        self.assertTrue(gc.isenabled())

    def row_of(self, window, name):
        return next(row for row, (_, entry) in window._files.items() if entry.path.name == name)

    def children_text(self, window, parent):
        return [window.tree.item(row, "text") for row in window.tree.get_children(parent)]

    def write_two_games(self):
        self.write("One (USA).bin")
        self.write("One (Japan).bin")
        self.write("Two (USA).bin")
        self.write("Two (Japan).bin")

    def search_for(self, window, pattern):
        window.search.set(pattern)
        window._apply_search()

    def test_search_filters_the_list_and_clearing_restores_it(self):
        self.write_two_games()
        window = self.open_window()
        self.search_for(window, "Two")
        self.assertEqual(self.children_text_of_games(window), ["Two"])
        self.assertIn("Showing: 1 of 2 games", window.status.get())
        self.search_for(window, "")
        self.assertEqual(self.children_text_of_games(window), ["One", "Two"])

    def children_text_of_games(self, window):
        return [text for text in self.children_text(window, "") if not text.startswith("─")]

    def test_search_without_hit_shows_an_empty_list(self):
        self.write_two_games()
        window = self.open_window()
        self.search_for(window, "Zelda")
        self.assertEqual(window.tree.get_children(), ())
        self.assertIn("Showing: 0 of 2 games", window.status.get())
        window.demote_selected()  # Must not fail, and there is nothing it could change.
        self.assertEqual(window.review.moved_count(), 0)

    def test_search_only_takes_effect_after_the_delay(self):
        self.write_two_games()
        window = self.open_window()
        window.search.set("Two")
        self.assertIsNotNone(window._search_job)
        self.assertEqual(self.children_text_of_games(window), ["One", "Two"])
        window.leave_search()
        self.assertIsNone(window._search_job)
        self.assertEqual(self.children_text_of_games(window), ["Two"])

    def test_search_selects_a_visible_file_so_d_cannot_hit_a_hidden_one(self):
        self.write_two_games()
        window = self.open_window()
        window.tree.selection_set(self.row_of(window, "One (USA).bin"))
        self.search_for(window, "Two")
        window.demote_selected()
        one, two = window.review.results
        self.assertEqual(window.review._moved_count([one]), 0)
        self.assertEqual(window.review._moved_count([two]), 1)

    def test_keys_of_the_window_do_not_reach_the_search_field(self):
        self.write_two_games()
        window = self.open_window()
        self.assertNotIn(str(window.root), window.search_entry.bindtags())

    def test_view_keeps_focus_in_search_field_while_typing(self):
        self.write_two_games()
        window = self.open_window()
        with mock.patch.object(window.root, "focus_get", return_value=window.search_entry), mock.patch.object(
            window.tree, "focus_set"
        ) as focus_set:
            self.search_for(window, "Two")
        focus_set.assert_not_called()

    def test_escape_in_search_field_clears_it(self):
        self.write_two_games()
        window = self.open_window()
        self.search_for(window, "Two")
        window.leave_search(clear=True)
        self.assertEqual(window.search.get(), "")
        self.assertEqual(self.children_text_of_games(window), ["One", "Two"])

    def test_search_stays_active_after_analyzing_again(self):
        self.write_two_games()
        window = self.open_window()
        self.search_for(window, "Two")
        window.analyze_now()
        self.assertEqual(self.children_text_of_games(window), ["Two"])

    def test_settings_keep_view_and_confirmed_files_side_by_side(self):
        import rom_cleanup_workbench_window

        path = self.settings_file()
        path.write_text(json.dumps({"confirmed_save_files": {"a": 1, "b": 2}}), encoding="utf-8")  # from 0.24
        rom_cleanup_workbench_window.save_scope(path, "all")
        self.assertEqual(rom_cleanup_workbench_window.load_scope(path), "all")
        self.assertEqual(rom_cleanup_workbench_window.load_confirmed_saves(path), {"a": 1, "b": 2})

    def test_broken_confirmed_entries_are_ignored(self):
        import rom_cleanup_workbench_window

        path = self.settings_file()
        for content, expected in (
            ('{"confirmed_save_files": []}', {}),
            ('{"confirmed_save_files": {"a": "1", "b": true, "c": 3}}', {"c": 3}),
            ("[", {}),
        ):
            path.write_text(content, encoding="utf-8")
            self.assertEqual(rom_cleanup_workbench_window.load_confirmed_saves(path), expected, content)

    def write_save_file_game_for_window(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title (Japan).sfc", b"x" * 1000)
        self.write("Title.cht", b"x" * 100)

    def test_window_shows_game_with_only_a_suspected_save_file(self):
        self.write("Title (USA).sfc", b"x" * 1000)
        self.write("Title.cht", b"x" * 100)
        window = self.open_window()
        self.assertEqual(window.tree.get_children(), ("g0",))
        self.assertEqual(window.nothing_label.place_info(), {})
        self.assertIn("Suspected status or save file", window.tree.set(self.row_of(window, "Title.cht"), "hint"))

    def test_format_kb_rounds_up_like_explorer(self):
        import rom_cleanup_workbench_window

        for size, expected in ((0, "0 KB"), (1, "1 KB"), (1024, "1 KB"), (1025, "2 KB"),
                               (1234 * 1024, "1,234 KB"), (None, "?")):
            self.assertEqual(rom_cleanup_workbench_window.format_kb(size), expected, size)

    def test_kept_and_marked_files_show_their_size(self):
        self.write("Title (USA).bin", b"x" * 3000)
        self.write("Title (Japan).bin", b"x" * 1000)
        window = self.open_window()
        keep = self.row_of(window, "Title (USA).bin")
        marked = self.row_of(window, "Title (Japan).bin")
        self.assertEqual(window.tree.set(keep, "size").strip(), "3 KB")
        self.assertEqual(window.tree.set(marked, "size").strip(), "1 KB")
        self.assertEqual(window.tree.set("g0", "size"), "")
        self.assertEqual(window.tree["displaycolumns"], ("size", "hint"))
        self.assertEqual(window.tree.heading("size", "text").strip(), "Size")

    def test_size_stays_with_the_file_after_moving_it(self):
        self.write("Title (USA).bin", b"x" * 3000)
        self.write("Title (Japan).bin", b"x" * 1000)
        window = self.open_window()
        row = self.row_of(window, "Title (USA).bin")
        window.tree.selection_set(row)
        window.demote_selected()
        self.assertEqual(window.tree.set(row, "size").strip(), "3 KB")
        self.assertIn("By hand: discard", window.tree.set(row, "hint"))

    def test_size_is_read_during_the_scan(self):
        self.write("Title (USA).bin", b"x" * 10)
        [result] = self.scan()
        with mock.patch.object(Path, "stat", side_effect=AssertionError("file read again")):
            self.assertEqual(result.keep[0].size(), 10)

    def test_size_column_grows_with_the_font(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        before = window.tree.column("size", "width")
        window.change_font_size(5)
        self.assertGreater(window.tree.column("size", "width"), before)

    def test_window_has_the_keys_of_the_terminal_version(self):
        window = self.open_window()
        for key in ("x", "X", "k", "K", "s", "S", "f", "F", "r", "R", "c", "C", "q", "Q", "1", "2", "3"):
            self.assertTrue(window.root.bind(f"<KeyPress-{key}>"), key)
        for sequence in ("<Return>", "<slash>", "<F5>", "<F1>", "<Escape>", "<Tab>", "<Shift-Tab>"):
            self.assertTrue(window.root.bind(sequence), sequence)
        # The old keys are gone, as in the terminal version (d now switches the overview's deep scan only;
        # p chooses a profile on the golden copy's page).
        for sequence in ("<Control-l>", "<Control-o>", "<Control-f>"):
            self.assertFalse(window.root.bind(sequence), sequence)

    def test_the_keys_exist_in_every_language(self):
        import workbench_keys

        for language in translations.LANGUAGES:
            translations.set_language(language)
            for context in ("list", "overview"):
                sections = workbench_keys.key_sections(context, window=True, collection=True)
                rows = [row for _title, section in sections for row in section]
                self.assertTrue(all(key and text and not text.startswith("keys.") for key, text in rows),
                                (language, context))
                self.assertTrue(workbench_keys.keys_title(context))
                short = [key for key, _text in workbench_keys.short_keys(context)]
                self.assertEqual(short[-1], "F1 / ?" if context == "list" else "F12")
                self.assertIn("F1 / ?", short)
            self.assertTrue(translations.tr("window.no_folder").endswith("(f)"), language)
        translations.set_language("de")
        rows = dict(row for _title, section in workbench_keys.key_sections("list", True, False) for row in section)
        self.assertEqual(rows["F12"], "Golden Copy aktualisieren")
        translations.set_language("en")

    def test_number_keys_choose_the_view(self):
        self.write_two_games()
        window = self.open_window()
        with mock.patch.object(window, "_scope_changed") as changed:
            window._choose_scope(2)
        self.assertEqual(window.scope.get(), "all")
        changed.assert_called_once()
        with mock.patch.object(window, "_list_locked", return_value=True):
            window._choose_scope(0)
        self.assertEqual(window.scope.get(), "all")

    def test_q_does_not_close_while_the_list_is_locked(self):
        window = self.open_window()
        with mock.patch.object(window, "close") as close, mock.patch.object(window, "_list_locked", return_value=True):
            window._quit_key()
        close.assert_not_called()
        with mock.patch.object(window, "close") as close:
            window._quit_key()
        close.assert_called_once()

    def test_c_shows_the_credits(self):
        window = self.open_window()
        self.assertTrue(window.root.bind("<KeyPress-c>"))
        with mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window.show_credits()
        title, message = info.call_args.args[:2]
        self.assertEqual(title, "Credits")
        self.assertTrue(message.startswith("Idea: M. Kärcher\nProgramming: Claude Code\nGame data and media on request: ScreenScraper.fr\n"))
        self.assertIn("Copyright (C) 2026 M. Kärcher", message)
        self.assertIn("GNU General Public License, version 3 or later", message)
        self.assertIn("no warranty", message)
        self.assertIn("on a copy of your own ROM collection", message)
        translations.set_language("de")
        self.assertEqual(translations.tr("credits.text"), "Idee: M. Kärcher\nProgrammierung: Claude Code\nSpieldaten und Medien auf Wunsch: ScreenScraper.fr")
        self.assertIn("Kopie der eigenen ROM-Sammlung", translations.tr("credits.license"))

    def test_license_file_and_notices_are_there(self):
        folder = Path(rf.__file__).parent
        license_text = (folder.parent / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("GNU GENERAL PUBLIC LICENSE", license_text)
        self.assertIn("Version 3, 29 June 2007", license_text)
        for path in folder.glob("*.py"):
            head = path.read_text(encoding="utf-8")[:1500]
            self.assertIn("Copyright (C) 2026 M. Kärcher", head, path.name)
            self.assertIn("either version 3 of the", head, path.name)
        self.assertIn("GNU General Public License", " ".join(rf.build_parser().format_help().split()))  # wraps

    def window_with_settings(self, content='{"language": "en", "region_priority": ["USA", "Japan"]}'):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "redundanz_config.json"
        path.write_text(content, encoding="utf-8")
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.config_file = rf.ConfigFile(path)
        return window

    def test_settings_button_is_shown_with_a_configuration_file(self):
        import rom_cleanup_workbench_window

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        window = rom_cleanup_workbench_window.ReviewWindow(
            lambda _directory, _progress=None: rf.Review(self.scan(), self.config), self.dir, "marked",
            self.settings_file(), config_file=rf.ConfigFile(Path(temp.name) / "c.json"),
        )
        self.addCleanup(window.root.destroy)
        window.root.withdraw()
        self.assertIn(window.settings_button, window.bottom_row.pack_slaves())
        plain = self.open_window()
        self.assertNotIn(plain.settings_button, plain.bottom_row.pack_slaves())
        plain.open_settings()  # Without a configuration file nothing opens.
        self.assertIsNone(plain.settings_panel)

    def test_settings_panel_shows_the_current_values(self):
        window = self.window_with_settings()
        window.open_settings()
        dialog = window.settings_panel
        self.assertEqual(dialog.language.get(), "English")
        self.assertEqual(dialog.region_list(), ["USA", "Japan"])
        self.assertEqual(dialog.tag_list(), [])  # the delete keywords; the file has none, nor do the defaults
        window.open_settings()  # Already open: nothing happens.
        self.assertIs(window.settings_panel, dialog)

    def test_settings_panel_moves_adds_and_removes_regions(self):
        window = self.window_with_settings()
        window.open_settings()
        dialog = window.settings_panel
        dialog.regions.selection_set(1)
        dialog.move(-1)
        self.assertEqual(dialog.region_list(), ["Japan", "USA"])
        dialog.move(-1)  # Already at the top: nothing changes.
        self.assertEqual(dialog.region_list(), ["Japan", "USA"])
        dialog.new_region.set(" Germany ")
        dialog.add()
        dialog.new_region.set("usa")
        dialog.add()  # Already there: selected instead of added twice.
        self.assertEqual(dialog.region_list(), ["Japan", "USA", "Germany"])
        self.assertEqual(dialog.regions.curselection(), (1,))
        dialog.remove()
        self.assertEqual(dialog.region_list(), ["Japan", "Germany"])
        self.assertEqual(dialog.new_region.get(), "")

    def test_saving_settings_writes_the_file_and_analyzes_again(self):
        window = self.window_with_settings()
        window.open_settings()
        dialog = window.settings_panel
        dialog.regions.selection_set(1)
        dialog.move(-1)
        dialog.tags.set("Hack, Hacks, Proto")
        with mock.patch.object(window, "start_analysis") as analysis, mock.patch(
            "rom_cleanup_workbench_window.messagebox.showinfo"
        ) as info:
            window.save_settings(dialog)
        analysis.assert_called_once()
        info.assert_not_called()  # The language stayed the same.
        self.assertIsNone(window.settings_panel)
        values = window.config_file.read()
        self.assertEqual(values["region_priority"], ["Japan", "USA"])
        self.assertEqual(values["delete_tags"], ["Hack", "Hacks", "Proto"])

    def test_settings_show_and_change_the_delete_keywords(self):
        window = self.window_with_settings(
            '{"language": "en", "region_priority": ["USA", "Japan", "none", "Beta"], "delete_tags": ["Hack"]}')
        window.open_settings()
        dialog = window.settings_panel
        self.assertEqual(dialog.tag_list(), ["Hack"])
        texts = [widget.cget("text") for widget in self._descendants(dialog.frame)
                 if widget.winfo_class() == "TLabel"]
        self.assertIn("Delete keywords (separated by commas; their files are discarded):", texts)
        self.assertIn("Priority (best first; extra info such as Beta after none):", texts)
        dialog.tags.set("Hack, Hacks")
        with mock.patch.object(window, "start_analysis") as analysis:
            window.save_settings(dialog)
        analysis.assert_called_once()  # a new delete keyword changes the rules: analyze again
        self.assertEqual(rf.Config.load(window.config_file.path).delete_tags, ["Hack", "Hacks"])

    def test_settings_switch_between_plain_file_and_zip_file(self):
        window = self.window_with_settings()
        window.open_settings()
        dialog = window.settings_panel
        self.assertFalse(dialog.prefers_zip())
        texts = [widget.cget("text") for widget in self._descendants(dialog.frame)
                 if widget.winfo_class() in ("TLabel", "TRadiobutton")]
        for text in ("Same game as a plain file and as a ZIP file:", "Keep the plain file", "Keep the ZIP file"):
            self.assertIn(text, texts)
        dialog.prefer_buttons[1].invoke()
        self.assertTrue(dialog.prefers_zip())
        with mock.patch.object(window, "start_analysis") as analysis:
            window.save_settings(dialog)
        analysis.assert_called_once()  # the switch changes the rules: analyze again
        self.assertTrue(rf.Config.load(window.config_file.path).prefer_zip)
        window.open_settings()
        self.assertTrue(window.settings_panel.prefers_zip())

    def test_label_of_the_priority_list_wraps_instead_of_being_cut(self):
        window = self.window_with_settings()
        window.open_settings()
        label = window.settings_panel.regions_label
        window.root.update()
        self.assertEqual(label.grid_info()["sticky"], "ew")
        self.assertGreater(int(str(label.cget("wraplength"))), 1)  # follows the width of its column
        self.assertLessEqual(label.winfo_reqwidth(), label.master.winfo_width())

    def test_settings_of_an_old_file_show_its_low_priority_tags_as_keywords(self):
        window = self.window_with_settings(
            '{"language": "en", "region_priority": ["USA", "none", "Japan"], "low_priority_tags": ["Beta"]}')
        window.open_settings()
        dialog = window.settings_panel
        self.assertEqual(dialog.region_list(), ["USA", "none", "Japan", "Beta"])
        self.assertEqual(dialog.tag_list(), [])  # the file has none: the defaults, which are empty

    def test_new_language_is_announced_for_the_next_start(self):
        window = self.window_with_settings()
        window.open_settings()
        dialog = window.settings_panel
        dialog.language.set("Italiano")
        with mock.patch.object(window, "start_analysis") as analysis, mock.patch(
            "rom_cleanup_workbench_window.messagebox.showinfo"
        ) as info:
            window.save_settings(dialog)
        self.assertEqual(window.config_file.read()["language"], "it")
        self.assertIn("next start", info.call_args.args[1])
        analysis.assert_not_called()  # Priority and tags are unchanged: nothing to analyze again.
        self.assertEqual(translations.current_language(), "en")  # The open window keeps its language.

    def test_saving_settings_asks_before_dropping_changes_by_hand(self):
        window = self.window_with_settings()
        window.tree.selection_set(self.row_of(window, "Title (USA).bin"))
        window.demote_selected()
        original = window.config_file.path.read_text(encoding="utf-8")
        window.open_settings()
        dialog = window.settings_panel
        dialog.regions.selection_set(1)
        dialog.move(-1)
        with mock.patch("rom_cleanup_workbench_window.messagebox.askyesno", return_value=False) as ask:
            window.save_settings(dialog)
        ask.assert_called_once()
        self.assertEqual(window.config_file.path.read_text(encoding="utf-8"), original)
        self.assertIs(window.settings_panel, dialog)
        self.assertEqual(window.review.moved_count(), 1)

    def test_wrong_settings_are_reported_and_the_dialog_stays_open(self):
        window = self.window_with_settings()
        window.open_settings()
        dialog = window.settings_panel
        dialog.regions.delete(0, "end")
        with mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
            window.save_settings(dialog)
        self.assertIn("at least one region", error.call_args.args[1])
        self.assertIs(window.settings_panel, dialog)

    def test_broken_configuration_is_not_opened_for_editing(self):
        window = self.window_with_settings("{not json")
        with mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
            window.open_settings()
        error.assert_called_once()
        self.assertIsNone(window.settings_panel)
        self.assertEqual(window.config_file.path.read_text(encoding="utf-8"), "{not json")
        self.assertTrue(window.list_frame.winfo_manager())  # The list stays in place.

    def no_system_popups(self):
        """Fails the test if a Windows popup would open instead of a question in the window."""
        import rom_cleanup_workbench_window as window_module

        stack = contextlib.ExitStack()
        for name in ("askyesno", "showinfo", "showwarning", "showerror"):
            stack.enter_context(mock.patch.object(
                window_module._system_messagebox, name, side_effect=AssertionError("Windows popup opened"),
            ))
        self.addCleanup(stack.close)

    def answer_soon(self, window, button, seen=None):
        """Presses a button of the question that is about to open, like a person would."""
        def press():
            frame = window._questions[-1][0] if window._questions else None
            # A question already answered is still listed until its wait ends: wait for the next one.
            if frame is None or getattr(frame, "answered_by_test", False):
                window.root.after(20, press)
                return
            frame.answered_by_test = True
            buttons = [w for w in self._descendants(frame) if w.winfo_class() == "TButton"]
            if seen is not None:
                seen.append({
                    "buttons": [b.cget("text") for b in buttons],
                    "texts": [w.cget("text") for w in self._descendants(frame) if w.winfo_class() == "TLabel"],
                    "locked": [w.instate(["disabled"]) for w in window._list_controls],
                    "placed": frame.winfo_manager() == "place" and frame.master is window.middle,
                })
            buttons[button].invoke()
        window.root.after(20, press)

    def test_question_appears_in_the_window_with_buttons_in_its_language(self):
        self.no_system_popups()
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        seen = []
        self.answer_soon(window, 1, seen)
        import rom_cleanup_workbench_window as window_module

        self.assertFalse(window_module.messagebox.askyesno("Title?", "Really?", parent=window.root))
        self.assertEqual(seen[0]["buttons"], ["Yes", "No"])
        self.assertIn("Really?", seen[0]["texts"])
        self.assertTrue(seen[0]["placed"])
        self.assertTrue(all(seen[0]["locked"]))
        self.assertFalse(window._questions)
        self.assertFalse(any(widget.instate(["disabled"]) for widget in window._list_controls))
        self.answer_soon(window, 0)
        self.assertTrue(window_module.messagebox.askyesno("Title?", "Really?", parent=window.root))

    def test_question_buttons_follow_the_language(self):
        self.no_system_popups()
        import rom_cleanup_workbench_window as window_module

        for language, expected in (("de", ["Ja", "Nein"]), ("it", ["Sì", "No"]), ("ja", ["はい", "いいえ"])):
            translations.set_language(language)
            window = self.open_window()
            seen = []
            self.answer_soon(window, 1, seen)
            window_module.messagebox.askyesno("?", "?", parent=window.root)
            self.assertEqual(seen[0]["buttons"], expected, language)
            window.root.destroy()

    def test_escape_and_the_window_close_answer_no(self):
        self.no_system_popups()
        window = self.open_window()
        import rom_cleanup_workbench_window as window_module

        window.root.after(50, window._on_escape)
        self.assertFalse(window_module.messagebox.askyesno("?", "?", parent=window.root, default="yes"))
        window.root.after(50, window.close)
        self.assertFalse(window_module.messagebox.askyesno("?", "?", parent=window.root, default="yes"))
        self.assertTrue(window.root.winfo_exists())

    def test_keys_of_the_list_do_nothing_while_a_question_is_open(self):
        self.no_system_popups()
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.selection_set(self.row_of(window, "Title (USA).bin"))
        import rom_cleanup_workbench_window as window_module

        def try_keys():
            window.demote_selected()
            window.confirm_delete()  # Must not open a second question.
            self.keys_tried = len(window._questions)
            window._answer(0)
        window.root.after(50, try_keys)
        window_module.messagebox.showinfo("Info", "Hello", parent=window.root)
        self.assertEqual(self.keys_tried, 1)
        self.assertEqual(window.review.moved_count(), 0)

    def test_f12_on_a_folder_on_its_own_says_in_the_window_that_it_needs_a_game_repository(self):
        self.no_system_popups()
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.analyze = mock.Mock(side_effect=AssertionError("analyzed again"))
        seen = []
        self.answer_soon(window, 0, seen)  # OK
        window.confirm_delete()
        self.assertIn("builds the golden copy of a game repository", " ".join(seen[0]["texts"]))
        self.assertEqual(sorted(path.name for path in self.dir.iterdir()), ["Title (Japan).bin", "Title (USA).bin"])
        self.assertFalse(window._questions)

    def test_settings_take_the_place_of_the_list_in_the_main_window(self):
        window = self.window_with_settings()
        window.toggle_settings()
        panel = window.settings_panel
        self.assertIs(panel.frame.master, window.middle)
        self.assertEqual(panel.frame.winfo_manager(), "pack")
        self.assertEqual(window.list_frame.winfo_manager(), "")
        self.assertFalse([child for child in window.root.winfo_children() if child.winfo_class() == "Toplevel"])
        window.toggle_settings()  # Settings... or Ctrl+E a second time: back to the list.
        self.assertIsNone(window.settings_panel)
        self.assertEqual(window.list_frame.winfo_manager(), "pack")
        self.assertEqual(window.tree.item("g0", "text"), "Title")

    def test_list_is_locked_while_the_settings_are_open(self):
        window = self.window_with_settings()
        window.tree.selection_set(self.row_of(window, "Title (USA).bin"))
        window.open_settings()
        self.assertTrue(all(widget.instate(["disabled"]) for widget in window._list_controls))
        self.assertFalse(window.settings_button.instate(["disabled"]))
        window.demote_selected()
        window.promote_selected()
        self.assertEqual(window.review.moved_count(), 0)
        with mock.patch("rom_cleanup_workbench_window.messagebox.askyesno") as ask, mock.patch.object(
            window, "start_analysis"
        ) as analysis:
            window.confirm_delete()
            window.reanalyze()
            window.choose_directory()
        ask.assert_not_called()
        analysis.assert_not_called()
        self.assertIsNone(window.folder_panel)
        self.assertIsNone(window._move_game(1))  # Tab moves between the fields instead.
        self.assertEqual(len(list(self.dir.iterdir())), 2)
        window.close_settings()
        self.assertFalse(any(widget.instate(["disabled"]) for widget in window._list_controls))

    def test_typing_in_the_settings_never_reaches_the_list(self):
        window = self.window_with_settings()
        window.open_settings()
        panel = window.settings_panel
        for widget in (panel.regions, *[w for w in self._descendants(panel.frame) if w.winfo_class() == "TEntry"]):
            self.assertNotIn(str(window.root), widget.bindtags())

    @staticmethod
    def _descendants(widget):
        for child in widget.winfo_children():
            yield child
            yield from ReviewWindowTests._descendants(child)

    def test_settings_make_a_low_window_tall_enough_and_closing_restores_the_minimum(self):
        window = self.window_with_settings()
        before = window.root.minsize()
        window.open_settings()
        window.root.update_idletasks()
        self.assertGreaterEqual(window.root.minsize()[1], min(window.root.winfo_reqheight(), window.root.winfo_screenheight()))
        window.close_settings()
        self.assertEqual(window.root.minsize(), before)

    def test_escape_closes_only_the_settings(self):
        window = self.window_with_settings()
        window.open_settings()
        with mock.patch.object(window, "close") as close:
            window.settings_panel.close()
        close.assert_not_called()
        self.assertIsNone(window.settings_panel)
        self.assertTrue(window.root.winfo_exists())

    def test_window_speaks_the_chosen_language(self):
        translations.set_language("de")
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        texts = [widget.cget("text") for widget in window.bottom_row.pack_slaves()]
        self.assertNotIn("Bereinigen...", texts)  # the golden copy is made in the overview
        self.assertIn("Dateinamen filtern:", texts)
        self.assertEqual(window.tree.heading("hint", "text"), "Hinweis")
        self.assertIn("Verworfen: 1 Datei(en)", window.status.get())
        self.assertTrue(window.folder.get().startswith("Ordner: "))

    def test_window_opens_in_every_language(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        for language in translations.LANGUAGES:
            with self.subTest(language):
                translations.set_language(language)
                window = self.open_window()
                self.assertEqual(window.tree.heading("#0", "text"), translations.tr("window.column.file"))
                self.assertEqual(window.tree.item("g0", "text"), "Title")
                window.root.destroy()

    def test_there_is_no_clean_up_button_and_no_close_button(self):
        window = self.open_window()
        texts = [widget.cget("text") for widget in window.bottom_row.pack_slaves() if widget.winfo_class() == "TButton"]
        self.assertNotIn("Clean up...", texts)  # Golden Copy... in the overview
        self.assertNotIn("Delete...", texts)
        self.assertNotIn("Close", texts)  # Esc or q close the window

    def test_chosen_view_shows_a_red_dot_in_a_visible_ring(self):
        window = self.open_window()
        from tkinter import ttk

        style = ttk.Style(window.root)
        self.assertEqual(style.lookup("TRadiobutton", "indicatorforeground"), "#e5383b")
        self.assertEqual(style.lookup("TRadiobutton", "indicatorbackground"), "#222222")
        self.assertEqual(style.lookup("TRadiobutton", "upperbordercolor"), "#888888")
        # The selected state must not paint over the dot with another background.
        self.assertEqual(style.lookup("TRadiobutton", "indicatorbackground", ("selected",)), "#222222")

    def test_radio_indicator_grows_with_the_font(self):
        window = self.open_window()
        from tkinter import ttk

        style = ttk.Style(window.root)
        before = int(style.lookup("TRadiobutton", "indicatorsize"))
        window.change_font_size(10)
        self.assertGreater(int(style.lookup("TRadiobutton", "indicatorsize")), before)

    def test_dark_mode_uses_black_background_and_white_text(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        from tkinter import ttk

        style = ttk.Style(window.root)
        self.assertEqual(style.lookup("Treeview", "background"), "#000000")
        self.assertEqual(style.lookup("Treeview", "foreground"), "#ffffff")
        self.assertEqual(str(window.root.cget("background")), "#000000")

    def test_font_is_lucida_sans_typewriter_11(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        from tkinter import font

        default = font.nametofont("TkDefaultFont", root=window.root)
        # The requested font instead of the actual one: It is not installed on every computer.
        self.assertEqual(default.cget("family"), "Lucida Sans Typewriter")
        self.assertEqual(default.cget("size"), 11)

    def test_font_size_changes_text_bold_rows_and_stays_in_limits(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        from tkinter import font, ttk

        default = font.nametofont("TkDefaultFont", root=window.root)
        height = ttk.Style(window.root).lookup("Treeview", "rowheight")
        window.change_font_size(3)
        self.assertEqual(default.cget("size"), 14)
        self.assertEqual(window.bold_font.cget("size"), 14)
        self.assertGreater(int(ttk.Style(window.root).lookup("Treeview", "rowheight")), int(height))
        window.change_font_size(100)
        self.assertEqual(default.cget("size"), 32)
        window.change_font_size(-100)
        self.assertEqual(default.cget("size"), 8)

    def test_mouse_wheel_direction_changes_size_and_stops_scrolling(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        up, down = mock.Mock(delta=120), mock.Mock(delta=-120)
        self.assertEqual(window._on_zoom(up), "break")
        self.assertEqual(window.font_size, 12)
        window._on_zoom(down)
        window._on_zoom(down)
        self.assertEqual(window.font_size, 10)

    def test_the_font_size_is_kept_and_the_keys_change_it(self):
        """Merkliste 115: Ctrl with + and -, Ctrl+0 for the usual size; the next start opens with the size chosen."""
        from workbench_state import load_font_size

        self.write("Title (USA).bin")
        window = self.open_window()
        for widget in (window.root, window.tree, window.search_entry):
            for key in ("plus", "minus", "KP_Add", "KP_Subtract", "Key-0"):
                self.assertTrue(widget.bind(f"<Control-{key}>"), key)
        usual = window.font_size
        self.assertEqual(window._zoom(4), "break")
        self.assertEqual(load_font_size(window.settings_path), usual + 4)
        again = type(window)(window.analyze, window.directory, "all", window.settings_path)
        self.addCleanup(again.root.destroy)
        self.assertEqual(again.font_size, usual + 4)
        self.assertEqual(again.bold_font.cget("size"), usual + 4)

    def test_demote_and_promote_move_the_rows(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        keep_row = self.row_of(window, "Title (USA).bin")
        mark_row = self.row_of(window, "Title (Japan).bin")

        window.tree.selection_set(keep_row)
        window.demote_selected()
        self.assertEqual(window.tree.parent(keep_row), "g0h")
        self.assertEqual(window.tree.selection(), (keep_row,))
        self.assertIn("By hand: discard", window.tree.item(keep_row, "values")[0])

        window.tree.selection_set(mark_row)
        window.promote_selected()
        self.assertEqual(window.tree.parent(mark_row), "g0k")
        self.assertEqual(self.children_text(window, "g0k")[0], "+ Title (Japan).bin")

    def test_kept_files_stand_under_their_own_heading(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        self.assertEqual(self.children_text(window, "g0"), ["Keep:", "Discarded:"])
        self.assertEqual(self.children_text(window, "g0k"), ["+ Title (USA).bin"])

    def test_heading_disappears_when_nothing_is_kept(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        self.assertEqual(self.children_text(window, "g0"), ["Keep:", "Discarded:"])
        window.tree.selection_set(self.row_of(window, "Title (USA).bin"))
        window.demote_selected()
        self.assertEqual(self.children_text(window, "g0"), ["Discarded:"])

    def test_several_rows_move_together(self):
        self.write("Title (USA) (Disc 1).bin")
        self.write("Title (USA) (Disc 2).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.selection_set(
            self.row_of(window, "Title (USA) (Disc 1).bin"), self.row_of(window, "Title (USA) (Disc 2).bin")
        )
        window.demote_selected()
        self.assertEqual(len(window.tree.get_children("g0h")), 3)

    def test_keys_on_game_rows_do_nothing(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.selection_set("g0")
        window.demote_selected()
        self.assertEqual(window.review.moved_count(), 0)

    def test_games_without_marked_file_are_not_listed(self):
        self.write("Other (USA).bin")
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        self.assertEqual(window.tree.get_children(), ("g1",))
        self.assertEqual(self.children_text(window, "g1k"), ["+ Title (USA).bin"])
        self.assertIn("Showing: 1 of 2 games", window.status.get())

    def test_show_all_is_off_by_default_and_shows_other_games(self):
        self.write("Other (USA).bin")
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        self.assertEqual(window.tree.get_children(), ("g1",))
        window.scope.set("all")
        window._show_all_groups()
        self.assertEqual(window.tree.get_children(), ("g0", "g1s", "g1"))
        self.assertIn("Showing: 2 of 2", window.status.get())
        self.assertFalse(window.settings_path.exists())

    def test_show_all_replaces_nothing_to_do(self):
        self.write("Other (USA).bin")
        window = self.open_window()
        self.assert_nothing_to_do(window)
        window.scope.set("all")
        window._show_all_groups()
        self.assertEqual(window.tree.get_children(), ("g0",))
        self.assertEqual(window.nothing_label.place_info(), {})
        self.assertIsNone(window._blink_job)
        window.scope.set("marked")
        window._show_all_groups()
        self.assert_nothing_to_do(window)

    def test_show_all_allows_demoting_and_keeps_the_game_visible(self):
        self.write("Other (USA).bin")
        window = self.open_window()
        window.scope.set("all")
        window._show_all_groups()
        row = self.row_of(window, "Other (USA).bin")
        window.tree.selection_set(row)
        window.demote_selected()
        self.assertEqual(window.tree.parent(row), "g0h")
        window.scope.set("marked")
        window._show_all_groups()
        self.assertEqual(window.tree.get_children(), ("g0",))

    def test_all_files_scope_shows_problems_without_marks(self):
        self.write("Other (USA).bin")
        self.write_zip("Zip (USA).zip", {"a.bin": b"one"})
        self.write_zip("Zip [USA].zip", {"a.bin": b"two"})
        window = self.open_window()
        window.scope.set("all")
        window._show_all_groups()
        self.assertEqual(window.tree.get_children(), ("g0", "g1s", "g1"))
        self.assertIn("Problematic: 1", window.status.get())

    def test_scope_is_offered_as_three_radio_buttons(self):
        window = self.open_window()
        radios = []

        def collect(widget):
            for child in widget.winfo_children():
                if child.winfo_class() == "TRadiobutton":
                    radios.append(child)
                collect(child)

        collect(window.root)
        self.assertEqual(
            [radio.cget("text") for radio in radios],
            ["Discarded alternatives", "Game not included", "All games"],
        )
        self.assertEqual(window.scope.get(), "marked")
        radios[2].invoke()
        self.assertEqual(window.scope.get(), "all")
        radios[1].invoke()
        self.assertEqual(window.scope.get(), "removed")
        radios[0].invoke()
        self.assertEqual(window.scope.get(), "marked")

    def test_each_scope_shows_its_games(self):
        self.write("Other (USA).bin")
        self.write("Clear (USA).bin")
        self.write("Clear (Japan).bin")
        self.write("Zelda (USA).nes", b"usa")
        self.write("Zelda (Japan).sfc", b"jap")
        window = self.open_window()
        titles = lambda: [window.tree.item(row, "text") for row in window.tree.get_children() if not row.endswith("s")]
        self.assertEqual(titles(), ["Clear", "Zelda"])
        window.scope.set("all")
        window._show_all_groups()
        self.assertEqual(titles(), ["Clear", "Other", "Zelda"])

    def test_the_view_removed_completely(self):
        self.config = replace(self.config, delete_tags=["Japan"])
        self.write("Clear (USA).bin")
        self.write("Clear (Japan).bin")
        self.write("Gone (Japan).bin")
        window = self.open_window(scope="removed")
        titles_of = lambda window: [window.tree.item(row, "text") for row in window.tree.get_children()
                                    if not row.endswith("s")]
        self.assertEqual(titles_of(window), ["Gone"])
        window._choose_scope(0)
        self.assertEqual(window.scope.get(), "marked")
        self.assertEqual(titles_of(window), ["Clear"])  # Gone has a view of its own

    def test_first_start_shows_the_marked_games_with_their_problems(self):
        self.write("Clear (USA).bin")
        self.write("Clear (Japan).bin")
        self.write("Zelda (USA).nes", b"usa")
        self.write("Zelda (Japan).sfc", b"jap")
        window = self.open_window(scope=None)
        self.assertEqual(window.scope.get(), "marked")
        self.assertEqual(window.tree.get_children(), ("g0", "g1s", "g1"))
        self.assertEqual(window.tree.set("g0", "hint"), "")
        self.assertEqual(window.tree.set("g1", "hint"), "Different file type than the kept file")
        self.assertIn("Discarded: 2", window.status.get())
        self.assertIn("Problematic: 1", window.status.get())

    def invoke_radio(self, window, label):
        def find(widget):
            for child in widget.winfo_children():
                if child.winfo_class() == "TRadiobutton" and child.cget("text") == label:
                    return child
                found = find(child)
                if found:
                    return found
            return None

        find(window.root).invoke()

    def test_chosen_scope_is_saved_and_used_by_the_next_window(self):
        self.write("Other (USA).bin")
        path = self.settings_file()
        window = self.open_window(settings_path=path, scope=None)
        self.invoke_radio(window, "All games")
        self.assertEqual(window.tree.get_children(), ("g0",))
        window.root.destroy()

        second = self.open_window(settings_path=path, scope=None)
        self.assertEqual(second.scope.get(), "all")
        self.assertEqual(second.tree.get_children(), ("g0",))
        self.invoke_radio(second, "Discarded alternatives")
        second.root.destroy()

        third = self.open_window(settings_path=path, scope=None)
        self.assertEqual(third.scope.get(), "marked")

    def test_scope_from_command_line_is_not_saved_and_wins(self):
        path = self.settings_file()
        path.write_text('{"scope": "all"}', encoding="utf-8")
        window = self.open_window(settings_path=path)
        self.assertEqual(window.scope.get(), "marked")
        self.assertEqual(path.read_text(encoding="utf-8"), '{"scope": "all"}')

    def test_failed_save_keeps_the_choice_and_reports(self):
        self.write("Other (USA).bin")
        window = self.open_window()
        with mock.patch("rom_cleanup_workbench_window.save_scope", side_effect=PermissionError("locked")), mock.patch(
            "rom_cleanup_workbench_window.messagebox.showerror"
        ) as error:
            self.invoke_radio(window, "All games")
        self.assertIn("locked", error.call_args.args[1])
        self.assertEqual(window.scope.get(), "all")
        self.assertEqual(window.tree.get_children(), ("g0",))

    def test_faulty_or_old_settings_file_means_default(self):
        import rom_cleanup_workbench_window

        path = self.settings_file()
        for content in ("{not json", "[true]", '{"scope": "nonsense"}', '{"scope": 1}', '{"old_key": true}',
                        '{"scope": "problems"}'):  # the view "To check" is gone (2026-11-29)
            path.write_text(content, encoding="utf-8")
            self.assertEqual(rom_cleanup_workbench_window.load_scope(path), "marked", content)
        self.assertEqual(rom_cleanup_workbench_window.load_scope(path.with_name("missing.json")), "marked")

    def write_three_games(self):
        for game in ("Alpha", "Beta", "Gamma"):
            self.write(f"{game} (USA).bin")
            self.write(f"{game} (Japan).bin")

    def test_title_has_no_constant_text(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        self.assertEqual(window.tree.item("g0", "text"), "Title")

    def test_kept_files_are_bold_and_marked_files_normal(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        self.assertEqual(str(window.tree.tag_configure("keep", "font")), str(window.bold_font))
        self.assertIn("keep", window.tree.item(self.row_of(window, "Title (USA).bin"), "tags"))
        marked = window.tree.item(self.row_of(window, "Title (Japan).bin"), "tags")
        self.assertIn("marked", marked)
        self.assertEqual(window.tree.tag_configure("marked", "font"), "")

    def test_games_are_separated_and_every_second_is_striped(self):
        self.write_three_games()
        window = self.open_window()
        self.assertEqual(window.tree.get_children(), ("g0", "g1s", "g1", "g2s", "g2"))
        self.assertIn("separator", window.tree.item("g1s", "tags"))
        self.assertNotIn("striped", window.tree.item("g0", "tags"))
        self.assertIn("striped", window.tree.item("g1", "tags"))
        self.assertNotIn("striped", window.tree.item("g2", "tags"))
        self.assertIn("striped", window.tree.item(self.row_of(window, "Beta (Japan).bin"), "tags"))
        self.assertIn("striped", window.tree.item("g1h", "tags"))

    def test_stripes_follow_the_visible_games(self):
        self.write("Clear (USA).bin")
        self.write("Problem A (USA).zip", b"not a zip")
        self.write("Problem B (USA).zip", b"not a zip")
        window = self.open_window(scope="removed")  # nothing of the problems remains
        self.assertEqual(window.tree.get_children(), ("g1", "g2s", "g2"))
        self.assertIn("striped", window.tree.item("g2", "tags"))

    def test_stripe_survives_moving_a_file(self):
        self.write_three_games()
        window = self.open_window()
        row = self.row_of(window, "Beta (USA).bin")
        window.tree.selection_set(row)
        window.demote_selected()
        self.assertEqual(set(window.tree.item(row, "tags")), {"marked", "moved", "striped"})

    def test_arrow_keys_skip_separators(self):
        self.write_three_games()
        window = self.open_window()
        last_of_first_game = self.row_of(window, "Alpha (Japan).bin")
        window.tree.focus(last_of_first_game)
        window.tree.selection_set(last_of_first_game)
        window._move_cursor(1, False)
        self.assertEqual(window.tree.selection(), ("g1",))
        window._move_cursor(-1, False)
        self.assertEqual(window.tree.selection(), (last_of_first_game,))

    def test_arrow_keys_stop_at_both_ends(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.focus("g0")
        window.tree.selection_set("g0")
        window._move_cursor(-1, False)
        self.assertEqual(window.tree.selection(), ("g0",))
        row = self.row_of(window, "Title (Japan).bin")
        window.tree.focus(row)
        window.tree.selection_set(row)
        window._move_cursor(1, False)
        self.assertEqual(window.tree.selection(), (row,))

    def test_tab_moves_between_games(self):
        self.write_three_games()
        window = self.open_window()
        alpha = self.row_of(window, "Alpha (USA).bin")
        beta = self.row_of(window, "Beta (USA).bin")
        gamma = self.row_of(window, "Gamma (USA).bin")
        self.assertEqual(window.tree.selection(), (alpha,))
        window._move_game(1)
        self.assertEqual(window.tree.selection(), (beta,))
        self.assertEqual(window.tree.focus(), beta)
        window._move_game(1)
        self.assertEqual(window.tree.selection(), (gamma,))
        window._move_game(-1)
        self.assertEqual(window.tree.selection(), (beta,))

    def test_tab_stops_at_both_ends(self):
        self.write_three_games()
        window = self.open_window()
        alpha = self.row_of(window, "Alpha (USA).bin")
        window._move_game(-1)
        self.assertEqual(window.tree.selection(), (alpha,))
        window._move_game(1)
        window._move_game(1)
        gamma = self.row_of(window, "Gamma (USA).bin")
        window._move_game(1)
        self.assertEqual(window.tree.selection(), (gamma,))

    def test_tab_works_from_any_row_of_a_game(self):
        self.write_three_games()
        window = self.open_window()
        for row in ("g0", "g0k", "g0h", self.row_of(window, "Alpha (Japan).bin")):
            window.tree.focus(row)
            window.tree.selection_set(row)
            window._move_game(1)
            self.assertEqual(window.tree.selection(), (self.row_of(window, "Beta (USA).bin"),), row)

    def test_tab_collapses_multiple_selection(self):
        self.write_three_games()
        window = self.open_window()
        window._move_cursor(1, True)
        window._move_game(1)
        self.assertEqual(window.tree.selection(), (self.row_of(window, "Beta (USA).bin"),))

    def test_tab_with_nothing_to_do_changes_nothing(self):
        window = self.open_window()
        self.assertEqual(window._move_game(1), "break")
        self.assertEqual(window.tree.selection(), ())

    def test_shift_arrow_extends_and_shrinks_selection(self):
        self.write("Title (USA) (Disc 1).bin")
        self.write("Title (USA) (Disc 2).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        first = self.row_of(window, "Title (USA) (Disc 1).bin")
        second = self.row_of(window, "Title (USA) (Disc 2).bin")
        window.tree.focus(first)
        window.tree.selection_set(first)
        window._move_cursor(1, True)
        self.assertEqual(set(window.tree.selection()), {first, second})
        window._move_cursor(-1, True)
        self.assertEqual(window.tree.selection(), (first,))

    def test_separator_cannot_stay_selected(self):
        self.write_three_games()
        window = self.open_window()
        window.tree.selection_set("g1s")
        window._drop_separators_from_selection()
        self.assertEqual(window.tree.selection(), ())

    def assert_nothing_to_do(self, window):
        self.assertEqual(window.tree.get_children(), ())
        self.assertEqual(window.status.get(), "Analysis finished: Nothing to do")
        self.assertEqual(window.nothing_label.cget("text"), "Nothing to do.")
        self.assertEqual(window.nothing_label.place_info()["relx"], "0.5")
        self.assertEqual(window.nothing_label.place_info()["rely"], "0.5")
        self.assertIsNotNone(window._blink_job)

    def test_folder_without_marked_files_shows_only_nothing_to_do(self):
        self.write("Alpha (USA).bin")
        self.write("Beta (USA).bin")
        window = self.open_window()
        self.assert_nothing_to_do(window)
        window.scope.set("removed")
        window._show_all_groups()
        self.assert_nothing_to_do(window)

    def test_empty_folder_shows_nothing_to_do(self):
        self.assert_nothing_to_do(self.open_window())

    def test_nothing_to_do_blinks(self):
        window = self.open_window()
        self.assertEqual(str(window.nothing_label.cget("foreground")), "#ffffff")
        window._blink(visible=False)
        self.assertEqual(str(window.nothing_label.cget("foreground")), "#000000")
        window._blink(visible=True)
        self.assertEqual(str(window.nothing_label.cget("foreground")), "#ffffff")

    def test_nothing_to_do_disappears_with_new_results(self):
        window = self.open_window()
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window.analyze_now()
        self.assertEqual(window.nothing_label.place_info(), {})
        self.assertIsNone(window._blink_job)
        self.assertEqual(window.tree.get_children(), ("g0",))

    def test_nothing_to_do_grows_with_the_font(self):
        window = self.open_window()
        window.change_font_size(1)
        self.assertEqual(window.nothing_font.cget("size"), 36)

    def test_promoting_last_marked_file_keeps_the_list(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.selection_set(self.row_of(window, "Title (Japan).bin"))
        window.promote_selected()
        self.assertEqual(window.tree.get_children(), ("g0",))
        self.assertIn("Discarded: 0", window.status.get())

    def test_close_after_changes_asks_first(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.selection_set(self.row_of(window, "Title (USA).bin"))
        window.demote_selected()
        with mock.patch("rom_cleanup_workbench_window.messagebox.askyesno", return_value=False) as ask:
            window.close()
        ask.assert_called_once()
        self.assertTrue(window.root.winfo_exists())
        self.assertEqual(len(list(self.dir.iterdir())), 2)

    def test_window_shows_folder_and_platform(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        self.assertIn(str(self.dir), window.folder.get())
        self.assertEqual(window.info.get(), self.dir.name)  # "Platform: <folder name>", no priority any more
        self.assertEqual(window.platform_label.cget("text"), "Platform:")
        self.assertTrue(window.platform_label.winfo_manager())
        self.assertEqual(str(window.platform_label.cget("foreground")), "#3fb950")

    def test_folder_is_right_aligned_in_the_green_title_row(self):
        window = self.open_window()
        self.assertEqual(window.folder_label.master, window.title_row)
        self.assertEqual(window.folder_label.pack_info()["side"], "right")
        self.assertEqual(str(window.folder_label.cget("style")), "Highlight.TLabel")

    def test_filter_is_left_aligned_in_the_bottom_row(self):
        window = self.open_window()
        bottom = window.search_entry.master
        from_bottom = [widget for widget in window.root.pack_slaves() if widget.pack_info()["side"] == "bottom"]
        self.assertEqual(from_bottom[0], bottom)  # The first row packed from the bottom is the lowest.
        lefts = [widget for widget in bottom.pack_slaves() if widget.pack_info()["side"] == "left"]
        self.assertEqual(lefts[-1], window.search_entry)
        self.assertEqual(lefts[0].cget("text"), "Filter file names:")

    def test_maximized_under_a_hiding_taskbar_the_bottom_row_keeps_clear_of_it(self):
        import rom_cleanup_workbench_window as module

        window = self.open_window()
        window.root.update()
        bottom = window.root.winfo_rooty() + window.root.winfo_height()
        with mock.patch.object(module, "_hidden_taskbar_top", return_value=bottom - 48),                 mock.patch.object(window.root, "state", return_value="zoomed"):
            window._leave_room_for_taskbar()
        self.assertEqual([int(str(value)) for value in window.bottom_row.cget("padding")], [8, 8, 8, 56])
        with mock.patch.object(window.root, "state", return_value="normal"):
            window._leave_room_for_taskbar()  # not maximized: the usual room again
        self.assertEqual([int(str(value)) for value in window.bottom_row.cget("padding")], [8, 8, 8, 8])

    def test_minimum_width_grows_with_the_font_so_the_filter_stays_usable(self):
        window = self.open_window()
        before = window.root.minsize()[0]
        window.change_font_size(8)
        window.root.update_idletasks()
        self.assertGreater(window.root.minsize()[0], before)
        self.assertGreaterEqual(window.root.minsize()[0], window.bottom_row.winfo_reqwidth())

    def test_background_analysis_fills_the_list(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.start_analysis()
        self.assertEqual(window.tree.get_children(), ())
        self.assertIn("Analyzing", window.status.get())
        self.wait_for_analysis(window)
        self.assertEqual(window.tree.get_children(), ("g0",))

    def test_progress_is_shown_during_analysis(self):
        window = self.open_window()
        release = threading.Event()

        def slow_analysis(_directory, progress):
            progress(3, 10)
            release.wait(10)
            return rf.Review([], self.config)

        window.analyze = slow_analysis
        window.start_analysis()
        deadline = time.monotonic() + 10
        while "3 of 10" not in window.status.get() and time.monotonic() < deadline:
            window.root.update()
            time.sleep(0.01)
        release.set()
        self.assertEqual(window.status.get(), "Analyzing: 3 of 10 files")
        self.assertEqual(window.bottom_progress.place_info()["in"], window.status_label)  # in the green row (Merkliste 137)
        self.assertEqual(float(window.bottom_progress.cget("value")), 3)
        self.assertEqual(float(window.bottom_progress.cget("maximum")), 10)
        self.wait_for_analysis(window)
        self.assertEqual(window.status.get(), "Analysis finished: Nothing to do")
        self.assertEqual(window.bottom_progress.place_info(), {})

    def test_progress_bar_is_hidden_without_analysis(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        self.assertEqual(window.bottom_progress.place_info(), {})

    def test_progress_bar_starts_empty_on_every_analysis(self):
        window = self.open_window()
        window.bottom_progress.configure(value=5, maximum=5)
        window.start_analysis()
        self.assertEqual(float(window.bottom_progress.cget("value")), 0)
        self.wait_for_analysis(window)

    def test_progress_bar_disappears_after_error(self):
        window = self.open_window()
        window.analyze = mock.Mock(side_effect=ValueError("broken"))
        with mock.patch("rom_cleanup_workbench_window.messagebox.showerror"):
            window.start_analysis()
            self.assertNotEqual(window.bottom_progress.place_info(), {})
            self.wait_for_analysis(window)
        self.assertEqual(window.bottom_progress.place_info(), {})

    def test_title_and_status_rows_are_green(self):
        window = self.open_window()
        from tkinter import ttk

        self.assertEqual(window.title_label.cget("text"), "Rom Cleanup Workbench")
        self.assertEqual(ttk.Style(window.root).lookup("Highlight.TLabel", "background"), "#1a7f37")
        self.assertEqual(str(window.title_label.cget("style")), "Highlight.TLabel")
        self.assertEqual(window.root.pack_slaves()[0], window.title_row)
        self.assertEqual(str(window.status_label.cget("style")), "Highlight.TLabel")

    def test_analysis_error_is_shown_in_the_window(self):
        window = self.open_window()
        window.analyze = mock.Mock(side_effect=ValueError("Configuration unreadable: broken"))
        with mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
            window.start_analysis()
            self.wait_for_analysis(window)
        self.assertIn("broken", error.call_args.args[1])
        self.assertIn("broken", window.status.get())
        self.assertIsNone(window.review)

    def test_keys_without_analysis_do_nothing(self):
        window = self.open_window()
        window.review = None
        window.demote_selected()
        window.promote_selected()
        window.confirm_delete()
        window._show_all_groups()

    def test_reanalyze_keeps_changes_when_declined(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.selection_set(self.row_of(window, "Title (USA).bin"))
        window.demote_selected()
        with mock.patch("rom_cleanup_workbench_window.messagebox.askyesno", return_value=False):
            window.reanalyze()
        self.assertIsNone(window._analysis)
        self.assertEqual(window.review.moved_count(), 1)

    def test_chosen_folder_is_analyzed(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        with tempfile.TemporaryDirectory() as other:
            (Path(other) / "Another (USA).bin").write_bytes(b"x")
            (Path(other) / "Another (Japan).bin").write_bytes(b"y")
            window.analyze = lambda directory, _progress=None: rf.Review(
                rf.scan_directory(directory, self.config), self.config
            )
            self.choose_in_window(window, other)
            self.wait_for_analysis(window)
            self.assertEqual(window.tree.item("g0", "text"), "Another")
            self.assertIn(other, window.folder.get())

    def slow_folder_analysis(self, other):
        """The test folder hangs until release is set; the other folder finishes at once."""
        release = threading.Event()
        replaced = []

        def analyze(directory, progress=None):
            if str(directory) == str(other):
                return rf.Review(rf.scan_directory(Path(other), self.config), self.config)
            progress(1, 2)
            release.wait(10)
            try:
                progress(2, 2)
            except Exception as error:
                replaced.append(type(error).__name__)
                raise
            return rf.Review([], self.config)

        return analyze, release, replaced

    def test_folder_can_be_changed_during_analysis(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        with tempfile.TemporaryDirectory() as other:
            (Path(other) / "Another (USA).bin").write_bytes(b"x")
            (Path(other) / "Another (Japan).bin").write_bytes(b"y")
            window.analyze, release, replaced = self.slow_folder_analysis(other)
            window.start_analysis()
            first = window._workers[-1]
            self.choose_in_window(window, other)
            deadline = time.monotonic() + 10
            while window._analysis is not None and time.monotonic() < deadline:
                window.root.update()
                time.sleep(0.01)
            self.assertEqual(window.tree.item("g0", "text"), "Another")
            self.assertFalse(gc.isenabled(), "The replaced analysis is still running")

            release.set()
            first.join(10)
            self.assertEqual(replaced, ["_AnalysisReplaced"])
            self.wait_for_analysis(window)
            window.root.update()
            self.assertEqual(window.tree.item("g0", "text"), "Another")
            self.assertIn(other, window.folder.get())

    def test_reanalyze_during_analysis_starts_over(self):
        window = self.open_window()
        release = threading.Event()
        window.analyze = lambda _directory, _progress=None: release.wait(10) and rf.Review([], self.config)
        window.start_analysis()
        first = window._analysis
        window.reanalyze()
        self.assertIsNot(window._analysis, first)
        release.set()
        self.wait_for_analysis(window)

    def test_old_result_cannot_overwrite_the_new_analysis(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        old = queue.Queue()
        old.put((rf.Review([], self.config), None))
        window._poll_analysis(old)
        self.assertIsNotNone(window.review)
        self.assertEqual(len(window.review.results), 1)

    def test_cancelled_folder_choice_changes_nothing(self):
        self.write("Title (USA).bin")
        window = self.open_window()
        window.choose_directory()
        window.folder_panel.close()  # Cancel or Esc
        self.assertIsNone(window.folder_panel)
        self.assertEqual(window.directory, self.dir)
        self.assertIsNone(window._analysis)
        self.assertEqual(window.list_frame.winfo_manager(), "pack")

    def choose_in_window(self, window, folder):
        """Chooses a folder in the folder choice of the window, as a person would."""
        window.choose_directory()
        panel = window.folder_panel
        panel.reveal(Path(folder))
        self.assertEqual(os.path.normcase(panel.path.get()), os.path.normcase(str(Path(folder))))
        panel.choose()
        self.assertIsNone(window.folder_panel)

    def test_folder_choice_appears_in_the_window_and_opens_at_the_current_folder(self):
        self.no_system_popups()
        (self.dir / "Sub B").mkdir()
        (self.dir / "sub a").mkdir()
        (self.dir / ".hidden").mkdir()
        window = self.open_window()
        window.choose_directory()
        panel = window.folder_panel
        self.assertIs(panel.frame.master, window.middle)
        self.assertEqual(window.list_frame.winfo_manager(), "")
        self.assertFalse([child for child in window.root.winfo_children() if child.winfo_class() == "Toplevel"])
        self.assertEqual(os.path.normcase(panel.path.get()), os.path.normcase(str(self.dir)))
        key = panel.tree.selection()[0]
        self.assertTrue(panel.tree.item(key, "open"))
        self.assertEqual([panel.tree.item(child, "text") for child in panel.tree.get_children(key)], ["sub a", "Sub B"])
        self.assertTrue(all(widget.instate(["disabled"]) for widget in window._list_controls))
        self.assertTrue(window.settings_button.instate(["disabled"]))

    def test_folder_choice_takes_a_typed_path_and_refuses_a_missing_one(self):
        self.no_system_popups()
        window = self.open_window()
        with tempfile.TemporaryDirectory() as other:
            window.choose_directory()
            panel = window.folder_panel
            panel.path.set(str(Path(other) / "missing"))
            with mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
                panel.choose()
            self.assertIn("missing", error.call_args.args[1])
            self.assertIs(window.folder_panel, panel)
            panel.path.set(f'"{other}"')  # Pasted with quotes, as Explorer copies a path.
            with mock.patch.object(window, "start_analysis") as analysis:
                panel.choose()
            analysis.assert_called_once()
            self.assertEqual(window.directory, Path(other))

    def test_kept_files_are_green_and_marked_files_red(self):
        import rom_cleanup_workbench_window as window_module
        self.write("Title (USA).bin", b"usa")
        self.write("Title (Japan).bin", b"jap")
        window = self.open_window()
        self.assertEqual(str(window.tree.tag_configure("keep", "foreground")), window_module._KEEP_TEXT)
        self.assertEqual(str(window.tree.tag_configure("marked", "foreground")), window_module._MARKED_TEXT)
        rows = [row for row in window._file_ids.values() if window.tree.exists(row)]
        self.assertTrue(rows)
        for row in rows:
            tags = window.tree.item(row, "tags")
            self.assertTrue("keep" in tags or "marked" in tags, tags)

    def test_double_click_chooses_the_folder(self):
        self.no_system_popups()
        (self.dir / "More").mkdir()
        window = self.open_window()
        window.choose_directory()
        panel = window.folder_panel
        key = panel._key(self.dir / "More")
        panel.tree.see(key)
        for _ in range(100):  # until the tree is drawn (under WSLg this takes a moment)
            window.root.update()
            if panel.tree.bbox(key):
                break
            time.sleep(0.02)
        else:
            self.skipTest("The folder tree was not drawn")
        x, y, width, height = panel.tree.bbox(key)
        event = mock.Mock(x=x + width - 5, y=y + height // 2)
        with mock.patch.object(window, "start_analysis") as analysis:
            self.assertEqual(panel._choose_clicked(event), "break")
        analysis.assert_called_once()
        self.assertEqual(window.directory, self.dir / "More")
        self.assertIsNone(window.folder_panel)

    def test_double_click_on_empty_space_chooses_nothing(self):
        window = self.open_window()
        window.choose_directory()
        panel = window.folder_panel
        tree = panel.tree
        # Only the drives, so that there is empty space below them, however many folders %TEMP% holds
        # (the folder choice opens there, and a full Temp folder once filled 10000 pixels with rows).
        for top in tree.get_children(""):
            tree.item(top, open=False)
        window.root.update_idletasks()
        last = tree.get_children("")[-1]
        tree.see(last)
        window.root.update_idletasks()
        x, y, width, height = tree.bbox(last)
        below = y + height + 5
        self.assertLess(below, tree.winfo_height())
        self.assertEqual(tree.identify_row(below), "")
        with mock.patch.object(window, "start_analysis") as analysis:
            self.assertIsNone(panel._choose_clicked(mock.Mock(x=5, y=below)))
        analysis.assert_not_called()
        self.assertIs(window.folder_panel, panel)

    def test_folders_are_read_only_when_opened(self):
        (self.dir / "Outer").mkdir()
        (self.dir / "Outer" / "Inner").mkdir()
        window = self.open_window()
        window.choose_directory()
        panel = window.folder_panel
        outer = panel._key(self.dir / "Outer")
        self.assertEqual(panel.tree.get_children(outer), (outer + panel._PLACEHOLDER,))
        panel._load(outer)
        self.assertEqual([panel.tree.item(child, "text") for child in panel.tree.get_children(outer)], ["Inner"])

    def test_keys_of_the_list_do_nothing_while_choosing_a_folder(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.selection_set(self.row_of(window, "Title (USA).bin"))
        window.choose_directory()
        window.demote_selected()
        window.toggle_settings()
        self.assertEqual(window.review.moved_count(), 0)
        self.assertIsNone(window.settings_panel)
        for widget in (window.folder_panel.entry, window.folder_panel.tree):
            self.assertNotIn(str(window.root), widget.bindtags())
        window._on_escape()
        self.assertIsNone(window.folder_panel)
        self.assertTrue(window.root.winfo_exists())

    def test_nothing_to_do_ignores_keys_and_deletes_nothing(self):
        self.write("Alpha (USA).bin")
        window = self.open_window()
        window.demote_selected()
        window.promote_selected()
        with mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window.confirm_delete()
        info.assert_called_once()
        self.assertEqual(window.review.moved_count(), 0)
        self.assertEqual(len(list(self.dir.iterdir())), 1)

    def test_closing_with_changes_deletes_nothing(self):
        self.write("Title (USA).bin")
        self.write("Title (Japan).bin")
        window = self.open_window()
        window.tree.selection_set(self.row_of(window, "Title (USA).bin"))
        window.demote_selected()
        with mock.patch("rom_cleanup_workbench_window.messagebox.askyesno", return_value=True):
            window.close()
        self.assertEqual(len(list(self.dir.iterdir())), 2)


class MainTests(RedundanzTestCase):
    def setUp(self):
        super().setUp()
        # Without --config the program reads redundanz_config.json next to it; the tests must not
        # depend on the language or priority someone has set there.
        patcher = mock.patch.object(rf, "DEFAULT_CONFIG_PATH", self.dir.with_name(self.dir.name + "-missing.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        system = mock.patch("make_tutorial_collection.system_language", return_value="en")  # nor on this computer's
        system.start()
        self.addCleanup(system.stop)
        # These tests expect the window; on a Linux test machine without a display the program
        # would otherwise choose the terminal version on its own.
        display = mock.patch.dict(os.environ, {"DISPLAY": ":0"})
        display.start()
        self.addCleanup(display.stop)
        # A folder on its own is no longer analysed: the games lie in a platform folder of a collection.
        roms = self.dir / "Repository" / "Originals"
        self.dir = roms / "nes"
        self.dir.mkdir(parents=True)
        make_repository(self, roms)

    def choose_front_end(self, *args, platform="win32", environment=None):
        """Starts main and reports which front end it chose; neither one really opens."""
        try:
            # Loaded before sys.platform is changed below: Textual reads it once when it is imported.
            import rom_cleanup_workbench_tui  # noqa: F401
        except ImportError as error:
            self.skipTest(f"Textual is not installed: {error}")
        chosen = []
        environment = environment if environment is not None else {}
        with mock.patch.object(rf.sys, "platform", platform), mock.patch.dict(os.environ, environment), mock.patch(
            "rom_cleanup_workbench_window.run_window", lambda *a, **_k: chosen.append("window") or 0
        ), mock.patch("rom_cleanup_workbench_tui.run_tui", lambda *a, **_k: chosen.append(("tui", a[1:])) or 0):
            for name in ("DISPLAY", "WAYLAND_DISPLAY"):
                if name not in environment:
                    os.environ.pop(name, None)
            code = rf.main([str(self.dir), *args])
        return code, chosen

    def test_tui_option_starts_the_terminal_version(self):
        code, chosen = self.choose_front_end("--tui", "--review", "all")
        self.assertEqual(code, 0)
        self.assertEqual(chosen[0][0], "tui")
        directory, scope, config_file, ascii_mode = chosen[0][1]
        self.assertEqual((directory, scope), (self.dir, "marked"))
        self.assertIsInstance(config_file, rf.ConfigFile)
        self.assertIsNone(ascii_mode)  # the terminal version finds out itself

    def test_ascii_option_starts_the_terminal_version_with_ascii(self):
        code, chosen = self.choose_front_end("--ascii", platform="win32")
        self.assertEqual(code, 0)
        self.assertEqual(chosen[0][0], "tui")
        self.assertIs(chosen[0][1][3], True)

    def test_linux_without_display_starts_the_terminal_version(self):
        self.assertEqual(self.choose_front_end(platform="linux")[1][0][0], "tui")
        self.assertEqual(self.choose_front_end(platform="linux", environment={"DISPLAY": ":0"})[1], ["window"])
        self.assertEqual(self.choose_front_end(platform="linux", environment={"WAYLAND_DISPLAY": "w"})[1], ["window"])

    def test_windows_starts_the_window_without_tui(self):
        self.assertEqual(self.choose_front_end(platform="win32")[1], ["window"])

    def test_missing_textual_is_reported_and_nothing_is_deleted(self):
        self.prepare()
        error = io.StringIO()
        with mock.patch.dict(sys.modules, {"rom_cleanup_workbench_tui": None}), contextlib.redirect_stderr(error):
            code, output = self.run_main("--tui")
        self.assertEqual(code, 1)
        self.assertIn("pip install textual", error.getvalue())
        self.assertIn("Nothing was deleted.", output)
        self.assertEqual(len(self.remaining()), 2)

    def run_main(self, *args):
        output = io.StringIO()
        # An unexpected window or terminal prompt should fail the test, not block it.
        with mock.patch("builtins.input", side_effect=AssertionError("Prompt in terminal")), mock.patch(
            "rom_cleanup_workbench_window.run_window", side_effect=AssertionError("Window opened")
        ), contextlib.redirect_stdout(output):
            code = rf.main([str(self.dir), *args])
        return code, output.getvalue()

    def run_window_main(self, *args, demote=None, promote=None, argv=None):
        """Replaces the window and makes the requested changes directly; self.kept: what stays after them."""
        self.window_calls = []
        self.kept = None

        def run(analyze, directory, scope, config_file=None, _config_loader=None, practice=None):
            self.window_calls.append((directory, scope))
            self.config_file = config_file
            if directory is None:
                return 0
            review = analyze(directory)
            for result in review.results:
                for entry in list(result.keep):
                    if entry.path.name == demote:
                        review.demote(result, entry)
                for entry in list(result.marked):
                    if entry.path.name == promote:
                        review.promote(result, entry)
            self.kept = sorted(entry.path.name for result in review.results for entry in result.keep)
            return 0

        output = io.StringIO()
        with mock.patch("builtins.input", side_effect=AssertionError("Prompt in terminal")), mock.patch(
            "rom_cleanup_workbench_window.run_window", run
        ), contextlib.redirect_stdout(output):
            code = rf.main(argv if argv is not None else [str(self.dir), *args])
        return code, output.getvalue()

    def prepare(self):
        self.write("Title (USA).bin", b"usa")
        self.write("Title (Japan).bin", b"jap")

    def remaining(self):
        return sorted(path.name for path in self.dir.iterdir())

    def test_report_only_deletes_nothing(self):
        self.prepare()
        self.run_main("--report-only")
        self.assertEqual(len(self.remaining()), 2)

    def test_default_opens_window_without_terminal_output(self):
        self.prepare()
        code, output = self.run_window_main()
        self.assertEqual(code, 0)
        self.assertEqual(output, "")
        self.assertEqual(self.window_calls, [(self.dir, None)])
        self.assertEqual(len(self.remaining()), 2)

    def test_directory_is_optional_for_the_window(self):
        self.prepare()
        self.run_window_main(argv=[])
        self.assertEqual(self.window_calls, [(None, None)])

    def test_terminal_modes_need_a_directory(self):
        for option in ("--report-only", "--yes"):
            with self.subTest(option), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    rf.main([option])

    def test_missing_directory_reaches_the_window_as_error(self):
        captured = []

        def run(analyze, directory, _only_problems, _config_file=None, _config_loader=None, practice=None):
            with self.assertRaisesRegex(ValueError, "not found"):
                analyze(directory)
            captured.append(directory)
            return 0

        with mock.patch("rom_cleanup_workbench_window.run_window", run):
            rf.main([str(self.dir / "missing")])
        self.assertEqual(len(captured), 1)

    def test_faulty_config_reaches_the_window_as_error_and_deletes_nothing(self):
        self.prepare()
        path = self.write_config("{not json")
        captured = []

        def run(analyze, directory, _only_problems, _config_file=None, _config_loader=None, practice=None):
            with self.assertRaisesRegex(ValueError, "Configuration unreadable"):
                analyze(directory)
            captured.append(directory)
            return 0

        with mock.patch("rom_cleanup_workbench_window.run_window", run):
            rf.main([str(self.dir), "--config", str(path)])
        self.assertEqual(len(captured), 1)
        self.assertEqual(len(self.remaining()), 2)

    def test_config_is_read_again_for_every_analysis(self):
        self.prepare()
        path = self.write_config('{"region_priority": ["Japan", "USA"]}')
        priorities = []

        def run(analyze, directory, _only_problems, _config_file=None, _config_loader=None, practice=None):
            priorities.append(analyze(directory).config.region_priority)
            path.write_text('{"region_priority": ["USA", "Japan"]}', encoding="utf-8")
            priorities.append(analyze(directory).config.region_priority)
            return 0

        with mock.patch("rom_cleanup_workbench_window.run_window", run):
            rf.main([str(self.dir), "--config", str(path)])
        self.assertEqual(priorities, [["Japan", "USA"], ["USA", "Japan"]])

    def test_yes_needs_a_game_repository_and_deletes_nothing(self):
        self.prepare()
        drop_repository(workbench_db_repository(self.dir))  # the folder belongs to no game repository
        with contextlib.redirect_stderr(io.StringIO()) as error:
            code, _output = self.run_main("--yes")
        self.assertEqual(code, 1)
        self.assertIn("builds the golden copy of a game repository", error.getvalue())
        self.assertEqual(len(self.remaining()), 2)

    def test_review_option_opens_window_with_the_marked_games(self):
        self.prepare()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.run_window_main("--review", "problems")  # the view "To check" is gone (2026-11-29)
        self.run_window_main("--review", "all")
        self.assertEqual(self.window_calls, [(self.dir, "marked")])

    def test_window_decides_according_to_the_changes(self):
        self.prepare()
        self.run_window_main(demote="Title (USA).bin", promote="Title (Japan).bin")
        self.assertEqual(self.kept, ["Title (Japan).bin"])
        self.assertEqual(len(self.remaining()), 2)

    def test_window_can_mark_a_file_without_redundancy(self):
        self.write("Title (USA).bin")
        self.run_window_main(demote="Title (USA).bin")
        self.assertEqual(self.kept, [])

    def test_closed_window_deletes_nothing(self):
        self.prepare()
        self.run_window_main(demote="Title (USA).bin")
        self.assertEqual(len(self.remaining()), 2)

    def test_program_without_window_deletes_nothing(self):
        self.prepare()
        output = io.StringIO()
        with mock.patch("rom_cleanup_workbench_window.run_window", side_effect=RuntimeError("no display")), contextlib.redirect_stdout(
            output
        ), contextlib.redirect_stderr(io.StringIO()):
            code = rf.main([str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("Nothing was deleted", output.getvalue())
        self.assertEqual(len(self.remaining()), 2)

    def test_review_cannot_be_combined_with_yes(self):
        self.prepare()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_main("--review", "all", "--yes")
        self.assertEqual(len(self.remaining()), 2)

    def test_priority_option_overrides_config(self):
        self.prepare()
        self.run_window_main("--priority", "Japan", "USA")
        self.assertEqual(self.kept, ["Title (Japan).bin"])

    def test_delete_tag_option(self):
        self.write("Title (Beta).bin")
        self.run_window_main("--delete-tag", "Beta")
        self.assertEqual(self.kept, [])

    def write_config(self, content):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "config.json"
        path.write_bytes(content.encode("utf-8"))
        return path

    def test_priority_comes_from_config_file(self):
        self.prepare()
        path = self.write_config('{"region_priority": ["Japan", "USA"]}')
        _, output = self.run_main("--config", str(path), "--report-only")
        self.assertIn("Priority: Japan > USA", output)
        self.run_window_main("--config", str(path))
        self.assertEqual(self.kept, ["Title (Japan).bin"])

    def test_language_from_config_file_applies_to_the_terminal(self):
        self.prepare()
        path = self.write_config('{"language": "de"}')
        _, output = self.run_main("--config", str(path), "--report-only")
        self.assertIn("Priorität: USA > Europe", output)
        self.assertIn("Es wurde nichts gelöscht.", output)
        self.assertEqual(translations.current_language(), "de")

    def test_window_gets_the_configuration_file_the_analysis_reads(self):
        self.prepare()
        path = self.write_config('{"language": "en"}')
        self.run_window_main("--config", str(path))
        self.assertEqual(self.config_file.path, path)
        self.run_window_main()
        self.assertEqual(self.config_file.path, rf.DEFAULT_CONFIG_PATH)

    def test_the_first_start_speaks_the_language_of_the_system(self):
        """Merkliste 160: without settings of one's own; a file that is there keeps its language."""
        self.prepare()
        self.addCleanup(translations.set_language, "en")
        missing = Path(self.write_config("{}")).with_name("none.json")
        with mock.patch("make_tutorial_collection.system_language", return_value="de"):
            with mock.patch.object(rf, "DEFAULT_CONFIG_PATH", missing):
                _, output = self.run_main("--report-only")
                self.assertIn("Es wurde nichts gelöscht.", output)
                self.assertEqual(rf.ConfigFile(missing, missing).read()["language"], "de")  # what Save writes
            with mock.patch.object(rf, "DEFAULT_CONFIG_PATH", self.write_config('{"region_priority": ["USA"]}')):
                _, output = self.run_main("--report-only")
                self.assertIn("Nothing was deleted.", output)

    def test_broken_config_falls_back_to_english_texts(self):
        self.prepare()
        path = self.write_config('{"language": "xx"}')
        with contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
            self.run_main("--config", str(path), "--report-only")
        self.assertIn('Unknown language "xx"', error.getvalue())

    def test_config_file_with_bom_is_accepted(self):
        self.prepare()
        path = self.write_config('﻿{"region_priority": ["Japan", "USA"]}')
        self.run_window_main("--config", str(path))
        self.assertEqual(self.kept, ["Title (Japan).bin"])

    def test_faulty_config_file_stops_before_deleting(self):
        self.prepare()
        for content in (
            '{"region_priorty": ["Japan"]}',
            '{"region_priority": "Japan"}',
            '["Japan"]',
            "{not json",
            '{"language": "xx"}',
            '{"language": ["de"]}',
            '{"part_tags": "Disc"}',
        ):
            path = self.write_config(content)
            with self.subTest(content), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    self.run_main("--config", str(path), "--report-only")
                self.assertEqual(len(self.remaining()), 2)



class IdenticalPlainFilesTests(OverviewWindowBase):
    """Plain files of the same version with the same content: one stays (rules version 6)."""

    def decided(self, gamelist=None):
        import workbench_db

        if gamelist is not None:
            (self.roms / "nes" / "gamelist.xml").write_text(f"<gameList>{gamelist}</gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        result = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)[0]
        return ([entry.path.name for entry in result.keep], [entry.path.name for entry in result.marked],
                {entry.path.name: [str(note) for note in entry.notes] for entry in result.marked}, result)

    def test_the_name_without_double_spaces_stays(self):
        self.write("nes", "Bard's Tale  The (USA).nes", b"same")
        self.write("nes", "Bard's Tale, The (USA).nes", b"same")
        keep, marked, notes, result = self.decided()
        self.assertEqual(keep, ["Bard's Tale, The (USA).nes"])
        self.assertEqual(marked, ["Bard's Tale  The (USA).nes"])
        self.assertEqual(notes["Bard's Tale  The (USA).nes"], ["Content identical to Bard's Tale, The (USA).nes"])
        self.assertEqual(result.problems, [])

    def test_different_content_keeps_both(self):
        self.write("nes", "Bard's Tale  The (USA).nes", b"one")
        self.write("nes", "Bard's Tale, The (USA).nes", b"two")
        keep, marked, _notes, _result = self.decided()
        self.assertEqual(sorted(keep), ["Bard's Tale  The (USA).nes", "Bard's Tale, The (USA).nes"])
        self.assertEqual(marked, [])

    def test_the_copy_with_a_save_file_stays_with_it(self):
        self.write("nes", "Bard's Tale  The (USA).nes", b"same")
        self.write("nes", "Bard's Tale  The (USA).srm", b"save")
        self.write("nes", "Bard's Tale, The (USA).nes", b"same")
        keep, marked, _notes, _result = self.decided()
        self.assertEqual(sorted(keep), ["Bard's Tale  The (USA).nes", "Bard's Tale  The (USA).srm"])
        self.assertEqual(marked, ["Bard's Tale, The (USA).nes"])

    def test_the_copy_with_game_information_stays(self):
        self.write("nes", "Bard's Tale  The (USA).nes", b"same")
        self.write("nes", "Bard's Tale, The (USA).nes", b"same")
        keep, marked, notes, _result = self.decided(
            "<game><path>./Bard's Tale  The (USA).nes</path><name>The Bard's Tale</name></game>")
        self.assertEqual(keep, ["Bard's Tale  The (USA).nes"])
        self.assertEqual(notes["Bard's Tale, The (USA).nes"], ["Content identical to Bard's Tale  The (USA).nes"])

    def test_the_played_copy_wins_over_the_one_with_information_only(self):
        for name in ("Bard's Tale  The (USA).nes", "Bard's Tale, The (USA).nes", "The Bard's Tale (USA).nes"):
            self.write("nes", name, b"same")
        keep, marked, notes, _result = self.decided(
            "<game><path>./Bard's Tale, The (USA).nes</path><name>A</name></game>"
            "<game><path>./Bard's Tale  The (USA).nes</path><name>A</name><playcount>3</playcount></game>")
        self.assertEqual(keep, ["Bard's Tale  The (USA).nes"])
        self.assertEqual(sorted(marked), ["Bard's Tale, The (USA).nes", "The Bard's Tale (USA).nes"])
        self.assertTrue(all(note == ["Content identical to Bard's Tale  The (USA).nes"] for note in notes.values()))

    def test_discs_and_cue_files_are_no_copies_of_each_other(self):
        for name in ("Game (USA) (Disc 1).bin", "Game (USA) (Disc 2).bin", "Game (USA) (Disc 1).img"):
            self.write("nes", name, b"same")
        keep, marked, _notes, _result = self.decided()
        self.assertEqual(len(keep), 3)
        self.assertEqual(marked, [])

    def test_a_folder_on_its_own_decides_the_same(self):
        folder = self.roms.parent / "loose"
        folder.mkdir()
        (folder / "Bard's Tale  The (USA).nes").write_bytes(b"same")
        (folder / "Bard's Tale, The (USA).nes").write_bytes(b"same")
        result = rf.scan_directory(folder, self.config)[0]
        self.assertEqual([entry.path.name for entry in result.keep], ["Bard's Tale, The (USA).nes"])
        self.assertEqual([entry.path.name for entry in result.marked], ["Bard's Tale  The (USA).nes"])

if __name__ == "__main__":
    unittest.main()


class TerminalVersionTests(unittest.IsolatedAsyncioTestCase):
    """The terminal version runs invisibly here; Textual's Pilot presses the keys."""

    def setUp(self):
        translations.set_language("en")
        self.addCleanup(translations.set_language, "en")
        try:
            import rom_cleanup_workbench_tui
        except ImportError as error:
            self.skipTest(f"Textual is not installed: {error}")
        self.tui = rom_cleanup_workbench_tui

    async def asyncSetUp(self):
        # unittest runs these tests in asyncio's debug mode, which reports every slow screen update.
        import asyncio

        asyncio.get_running_loop().set_debug(False)

    @staticmethod
    def text(app, selector):
        return str(app.query_one(selector).render())

    async def test_title_row_names_the_program_and_the_folder(self):
        app = self.tui.WorkbenchApp(None, Path("/home/user/games"))
        async with app.run_test():
            self.assertEqual(self.text(app, "#title"), "Rom Cleanup Workbench")
            self.assertIn("games", self.text(app, "#folder"))
            self.assertTrue(self.text(app, "#folder").startswith("Folder: "))

    async def test_title_row_speaks_the_language(self):
        translations.set_language("de")
        app = self.tui.WorkbenchApp(None, None)
        async with app.run_test():
            self.assertEqual(self.text(app, "#folder"), "Ordner: noch keiner gewählt (f)")  # the key here is f

    async def test_q_ends_the_program(self):
        app = self.tui.WorkbenchApp(None, None)
        async with app.run_test() as pilot:
            await self.started(app, pilot)
            await pilot.press("q")
            await pilot.pause()
            self.assertFalse(app.is_running)

    async def started(self, app, pilot):
        """Without a folder, the folder choice opens at the start; waits until it is there."""
        for _ in range(50):
            if app.folder_open():
                return
            await pilot.pause(0.02)
        self.fail("The folder choice did not open")

    def demo_folder(self, files):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name) / "games"
        folder.mkdir()
        for name, content in files.items():
            (folder / name).write_bytes(content)
        return folder

    def app_for(self, files, scope="marked", analyze=None, **options):
        folder = self.demo_folder(files)
        config = rules_config()
        analyze = analyze or (lambda directory, progress=None: rf.Review(
            rf.scan_directory(directory, config, progress), config))
        return self.tui.WorkbenchApp(analyze, folder, scope, settings_path=folder.with_name("settings.json"),
                                     **options)

    async def analyzed(self, app, pilot):
        await app.workers.wait_for_complete()
        await pilot.pause()

    @staticmethod
    def rows(app):
        from textual.widgets import DataTable

        table = app.query_one("#games", DataTable)
        # The cells carry their own spaces (the table has no padding of its own).
        return [[str(cell).strip() for cell in table.get_row(key)] for key in table.rows]

    async def test_list_shows_games_sections_sizes_and_notes(self):
        app = self.app_for({
            "Title (USA).bin": b"x" * 3000, "Title (Japan).bin": b"x" * 3000, "Other (USA) (Hack).bin": b"x" * 10,
            "Other (Europe).bin": b"y" * 10,  # something of Other remains: it stands in "Discarded alternatives"
        })
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            rows = self.rows(app)
            texts = [row[0].strip() for row in rows]
            self.assertIn("Title", texts)
            self.assertIn("Keep:", texts)
            self.assertIn("Discarded:", texts)
            self.assertIn("+ Title (USA).bin", texts)
            self.assertIn("- Title (Japan).bin", texts)
            japan = next(row for row in rows if row[0].strip() == "- Title (Japan).bin")
            self.assertEqual(japan[1], "3 KB")
            proto = next(row for row in rows if row[0].strip() == "- Other (USA) (Hack).bin")
            self.assertEqual(" ".join(proto[2].split()), "Discarded according to delete keyword (Hack) - as requested")
            self.assertIn("Showing: 2 of 2 games", self.text(app, "#status"))
            self.assertEqual(self.text(app, "#info"), f"Platform: {app.directory.name}")
            self.assertEqual(len(app.files), 4)

    async def test_brackets_in_file_names_are_shown_literally(self):
        app = self.app_for({"Title [!] (USA).bin": b"a", "Title [b1] (Japan).bin": b"b"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertIn("+ Title [!] (USA).bin", [row[0].strip() for row in self.rows(app)])

    async def test_nothing_to_do_is_shown_in_the_middle(self):
        app = self.app_for({"Alone (USA).bin": b"a"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertTrue(app.query_one("#nothing").display)
            self.assertFalse(app.query_one("#games").display)
            self.assertEqual(self.text(app, "#status"), "Analysis finished: Nothing to do")

    async def test_all_files_view_shows_games_without_marks(self):
        app = self.app_for({"Alone (USA).bin": b"a"}, scope="all")
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertFalse(app.query_one("#nothing").display)
            self.assertIn("+ Alone (USA).bin", [row[0].strip() for row in self.rows(app)])

    async def test_analysis_error_reaches_the_status_row(self):
        def broken(_directory, _progress=None):
            raise ValueError("Configuration unreadable: broken")
        app = self.app_for({}, analyze=broken)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertEqual(self.text(app, "#status"), "Analysis not possible: Configuration unreadable: broken")
            self.assertFalse(app.query_one("#progress").display)

    async def test_progress_and_replaced_analyses(self):
        app = self.app_for({"Title (USA).bin": b"a", "Title (Japan).bin": b"b"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            app._show_progress(app._analysis, 1, 2)
            self.assertEqual(self.text(app, "#status"), "Analyzing: 1 of 2 files")
            before = app.review
            app._finish_analysis(app._analysis - 1, rf.Review([], rf.Config.load(None)), None)  # an older one
            self.assertIs(app.review, before)

    async def test_confirmed_save_files_are_not_suspected_again(self):
        import workbench_state

        app = self.app_for({"Title (USA).sfc": b"x" * 1000, "Title.cht": b"x" * 100})
        save = app.directory / "Title.cht"
        workbench_state._save_settings(app.settings_path,
                                       confirmed_save_files={rf.save_file_key(save): 100})  # confirmed with 0.24
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertTrue(app.query_one("#nothing").display)

    # Step 4: moving the cursor ------------------------------------------------------------------

    TWO_GAMES = {"A (USA).bin": b"a", "A (Japan).bin": b"b", "B (USA).bin": b"c", "B (Japan).bin": b"d"}

    async def test_first_file_is_selected_after_the_analysis(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertEqual(app.cursor_key(), "g0f0")
            self.assertEqual(app.selected_keys(), ["g0f0"])

    async def test_arrows_move_the_selection_across_the_empty_rows(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("down")
            self.assertEqual(app.selected_keys(), ["g0h"])
            await pilot.press("down", "down")
            self.assertEqual(app.selected_keys(), ["g1"])  # not the empty row s1
            await pilot.press("up")
            self.assertEqual(app.selected_keys(), ["g0f1"])
            await pilot.press("up", "up", "up", "up", "up", "up")
            self.assertEqual(app.selected_keys(), ["g0"])  # stops at the top

    async def test_shift_arrows_grow_and_shrink_the_selection(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("shift+down", "shift+down")
            self.assertEqual(app.selected_keys(), ["g0f0", "g0h", "g0f1"])
            table = app.query_one("#games")
            from rich.style import Style
            colors = [table._get_row_style(index, Style()).bgcolor for index in range(6)]
            self.assertEqual(colors[2], colors[3])  # selected rows are painted like the cursor row
            self.assertNotEqual(colors[0], colors[2])
            await pilot.press("shift+up")
            self.assertEqual(app.selected_keys(), ["g0f0", "g0h"])
            self.assertEqual(app.cursor_key(), "g0h")
            await pilot.press("shift+down", "shift+down")
            self.assertEqual(app.selected_keys(), ["g0f0", "g0h", "g0f1", "g1"])
            await pilot.press("down")
            self.assertEqual(app.selected_keys(), ["g1k"])

    async def test_tab_jumps_to_the_first_file_of_the_next_game(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("shift+down")
            await pilot.press("tab")
            self.assertEqual(app.selected_keys(), ["g1f0"])
            await pilot.press("tab")  # the last game: stays
            self.assertEqual(app.selected_keys(), ["g1f0"])
            self.assertIs(app.focused, app.query_one("#games"))
            await pilot.press("shift+tab")
            self.assertEqual(app.selected_keys(), ["g0f0"])
            await pilot.press("shift+tab")
            self.assertEqual(app.selected_keys(), ["g0f0"])

    async def test_tab_shows_the_whole_next_game(self):
        files = {}
        for number in range(30):
            files[f"Game {number:02} (USA).bin"] = b"a"
            files[f"Game {number:02} (Japan).bin"] = b"b"
        app = self.app_for(files)
        async with app.run_test(size=(80, 24)) as pilot:
            await self.analyzed(app, pilot)
            table = app.query_one("#games")
            for _ in range(5):
                await pilot.press("tab")
            await pilot.pause()
            self.assertEqual(app.cursor_key(), "g5f0")
            top = int(table.scroll_y)
            visible = table.scrollable_content_region.height - 1  # minus the header
            title, last = table.get_row_index("g5"), table.get_row_index("g5f1")
            self.assertTrue(top <= title and last < top + visible, (top, title, last, visible))

    async def test_mouse_click_selects_one_row_and_the_wheel_scrolls(self):
        files = {}
        for number in range(30):
            files[f"Game {number:02} (USA).bin"] = b"a"
            files[f"Game {number:02} (Japan).bin"] = b"b"
        app = self.app_for(files)
        async with app.run_test(size=(140, 24)) as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("shift+down", "shift+down")
            # Row 0 of the table is the header; row 5 of the list is g0f1 ("- Game 00 (Japan).bin").
            await pilot.click("#games", offset=(10, 5))
            await pilot.pause()
            self.assertEqual(app.selected_keys(), ["g0f1"])
            await pilot.click("#games", offset=(10, 6))  # the empty row between two games
            await pilot.pause()
            self.assertEqual(app.selected_keys(), [])
            table = app.query_one("#games")
            self.assertEqual(table.scroll_y, 0)
            await pilot.hover("#games", offset=(10, 5))
            from textual import events
            for _ in range(3):
                table.post_message(events.MouseScrollDown(table, 10, 5, 0, 0, 0, False, False, False))
            await pilot.pause()
            await pilot.wait_for_scheduled_animations()
            self.assertGreater(table.scroll_y, 0)
            await pilot.press("tab", "shift+down", "pagedown")
            self.assertEqual(app.selected_keys(), [app.cursor_key()])
            await pilot.press("shift+up", "ctrl+home")
            self.assertEqual(app.selected_keys(), ["g0"])

    # Step 5: D and P ----------------------------------------------------------------------------

    def row_texts(self, app):
        return [row[0].strip() for row in self.rows(app)]

    def note_of(self, app, name):
        return next(row[2] for row in self.rows(app) if row[0].strip()[2:] == name)

    async def test_d_and_p_move_the_rows_and_keep_the_selection(self):
        app = self.app_for({"Title (USA).bin": b"a", "Title (Japan).bin": b"b"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            keep_row = app.cursor_key()
            self.assertEqual(self.row_texts(app)[2], "+ Title (USA).bin")
            await pilot.press("x")
            self.assertEqual(app.selected_keys(), [keep_row])
            self.assertEqual(app.cursor_key(), keep_row)
            self.assertIn("- Title (USA).bin", self.row_texts(app))
            self.assertIn("By hand: discard", self.note_of(app, "Title (USA).bin"))
            self.assertEqual(app.review.moved_count(), 1)
            self.assertIn(keep_row, app.query_one("#games").moved)
            await pilot.press("K")
            self.assertEqual(app.review.moved_count(), 0)
            self.assertEqual(self.row_texts(app)[2], "+ Title (USA).bin")
            self.assertNotIn("By hand", self.note_of(app, "Title (USA).bin"))
            self.assertEqual(app.query_one("#games").moved, set())

    async def test_p_sorts_the_file_in_among_kept_files(self):
        app = self.app_for({"Title (USA).bin": b"a", "Title (Japan).bin": b"b"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("down", "down")
            self.assertEqual(app.selected_keys(), ["g0f1"])
            await pilot.press("k")
            self.assertEqual(self.row_texts(app)[1:4], ["Keep:", "+ Title (USA).bin", "+ Title (Japan).bin"])
            self.assertIn("By hand: keep", self.note_of(app, "Title (Japan).bin"))
            self.assertEqual(app.selected_keys(), ["g0f1"])

    async def test_heading_disappears_when_nothing_is_kept(self):
        app = self.app_for({"Title (USA).bin": b"a", "Title (Japan).bin": b"b"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("x")
            self.assertEqual(self.row_texts(app), ["Title", "Discarded:",
                                                   "- Title (Japan).bin", "- Title (USA).bin"])
            self.assertEqual(app.cursor_key(), "g0f0")

    async def test_several_rows_move_together_and_game_rows_do_nothing(self):
        app = self.app_for({"Title (USA) (Disc 1).bin": b"a", "Title (USA) (Disc 2).bin": b"b",
                            "Title (Japan).bin": b"c"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("up", "x", "up", "x")  # the heading and the game row
            self.assertEqual(app.selected_keys(), ["g0"])
            self.assertEqual(app.review.moved_count(), 0)
            await pilot.press("down", "down", "shift+down", "x")
            self.assertEqual(app.review.moved_count(), 2)
            self.assertEqual(sum(text.startswith("- ") for text in self.row_texts(app)), 3)
            self.assertEqual(len(app.selected_keys()), 2)

    async def test_status_row_follows_the_changes_by_hand(self):
        app = self.app_for({"Title (USA).bin": b"a", "Title (Japan).bin": b"b"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            before = self.text(app, "#status")
            await pilot.press("x")
            self.assertEqual(self.text(app, "#status"), app.review.status(False, ""))
            self.assertNotEqual(self.text(app, "#status"), before)

    async def test_d_and_p_do_nothing_before_the_analysis(self):
        app = self.tui.WorkbenchApp(None, None)
        async with app.run_test() as pilot:
            await self.started(app, pilot)
            await pilot.press("x", "k", "down", "tab")
            self.assertEqual(self.text(app, "#status"), translations.tr("window.choose_folder_status"))

    # Step 6: views ------------------------------------------------------------------------------

    VIEW_GAMES = {"Other (USA).bin": b"a", "Clear (USA).bin": b"b", "Clear (Japan).bin": b"c",
                  "Zelda (USA).nes": b"d", "Zelda (Japan).sfc": b"e"}

    def titles(self, app):
        return [str(app.query_one("#games").get_row(key)[0]) for key in app._keys()
                if key[0] == "g" and key[1:].isdigit()]

    async def test_keys_1_to_3_show_each_view(self):
        app = self.app_for(self.VIEW_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertEqual(self.titles(app), ["Clear", "Zelda"])
            await pilot.press("2")
            self.assertEqual(app.scope, "removed")
            self.assertEqual(self.titles(app), [])
            await pilot.press("3")
            self.assertEqual(self.titles(app), ["Clear", "Other", "Zelda"])
            self.assertIn("Showing: 3 of 3", self.text(app, "#status"))
            await pilot.press("4")  # no view any more: nothing changes
            self.assertEqual(app.scope, "all")
            await pilot.press("1")
            self.assertEqual(self.titles(app), ["Clear", "Zelda"])
            self.assertTrue(app.query_one("#view-marked").value)
            self.assertFalse(app.query_one("#view-all").value)

    async def test_the_three_views_fit_into_80_columns_in_every_language(self):
        # Merkliste 125: the views got longer names.
        from textual.widgets import RadioButton

        self.addCleanup(translations.set_language, "en")
        for language in translations.LANGUAGES:
            translations.set_language(language)
            app = self.app_for(self.VIEW_GAMES)
            async with app.run_test(size=(80, 24)) as pilot:
                await self.analyzed(app, pilot)
                for button in app.query(RadioButton):
                    self.assertLessEqual(button.region.right, 80, (language, str(button.label)))
                    self.assertEqual(button.region.height, 1, (language, str(button.label)))

    async def test_views_are_three_clickable_radio_items(self):
        from textual.widgets import RadioButton

        app = self.app_for(self.VIEW_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            labels = [str(button.label) for button in app.query(RadioButton)]
            self.assertEqual(labels, ["Discarded alternatives", "Game not included", "All games"])
            await pilot.click("#view-all")
            await pilot.pause()
            self.assertEqual(app.scope, "all")
            self.assertEqual(self.titles(app), ["Clear", "Other", "Zelda"])
            self.assertIs(app.focused, app.query_one("#games"))  # d and the arrows still act on the list
            await pilot.click("#view-marked")
            await pilot.pause()
            self.assertEqual(self.titles(app), ["Clear", "Zelda"])

    async def test_view_is_saved_and_used_at_the_next_start(self):
        import workbench_state

        app = self.app_for(self.VIEW_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("3")
        self.assertEqual(workbench_state.load_scope(app.settings_path), "all")
        again = self.tui.WorkbenchApp(app.analyze, app.directory, settings_path=app.settings_path)
        async with again.run_test() as pilot:
            await self.analyzed(again, pilot)
            self.assertEqual(again.scope, "all")
            self.assertTrue(again.query_one("#view-all").value)

    async def test_view_that_cannot_be_saved_is_reported(self):
        app = self.app_for(self.VIEW_GAMES)
        app.settings_path = app.directory  # a folder: writing fails
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("3")
            await pilot.pause()
            self.assertTrue(app.question_open())
            self.assertEqual(self.text(app.screen, "#question-title"), "Choice not saved")
            self.assertTrue(self.text(app.screen, "#question-text"))  # the error of the system
            self.assertIn("kind-error", app.screen.classes)
            self.assertEqual(self.titles(app), ["Clear", "Other", "Zelda"])
            await pilot.press("enter")  # OK
            await pilot.pause()
            self.assertFalse(app.question_open())
            self.assertIs(app.focused, app.query_one("#games"))

    async def test_selection_stays_when_the_view_changes(self):
        app = self.app_for(self.VIEW_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("tab")  # Zelda
            zelda = app.selected_keys()
            await pilot.press("3")
            self.assertEqual(app.selected_keys(), zelda)
            self.assertEqual(app.cursor_key(), zelda[0])
            await pilot.press("shift+tab")
            self.assertEqual(str(app.query_one("#games").get_row(app.cursor_key())[0]).strip(), "+ Other (USA).bin")
            await pilot.press("1")  # Other is not shown there: the first file is selected
            self.assertEqual(app.selected_keys(), ["g0f0"])  # Clear's first file

    async def test_all_files_view_replaces_nothing_to_do_and_demoted_games_stay(self):
        app = self.app_for({"Other (USA).bin": b"a"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertTrue(app.query_one("#nothing").display)
            await pilot.press("3")
            self.assertFalse(app.query_one("#nothing").display)
            await pilot.press("x")
            await pilot.press("1")
            self.assertEqual(self.titles(app), ["Other"])
            self.assertEqual(app.review.moved_count(), 1)

    # Step 7: filter -----------------------------------------------------------------------------

    FILTER_GAMES = {"One (USA).bin": b"a", "One (Japan).bin": b"b", "Two (USA).bin": b"c", "Two (Japan).bin": b"d"}

    async def filter_for(self, app, pilot, *keys):
        """Types into the filter field and returns to the list with Enter."""
        await pilot.press("slash", *keys, "enter")
        await pilot.pause()

    async def test_filter_shows_matching_games_and_clearing_restores_them(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertEqual(self.titles(app), ["One", "Two"])
            await self.filter_for(app, pilot, *"two")
            self.assertEqual(self.titles(app), ["Two"])
            self.assertIn("Showing: 1 of 2 games", self.text(app, "#status"))
            self.assertIs(app.focused, app.query_one("#games"))
            await pilot.press("slash", "escape")
            await pilot.pause()
            self.assertEqual(app.query_one("#filter").value, "")
            self.assertEqual(self.titles(app), ["One", "Two"])
            self.assertIs(app.focused, app.query_one("#games"))
            self.assertTrue(app.is_running)  # Esc in the field does not end the program

    async def test_filter_knows_star_and_question_mark_but_not_brackets(self):
        app = self.app_for({"A [!] (USA).bin": b"a", "A (Japan).bin": b"b",
                            "Bb (USA).bin": b"c", "Bb (Japan).bin": b"d"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            field = app.query_one("#filter")
            for pattern, titles in (("b? *japan", ["Bb"]), ("[!]", ["A"]), ("*", ["A", "Bb"])):
                await pilot.press("slash")
                field.value = pattern
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(self.titles(app), titles, pattern)

    async def test_keys_typed_in_the_filter_never_act_on_the_list(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("slash", *"xkq3", "tab")
            await pilot.pause()
            self.assertEqual(app.query_one("#filter").value, "xkq3")
            self.assertEqual(app.review.moved_count(), 0)
            self.assertEqual(app.scope, "marked")
            self.assertTrue(app.is_running)
            self.assertIs(app.focused, app.query_one("#games"))  # Tab only left the field
            self.assertEqual(self.titles(app), [])
            self.assertIn("Showing: 0 of 2 games", self.text(app, "#status"))
            await pilot.press("x", "down", "tab")  # an empty list: nothing happens, nothing fails
            self.assertEqual(app.review.moved_count(), 0)

    async def test_filter_only_takes_effect_after_the_delay(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("slash", *"two")
            self.assertEqual(self.titles(app), ["One", "Two"])
            self.assertIs(app.focused, app.query_one("#filter"))
            await pilot.pause(self.tui.FILTER_DELAY + 0.3)
            self.assertEqual(self.titles(app), ["Two"])
            self.assertIs(app.focused, app.query_one("#filter"))  # typing goes on in the field
            await pilot.press("down")
            self.assertIs(app.focused, app.query_one("#games"))

    async def test_filter_selects_a_shown_file_so_d_cannot_hit_a_hidden_one(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertEqual(app.selected_keys(), ["g0f0"])  # a file of One
            await self.filter_for(app, pilot, *"two")
            self.assertEqual(app.selected_keys(), ["g1f0"])
            await pilot.press("x")
            one, two = app.review.results
            self.assertEqual(app.review._moved_count([one]), 0)
            self.assertEqual(app.review._moved_count([two]), 1)

    async def test_filter_stays_with_the_view_and_a_new_analysis(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await self.filter_for(app, pilot, *"two")
            await pilot.press("4")
            self.assertEqual(self.titles(app), ["Two"])
            app.start_analysis()
            await self.analyzed(app, pilot)
            self.assertEqual(self.titles(app), ["Two"])
            self.assertEqual(self.text(app, "#status"), app.review.status(True, "two"))

    async def test_filter_field_is_labelled_in_the_language(self):
        translations.set_language("de")
        app = self.tui.WorkbenchApp(None, None)
        async with app.run_test() as pilot:
            self.assertEqual(self.text(app, "#filter-label"), "Dateinamen filtern:")
            await self.started(app, pilot)
            await pilot.press("escape", "slash", "x")  # leave the folder choice; then typing works, nothing fails
            await pilot.pause(self.tui.FILTER_DELAY + 0.3)
            self.assertEqual(app.query_one("#filter").value, "x")

    # Step 8: questions and messages -------------------------------------------------------------

    async def ask(self, app, pilot, **options):
        """Opens a question and returns the list its answer will be added to."""
        answers = []
        options.setdefault("then", answers.append)
        app.ask(options.pop("kind", "question"), "Title?", "Really?", **options)
        await pilot.pause()
        return answers

    def buttons(self, app):
        from textual.widgets import Button

        return [str(button.label) for button in app.screen.query(Button)]

    async def test_question_shows_title_text_and_buttons_with_no_preselected(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            answers = await self.ask(app, pilot)
            self.assertTrue(app.question_open())
            self.assertEqual(self.text(app.screen, "#question-title"), "Title?")
            self.assertEqual(self.text(app.screen, "#question-text"), "Really?")
            self.assertEqual(self.buttons(app), ["Yes", "No"])
            self.assertEqual(str(app.focused.label), "No")
            self.assertIn("kind-question", app.screen.classes)
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(answers, [False])
            self.assertFalse(app.question_open())
            self.assertIs(app.focused, app.query_one("#games"))  # back to the list

    async def test_question_is_answered_with_the_arrows_or_a_click(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            answers = await self.ask(app, pilot)
            await pilot.press("left")
            self.assertEqual(str(app.focused.label), "Yes")
            await pilot.press("enter")
            await pilot.pause()
            answers2 = await self.ask(app, pilot)
            await pilot.click("#answer-0")
            await pilot.pause()
            answers3 = await self.ask(app, pilot)
            await pilot.click("#answer-1")
            await pilot.pause()
            self.assertEqual(answers + answers2 + answers3, [True, True, False])

    async def test_question_buttons_follow_the_language(self):
        for language, expected in (("de", ["Ja", "Nein"]), ("it", ["Sì", "No"]), ("ja", ["はい", "いいえ"])):
            translations.set_language(language)
            app = self.tui.WorkbenchApp(None, None)
            async with app.run_test() as pilot:
                await self.started(app, pilot)
                await self.ask(app, pilot)
                self.assertEqual(self.buttons(app), expected, language)
                app.show_message("info", "i", "i")
                await pilot.pause()
                self.assertEqual(self.buttons(app), ["OK"], language)

    async def test_escape_and_ctrl_q_answer_no_and_the_program_stays(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            answers = await self.ask(app, pilot, default=True)
            self.assertEqual(str(app.focused.label), "Yes")
            await pilot.press("escape")
            await pilot.pause()
            await self.ask(app, pilot, default=True, then=answers.append)
            await pilot.press("ctrl+q")
            await pilot.pause()
            await self.ask(app, pilot, then=answers.append)
            await pilot.press("q")  # q is no answer
            await pilot.pause()
            self.assertTrue(app.question_open())
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(answers, [False, False, False])
            self.assertTrue(app.is_running)

    async def test_keys_of_the_list_do_nothing_while_a_question_is_open(self):
        app = self.app_for(self.VIEW_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            before = app.selected_keys()
            await self.ask(app, pilot)
            await pilot.press("x", "k", "down", "shift+down", "tab", "3", "slash", "s", "f")
            await pilot.pause(self.tui.FILTER_DELAY + 0.3)
            self.assertTrue(app.question_open())
            self.assertEqual(app.review.moved_count(), 0)
            self.assertEqual(app.selected_keys(), before)
            self.assertEqual(app.scope, "marked")
            self.assertEqual(app.query_one("#filter").value, "")
            self.assertIn(str(app.focused.label), ("Yes", "No"))  # Tab only moved between the buttons
            await pilot.click(offset=(10, 6))  # where the list is: the question covers it
            await pilot.pause()
            self.assertTrue(app.question_open())
            self.assertEqual(app.selected_keys(), before)

    async def test_messages_have_ok_and_their_color(self):
        app = self.tui.WorkbenchApp(None, None)
        async with app.run_test() as pilot:
            await self.started(app, pilot)
            answers = []
            app.show_message("warning", "Careful", "Something [!] happened", then=answers.append)
            await pilot.pause()
            self.assertIn("kind-warning", app.screen.classes)
            self.assertEqual(self.text(app.screen, "#question-text"), "Something [!] happened")
            dot = app.screen.query_one("#question-dot").styles.color
            self.assertEqual(dot.hex.lower(), "#e5383b")
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(answers, [None])
            app.show_message("info", "Done", "3 file(s) deleted.")
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#question-dot").styles.color.hex.lower(), "#1a7f37")

    async def test_analysis_error_is_also_shown_as_a_message(self):
        def broken(_directory, _progress=None):
            raise ValueError("Configuration unreadable: broken")
        app = self.app_for({}, analyze=broken)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertTrue(app.question_open())
            self.assertEqual(self.text(app.screen, "#question-title"), "Analysis not possible")
            self.assertEqual(self.text(app.screen, "#question-text"), "Configuration unreadable: broken")
            await pilot.press("enter")
            await pilot.pause()
            self.assertFalse(app.question_open())

    async def test_quitting_after_changes_by_hand_asks_first(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("x", "q")
            await pilot.pause()
            self.assertTrue(app.question_open())
            self.assertEqual(self.text(app.screen, "#question-title"), "Discard changes?")
            await pilot.press("enter")  # No is preselected
            await pilot.pause()
            self.assertTrue(app.is_running)
            self.assertEqual(app.review.moved_count(), 1)
            await pilot.press("escape")  # Esc in the list also asks
            await pilot.pause()
            self.assertTrue(app.question_open())
            await pilot.press("left", "enter")
            await pilot.pause()
            self.assertFalse(app.is_running)
        self.assertEqual(len(list(app.directory.iterdir())), 4)  # nothing was deleted

    # Step 9: proceed ----------------------------------------------------------------------------

    def names(self, app):
        return sorted(path.name for path in app.directory.iterdir())

    def no_new_analysis(self, app):
        """After the first analysis: deleting must not read the folder again."""
        def fail(_directory, _progress=None):
            raise AssertionError("analyzed again")
        app.analyze = fail

    async def proceed(self, app, pilot, key="f12", answer="yes"):
        """Presses x (or Ctrl+L), answers the question and waits for the deletion and its message."""
        await pilot.press(key)
        await pilot.pause()
        self.assertTrue(app.question_open())
        await pilot.press(*(["left", "enter"] if answer == "yes" else ["enter"]))
        await app.workers.wait_for_complete()
        await pilot.pause()

    def other_folder(self, files=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name) / "other"
        folder.mkdir()
        for name, content in (files or {"Another (USA).bin": b"x", "Another (Japan).bin": b"y"}).items():
            (folder / name).write_bytes(content)
        return folder

    async def open_folder_choice(self, app, pilot, key="f"):
        await pilot.press(key)
        await pilot.pause()
        await pilot.pause()
        self.assertTrue(app.folder_open())
        return app.screen.query_one("#folder-tree"), app.screen.query_one("#folder-path")

    @staticmethod
    def same_folder(first, second):
        return os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second))

    async def test_folder_choice_opens_at_the_current_folder_with_its_subfolders(self):
        app = self.app_for(self.TWO_GAMES)
        for name in ("Sub B", "sub a", ".hidden"):
            (app.directory / name).mkdir()
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            tree, path = await self.open_folder_choice(app, pilot, key="f")
            self.assertTrue(self.same_folder(path.value, app.directory))
            node = tree.cursor_node
            self.assertTrue(self.same_folder(node.data["path"], app.directory))
            self.assertTrue(node.is_expanded)
            self.assertEqual([str(child.label) for child in node.children], ["sub a", "Sub B"])
            self.assertIs(app.focused, tree)
            self.assertEqual(self.text(app.screen, "#folder-title"), "Choose folder")
            roots = [child.data["path"] for child in tree.root.children]
            self.assertTrue(any(self.same_folder(root, Path.home()) for root in roots))
            self.assertTrue(any(root == Path(root.anchor) for root in roots))  # a drive, or / on Linux

    async def test_folder_is_chosen_in_the_tree_and_analyzed(self):
        app = self.app_for(self.TWO_GAMES)
        (app.directory / "More").mkdir()
        (app.directory / "More" / "Other (USA).bin").write_bytes(b"a")
        (app.directory / "More" / "Other (Japan).bin").write_bytes(b"b")
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            tree, path = await self.open_folder_choice(app, pilot)
            await pilot.press("right")  # to the first subfolder
            await pilot.pause()
            self.assertEqual(str(tree.cursor_node.label), "More")
            self.assertTrue(path.value.endswith("More"))
            more = app.directory / "More"
            await pilot.press("enter")
            await self.analyzed(app, pilot)
            self.assertFalse(app.folder_open())
            self.assertTrue(self.same_folder(app.directory, more))
            self.assertEqual(self.titles(app), ["Other"])
            self.assertIn("More", self.text(app, "#folder"))
            self.assertIs(app.focused, app.query_one("#games"))

    async def test_double_click_chooses_the_folder(self):
        app = self.app_for(self.TWO_GAMES)
        (app.directory / "More").mkdir()
        (app.directory / "More" / "Other (USA).bin").write_bytes(b"a")
        (app.directory / "More" / "Other (Japan).bin").write_bytes(b"b")
        more_folder = app.directory / "More"
        async with app.run_test(size=(100, 30)) as pilot:
            await self.analyzed(app, pilot)
            tree, path = await self.open_folder_choice(app, pilot)
            await pilot.press("right")  # the cursor on More
            await pilot.pause()
            more = tree.cursor_node
            self.assertEqual(str(more.label), "More")
            row = more.line - tree.scroll_offset.y
            await pilot.click(tree, offset=(12, row), times=2)
            await self.analyzed(app, pilot)
            self.assertFalse(app.folder_open())
            self.assertTrue(self.same_folder(app.directory, more_folder))
            self.assertEqual(self.titles(app), ["Other"])

    async def test_single_click_only_highlights_the_folder(self):
        app = self.app_for(self.TWO_GAMES)
        (app.directory / "More").mkdir()
        async with app.run_test(size=(100, 30)) as pilot:
            await self.analyzed(app, pilot)
            tree, path = await self.open_folder_choice(app, pilot)
            await pilot.press("right")
            await pilot.pause()
            row = tree.cursor_node.line - tree.scroll_offset.y
            await pilot.click(tree, offset=(12, row))
            await pilot.pause()
            self.assertTrue(app.folder_open())

    async def test_typed_path_is_taken_and_a_missing_one_is_refused(self):
        app = self.app_for(self.TWO_GAMES)
        other = self.other_folder()
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            _tree, path = await self.open_folder_choice(app, pilot)
            path.value = str(other / "missing")
            await pilot.click("#folder-select")
            await pilot.pause()
            self.assertTrue(app.question_open())
            self.assertIn("missing", self.text(app.screen, "#question-text"))
            self.assertIn("kind-error", app.screen.classes)
            await pilot.press("enter")
            await pilot.pause()
            self.assertTrue(app.folder_open())  # the choice stays open
            self.assertEqual(self.titles(app), ["A", "B"])
            path.value = f'"{other}"'  # pasted with quotes, as a file manager copies a path
            path.focus()
            await pilot.press("enter")
            await self.analyzed(app, pilot)
            self.assertFalse(app.folder_open())
            self.assertEqual(app.directory, other)
            self.assertEqual(self.titles(app), ["Another"])

    async def test_cancel_and_escape_change_nothing(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            folder, before = app.directory, app.review
            self.no_new_analysis(app)
            await self.open_folder_choice(app, pilot)
            await pilot.click("#folder-cancel")
            await pilot.pause()
            self.assertFalse(app.folder_open())
            await self.open_folder_choice(app, pilot)
            await pilot.press("escape")
            await pilot.pause()
            self.assertFalse(app.folder_open())
            self.assertTrue(app.is_running)
            self.assertEqual(app.directory, folder)
            self.assertIs(app.review, before)
            self.assertEqual(self.titles(app), ["A", "B"])
            self.assertIs(app.focused, app.query_one("#games"))

    async def test_keys_of_the_list_do_nothing_while_choosing_a_folder(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await self.open_folder_choice(app, pilot)
            await pilot.press("x", "k", "3", "slash", "f", "s", "tab")
            await pilot.pause()
            self.assertTrue(app.folder_open())
            self.assertFalse(app.question_open())
            self.assertEqual(app.review.moved_count(), 0)
            self.assertEqual(app.scope, "marked")
            self.assertEqual(app.query_one("#filter").value, "")
            self.assertEqual(len(app.screen_stack), 2)  # o did not open a second choice
        self.assertEqual(len(list(app.directory.iterdir())), 4)

    async def test_changes_by_hand_ask_before_choosing_another_folder(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("x", "f")
            await pilot.pause()
            self.assertTrue(app.question_open())
            self.assertIn("Choose another folder?", self.text(app.screen, "#question-text"))
            await pilot.press("enter")  # No
            await pilot.pause()
            self.assertFalse(app.folder_open())
            self.assertEqual(app.review.moved_count(), 1)
            await pilot.press("f", "left", "enter")  # Yes
            await pilot.pause()
            await pilot.pause()
            self.assertTrue(app.folder_open())

    async def test_without_a_folder_the_choice_opens_at_the_start(self):
        other = self.other_folder()
        config = rules_config()
        app = self.tui.WorkbenchApp(lambda directory, progress=None: rf.Review(
            rf.scan_directory(directory, config, progress), config), None, "marked",
            settings_path=other.with_name("settings.json"))
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.pause()
            self.assertTrue(app.folder_open())
            self.assertTrue(self.same_folder(app.screen.query_one("#folder-path").value, Path.home()))
            app.screen.query_one("#folder-path").value = str(other)
            app.screen.query_one("#folder-path").focus()
            await pilot.press("enter")
            await self.analyzed(app, pilot)
            self.assertEqual(self.titles(app), ["Another"])
            self.assertIn(str(other), self.text(app, "#folder"))

    async def test_folder_can_be_changed_during_analysis(self):
        other = self.other_folder()
        release = threading.Event()
        config = rules_config()
        seen = []

        def analyze(directory, progress=None):
            seen.append(directory)
            if directory != other:
                release.wait(10)  # the first folder hangs, as a large ZIP would
            return rf.Review(rf.scan_directory(directory, config), config)
        app = self.app_for(self.TWO_GAMES, analyze=analyze)
        async with app.run_test() as pilot:
            await pilot.pause()
            self.assertIsNone(app.review)  # still analyzing
            _tree, path = await self.open_folder_choice(app, pilot)
            path.value = str(other)
            path.focus()
            await pilot.press("enter")
            await pilot.pause(0.3)
            self.assertEqual(self.titles(app), ["Another"])
            release.set()
            await app.workers.wait_for_complete()
            await pilot.pause()
            self.assertEqual(self.titles(app), ["Another"])  # the old result came too late
            self.assertEqual(seen[1], other)
            self.assertNotEqual(seen[0], other)

    async def test_folders_are_read_only_when_opened_and_left_closes_them(self):
        app = self.app_for(self.TWO_GAMES)
        (app.directory / "Outer").mkdir()
        (app.directory / "Outer" / "Inner").mkdir()
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            tree, _path = await self.open_folder_choice(app, pilot)
            await pilot.press("right")
            await pilot.pause()
            outer = tree.cursor_node
            self.assertEqual(str(outer.label), "Outer")
            self.assertFalse(outer.data["loaded"])
            self.assertEqual(list(outer.children), [])
            await pilot.press("right")  # opens it
            await pilot.pause()
            self.assertTrue(outer.data["loaded"])
            self.assertEqual([str(child.label) for child in outer.children], ["Inner"])
            await pilot.press("right")  # into it
            await pilot.pause()
            inner = tree.cursor_node
            self.assertEqual(str(inner.label), "Inner")
            await pilot.press("right")  # has no subfolders: the arrow disappears
            await pilot.pause()
            self.assertFalse(inner.allow_expand)
            await pilot.press("left")  # to the parent
            await pilot.pause()
            self.assertIs(tree.cursor_node, outer)
            await pilot.press("left")  # closes it
            await pilot.pause()
            self.assertFalse(outer.is_expanded)

    async def test_folder_choice_speaks_the_language(self):
        translations.set_language("de")
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await self.open_folder_choice(app, pilot)
            from textual.widgets import Button
            self.assertEqual(self.text(app.screen, "#folder-title"), "Ordner wählen")
            self.assertEqual([str(button.label) for button in app.screen.query(Button)], ["Auswählen", "Abbrechen"])
            self.assertEqual(self.text(app.screen, "#folder-path-label"), "Pfad:")
            self.assertTrue(self.text(app.screen, "#folder-hint").startswith("Rechts oder Leertaste"))

    # Keys typed faster than the screen changes -------------------------------------------------

    _CHARACTERS = {"slash": "/", "enter": "\r", "escape": "\x1b", "space": " ", "left": None, "right": None,
                   "down": None, "up": None, "tab": "\t"}

    async def burst(self, app, pilot, *keys):
        """Sends the keys at once, as tmux, a paste or a fast typist does; Pilot's press waits after each one."""
        from textual import events

        for key in keys:
            app.post_message(events.Key(key, self._CHARACTERS.get(key, key)))
        await pilot.pause(0.3)
        await pilot.pause()

    async def test_letters_typed_right_after_slash_go_into_the_filter(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await self.burst(app, pilot, "slash", *"xkf", "s")
            self.assertEqual(app.query_one("#filter").value, "xkfs")
            self.assertEqual(app.review.moved_count(), 0)
            self.assertFalse(app.question_open())
            self.assertFalse(app.folder_open())
            await self.burst(app, pilot, "escape", "x")  # back in the list at once: the x acts there
            self.assertEqual(app.query_one("#filter").value, "")
            self.assertEqual(app.review.moved_count(), 1)

    async def test_filter_typed_ahead_then_enter_and_d_act_in_order(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await self.burst(app, pilot, "slash", *"two", "enter", "x")
            self.assertEqual(self.titles(app), ["Two"])
            one, two = app.review.results
            self.assertEqual(app.review._moved_count([one]), 0)
            self.assertEqual(app.review._moved_count([two]), 1)

    async def test_tab_and_slash_typed_ahead_act_in_order(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await self.burst(app, pilot, "slash", *"two", "tab", "x")
            self.assertEqual(self.titles(app), ["Two"])
            one, two = app.review.results
            self.assertEqual(app.review._moved_count([one]), 0)
            self.assertEqual(app.review._moved_count([two]), 1)  # the d after Tab acted in the list
            self.assertEqual(app.query_one("#filter").value, "two")
            # The first "/" arrives at the field after a Tab has left it: it must come back into it,
            # select "two", and the second "/" replaces that.
            await self.burst(app, pilot, "slash", "tab", "slash", "slash")
            self.assertEqual(app.query_one("#filter").value, "/")
            self.assertIs(app.focused, app.query_one("#filter"))

    async def test_answer_typed_ahead_reaches_the_question(self):
        app = self.app_for({"Title (USA).bin": b"a", "Title (Japan).bin": b"b"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await self.burst(app, pilot, "f12", "enter")  # the message about the game repository, then OK
            await app.workers.wait_for_complete()
            await pilot.pause()
            self.assertFalse(app.question_open())
            self.assertEqual(self.names(app), ["Title (Japan).bin", "Title (USA).bin"])  # nothing deleted

    async def test_keys_typed_ahead_after_o_stay_in_the_folder_choice(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await self.burst(app, pilot, "f", "x", "k", "s")
            self.assertTrue(app.folder_open())
            self.assertFalse(app.question_open())
            self.assertEqual(app.review.moved_count(), 0)
            await self.burst(app, pilot, "escape", "x")
            self.assertFalse(app.folder_open())
            self.assertEqual(app.review.moved_count(), 1)

    # Step 11: settings -------------------------------------------------------------------------

    def app_with_settings(self, content='{"language": "en", "region_priority": ["USA", "Japan"]}'):
        """An app with a configuration file, which the analysis reads again each time, as main does."""
        folder = self.demo_folder({"Title (USA).bin": b"a", "Title (Japan).bin": b"b"})
        path = folder.with_name("redundanz_config.json")
        path.write_text(content, encoding="utf-8")

        def analyze(directory, progress=None):
            config = rf.Config.load(path)
            return rf.Review(rf.scan_directory(directory, config, progress), config, str(path))
        return self.tui.WorkbenchApp(analyze, folder, "marked", rf.ConfigFile(path),
                                     settings_path=folder.with_name("settings.json"))

    async def open_settings(self, app, pilot, key="s"):
        await pilot.press(key)
        await pilot.pause()
        await pilot.pause()
        self.assertTrue(app.settings_open())
        return app.screen

    def region_texts(self, screen):
        listing = screen.query_one("#regions")
        return [str(listing.get_option_at_index(index).prompt) for index in range(listing.option_count)]

    async def test_settings_show_and_change_the_delete_keywords(self):
        app = self.app_with_settings(
            '{"language": "en", "region_priority": ["USA", "Japan", "none", "Beta"], "delete_tags": ["Hack"]}')
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            before = app.review
            screen = await self.open_settings(app, pilot)
            self.assertEqual(self.text(screen, "#tags-label"),
                             "Delete keywords (separated by commas; their files are discarded):")
            self.assertEqual(self.text(screen, "#regions-label"),
                             "Priority (best first; extra info such as Beta after none):")  # may wrap on screen
            self.assertEqual(screen.tag_list(), ["Hack"])
            screen.query_one("#tags").value = "Hack, Hacks"
            await pilot.press("ctrl+s")
            await self.analyzed(app, pilot)
            self.assertFalse(app.settings_open())
            self.assertIsNot(app.review, before)  # a new delete keyword analyzes again
            self.assertEqual(rf.Config.load(app.config_file.path).delete_tags, ["Hack", "Hacks"])

    async def test_settings_switch_between_plain_file_and_zip_file(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 40)) as pilot:
            await self.analyzed(app, pilot)
            before = app.review
            screen = await self.open_settings(app, pilot)
            self.assertEqual(self.text(screen, "#prefer-label"), "Same game as a plain file and as a ZIP file:")
            self.assertTrue(screen.query_one("#prefer-false").value)
            self.assertFalse(screen.prefers_zip())
            screen.query_one("#prefer-true").value = True
            await pilot.pause()
            self.assertTrue(screen.prefers_zip())
            self.assertEqual(screen.language_code(), "en")  # the other radio set leaves the language alone
            await pilot.press("ctrl+s")
            await self.analyzed(app, pilot)
            self.assertFalse(app.settings_open())
            self.assertIsNot(app.review, before)
            self.assertTrue(rf.Config.load(app.config_file.path).prefer_zip)

    async def test_settings_of_an_old_file_show_its_low_priority_tags_and_saving_drops_them(self):
        app = self.app_with_settings('{"language": "en", "region_priority": ["Germany", "USA", "none", "Japan"], '
                                     '"delete_tags": [], "low_priority_tags": ["Beta", "Proto"]}')
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            screen = await self.open_settings(app, pilot)
            self.assertEqual(screen.region_list(), ["Germany", "USA", "none", "Japan", "Beta", "Proto"])
            self.assertEqual(self.region_texts(screen), ["Germany", "USA", "none", "Japan", "Beta", "Proto"])
            self.assertEqual(screen.tag_list(), [])  # the file's own empty list stays
            screen.query_one("#tags").value = "Hack, Hacks"
            await pilot.press("ctrl+s")
            await self.analyzed(app, pilot)
            text = app.config_file.path.read_text(encoding="utf-8")
            self.assertNotIn("low_priority_tags", text)
            loaded = rf.Config.load(app.config_file.path)
            self.assertEqual(loaded.region_priority, ["Germany", "USA", "none", "Japan", "Beta", "Proto"])
            self.assertEqual(loaded.delete_tags, ["Hack", "Hacks"])

    async def test_without_a_configuration_file_e_does_nothing(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("s", "s")
            await pilot.pause()
            self.assertFalse(app.settings_open())
            self.assertFalse(app.question_open())

    async def test_settings_show_the_current_values(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            screen = await self.open_settings(app, pilot, key="s")
            self.assertEqual(self.text(screen, "#settings-title"), "Settings")
            self.assertIn("redundanz_config.json", self.text(screen, "#settings-file"))
            self.assertTrue(screen.query_one("#language-en").value)
            self.assertEqual(screen.language_code(), "en")
            self.assertEqual(screen.region_list(), ["USA", "Japan"])
            self.assertEqual(self.region_texts(screen), ["USA", "Japan"])
            self.assertEqual(screen.tag_list(), rf.DEFAULT_CONFIG["delete_tags"])
            self.assertIs(app.focused, screen.query_one("#new-region"))  # as in the window
            await pilot.press("s")  # typed into the field; no second settings screen
            self.assertEqual(screen.query_one("#new-region").value, "s")
            self.assertEqual(len(app.screen_stack), 2)

    async def test_regions_are_moved_added_and_removed(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            screen = await self.open_settings(app, pilot)
            listing = screen.query_one("#regions")
            listing.highlighted = 1
            screen.set_focus(listing)
            await pilot.press("shift+up")
            self.assertEqual(screen.region_list(), ["Japan", "USA"])
            self.assertEqual(listing.highlighted, 0)
            await pilot.press("shift+up")  # already at the top: nothing changes
            self.assertEqual(screen.region_list(), ["Japan", "USA"])
            await pilot.click("#region-down")  # the buttons do the same
            await pilot.pause()
            self.assertEqual(screen.region_list(), ["USA", "Japan"])
            await pilot.click("#region-up")
            await pilot.pause()
            field = screen.query_one("#new-region")
            screen.set_focus(field)
            field.value = " Germany "
            await pilot.press("enter")
            field.value = "usa"
            await pilot.press("enter")  # already there: highlighted instead of added twice
            self.assertEqual(screen.region_list(), ["Japan", "USA", "Germany"])
            self.assertEqual(self.region_texts(screen), ["Japan", "USA", "Germany"])
            self.assertEqual(listing.highlighted, 1)
            self.assertEqual(field.value, "")
            screen.set_focus(listing)
            await pilot.press("delete")
            self.assertEqual(screen.region_list(), ["Japan", "Germany"])
            field.value = "Europe [!]"
            await pilot.click("#region-add")
            await pilot.pause()
            self.assertEqual(self.region_texts(screen)[-1], "Europe [!]")  # brackets stay literal
            await pilot.click("#region-remove")
            await pilot.pause()
            self.assertEqual(screen.region_list(), ["Japan", "Germany"])

    async def test_saving_writes_the_file_and_analyzes_again(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            self.assertEqual(self.text(app, "#status"), app.review.status(False, ""))
            before = app.review
            screen = await self.open_settings(app, pilot)
            listing = screen.query_one("#regions")
            listing.highlighted = 1
            screen.set_focus(listing)
            await pilot.press("shift+up")
            screen.query_one("#tags").value = "Beta, Proto"
            await pilot.press("ctrl+s")
            await self.analyzed(app, pilot)
            self.assertFalse(app.settings_open())
            self.assertFalse(app.question_open())  # the language stayed the same: no message
            values = app.config_file.read()
            self.assertEqual(values["region_priority"], ["Japan", "USA"])
            self.assertEqual(values["delete_tags"], ["Beta", "Proto"])
            self.assertIsNot(app.review, before)  # analyzed again with the new rules
            self.assertEqual(app.review.config.region_priority, ["Japan", "USA"])
            self.assertIn("+ Title (Japan).bin", self.row_texts(app))
            self.assertIs(app.focused, app.query_one("#games"))

    async def test_new_language_is_announced_for_the_next_start(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            before = app.review
            await self.open_settings(app, pilot)
            await pilot.click("#language-it")
            await pilot.pause()
            await pilot.click("#settings-save")
            await pilot.pause()
            self.assertEqual(app.config_file.read()["language"], "it")
            self.assertTrue(app.question_open())
            self.assertEqual(self.text(app.screen, "#question-title"), "Language changed")
            self.assertIn("next start", self.text(app.screen, "#question-text"))
            await pilot.press("enter")
            await pilot.pause()
            self.assertIs(app.review, before)  # priority and tags are unchanged: nothing to analyze again
            self.assertEqual(translations.current_language(), "en")  # the open program keeps its language

    async def test_saving_asks_before_dropping_changes_by_hand(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("x")
            original = app.config_file.path.read_text(encoding="utf-8")
            screen = await self.open_settings(app, pilot)
            screen.query_one("#regions").highlighted = 1
            screen.set_focus(screen.query_one("#regions"))
            await pilot.press("shift+up", "ctrl+s")
            await pilot.pause()
            self.assertTrue(app.question_open())
            self.assertIn("Save the settings and scan again?", self.text(app.screen, "#question-text"))
            await pilot.press("enter")  # No
            await pilot.pause()
            self.assertEqual(app.config_file.path.read_text(encoding="utf-8"), original)
            self.assertTrue(app.settings_open())
            self.assertEqual(app.review.moved_count(), 1)
            await pilot.press("ctrl+s")
            await pilot.pause()
            await pilot.press("left", "enter")  # Yes
            await self.analyzed(app, pilot)
            self.assertFalse(app.settings_open())
            self.assertEqual(app.config_file.read()["region_priority"], ["Japan", "USA"])
            self.assertEqual(app.review.moved_count(), 0)

    async def test_wrong_settings_are_reported_and_the_settings_stay_open(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            original = app.config_file.path.read_text(encoding="utf-8")
            screen = await self.open_settings(app, pilot)
            screen.set_focus(screen.query_one("#regions"))
            await pilot.press("delete", "delete")
            self.assertEqual(screen.region_list(), [])
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertIn("kind-error", app.screen.classes)
            self.assertEqual(self.text(app.screen, "#question-title"), "Settings not saved")
            self.assertIn("at least one region", self.text(app.screen, "#question-text"))
            await pilot.press("enter")
            await pilot.pause()
            self.assertIs(app.screen, screen)
            screen.query_one("#new-region").value = "USA"
            screen.add_region()
            screen.query_one("#tags").value = "Beta, beta"
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertIn('"beta" appears more than once', self.text(app.screen, "#question-text"))
            await pilot.press("escape")  # OK
            await pilot.pause()
            self.assertIs(app.screen, screen)
            self.assertEqual(app.config_file.path.read_text(encoding="utf-8"), original)

    async def test_broken_configuration_is_not_opened_for_editing(self):
        app = self.app_with_settings("{not json")
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)  # the analysis reports it too
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("s")
            await pilot.pause()
            self.assertFalse(app.settings_open())
            self.assertTrue(app.question_open())
            self.assertEqual(self.text(app.screen, "#question-title"), "Settings not saved")
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(app.config_file.path.read_text(encoding="utf-8"), "{not json")

    async def test_list_is_locked_while_the_settings_are_open(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            screen = await self.open_settings(app, pilot)
            screen.set_focus(screen.query_one("#regions"))
            await pilot.press("x", "k", "f", "s", "3", "slash", "r")
            await pilot.pause()
            self.assertIs(app.screen, screen)
            self.assertEqual(app.review.moved_count(), 0)
            self.assertEqual(app.scope, "marked")
            self.assertEqual(app.query_one("#filter").value, "")
            self.assertEqual(len(app.screen_stack), 2)
            await pilot.press("tab")  # Tab moves between the fields
            self.assertIsNot(app.focused, screen.query_one("#regions"))
            self.assertIs(app.focused.screen, screen)
            screen.set_focus(screen.query_one("#tags"))
            await self.burst(app, pilot, *"xkf")  # typed into the field, also when fast
            self.assertTrue(screen.query_one("#tags").value.endswith("xkf"))
            self.assertEqual(app.review.moved_count(), 0)
        self.assertEqual(len(list(app.directory.iterdir())), 2)

    async def test_escape_and_ctrl_e_close_only_the_settings(self):
        app = self.app_with_settings()
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            original = app.config_file.path.read_text(encoding="utf-8")
            screen = await self.open_settings(app, pilot)
            screen.query_one("#tags").value = "Changed"
            await pilot.press("escape")
            await pilot.pause()
            self.assertFalse(app.settings_open())
            self.assertTrue(app.is_running)
            self.assertIs(app.focused, app.query_one("#games"))
            await self.open_settings(app, pilot)
            self.assertNotEqual(app.screen.query_one("#tags").value, "Changed")  # nothing was kept
            await pilot.press("ctrl+e")
            await pilot.pause()
            self.assertFalse(app.settings_open())
            await self.open_settings(app, pilot)
            await pilot.click("#settings-cancel")
            await pilot.pause()
            self.assertFalse(app.settings_open())
            self.assertEqual(app.config_file.path.read_text(encoding="utf-8"), original)

    async def test_settings_speak_the_language(self):
        translations.set_language("de")
        app = self.app_with_settings('{"language": "de", "region_priority": ["USA", "Japan"]}')
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            screen = await self.open_settings(app, pilot)
            from textual.widgets import Button, RadioButton
            self.assertEqual(self.text(screen, "#settings-title"), "Einstellungen")
            self.assertEqual([str(button.label) for button in screen.query(Button)],
                             ["Speichern", "Abbrechen", "Hoch", "Runter", "Entfernen", "Hinzufügen", "ScreenScraper..."])
            self.assertEqual([str(button.label) for button in screen.query(RadioButton)],
                             ["English", "Deutsch", "Italiano", "Español", "Français", "日本語",
                              "Normale Datei behalten", "ZIP-Datei behalten",
                              "Ja, bevorzugt behalten",
                              "Nein, nur ein Hinweis in der Liste"])
            self.assertEqual(self.text(screen, "#prefer-label"),
                             "Gleiches Spiel als normale Datei und als ZIP-Datei:")
            self.assertTrue(screen.query_one("#language-de").value)
            self.assertTrue(self.text(screen, "#settings-hint").startswith("Umschalt+Hoch/Runter"))

    # Step 12: colors and fallbacks --------------------------------------------------------------

    @staticmethod
    def strips(app):
        """The rows Textual would draw on the terminal now, with their styles."""
        return app.screen._compositor.render_strips()

    def screen_lines(self, app):
        return [strip.text for strip in self.strips(app)]

    async def visit_every_screen(self, app, pilot, check):
        """Calls check(name) on the list, a question, the folder choice and the settings."""
        await self.analyzed(app, pilot)
        await pilot.press("shift+down", "down", "x")  # a moved row and a selection
        check("list")
        app.show_message("warning", "Careful", "Something happened")
        await pilot.pause()
        check("question")
        await pilot.press("enter")
        await pilot.pause()
        await self.open_folder_choice(app, pilot)
        check("folder choice")
        await pilot.press("escape")
        await pilot.pause()
        await self.open_settings(app, pilot)
        check("settings")
        await pilot.press("escape")
        await pilot.pause()

    def colored_app(self, **options):
        # Without NO_COLOR: Textual would put a gray filter over everything (this shell sets it).
        with mock.patch.dict(os.environ):
            os.environ.pop("NO_COLOR", None)
            app = self.app_with_settings()
        app.ascii, app.colors16 = options.get("ascii", False), options.get("colors16", False)
        (app.directory / "Other (USA).bin").write_bytes(b"c")
        (app.directory / "Other (Japan).bin").write_bytes(b"d")
        return app

    async def test_games_are_not_striped_the_background_stays_black(self):
        # Unlike the window: the user prefers black behind every game.
        with mock.patch.dict(os.environ):
            os.environ.pop("NO_COLOR", None)  # else Textual draws everything gray
            app = self.app_for(self.VIEW_GAMES, scope="all")
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("tab", "x")  # a selected and moved row in the second game
            table = app.query_one("#games")
            from rich.style import Style

            def background(key):
                color = table._get_row_style(table.get_row_index(key), Style()).bgcolor
                return color.name if color else None
            moved = {key for key in app.files if app.files[key][1].moved}
            plain = [key for key in app._keys() if key not in table.selected and key not in moved]
            self.assertEqual({background(key) for key in plain}, {None})  # the table's own black
            self.assertEqual(background(app.cursor_key()), "#0a4a8a")
            table.set_selection(())
            self.assertEqual({background(key) for key in moved}, {"#5c4400"})
            lines = self.screen_lines(app)
            strips = self.strips(app)
            row = next(index for index, line in enumerate(lines) if "Other" in line)
            self.assertEqual({segment.style.bgcolor.name for segment in strips[row] if segment.style.bgcolor},
                             {"#000000"})

    @staticmethod
    def as_16_colors(color):
        """The ANSI color number a 16-color terminal gets for this color, as Rich converts it."""
        from rich.color import ColorSystem, ColorType

        if color is None or color.type == ColorType.DEFAULT:
            return None
        return color.downgrade(ColorSystem.STANDARD).number

    async def test_16_colors_are_exact_and_backgrounds_fit_the_console(self):
        from rich._palettes import STANDARD_PALETTE

        standard = {f"#{r:02x}{g:02x}{b:02x}" for r, g, b in STANDARD_PALETTE._colors[:16]}
        app = self.colored_app(colors16=True)
        async with app.run_test(size=(110, 32)) as pilot:
            def check(name):
                between, bright_backgrounds = set(), set()
                for strip in self.strips(app):
                    for segment in strip:
                        style = segment.style
                        for where, color in (("fg", style.color), ("bg", style.bgcolor)) if style else ():
                            if color is None or self.as_16_colors(color) is None:
                                continue
                            if color.get_truecolor().hex not in standard:  # would be rounded: not ours
                                between.add((where, color.get_truecolor().hex, segment.text.strip()[:15]))
                            if where == "bg" and self.as_16_colors(color) > 7:
                                bright_backgrounds.add((color.get_truecolor().hex, segment.text.strip()[:15]))
                self.assertEqual(between, set(), name)
                self.assertEqual(bright_backgrounds, set(), name)  # the Linux console has 8 of them
            await self.visit_every_screen(app, pilot, check)
            self.assertTrue(app.has_class("-colors16"))

    async def test_16_colors_keep_selection_moved_rows_and_title_apart(self):
        app = self.colored_app(colors16=True)
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("x", "down")  # the first file moved by hand, the cursor one below
            lines = self.screen_lines(app)
            strips = self.strips(app)

            def background_of(text):
                row = next(index for index, line in enumerate(lines) if text in line)
                segment = next(segment for segment in strips[row] if text[:4] in segment.text)
                return self.as_16_colors(segment.style.bgcolor)

            moved = app.files[next(key for key in app.files if app.files[key][1].moved)][1].path.name
            cursor = str(app.query_one("#games").get_row(app.cursor_key())[0]).strip()
            # ANSI 2 green, 3 brown (yellow), 4 blue: three different colors, as in the window.
            self.assertEqual(background_of("Rom Cleanup Workbench"), 2)
            self.assertEqual(background_of("Showing:"), 2)
            self.assertEqual(background_of(moved), 3)
            # ANSI 3 is yellow in PuTTY: the text on it must be black, also the note and the size.
            row = next(index for index, line in enumerate(lines) if moved in line)
            colors = {self.as_16_colors(segment.style.color) for segment in strips[row] if segment.text.strip()}
            self.assertEqual(colors, {0})
            self.assertEqual(background_of(cursor), 4)
            self.assertIn(background_of("Filter"), (0, None))  # the label; the field itself is light gray

    async def test_kept_files_are_green_and_marked_files_red(self):
        for colors16, green, red in ((False, "#3fb950", "#ff6b6b"), (True, "#00aa00", "#ff5555")):
            app = self.colored_app(colors16=colors16)
            async with app.run_test(size=(110, 32)) as pilot:
                await self.analyzed(app, pilot)
                table = app.query_one("#games")
                for key, (result, entry) in app.files.items():
                    cell = table.get_row(key)[0]
                    wanted = green if entry in result.keep else red
                    self.assertIn(wanted, str(cell.style), (colors16, entry.path.name))

    async def test_ascii_mode_draws_only_ascii_on_every_screen(self):
        app = self.colored_app(ascii=True, colors16=True)
        app.directory.with_name("redundanz_config.json").write_text(
            '{"language": "en", "region_priority": ["USA", "Japan"]}', encoding="utf-8")
        async with app.run_test(size=(110, 32)) as pilot:
            def check(name):
                text = "\n".join(self.screen_lines(app))
                # The settings name the languages in their own script; that is text, not drawing.
                text = text.replace("Español", "").replace("Français", "").replace("日本語", "")
                self.assertEqual(sorted({char for char in text if ord(char) > 127}), [], name)
            await self.visit_every_screen(app, pilot, check)
            self.assertIn("(*)", "\n".join(self.screen_lines(app)))
            app.show_message("info", "Done", "OK")
            await pilot.pause()
            self.assertIn("+---", "\n".join(self.screen_lines(app)))  # an ASCII frame around the question
        from textual.scrollbar import ScrollBar, ScrollBarRender
        self.assertIs(ScrollBar.renderer, ScrollBarRender)  # set back when the program ends

    async def test_ascii_folder_tree_and_progress_bar(self):
        app = self.app_for(self.TWO_GAMES, ascii=True)
        (app.directory / "Sub").mkdir()
        async with app.run_test(size=(100, 30)) as pilot:
            await self.analyzed(app, pilot)
            progress = app.query_one("#progress")
            progress.display = True
            progress.update(total=4, progress=2)
            await pilot.pause()
            row = next(line for line in self.screen_lines(app) if "=" in line)
            self.assertIn("50%", row)
            self.assertNotIn("━", row)
            progress.display = False
            await self.open_folder_choice(app, pilot)
            text = "\n".join(self.screen_lines(app))
            self.assertIn("`-", text)
            self.assertNotIn("▶", text)
            self.assertNotIn("├", text)

    async def test_japanese_rows_keep_their_width_and_the_columns_line_up(self):
        from rich.cells import cell_len

        translations.set_language("ja")
        files = {"ゼルダの伝説 (Japan).bin": b"x" * 3000, "ゼルダの伝説 (USA).bin": b"x" * 2000,
                 "Mario (USA).bin": b"x" * 5000, "Mario (Japan).bin": b"x" * 4000}
        app = self.app_for(files, scope="all")
        async with app.run_test(size=(80, 24)) as pilot:
            await self.analyzed(app, pilot)
            strips = self.strips(app)
            self.assertTrue(all(strip.cell_length == 80 for strip in strips))
            unit = translations.tr("unit.kb")
            ends = set()
            for line in self.screen_lines(app):
                if f" {unit}" in line and (".bin" in line):
                    ends.add(cell_len(line[:line.index(f" {unit}")]))
            self.assertEqual(len(ends), 1, ends)  # the size column is right-aligned in every row
            self.assertIn("ゼルダの伝説", "\n".join(self.screen_lines(app)))
            await self.open_folder_choice(app, pilot)
            self.assertTrue(all(strip.cell_length == 80 for strip in self.strips(app)))

    def test_ascii_and_16_colors_are_chosen_from_the_terminal(self):
        ascii_mode, colors = self.tui.wants_ascii, self.tui.wants_16_colors
        self.assertTrue(ascii_mode({"TERM": "linux", "LANG": "de_DE.UTF-8"}))
        self.assertTrue(ascii_mode({"TERM": "vt100"}))
        self.assertTrue(ascii_mode({"TERM": "xterm", "LANG": "de_DE.ISO-8859-1"}))
        self.assertTrue(ascii_mode({"TERM": "xterm", "LANG": "en_US"}))  # Latin-1 without a charset
        self.assertTrue(ascii_mode({"TERM": "xterm", "LC_ALL": "en_US.ISO-8859-15", "LANG": "en_US.UTF-8"}))
        self.assertFalse(ascii_mode({"TERM": "xterm-256color", "LANG": "de_DE.UTF-8"}))
        self.assertFalse(ascii_mode({"TERM": "xterm-256color", "LC_CTYPE": "C.utf8"}))
        # Python replaces a locale that is not installed by LC_CTYPE=C.UTF-8 itself: LANG counts.
        self.assertTrue(ascii_mode({"TERM": "xterm-256color", "LANG": "en_US", "LC_CTYPE": "C.UTF-8"}))
        self.assertFalse(ascii_mode({"TERM": "xterm-256color", "LANG": "de_DE.UTF-8", "LC_CTYPE": "C.UTF-8"}))
        self.assertFalse(ascii_mode({"TERM": "xterm-256color", "LANG": "C"}))
        self.assertFalse(ascii_mode({}))  # Windows: no TERM, no locale variables
        self.assertTrue(colors("standard", {"TERM": "xterm"}))
        self.assertTrue(colors("256", {"TERM": "linux"}))
        self.assertTrue(colors("windows", {}))
        self.assertFalse(colors("256", {"TERM": "xterm-256color"}))
        self.assertFalse(colors("truecolor", {"TERM": "xterm-256color", "COLORTERM": "truecolor"}))
        self.assertFalse(colors(None, {"TERM": "dumb"}))  # no colors at all: nothing to replace

    def test_run_tui_detects_or_takes_the_modes(self):
        seen = []
        with mock.patch.object(self.tui.WorkbenchApp, "run", lambda app: seen.append((app.ascii, app.colors16))), \
                mock.patch.object(self.tui, "wants_ascii", return_value=True), \
                mock.patch.object(self.tui, "wants_16_colors", return_value=True):
            self.tui.run_tui(None, None)
            self.tui.run_tui(None, None, None, None, False)
        with mock.patch.object(self.tui.WorkbenchApp, "run", lambda app: seen.append((app.ascii, app.colors16))), \
                mock.patch.object(self.tui, "wants_ascii", return_value=False), \
                mock.patch.object(self.tui, "wants_16_colors", return_value=False):
            self.tui.run_tui(None, None, None, None, True)
        self.assertEqual(seen, [(True, True), (False, True), (True, False)])

    async def test_r_and_f5_read_the_folder_again(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            self.assertEqual(self.titles(app), ["A", "B"])
            (app.directory / "C (USA).bin").write_bytes(b"e")
            (app.directory / "C (Japan).bin").write_bytes(b"f")
            await pilot.press("r")
            await self.analyzed(app, pilot)
            self.assertEqual(self.titles(app), ["A", "B", "C"])
            (app.directory / "C (Japan).bin").unlink()
            await pilot.press("f5")
            await self.analyzed(app, pilot)
            self.assertEqual(self.titles(app), ["A", "B"])

    async def test_analyzing_again_asks_after_changes_by_hand(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            before = app.review
            await pilot.press("x", "r")
            await pilot.pause()
            self.assertTrue(app.question_open())
            self.assertIn("Scan again?", self.text(app.screen, "#question-text"))
            await pilot.press("enter")  # No
            await pilot.pause()
            self.assertIs(app.review, before)
            self.assertEqual(app.review.moved_count(), 1)
            await pilot.press("r", "left", "enter")  # Yes
            await self.analyzed(app, pilot)
            self.assertIsNot(app.review, before)
            self.assertEqual(app.review.moved_count(), 0)

    async def test_r_is_typed_in_fields_and_does_nothing_without_a_folder(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            before = app.review
            await pilot.press("slash", "r")
            await pilot.pause()
            self.assertEqual(app.query_one("#filter").value, "r")
            self.assertIs(app.review, before)
        empty = self.tui.WorkbenchApp(None, None)
        async with empty.run_test() as pilot:
            await self.started(empty, pilot)
            await pilot.press("escape", "r")  # leave the folder choice; no folder: nothing to analyze
            await pilot.pause()
            self.assertEqual(self.text(empty, "#status"), translations.tr("window.choose_folder_status"))

    # A game's title row and the blinking "Nothing to do." --------------------------------------

    async def test_title_row_is_bold_and_dashed_to_the_right_edge(self):
        app = self.app_for({"Pac-Man (USA).nes": b"a", "PacMan (Japan).nes": b"b",
                            "Tetris (USA).gb": b"c", "Tetris (Japan).gb": b"d"})
        async with app.run_test(size=(90, 24)) as pilot:
            await self.analyzed(app, pilot)
            await pilot.pause()
            lines = self.screen_lines(app)
            strips = self.strips(app)
            pac = next(index for index, line in enumerate(lines) if line.startswith(" Pac-Man "))
            tetris = next(index for index, line in enumerate(lines) if line.startswith(" Tetris "))
            self.assertRegex(lines[pac], r"^ Pac-Man -+ Different spellings of the name -+$")
            self.assertRegex(lines[tetris], r"^ Tetris -+$")  # no note: dashes all the way
            self.assertEqual(len(lines[tetris]), 90)  # up to the right edge
            for row in (pac, tetris):
                self.assertTrue(all(segment.style.bold for segment in strips[row] if segment.text.strip()))
            # The file rows keep their columns: the sizes end in the same place, before the notes.
            sizes = {line.index("KB") for line in lines if "KB" in line}
            self.assertEqual(len(sizes), 1)
            self.assertEqual(self.titles(app), ["Pac-Man", "Tetris"])

    async def test_dashed_line_follows_the_width_of_the_terminal(self):
        app = self.app_for({"Tetris (USA).gb": b"c", "Tetris (Japan).gb": b"d"})
        async with app.run_test(size=(70, 20)) as pilot:
            await self.analyzed(app, pilot)
            await pilot.pause()
            line = next(line for line in self.screen_lines(app) if line.startswith(" Tetris "))
            self.assertRegex(line, r"^ Tetris -+$")
            self.assertEqual(len(line), 70)
            await pilot.resize_terminal(100, 20)
            await pilot.pause()
            await pilot.pause()
            line = next(line for line in self.screen_lines(app) if line.startswith(" Tetris "))
            self.assertRegex(line, r"^ Tetris -+$")
            self.assertEqual(len(line), 100)

    LONG_NAMES = {
        "Street Fighter II' - Champion Edition (USA) (Rev 1).sfc": b"x" * 3000,
        "Street Fighter II' - Champion Edition (Japan).sfc": b"x" * 3000,
        "Mega Man X (USA).sfc": b"x" * 3000, "Mega Man X.cht": b"x" * 10,
    }

    async def test_notes_stay_visible_in_a_narrow_terminal(self):
        # PuTTY opens with 80 columns: the long names must not push the notes off the right edge.
        app = self.app_for(self.LONG_NAMES, scope="all")
        async with app.run_test(size=(80, 30)) as pilot:
            await self.analyzed(app, pilot)
            await pilot.pause()
            lines = self.screen_lines(app)
            text = "\n".join(lines)
            self.assertTrue(app.query_one("#games").columns_layout[3])  # wrapping
            self.assertIn("Suspected status or save file", " ".join(text.split()))  # wrapped, but all there
            self.assertTrue(all(strip.cell_length == 80 for strip in self.strips(app)))
            # A wrapped name goes on below the name, not at the left edge.
            first = next(index for index, line in enumerate(lines) if "+ Street Fighter" in line)
            self.assertTrue(lines[first + 1].startswith("       ") and lines[first + 1].strip())
            self.assertIn("KB", lines[first])  # the size stays next to the name
            sizes = {line.index("KB") for line in lines if "KB" in line}
            self.assertEqual(len(sizes), 1)  # and in one column

    async def test_wide_terminal_keeps_one_row_per_file(self):
        app = self.app_for(self.LONG_NAMES, scope="all")
        async with app.run_test(size=(220, 30)) as pilot:
            await self.analyzed(app, pilot)
            await pilot.pause()
            self.assertFalse(app.query_one("#games").columns_layout[3])
            line = next(line for line in self.screen_lines(app) if "+ Mega Man X.cht" in line)
            self.assertIn("Suspected status or save file", line)

    async def test_changing_the_width_lays_the_list_out_again_and_keeps_the_place(self):
        app = self.app_for(self.LONG_NAMES, scope="all")
        async with app.run_test(size=(220, 30)) as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("tab", "shift+down")
            cursor, selection = app.cursor_key(), app.selected_keys()
            await pilot.resize_terminal(80, 30)
            await pilot.pause()
            await pilot.pause()
            self.assertTrue(app.query_one("#games").columns_layout[3])
            self.assertEqual((app.cursor_key(), app.selected_keys()), (cursor, selection))
            await pilot.resize_terminal(220, 30)
            await pilot.pause()
            await pilot.pause()
            self.assertFalse(app.query_one("#games").columns_layout[3])
            self.assertEqual((app.cursor_key(), app.selected_keys()), (cursor, selection))

    async def test_16_colors_write_black_on_the_green_rows(self):
        app = self.colored_app(colors16=True)
        async with app.run_test(size=(110, 32)) as pilot:
            await self.analyzed(app, pilot)
            lines, strips = self.screen_lines(app), self.strips(app)
            for text in ("Folder:", "Showing:"):
                row = next(index for index, line in enumerate(lines) if text in line)
                segment = next(segment for segment in strips[row] if text[:4] in segment.text)
                self.assertEqual(self.as_16_colors(segment.style.bgcolor), 2, text)  # green
                self.assertEqual(self.as_16_colors(segment.style.color), 0, text)  # black

    async def test_old_keys_do_nothing_any_more(self):
        app = self.app_for(self.TWO_GAMES)
        app.config_file = rf.ConfigFile(app.directory.with_name("config.json"))
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("d", "p", "e", "o", "ctrl+l", "ctrl+e", "ctrl+o", "ctrl+f")
            await pilot.pause()
            self.assertEqual(app.review.moved_count(), 0)
            self.assertFalse(app.question_open())
            self.assertFalse(app.folder_open())
            self.assertFalse(app.settings_open())
            self.assertIs(app.focused, app.query_one("#games"))
            await pilot.press("x", "k")  # the new ones act: marked, then kept again
            self.assertEqual(app.review.moved_count(), 0)
            await pilot.press("x")
            self.assertEqual(app.review.moved_count(), 1)

    async def test_f1_and_question_mark_show_the_keys(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test(size=(110, 30)) as pilot:
            await self.analyzed(app, pilot)
            self.assertEqual(str(app.query_one("#short-keys").render()),
                             "x Discard   k Keep   Enter Game info   F12 Update the golden copy   F1 / ? Help: more keys")
            for key in ("f1", "question_mark"):
                await pilot.press(key)
                await pilot.pause()
                self.assertTrue(app.keys_open(), key)
                texts = " ".join(str(column.render()) for column in app.screen.query(".keys-column"))
                self.assertIn("Update the golden copy", texts)
                await pilot.press("x", "q")  # nothing acts behind the keys, and q does not quit
                await pilot.pause()
                self.assertTrue(app.is_running)
                self.assertEqual(app.review.moved_count(), 0)
                await pilot.press(key)  # the same key closes them
                await pilot.pause()
                self.assertFalse(app.keys_open(), key)

    async def test_c_shows_the_credits(self):
        app = self.app_for(self.TWO_GAMES)
        async with app.run_test(size=(110, 30)) as pilot:
            await self.analyzed(app, pilot)
            for key in ("c",):
                await pilot.press(key)
                await pilot.pause()
                self.assertTrue(app.question_open(), key)
                self.assertEqual(self.text(app.screen, "#question-title"), "Credits")
                text = self.text(app.screen, "#question-text")
                self.assertTrue(text.startswith("Idea: M. Kärcher\nProgramming: Claude Code\nGame data and media on request: ScreenScraper.fr\n"))
                self.assertIn("GNU General Public License", text)
                self.assertIn("copy of your own ROM collection", text)
                self.assertEqual(self.buttons(app), ["OK"])
                await pilot.press("enter")
                await pilot.pause()
                self.assertFalse(app.question_open())
            await pilot.press("slash", "c")  # in the filter field, c is a letter
            await pilot.pause()
            self.assertFalse(app.question_open())
            self.assertEqual(app.query_one("#filter").value, "c")

    async def test_nothing_to_do_blinks_with_the_terminal_attribute(self):
        app = self.app_for({"Alone (USA).bin": b"a"})
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            row = next(strip for strip in self.strips(app) if "Nothing to do." in strip.text)
            styles = [segment.style for segment in row if "Nothing" in segment.text]
            self.assertTrue(styles and all(style.blink and style.bold for style in styles))

    async def test_x_typed_in_the_filter_deletes_nothing(self):
        app = self.app_for(self.FILTER_GAMES)
        async with app.run_test() as pilot:
            await self.analyzed(app, pilot)
            await pilot.press("slash", "x", "enter")
            await pilot.pause()
            self.assertEqual(app.query_one("#filter").value, "x")
        self.assertEqual(len(list(app.directory.iterdir())), 4)

    def test_run_tui_ends_with_exit_code_1_after_an_error(self):
        with mock.patch.object(self.tui.WorkbenchApp, "run",
                               lambda app: setattr(app, "had_errors", True)):
            self.assertEqual(self.tui.run_tui(None, None), 1)
        with mock.patch.object(self.tui.WorkbenchApp, "run", lambda app: None):
            self.assertEqual(self.tui.run_tui(None, None), 0)

class GamelistTests(OverviewWindowBase):
    """The gamelist.xml of a platform: checked, then taken over into the database (input, not master)."""

    GAMELIST = """<?xml version="1.0" encoding="utf-8"?>
<gameList>
  <provider><system>nes</system><software>ARRM</software><web>https://example.org</web></provider>
  <game id="39870">
    <path>./Title (USA).nes</path>
    <name>Title</name>
    <desc>A game.</desc>
    <rating>0.3</rating>
    <releasedate>19840101T000000</releasedate>
    <players>1-2</players>
    <favorite>true</favorite>
    <playcount>4</playcount>
    <genreid>1538</genreid>
    <temporary>Clone Of : x</temporary>
    <wheel>./downloaded_images/Title (USA)-wheel.png</wheel>
    <logo>./downloaded_images/Title (USA)-wheel.png</logo>
    <image>./downloaded_images/Title (USA)-image.png</image>
    <video>./downloaded_images/Title (USA)-video.mp4</video>
  </game>
  <game><path>./Gone (USA).nes</path><name>Gone</name></game>
  <game><path>./Hacks/Hack.nes</path><name>Hack</name></game>
  <game><name>No path</name></game>
  <game><path>/home/pi/RetroPie/roms/nes/title (japan).NES</path><name>Old</name></game>
  <game><path>./Title (Japan).nes</path><name>Japan</name>
    <image>/userdata/roms/nes/downloaded_images/japan.png</image></game>
</gameList>
"""

    def setUp(self):
        super().setUp()
        self.fill()
        (self.roms / "nes" / "downloaded_images").mkdir()
        for name in ("Title (USA)-wheel.png", "Title (USA)-image.png", "japan.png"):
            self.write("nes", "downloaded_images/" + name, b"png")
        (self.roms / "nes" / "Hacks").mkdir()
        self.write("nes", "Hacks/Hack.nes", b"hack")
        self.write_gamelist(self.GAMELIST)

    def write_gamelist(self, text, nudge=0):
        path = self.roms / "nes" / "gamelist.xml"
        path.write_text(text, encoding="utf-8")
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + nudge))

    def read(self):
        import workbench_gamelist

        directory = self.roms / "nes"
        names = [path.name for path in rf.rom_files(directory)]
        return workbench_gamelist.read_gamelist(directory / "gamelist.xml", directory, names)

    def info(self):
        import workbench_db

        with workbench_db.Collection(self.roms) as collection:
            return collection.game_info("nes"), collection.gamelist_record("nes")

    def test_the_gamelist_is_not_a_rom(self):
        self.assertNotIn("gamelist.xml", [path.name for path in rf.rom_files(self.roms / "nes")])

    def test_fields_media_and_everything_else_are_read(self):
        gamelist = self.read()
        entry = next(item for item in gamelist.entries if item.rom == "Title (USA).nes")
        self.assertEqual(entry.xml_id, "39870")
        self.assertEqual(entry.values["rating"], 0.3)  # as it is, no rounding
        self.assertEqual(entry.values["release_date"], "1984-01-01")
        self.assertEqual(entry.values["players"], "1-2")
        self.assertEqual((entry.values["favorite"], entry.values["playcount"]), (1, 4))
        self.assertEqual([tag for tag, _text, _attrib in entry.extra], ["genreid", "temporary"])
        # One file in two categories; categories stay as they are.
        self.assertIn(("wheel", "downloaded_images/Title (USA)-wheel.png"), entry.media)
        self.assertIn(("logo", "downloaded_images/Title (USA)-wheel.png"), entry.media)
        self.assertEqual(gamelist.provider, [["system", "nes"], ["software", "ARRM"], ["web", "https://example.org"]])

    def test_what_does_not_check_out_is_reported_and_not_taken_over(self):
        gamelist = self.read()
        problems = {(item.kind, item.path) for item in gamelist.problems}
        self.assertIn(("media_missing", "./downloaded_images/Title (USA)-video.mp4"), problems)
        self.assertIn(("rom_missing", "./Gone (USA).nes"), problems)
        self.assertIn(("rom_not_in_list", "./Hacks/Hack.nes"), problems)
        self.assertIn(("no_path", "No path"), problems)
        self.assertNotIn("Gone (USA).nes", [entry.rom for entry in gamelist.entries])

    def test_paths_of_another_machine_and_another_spelling(self):
        gamelist = self.read()
        notes = {(item.kind, item.path) for item in gamelist.notes}
        # The old path names the Japanese file in other case: mapped (and the spelling differs).
        self.assertTrue(any(kind in ("mapped", "wrong_case") and "title (japan)" in path for kind, path in notes))
        self.assertIn(("mapped", "/userdata/roms/nes/downloaded_images/japan.png"), notes)
        japan = [entry for entry in gamelist.entries if entry.rom == "Title (Japan).nes"]
        self.assertEqual(len(japan), 1)  # two entries for one ROM: the last one counts
        self.assertEqual(japan[0].values["name"], "Japan")
        self.assertIn(("duplicate", "Title (Japan).nes"), {(item.kind, item.path) for item in gamelist.problems})
        self.assertEqual(japan[0].media, [("image", "downloaded_images/japan.png")])

    def test_broken_xml_takes_over_nothing(self):
        self.write_gamelist("<gameList><game><path>./x.nes</path>\n<desc>Tom & Jerry</desc></game></gameList>")
        gamelist = self.read()
        self.assertTrue(gamelist.unreadable)
        self.assertEqual([item.kind for item in gamelist.problems], ["xml_error"])
        self.assertEqual(gamelist.problems[0].line, 2)

    def test_a_scan_takes_it_over_and_the_overview_counts_it(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        info, record = self.info()
        self.assertEqual(sorted(info), ["Title (Japan).nes", "Title (USA).nes"])
        usa = info["Title (USA).nes"]
        self.assertEqual((usa["name"], usa["rating"], usa["favorite"], usa["xml_id"]), ("Title", 0.3, 1, "39870"))
        self.assertEqual(usa["media"]["logo"], usa["media"]["wheel"])
        self.assertEqual(record["entries"], 2)
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual((rows["nes"].info, rows["nes"].state), (2, "current"))
        self.assertEqual(rows["nes"].gamelist_problems, len(record["problems"]))
        self.assertEqual((rows["snes"].info, rows["snes"].gamelist_problems), (0, None))
        # Metadata: complete weighs what a game has (its best file counts): 10 of 14 points are 71 %.
        self.assertEqual((rows["nes"].games, rows["nes"].info_points, rows["nes"].complete), (1, 10, 71))
        self.assertEqual((rows["snes"].complete, rows["snes"].orphaned), (0, None))
        self.assertEqual(workbench_db.overview_totals(list(rows.values()), ("games", "complete", "orphaned")),
                         [2, 35, len(record["problems"])])  # 10 of 2 x 14 points
        self.assertIn("2 taken over", workbench_db.gamelist_summary(self.roms / "nes"))

    def test_complete_follows_information_added_by_hand_without_a_scan(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        snes = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}["snes"]
        self.assertEqual(snes.complete, 0)
        rom = next(path.name for path in (self.roms / "snes").iterdir() if path.is_file())
        with workbench_db.Collection(self.roms) as collection:
            collection.ensure_entries("snes", [rom])
            collection.save_edits("snes", rom, {"name": "Own"})
        snes = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}["snes"]
        self.assertEqual(snes.complete, 0)  # a name alone is no metadata
        with workbench_db.Collection(self.roms) as collection:
            collection.save_edits("snes", rom, {"description": "Own text", "developer": "Me"})
        snes = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}["snes"]
        self.assertEqual(snes.complete, 28)  # 3 + 1 of 14 points

    def test_the_weights_of_the_metadata(self):
        import workbench_db

        self.assertEqual(workbench_db.METADATA_TOTAL, 14)
        # A name and a picture, as many psx games have: 3 of 14 points, 21 %.
        self.assertEqual(workbench_db.metadata_score({"description": None}, {"image"}), 3)
        self.assertEqual(workbench_db.percent(3, 14), 21)
        everything = {"description": "Text", "rating": 0.8, "release_date": "1988", "developer": "Konami",
                      "publisher": "Konami", "genre": "Shooter", "players": "1-2"}
        self.assertEqual(workbench_db.metadata_score(everything, {"screenshot", "thumbnail", "video"}), 14)
        self.assertEqual(workbench_db.metadata_score({**everything, "rating": 0, "players": " "}, set()), 7)

    def test_the_overview_order_of_0_22_still_applies(self):
        import workbench_state

        path = self.roms.parent / "settings.json"
        workbench_state.save_overview_sort(path, "info", True)
        self.assertEqual(workbench_state.load_overview_sort(path), ("complete", True))
        workbench_state.save_overview_sort(path, "gamelist_problems", False)
        self.assertEqual(workbench_state.load_overview_sort(path), ("orphaned", False))

    def test_it_is_read_again_only_when_it_changed(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            names = [path.name for path in rf.rom_files(self.roms / "nes")]
            self.assertFalse(workbench_db.import_gamelist(collection, self.roms / "nes", names))
            self.write_gamelist(self.GAMELIST, nudge=5_000_000_000)  # same content, other time
            self.assertEqual(collection.state(self.roms / "nes"), "changed")
            self.assertFalse(workbench_db.import_gamelist(collection, self.roms / "nes", names))
            self.assertEqual(collection.state(self.roms / "nes"), "current")
            self.write_gamelist(self.GAMELIST.replace("<name>Title</name>", "<name>New</name>"), 9_000_000_000)
            self.assertTrue(workbench_db.import_gamelist(collection, self.roms / "nes", names))
            self.assertEqual(collection.game_info("nes")["Title (USA).nes"]["name"], "New")

    def test_a_deleted_gamelist_leaves_the_information(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        (self.roms / "nes" / "gamelist.xml").unlink()
        workbench_db.scan_all(self.roms)
        info, _record = self.info()
        self.assertEqual(len(info), 2)
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(rows["nes"].state, "current")

    def test_an_entry_the_gamelist_drops_stays(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        self.write_gamelist(self.GAMELIST.replace("<path>./Title (Japan).nes</path>", "<path>./x.nes</path>"),
                            9_000_000_000)
        workbench_db.scan_all(self.roms)
        self.assertIn("Title (Japan).nes", self.info()[0])

    def test_the_folder_counts_for_roms_and_media(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        (self.roms / "nes" / "Title (Japan).nes").unlink()
        (self.roms / "nes" / "downloaded_images" / "Title (USA)-image.png").unlink()
        workbench_db.scan_all(self.roms)
        info, _record = self.info()
        self.assertEqual(sorted(info), ["Title (USA).nes"])
        self.assertNotIn("image", info["Title (USA).nes"]["media"])

    def test_deleted_and_renamed_files_take_their_information_along(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            collection.remove_files("nes", ["Title (Japan).nes"])
            collection.rename_file("nes", "Title (USA).nes", "Renamed (USA).nes")
            info = collection.game_info("nes")
        self.assertEqual(sorted(info), ["Renamed (USA).nes"])
        self.assertIn("wheel", info["Renamed (USA).nes"]["media"])

    def test_fields_edited_by_hand_stay(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            collection._db.execute("UPDATE game_info SET name = 'Mine', edited_json = '[\"name\"]' "
                                   "WHERE rom = 'Title (USA).nes'")
            collection._db.commit()
        self.write_gamelist(self.GAMELIST.replace("<desc>A game.</desc>", "<desc>Other.</desc>"), 9_000_000_000)
        workbench_db.scan_all(self.roms)
        usa = self.info()[0]["Title (USA).nes"]
        self.assertEqual((usa["name"], usa["description"]), ("Mine", "Other."))

    def test_broken_xml_keeps_what_was_known(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        self.write_gamelist("<gameList><game>", 9_000_000_000)
        workbench_db.scan_all(self.roms)
        info, record = self.info()
        self.assertEqual(len(info), 2)
        self.assertIsNone(record["entries"])
        self.assertIn("cannot be read", workbench_db.gamelist_summary(self.roms / "nes"))

    def test_the_window_shows_the_columns_and_the_platform_line(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        self.wait(window)
        panel = window.overview_panel
        self.assertIn("complete", panel.tree["columns"])
        self.assertEqual(panel.tree.set("nes", "complete"), "71\u202f%")
        self.assertEqual(panel.tree.heading("marked", "text"), "addl. ROMs")
        texts = [panel.groups.itemcget(item, "text") for item in panel.groups.find_all()
                 if panel.groups.type(item) == "text"]
        self.assertEqual(texts, ["Discarded", "Metadata"])
        window.open_platform("nes")
        self.wait(window)
        self.assertIn("2 taken over", window.gamelist_info.get())


class MediaSearchTests(OverviewWindowBase):
    """Stage 2: media in the subfolders are assigned to a ROM only where the name says so clearly."""

    def setUp(self):
        super().setUp()
        for name in ("sf2.zip", "sf2ce.zip", "10yard.zip", "neogeo.zip", "Game (USA).nes", "Game (USA).zip",
                     "[BIOS] Console (World).zip"):
            self.write("nes", name, b"rom")
        for path in ("wheel/10yard.png", "Marquees/10yard.png", "downloaded_images/10yard-image.png",
                     "media/sf2ce-image.png", "media/sf2.marquee.jpg", "media/sf2_video.mp4",
                     "media/Game (USA)-box.png", "media/unknown-image.png", "media/10yard-other.png",
                     "wheel/neogeo.png", "notes/readme.txt"):
            (self.roms / "nes" / path).parent.mkdir(parents=True, exist_ok=True)
            self.write("nes", path, b"m")
        self.write("nes", "cover.png", b"top level")  # directly in the platform folder: not a medium

    def found(self):
        import workbench_gamelist

        names = [path.name for path in rf.rom_files(self.roms / "nes")]
        games = [name for name in names if not workbench_gamelist.is_bios(name)]
        return workbench_gamelist.find_media(self.roms / "nes", games)

    def test_both_ways_of_keeping_media(self):
        assigned = {(rom, category, path) for rom, category, path, _stamp in self.found().assigned}
        self.assertIn(("10yard.zip", "wheel", "wheel/10yard.png"), assigned)
        self.assertIn(("10yard.zip", "marquee", "Marquees/10yard.png"), assigned)  # plural, other case
        self.assertIn(("10yard.zip", "image", "downloaded_images/10yard-image.png"), assigned)
        self.assertIn(("sf2.zip", "marquee", "media/sf2.marquee.jpg"), assigned)
        self.assertIn(("sf2.zip", "video", "media/sf2_video.mp4"), assigned)

    def test_the_longest_name_wins_and_one_name_may_serve_two_roms(self):
        assigned = {(rom, path) for rom, _category, path, _stamp in self.found().assigned}
        self.assertIn(("sf2ce.zip", "media/sf2ce-image.png"), assigned)
        self.assertNotIn(("sf2.zip", "media/sf2ce-image.png"), assigned)
        self.assertIn(("Game (USA).nes", "media/Game (USA)-box.png"), assigned)
        self.assertIn(("Game (USA).zip", "media/Game (USA)-box.png"), assigned)

    def test_the_media_folders_of_target_systems_are_recognised(self):
        """Merkliste 108: Anbernic Linux and Onion keep a picture in Imgs, muOS a screenshot in preview."""
        import workbench_gamelist

        for path in ("Imgs/Game (USA).png", "preview/10yard.png", "media/10yard-preview.png"):
            (self.roms / "nes" / path).parent.mkdir(parents=True, exist_ok=True)
            self.write("nes", path, b"m")
        assigned = {(rom, category, path) for rom, category, path, _stamp in self.found().assigned}
        self.assertIn(("Game (USA).nes", "image", "Imgs/Game (USA).png"), assigned)
        self.assertIn(("10yard.zip", "screenshot", "preview/10yard.png"), assigned)
        self.assertNotIn("media/10yard-preview.png", {path for _rom, _category, path in assigned})  # an ending
        self.assertEqual(workbench_gamelist.folder_category_of("IMGS"), "image")
        self.assertIsNone(workbench_gamelist.category_of("imgs"))

    def test_a_picture_in_imgs_counts_for_the_game_after_a_scan(self):
        """Merkliste 108: an Anbernic Linux folder without a gamelist.xml still brings its pictures."""
        import workbench_db

        def scanned():
            workbench_db.open_platform(self.roms, self.roms / "nes", self.config, rescan=True)
            row = next(row for row in workbench_db.overview(self.roms, self.config) if row.folder == "nes")
            with workbench_db.Collection(self.roms) as collection:
                return collection.media_counts("nes")[0], row.complete

        media, complete = scanned()
        (self.roms / "nes" / "Imgs").mkdir()
        self.write("nes", "Imgs/Game (USA).png", b"m")
        more, higher = scanned()
        self.assertEqual(more, media + 1)
        self.assertGreater(higher, complete)

    def test_what_is_not_clear_stays_without_a_rom(self):
        found = self.found()
        unassigned = {path: category for category, path, _stamp in found.unassigned}
        self.assertEqual(unassigned.get("media/unknown-image.png"), "image")
        self.assertEqual(unassigned.get("media/10yard-other.png"), "other")  # no known category
        self.assertIn("wheel/neogeo.png", unassigned)  # a BIOS file gets no media
        every = {path for *_rest, path, _stamp in found.assigned} | set(unassigned)
        self.assertNotIn("cover.png", every)
        self.assertNotIn("notes/readme.txt", every)

    def test_bios_files_are_no_games_and_games_get_an_empty_entry(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            info = collection.game_info("nes")
            counts = collection.media_counts("nes")
            count = collection.info_count("nes")
        self.assertEqual(info["neogeo.zip"]["kind"], "no_game")
        self.assertEqual(info["[BIOS] Console (World).zip"]["kind"], "no_game")
        self.assertEqual((info["Game (USA).nes"]["name"], info["Game (USA).nes"]["created"]), ("Game", True))
        self.assertEqual(info["10yard.zip"]["media"]["wheel"], ["wheel/10yard.png"])
        self.assertEqual(counts, (7, 3))
        self.assertEqual(count, 5)  # 10yard, sf2, sf2ce and both Game files have media
        self.assertIn("Media: 7 assigned", workbench_db.gamelist_summary(self.roms / "nes"))

    def test_a_link_of_the_gamelist_is_not_found_twice_and_a_real_entry_replaces_an_empty_one(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./10yard.zip</path><name>10-Yard Fight</name>"
            "<logo>./wheel/10yard.png</logo></game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            info = collection.game_info("nes")["10yard.zip"]
            rows = collection._db.execute("SELECT category, origin FROM media WHERE path = 'wheel/10yard.png'"
                                          ).fetchall()
        self.assertEqual((info["name"], info["created"]), ("10-Yard Fight", False))
        self.assertEqual(rows, [("logo", "gamelist")])  # the gamelist's category, once

    def test_media_that_are_gone_go(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        (self.roms / "nes" / "wheel" / "10yard.png").unlink()
        (self.roms / "nes" / "sf2.zip").unlink()
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            info = collection.game_info("nes")
        self.assertNotIn("wheel", info["10yard.zip"]["media"])
        self.assertNotIn("sf2.zip", info)


GAME_VIEW_GAMELIST = """<gameList>
  <game id="7"><path>./Title (USA).nes</path><name>Title Fight</name><desc>A game.</desc><rating>0.6</rating>
    <favorite>true</favorite><playtime>3720</playtime><rotation>Right</rotation>
    <image>./images/Title (USA)-image.png</image></game>
  <game><path>./Missing.nes</path></game>
</gameList>
"""


def _game_view_platform(platform: Path) -> None:
    """A platform with a gamelist.xml, a picture and a BIOS file, for the game view tests."""
    (platform / "images").mkdir()
    (platform / "images" / "Title (USA)-image.png").write_bytes(b"png")
    (platform / "images" / "stray.png").write_bytes(b"png")
    (platform / "neogeo.zip").write_bytes(b"bios")
    (platform / "gamelist.xml").write_text(GAME_VIEW_GAMELIST, encoding="utf-8")


class GameViewDataTests(OverviewWindowBase):
    """Stage 3: what the game view, the name column and the report show; n by hand."""

    def setUp(self):
        super().setUp()
        self.fill()
        _game_view_platform(self.roms / "nes")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def info(self):
        import workbench_db

        return workbench_db.load_game_info(self.roms / "nes")

    def test_the_list_title(self):
        import workbench_view

        info = self.info()
        self.assertEqual(workbench_view.list_title(info["Title (USA).nes"]), "★ Title Fight")
        self.assertEqual(workbench_view.list_title(info["Title (USA).nes"], ascii=True), "* Title Fight")
        self.assertEqual(workbench_view.list_title(info["Title (Japan).nes"]), "")  # empty entry without media
        self.assertEqual(workbench_view.list_title(info["neogeo.zip"]), "no game")

    def test_the_game_view_shows_everything_known(self):
        import workbench_view

        review = self.analyze(self.roms / "nes")
        result = next(item for item in review.results if item.title == "Title")
        entry = next(item for item in result.keep + result.marked if item.path.name == "Title (USA).nes")
        title, subtitle, blocks = workbench_view.game_blocks(result, entry, self.info(), lambda item: "1 KB")
        self.assertEqual((title, subtitle), ("Title Fight", "Title (USA).nes"))
        fields = {block[1]: block[2] for block in blocks if block[0] == "field"}
        self.assertEqual(fields["Rating"], "3 / 5  (0.6)")
        self.assertEqual(fields["Play time"], "1:02 h")
        self.assertEqual(fields["Favorite"], "yes")
        self.assertEqual(fields["rotation"], "Right")
        self.assertEqual(fields["image"], "images/Title (USA)-image.png")
        lines = [block[1] for block in blocks if block[0] == "line"]
        self.assertEqual(len(lines), 2)  # both files of the game
        self.assertTrue(any("Title (USA).nes" in line and "◀" in line for line in lines))

    def test_no_game_by_hand_stays_against_a_new_import(self):
        import workbench_db

        self.assertTrue(workbench_db.toggle_no_game(self.roms / "nes", ["Title (USA).nes"]))
        self.assertEqual(self.info()["Title (USA).nes"]["kind"], "no_game")
        gamelist = self.roms / "nes" / "gamelist.xml"
        gamelist.write_text(GAME_VIEW_GAMELIST.replace("A game.", "Other."), encoding="utf-8")
        stat = gamelist.stat()
        os.utime(gamelist, ns=(stat.st_atime_ns, stat.st_mtime_ns + 9_000_000_000))
        workbench_db.scan_all(self.roms)
        self.assertEqual(self.info()["Title (USA).nes"]["kind"], "no_game")
        self.assertFalse(workbench_db.toggle_no_game(self.roms / "nes", ["Title (USA).nes"]))
        self.assertEqual(self.info()["Title (USA).nes"]["kind"], "game")
        self.assertFalse(workbench_db.toggle_no_game(self.roms / "nes", ["neogeo.zip"]))  # a BIOS file, now a game
        self.assertEqual(self.info()["neogeo.zip"]["name"], "neogeo")

    def test_the_report(self):
        import workbench_db
        import workbench_view

        report = workbench_db.gamelist_report(self.roms / "nes")
        self.assertEqual([item["kind"] for item in report["problems"]], ["rom_missing"])
        self.assertEqual(report["without_info"], ["Title (Japan).nes"])
        self.assertEqual(report["unassigned"], [("image", "images/stray.png")])
        self.assertEqual(report["no_games"], ["neogeo.zip"])
        text = "\n".join(block[1] for block in workbench_view.report_blocks(report))
        self.assertIn("ROM not found: ./Missing.nes", text)
        self.assertIn("Media without a ROM (1)", text)
        self.assertIsNone(workbench_db.gamelist_report(self.roms.parent))  # no platform of a collection

    def test_the_keys_name_the_game_keys_only_in_a_collection(self):
        import workbench_keys

        def keys(collection):
            return [key for _title, rows in workbench_keys.key_sections("list", True, collection) for key, _ in rows]

        self.assertTrue({"Enter", "n", "g"} <= set(keys(True)))
        self.assertFalse({"Enter", "g"} & set(keys(False)))


class GameViewWindowTests(GameViewDataTests):
    """The game view, the name column, n and g in the window."""

    test_the_list_title = test_the_game_view_shows_everything_known = None
    test_no_game_by_hand_stays_against_a_new_import = test_the_report = None
    test_the_keys_name_the_game_keys_only_in_a_collection = None

    def opened(self):
        window = self.make_window(self.roms / "nes")
        window.open_folder(self.roms / "nes")
        self.wait(window)
        return window

    def row_of(self, window, name):
        return next(row for row, (_result, entry) in window._files.items() if entry.path.name == name)

    def test_the_name_column(self):
        # No name column: the scraper's name is the game's and stands in its heading, our title in brackets.
        window = self.opened()
        self.assertNotIn("title", window.tree["columns"])
        row = self.row_of(window, "Title (USA).nes")
        self.assertEqual(window.tree.item(window.tree.parent(window.tree.parent(row)), "text"), "Title Fight (Title)")

    def test_i_opens_the_game_view_and_esc_and_q_close_it(self):
        window = self.opened()
        row = self.row_of(window, "Title (USA).nes")
        window.tree.selection_set(row)
        window.tree.focus(row)
        window.toggle_game_view()
        self.assertIsNotNone(window.info_panel)
        self.assertIn("A game.", window.info_panel.plain_text())
        self.assertTrue(window._list_locked())
        window._on_escape()
        self.assertIsNone(window.info_panel)
        window.toggle_game_view()
        window._quit_key()
        self.assertIsNone(window.info_panel)
        self.assertIsNotNone(window.review)  # q closed only the view

    def test_a_double_click_opens_it(self):
        window = self.opened()
        row = self.row_of(window, "Title (USA).nes")
        window.root.deiconify()
        window.root.update()
        window.tree.see(row)
        window.root.update()
        x, y, _width, height = window.tree.bbox(row)
        window._file_double_clicked(type("Event", (), {"y": y + height // 2})())
        self.assertEqual(window.info_panel.kind, "game")

    def test_n_marks_no_game_and_g_shows_the_report(self):
        window = self.opened()
        row = self.row_of(window, "Title (Japan).nes")
        window.tree.selection_set(row)
        window._no_games_key()
        self.assertIn("no game", window.tree.set(self.row_of(window, "Title (Japan).nes"), "hint"))
        self.assertIn("1 file(s) marked as no game", window.status.get())
        window.toggle_report()
        self.assertEqual(window.info_panel.kind, "report")
        self.assertIn("Title (Japan).nes", window.info_panel.plain_text())  # now among the no games
        window.toggle_report()
        self.assertIsNone(window.info_panel)


class GameViewTerminalTests(OverviewTerminalBase):
    """The game view, the name column, n and g in the terminal version."""

    def setUp(self):
        super().setUp()
        _game_view_platform(self.roms / "nes")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def row_key(self, app, name):
        return next(key for key, (_result, entry) in app.files.items() if entry.path.name == name)

    async def test_name_column_game_view_n_and_report(self):
        app = self.app(self.roms / "nes")
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            table = app.query_one("#games")
            self.assertNotIn("title", [column.key.value for column in table.ordered_columns])
            usa = self.row_key(app, "Title (USA).nes")
            headings = [getattr(row[0], "text", str(row[0])) for row in (table.get_row(key) for key in table.rows)]
            self.assertIn(" Title Fight (Title) ", headings)
            app._place_cursor(usa, [usa])
            await pilot.press("enter")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.InfoScreen)
            self.assertIn("A game.", app.screen.text().plain)
            await pilot.press("x")  # nothing behind the view acts
            await pilot.press("q")
            await pilot.pause()
            self.assertNotIsInstance(app.screen, self.tui.InfoScreen)
            self.assertEqual(app.review.moved_count(), 0)
            japan = self.row_key(app, "Title (Japan).nes")
            app._place_cursor(japan, [japan])
            await pilot.press("n")
            await pilot.pause()
            self.assertIn("no game", str(table.get_row(self.row_key(app, "Title (Japan).nes"))[2]))
            await pilot.press("g")
            await pilot.pause()
            self.assertEqual(app.screen.kind, "report")
            self.assertIn("ROM not found", app.screen.text().plain)
            await pilot.press("g")
            await pilot.pause()
            self.assertNotIsInstance(app.screen, self.tui.InfoScreen)

    async def test_no_name_column_without_information(self):
        app = self.app(self.roms / "snes")
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            table = app.query_one("#games")
            self.assertEqual([column.key.value for column in table.ordered_columns], ["file", "size", "note"])


class MixedFolderTests(OverviewWindowBase):
    """Merkliste 68: a folder with games of several platforms (Retropie32: shmups) is spread over the
    platforms of the golden copy after j and a question; what stays out is listed in a file."""

    def setUp(self):
        super().setUp()
        self.write("nes", "Zelda (USA).nes", b"zel-usa")
        (self.roms / "shmups").mkdir()
        self.write("shmups", "Contra (USA).nes", b"contra")
        self.write("shmups", "R-Type (Japan).pce", b"rtype")
        self.write("shmups", "Thing (USA).bin", b"thing")
        self.write("shmups", "Stuff (USA).chd", b"stuff")
        self.write("shmups", "Contra (USA).srm", b"save")  # no game: in no count
        with zipfile.ZipFile(self.roms / "shmups" / "Gradius (Japan).zip", "w") as archive:
            archive.writestr("Gradius (Japan).pce", b"gradius")
        with zipfile.ZipFile(self.roms / "shmups" / "4dwarrio.zip", "w") as archive:
            for name in ("4d.u1", "4d.u2", "4d.bin"):
                archive.writestr(name, name.encode())
        (self.roms / "shmups" / "megaman").mkdir()
        self.write("shmups/megaman", "Mega Man (USA).nes", b"megaman")
        (self.roms / "shmups" / "snap").mkdir()
        self.write("shmups/snap", "Contra (USA).nes", b"no game: a media folder")
        (self.roms / "shmups" / "fba").mkdir()
        with zipfile.ZipFile(self.roms / "shmups" / "fba" / "1942.zip", "w") as archive:
            archive.writestr("a.rom", b"1942")

    def rows(self):
        import workbench_db

        return {row.folder: row for row in workbench_db.overview(self.roms, self.config)}

    def test_retropies_start_scripts_are_no_games_and_stay_out(self):
        """Merkliste 74: amiga/+Start Amiberry.sh (59 bytes) starts the emulator without a game."""
        import workbench_db
        import workbench_golden

        (self.roms / "amiga").mkdir()
        self.write("amiga", "+Start Amiberry.sh", b"#!/bin/bash\n/opt/retropie/emulators/amiberry/amiberry.sh")
        self.write("amiga", "+Start UAE4Arm.sh", b"#!/bin/bash\nuae4arm")
        self.write("amiga", "Turrican (Europe).adf", b"turrican")
        workbench_db.scan_all(self.roms)
        self.assertEqual(self.rows()["amiga"].files, 1)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        golden = workbench_golden.golden_folder(self.roms)
        self.assertEqual(sorted(path.name for path in (golden / "amiga500").iterdir() if path.name != "gamelist.xml"),
                         ["Turrican (Europe).adf"])

    def test_what_a_mixed_folder_holds(self):
        import workbench_distribute

        found = workbench_distribute.distribution(self.roms / "shmups")
        self.assertEqual({platform: sorted(names) for platform, names in found.platforms.items()}, {
            "nes": ["Contra (USA).nes", "megaman/Mega Man (USA).nes"],
            "pcengine": ["Gradius (Japan).zip", "R-Type (Japan).pce"],
            "fbneo": ["fba/1942.zip"]})  # a subfolder named after an emulator gives its sets to it
        self.assertEqual(sorted(found.out), [("4dwarrio.zip", "arcade", ""), ("Stuff (USA).chd", "cd", ""),
                                             ("Thing (USA).bin", "bin", "")])
        self.assertFalse(workbench_distribute.is_mixed(self.roms / "nes", "nes"))  # a known system: never

    def test_j_asks_with_the_numbers_and_spreads(self):
        import workbench_db
        import workbench_golden

        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("shmups")
        import rom_cleanup_workbench_window as wm

        with mock.patch.object(wm.messagebox, "askyesno", return_value=True) as asked:
            window._merge_key()
            self.finish(window)
        question = asked.call_args.args[1]
        self.assertIn("5 game(s) can go to their platforms: nes 2, pcengine 2, fbneo 1.", question)
        self.assertIn("3 file(s) stay out: ", question)
        self.assertIn("arcade set 1", question)
        listed = workbench_distribute_list(self.roms)
        self.assertIn(str(listed), question)
        self.assertIn("is spread over 3 platform(s)", window.status.get())
        text = listed.read_text(encoding="utf-8-sig")
        self.assertIn(f"{self.roms / 'shmups' / '4dwarrio.zip'}\tarcade set\t", text)
        self.assertIn(f"{self.roms / 'shmups' / 'Thing (USA).bin'}\t.bin (many systems)\t", text)
        rows = self.rows()
        self.assertEqual(rows["shmups"].state, "omitted")  # the folder itself is left out
        self.assertEqual(rows["shmups [nes]"].merged_into, "nes")
        self.assertEqual(rows["shmups [pcengine]"].golden_name, "pcengine")  # no folder yet: it becomes one
        self.assertEqual(rows["shmups [fbneo]"].golden_name, "fbneo")
        workbench_db.scan_all(self.roms)
        before = CollectionSnapshot(self.roms)
        plan = workbench_golden.golden_plan(self.roms, self.config)
        self.assertEqual(workbench_golden.run_golden(plan).errors, [])
        assert_collection_unchanged(self, before)
        golden = workbench_golden.golden_folder(self.roms)
        self.assertEqual(sorted(path.relative_to(golden).as_posix() for path in golden.rglob("*")
                                if path.is_file() and path.name != "gamelist.xml"),
                         ["fbneo/1942.zip", "nes/Contra (USA).nes", "nes/Mega Man (USA).nes", "nes/Zelda (USA).nes",
                          "pcengine/Gradius (Japan).zip", "pcengine/R-Type (Japan).pce"])

    def test_j_on_a_spread_folder_takes_it_back(self):
        import workbench_distribute

        workbench_distribute.spread(self.roms, "shmups")
        self.assertTrue(workbench_distribute.list_file(self.roms).is_file())
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.hide_empty.set(False)
        window.overview_panel._fill()
        self.assertIn("left_out", window.overview_panel.tree.item("shmups", "tags"))
        window.overview_panel.tree.selection_set("shmups")
        import rom_cleanup_workbench_window as wm

        with mock.patch.object(wm.messagebox, "askyesno", return_value=True) as asked:
            window._merge_key()
            self.finish(window)
        self.assertIn("Take that back?", asked.call_args.args[1])
        self.assertEqual(window.status.get(), "shmups is no longer spread over the platforms.")
        rows = self.rows()
        self.assertEqual(rows["shmups"].state, "not_scanned")  # its state from before
        self.assertNotIn("shmups [nes]", rows)
        self.assertFalse(workbench_distribute.list_file(self.roms).exists())

    def test_no_answers_no_and_nothing_changes(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("shmups")
        import rom_cleanup_workbench_window as wm

        with mock.patch.object(wm.messagebox, "askyesno", return_value=False):
            window._merge_key()
            self.finish(window)
        self.assertNotIn("shmups [nes]", self.rows())
        self.assertNotEqual(self.rows()["shmups"].state, "omitted")

    def test_j_on_a_folder_of_no_known_system_without_games_of_the_table_merges_as_always(self):
        (self.roms / "my games").mkdir()
        self.write("my games", "Something (USA).xyz", b"x")
        self.write("my games", "Other (USA).xyz", b"y")
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("my games")
        window._merge_key()
        self.finish(window)
        self.assertEqual(window.status.get(), translations.tr("merge.choose_target", source="my games"))


def workbench_distribute_list(root):
    import workbench_distribute

    return workbench_distribute.list_file(root)


class MixedFolderTerminalTests(OverviewTerminalBase):
    async def test_j_in_the_terminal_spreads_a_mixed_folder(self):
        (self.roms / "shmups").mkdir()
        (self.roms / "shmups" / "Contra (USA).nes").write_bytes(b"contra")
        (self.roms / "shmups" / "R-Type (Japan).pce").write_bytes(b"rtype")
        app = self.app(self.roms)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("shmups"))
            await pilot.press("j")
            await self.settle(app, pilot)
            self.assertTrue(app.question_open())
            self.assertIn("2 game(s) can go to their platforms", str(app.screen.query_one("#question-text").render()))
            await pilot.press("left", "enter")  # yes
            await self.settle(app, pilot)
            self.assertIn("shmups [nes]", self.overview_rows(app))


class MergePlatformsTests(OverviewWindowBase):
    """j in the overview: a planned merge. Nothing moves; both folders are analysed as one platform and
    land in one folder of the golden copy."""

    def setUp(self):
        super().setUp()
        self.write("nes", "Contra (Japan).nes", b"same")
        self.write("nes", "Zelda (USA).nes", b"zel-usa")
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Contra (Japan).nes</path><name>Contra</name><playtime>100</playtime></game>"
            "</gameList>", encoding="utf-8")
        (self.roms / "famicom").mkdir()
        (self.roms / "famicom" / "images").mkdir()
        self.write("famicom", "Contra (Japan).nes", b"same")
        self.write("famicom", "Zelda (USA).nes", b"zel-fc!")  # same name, other content
        self.write("famicom", "Only (Japan).nes", b"only")
        (self.roms / "famicom" / "images" / "Only (Japan)-image.png").write_bytes(b"png")
        (self.roms / "famicom" / "gamelist.xml").write_text(
            "<gameList><game><path>./Contra (Japan).nes</path><name>Contra</name><desc>Run and gun</desc>"
            "<playtime>500</playtime></game>"
            "<game><path>./Only (Japan).nes</path><name>Only</name><favorite>true</favorite>"
            "<image>./images/Only (Japan)-image.png</image></game>"
            "<game><path>./Zelda (USA).nes</path><name>Zelda FC</name></game></gameList>", encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            collection.set_apart("famicom", True)  # it would join nes by itself: here j does it by hand

    def rows(self):
        import workbench_db

        return {row.folder: row for row in workbench_db.overview(self.roms, self.config)}

    def test_a_planned_merge_is_analysed_as_one_platform(self):
        import workbench_db

        before = CollectionSnapshot(self.roms)
        self.assertIsNone(workbench_db.plan_merge(self.roms, "famicom", "nes"))
        assert_collection_unchanged(self, before)
        rows = self.rows()
        self.assertEqual((rows["famicom"].merged_into, rows["nes"].sources), ("nes", ["famicom"]))
        self.assertEqual((rows["nes"].files, rows["nes"].games, rows["nes"].marked), (5, 3, 2))
        self.assertIsNone(rows["famicom"].games)  # counted with nes
        results = workbench_db.open_platform(self.roms, self.roms / "famicom", self.config)  # opens nes with it
        files = {result.title: (sorted(f"{entry.path.parent.name}/{entry.path.name}" for entry in result.keep),
                                sorted(f"{entry.path.parent.name}/{entry.path.name}" for entry in result.marked))
                 for result in results}
        # The same file twice: the copy in the folder that goes into the other one is marked (0.24 deleted it).
        self.assertEqual(files["Contra"], (["nes/Contra (Japan).nes"], ["famicom/Contra (Japan).nes"]))
        # Same name, other content: as "Zelda (USA) [famicom].nes" it ties with the other (as in 0.24).
        self.assertEqual(files["Zelda"], (["nes/Zelda (USA).nes"], ["famicom/Zelda (USA).nes"]))
        self.assertEqual(files["Only"], (["famicom/Only (Japan).nes"], []))
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertTrue(info["Only (Japan).nes"]["favorite"])
        assert_collection_unchanged(self, before)

    def test_the_own_folder_row_shows_its_own_numbers(self):
        """Merkliste 107: below the heading nes (5 files of both folders) the row of nes itself shows its 2 files,
        its last scan and its state, as famicom shows its 3."""
        import workbench_db

        workbench_db.plan_merge(self.roms, "famicom", "nes")
        rows = self.rows()
        own = workbench_db.own_folder_row(rows["nes"])
        self.assertEqual((rows["nes"].files, own.files, rows["famicom"].files), (5, 2, 3))
        self.assertEqual((own.state, own.last_scan), (rows["nes"].own_state, rows["nes"].last_scan))
        self.assertIsNone(own.games)  # games and deletions stand in the heading
        alone = workbench_db.own_folder_row(rows["snes"]) if "snes" in rows else None
        if alone is not None:  # a platform without folders going into it: the same files as its heading
            self.assertEqual(alone.files, rows["snes"].files)

    def test_each_file_shows_its_own_information(self):
        """Merkliste 109: Contra (Japan).nes lies in nes and famicom; famicom's entry has a description and a
        rating, nes's not. The file in famicom shows its own, not the one of its name in the first folder."""
        import types

        import workbench_db
        from workbench_view import game_facts, info_of

        (self.roms / "famicom" / "gamelist.xml").write_text(
            "<gameList><game><path>./Contra (Japan).nes</path><name>Contra</name><desc>Run and gun</desc>"
            "<rating>0.8</rating><players>2</players><releasedate>19870220T000000</releasedate></game></gameList>",
            encoding="utf-8")
        workbench_db.scan_all(self.roms)
        workbench_db.plan_merge(self.roms, "famicom", "nes")
        info = workbench_db.load_game_info(self.roms / "nes")
        famicom, nes = self.roms / "famicom" / "Contra (Japan).nes", self.roms / "nes" / "Contra (Japan).nes"
        self.assertEqual(info_of(info, famicom)["description"], "Run and gun")
        self.assertFalse(info_of(info, nes).get("description"))
        game = types.SimpleNamespace(keep=[types.SimpleNamespace(path=famicom)],
                                     marked=[types.SimpleNamespace(path=nes)])
        self.assertEqual(game_facts(game, info, ascii=True)["year"], "1987")
        self.assertIn("Run and gun", [item.get("description") for item in info.values()])

    def test_the_game_view_says_what_the_golden_copy_makes_of_a_kept_file(self):
        """Merkliste 113: Berzerk lies with the same content in nes (kept by hand, no entry) and famicom (kept, a
        full entry). The view of nes's file says that it comes into the golden copy only once and that the
        information comes from famicom; famicom's own file needs no such note about its information."""
        import types

        import workbench_db
        from rom_cleanup_workbench import Entry
        from workbench_view import game_blocks

        for folder in ("nes", "famicom"):
            (self.roms / folder / "Berzerk (USA).nes").write_bytes(b"berzerk")
        (self.roms / "famicom" / "gamelist.xml").write_text(
            "<gameList><game><path>./Berzerk (USA).nes</path><name>Berzerk</name><desc>Robots</desc></game></gameList>",
            encoding="utf-8")
        workbench_db.scan_all(self.roms)
        workbench_db.plan_merge(self.roms, "famicom", "nes")
        info = workbench_db.load_game_info(self.roms / "nes")
        nes = Entry(self.roms / "nes" / "Berzerk (USA).nes", "Berzerk", [])
        famicom = Entry(self.roms / "famicom" / "Berzerk (USA).nes", "Berzerk", [])

        def notes(result, entry):
            _title, _name, blocks = game_blocks(result, entry, info, lambda item: "", self.roms / "nes")
            return [text for kind, text, *_rest in blocks if kind == "note"]

        both = types.SimpleNamespace(keep=[nes, famicom], marked=[], title="Berzerk")
        shown = notes(both, nes)
        self.assertIn("Comes into the golden copy only once: the same content as Berzerk (USA).nes  [famicom].",
                      shown)
        self.assertIn("In the golden copy the information and media come from famicom.", shown)
        shown = notes(both, famicom)
        self.assertIn("Comes into the golden copy only once: the same content as Berzerk (USA).nes.", shown)
        self.assertFalse([text for text in shown if "come from" in text])
        # a marked copy hands its entry over to the first kept file; the marked one itself says nothing
        handed = types.SimpleNamespace(keep=[nes], marked=[famicom], title="Berzerk")
        self.assertIn("In the golden copy the information and media come from famicom.", notes(handed, nes))
        self.assertFalse([text for text in notes(handed, famicom) if "golden copy" in text])
        (self.roms / "famicom" / "Berzerk (USA).nes").write_bytes(b"other!!")  # other content: two files
        nes, famicom = (Entry(entry.path, "Berzerk", []) for entry in (nes, famicom))
        apart = types.SimpleNamespace(keep=[nes, famicom], marked=[], title="Berzerk")
        self.assertFalse([text for text in notes(apart, nes) if "golden copy" in text])

    def test_same_names_with_other_content_stay_apart_when_opened_again(self):
        """The checksums kept while deciding belong to each folder's own file: the second opening reads them
        from the database and must still see two different Zeldas (a tie), not one file twice."""
        import workbench_db

        workbench_db.plan_merge(self.roms, "famicom", "nes")
        for _ in range(2):
            results = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
            zelda = next(result for result in results if result.title == "Zelda")
            self.assertTrue(zelda.problems)
            self.assertEqual([entry.notes for entry in zelda.marked],
                             [["Tie at priority", "Game content deviates from the kept version"]])
        with workbench_db.Collection(self.roms) as collection:
            sums = {folder: {fact.name: fact.sha256 for fact in collection.load_facts(folder)}
                    for folder in ("nes", "famicom")}
        self.assertEqual(sums["nes"]["Zelda (USA).nes"], hashlib.sha256(b"zel-usa").hexdigest())
        self.assertEqual(sums["famicom"]["Zelda (USA).nes"], hashlib.sha256(b"zel-fc!").hexdigest())

    def test_the_golden_copy_holds_one_folder(self):
        import workbench_db
        import workbench_golden

        workbench_db.plan_merge(self.roms, "famicom", "nes")
        before = CollectionSnapshot(self.roms)
        plan = workbench_golden.golden_plan(self.roms, self.config)
        self.assertEqual(plan.platforms, [("nes", "nes"), ("famicom", "nes")])
        self.assertEqual(workbench_golden.run_golden(plan).errors, [])
        assert_collection_unchanged(self, before)
        nes = self.repository.folder / "Golden Copy" / "nes"
        self.assertFalse((self.repository.folder / "Golden Copy" / "famicom").exists())
        self.assertEqual(sorted(path.relative_to(nes).as_posix() for path in nes.rglob("*") if path.is_file()),
                         ["Contra (Japan).nes", "Media/Only (Japan)-image.png", "Only (Japan).nes", "Zelda (USA).nes",
                          "gamelist.xml"])
        self.assertEqual((nes / "Contra (Japan).nes").read_bytes(), b"same")
        gamelist = (nes / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<desc>Run and gun</desc>", gamelist)  # from the copy in famicom, as merging did
        self.assertIn("<playtime>500</playtime>", gamelist)  # the larger one
        self.assertIn("./Media/Only (Japan)-image.png", gamelist)
        workbench_db.unplan_merge(self.roms, "famicom")
        with workbench_db.Collection(self.roms) as collection:
            collection.save_move("famicom", "Zelda (USA).nes", *collection.file_stamps("famicom")["Zelda (USA).nes"],
                                 "keep")
        workbench_db.plan_merge(self.roms, "famicom", "nes")
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        self.assertEqual((nes / "Zelda (USA) [famicom].nes").read_bytes(), b"zel-fc!")  # kept by hand: both stay
        self.assertIn("<name>Zelda FC</name>", (nes / "gamelist.xml").read_text(encoding="utf-8"))
        self.assertEqual(self.rows()["nes"].golden, "current")
        self.assertEqual(workbench_golden.golden_plan(self.roms, self.config).files, 0)  # nothing left to do

    def test_taking_the_merge_back(self):
        import workbench_db
        import workbench_golden

        workbench_db.plan_merge(self.roms, "famicom", "nes")
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        self.assertEqual(workbench_db.unplan_merge(self.roms, "famicom"), "nes")
        rows = self.rows()
        self.assertEqual((rows["famicom"].merged_into, rows["nes"].sources), (None, []))
        self.assertEqual(rows["nes"].golden, "outdated")  # it had the files of famicom
        self.assertEqual((rows["famicom"].games, rows["nes"].files), (3, 2))

    def test_what_cannot_be_planned(self):
        import workbench_db

        self.assertEqual(workbench_db.plan_merge(self.roms, "nes", "nes"),
                         "Choose another platform than nes as the target.")
        workbench_db.plan_merge(self.roms, "famicom", "nes")
        self.assertEqual(workbench_db.plan_merge(self.roms, "nes", "famicom"),  # famicom goes into nes already
                         "Choose another platform than nes as the target.")
        with workbench_db.Collection(self.roms) as collection:
            collection.set_no_games("snes", True)
        self.assertEqual(workbench_db.plan_merge(self.roms, "snes", "nes"), "snes holds no games: it cannot be merged.")

    def test_a_plan_has_no_chains(self):
        import workbench_db

        (self.roms / "fds").mkdir()
        self.write("fds", "Disk (Japan).fds", b"d")
        workbench_db.scan_all(self.roms)
        workbench_db.plan_merge(self.roms, "fds", "famicom")
        workbench_db.plan_merge(self.roms, "famicom", "nes")  # fds goes along
        rows = self.rows()
        self.assertEqual((rows["fds"].merged_into, rows["famicom"].merged_into), ("nes", "nes"))
        self.assertEqual(rows["nes"].sources, ["famicom", "fds"])
        workbench_db.plan_merge(self.roms, "snes", "famicom")  # into the folder famicom goes into
        self.assertEqual(self.rows()["snes"].merged_into, "nes")

    def test_k_and_x_are_remembered_by_the_files_own_folder(self):
        import workbench_db

        workbench_db.plan_merge(self.roms, "famicom", "nes")
        results = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        review = rf.Review(results, self.config, collection_root=self.roms, directory=self.roms / "nes")
        contra = next(result for result in results if result.title == "Contra")
        review.demote(contra, contra.keep[0])  # x on nes/Contra (Japan).nes
        only = next(result for result in results if result.title == "Only")
        review.demote(only, only.keep[0])  # x on famicom/Only (Japan).nes
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(set(collection.moves("famicom")), {"Only (Japan).nes"})
            self.assertEqual(set(collection.moves("nes")), {"Contra (Japan).nes"})
        results = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        only = next(result for result in results if result.title == "Only")
        self.assertEqual([entry.path.name for entry in only.marked], ["Only (Japan).nes"])

    def test_j_in_the_window_plans_and_takes_back(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        panel.tree.selection_set("famicom")
        window._merge_key()
        self.assertIn("Merge famicom into:", window.status.get())
        window._on_escape()
        self.assertIsNone(window._merge_source)
        self.assertEqual(window.status.get(), "Merging cancelled.")
        window._merge_key()
        window.overview_panel.tree.selection_set("nes")
        window._merge_key()
        self.assertEqual(window.status.get(), "famicom goes into nes in the golden copy; both are analysed as one "
                                              "platform. The collection stays as it is; j on famicom takes it back.")
        panel = window.overview_panel
        self.assertEqual(panel.tree.parent("famicom"), "nes")  # shown below the folder it goes into
        self.assertEqual(panel.shown()[:2], ("nes", "famicom"))
        self.assertTrue((self.roms / "famicom").is_dir())
        panel.tree.selection_set("famicom")
        window._merge_key()
        self.assertEqual(window.status.get(), "famicom no longer goes into nes: it is a platform of its own again.")
        self.assertNotEqual(window.overview_panel.tree.parent("famicom"), "nes")


class MergePlatformsTerminalTests(OverviewTerminalBase):

    async def test_j_in_the_terminal_plans_and_takes_back(self):
        import workbench_db

        (self.roms / "famicom").mkdir()
        (self.roms / "famicom" / "Other (Japan).nes").write_bytes(b"o")
        with workbench_db.Collection(self.roms) as collection:
            collection.set_apart("famicom", True)  # it would join nes by itself: here j does it by hand
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("famicom"))
            await pilot.press("j")
            table.move_cursor(row=table.get_row_index("nes"))
            await pilot.press("j")
            await self.settle(app, pilot)
            rows = list(self.overview_rows(app))
            self.assertEqual(rows[rows.index("nes") + 1], "famicom")
            self.assertEqual(self.overview_rows(app)["famicom"][0], "famicom  → nes")
            from workbench_db import OWN_ROW

            table = app.screen.query_one("#overview-table")
            own = [str(cell).strip() for cell in table.get_row(OWN_ROW + "nes")]  # its numbers (Merkliste 107)
            heading = self.overview_rows(app)["nes"]
            self.assertEqual(own[1:-1], heading[1:-1])  # not scanned yet: dashes, never, not scanned (no blanks)
            self.assertIn("famicom goes into nes", str(app.screen.query_one("#overview-status").render()))
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("famicom"))
            await pilot.press("j")
            await self.settle(app, pilot)
            self.assertIn("famicom no longer goes into nes", str(app.screen.query_one("#overview-status").render()))
        self.assertTrue((self.roms / "famicom" / "Other (Japan).nes").is_file())


class RenamePlatformTests(OverviewWindowBase):
    """F2 in the overview: the name a folder without a known system gets in the golden copy (planned)."""

    def setUp(self):
        super().setUp()
        self.write("nes", "Contra (Japan).nes", b"contra")
        (self.roms / "my games").mkdir()
        self.write("my games", "Game.bin", b"game")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def plan(self, folder, name):
        import workbench_db

        return workbench_db.plan_name(self.roms, folder, name, self.config)

    def test_names_that_cannot_be_platforms_are_refused(self):
        for name in ("a/b", "a:b", "what?", "dot.", "con<"):
            self.assertIn("cannot be a folder name", self.plan("my games", name))
        for name in (".hidden", "gamelists"):
            self.assertIn("is not allowed", self.plan("my games", name))
        self.assertEqual(self.plan("my games", "nes"),
                         "nes has the name nes in the golden copy already. To join the two, use j.")
        self.assertEqual(self.plan("gone", "new"), "The folder gone no longer exists.")
        self.assertEqual(self.plan("nes", "famicom"), "nes holds nes: in the golden copy it gets that system's "
                                                      "standard name. To change it, assign another system with t.")

    def test_the_name_is_planned_and_taken_back(self):
        import workbench_db
        import workbench_golden

        before = CollectionSnapshot(self.roms)
        self.assertIsNone(self.plan("my games", " handheld "))
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(rows["my games"].golden_name, "handheld")
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        assert_collection_unchanged(self, before)
        golden = self.repository.folder / "Golden Copy"
        self.assertTrue((golden / "handheld" / "Game.bin").is_file())
        self.assertIsNone(self.plan("my games", ""))  # back to its own name
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        self.assertTrue((golden / "my games" / "Game.bin").is_file())
        self.assertFalse((golden / "handheld").exists())  # ours, no longer wanted

    def test_f2_in_the_window_asks_and_plans(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("my games")
        with mock.patch.object(window, "ask", return_value=(False, "my games")):
            window._rename_key()
        self.assertEqual(window.status.get(), "Renaming cancelled.")
        with mock.patch.object(window, "ask", return_value=(True, "handheld")) as ask:
            window._rename_key()
        self.assertEqual(ask.call_args.args[2], "Name of my games in the golden copy (empty: its own name):")
        self.assertEqual(window.status.get(),
                         "my games is called handheld in the golden copy. The folder in the collection keeps its name.")
        self.assertEqual(window.overview_panel.tree.item("my games", "text"), "handheld")  # heading (72)
        self.assertEqual(window.overview_panel.tree.item("*own*my games", "text"),
                         f"{self.roms.name}: my games  → handheld")
        self.assertTrue((self.roms / "my games").is_dir())
        window.overview_panel.tree.selection_set("nes")
        with mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window._rename_key()
        self.assertIn("nes holds nes", info.call_args.args[1])

    def test_the_name_field_in_the_window(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        answers = []

        def type_and_press_ok():
            frame = window._questions[-1][0]
            field = frame.grid_slaves(row=2, column=1)[0]
            self.assertEqual(field.get(), "nes")
            self.assertTrue(field.bind("<Return>"))  # Enter in the field means OK
            self.assertNotIn(".", field.bindtags())  # x and k are letters here, not the keys of the list
            field.delete(0, "end")
            field.insert(0, "xk")
            frame.grid_slaves(row=3, column=1)[0].pack_slaves()[0].invoke()

        window.root.after(50, type_and_press_ok)
        window.root.after(5000, lambda: window._answer(1))  # never waits for ever
        answers.append(window.ask("question", "Rename", "New name for nes:",
                                  (("dialog.ok", True), ("settings.cancel", False)), True, text="nes"))
        self.assertEqual(answers, [(True, "xk")])


class RenamePlatformTerminalTests(OverviewTerminalBase):

    async def test_f2_in_the_terminal_asks_and_plans(self):
        from textual.widgets import Input

        (self.roms / "my games").mkdir()
        (self.roms / "my games" / "Game.bin").write_bytes(b"g")
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("my games"))
            await pilot.press("f2")
            await pilot.pause()
            field = app.screen.query_one("#question-input", Input)
            self.assertEqual(field.value, "my games")
            field.value = "sfc x"
            await pilot.press("enter")
            await self.settle(app, pilot)
            from workbench_db import OWN_ROW

            self.assertEqual(self.overview_rows(app)["my games"][0], "sfc x")  # the heading: its new name (Merkliste 72)
            own = str(app.screen.query_one("#overview-table").get_row(OWN_ROW + "my games")[0]).strip()  # a new overview
            self.assertTrue(own.endswith("my games  → sfc x"), own)
            self.assertEqual(app.screen.selected(), "my games")
            await pilot.press("f2")
            await pilot.pause()
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(str(app.screen.query_one("#overview-status").render()), "Renaming cancelled.")
        self.assertTrue((self.roms / "my games").is_dir())
        self.assertFalse((self.roms / "sfc x").exists())


class EnrichTests(OverviewWindowBase):
    """i in the overview: filling empty information from the gamelist.xml files of another roms folder."""

    def setUp(self):
        super().setUp()
        self.write("nes", "Contra (USA).nes", b"contra")
        self.write("nes", "Mario (World).nes", b"mario-1")
        self.write("nes", "Pac-Man (USA).nes", b"pacman-1")
        self.write("nes", "Zelda (Europe).nes", b"zelda-e")
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Contra (USA).nes</path><name>Contra</name><developer>Konami</developer>"
            "</game></gameList>", encoding="utf-8")
        self.donor = self.roms.parent / "donor"
        nes = self.donor / "nes"
        (nes / "images").mkdir(parents=True)
        (nes / "Contra (U) [!].nes").write_bytes(b"contra")  # step 1: same content
        (nes / "Mario (World).nes").write_bytes(b"mario-2")  # step 2: same file name
        (nes / "PacMan (USA) (Namco).nes").write_bytes(b"pacman-2")  # step 3: same game and region
        (nes / "Zelda (USA).nes").write_bytes(b"zelda-u")  # another region: no match
        (nes / "images" / "Contra (U) [!]-image.png").write_bytes(b"png")
        (nes / "gamelist.xml").write_text(
            "<gameList>"
            "<game><path>./Contra (U) [!].nes</path><name>Contra U</name><desc>Run and gun</desc>"
            "<developer>Other</developer><favorite>true</favorite><playtime>900</playtime>"
            "<image>./images/Contra (U) [!]-image.png</image></game>"
            "<game><path>./Mario (World).nes</path><name>Mario</name><genre>Platform</genre>"
            "<genreid>257</genreid></game>"
            "<game><path>./PacMan (USA) (Namco).nes</path><name>Pac-Man</name><players>2</players></game>"
            "<game><path>./Zelda (USA).nes</path><name>Zelda</name><desc>Hyrule</desc></game>"
            "<game><path>./Gone (USA).nes</path><name>Gone</name><desc>no ROM here</desc></game>"
            "</gameList>", encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def plan(self):
        import workbench_enrich

        return workbench_enrich.enrich_plan(self.roms, self.donor, self.config)

    def test_the_donors_checksums_are_kept_for_the_next_run(self):
        """Merkliste 53: a donor is never scanned; what was read of its files once is not read again."""
        import zipfile

        import workbench_enrich

        with zipfile.ZipFile(self.donor / "nes" / "Mario (World) [zip].zip", "w") as archive:
            archive.writestr("Mario (World).nes", b"mario-1")  # the content of our Mario
        first = self.plan()
        matches = sorted((match.rom, match.step) for platform in first.platforms for match in platform.matches)
        self.assertIn(("Contra (USA).nes", 1), matches)
        with mock.patch.object(workbench_enrich, "_sha256", side_effect=AssertionError("read again")),                 mock.patch.object(workbench_enrich.zipfile, "ZipFile", side_effect=AssertionError("opened again")):
            again = self.plan()
        self.assertEqual(sorted((match.rom, match.step) for platform in again.platforms for match in platform.matches),
                         matches)
        donor_file = self.donor / "nes" / "Contra (U) [!].nes"
        donor_file.write_bytes(b"other!")  # another file under the old name: read anew, no longer the same
        os.utime(donor_file, ns=(donor_file.stat().st_atime_ns, donor_file.stat().st_mtime_ns + 5_000_000_000))
        changed = self.plan()
        self.assertNotIn(("Contra (USA).nes", 1),
                         [(match.rom, match.step) for platform in changed.platforms for match in platform.matches])

    def test_our_contents_compared_show_progress_and_are_kept_for_the_next_run(self):
        import workbench_db
        import workbench_enrich

        reports = []
        workbench_enrich.enrich_plan(self.roms, self.donor, self.config,
                                     lambda platform, done, total, phase: reports.append((phase, platform, done, total)))
        comparing = [report for report in reports if report[0] == "comparing"]
        self.assertTrue(comparing)
        self.assertEqual(comparing[-1][2], comparing[-1][3])
        self.assertTrue(all(report[1] == "nes" for report in reports))
        with workbench_db.Collection(self.roms) as collection:
            kept = {item.name: item.sha256 for item in collection.load_facts("nes")}
        self.assertEqual(kept["Contra (USA).nes"], hashlib.sha256(b"contra").hexdigest())
        reports.clear()
        plan = workbench_enrich.enrich_plan(self.roms, self.donor, self.config,
                                            lambda platform, done, total, phase: reports.append(phase))
        self.assertNotIn("comparing", reports)  # nothing of ours is read twice
        self.assertEqual({match.rom: match.step for match in plan.platforms[0].matches}["Contra (USA).nes"], 1)

    def test_a_chip_shared_by_games_of_one_board_is_no_match(self):
        """Merkliste 13: Pac-Man, Ms. Pac-Man and Pengo share PROMs; one file in common took a stranger's name."""
        import workbench_db

        mame = self.roms / "mame"
        mame.mkdir()
        for name, members in (("blkhearj.zip", {"blk.rom": b"black heart", "shared.prom": b"prom"}),
                              ("clone.zip", {"a.rom": b"aaaa", "b.rom": b"bbbb", "shared.prom": b"prom"})):
            with zipfile.ZipFile(mame / name, "w") as archive:
                for member, data in members.items():
                    archive.writestr(member, data)
        donor = self.donor / "mame"
        donor.mkdir()
        for name, members in (("acrobatm.zip", {"acro.rom": b"acrobat ms", "shared.prom": b"prom"}),
                              ("parent.zip", {"a.rom": b"aaaa", "b.rom": b"bbbb", "shared.prom": b"prom"})):
            with zipfile.ZipFile(donor / name, "w") as archive:
                for member, data in members.items():
                    archive.writestr(member, data)
        (donor / "gamelist.xml").write_text(
            "<gameList><game><path>./acrobatm.zip</path><name>Acrobat Mission</name></game>"
            "<game><path>./parent.zip</path><name>Parent</name></game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        platform = next(item for item in self.plan().platforms if item.directory.name == "mame")
        matches = {match.rom: (match.donor_rom, match.step) for match in platform.matches}
        self.assertNotIn("blkhearj.zip", matches)  # only the PROM in common
        self.assertEqual(matches["clone.zip"], ("parent.zip", 1))  # every file in common

    def test_the_longer_description_wins_and_discarding_brings_ours_back(self):
        """Merkliste 21: our short note gives way to the donor's full text; discard and re-import keep it right."""
        import workbench_db
        import workbench_enrich

        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Contra (USA).nes</path><name>Contra</name><developer>Konami</developer>"
            "<desc>Short</desc></game><game><path>./Mario (World).nes</path><desc>A long text of ours</desc>"
            "</game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        plan = self.plan()
        matches = {match.rom: match for match in plan.platforms[0].matches}
        self.assertEqual(matches["Contra (USA).nes"].values["description"], "Run and gun")
        self.assertEqual(matches["Contra (USA).nes"].replaces, {"description": "Short"})
        self.assertIn("1 description(s) of ours are replaced by a longer one", plan.message())
        workbench_enrich.apply_enrich(plan)
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertEqual(info["Contra (USA).nes"]["description"], "Run and gun")
        self.assertEqual(info["Contra (USA).nes"]["donor"]["description"], "donor/nes/Contra (U) [!].nes")
        self.assertEqual(info["Contra (USA).nes"]["developer"], "Konami")  # not empty: stays
        # the gamelist.xml read again, unchanged: the longer text stays
        workbench_db.scan_all(self.roms, full=True)
        self.assertEqual(workbench_db.load_game_info(self.roms / "nes")["Contra (USA).nes"]["description"],
                         "Run and gun")
        self.assertEqual(workbench_enrich.discard_enrichment(self.roms, self.donor)[0], 3)
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertEqual(info["Contra (USA).nes"]["description"], "Short")
        self.assertEqual(info["Contra (USA).nes"]["donor"], {})
        self.assertEqual(info["Contra (USA).nes"]["before"], {})

    def test_the_collection_enriches_its_arcade_folders_among_themselves(self):
        """Merkliste 21: arcade/joust.zip has a short note, mame/joust.zip the full history and a picture."""
        import workbench_db
        import workbench_enrich

        for folder, members in (("arcade", {"a.rom": b"joust-a", "b.rom": b"joust-b"}),
                                ("mame", {"a.rom": b"joust-a", "b.rom": b"joust-b", "c.rom": b"newer"}),
                                ("fbneo", {"x.rom": b"another set"})):
            (self.roms / folder).mkdir()
            with zipfile.ZipFile(self.roms / folder / "joust.zip", "w") as archive:
                for member, data in members.items():
                    archive.writestr(member, data)
        (self.roms / "mame" / "images").mkdir()
        (self.roms / "mame" / "images" / "joust-image.png").write_bytes(b"png")
        (self.roms / "arcade" / "gamelist.xml").write_text(
            "<gameList><game><path>./joust.zip</path><name>Joust</name><desc>Short</desc></game></gameList>",
            encoding="utf-8")
        (self.roms / "mame" / "gamelist.xml").write_text(
            "<gameList><game><path>./joust.zip</path><name>Joust (Green label)</name><desc>The full history</desc>"
            "<developer>Williams</developer><image>./images/joust-image.png</image></game></gameList>",
            encoding="utf-8")
        (self.roms / "fbneo" / "gamelist.xml").write_text(
            "<gameList><game><path>./joust.zip</path><desc>An even longer text, but another set</desc></game>"
            "</gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        plan = workbench_enrich.enrich_plan(self.roms, self.roms, self.config)
        self.assertIn("arcade folders", plan.message())
        [platform] = plan.platforms  # arcade from mame; fbneo's set has other files; nes is no arcade
        self.assertEqual((platform.name, platform.donor_name), ("arcade", "mame"))
        [match] = platform.matches
        self.assertEqual(match.values, {"description": "The full history", "developer": "Williams"})
        self.assertEqual([item[0] for item in match.media], ["image"])
        workbench_enrich.apply_enrich(plan)
        info = workbench_db.load_game_info(self.roms / "arcade")["joust.zip"]
        self.assertEqual((info["name"], info["description"]), ("Joust", "The full history"))
        self.assertEqual(info["donor"]["description"], f"{self.roms.name}/mame/joust.zip")
        self.assertEqual(workbench_enrich.enriched_from(self.roms, self.roms), (1, 1))
        self.assertEqual(workbench_enrich.discard_enrichment(self.roms, self.roms), (1, 1))
        info = workbench_db.load_game_info(self.roms / "arcade")["joust.zip"]
        self.assertEqual((info["description"], info.get("developer")), ("Short", None))

    def test_f12_lets_the_arcade_folders_fill_each_other_by_itself(self):
        """Merkliste 69: with Enrich... gone, F12 does it, and only when something changed."""
        import workbench_db
        import workbench_golden

        for folder in ("arcade", "mame"):
            (self.roms / folder).mkdir()
            with zipfile.ZipFile(self.roms / folder / "joust.zip", "w") as archive:
                archive.writestr("a.rom", b"joust-a")
                archive.writestr("b.rom", b"joust-b")
        (self.roms / "mame" / "gamelist.xml").write_text(
            "<gameList><game><path>./joust.zip</path><name>Joust</name><desc>The full history</desc></game>"
            "</gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertIn(("the own arcade folders among themselves", 1), plan.enriched)
        self.assertIn("Filled from the own arcade folders among themselves: 1 game(s)", plan.message())
        info = workbench_db.load_game_info(self.roms / "arcade")["joust.zip"]
        self.assertEqual(info["description"], "The full history")
        again = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertEqual(again.enriched, [])  # nothing changed: not again

    def test_which_folders_are_arcade_folders(self):
        from workbench_enrich import is_arcade_folder

        for folder in ("arcade", "mame", "MAME", "mame/MAME", "fbneo", "cps2", "neogeo/# METAL SLUG #", "VARCADE"):
            self.assertTrue(is_arcade_folder(folder), folder)
        for folder in ("nes", "snes", "psx", "megadrive"):
            self.assertFalse(is_arcade_folder(folder), folder)

    def test_a_file_two_games_share_is_no_match_by_content(self):
        """Merkliste 13: Dead or Alive 2 and Crazy Taxi 2 have the same audio track; it took the other's name.
        Two donor entries of different games with one content are no match either; copies of one game are."""
        import workbench_db

        dreamcast = self.roms / "dreamcast"
        dreamcast.mkdir()
        (dreamcast / "Dead or Alive 2 (USA).A1.bin").write_bytes(b"track")
        (dreamcast / "Crazy Taxi 2.A1.bin").write_bytes(b"track")
        (dreamcast / "Soul Calibur (USA).bin").write_bytes(b"soul")
        (dreamcast / "Rayman 2 (USA).bin").write_bytes(b"ray")
        donor = self.donor / "dreamcast"
        donor.mkdir()
        (donor / "Crazy Taxi 2.A1.bin").write_bytes(b"track")
        (donor / "Soul Calibur.bin").write_bytes(b"soul")
        (donor / "Soul Calibur [!].bin").write_bytes(b"soul")
        (donor / "Rayman 2.bin").write_bytes(b"ray")
        (donor / "Other Game.bin").write_bytes(b"ray")
        (donor / "gamelist.xml").write_text(
            "<gameList><game><path>./Crazy Taxi 2.A1.bin</path><name>Crazy Taxi 2</name></game>"
            "<game><path>./Soul Calibur.bin</path><name>Soul Calibur</name></game>"
            "<game><path>./Soul Calibur [!].bin</path><name>Soul Calibur</name></game>"
            "<game><path>./Rayman 2.bin</path><name>Rayman 2</name></game>"
            "<game><path>./Other Game.bin</path><name>Other Game</name></game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        platform = next(item for item in self.plan().platforms if item.directory.name == "dreamcast")
        matches = {match.rom: (match.donor_rom, match.step) for match in platform.matches}
        self.assertNotIn("Dead or Alive 2 (USA).A1.bin", matches)  # the shared track
        self.assertEqual(matches["Crazy Taxi 2.A1.bin"], ("Crazy Taxi 2.A1.bin", 2))  # by its own name
        self.assertEqual(matches["Soul Calibur (USA).bin"][1], 1)  # two copies of one game
        self.assertNotEqual(matches.get("Rayman 2 (USA).bin", (None, None))[1], 1)  # two games, one content

    def test_the_dry_run_matches_in_three_steps_and_changes_nothing(self):
        plan = self.plan()
        [platform] = plan.platforms
        matches = {match.rom: match for match in platform.matches}
        self.assertEqual({rom: match.step for rom, match in matches.items()},
                         {"Contra (USA).nes": 1, "Mario (World).nes": 2, "Pac-Man (USA).nes": 3})
        self.assertEqual(matches["Contra (USA).nes"].values, {"description": "Run and gun"})  # name and developer stay
        self.assertEqual(matches["Mario (World).nes"].genreid, "257")
        self.assertEqual(platform.unmatched, 2)  # Zelda of another region, Gone without a ROM of ours
        message = plan.message()
        self.assertIn("nes \u2190 nes: 3 game(s) (same content 1, same file name 1, same name 1)", message)
        self.assertIn("nes: Pac-Man (USA).nes \u2190 PacMan (USA) (Namco).nes", message)
        self.assertFalse((self.roms / "nes" / "images").exists())

    def test_only_empty_fields_are_filled_and_media_noted(self):
        import workbench_db
        import workbench_enrich

        before, donor_before = CollectionSnapshot(self.roms), CollectionSnapshot(self.donor)
        outcome = workbench_enrich.apply_enrich(self.plan())
        assert_collection_unchanged(self, before)  # nothing copied into the collection
        assert_collection_unchanged(self, donor_before)
        self.assertEqual((outcome.games, outcome.media, outcome.errors), (3, 1, []))
        info = workbench_db.load_game_info(self.roms / "nes")
        contra = info["Contra (USA).nes"]
        self.assertEqual((contra["name"], contra["developer"], contra["description"]), ("Contra", "Konami", "Run and gun"))
        self.assertFalse(contra["favorite"])  # personal fields are never taken
        self.assertIsNone(contra["playtime"])
        self.assertEqual(contra["donor"], {"description": "donor/nes/Contra (U) [!].nes"})
        self.assertEqual(contra["media"]["image"], [str((self.donor / "nes" / "images" / "Contra (U) [!]-image.png")
                                                       .absolute())])
        self.assertEqual(info["Mario (World).nes"]["genre"], "Platform")
        self.assertIn(["genreid", "257", {}], info["Mario (World).nes"]["extra"])
        self.assertEqual(info["Pac-Man (USA).nes"]["players"], "2")
        self.assertIsNone(info["Zelda (Europe).nes"].get("description"))
        self.assertEqual(self.plan().games(), 0)  # a second run has nothing left to give
        self.assertEqual(outcome.changed, [self.roms / "nes"])

    def test_a_new_import_of_the_own_gamelist_keeps_the_donor_values(self):
        import workbench_db
        import workbench_enrich
        from rom_cleanup_workbench import rom_files

        workbench_enrich.apply_enrich(self.plan())
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Contra (USA).nes</path><name>Contra</name><developer>Konami</developer>"
            "<publisher>Konami</publisher></game>"
            "<game><path>./Pac-Man (USA).nes</path><name>Pac-Man</name><players>1-2</players></game></gameList>",
            encoding="utf-8")
        with workbench_db.Collection(self.roms) as collection:
            workbench_db.import_gamelist(collection, self.roms / "nes",
                                         [path.name for path in rom_files(self.roms / "nes")], force=True)
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertEqual(info["Contra (USA).nes"]["description"], "Run and gun")  # the gamelist has none
        self.assertEqual(info["Contra (USA).nes"]["publisher"], "Konami")
        self.assertEqual(info["Pac-Man (USA).nes"]["players"], "1-2")  # the own gamelist wins where it has a value
        self.assertEqual(info["Pac-Man (USA).nes"]["donor"], {})

    def test_the_game_view_names_the_donor(self):
        import workbench_db
        import workbench_enrich
        import workbench_view

        workbench_enrich.apply_enrich(self.plan())
        results = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        result = next(result for result in results if result.title == "Contra")
        info = workbench_db.load_game_info(self.roms / "nes")
        text = str(workbench_view.game_blocks(result, result.keep[0], info, lambda entry: ""))
        self.assertIn("'Description  \u21d0'), ('text', 'Run and gun')", text)
        self.assertIn("taken from another collection: donor/nes/Contra (U) [!].nes", text)

    def test_platforms_without_a_match_share_one_line(self):
        (self.roms / "gb").mkdir()
        self.write("gb", "Other (USA).gb", b"other")
        (self.donor / "gb").mkdir()
        (self.donor / "gb" / "gamelist.xml").write_text(
            "<gameList><game><path>./Nope (USA).gb</path><name>Nope</name></game></gameList>", encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)
        message = self.plan().message()
        self.assertIn("Nothing to take for: gb", message)
        self.assertNotIn("gb \u2190 gb", message)

    def test_platforms_pair_by_name_or_alias(self):
        import workbench_enrich

        (self.roms / "megadrive").mkdir()
        for name in ("genesis", "unknown"):
            (self.donor / name).mkdir()
            (self.donor / name / "gamelist.xml").write_text("<gameList/>", encoding="utf-8")
        pairs, unpaired = workbench_enrich.pair_platforms(self.roms, self.donor)
        self.assertEqual([(ours.name, donor.name) for ours, donor in pairs], [("megadrive", "genesis"), ("nes", "nes")])
        self.assertEqual(unpaired, ["unknown"])

    def test_a_donor_folder_fills_the_folders_merged_into_its_partner(self):
        """Merkliste 51: pspminis and psp/PSP- go into psp; the donor's psp fills them too."""
        import workbench_db
        import workbench_enrich

        (self.roms / "famicom").mkdir()
        (self.roms / "nes" / "top").mkdir()
        self.write("famicom", "Mario Copy (Japan).nes", b"mario-2")
        self.write("nes/top", "Contra Again (USA).nes", b"contra")
        self.write("nes/top", "Other (USA).nes", b"other")
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            collection.plan_merge("famicom", "nes")
        self.assertEqual(workbench_db.integrate_subfolder(self.roms, "nes/top"), "nes")
        pairs, _unpaired = workbench_enrich.pair_platforms(self.roms, self.donor)
        self.assertEqual([(ours.relative_to(self.roms).as_posix(), donor.name) for ours, donor in pairs],
                         [("nes", "nes"), ("famicom", "nes"), ("nes/top", "nes")])
        plan = self.plan()
        found = {platform.name: sorted(match.rom for match in platform.matches) for platform in plan.platforms}
        self.assertEqual(found["famicom"], ["Mario Copy (Japan).nes"])
        self.assertEqual(found["nes/top"], ["Contra Again (USA).nes"])
        workbench_enrich.apply_enrich(plan)
        self.assertEqual(workbench_db.load_game_info(self.roms / "famicom")["Mario Copy (Japan).nes"]["genre"],
                         "Platform")
        with workbench_db.Collection(self.roms) as collection:
            info = collection.game_info("nes/top")
        self.assertEqual(info["Contra Again (USA).nes"]["description"], "Run and gun")

    def test_the_golden_copy_copies_the_media_and_names_missing_ones(self):
        import shutil

        import workbench_db
        import workbench_enrich
        import workbench_golden

        workbench_enrich.apply_enrich(self.plan())
        workbench_db.open_platform(self.roms, self.roms / "nes", self.config, rescan=True)  # a scan keeps them
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertIn("image", info["Contra (USA).nes"]["media"])
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        golden = self.repository.folder / "Golden Copy" / "nes"
        self.assertEqual((golden / "Media" / "Contra (U) [!]-image.png").read_bytes(), b"png")
        self.assertIn("<desc>Run and gun</desc>", (golden / "gamelist.xml").read_text(encoding="utf-8"))
        shutil.rmtree(self.donor)  # the other collection on a drive that is not there now
        workbench_db.open_platform(self.roms, self.roms / "nes", self.config, rescan=True)
        plan = workbench_golden.golden_plan(self.roms, self.config)
        self.assertEqual([(folder, rom, category) for folder, rom, category, _path in plan.missing],
                         [("nes", "Contra (USA).nes", "image")])
        self.assertIn("1 medium/media cannot be found and stay out, for example nes/Contra (USA).nes (image)",
                      plan.message())

    def test_enriching_again_offers_to_discard(self):
        import workbench_db
        import workbench_enrich

        self.assertEqual(workbench_enrich.enriched_from(self.roms, self.donor), (0, 0))
        workbench_enrich.apply_enrich(self.plan())
        workbench_db.edit_game(self.roms / "nes", "Mario (World).nes", {"genre": "Jump and run"})
        self.assertEqual(workbench_enrich.enriched_from(self.roms, self.donor), (3, 1))
        self.assertEqual(workbench_enrich.discard_enrichment(self.roms, self.donor), (3, 1))
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertIsNone(info["Contra (USA).nes"]["description"])
        self.assertEqual(info["Contra (USA).nes"]["developer"], "Konami")  # its own stays
        self.assertNotIn("image", info["Contra (USA).nes"]["media"])
        self.assertEqual(info["Mario (World).nes"]["genre"], "Jump and run")  # edited by hand: stays
        self.assertNotIn(["genreid", "257", {}], info["Mario (World).nes"]["extra"] or [])
        self.assertEqual(info["Pac-Man (USA).nes"]["name"], "Pac-Man")  # created entry: its file's title again
        self.assertIsNone(info["Pac-Man (USA).nes"]["players"])
        self.assertEqual(workbench_enrich.enriched_from(self.roms, self.donor), (0, 0))

class EquivalentMediaTests(OverviewWindowBase):
    """Media a file name does not fit exactly, assigned by the rules' name comparison."""

    def setUp(self):
        super().setUp()
        nes = self.roms / "nes"
        (nes / "images").mkdir()
        for name in ("Bard's Tale  The (USA).nes", "Pac-Man (USA).nes", "Contra (USA).nes", "Contra (Japan).nes"):
            self.write("nes", name, name.encode())
        for name in ("Bard's Tale, The (USA)-image.png", "PacMan (USA) (Namco)-image.png", "Contra (U) [!]-image.png",
                     "Unknown (USA)-image.png"):
            self.write("nes", "images/" + name, b"m")

    def found(self, strict=False):
        import workbench_gamelist

        roms = [path.name for path in (self.roms / "nes").iterdir() if path.is_file()]
        found = workbench_gamelist.find_media(self.roms / "nes", roms, strict=strict)
        return sorted((rom, path) for rom, _category, path, _stamp in found.equivalent), found

    def test_the_same_game_by_name_comparison(self):
        equivalent, found = self.found()
        self.assertEqual(equivalent, [
            ("Bard's Tale  The (USA).nes", "images/Bard's Tale, The (USA)-image.png"),  # same brackets
            ("Contra (Japan).nes", "images/Contra (U) [!]-image.png"),  # no file with the same brackets:
            ("Contra (USA).nes", "images/Contra (U) [!]-image.png"),  # the medium belongs to the game
            ("Pac-Man (USA).nes", "images/PacMan (USA) (Namco)-image.png"),
        ])
        self.assertEqual([path for _category, path, _stamp in found.unassigned], ["images/Unknown (USA)-image.png"])

    def test_strictly_only_one_file_with_the_same_brackets(self):
        equivalent, _found = self.found(strict=True)
        self.assertEqual(equivalent, [("Bard's Tale  The (USA).nes", "images/Bard's Tale, The (USA)-image.png")])

    def test_scanned_they_count_as_media_of_the_rom_and_in_the_report(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertEqual(info["Pac-Man (USA).nes"]["media"]["image"], ["images/PacMan (USA) (Namco)-image.png"])
        report = workbench_db.gamelist_report(self.roms / "nes")
        self.assertIn(("Pac-Man (USA).nes", "images/PacMan (USA) (Namco)-image.png"), report["equivalent"])
        self.assertEqual(report["unassigned"], [("image", "images/Unknown (USA)-image.png")])

    def test_the_identical_copy_hands_its_image_to_the_one_that_stays(self):
        import workbench_db

        nes = self.roms / "nes"
        self.write("nes", "Bard's Tale, The (USA).nes", "Bard's Tale  The (USA).nes".encode())  # same content
        (nes / "images" / "Bard's Tale, The (USA)-image.png").rename(nes / "images" / "Bard's Tale  The (USA)-image.png")
        workbench_db.scan_all(self.roms)
        review = self.analyze(nes)
        result = next(result for result in review.results if result.title.startswith("Bard"))
        self.assertEqual([entry.path.name for entry in result.marked], ["Bard's Tale  The (USA).nes"])
        import workbench_golden

        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        golden = self.repository.folder / "Golden Copy" / "nes"
        self.assertTrue((golden / "Media" / "Bard's Tale  The (USA)-image.png").is_file())
        self.assertFalse((golden / "Bard's Tale  The (USA).nes").exists())
        gamelist = (golden / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<path>./Bard's Tale, The (USA).nes</path>", gamelist.replace("&apos;", "'"))
        self.assertIn("./Media/Bard's Tale  The (USA)-image.png", gamelist.replace("&apos;", "'"))

    def test_enrich_counts_and_skips_by_the_name_comparison(self):
        import workbench_db
        import workbench_enrich

        donor = self.roms.parent / "donor" / "nes"
        (donor / "images").mkdir(parents=True)
        for name in ("Pac-Man (USA).nes", "Contra (USA).nes"):
            (donor / name).write_bytes(b"other")
        (donor / "images" / "Pac-Man (USA)-image.png").write_bytes(b"png")  # we have one by the name comparison
        (donor / "images" / "Contra (USA) (Rev 1)-marquee.png").write_bytes(b"png")  # other brackets: strict, no
        (donor / "images" / "Contra, The (USA)-video.mp4").write_bytes(b"mp4")  # found by the name comparison
        (donor / "gamelist.xml").write_text(
            "<gameList><game><path>./Pac-Man (USA).nes</path><name>Pac</name>"
            "<image>./images/Pac-Man (USA)-image.png</image></game>"
            "<game><path>./Contra (USA).nes</path><name>Contra</name></game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        plan = workbench_enrich.enrich_plan(self.roms, donor.parent, self.config)
        media = {match.rom: [(category, target, by_name) for category, _file, target, by_name in match.media]
                 for match in plan.platforms[0].matches}
        self.assertNotIn("image", [category for category, _target, _by in media.get("Pac-Man (USA).nes", [])])
        self.assertEqual(media["Contra (USA).nes"], [("video", "videos/Contra (USA)-video.mp4", True)])
        self.assertIn("1 of the media files were found by comparing names", plan.message())


class PlayedSettingTests(OverviewWindowBase):
    """Stage 4: favorites and played games, only noted or kept (a setting, also per platform)."""

    def setUp(self):
        super().setUp()
        for name in ("Game (USA).nes", "Game (Europe).nes", "Game (Europe).srm", "Game (USA).srm"):
            self.write("nes", name, name.encode())
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Game (Europe).nes</path><name>G</name><favorite>true</favorite>"
            "<playtime>600</playtime></game></gameList>", encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def decided(self, prefer):
        import workbench_db

        config = replace(self.config, prefer_played=prefer)
        result = workbench_db.open_platform(self.roms, self.roms / "nes", config)[0]
        return ([entry.path.name for entry in result.keep], [entry.path.name for entry in result.marked],
                {entry.path.name: [getattr(note, "kind", "") for note in entry.notes]
                 for entry in result.keep + result.marked})

    def test_only_a_note_by_default(self):
        keep, marked, notes = self.decided(False)
        self.assertEqual(keep, ["Game (USA).nes", "Game (USA).srm"])
        self.assertIn("Game (Europe).nes", marked)
        self.assertIn("played_marked", notes["Game (Europe).nes"])

    def test_prefer_keeps_the_favorite_and_its_save(self):
        keep, marked, notes = self.decided(True)
        self.assertEqual(keep[0], "Game (Europe).nes")
        self.assertIn("Game (Europe).srm", keep)
        self.assertEqual(sorted(marked), ["Game (USA).nes", "Game (USA).srm"])
        self.assertIn("kept_played", notes["Game (Europe).nes"])
        self.assertIn("replaced_by_played", notes["Game (USA).nes"])

    def test_the_overview_counts_with_the_setting(self):
        import workbench_db

        self.assertNotEqual(workbench_db.config_key(self.config),
                            workbench_db.config_key(replace(self.config, prefer_played=True)))

    def test_the_setting_is_saved_in_the_file_and_per_platform(self):
        import workbench_db

        config_file = rf.ConfigFile(self.roms.parent / "redundanz_config.json")
        workbench_db.save_settings_for(config_file, None, None, False, "en", ["USA", "none"], [], False, True)
        self.assertTrue(config_file.read()["prefer_played"])
        self.assertTrue(rf.Config.load(config_file.path).prefer_played)
        workbench_db.save_settings_for(config_file, self.roms, "nes", True, "en", ["USA", "none"], [], False, False)
        values, own = workbench_db.settings_for(config_file, self.roms, "nes")
        self.assertTrue(own)
        self.assertFalse(values["prefer_played"])
        self.assertTrue(config_file.read()["prefer_played"])  # the general setting stays


WRITE_GAMELIST = """<?xml version="1.0" encoding="utf-8"?>
<gameList>
  <provider><system>arcade</system><software>ARRM</software><web>https://example.org</web></provider>
  <game id="39870" source="ss">
    <path>./10yard.zip</path>
    <name>10-Yard Fight</name>
    <desc>Football &amp; more.</desc>
    <rating>0.3</rating>
    <releasedate>19840101T000000</releasedate>
    <players>1-2</players>
    <favorite>true</favorite>
    <playcount>0</playcount>
    <genreid>1538</genreid>
    <scrap name="ScreenScraper" date="20261108"/>
    <wheel>./images/10yard-wheel.png</wheel>
    <logo>./images/10yard-wheel.png</logo>
  </game>
</gameList>
"""


class EditGameDataTests(OverviewWindowBase):
    """Stage 6: the form's values, saving them, and their protection against a new import."""

    def setUp(self):
        super().setUp()
        self.fill()
        _game_view_platform(self.roms / "nes")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def info(self):
        import workbench_db

        return workbench_db.load_game_info(self.roms / "nes")

    def test_the_form_reads_stars_and_dates(self):
        import workbench_view

        form = workbench_view.form_values(self.info()["Title (USA).nes"])
        self.assertEqual((form["name"], form["rating"], form["favorite"]), ("Title Fight", "3", True))
        values = workbench_view.parse_form(dict(form, rating="3,5", release_date="1988-3"))
        self.assertEqual((values["rating"], values["release_date"]), (0.7, "1988-03-01"))
        for bad in ({"rating": "6"}, {"rating": "viel"}, {"release_date": "1988-13-01"}, {"release_date": "88"}):
            with self.assertRaises(ValueError):
                workbench_view.parse_form(dict(form, **bad))

    def test_edits_stay_against_a_new_import_and_are_written(self):
        import workbench_db
        import workbench_view

        form = workbench_view.form_values(self.info()["Title (USA).nes"])
        changed = workbench_db.edit_game(self.roms / "nes", "Title (USA).nes", dict(form, name="My Title", rating="4.5"))
        self.assertEqual(sorted(changed), ["name", "rating"])
        gamelist = self.roms / "nes" / "gamelist.xml"
        gamelist.write_text(GAME_VIEW_GAMELIST.replace("A game.", "Other."), encoding="utf-8")
        stat = gamelist.stat()
        os.utime(gamelist, ns=(stat.st_atime_ns, stat.st_mtime_ns + 9_000_000_000))
        workbench_db.scan_all(self.roms)
        usa = self.info()["Title (USA).nes"]
        self.assertEqual((usa["name"], usa["rating"], usa["description"]), ("My Title", 0.9, "Other."))
        self.assertEqual(usa["edited"], {"name", "rating"})
        self.assertEqual(workbench_db.edit_game(self.roms / "nes", "Title (USA).nes",
                                                workbench_view.form_values(usa)), [])  # nothing changed
        import workbench_golden

        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))  # e acts in the golden copy
        golden = self.repository.folder / "Golden Copy" / "nes" / "gamelist.xml"
        self.assertIn("<name>My Title</name>", golden.read_text(encoding="utf-8"))
        self.assertNotIn("My Title", gamelist.read_text(encoding="utf-8"))  # the collection's stays as it is

    def test_an_empty_entry_becomes_a_real_one(self):
        import workbench_db
        import workbench_view

        japan = self.info()["Title (Japan).nes"]
        self.assertTrue(japan["created"])
        workbench_db.edit_game(self.roms / "nes", "Title (Japan).nes",
                               dict(workbench_view.form_values(japan), developer="Studio"))
        japan = self.info()["Title (Japan).nes"]
        self.assertFalse(japan["created"])
        self.assertEqual(workbench_view.list_title(japan), "Title")
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.info_count("nes"), 2)

    def test_the_game_view_marks_edited_fields(self):
        import workbench_db
        import workbench_view

        form = workbench_view.form_values(self.info()["Title (USA).nes"])
        workbench_db.edit_game(self.roms / "nes", "Title (USA).nes", dict(form, genre="Sport"))
        review = self.analyze(self.roms / "nes")
        result = next(item for item in review.results if item.title == "Title")
        entry = next(item for item in result.keep + result.marked if item.path.name == "Title (USA).nes")
        _title, _name, blocks = workbench_view.game_blocks(result, entry, self.info(), lambda item: "")
        fields = {block[1]: block[2] for block in blocks if block[0] == "field"}
        self.assertEqual(fields["Genre"], "Sport  ✎")
        self.assertTrue(any(block[0] == "note" and "changed by hand" in block[1] for block in blocks))


class EditGameWindowTests(GameViewWindowTests):
    """e in the window's game view."""

    test_the_name_column = test_i_opens_the_game_view_and_esc_and_q_close_it = None
    test_a_double_click_opens_it = test_n_marks_no_game_and_g_shows_the_report = None

    def edit_open(self):
        window = self.opened()
        row = self.row_of(window, "Title (USA).nes")
        window.tree.selection_set(row)
        window.tree.focus(row)
        window.toggle_game_view()
        window._edit_key()
        self.assertIsNotNone(window.edit_panel)
        self.assertIsNone(window.info_panel)
        return window

    def test_e_edits_and_saves(self):
        window = self.edit_open()
        window.edit_panel.fields["name"].set("New Name")
        window.edit_panel.fields["description"].delete("1.0", "end")
        window.edit_panel.fields["description"].insert("1.0", "Line one.\nLine two.")
        window.save_edit()
        self.assertIsNone(window.edit_panel)
        self.assertEqual(window.info_panel.kind, "game")
        self.assertIn("New Name  ✎", window.info_panel.plain_text())
        self.assertIn("2 field(s) saved", window.status.get())
        row = self.row_of(window, "Title (USA).nes")
        self.assertEqual(window.tree.item(window.tree.parent(window.tree.parent(row)), "text"), "New Name (Title)")

    def test_a_wrong_value_keeps_the_form_and_esc_goes_back_unsaved(self):
        import rom_cleanup_workbench_window as wm

        window = self.edit_open()
        window.edit_panel.fields["rating"].set("7")
        with mock.patch.object(wm.messagebox, "showerror") as error:
            window.save_edit()
        self.assertIn("0 to 5 stars", error.call_args[0][1])
        self.assertIsNotNone(window.edit_panel)
        window.edit_panel.fields["name"].set("Not saved")
        window._quit_key()  # q outside a field does not throw the form away
        self.assertIsNotNone(window.edit_panel)
        window._on_escape()
        self.assertIsNone(window.edit_panel)
        self.assertEqual(window.info_panel.kind, "game")
        self.assertNotIn("Not saved", window.info_panel.plain_text())


class EditGameTerminalTests(GameViewTerminalTests):
    """e in the terminal version's game view."""

    test_name_column_game_view_n_and_report = test_no_name_column_without_information = None

    async def test_e_edits_saves_and_esc_goes_back(self):
        app = self.app(self.roms / "nes")
        async with app.run_test(size=(160, 50)) as pilot:
            await self.settle(app, pilot)
            usa = self.row_key(app, "Title (USA).nes")
            app._place_cursor(usa, [usa])
            await pilot.press("enter", "e")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.EditScreen)
            name = app.screen.query_one("#edit-name")
            self.assertEqual(name.value, "Title Fight")
            await pilot.press("x")  # typed into the field, not a deletion mark
            await pilot.press("ctrl+s")
            await pilot.pause()
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.InfoScreen)
            self.assertIn("Title Fightx  ✎", app.screen.text().plain)
            self.assertEqual(app.review.moved_count(), 0)
            await pilot.press("e")
            await pilot.pause()
            app.screen.query_one("#edit-rating").value = "9"
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)  # the message about the rating
            app.screen.dismiss(None)
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.EditScreen)
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.InfoScreen)



class EnterAndF12Tests(GameViewWindowTests):
    """2026-11-25: Enter opens the game view (formerly i), F12 runs the cleanup (formerly Enter)."""

    test_the_name_column = test_i_opens_the_game_view_and_esc_and_q_close_it = None
    test_a_double_click_opens_it = test_n_marks_no_game_and_g_shows_the_report = None

    def test_enter_opens_and_closes_the_game_view_and_f12_runs_the_cleanup(self):
        window = self.opened()
        row = self.row_of(window, "Title (USA).nes")
        window.tree.selection_set(row)
        window.tree.focus(row)
        with mock.patch.object(window, "confirm_delete") as cleanup:
            window._enter_key()
            self.assertEqual(window.info_panel.kind, "game")
            with mock.patch.object(window.info_panel, "open_medium") as opened:
                window._enter_key()  # the medium, no longer back to the list (Merkliste 165)
            opened.assert_called_once_with()
            window._on_escape()
            self.assertIsNone(window.info_panel)
            cleanup.assert_not_called()
        self.assertTrue(window.root.bind("<F12>"))  # Tk names no method here; key events need focus


class FrontendPlacesTests(OverviewWindowBase):
    """Stage 7: gamelists and media that ES-DE and RetroPie keep outside the platform folder."""

    def setUp(self):
        super().setUp()
        self.fill()
        self.home = self.roms.parent / "home"
        patcher = mock.patch.dict(os.environ, {"RCW_FRONTEND_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.esde = self.home / "ES-DE" / "gamelists" / "nes"
        self.esde.mkdir(parents=True)
        (self.esde / "gamelist.xml").write_text(
            "<gameList><game><path>./Title (USA).nes</path><name>From ES-DE</name></game>"
            "<game><path>%ROMPATH%/nes/Title (Japan).nes</path><name>Japan</name></game></gameList>",
            encoding="utf-8")
        covers = self.home / "ES-DE" / "downloaded_media" / "nes" / "covers"
        covers.mkdir(parents=True)
        (covers / "Title (USA).png").write_bytes(b"png")

    def info(self):
        import workbench_db

        return workbench_db.load_game_info(self.roms / "nes")

    def test_the_es_de_gamelist_and_media_are_found(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        info = self.info()
        self.assertEqual((info["Title (USA).nes"]["name"], info["Title (Japan).nes"]["name"]), ("From ES-DE", "Japan"))
        cover = str(self.home / "ES-DE" / "downloaded_media" / "nes" / "covers" / "Title (USA).png")
        self.assertEqual(info["Title (USA).nes"]["media"]["cover"], [cover])
        summary = workbench_db.gamelist_summary(self.roms / "nes")
        self.assertIn("read from", summary)
        self.assertIn("ES-DE", summary)
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.media_only_of("nes", ["Title (USA).nes"]), [])  # never deleted outside

    def test_the_platform_folders_own_gamelist_comes_first(self):
        import workbench_db

        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Title (USA).nes</path><name>Own</name></game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        self.assertEqual(self.info()["Title (USA).nes"]["name"], "Own")
        self.assertNotIn("read from", workbench_db.gamelist_summary(self.roms / "nes"))

    def test_a_changed_es_de_gamelist_is_read_again(self):
        import workbench_db

        workbench_db.scan_all(self.roms)
        path = self.esde / "gamelist.xml"
        path.write_text(path.read_text(encoding="utf-8").replace("From ES-DE", "Changed"), encoding="utf-8")
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 9_000_000_000))
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.state(self.roms / "nes"), "changed")
        workbench_db.scan_all(self.roms)
        self.assertEqual(self.info()["Title (USA).nes"]["name"], "Changed")
        self.assertEqual(workbench_db.gamelist_path(self.roms / "nes"), path)

    def test_the_media_directory_of_es_de_settings_counts(self):
        import workbench_gamelist

        media = self.roms.parent / "media"
        (media / "nes" / "screenshots").mkdir(parents=True)
        settings = self.home / "ES-DE" / "settings"
        settings.mkdir(parents=True)
        (settings / "es_settings.xml").write_text(
            f'<string name="MediaDirectory" value="{media.as_posix()}" />', encoding="utf-8")
        places = workbench_gamelist.media_places(self.roms / "nes")
        self.assertEqual(places[0], media / "nes")
        self.assertIn(self.home / "ES-DE" / "downloaded_media" / "nes", places)

    def test_an_older_database_gets_the_source_column(self):
        import sqlite3

        import workbench_db

        folder = self.repository.database
        db = sqlite3.connect(folder / "rom_cleanup_workbench.sqlite")
        db.executescript(workbench_db._SCHEMA.replace(",\n    source TEXT\n", "\n", 1))
        db.execute("INSERT INTO schema_info (version) VALUES (3)")
        db.commit()
        db.close()
        with workbench_db.Collection(self.roms) as collection:
            columns = {row[1] for row in collection._db.execute("PRAGMA table_info(gamelist_files)")}
            version = collection._db.execute("SELECT version FROM schema_info").fetchone()[0]
        self.assertIn("source", columns)
        self.assertEqual(version, 18)

    def test_an_older_database_gets_the_donor_column(self):
        import sqlite3

        import workbench_db

        folder = self.repository.database
        db = sqlite3.connect(folder / "rom_cleanup_workbench.sqlite")
        db.executescript(workbench_db._SCHEMA.replace(
            "\n    donor_json TEXT,  -- column -> where it was taken from when enriching from another collection", ""))
        db.execute("INSERT INTO schema_info (version) VALUES (5)")
        db.commit()
        db.close()
        with workbench_db.Collection(self.roms) as collection:
            columns = {row[1] for row in collection._db.execute("PRAGMA table_info(game_info)")}
            version = collection._db.execute("SELECT version FROM schema_info").fetchone()[0]
        self.assertIn("donor_json", columns)
        self.assertEqual(version, 18)

    def test_an_older_database_gets_the_removed_column_and_counts_again(self):
        import sqlite3

        import workbench_db

        (self.roms / "nes").mkdir(parents=True, exist_ok=True)
        (self.roms / "nes" / "Gone (Japan).nes").write_bytes(b"j")
        (self.roms / "nes" / "Stays (USA).nes").write_bytes(b"u")
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            collection._db.execute("UPDATE schema_info SET version = 4")
            collection._db.commit()
        db = sqlite3.connect(self.repository.database / "rom_cleanup_workbench.sqlite")
        db.execute("ALTER TABLE platforms DROP COLUMN removed")
        db.commit()
        db.close()
        config = replace(self.config, delete_tags=["Japan"])
        [row] = [row for row in workbench_db.overview(self.roms, config) if row.folder == "nes"]
        self.assertEqual(row.removed, 1)


class GameViewKeysTests(GameViewWindowTests):
    """F1 and ? in the game view show its own keys and give the view back (2026-11-25)."""

    test_the_name_column = test_i_opens_the_game_view_and_esc_and_q_close_it = None
    test_a_double_click_opens_it = test_n_marks_no_game_and_g_shows_the_report = None

    def test_f1_in_the_game_view(self):
        window = self.opened()
        row = self.row_of(window, "Title (USA).nes")
        window.tree.selection_set(row)
        window.tree.focus(row)
        window._enter_key()
        window.toggle_keys()
        self.assertEqual(window.keys_panel.context, "game")
        self.assertIn(("e", "Edit the game's information"), window.keys_panel.key_labels)
        self.assertFalse(window.info_panel.frame.winfo_manager())  # hidden behind the keys
        window._enter_key()  # does nothing while the keys are shown
        window._edit_key()
        self.assertIsNone(window.edit_panel)
        window._on_escape()  # closes the keys only
        self.assertIsNone(window.keys_panel)
        self.assertEqual(window.info_panel.kind, "game")
        self.assertTrue(window.info_panel.frame.winfo_manager())


class GameViewKeysTerminalTests(GameViewTerminalTests):
    """F1 in the terminal version's game view."""

    test_name_column_game_view_n_and_report = test_no_name_column_without_information = None

    async def test_f1_in_the_game_view(self):
        app = self.app(self.roms / "nes")
        async with app.run_test(size=(160, 50)) as pilot:
            await self.settle(app, pilot)
            usa = self.row_key(app, "Title (USA).nes")
            app._place_cursor(usa, [usa])
            await pilot.press("enter", "f1")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.KeysScreen)
            self.assertEqual(app.screen.context, "game")
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.InfoScreen)


class GenreIdTests(unittest.TestCase):
    """The numeric <genreid> of a gamelist.xml: Recalbox's genre list (main x 256 + sub)."""

    def setUp(self):
        translations.set_language("en")
        self.addCleanup(translations.set_language, "en")

    def test_numbers_and_names(self):
        import workbench_genres

        self.assertIsNone(workbench_genres.genre_name("abc"))

    def test_every_genre_has_a_name_in_every_language(self):
        import workbench_genres

        for language in translations.LANGUAGES:
            translations.set_language(language)
            for number in workbench_genres.GENRES:
                name = workbench_genres.genre_name(number)
                self.assertTrue(name and not name.startswith("genre."), (language, number))

    def test_the_game_view_names_the_genre(self):
        import workbench_view

        entry = mock.Mock()
        entry.path = Path("10yard.zip")
        result = mock.Mock(keep=[entry], marked=[], title="10yard")
        info = {"10yard.zip": {"kind": "game", "name": "10-Yard Fight", "extra": [["genreid", "1538", {}]],
                               "media": {}, "created": False, "edited": set()}}
        _title, _name, blocks = workbench_view.game_blocks(result, entry, info, lambda item: "")
        self.assertIn(("field", "Genre", "Sports simulation (Sports)"), blocks)
        self.assertFalse([block for block in blocks if block[1] == "genreid"])

    def test_the_genre_stands_above_the_description_with_text_and_number(self):
        import workbench_gameview
        import workbench_golden
        from workbench_genres import view_label

        info = {"name": "Mole", "genre": "Maze / Digging", "description": "Long.", "players": "1",
                "extra": [["genreid", "257", {}]]}
        game = workbench_golden.GoldenGame("nes", "Mole.nes", "nes", "nes/Mole.nes", 1, info)
        blocks = workbench_gameview.golden_game_view(game).blocks
        fields = [block[1] for block in blocks if block[0] == "field"]
        self.assertEqual(fields[:3], ["Name", "Genre", "Players"])
        self.assertLess(blocks.index(("field", "Genre", "Maze / Digging · Platform (Action)")),
                        blocks.index(("text", "Long.")))
        game.edited = {"genreid"}
        self.assertIn(("field", "Genre", "Maze / Digging · Platform (Action)  ✎"),
                      workbench_gameview.golden_game_view(game).blocks)
        self.assertEqual([view_label("Platform / Run", "257"), view_label("Action", "256"), view_label("", "256"),
                          view_label("Quiz", "0"), view_label("Quiz", "99999"), view_label(None, "0")],
                         ["Platform / Run", "Action", "Action", "Quiz", "Quiz", None])

    def test_the_golden_copy_reads_the_genre_number(self):
        import workbench_golden

        with tempfile.TemporaryDirectory() as folder:
            gamelist = Path(folder) / "gamelist.xml"
            gamelist.write_text("<gameList><game><path>./a.nes</path><genreid>1538</genreid></game></gameList>",
                                encoding="utf-8")
            info, _media = workbench_golden._read_entries(gamelist)["a.nes"]
        self.assertEqual(info["extra"], [["genreid", "1538", {}]])


GENRE_GAMELIST = """<gameList>
  <game><path>./Zeta (USA).nes</path><name>Zeta</name><genreid>257</genreid></game>
  <game><path>./Alpha (USA).nes</path><name>Alpha</name><genreid>1538</genreid></game>
  <game><path>./Mid (USA).nes</path><name>Mid</name><genreid>256</genreid></game>
</gameList>
"""


class GenreSortAndEditTests(OverviewWindowBase):
    """The genre column, sorting by a click on its heading, and the genre choice of the form."""

    def setUp(self):
        super().setUp()
        for name in ("Zeta (USA).nes", "Alpha (USA).nes", "Mid (USA).nes", "None (USA).nes"):
            self.write("nes", name, name.encode())
        (self.roms / "nes" / "gamelist.xml").write_text(GENRE_GAMELIST, encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def opened(self):
        window = self.make_window(self.roms / "nes", settings=self.roms.parent / "list.json")
        window.open_folder(self.roms / "nes")
        self.wait(window)
        return window

    def titles(self, window):
        return [window.tree.item(row, "text") for row in window.tree.get_children() if not row.endswith("s")
                and window.tree.item(row, "text").strip("─ ")]

    def test_the_window_sorts_by_genre_and_back(self):
        window = self.opened()
        self.assertIn("genre", window.tree["displaycolumns"])
        self.assertEqual(self.titles(window), ["Alpha", "Mid", "None", "Zeta"])
        self.assertEqual(window.tree.set("g0", "genre"), "Sports simulation")
        window.toggle_genre_sort()
        self.assertEqual(self.titles(window), ["Mid", "Zeta", "Alpha", "None"])  # 256, 257, 1538, none last
        self.assertIn("▲", window.tree.heading("genre", "text"))
        again = self.opened()  # remembered
        self.assertEqual(self.titles(again), ["Mid", "Zeta", "Alpha", "None"])
        again.sort_list("name")
        self.assertEqual(self.titles(again), ["Alpha", "Mid", "None", "Zeta"])

    def test_the_genre_is_chosen_in_the_form_and_kept_against_an_import(self):
        import os

        import workbench_db

        window = self.opened()
        row = next(row for row, (_r, entry) in window._files.items() if entry.path.name == "None (USA).nes")
        window.tree.selection_set(row)
        window.tree.focus(row)
        window.toggle_game_view()
        window._edit_key()
        panel = window.edit_panel
        label = next(label for number, label in zip(panel.genre_numbers, panel.genre_labels) if number == 0x0B00)
        panel.fields["genreid"].set(label)
        window.save_edit()
        self.assertIn("Genre: Puzzle & logic", window.info_panel.plain_text())
        gamelist = self.roms / "nes" / "gamelist.xml"
        gamelist.write_text(GENRE_GAMELIST.replace("<genreid>1538</genreid>", "<genreid>1537</genreid>")
                            + "<!-- -->", encoding="utf-8")
        stat = gamelist.stat()
        os.utime(gamelist, ns=(stat.st_atime_ns, stat.st_mtime_ns + 9_000_000_000))
        workbench_db.scan_all(self.roms)
        info = workbench_db.load_game_info(self.roms / "nes")
        import workbench_view

        self.assertEqual(workbench_view.genre_of(info["None (USA).nes"]), "2816")
        self.assertEqual(workbench_view.genre_of(info["Alpha (USA).nes"]), "1537")  # not edited: the import wins
        workbench_db.edit_game(self.roms / "nes", "None (USA).nes",
                               dict(workbench_view.form_values(info["None (USA).nes"]), genreid=None))
        self.assertIsNone(workbench_view.genre_of(workbench_db.load_game_info(self.roms / "nes")["None (USA).nes"]))


class GenreTerminalTests(OverviewTerminalBase):
    """The genre column and its sorting in the terminal version."""

    def setUp(self):
        super().setUp()
        for name in ("Zeta (USA).nes", "Alpha (USA).nes", "Mid (USA).nes"):
            (self.roms / "nes" / name).write_bytes(name.encode())
        (self.roms / "nes" / "gamelist.xml").write_text(GENRE_GAMELIST, encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)

    async def test_genre_column_and_sorting(self):
        app = self.app(self.roms / "nes")
        async with app.run_test(size=(180, 50)) as pilot:
            await self.settle(app, pilot)
            table = app.query_one("#games")
            self.assertEqual([column.key.value for column in table.ordered_columns],
                             ["file", "size", "note", "genre"])
            self.assertEqual([result.title for result in app._visible][:3], ["Alpha", "Mid", "Title"])
            app.sort_list("genre")
            await pilot.pause()
            self.assertEqual([result.title for result in app._visible], ["Mid", "Zeta", "Alpha", "Title"])
            from textual.widgets.data_table import ColumnKey

            self.assertIn("▲", str(table.columns[ColumnKey("genre")].label))
            app.sort_list("name")
            await pilot.pause()
            self.assertEqual([result.title for result in app._visible][0], "Alpha")


class GameHeadingTests(unittest.TestCase):
    """The heading of a game: the scraper's name of the kept file, our title in brackets."""

    def test_heading(self):
        import workbench_view

        def entry(name):
            item = mock.Mock()
            item.path = Path(name)
            return item

        usa, japan = entry("10yard (USA).zip"), entry("10yard (Japan).zip")
        result = mock.Mock(keep=[usa], marked=[japan], title="10yard")
        info = {"10yard (USA).zip": {"kind": "game", "name": "10-Yard Fight", "created": False},
                "10yard (Japan).zip": {"kind": "game", "name": "Japan name", "created": False}}
        self.assertEqual(workbench_view.game_heading(result, info), "10-Yard Fight (10yard)")
        info["10yard (USA).zip"]["name"] = "10YARD"
        self.assertEqual(workbench_view.game_heading(result, info), "10YARD")  # the same: once
        info["10yard (USA).zip"]["created"] = True  # an empty entry has no name of the scraper
        self.assertEqual(workbench_view.game_heading(result, info), "10yard")
        self.assertEqual(workbench_view.game_heading(mock.Mock(keep=[], marked=[japan], title="10yard"), info),
                         "10yard")  # only the kept file counts


    def test_the_list_sorts_by_the_name_shown(self):
        import workbench_view

        def result(file, title):
            item = mock.Mock()
            item.path = Path(file)
            return mock.Mock(keep=[item], marked=[], title=title)

        numbered = result("000501.chd", "000501")  # a numbered file: its name only in the gamelist.xml
        bond = result("007 - Tomorrow Never Dies (USA).PBP", "007 - Tomorrow Never Dies")
        alien = result("Alien Resurrection (USA).PBP", "Alien Resurrection")
        info = {"000501.chd": {"kind": "game", "name": "Speed Racer", "created": False}}
        games = sorted([numbered, bond, alien], key=lambda game: workbench_view.name_sort_key(game, info))
        self.assertEqual(games, [bond, alien, numbered])  # Speed Racer under S (Merkliste 59)
        self.assertEqual(workbench_view.name_sort_key(alien, None), "alien resurrection")

class ManufacturerTests(unittest.TestCase):
    """Who made a platform, for the collection overview."""

    def test_folders_and_their_variants(self):
        from workbench_platforms import manufacturer

        self.assertEqual(manufacturer("snes"), "Nintendo")
        self.assertEqual(manufacturer("SNESH"), "Nintendo")  # case does not matter
        self.assertEqual(manufacturer("megadrive-japan"), "Sega")
        self.assertEqual(manufacturer("msx2+"), "Microsoft / ASCII (MSX)")
        self.assertEqual(manufacturer("cps2"), "Capcom")
        self.assertIsNone(manufacturer("bios"))  # no games
        self.assertIsNone(manufacturer("unknownbox"))

    def test_rows_by_manufacturer_and_by_the_consoles_year(self):
        from types import SimpleNamespace

        from workbench_platforms import group_rows, release_year

        rows = [SimpleNamespace(folder=name) for name in ("bios", "doom", "gb", "megadrive", "n64", "nes",
                                                         "scummvm", "sms", "snes", "snesh")]
        groups = group_rows(rows)  # in the order given, groups alphabetical, Other last
        self.assertEqual([label for label, _rows in groups], ["Engines and ports", "Nintendo", "Sega", "Other"])
        self.assertEqual([row.folder for row in groups[1][1]], ["gb", "n64", "nes", "snes", "snesh"])
        by_year = dict(group_rows(rows, by_year=True))
        self.assertEqual([row.folder for row in by_year["Nintendo"]], ["nes", "gb", "snes", "snesh", "n64"])
        self.assertEqual([row.folder for row in by_year["Sega"]], ["sms", "megadrive"])
        self.assertEqual([row.folder for row in dict(group_rows(rows, by_year=True, descending=True))["Nintendo"]],
                         ["n64", "snesh", "snes", "gb", "nes"])
        self.assertEqual([row.folder for row in by_year["Engines and ports"]], ["doom", "scummvm"])  # no year: by name
        self.assertEqual((release_year("SNESH"), release_year("doom")), (1990, None))

    def test_groups_speak_the_language(self):
        from workbench_platforms import manufacturer, manufacturer_label

        self.assertEqual(manufacturer("mame"), "maker.arcade")
        self.assertEqual(manufacturer_label("mame"), "Arcade (various makers)")
        translations.set_language("de")
        self.addCleanup(translations.set_language, "en")
        self.assertEqual(manufacturer_label("scummvm"), "Engines und Portierungen")
        self.assertEqual(manufacturer_label("psx"), "Sony")  # a name stays a name


class PlatformCatalogTests(unittest.TestCase):
    """The platform catalog: every system under its Batocera name, with its name in each backend."""

    def test_every_standard_has_maker_and_year(self):
        from workbench_platforms import CATALOG, GROUPS, MANUFACTURERS, YEARS

        for standard in CATALOG:
            self.assertIn(standard, MANUFACTURERS, standard)
            if MANUFACTURERS[standard] not in GROUPS:
                self.assertIn(standard, YEARS, standard)

    def test_stock_and_other_names_are_recognized(self):
        from workbench_platforms import system_of

        self.assertEqual(system_of("FC"), "nes")
        self.assertEqual(system_of("SFC"), "snes")
        self.assertEqual(system_of("sfc"), "snes")  # case does not matter
        self.assertEqual(system_of("genesis"), "megadrive")
        self.assertEqual(system_of("PS"), "psx")
        self.assertEqual(system_of("WS"), "wswan")
        self.assertEqual(system_of("Super Nintendo (SFC)"), "snes")  # MinUI: the tag in brackets
        self.assertEqual(system_of("amiga"), "amiga500")
        self.assertEqual(system_of("snes"), "snes")

    def test_variants_stay_systems_of_their_own(self):
        from workbench_platforms import system_of

        self.assertEqual(system_of("snesh"), "snesh")
        self.assertEqual(system_of("megadrive-japan"), "megadrive-japan")
        self.assertIsNone(system_of("bios"))
        self.assertIsNone(system_of("my games"))

    def test_pico_follows_the_family_of_the_collection(self):
        from workbench_platforms import family_of, system_of

        stock = ["FC", "SFC", "MD", "GB", "PICO", "bios"]
        es = ["nes", "snes", "megadrive", "pico"]
        self.assertEqual((family_of(stock), family_of(es)), ("stock", "es"))
        self.assertEqual(system_of("PICO", family_of(stock)), "pico8")
        self.assertEqual(system_of("pico", family_of(es)), "pico")

    def test_names_in_the_backends(self):
        from workbench_platforms import ANBERNIC_ANDROID, ANBERNIC_LINUX, BATOCERA, target_name

        self.assertEqual(target_name("snes", ANBERNIC_LINUX), "SFC")
        self.assertEqual(target_name("ngpc", ANBERNIC_LINUX), "NGP")  # one stock folder for both
        self.assertEqual(target_name("megadrive", ANBERNIC_ANDROID), "genesis")
        self.assertEqual(target_name("snes", BATOCERA), "snes")
        self.assertIsNone(target_name("ps2", ANBERNIC_LINUX))  # the stock firmware does not know it
        self.assertEqual(target_name("snesh", BATOCERA), "snesh")  # a variant keeps its name
        self.assertIsNone(target_name("snesh", ANBERNIC_LINUX))

    def test_maker_and_year_of_stock_names(self):
        from types import SimpleNamespace

        from workbench_platforms import group_rows, manufacturer, release_year

        self.assertEqual((manufacturer("SFC"), release_year("SFC")), ("Nintendo", 1990))
        self.assertEqual(manufacturer("Super Nintendo (SFC)"), "Nintendo")
        rows = [SimpleNamespace(folder="PICO", system="pico8"), SimpleNamespace(folder="FC", system="nes")]
        self.assertEqual([label for label, _rows in group_rows(rows)], ["Fantasy consoles", "Nintendo"])


class SystemOfPlatformTests(OverviewWindowBase):
    """Stage 1 of the backends: the overview knows which system a folder holds; t assigns one by hand."""

    def setUp(self):
        super().setUp()
        (self.roms / "SFC").mkdir()
        (self.roms / "my games").mkdir()
        self.write("SFC", "Game (USA).sfc", b"g")
        self.write("nes", "Title (USA).nes", b"u")
        self.write("my games", "Odd (USA).bin", b"o")

    def rows(self):
        import workbench_db

        return {row.folder: row for row in workbench_db.overview(self.roms, self.config)}

    def test_the_overview_rows_carry_the_system(self):
        rows = self.rows()
        self.assertEqual((rows["SFC"].system, rows["SFC"].shown_system), ("snes", "snes"))
        self.assertEqual((rows["nes"].system, rows["nes"].shown_system), ("nes", None))  # same name: not shown
        self.assertIsNone(rows["my games"].system)

    def test_a_system_assigned_by_hand_stays(self):
        import workbench_db

        row, message = workbench_db.assign_system(self.roms, "my games", "SFC", self.config)
        self.assertEqual((row.system, row.system_by_hand), ("snes", True))
        self.assertEqual(message, "my games holds snes, assigned by hand.")
        self.assertEqual(self.rows()["my games"].system, "snes")
        row, message = workbench_db.assign_system(self.roms, "my games", "", self.config)  # by the name again
        self.assertIsNone(row.system)
        self.assertEqual(message, "my games: the system is recognized by the folder's name again (not known).")
        self.assertEqual(workbench_db.assign_system(self.roms, "nes", "nintendo cube", self.config),
                         (None, "nintendo cube is no known system."))

    def test_t_in_the_window_assigns_and_shows_the_system(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        self.assertEqual(panel.tree.item("SFC", "text"), "SFC  \u2192 snes")
        self.assertEqual(panel.tree.item("nes", "text"), "nes")
        panel.tree.selection_set("my games")
        with mock.patch.object(window, "ask", return_value=(True, "megadrive")) as ask:
            window._system_key()
        self.assertIn("Which system does my games hold? Now: not known.", ask.call_args.args[2])
        self.assertEqual(panel.tree.item("my games", "text"), "megadrive")  # the heading (Merkliste 72)
        self.assertEqual(panel.tree.item("*own*my games", "text"), f"{self.roms.name}: my games  \u2192 megadrive")
        self.assertEqual(window.status.get(), "my games holds megadrive, assigned by hand.")
        with mock.patch.object(window, "ask", return_value=(True, "xyz")), \
                mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window._system_key()
        self.assertEqual(info.call_args.args[1], "xyz is no known system.")


class SystemOfPlatformTerminalTests(OverviewTerminalBase):

    async def test_t_in_the_terminal_assigns_and_shows_the_system(self):
        from textual.widgets import Input

        (self.roms / "FC").mkdir()
        (self.roms / "FC" / "Other (USA).nes").write_bytes(b"o")
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertEqual(self.overview_rows(app)["FC"][0], "FC  \u2192 nes")
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("snes"))
            await pilot.press("t")
            await pilot.pause()
            field = app.screen.query_one("#question-input", Input)
            self.assertEqual(field.value, "")
            field.value = "sfc"  # any known spelling
            await pilot.press("enter")
            await self.settle(app, pilot)
            self.assertEqual(self.overview_rows(app)["snes"][0], "snes")  # snes holds snes: nothing shown
            self.assertEqual(str(app.screen.query_one("#overview-status").render()),
                             "snes holds snes, assigned by hand.")


class NormalizeTests(OverviewWindowBase):
    """Folders of one system are one platform by themselves; v brings back the ones j kept apart."""

    def setUp(self):
        super().setUp()
        for folder in ("SFC", "genesis", "md", "snesh", "pspminis", "psp", "VARCADE", "arcade"):
            (self.roms / folder).mkdir()
        self.write("snes", "Game (USA).sfc", b"g")
        self.write("SFC", "Game (USA).sfc", b"g")  # the same file: one of them is marked
        self.write("SFC", "Other (USA).sfc", b"o")
        self.write("genesis", "Sonic (USA).gen", b"s")
        self.write("md", "Sonic (USA).gen", b"s2")  # same name, other content: a tie, one stays out
        self.write("snesh", "Hack (USA).sfc", b"h")
        self.write("nes", "Title (USA).nes", b"u")
        self.write("pspminis", "Mini (USA).iso", b"m")
        self.write("psp", "Big (USA).iso", b"b")
        self.write("VARCADE", "vgame.7z", b"v")
        self.write("arcade", "agame.7z", b"a")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def rows(self):
        import workbench_db

        return {row.folder: row for row in workbench_db.overview(self.roms, self.config)}

    def plan(self):
        import workbench_db

        return workbench_db.normalize_plan(self.roms, self.config)

    def test_the_folders_of_one_system_join_by_themselves(self):
        import workbench_golden

        before = CollectionSnapshot(self.roms)
        rows = self.rows()
        self.assertEqual({folder: rows[folder].merged_into for folder in ("SFC", "md", "pspminis", "VARCADE", "snesh")},
                         {"SFC": "snes", "md": "genesis", "pspminis": "psp", "VARCADE": "arcade", "snesh": None})  # no mame here
        self.assertEqual((rows["snes"].sources, rows["snes"].games, rows["snes"].marked), (["SFC"], 2, 1))
        self.assertEqual(self.plan().steps, [])  # nothing left for v
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        assert_collection_unchanged(self, before)
        golden = self.repository.folder / "Golden Copy"
        self.assertEqual(sorted(path.name for path in (golden / "megadrive").iterdir()),
                         ["Sonic (USA).gen", "gamelist.xml"])
        self.assertEqual(sorted(path.name for path in (golden / "snes").iterdir()),
                         ["Game (USA).sfc", "Other (USA).sfc", "gamelist.xml"])
        self.assertTrue((golden / "psp" / "Mini (USA).iso").is_file())
        self.assertTrue((golden / "mame" / "vgame.7z").is_file())  # arcade is mame (Merkliste 44)

    def test_j_keeps_a_folder_apart_and_v_brings_it_back(self):
        import workbench_db

        self.rows()
        self.assertEqual(workbench_db.unplan_merge(self.roms, "SFC"), "snes")
        self.assertIsNone(self.rows()["SFC"].merged_into)  # stays apart, also on the next overview
        plan = self.plan()
        self.assertEqual([(step.folder, step.target) for step in plan.steps], [("SFC", "snes")])
        self.assertEqual([text for text, _possible in plan.choices()], ["SFC \u2192 snes"])
        self.assertEqual(workbench_db.run_normalize(plan), [("SFC", "snes")])
        self.assertEqual(self.rows()["SFC"].merged_into, "snes")

    def test_v_in_the_window_asks_and_plans(self):
        import workbench_db

        self.rows()
        workbench_db.unplan_merge(self.roms, "SFC")
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        with mock.patch.object(window, "ask", return_value=(True, [True])) as ask:
            window._normalize_key()
            self.finish(window)
        self.assertEqual(ask.call_args.kwargs["choices"][0], ("SFC \u2192 snes", True))
        self.assertEqual(window.status.get(), "1 folder(s) go into the folder of their system in the golden copy. "
                                              "The collection stays as it is.")
        self.assertEqual(window.overview_panel.tree.parent("SFC"), "snes")
        self.assertTrue((self.roms / "SFC").is_dir())

    def test_v_with_nothing_to_do_in_the_window(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        with mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window._normalize_key()
            self.finish(window)
        self.assertEqual(info.call_args.args[1], "No system has more than one folder that could go into another.")


class NormalizeTerminalTests(OverviewTerminalBase):

    async def test_folders_of_one_system_stand_below_each_other(self):
        (self.roms / "SFC").mkdir()
        (self.roms / "SFC" / "Other (USA).sfc").write_bytes(b"o")
        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            await self.settle(app, pilot)
            rows = list(self.overview_rows(app))
            self.assertEqual(rows[rows.index("snes") + 1], "SFC")
        self.assertEqual(sorted(path.name for path in self.roms.iterdir() if not path.name.startswith(".")),
                         ["SFC", "nes", "snes"])


class ExportTests(OverviewWindowBase):
    """Step 5 of the golden copy: the export lays the golden copy out anew for a target system, in Targets."""

    def setUp(self):
        super().setUp()
        for folder in ("famicom", "ps2", "dos", "bios"):
            (self.roms / folder).mkdir()
        self.write("nes", "A (USA).nes", b"a")
        self.write("nes", "gamelist.xml", b"<gameList/>")
        self.write("famicom", "A (USA).nes", b"other")  # same name, other content: gets [famicom]
        self.write("famicom", "B (Japan).nes", b"b")
        self.write("snes", "C (USA).sfc", b"c")
        self.write("ps2", "D (USA).iso", b"d")
        (self.roms / "dos" / "Game.pc").mkdir()
        self.write("dos", "Game.pc/run.bat", b"r")
        self.build()
        self.targets = self.repository.folder / "Targets"

    def build(self):
        import workbench_db
        import workbench_golden

        workbench_db.scan_all(self.roms)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        self.assertEqual(outcome.errors, [])

    def plan(self, backend="anbernic_linux"):
        import workbench_export

        return workbench_export.export_plan(self.roms, backend, self.config)

    def exported(self):
        return sorted(path.relative_to(self.targets).as_posix() for path in self.targets.rglob("*") if path.is_file())

    def test_a_game_the_frontend_does_not_start_is_left_out_and_named(self):
        """Merkliste 47: ES-DE for Android starts OpenBOR games as .openbor only; a .pak is skipped there."""
        import workbench_export

        (self.roms / "openbor").mkdir()
        self.write("openbor", "Castlevania.pak", b"pak")
        self.write("openbor", "Streets.openbor", b"bor")
        self.build()
        plan = self.plan("anbernic_android")
        self.assertEqual(plan.unsupported, [("openbor", "Castlevania.pak")])
        openbor = next(platform for platform in plan.platforms if platform.folder == "openbor")
        self.assertEqual([relative for relative, _destination in openbor.copies], ["Streets.openbor"])
        self.assertIn("1 game(s) have a file extension Anbernic Android", plan.message())
        self.assertIn("openbor/Castlevania.pak", plan.message())
        gamelist = next(text for path, text in plan.gamelists if path.parent.name == "openbor")
        self.assertNotIn("Castlevania", gamelist)
        self.assertEqual(self.plan("batocera").unsupported, [])  # only ES-DE's list is known

    def test_a_snap_goes_along_and_the_gamelist_never_names_a_missing_file(self):
        """Merkliste 42: <snap> was written as it stood, but its video never went along."""
        import workbench_export

        golden = self.repository.folder / "Golden Copy" / "nes"
        (golden / "Media").mkdir(exist_ok=True)
        (golden / "Media" / "A (USA).mp4").write_bytes(b"video")
        (golden / "gamelist.xml").write_text(
            "<gameList><game><path>./A (USA).nes</path><name>A</name><snap>./Media/A (USA).mp4</snap>"
            "<title>./Media/Gone.png</title></game></gameList>", encoding="utf-8")
        outcome = workbench_export.run_export(self.plan("batocera"))
        self.assertEqual(outcome.errors, [])
        folder = self.targets / "Batocera" / "roms" / "nes"
        self.assertEqual((folder / "Media" / "A (USA).mp4").read_bytes(), b"video")
        text = (folder / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<snap>./Media/A (USA).mp4</snap>", text)
        self.assertNotIn("Gone.png", text)  # a medium the golden copy does not have is left out

    def test_dat_folders_and_gamelists_in_subfolders_stay_out(self):
        """Merkliste 46, 48: ES-DE warns about a gamelist.xml among the ROMs; a ROM manager's DATs are no game."""
        golden = self.repository.folder / "Golden Copy"
        (golden / "nes" / "clrmamepro").mkdir()
        (golden / "nes" / "clrmamepro" / "nes.dat").write_bytes(b"dat")
        (golden / "dos" / "Game.pc" / "gamelist.xml").write_bytes(b"<gameList/>")
        plan = self.plan("anbernic_android")
        copied = {relative for platform in plan.platforms for relative, _destination in platform.copies}
        self.assertIn("Game.pc/run.bat", copied)
        self.assertNotIn("Game.pc/gamelist.xml", copied)
        self.assertNotIn("clrmamepro/nes.dat", copied)

    def test_an_empty_folder_of_a_collection_does_not_hide_the_system(self):
        """fbneo, naomi and atomiswave were left out of every export: an empty +R36Ultra|naomi came first and its
        key was read as a folder name, so the golden folder had no system."""
        from types import SimpleNamespace
        from unittest import mock

        import workbench_db
        import workbench_export

        def row(folder, system, games):
            return SimpleNamespace(folder=folder, system=system, has_games=games, merged_into=None, parent=None,
                                   state="current", golden=None, golden_name=None)

        rows = [row("+R36Ultra|naomi", None, False), row("+35XXPro|NAOMI", "naomi", True)]
        with mock.patch.object(workbench_db, "overview", return_value=rows), \
                mock.patch.object(workbench_db, "golden_target", return_value="naomi"):
            platforms, _outdated = workbench_export.golden_platforms(self.roms, self.config)
        self.assertEqual(platforms, [("naomi", "naomi")])

    def test_a_subfolder_the_target_does_not_know_stays_out(self):
        """Merkliste 87: nes/HACKS has no entry in the gamelist.xml and no place on the target: it stays out
        and the plan names it."""
        import workbench_export

        golden = self.repository.folder / "Golden Copy" / "nes"
        (golden / "HACKS").mkdir()
        (golden / "HACKS" / "Hack One.nes").write_bytes(b"h1")
        (golden / "HACKS" / "Hack Two.nes").write_bytes(b"h2")
        plan = self.plan("batocera")
        self.assertEqual(plan.foreign_subfolders, {"nes/HACKS": 2})
        self.assertIn("nes/HACKS", plan.message())
        workbench_export.run_export(plan)
        folder = self.targets / "Batocera" / "roms" / "nes"
        self.assertTrue((folder / "A (USA).nes").is_file())
        self.assertFalse((folder / "HACKS").exists())

    def test_emulator_files_stay_out_and_the_device_s_own_stay(self):
        """Merkliste 82: a save game, NVRAM or a core's settings never go into an export; Merkliste 48: the
        device's own one is never overwritten, nor removed by a profile's export."""
        import workbench_export

        golden = self.repository.folder / "Golden Copy" / "nes"
        (golden / "A (USA).srm").write_bytes(b"old save")
        (golden / "A (USA).state2").write_bytes(b"state")
        (golden / "mame2010" / "nvram").mkdir(parents=True)
        (golden / "mame2010" / "nvram" / "a.nv").write_bytes(b"nv")
        workbench_export.run_export(self.plan("batocera"))
        folder = self.targets / "Batocera" / "roms" / "nes"
        self.assertTrue((folder / "A (USA).nes").is_file())
        self.assertFalse((folder / "A (USA).srm").exists())
        self.assertFalse((folder / "A (USA).state2").exists())
        self.assertFalse((folder / "mame2010").exists())
        (folder / "A (USA).srm").write_bytes(b"played on the device")
        workbench_export.run_export(self.plan("batocera"))
        self.assertEqual((folder / "A (USA).srm").read_bytes(), b"played on the device")
        self.assertTrue(workbench_export._emulator_path(folder.parent, folder / "A (USA).srm"))
        self.assertTrue(workbench_export._emulator_path(folder.parent, folder / "mame2010" / "nvram" / "a.nv"))
        self.assertFalse(workbench_export._emulator_path(folder.parent, folder / "A (USA).nes"))

    def test_finalburn_s_fs_files_are_no_games(self):
        """Merkliste 47: 2020bb.fs beside 2020bb.zip is a file of FinalBurn."""
        from workbench_gamelist import is_side_file

        self.assertTrue(is_side_file("2020bb.fs"))
        self.assertFalse(is_side_file("2020bb.zip"))

    def test_the_dry_run_names_everything_and_copies_nothing(self):
        plan = self.plan()
        self.assertEqual(plan.target, self.targets / "Anbernic Linux" / "Roms")
        self.assertEqual(plan.root, self.repository.folder / "Golden Copy")
        self.assertEqual([(platform.folder, platform.target) for platform in plan.platforms],
                         [("dos", "DOS"), ("nes", "FC"), ("snes", "SFC")])
        self.assertEqual(plan.files, 4)  # famicom joins nes by itself: its A (USA).nes ties and stays out
        self.assertEqual(plan.outdated, [])
        message = plan.message()
        self.assertIn("ps2: Anbernic Linux does not know ps2", message)
        self.assertIn("Space needed: ", message)
        self.assertFalse(self.targets.exists())

    def test_the_games_go_into_the_targets_folder_as_real_copies(self):
        import workbench_export

        before = CollectionSnapshot(self.roms)
        golden = CollectionSnapshot(self.repository.folder / "Golden Copy")
        outcome = workbench_export.run_export(self.plan())
        self.assertEqual(outcome.errors, [])
        self.assertEqual(self.exported(), [
            "Anbernic Linux/Roms/DOS/Game.pc/run.bat", "Anbernic Linux/Roms/FC/A (USA).nes",
            "Anbernic Linux/Roms/FC/B (Japan).nes", "Anbernic Linux/Roms/SFC/C (USA).sfc"])
        exported = self.targets / "Anbernic Linux" / "Roms" / "FC" / "A (USA).nes"
        self.assertEqual(exported.read_bytes(), b"a")
        golden_file = self.repository.folder / "Golden Copy" / "nes" / "A (USA).nes"
        self.assertFalse(os.path.samefile(exported, golden_file))  # no hard link
        assert_collection_unchanged(self, before)
        assert_collection_unchanged(self, golden)
        self.assertEqual(self.plan().files, 0)  # a second export copies nothing

    def test_a_second_export_copies_only_what_changed(self):
        import workbench_export

        workbench_export.run_export(self.plan())
        self.write("snes", "C (USA).sfc", b"changed")
        import workbench_db

        workbench_db.scan_all(self.roms)
        plan = self.plan()
        self.assertEqual(plan.outdated, ["snes"])  # scanned anew: the golden copy is behind
        self.build()
        plan = self.plan()
        self.assertEqual([(platform.folder, platform.copies) for platform in plan.platforms if platform.copies],
                         [("snes", [("C (USA).sfc", "C (USA).sfc")])])
        workbench_export.run_export(plan)
        self.assertEqual((self.targets / "Anbernic Linux/Roms/SFC/C (USA).sfc").read_bytes(), b"changed")

    def test_batocera_and_android_names(self):
        self.assertEqual([(platform.folder, platform.target) for platform in self.plan("batocera").platforms],
                         [("dos", "dos"), ("nes", "nes"), ("ps2", "ps2"), ("snes", "snes")])
        self.assertEqual(self.plan("batocera").target, self.targets / "Batocera" / "roms")
        self.assertEqual(self.plan("anbernic_android").target, self.targets / "Anbernic Android" / "ROMs")

    def test_without_a_golden_copy_there_is_nothing_to_export(self):
        import shutil

        shutil.rmtree(self.repository.folder / "Golden Copy")
        self.assertIn("There is no golden copy in", self.plan().problem)

    def test_too_little_space_stops_it(self):
        import workbench_export

        with mock.patch("workbench_golden._free_space", return_value=1):
            plan = self.plan()
        self.assertIn("not enough", plan.problem.casefold())
        self.assertEqual(workbench_export.run_export(plan).copied, 0)
        self.assertFalse(self.targets.exists())

    def test_b_in_the_window_chooses_the_system_then_exports(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        with mock.patch.object(window, "ask", side_effect=AssertionError("asked")):
            window._export_key()  # nothing in the collection: the golden copy's page exports (167)
        window.open_golden()
        with mock.patch.object(window, "ask", side_effect=["anbernic_linux", True]) as ask, \
                mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window._export_key()
            self.finish(window)
            self.finish(window)
        self.assertIsNone(window.folder_panel)  # no folder to choose any more
        self.assertIn("Export for Anbernic Linux", ask.call_args.args[2])
        self.assertTrue(info.call_args.args[1].startswith("4 file(s) exported"))
        self.assertIn("Anbernic Linux/Roms/SFC/C (USA).sfc", self.exported())

    def test_an_outdated_golden_copy_is_offered_to_be_updated_first(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        self.write("snes", "E (USA).sfc", b"e")
        import workbench_db

        workbench_db.scan_all(self.roms)
        window.open_golden()
        with mock.patch.object(window, "ask", side_effect=["batocera", "update", True]) as ask, \
                mock.patch("rom_cleanup_workbench_window.messagebox.showinfo"):
            window._export_key()
            for _ in range(4):
                self.finish(window)
        self.assertIn("The golden copy of 1 platform(s) is missing or out of date (snes)", ask.call_args_list[1].args[2])
        self.assertTrue((self.repository.folder / "Golden Copy" / "snes" / "E (USA).sfc").is_file())
        self.assertIn("Batocera/roms/snes/E (USA).sfc", self.exported())


class ExportInformationTests(OverviewWindowBase):
    """Game information and media go along in the form of the target, from the golden copy's gamelist.xml."""

    def setUp(self):
        super().setUp()
        self.write("snes", "C (USA).sfc", b"c")
        self.write("snes", "D (USA).sfc", b"d")
        for path, data in (("images/C (USA)-image.png", b"png"), ("images/C (USA)-boxart.jpg", b"jpg"),
                           ("videos/C (USA).mp4", b"mp4")):
            (self.roms / "snes" / path).parent.mkdir(parents=True, exist_ok=True)
            self.write("snes", path, data)
        (self.roms / "snes" / "gamelist.xml").write_text(
            '<?xml version="1.0"?><gameList><game><path>./C (USA).sfc</path><name>Cee</name><desc>Text</desc>'
            "<image>./images/C (USA)-image.png</image><thumbnail>./images/C (USA)-boxart.jpg</thumbnail>"
            "<video>./videos/C (USA).mp4</video></game></gameList>", encoding="utf-8")
        import workbench_db
        import workbench_golden

        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        self.targets = self.repository.folder / "Targets"

    def export(self, backend):
        import workbench_export

        plan = workbench_export.export_plan(self.roms, backend, self.config)
        outcome = workbench_export.run_export(plan)
        self.assertEqual(outcome.errors, [])
        again = workbench_export.export_plan(self.roms, backend, self.config)
        self.assertEqual(again.files, 0)  # everything is there: a second export writes nothing
        return plan

    def exported(self):
        return sorted(path.relative_to(self.targets).as_posix() for path in self.targets.rglob("*") if path.is_file())

    def test_knulli_and_batocera_get_gamelist_and_media_in_the_platform_folder(self):
        plan = self.export("batocera")
        self.assertIn("3 medium/media to copy, 0 there already; 1 gamelist.xml file(s) to write.", plan.message())
        self.assertEqual(self.exported(), [
            "Batocera/roms/snes/C (USA).sfc", "Batocera/roms/snes/D (USA).sfc",
            "Batocera/roms/snes/Media/C (USA)-boxart.jpg", "Batocera/roms/snes/Media/C (USA)-image.png",
            "Batocera/roms/snes/Media/C (USA).mp4", "Batocera/roms/snes/gamelist.xml"])  # as in the golden copy
        text = (self.targets / "Batocera/roms/snes/gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<image>./Media/C (USA)-image.png</image>", text)
        self.assertIn("<desc>Text</desc>", text)

    def test_anbernic_linux_gets_one_png_per_game(self):
        self.export("anbernic_linux")
        self.assertEqual(self.exported(), ["Anbernic Linux/Roms/SFC/C (USA).sfc", "Anbernic Linux/Roms/SFC/D (USA).sfc",
                                           "Anbernic Linux/Roms/SFC/Imgs/C (USA).png"])
        self.assertEqual((self.targets / "Anbernic Linux/Roms/SFC/Imgs/C (USA).png").read_bytes(), b"png")

    def test_muos_gets_its_folders_and_the_catalogue(self):
        """Merkliste 80: the games in ROMS/<folder muOS knows>, box art and the description in
        MUOS/info/catalogue/<system's catalogue>, named like the ROM without its extension."""
        plan = self.export("muos")
        self.assertIn("1 description(s) to write as text", plan.message())
        catalogue = "muOS/MUOS/info/catalogue/Nintendo SNES - SFC"
        self.assertEqual(self.exported(), [f"{catalogue}/box/C (USA).png", f"{catalogue}/text/C (USA).txt",
                                           "muOS/ROMS/snes/C (USA).sfc", "muOS/ROMS/snes/D (USA).sfc"])
        self.assertEqual((self.targets / catalogue / "text" / "C (USA).txt").read_text(encoding="utf-8"), "Text")

    def test_retropie_and_onion_take_the_form_of_their_base(self):
        """Merkliste 83: RetroPie as Knulli and Batocera, Onion as Anbernic Linux, each with its own names."""
        self.export("retropie")
        self.assertEqual(self.exported(), [
            "RetroPie/roms/snes/C (USA).sfc", "RetroPie/roms/snes/D (USA).sfc",
            "RetroPie/roms/snes/Media/C (USA)-boxart.jpg", "RetroPie/roms/snes/Media/C (USA)-image.png",
            "RetroPie/roms/snes/Media/C (USA).mp4", "RetroPie/roms/snes/gamelist.xml"])
        self.export("onion")
        self.assertEqual([path for path in self.exported() if path.startswith("Onion/")],
                         ["Onion/Roms/SFC/C (USA).sfc", "Onion/Roms/SFC/D (USA).sfc", "Onion/Roms/SFC/Imgs/C (USA).png"])

    def test_the_variants_know_their_folder_names(self):
        from workbench_export import exported_media
        from workbench_platforms import BACKENDS, ONION, RETROPIE, base_backend, target_name

        self.assertEqual([target_name(system, RETROPIE) for system in ("amiga500", "dos", "wswanc", "cps2", "snes")],
                         ["amiga", "pc", "wonderswancolor", "arcade", "snes"])
        self.assertIsNone(target_name("naomi", RETROPIE))  # RetroPie has no folder for it
        self.assertEqual([target_name(system, ONION) for system in ("nes", "psx", "atari7800", "ngpc")],
                         ["FC", "PS", "SEVENTYEIGHTHUNDRED", "NGP"])
        self.assertIsNone(target_name("ports", ONION))
        self.assertEqual((base_backend(RETROPIE), base_backend(ONION)), ("batocera", "anbernic_linux"))
        self.assertLess(BACKENDS.index("batocera"), BACKENDS.index(RETROPIE))  # a variant under its base
        media = {"boxart": ["b.png"], "video": ["v.mp4"]}
        self.assertEqual(exported_media(ONION, media), ["b.png"])
        self.assertEqual(exported_media(RETROPIE, media), ["b.png", "v.mp4"])

    def test_muos_knows_the_folders_and_catalogues_of_its_core_list(self):
        from workbench_export import muos_media
        from workbench_platforms import MUOS, muos_catalogue, target_name

        self.assertEqual((target_name("wswanc", MUOS), muos_catalogue("wswanc")), ("wsc", "Bandai WonderSwan Color"))
        self.assertEqual((target_name("fbneo", MUOS), muos_catalogue("fbneo")), ("fbneo", "Arcade"))
        self.assertIsNone(target_name("ps2", MUOS))
        media = {"boxart": ["b.jpg"], "screenshot": ["s.png"], "manual": ["m.pdf"], "video": ["v.mp4"]}
        self.assertEqual(muos_media(media), [("box", "b.jpg"), ("preview", "s.png"), ("manual", "m.pdf")])

    def test_a_picture_that_is_no_png_is_counted(self):
        import workbench_db
        import workbench_export
        import workbench_golden

        (self.roms / "snes" / "images" / "C (USA)-image.png").unlink()  # only the JPG is left
        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        with mock.patch.object(workbench_export, "can_convert", return_value=False):
            plan = workbench_export.export_plan(self.roms, "anbernic_linux", self.config)
        self.assertIn("1 picture(s) are no PNG and are left out", plan.message())

    def test_android_gets_the_media_of_es_de(self):
        self.export("anbernic_android")
        self.assertEqual(self.exported(), ["Anbernic Android/ES-DE/downloaded_media/snes/covers/C (USA).jpg",
                                           "Anbernic Android/ES-DE/downloaded_media/snes/screenshots/C (USA).png",
                                           "Anbernic Android/ES-DE/downloaded_media/snes/videos/C (USA).mp4",
                                           "Anbernic Android/ES-DE/gamelists/snes/gamelist.xml",
                                           "Anbernic Android/ROMs/snes/C (USA).sfc", "Anbernic Android/ROMs/snes/D (USA).sfc"])
        text = (self.targets / "Anbernic Android/ES-DE/gamelists/snes/gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<path>./C (USA).sfc</path>", text)
        self.assertNotIn("<image>", text)  # ES-DE finds the media by the ROM's name


class ExportTerminalTests(OverviewTerminalBase):

    async def test_b_in_the_terminal_chooses_the_system_then_exports(self):
        import workbench_db
        import workbench_golden

        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        target = self.repository.folder / "Targets" / "Anbernic Linux"
        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("b")  # nothing in the collection: the golden copy's page exports (167)
            await pilot.pause()
            self.assertTrue(app.overview_open())
            await pilot.press("g")
            await self.settle(app, pilot)
            await pilot.press("b")
            await pilot.pause()
            await pilot.pause()
            from textual.widgets import Button

            # Anbernic Linux, wherever the variants below their bases put it
            next(button for button in app.screen.query(Button) if str(button.label) == "Anbernic Linux").press()
            await self.settle(app, pilot)
            self.assertIn("Export for Anbernic Linux", str(app.screen.query_one("#question-text").render()))
            app.screen.query_one("#answer-0").press()
            await self.settle(app, pilot)
            await self.settle(app, pilot)
            self.assertIn("file(s) exported", str(app.screen.query_one("#question-text").render()))
        self.assertTrue((target / "Roms" / "SFC" / "Game (USA).sfc").is_file())
        self.assertTrue((target / "Roms" / "FC" / "Title (USA).nes").is_file())

    async def test_a_full_card_with_other_games_still_asks_in_the_terminal(self):
        """Merkliste 128."""
        import workbench_db
        import workbench_golden
        import workbench_profiles
        from textual.widgets import Button

        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        card = self.roms.parent / "card"
        (card / "nes").mkdir(parents=True)
        (card / "nes" / "Other (USA).nes").write_bytes(b"o" * 50_000)
        profile = workbench_profiles.Profile("Card", "batocera", games_dir=str(card))
        app = self.app(self.roms)
        async with app.run_test(size=(140, 50)) as pilot:
            await self.settle(app, pilot)
            with mock.patch("workbench_golden._free_space", return_value=0):
                app.export_to("batocera", asked=True, profile=profile)
                await self.settle(app, pilot)
            self.assertIn("not enough space to copy beside them",
                          " ".join(str(app.screen.query_one("#question-text").render()).split()))
            self.assertEqual([str(button.label) for button in app.screen.query(Button)],
                             ["Empty the folders...", "Cancel"])
        self.assertTrue((card / "nes" / "Other (USA).nes").is_file())

    async def test_the_terminal_lets_choose_the_folders_of_other_platforms(self):
        """Merkliste 129."""
        import workbench_db
        import workbench_golden
        import workbench_profiles

        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        card = self.roms.parent / "card"
        for folder, size in (("gba", 900), ("saturn", 900_000)):
            (card / folder).mkdir(parents=True)
            (card / folder / "Other (USA).x").write_bytes(b"o" * size)
        profile = workbench_profiles.Profile("Card", "batocera", games_dir=str(card))

        def text():
            return " ".join(str(app.screen.query_one("#question-text").render()).split())

        app = self.app(self.roms)
        async with app.run_test(size=(140, 50)) as pilot:
            await self.settle(app, pilot)
            with mock.patch("workbench_golden._free_space", side_effect=[0, 10 ** 9]):
                app.export_to("batocera", asked=True, profile=profile)
                await self.settle(app, pilot)
                self.assertIn("folders of other platforms", text())
                app.screen.query_one("#answer-0").press()
                await self.settle(app, pilot)
                self.assertEqual(app.screen.ticked(), [False, False])  # saturn, gba
                app.screen.query_one("#choice-0").value = True
                app.screen.query_one("#answer-0").press()
                await self.settle(app, pilot)
                self.assertIn("saturn", text())
                self.assertNotIn("gba", text())
                app.screen.query_one("#answer-0").press()
                await self.settle(app, pilot)
                await self.settle(app, pilot)
        self.assertFalse((card / "saturn" / "Other (USA).x").exists())
        self.assertTrue((card / "gba" / "Other (USA).x").is_file())
        self.assertTrue((card / "nes" / "Title (USA).nes").is_file())


SUMMARY_GAMELIST = """<?xml version="1.0"?>
<gameList>
  <game><path>./Alpha (USA).nes</path><name>Alpha</name><rating>0.9</rating><players>1-2</players>
    <releasedate>19910315T000000</releasedate></game>
  <game><path>./Mid (USA).nes</path><name>Mid</name><players>4</players></game>
</gameList>
"""


class GameSummaryTests(unittest.TestCase):
    """Rating (stars), players and release year: columns of their own in a game's heading row."""

    def test_summary_and_note(self):
        import workbench_view

        def entry(name):
            item = mock.Mock()
            item.path = Path(name)
            return item

        usa, japan = entry("A (USA).nes"), entry("A (Japan).nes")
        result = mock.Mock(keep=[usa], marked=[japan], title="A", problems=[])
        info = {"A (USA).nes": {"kind": "game", "rating": 0.9, "players": "1-2", "release_date": "1991-03-15"}}
        self.assertEqual(workbench_view.game_facts(result, info),
                         {"rating": "★★★★½", "players": "1-2", "year": "1991"})
        self.assertEqual(workbench_view.game_facts(result, info, ascii=True)["rating"], "****+")
        self.assertEqual(workbench_view.fact_columns(info), ["rating", "players", "year"])
        info["A (USA).nes"].update(rating=0, players=None)  # 0 is no rating
        self.assertEqual(workbench_view.game_facts(result, info), {"rating": "", "players": "", "year": "1991"})
        self.assertEqual(workbench_view.fact_columns(info), ["year"])
        result.problems = ["Tie"]
        self.assertEqual(workbench_view.heading_note(result, info), "Tie")  # the facts have columns of their own
        # without information for the kept file: that of a marked one
        self.assertEqual(workbench_view.game_facts(result, {"A (Japan).nes": {"kind": "game", "players": "2"}}),
                         {"rating": "", "players": "2", "year": ""})
        self.assertEqual(workbench_view.game_facts(result, {"A (USA).nes": {"kind": "no_game", "players": "2"}}),
                         {"rating": "", "players": "", "year": ""})

    def test_stars_side_by_side_in_half_steps(self):
        import workbench_view

        self.assertEqual([workbench_view.stars(value) for value in (None, 0, 0.04, 0.1, 0.4, 0.45, 1, 1.2)],
                         ["", "", "½", "½", "★★", "★★½", "★" * 5, "★" * 5])


class FactSortTests(unittest.TestCase):
    """A click on Rating, Players or Year: best, most players, oldest first; unknown values last."""

    def test_sort_keys(self):
        import workbench_view

        def game(name, **info):
            entry = mock.Mock()
            entry.path = Path(name + ".nes")
            return mock.Mock(keep=[entry], marked=[], title=name), {name + ".nes": {"kind": "game", **info}}

        games = [game("A", rating=0.4, players="1-2", release_date="1991-03-15"),
                 game("B", rating=0.9, players="4", release_date="1985"),
                 game("C"), game("D", players="2", release_date="2001")]
        info = {rom: values for _result, data in games for rom, values in data.items()}
        results = [result for result, _data in games]

        def order(column):
            return [result.title for result in sorted(results, key=lambda result: workbench_view.fact_sort_key(
                column, result, info))]

        self.assertEqual(order("rating"), ["B", "A", "C", "D"])
        self.assertEqual(order("players"), ["B", "A", "D", "C"])  # 1-2 counts as 2; equal ones keep their order
        self.assertEqual(order("year"), ["B", "A", "D", "C"])


class CompactListTests(OverviewWindowBase):
    """z and the switch Only game names: the list shows only the games' heading rows."""

    def setUp(self):
        super().setUp()
        for name in ("Alpha (USA).nes", "Alpha (Japan).nes", "Mid (USA).nes"):
            self.write("nes", name, name.encode())
        (self.roms / "nes" / "gamelist.xml").write_text(SUMMARY_GAMELIST, encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def opened(self):
        window = self.make_window(self.roms / "nes", settings=self.roms.parent / "list.json")
        window.open_folder(self.roms / "nes")
        self.wait(window)
        window._choose_scope(2)  # all games
        return window

    def test_only_game_names_and_the_note(self):
        window = self.opened()
        alpha = next(row for row, result in window._games.items() if result.title == "Alpha")
        self.assertEqual(window.tree.set(alpha, "hint"), "")
        self.assertEqual([window.tree.set(alpha, column).strip() for column in ("rating", "players", "year")],
                         ["★★★★½", "1-2", "1991"])
        self.assertEqual(window.tree["displaycolumns"], ("size", "rating", "players", "year", "hint"))
        self.assertEqual(str(window.tree.column("players", "anchor")), "e")
        window.toggle_sort("players")  # most players first: Mid (4) before Alpha (1-2)
        titles = [window.tree.item(row, "text") for row in window.tree.get_children() if row in window._games]
        self.assertEqual(titles[:2], ["Mid", "Alpha"])
        self.assertIn("\u25bc", window.tree.heading("players", "text"))
        window.toggle_sort("players")  # a second click: by name again
        titles = [window.tree.item(row, "text") for row in window.tree.get_children() if row in window._games]
        self.assertEqual(titles[:2], ["Alpha", "Mid"])
        self.assertTrue(window.tree.item(alpha, "open"))
        self.assertTrue(any(row.endswith("s") for row in window.tree.get_children()))  # the dividing lines
        window.toggle_compact()
        rows = window.tree.get_children()
        self.assertFalse(any(window._is_separator(row) for row in rows))
        self.assertTrue(all(not window.tree.item(row, "open") for row in rows))
        self.assertEqual(window.tree.selection(), (rows[0],))  # the game, not a hidden file
        window.tree.focus(alpha)
        result, entry = window._highlighted()
        self.assertEqual((result.title, entry.path.name), ("Alpha", "Alpha (USA).nes"))
        window._move_game(1)
        self.assertIn(window.tree.focus(), window._games)
        self.assertTrue(self.opened().compact.get())  # remembered
        window.toggle_compact()
        self.assertTrue(all(window.tree.item(row, "open") for row in window.tree.get_children()
                            if not window._is_separator(row)))
        self.assertTrue(all(row in window._files for row in window.tree.selection()))


class CompactTerminalTests(OverviewTerminalBase):
    """z in the terminal version: only the games' heading rows, the note with the information."""

    def setUp(self):
        super().setUp()
        for name in ("Alpha (USA).nes", "Alpha (Japan).nes", "Mid (USA).nes"):
            (self.roms / "nes" / name).write_bytes(name.encode())
        (self.roms / "nes" / "gamelist.xml").write_text(SUMMARY_GAMELIST, encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)

    async def test_only_game_names(self):
        app = self.app(self.roms / "nes")
        async with app.run_test(size=(180, 50)) as pilot:
            await self.settle(app, pilot)
            app.set_scope("all")
            await pilot.pause()
            table = app.query_one("#games")
            alpha = next(key for key, result in app._games.items() if result.title == "Alpha")
            row = table.get_row(alpha)
            self.assertEqual([cell.text.strip() for cell in row[3:6]], ["★★★★½", "1-2", "1991"])
            self.assertTrue(row[4].right)  # right-aligned, the dashes before
            await pilot.press("z")
            await pilot.pause()
            keys = app._keys()
            self.assertEqual(sorted(keys), sorted(app._games))  # only the heading rows
            self.assertTrue(app.query_one("#compact").value)
            self.assertIn(app.cursor_key(), app._games)
            app._place_cursor(alpha, {alpha})
            self.assertEqual(app._highlighted()[1].path.name, "Alpha (USA).nes")
            await pilot.press("z")
            await pilot.pause()
            self.assertFalse(app.compact)
            self.assertIn(app.cursor_key(), app.files)
            self.assertEqual(app.files[app.cursor_key()][0].title, "Alpha")  # the same game


class TutorialCollectionTests(unittest.TestCase):
    """The practice collection of the tutorial: the tutorial's text and pictures rely on these numbers."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.target = self.home / "RCW-Tutorial"
        self.settings = self.home / "settings.json"
        self.roms = self.target / "my_roms"

    def make(self, *args):
        import make_tutorial_collection

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return make_tutorial_collection.main([str(self.target), "--language", "de", *args])

    def config(self, **changes):
        values = json.loads((self.target / "tutorial_config.json").read_text(encoding="utf-8"))
        values.update(changes)
        (self.target / "tutorial_config.json").write_text(json.dumps(values), encoding="utf-8")
        return rf.Config.load(self.target / "tutorial_config.json")

    def marked(self, platform, config):
        import workbench_db

        results = workbench_db.open_platform(self.roms, self.roms / platform, config)
        return {result.title: sorted(entry.path.name for entry in result.marked) for result in results}, results

    def repository(self, folder=None, roms=None, name="Practice"):
        import workbench_db

        return workbench_db.create_repository(folder or self.target / "Game-Repository", roms or self.roms, name)[0]

    def own_repository(self):
        """A collection of one's own beside the practice, with its game repository."""
        roms = self.home / "own" / "roms"
        (roms / "nes").mkdir(parents=True)
        (roms / "nes" / "Mine (USA).nes").write_bytes(b"mine")
        return self.repository(self.home / "own" / "Repo", roms, "Mine").folder

    def test_the_program_makes_it_itself_and_goes_on_with_it_later(self):
        """Merkliste 135: the packages have no Python and no source code for the script."""
        import make_tutorial_collection as tutorial

        self.assertEqual(tutorial.open_practice(self.target, "de"), self.target)
        self.assertIsNone(tutorial.practice_repository(self.target))  # making it is the first lesson
        config = self.target / "tutorial_config.json"
        self.assertEqual(json.loads(config.read_text(encoding="utf-8"))["language"], "de")
        (self.target / "mine.txt").write_text("kept", encoding="utf-8")
        self.assertEqual(tutorial.open_practice(self.target, "fr"), self.target)
        self.assertTrue((self.target / "mine.txt").is_file())
        self.assertEqual(json.loads(config.read_text(encoding="utf-8"))["language"], "de")
        repository = self.repository()
        self.assertEqual(tutorial.practice_repository(self.target), repository.folder)
        with tempfile.TemporaryDirectory() as other:
            (Path(other) / "mine.txt").write_text("mine", encoding="utf-8")
            with self.assertRaises(ValueError):
                tutorial.open_practice(Path(other), "de")
            self.assertEqual([path.name for path in Path(other).iterdir()], ["mine.txt"])
        self.assertIn(tutorial.system_language(), tutorial.LANGUAGES)

    def test_the_home_folder_is_proposed_and_an_older_practice_stays(self):
        """Merkliste 159: no longer C:\; what lies there under the same name is left alone."""
        import make_tutorial_collection as tutorial
        import workbench_state

        with mock.patch.object(Path, "home", return_value=self.home):
            self.assertIsNone(tutorial.find_practice(self.settings))
            self.assertEqual(tutorial.place_below(self.home), self.target)
            (self.target / "Game-Repository").mkdir(parents=True)  # as 0.43 made it
            (self.target / tutorial.MARKER).write_text("old", encoding="utf-8")
            self.assertIsNone(tutorial.find_practice(self.settings))
            place = tutorial.place_below(self.home)
            self.assertEqual(place, self.home / "RCW-Tutorial 2")
            tutorial.open_practice(place, "en")
            self.assertEqual(tutorial.place_below(self.home), place)  # go on with it
            self.assertEqual(tutorial.place_below(place), place)
            workbench_state.save_practice(self.settings, place)
            self.assertEqual(tutorial.find_practice(self.settings), place)
        empty = self.home / "x" / "RCW-Tutorial"
        empty.mkdir(parents=True)
        self.assertEqual(tutorial.place_below(empty), empty)

    def test_the_settings_follow_the_repository(self):
        """Merkliste 157: the practice has its own settings, and the normal start opens one's own repository."""
        import make_tutorial_collection as tutorial
        import workbench_state as state

        tutorial.open_practice(self.target, "de")
        practice, own = self.repository().folder, self.own_repository()
        elsewhere = self.repository(self.home / "far" / "Repo", self.target / "old_roms", "Far").folder
        mine = self.home / "redundanz_config.json"
        file = rf.ConfigFile(mine, mine)
        self.assertIsNone(file.existing())  # none yet: the defaults
        for folder in (practice, self.roms, self.roms / "nes", elsewhere, self.target):
            file.follow(folder)
            self.assertEqual(file.existing(), self.target / "tutorial_config.json")
            file.follow(own)
            self.assertEqual(file.path, mine)
        given = rf.ConfigFile(mine)  # --config: that file, whatever opens
        given.follow(practice)
        self.assertEqual(given.existing(), mine)

        state.save_last_collection(self.settings, practice)
        self.assertIsNone(state.load_last_collection(self.settings))
        state.save_last_collection(self.settings, own)
        state.save_last_collection(self.settings, practice)
        self.assertEqual(state.load_last_collection(self.settings), own)
        self.assertEqual([entry.folder for entry in state.known_repositories(self.settings)], [practice, own])
        state._save_settings(self.settings, last_collection=str(practice))  # as 0.43 left it
        self.assertEqual(state.load_last_collection(self.settings), own)

    def run_main(self, *args, name="run_window"):
        """main with the practice option; what the window would have got."""
        import rom_cleanup_workbench_window
        import workbench_state

        with mock.patch.object(workbench_state, "SETTINGS_PATH", self.settings), \
                mock.patch.object(Path, "home", return_value=self.home), \
                mock.patch.object(rf, "_use_terminal_version", return_value=False), \
                mock.patch.object(rf, "DEFAULT_CONFIG_PATH", self.home / "redundanz_config.json"), \
                mock.patch.object(rom_cleanup_workbench_window, "run_window", return_value=0) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rf.main([*args]), 0)
        return run.call_args.args if run.called else None

    def test_the_option_asks_first_and_later_opens_the_repository_with_its_settings(self):
        import make_tutorial_collection as tutorial

        self.addCleanup(translations.set_language, "en")
        _analyze, directory, _scope, config, _load, practice = self.run_main("--tutorial")
        self.assertEqual((directory, practice), (None, Path()))
        self.assertFalse(self.target.exists())  # not before the answer
        tutorial.open_practice(self.target, "de")
        _analyze, directory, _scope, config, load, practice = self.run_main("--tutorial")
        self.assertEqual((directory, practice), (None, self.target))
        self.assertEqual(config.path, self.target / "tutorial_config.json")
        repository = self.repository().folder
        _analyze, directory, _scope, config, load, _practice = self.run_main("--tutorial")
        self.assertEqual(directory, repository)
        self.assertNotIn("Germany", load().region_priority)  # the tutorial's priorities
        config.follow(self.own_repository())
        self.assertEqual(load().region_priority, rf.Config.load(None).region_priority)

    def test_without_a_window_the_option_asks_nothing(self):
        opened = []
        with mock.patch.object(rf, "_scan_all_in_terminal", lambda args, _parser: opened.append(args) or 0):
            self.run_main("--tutorial", "--scan-all")
        self.assertEqual(opened[0].tutorial, self.target)
        self.assertTrue((self.roms / "nes").is_dir())

    def test_the_lessons_find_what_the_tutorial_describes(self):
        import workbench_db
        import workbench_export
        import workbench_golden

        self.assertEqual(self.make(), 0)
        self.assertEqual(sorted(path.name for path in self.target.iterdir() if not path.name.startswith(".")),
                         ["handheld_roms", "my_roms", "old_roms", "tutorial_config.json"])
        config = self.config()
        roms = self.roms
        self.repository()  # section 1
        with workbench_db.Collection(roms) as collection:  # section 2: Collections... > Add, whole
            collection.add_source("handheld_roms", self.target / "handheld_roms")
        workbench_db.scan_all(roms, config=config)  # section 3
        rows = {row.folder: row for row in workbench_db.overview(roms, config)}
        self.assertEqual({folder: (row.files, row.games, row.marked, row.merged_into) for folder, row in rows.items()}, {
            "famicom": (4, None, None, "nes"), "megadrive": (4, 3, 1, None), "nes": (21, 11, 9, None),
            "snes": (8, 4, 4, None), "+handheld_roms|FC": (3, None, None, "nes"),
            "+handheld_roms|GB": (2, 2, 0, None), "+handheld_roms|SFC": (2, None, None, "snes")})

        marked, results = self.marked("nes", config)  # section 4
        self.assertEqual({result.title for result in results if result.problems}, {"Comet Goose", "Snack-Rat"})
        self.assertEqual([entry.path.parent.name for result in results if result.title == "Comet Goose"
                          for entry in result.marked], ["famicom"])
        self.assertEqual(marked["Lantern Quest"], ["Lantern Quest (Europe).nes", "Lantern Quest (Germany).nes"])
        config = self.config(region_priority=["Germany", "USA", "Europe", "none", "Japan", "Beta"],
                             delete_tags=["Hack", "Japan"])
        marked, results = self.marked("nes", config)
        self.assertEqual(marked["Lantern Quest"], ["Lantern Quest (Europe).nes", "Lantern Quest (USA).nes"])
        self.assertEqual({result.title for result in results if not result.keep},
                         {"Comet Goose", "Noodle Ninja Nori", "Pogo Pelican 3"})
        config = self.config(delete_tags=["Hack"])
        snes, results = self.marked("snes", config)
        self.assertEqual(snes["Dojo Badgers II"], ["Dojo Badgers II (USA) (Hack).sfc"])
        self.assertFalse([result.title for result in results if result.problems])

        translations.set_language("de")  # the numbers as the German tutorial quotes them
        self.addCleanup(translations.set_language, "en")
        _marked, results = self.marked("nes", config)  # section 5: one game kept by hand, one discarded
        review = rf.Review(results, config, collection_root=roms, directory=roms / "nes")
        for result in results:
            for entry in [*result.keep, *result.marked]:
                if entry.path == roms / "nes" / "Jungle Lynx (Japan).nes":
                    review.promote(result, entry)
                elif entry.path.name == "Pogo Pelican 3 (Japan).nes":
                    review.demote(result, entry)
        plan = workbench_golden.golden_plan(roms, config)  # section 6
        self.assertIn("33 Datei(en) zu schreiben", plan.message())
        self.assertFalse(workbench_golden.run_golden(plan).errors)
        self.assertTrue((self.target / "Game-Repository" / "Golden Copy" / "nes" / "Harbor Hound (USA).nes").is_file())
        with workbench_db.Collection(roms) as collection:  # section 7: information and media only
            collection.add_source("old_roms", self.target / "old_roms", workbench_db.METADATA)
        plan = workbench_golden.golden_plan(roms, config, scan=True)
        message = plan.message()
        self.assertIn("6 Datei(en) zu schreiben", message)
        self.assertIn("31 schon aktuell", message)
        self.assertIn("Ergänzt aus old_roms: 5 Spiel(e)", message)
        self.assertIn("Danach werden 5 Medien", message)
        self.assertFalse(workbench_golden.run_golden(plan).errors)
        export = workbench_export.export_plan(roms, workbench_export.BATOCERA, config).message()
        self.assertIn("20 Datei(en)", export)
        self.assertIn("12 Medien zu kopieren, 0 schon da; 4 gamelist.xml", export)

    def test_every_game_gets_a_picture_that_is_one(self):
        import make_tutorial_collection as tutorial

        picture = tutorial.cover("Jungle Lynx", 24, 32)
        self.assertEqual(picture[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((int.from_bytes(picture[16:20], "big"), int.from_bytes(picture[20:24], "big")), (24, 32))
        self.assertEqual(picture, tutorial.cover("Jungle Lynx", 24, 32))
        self.assertNotEqual(picture, tutorial.cover("Kite Courier", 24, 32))

    def test_an_existing_folder_is_only_replaced_when_it_is_a_practice_collection(self):
        self.target.mkdir()
        (self.target / "mine.txt").write_text("keep", encoding="utf-8")
        self.assertEqual(self.make("--replace"), 1)
        self.assertTrue((self.target / "mine.txt").is_file())

        (self.target / "mine.txt").unlink()
        self.assertEqual(self.make(), 0)
        self.assertEqual(self.make(), 1)  # already there: only with --replace
        (self.roms / "nes" / "Brick Bakery (USA).nes").unlink()
        self.assertEqual(self.make("--replace"), 0)
        self.assertTrue((self.roms / "nes" / "Brick Bakery (USA).nes").is_file())


class TutorialStartWindowTests(OverviewWindowBase):
    """The first start of the tutorial: the place, then the folder choice of section 1."""

    def practice_window(self, practice):
        window = self.make_window(None, self.roms.parent / "settings.json")
        window.practice = practice
        window.config_file = rf.ConfigFile(self.roms.parent / "own.json", self.roms.parent / "own.json")
        return window

    def test_it_asks_for_the_place_and_starts_in_the_folder_choice(self):
        import workbench_state

        home = self.roms.parent / "home"
        home.mkdir()
        window = self.practice_window(Path())
        with mock.patch.object(Path, "home", return_value=home), \
                mock.patch.object(window, "ask", return_value="here") as ask:
            window.ask_practice_place()
        self.assertIn(str(home / "RCW-Tutorial"), ask.call_args.args[2])
        practice = home.resolve() / "RCW-Tutorial"
        self.assertEqual(workbench_state.load_practice(window.settings_path), practice)
        self.assertEqual(window.config_file.path, practice / "tutorial_config.json")
        self.assertEqual(Path(window.folder_panel.path.get()), practice)
        self.assertIn("my_roms", window.status.get())
        names = [window.folder_panel.tree.item(child, "text")
                 for child in window.folder_panel.tree.get_children(window.folder_panel._key(practice))]
        self.assertEqual(names, ["handheld_roms", "my_roms", "old_roms"])

    def test_another_folder_and_cancel(self):
        home = self.roms.parent / "home"
        (home / "Games").mkdir(parents=True)
        window = self.practice_window(Path())
        with mock.patch.object(Path, "home", return_value=home):
            with mock.patch.object(window, "ask", return_value="elsewhere") as ask:
                window.ask_practice_place()
                window.folder_panel.close()  # Cancel: the question again
                window.root.update()
                self.assertEqual(ask.call_count, 2)
                window.folder_panel.path.set(str(home / "Games"))
                window.folder_panel.choose()
                window.root.update()
            self.assertTrue((home / "Games" / "RCW-Tutorial" / "my_roms").is_dir())
            self.assertFalse((home / "RCW-Tutorial").exists())
            window = self.practice_window(Path())
            with mock.patch.object(window, "ask", return_value=None), \
                    mock.patch.object(window.root, "destroy") as destroy:
                window.ask_practice_place()
            destroy.assert_called_once()


class TutorialStartTerminalTests(unittest.IsolatedAsyncioTestCase):
    """The same in the terminal version."""

    async def test_it_asks_for_the_place_and_starts_in_the_folder_choice(self):
        try:
            import rom_cleanup_workbench_tui as tui
        except ImportError as error:
            self.skipTest(str(error))
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            own = home / "own.json"
            config = rf.ConfigFile(own, own)
            with mock.patch.object(Path, "home", return_value=home):
                app = tui.WorkbenchApp(lambda *_a: None, None, None, config, home / "settings.json",
                                       config_loader=lambda: rf.Config.load(config.existing()), practice=Path())
                async with app.run_test(size=(120, 30)) as pilot:
                    await pilot.pause()
                    await pilot.pause()
                    self.assertTrue(app.question_open())
                    self.assertIn("RCW-Tutorial", app.screen.message)
                    await pilot.press("enter")
                    for _ in range(50):
                        await pilot.pause(0.05)
                        if app.folder_open():
                            break
                    self.assertTrue(app.folder_open())
                    self.assertEqual(app.screen.start, home / "RCW-Tutorial")
            self.assertTrue((home / "RCW-Tutorial" / "my_roms" / "nes").is_dir())
            self.assertEqual(config.path, home / "RCW-Tutorial" / "tutorial_config.json")


class CollectionUnchangedHelperTests(unittest.TestCase):
    """The safety net of the golden copy: the snapshot notices every change, hidden folders too."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.roms = Path(temp.name) / "roms"
        (self.roms / "nes" / "images").mkdir(parents=True)
        (self.roms / ".hidden").mkdir()
        (self.roms / "nes" / "Game (USA).nes").write_bytes(b"game")
        (self.roms / "nes" / "images" / "Game (USA)-image.png").write_bytes(b"png")
        (self.roms / ".hidden" / "notes.txt").write_bytes(b"notes")

    def test_nothing_done_is_no_change(self):
        before = CollectionSnapshot(self.roms)
        assert_collection_unchanged(self, before)
        self.assertEqual(len(before.files), 3)
        self.assertEqual(before.folders, {"nes", "nes/images", ".hidden"})

    def test_every_kind_of_change_is_named(self):
        before = CollectionSnapshot(self.roms)
        (self.roms / "nes" / "Game (USA).nes").write_bytes(b"GAME")  # same size, other content
        (self.roms / "nes" / "images" / "Game (USA)-image.png").unlink()
        (self.roms / ".hidden" / "new.txt").write_bytes(b"")
        (self.roms / "snes").mkdir()
        (self.roms / "nes" / "images").rename(self.roms / "nes" / "pictures")
        self.assertEqual(before.changes(CollectionSnapshot(self.roms)), [
            "file added: .hidden/new.txt", "file changed: nes/Game (USA).nes",
            "file removed: nes/images/Game (USA)-image.png", "folder added: nes/pictures", "folder added: snes",
            "folder removed: nes/images"])
        with self.assertRaises(AssertionError) as raised:
            assert_collection_unchanged(self, before)
        self.assertIn("The collection was changed:\nfile added: .hidden/new.txt", str(raised.exception))

    def test_a_file_written_again_with_the_same_content_counts(self):
        before = CollectionSnapshot(self.roms)
        notes = self.roms / ".hidden" / "notes.txt"
        status = notes.stat()
        os.utime(notes, ns=(status.st_atime_ns, status.st_mtime_ns + 1_000_000_000))
        self.assertEqual(before.changes(CollectionSnapshot(self.roms)), ["file touched: .hidden/notes.txt"])


class KnownWritePathsTests(OverviewWindowBase):
    """Step 0 of the golden copy: the places where version 0.24 still writes into the collection.

    Each test shows that the snapshot catches one of them. The later steps turn them, one by one,
    into assert_collection_unchanged; when all are turned, no test here expects a change any more.
    """

    def snapshot(self):
        return CollectionSnapshot(self.roms)

    def assert_changed(self, before, *expected):
        changes = before.changes(self.snapshot())
        self.assertTrue(changes)
        for line in expected:
            self.assertIn(line, changes)
        return changes

    # Step 1 turned these: the database lives in the game repository.

    def test_opening_a_collection_leaves_it_unchanged(self):
        self.fill()
        before = self.snapshot()
        self.open()
        assert_collection_unchanged(self, before)
        self.assertTrue((self.repository.database / "rom_cleanup_workbench.sqlite").is_file())

    def test_scanning_marking_and_editing_leave_the_collection_unchanged(self):
        import workbench_db

        self.fill()
        before = self.snapshot()
        workbench_db.scan_all(self.roms)
        workbench_db.overview(self.roms, self.config)
        results = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        review = rf.Review(results, self.config, collection_root=self.roms, directory=self.roms / "nes")
        review.promote(results[0], results[0].marked[0])  # k: keep the Japanese file as well
        workbench_db.edit_game(self.roms / "nes", "Title (USA).nes", {"name": "Title", "developer": "Someone"})
        workbench_db.open_platform(self.roms, self.roms / "nes", self.config, rescan=True)
        assert_collection_unchanged(self, before)
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertEqual(info["Title (USA).nes"]["developer"], "Someone")

    # Step 2 turned this: cleaning up builds the golden copy.

    def test_the_cleanup_leaves_the_collection_unchanged(self):
        import workbench_db
        import workbench_golden

        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")
        self.write("snes", "057 Game (USA).sfc", b"g")
        (self.roms / "nes" / "images").mkdir()
        self.write("nes", "images/Nobody (USA)-image.png", b"png")
        workbench_db.scan_all(self.roms)
        before = self.snapshot()
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        self.assertEqual(outcome.errors, [])
        assert_collection_unchanged(self, before)
        golden = self.repository.folder / "Golden Copy"
        self.assertTrue((golden / "snes" / "Game (USA).sfc").is_file())
        self.assertFalse((golden / "nes" / "Title (Japan).nes").exists())

    # Step 3 turned these: j, F2 and v only plan; the golden copy carries them out.

    def test_merging_renaming_and_normalizing_leave_the_collection_unchanged(self):
        import workbench_db

        self.write("nes", "Contra (Japan).nes", b"same")
        (self.roms / "famicom").mkdir()
        (self.roms / "genesis").mkdir()
        (self.roms / "md").mkdir()
        (self.roms / "my games").mkdir()
        self.write("famicom", "Contra (Japan).nes", b"same")
        self.write("famicom", "Only (Japan).nes", b"only")
        self.write("genesis", "Sonic (USA).gen", b"s")
        self.write("md", "Other (USA).gen", b"o")
        self.write("my games", "Game.bin", b"g")
        workbench_db.scan_all(self.roms)
        before = self.snapshot()
        self.assertIsNone(workbench_db.plan_merge(self.roms, "famicom", "nes"))
        self.assertIsNone(workbench_db.plan_name(self.roms, "my games", "handheld", self.config))
        self.assertEqual(workbench_db.run_normalize(workbench_db.normalize_plan(self.roms, self.config)), [])
        self.assertEqual({row.folder: row.merged_into for row in workbench_db.overview(self.roms, self.config)}["md"],
                         "genesis")  # by itself
        workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        workbench_db.unplan_merge(self.roms, "famicom")
        assert_collection_unchanged(self, before)

    # Step 4 turned this: enriching notes the media in the database; w is gone.

    def test_enriching_leaves_both_collections_unchanged(self):
        import workbench_db
        import workbench_enrich

        self.write("nes", "Contra (USA).nes", b"contra")
        donor = self.roms.parent / "donor"
        (donor / "nes" / "images").mkdir(parents=True)
        (donor / "nes" / "Contra (U) [!].nes").write_bytes(b"contra")
        (donor / "nes" / "images" / "Contra (U) [!]-image.png").write_bytes(b"png")
        (donor / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Contra (U) [!].nes</path><name>Contra</name><desc>Run and gun</desc>"
            "<image>./images/Contra (U) [!]-image.png</image></game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        before, donor_before = self.snapshot(), CollectionSnapshot(donor)
        outcome = workbench_enrich.apply_enrich(workbench_enrich.enrich_plan(self.roms, donor, self.config))
        self.assertEqual((outcome.games, outcome.media), (1, 1))
        assert_collection_unchanged(self, before)
        assert_collection_unchanged(self, donor_before)

    def test_nothing_writes_the_gamelist_into_the_collection(self):
        import workbench_db

        self.assertFalse(hasattr(workbench_db, "write_gamelist"))
        self.assertFalse(hasattr(workbench_db, "write_all_gamelists"))


class CollectionSubfolderTests(OverviewWindowBase):
    """Collection subfolders (famicom/# PT-BR #, famicom/top100): left out until j integrates them into their
    platform; a numbering that counts through loses its numbers in the golden copy."""

    def setUp(self):
        super().setUp()
        # famicom stands alone here: an empty nes (the standard name) would receive it by itself
        (self.roms / "nes").rmdir()
        (self.roms / "famicom").mkdir()
        for folder in ("# PT-BR #", "top100", "images", "Game.pc"):
            (self.roms / "famicom" / folder).mkdir()
        self.write("famicom", "Contra (Japan).nes", b"contra")
        self.write("famicom", "# PT-BR #/1943 - The Battle of Midway (U) (PT-BR).nes", b"1943")
        self.write("famicom", "# PT-BR #/Abadox (U) (PT-BR).nes", b"abadox")
        for number, (name, data) in enumerate([("Super Mario Bros. 3 (USA)", b"smb3"), ("Contra (Japan)", b"contra"),
                                               ("Metroid (USA)", b"metroid")], 1):
            self.write("famicom", f"top100/{number:03d} - {name}.nes", data)
        self.write("famicom", "images/Contra (Japan)-image.png", b"png")
        self.write("famicom", "Game.pc/run.bat", b"r")
        import workbench_db

        workbench_db.scan_all(self.roms)

    def rows(self):
        import workbench_db

        return {row.folder: row for row in workbench_db.overview(self.roms, self.config)}

    def golden(self):
        import workbench_golden

        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        self.assertEqual(outcome.errors, [])
        folder = self.repository.folder / "Golden Copy" / "nes"
        return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()
                      and path.suffix == ".nes")

    def test_a_subfolder_named_like_its_platform_goes_in_by_itself(self):
        import workbench_db

        # FAMICOM moved into famicom (only possible where the names count as two, on Linux)
        (self.roms / "famicom" / "FAMICOM").mkdir()
        self.write("famicom", "FAMICOM/Gradius (Japan).nes", b"gradius")
        self.write("famicom", "FAMICOM/Zanac (Japan).nes", b"zanac")
        self.assertEqual(self.rows()["famicom/FAMICOM"].merged_into, "famicom")
        self.assertIsNone(self.rows()["famicom/top100"].merged_into)  # others stay out
        self.assertEqual(self.rows()["famicom"].state, "not_scanned")  # the new part wants a scan
        workbench_db.open_platform(self.roms, self.roms / "famicom", self.config)  # opening (or r) scans it
        self.assertIn("Gradius (Japan).nes", self.golden())
        self.assertIsNone(workbench_db.integrate_subfolder(self.roms, "famicom/FAMICOM"))  # j: out
        self.assertIsNone(self.rows()["famicom/FAMICOM"].merged_into)  # and it stays out
        self.assertEqual(workbench_db.integrate_subfolder(self.roms, "famicom/FAMICOM"), "famicom")  # j: in again
        self.assertEqual(self.rows()["famicom/FAMICOM"].merged_into, "famicom")
    def test_the_real_name_wins_over_an_empty_entry_of_the_same_file(self):
        """Merkliste 13: mame/MAME/acrobatm.zip (an empty entry) was kept and the golden copy wrote "acrobatm"
        although mame/acrobatm.zip, the very same file, is "Acrobat Mission" in its gamelist.xml."""
        import xml.etree.ElementTree as ET

        import workbench_db
        import workbench_golden

        (self.roms / "famicom" / "FAMICOM").mkdir()
        self.write("famicom", "Gradius (Japan).nes", b"gradius")
        self.write("famicom", "FAMICOM/Gradius (Japan).nes", b"gradius")  # the very same file
        self.write("famicom", "FAMICOM/Zanac (Japan).nes", b"zanac")
        (self.roms / "famicom" / "gamelist.xml").write_text(
            "<gameList><game><path>./Gradius (Japan).nes</path><name>Gradius</name><developer>Konami</developer>"
            "</game></gameList>", encoding="utf-8")
        self.assertEqual(self.rows()["famicom/FAMICOM"].merged_into, "famicom")
        workbench_db.open_platform(self.roms, self.roms / "famicom", self.config)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(outcome.errors, [])
        entries = []
        for gamelist in (self.repository.folder / "Golden Copy").glob("*/gamelist.xml"):
            for game in ET.parse(gamelist).getroot().iter("game"):
                if game.findtext("path") == "./Gradius (Japan).nes":
                    entries.append((game.findtext("name"), game.findtext("developer")))
        self.assertEqual(entries, [("Gradius", "Konami")])  # once, with what the gamelist.xml says

    def test_a_marked_twin_gives_its_real_name_to_the_empty_entry_kept(self):
        import workbench_golden

        kept = {"kind": "game", "name": "acrobatm", "created": True, "rating": None}
        twin = {"kind": "game", "name": "Acrobat Mission", "created": False, "developer": "UPL", "rating": 0.6}
        workbench_golden._fill_from_twin(kept, twin)
        self.assertEqual((kept["name"], kept["developer"], kept["rating"], kept["created"]),
                         ("Acrobat Mission", "UPL", 0.6, 0))
        real = {"kind": "game", "name": "Own Name", "created": False}
        workbench_golden._fill_from_twin(real, twin)
        self.assertEqual(real["name"], "Own Name")  # a real entry keeps its own

    def test_save_games_do_not_make_a_game_folder_of_a_collection(self):
        """Merkliste 86: gbc/Featured Games (Pokemon .srm, .rtc) and nes/HACKS (one .srm) were taken for game
        folders and went into the golden copy unasked."""
        from workbench_db import collection_subfolders

        featured = self.roms / "gbc" / "Featured Games"
        featured.mkdir(parents=True)
        for name in ("Pokemon Gold.gbc", "Pokemon Gold.srm", "Pokemon Gold.rtc", "Tetris DX.gbc"):
            (featured / name).write_bytes(b"x")
        (self.roms / "gbc" / "Zelda.gbc").write_bytes(b"z")
        self.assertEqual(collection_subfolders(self.roms / "gbc"), ["Featured Games"])

    def test_a_subfolder_of_arcade_sets_in_a_mixed_folder_is_left_out_and_locked(self):
        """Merkliste 91: collections/pacman holds MAME sets only. j would put them into collections, which no
        export takes, and spreading leaves arcade sets out: the row is left out, grey, says why and where the
        files are listed, and the list says what to do."""
        import zipfile

        import workbench_db
        from workbench_distribute import list_file
        from workbench_db import subfolder_label

        pacman = self.roms / "collections" / "pacman"
        pacman.mkdir(parents=True)
        for name in ("pacman", "mspacman"):
            with zipfile.ZipFile(pacman / f"{name}.zip", "w") as archive:
                for chip in ("a.6e", "b.6f", "c.6h", "d.bin"):
                    archive.writestr(chip, name * 20)
        megaman = self.roms / "collections" / "megaman"
        megaman.mkdir()
        (megaman / "Mega Man (USA).nes").write_bytes(b"m1")
        (megaman / "Mega Man 2 (USA).nes").write_bytes(b"m2")
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        row = rows["collections/pacman"]
        self.assertTrue(row.unassignable)
        self.assertEqual(row.state, workbench_db.OMITTED)
        self.assertIn("assignment not possible, see Not distributed.txt", subfolder_label(row))
        self.assertFalse(rows["collections/megaman"].unassignable)  # spreading takes it to nes
        text = list_file(self.roms).read_text(encoding="utf-8-sig")
        self.assertTrue(text.startswith("What to do with these files:"))
        self.assertIn("pacman.zip", text)
        self.assertIn("mspacman.zip", text)
        self.assertNotIn("Mega Man", text)

        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        self.assertIn("unassignable", panel.tree.item("collections/pacman", "tags"))  # grey
        panel.tree.selection_set("collections/pacman")
        window._merge_key()
        self.assertIn("assignment not possible", window.status.get())
        self.assertIsNone(window.overview_panel.rows["collections/pacman"].merged_into)

    def test_subfolders_are_found_and_left_out_at_first(self):
        import workbench_db

        self.assertEqual(workbench_db.collection_subfolders(self.roms / "famicom"), ["# PT-BR #", "top100"])
        rows = self.rows()
        self.assertEqual((rows["famicom/top100"].parent, rows["famicom/top100"].merged_into), ("famicom", None))
        self.assertEqual(rows["famicom"].games, 1)
        self.assertEqual(rows["famicom/top100"].files, 3)  # counted, though not scanned (Merkliste 57)
        self.assertEqual(rows["famicom/# PT-BR #"].files, 2)
        self.assertEqual(rows["famicom/top100"].last_scan, None)
        before = CollectionSnapshot(self.roms)
        self.assertEqual(self.golden(), ["Contra (Japan).nes"])
        assert_collection_unchanged(self, before)
    @mock.patch("workbench_golden.LIST_MINIMUM", 3)  # a top 3 here; a real list needs 15 (Merkliste 92)
    def test_j_integrates_and_a_numbering_that_counts_through_goes(self):
        import workbench_db

        before = CollectionSnapshot(self.roms)
        self.assertEqual(workbench_db.integrate_subfolder(self.roms, "famicom/top100"), "famicom")
        self.assertEqual(workbench_db.integrate_subfolder(self.roms, "famicom/# PT-BR #"), "famicom")
        rows = self.rows()
        self.assertEqual((rows["famicom"].games, rows["famicom/top100"].merged_into), (5, "famicom"))
        results = workbench_db.open_platform(self.roms, self.roms / "famicom", self.config)
        contra = next(result for result in results if result.title == "Contra")
        self.assertEqual([entry.path.parent.name for entry in contra.marked], ["top100"])  # its own copy stays
        # top100 counts 001, 002, 003: the numbers go; "1943 - The Battle of Midway" keeps its number.
        self.assertEqual(self.golden(), ["1943 - The Battle of Midway (U) (PT-BR).nes", "Abadox (U) (PT-BR).nes",
                                         "Contra (Japan).nes", "Metroid (USA).nes", "Super Mario Bros. 3 (USA).nes"])
        assert_collection_unchanged(self, before)
        self.assertIsNone(workbench_db.integrate_subfolder(self.roms, "famicom/top100"))  # j again: left out
        self.assertEqual(self.golden(), ["1943 - The Battle of Midway (U) (PT-BR).nes", "Abadox (U) (PT-BR).nes",
                                         "Contra (Japan).nes"])
    def test_subfolders_follow_their_platform_into_a_merge(self):
        import workbench_db

        (self.roms / "nes").mkdir()
        self.write("nes", "Zelda (USA).nes", b"zelda")
        workbench_db.integrate_subfolder(self.roms, "famicom/top100")
        workbench_db.plan_merge(self.roms, "famicom", "nes")
        self.assertEqual(self.rows()["famicom/top100"].merged_into, "nes")
        workbench_db.unplan_merge(self.roms, "famicom")
        with workbench_db.Collection(self.roms) as collection:
            collection.set_apart("famicom", True)  # it would join nes by itself again
        self.assertEqual(self.rows()["famicom/top100"].merged_into, "famicom")

    @mock.patch("workbench_golden.LIST_MINIMUM", 2)  # a short list here; a real one needs 15 (Merkliste 92)
    def test_other_kinds_and_folders_by_initial_join_flat_side_folders_stay_out(self):
        import workbench_db

        gb = self.roms / "gb"
        for folder in ("Featured Games", "complete works/A", "complete works/B", "backup", "logs", "Doom"):
            (gb / folder).mkdir(parents=True)
        self.write_zip("gb", "Alleyway (World).zip", {"Alleyway (World).gb": b"alleyway"})
        self.write("gb", "Featured Games/001 Super Mario Land.gb", b"sml")  # plain .gb next to ZIPs
        self.write("gb", "Featured Games/002 Tetris.gb", b"tetris")
        self.write("gb", "Featured Games/003 Kirby.gb", b"kirby")
        # Merkliste 41: an emulator's setting of the folder (sfc/Featured Games/sfc.cfg) makes no game folder of
        # it, and it is not copied into the platform
        self.write("gb", "Featured Games/gb.cfg", b"settings")
        self.write_zip("gb", "complete works/A/Alleyway (World).zip", {"Alleyway (World).gb": b"alleyway"})  # again
        self.write_zip("gb", "complete works/A/Asteroids (USA, Europe).zip", {"Asteroids (USA, Europe).gb": b"ast"})
        self.write_zip("gb", "complete works/B/Balloon Kid (USA, Europe).zip", {"Balloon Kid (USA, Europe).gb": b"bk"})
        self.write("gb", "backup/gamelist_20200331.xml", b"<gameList/>")
        self.write("gb", "Doom/DOOM.EXE", b"exe")  # an installed game: a game folder, copied as it is
        self.write("gb", "Doom/DOOM1.WAD", b"wad")
        for folder, names in (("hi", ("a.hi", "b.hi")), ("nvram", ("a.nv", "b.nv"))):
            (gb / folder).mkdir()
            for name in names:
                self.write("gb", f"{folder}/{name}", b"x")
        self.assertEqual(workbench_db.collection_subfolders(gb), ["complete works", "Featured Games"])
        before = CollectionSnapshot(self.roms)
        rows = self.rows()
        self.assertIsNone(rows["gb/complete works"].merged_into)  # out until j
        for key in ("gb/complete works", "gb/Featured Games"):
            self.assertEqual(workbench_db.integrate_subfolder(self.roms, key), "gb")
        workbench_db.open_platform(self.roms, gb, self.config)
        # Alleyway once, Asteroids, Balloon Kid, three featured, and gb.cfg: the overview of the collection counts
        # files by name, settings and saves too (Title.srm); the golden copy counts only games
        self.assertEqual(self.rows()["gb"].games, 7)
        import workbench_golden

        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        self.assertEqual(outcome.errors, [])
        golden = self.repository.folder / "Golden Copy" / "gb"
        self.assertEqual(sorted(path.relative_to(golden).as_posix() for path in golden.rglob("*")
                                if path.is_file() and path.name != "gamelist.xml"),
                         ["Alleyway (World).zip", "Asteroids (USA, Europe).zip", "Balloon Kid (USA, Europe).zip",
                          "Doom/DOOM.EXE", "Doom/DOOM1.WAD", "Kirby.gb", "Super Mario Land.gb", "Tetris.gb"])
        assert_collection_unchanged(self, before)

    def test_the_same_name_with_other_content_in_a_subfolder_gets_its_own_name(self):
        import workbench_db
        import workbench_golden

        (self.roms / "gb" / "Featured Games").mkdir(parents=True)
        self.write("gb", "Adventure Island 2.gb", b"one")
        self.write("gb", "Featured Games/Adventure Island 2.gb", b"other")  # same name, other content
        self.write("gb", "Featured Games/Tetris.gb", b"tetris")
        self.rows()
        self.assertEqual(workbench_db.integrate_subfolder(self.roms, "gb/Featured Games"), "gb")
        results = workbench_db.open_platform(self.roms, self.roms / "gb", self.config)
        review = rf.Review(results, self.config, collection_root=self.roms, directory=self.roms / "gb")
        island = next(result for result in results if result.title.startswith("Adventure"))
        for entry in list(island.marked):
            review.promote(island, entry)  # k: both stay
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(outcome.errors, [])
        golden = self.repository.folder / "Golden Copy" / "gb"
        self.assertEqual(sorted(path.name for path in golden.iterdir() if path.suffix == ".gb"),
                         ["Adventure Island 2 [Featured Games].gb", "Adventure Island 2.gb", "Tetris.gb"])

    def test_consecutive_numbers(self):
        """Merkliste 92: at least 15 numbered games, no number twice, 90 % of the range; gaps allowed."""
        import workbench_golden

        listed = [f"{number:03d} Game {number}.nes" for number in range(1, 21)]
        self.assertEqual(workbench_golden.list_number_width(listed), 3)
        gaps = [name for name in listed if not name.startswith(("007", "013"))]  # 18 of 20: 90 %
        self.assertEqual(workbench_golden.list_number_width(gaps + ["3-D Block (A).nes", "3-D Block (B).nes",
                                                                    "1942 (Japan).nes", "Contra.nes"]), 3)
        self.assertIsNone(workbench_golden.list_number_width(listed[:14]))  # too few: they may be titles
        self.assertIsNone(workbench_golden.list_number_width(gaps[:-2] + ["020 Game.nes"]))  # 17 of 20: below 90 %
        self.assertIsNone(workbench_golden.list_number_width(listed + ["005 Other Game.nes"]))  # 005 twice
        self.assertEqual(workbench_golden.list_number_width(listed + ["005 Game 5.sav", "005 Game 5.cue"]), 3)
        self.assertFalse(workbench_golden.consecutive_numbers(["001 - A.zip", "002 - B.zip", "003 - C.zip"]))
        self.assertFalse(workbench_golden.consecutive_numbers(["1943 - A.zip", "B.zip", "C.zip"]))
        self.assertEqual(workbench_golden.strip_list_number("116 Battletoads.nes", 3), "Battletoads.nes")
        self.assertEqual(workbench_golden.strip_list_number("3-D WorldRunner.nes", 3), "3-D WorldRunner.nes")
        self.assertEqual(workbench_golden.strip_list_number("1942 (Japan).nes", 3), "1942 (Japan).nes")

    def test_a_platform_folder_numbered_through_loses_its_numbers(self):
        """Merkliste 92/93: R36Ultra nes, 001 ... 500 among unnumbered games, now and then a number missing.
        The files lose their numbers in the golden copy, and so do the names in its gamelist.xml."""
        import workbench_golden

        (self.roms / "famicom").rename(self.roms / "nes")
        numbers = [number for number in range(1, 21) if number != 17]
        for number in numbers:
            self.write("nes", f"{number:03d} Game {number}.nes", f"game{number}".encode())
        self.write("nes", "3-D WorldRunner (USA).nes", b"3d")
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./001 Game 1.nes</path><name>001 Game 1</name></game>"
            "<game><path>./3-D WorldRunner (USA).nes</path><name>3-D WorldRunner</name></game></gameList>",
            encoding="utf-8")
        import workbench_db

        workbench_db.scan_all(self.roms)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(outcome.errors, [])
        golden = self.repository.folder / "Golden Copy" / "nes"
        names = {path.name for path in golden.iterdir() if path.suffix == ".nes"}
        self.assertIn("Game 1.nes", names)
        self.assertIn("Game 20.nes", names)
        self.assertIn("3-D WorldRunner (USA).nes", names)
        self.assertFalse([name for name in names if name[:3].isdigit()])
        text = (golden / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<name>Game 1</name>", text)
        self.assertNotIn("001 Game 1", text)
        self.assertIn("<name>3-D WorldRunner</name>", text)

    def test_a_disc_image_with_the_extension_of_a_list_is_not_read(self):
        """Merkliste 95: a 770 MB "Daytona USA (USA).gdi" (a disc image) was read whole at each choice of a
        profile. Only a small text file is a .cue, .gdi or .m3u; anything else names no files."""
        from workbench_profiles import _referenced

        folder = self.roms / "dreamcast"
        folder.mkdir()
        (folder / "Game.gdi").write_text('1\n1 0 4 2352 "track01.bin" 0\n', encoding="utf-8")
        (folder / "Image.gdi").write_bytes(b"\x00" * 4096)
        with mock.patch("workbench_profiles.INDEX_FILE_LIMIT", 16):
            self.assertEqual(_referenced(folder, "Game.gdi"), [])  # too large for a list
        self.assertEqual(_referenced(folder, "Game.gdi"), ["track01.bin"])
        self.assertEqual(_referenced(folder, "Image.gdi"), [])  # not text

    def test_a_colon_separates_as_a_hyphen(self):
        """Merkliste 154: gamelists write "SimAnt : The Electronic Ant Colony"."""
        self.assertEqual(rf.game_key("Marvel vs. Capcom 2 : New Age of Heroes"),
                         rf.game_key("Marvel vs. Capcom 2 - New Age of Heroes"))
        self.assertEqual(rf.game_key("Castlevania: Symphony of the Night"),
                         rf.game_key("Castlevania - Symphony of the Night"))

    def test_a_number_the_file_does_not_have_goes_from_the_name(self):
        """Merkliste 93: "001 Super Mario Bros" for Super Mario Bros.nes; a number the file has too stays."""
        from workbench_golden import name_without_number

        self.assertEqual(name_without_number("001 Super Mario Bros", "Super Mario Bros.nes"), "Super Mario Bros")
        self.assertEqual(name_without_number("210 Captain Saver", "210 Captain Saver.nes"), "210 Captain Saver")
        self.assertEqual(name_without_number("1943 - The Battle", "1943 - The Battle (U).nes"), "1943 - The Battle")
        self.assertEqual(name_without_number("1942", "1942 (Japan).nes"), "1942")
        self.assertEqual(name_without_number("Contra", "Contra.nes"), "Contra")

    def test_f2_plans_the_name_of_a_file_in_the_golden_copy(self):
        """Merkliste 94: F2 on a game of the golden copy plans its file's name; the next F12 renames it there, the
        collection stays as it is. A name the folder has already is refused; an empty one takes it back."""
        import workbench_golden

        (self.roms / "famicom").rename(self.roms / "nes")
        self.write("nes", "210 Captain Saver.nes", b"saver")
        self.write("nes", "Contra (USA).nes", b"contra")
        import workbench_db

        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        before = CollectionSnapshot(self.roms)
        games = {game.file: game for game in workbench_golden.golden_page(self.roms, "nes").games}
        saver = games["210 Captain Saver.nes"]
        self.assertIsNotNone(workbench_golden.plan_file_name(self.roms, saver, "Contra (USA)"))  # taken
        self.assertIsNone(workbench_golden.plan_file_name(self.roms, saver, "Captain Saver"))
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(outcome.errors, [])
        golden = self.repository.folder / "Golden Copy" / "nes"
        self.assertEqual(sorted(path.name for path in golden.iterdir() if path.suffix == ".nes"),
                         ["Captain Saver.nes", "Contra (USA).nes"])
        assert_collection_unchanged(self, before)
        self.assertIsNone(workbench_golden.plan_file_name(self.roms, saver, ""))  # taken back
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(sorted(path.name for path in golden.iterdir() if path.suffix == ".nes"),
                         ["210 Captain Saver.nes", "Contra (USA).nes"])

    @mock.patch("workbench_golden.LIST_MINIMUM", 3)
    def test_a_cue_of_a_numbered_list_names_its_renamed_files(self):
        """"001 Game 1.cue" became Game 1.cue, but still named "001 Game 1.bin": the game did not start."""
        import workbench_db
        import workbench_golden
        from workbench_numbers import keep_folder_numbers

        (self.roms / "psx").mkdir()
        for number in range(1, 5):
            self.write("psx", f"{number:03d} Game {number} (USA).cue",
                       f'FILE "{number:03d} Game {number} (USA).bin" BINARY\n'.encode())
            self.write("psx", f"{number:03d} Game {number} (USA).bin", b"disc%d" % number)
        workbench_db.scan_all(self.roms)
        golden = self.repository.folder / "Golden Copy" / "psx"

        def build():
            outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
            self.assertEqual(outcome.errors, [])
            for cue in golden.glob("*.cue"):
                self.assertIn(f'FILE "{cue.stem}.bin"', cue.read_text(encoding="utf-8"))
                self.assertTrue(cue.with_suffix(".bin").is_file())
            return sorted(path.name for path in golden.glob("*.cue"))

        self.assertEqual(build(), [f"Game {number} (USA).cue" for number in range(1, 5)])
        keep_folder_numbers(self.roms, "psx", True)
        self.assertEqual(build(), [f"{number:03d} Game {number} (USA).cue" for number in range(1, 5)])
        keep_folder_numbers(self.roms, "psx", False)
        self.assertEqual(build(), [f"Game {number} (USA).cue" for number in range(1, 5)])

    def letter_folder(self, main, other):
        """gbc with main and "GBC official" with F/<other>, which has a video and a description; -> gamelist."""
        import workbench_db
        import workbench_golden

        (self.roms / "gbc" / "GBC official" / "F").mkdir(parents=True)
        if main:
            self.write("gbc", main, b"main")
        (self.roms / "gbc" / "GBC official" / "Z").mkdir()
        self.write("gbc", "GBC official/Z/Zelda (USA).gbc", b"zelda")
        for name in other:
            self.write("gbc", f"GBC official/F/{name}", name.encode())
        workbench_db.integrate_subfolder(self.roms, "gbc/GBC official")
        workbench_db.scan_all(self.roms)
        video = self.repository.folder / "Donor Media" / "race.mp4"  # as enriched from a donor
        video.parent.mkdir()
        video.write_bytes(b"video")
        with workbench_db.Collection(self.roms) as collection:
            place = (collection._platform_id("gbc/GBC official", create=False), f"F/{other[0]}")
            changed = collection._db.execute("UPDATE game_info SET kind = 'game', name = 'F1', created = 0, "
                                             "description = 'Racing.' WHERE platform_id = ? AND rom = ?", place)
            self.assertEqual(changed.rowcount, 1)
            collection._db.execute("INSERT INTO media (platform_id, rom, category, path, origin) "
                                   "VALUES (?, ?, 'video', ?, 'donor')", (*place, str(video)))
            collection._db.commit()
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(outcome.errors, [])
        golden = self.repository.folder / "Golden Copy" / "gbc"
        self.assertTrue((golden / "Media" / "race.mp4").is_file())
        return (golden / "gamelist.xml").read_text(encoding="utf-8")

    def test_a_discarded_file_in_a_letter_folder_hands_over_its_media(self):
        """Merkliste 148: F1 Championship (Brazil) in GBC official/F lost to (Europe), and its video was gone."""
        text = self.letter_folder("F1 (USA).gbc", ["F1 (Brazil).gbc"])
        self.assertIn("<path>./F1 (USA).gbc</path>", text)
        self.assertIn("<video>./Media/race.mp4</video>", text)

    def test_the_same_file_in_a_letter_folder_hands_over_its_information(self):
        text = self.letter_folder("F1 (USA).gbc", ["F1 (USA).gbc"])
        self.assertIn("<video>./Media/race.mp4</video>", text)
        self.assertIn("<desc>Racing.</desc>", text)

    def test_a_choice_by_hand_for_a_file_in_a_letter_folder_stays(self):
        """Merkliste 149: k, x, n and e went to a folder "gbc/GBC official/F", which no platform is."""
        import workbench_db
        from rom_cleanup_workbench import Review

        self.letter_folder("F1 (USA).gbc", ["F1 (Brazil).gbc"])
        gbc = self.roms / "gbc"
        letters = gbc / "GBC official"

        def opened():
            return workbench_db.open_platform(self.roms, gbc, self.config)

        def entry_of(results, name, kept):
            return next((result, entry) for result in results
                        for entry in (result.keep if kept else result.marked) if entry.path.name == name)

        for name, kept in (("F1 (Brazil).gbc", False), ("Zelda (USA).gbc", True)):  # k, then x
            with self.subTest(name=name):
                results = opened()
                review = Review(results, self.config, directory=gbc, collection_root=self.roms)
                (review.demote if kept else review.promote)(*entry_of(results, name, kept))
                entry_of(opened(), name, not kept)  # still there after opening again
                results = opened()
                review = Review(results, self.config, directory=gbc, collection_root=self.roms)
                (review.promote if kept else review.demote)(*entry_of(results, name, not kept))
                entry_of(opened(), name, kept)  # and taken back

        race, zelda = letters / "F" / "F1 (Brazil).gbc", letters / "Z" / "Zelda (USA).gbc"
        self.assertTrue(workbench_db.edit_game(gbc, race, {"name": "Formula One"}))
        self.assertTrue(workbench_db.toggle_no_game(gbc, [zelda]))
        info = workbench_db.load_game_info(gbc)
        self.assertEqual(workbench_db.info_of(info, race)["name"], "Formula One")
        self.assertEqual(workbench_db.info_of(info, zelda)["kind"], "no_game")
        self.assertFalse(workbench_db.toggle_no_game(gbc, [zelda]))
        with workbench_db.Collection(self.roms) as collection:
            folders = [row[0] for row in collection._db.execute("SELECT folder FROM platforms")]
        self.assertFalse([folder for folder in folders if folder.endswith(("/F", "/Z"))])

    def test_the_kept_file_in_a_letter_folder_gets_the_media(self):
        text = self.letter_folder(None, ["F1 (Brazil).gbc", "F1 (USA).gbc"])
        self.assertIn("<path>./F1 (USA).gbc</path>", text)
        self.assertIn("<video>./Media/race.mp4</video>", text)

    def numbered_list(self):
        """pcengine with Featured Games numbered "003.Title" as on R36Ultra; returns build() -> the names there."""
        import workbench_db
        import workbench_golden

        (self.roms / "pcengine" / "Featured Games").mkdir(parents=True)
        self.write("pcengine", "Aero Blasters (USA).pce", b"own aero")
        self.write("pcengine", "Zipang (Japan).pce", b"zipang")
        for number, name in enumerate(("Violent Soldier (J)", "Aero Blasters (J)", "Aero Blasters (U)", "Klax (U)"), 1):
            self.write("pcengine", f"Featured Games/{number:03d}.{name}.pce",
                       b"own aero" if name == "Aero Blasters (U)" else name.encode())
        (self.roms / "pcengine" / "Featured Games" / "gamelist.xml").write_text(
            "<gameList><game><path>./004.Klax (U).pce</path><name>004.Klax (U)</name></game></gameList>",
            encoding="utf-8")
        workbench_db.integrate_subfolder(self.roms, "pcengine/Featured Games")
        golden = self.repository.folder / "Golden Copy" / "pcengine"

        def build():
            outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
            self.assertEqual(outcome.errors, [])
            return sorted(path.name for path in golden.iterdir() if path.suffix == ".pce")
        return build

    def golden_game(self, start):
        import workbench_golden

        return next(game for game in workbench_golden.golden_page(self.roms, "pcengine").games
                    if start in game.file)

    @mock.patch("workbench_golden.LIST_MINIMUM", 3)
    def test_a_list_number_with_a_point_goes_and_makes_no_double(self):
        """R36Ultra pcengine/Featured Games: "003.Aero Blasters (U).pce" was a game of its own, 30 games twice,
        and named "003.Aero Blasters (U).Aero Blasters (U).pce"."""
        self.assertEqual(self.numbered_list()(), ["Aero Blasters (USA).pce", "Klax (U).pce",
                                                  "Violent Soldier (J).pce", "Zipang (Japan).pce"])
        from workbench_golden import list_number_width, numbered_renames
        self.assertIsNone(list_number_width(["001.A.pce", "001.B.pce", "002.C.pce", "003.D.pce"]))  # 001 twice
        self.assertEqual(numbered_renames(["005.state.auto", "005.chd", "006.Klax.pce"],
                                          {"005.chd": "Speed", "006.Klax.pce": "Klax"}),
                         {"005.state.auto": "Speed.state.auto", "005.chd": "Speed.chd"})
        for name in ("1942.zip.cfg", "005.state.auto", "720.nv", "1942.zip"):  # a number and extensions
            self.assertIsNone(rf._FILE_NUMBER_RE.match(name), name)
        self.assertNotEqual(rf.game_key("1942.zip"), rf.game_key("1943.zip"))  # the games of 1942.zip.cfg

    @mock.patch("workbench_golden.LIST_MINIMUM", 3)
    def test_kept_list_numbers_belong_to_the_game(self):
        """Merkliste 146: the version the rules keep gets the number, whichever folder it comes from."""
        import workbench_db
        from workbench_numbers import keep_folder_numbers, keep_game_number, number_choice

        build = self.numbered_list()
        before = CollectionSnapshot(self.roms)
        plain = build()
        choice = number_choice(self.roms, self.golden_game("Aero"), self.config)
        self.assertEqual((choice.folder, choice.kept, choice.folder_kept, choice.count),
                         ("pcengine/Featured Games", False, False, 3))
        self.assertIsNone(number_choice(self.roms, self.golden_game("Zipang"), self.config))
        row = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}["pcengine"]
        self.assertEqual(row.golden, "current")
        keep_folder_numbers(self.roms, choice.folder, True)
        row = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}["pcengine"]
        self.assertEqual(row.golden, "outdated")
        names = build()
        self.assertEqual(names, ["001.Violent Soldier (J).pce", "003.Aero Blasters (USA).pce", "004.Klax (U).pce",
                                 "Zipang (Japan).pce"])  # the own version fills the place, no game twice
        text = (self.repository.folder / "Golden Copy" / "pcengine" / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<name>004.Klax (U)</name>", text)
        self.assertIn("<name>003.Aero Blasters", text)
        self.assertEqual(build(), names)  # stays so
        choice = number_choice(self.roms, self.golden_game("Aero"), self.config)
        self.assertEqual((choice.kept, choice.folder_kept), (True, True))
        keep_game_number(self.roms, choice, False)  # this one without
        self.assertEqual(build(), ["001.Violent Soldier (J).pce", "004.Klax (U).pce", "Aero Blasters (USA).pce",
                                   "Zipang (Japan).pce"])
        keep_folder_numbers(self.roms, "pcengine/Featured Games", False)
        self.assertEqual(build(), plain)
        keep_game_number(self.roms, number_choice(self.roms, self.golden_game("Klax"), self.config), True)
        self.assertEqual(build(), ["004.Klax (U).pce", "Aero Blasters (USA).pce", "Violent Soldier (J).pce",
                                   "Zipang (Japan).pce"])
        keep_game_number(self.roms, number_choice(self.roms, self.golden_game("Klax"), self.config), False)
        self.assertEqual(build(), plain)
        assert_collection_unchanged(self, before)

    @mock.patch("workbench_golden.LIST_MINIMUM", 3)
    def test_a_list_as_a_folder_of_its_own(self):
        """Merkliste 147: the games of Featured Games lie only there, in the version the rules keep; taken back, all
        is as before. A lock and a profile's choice follow the game, every export finds it."""
        import workbench_db
        import workbench_export
        import workbench_golden
        import workbench_profiles
        from workbench_numbers import apply_choice, choice_question, keep_folder_numbers, number_choice

        build = self.numbered_list()
        self.write("pcengine", "Aero Blasters (USA).srm", b"save")
        before = CollectionSnapshot(self.roms)
        plain = build()
        golden = self.repository.folder / "Golden Copy" / "pcengine"
        contents = lambda: {path.name: path.read_bytes() for path in golden.iterdir() if path.is_file()}  # noqa: E731
        first = contents()
        aero = self.golden_game("Aero")
        workbench_golden.lock_game(self.roms, self.golden_game("Klax"), True)
        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("P", "batocera", by_hand={aero.path: True}))
        choice = number_choice(self.roms, aero, self.config)
        self.assertEqual(choice.lists, [("pcengine/Featured Games", False)])
        text, buttons = choice_question(aero, choice)
        self.assertIn("save games there stay in the old place", text)
        answer = next(value for label, value in buttons if label == "Own folder “Featured Games”")
        self.assertIn("a folder of its own", apply_choice(self.roms, aero, choice, answer))
        row = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}["pcengine"]
        self.assertEqual(row.golden, "outdated")
        self.assertEqual(build(), ["Zipang (Japan).pce"])
        featured = golden / "Featured Games"
        self.assertEqual(sorted(path.name for path in featured.iterdir()),
                         ["Aero Blasters (USA).pce", "Aero Blasters (USA).srm", "Klax (U).pce", "Violent Soldier (J).pce"])
        self.assertIn("<path>./Featured Games/Klax (U).pce</path>", (golden / "gamelist.xml").read_text(encoding="utf-8"))
        games = {game.file: game for game in workbench_golden.golden_page(self.roms, "pcengine").games}
        self.assertEqual(len(games), 4)
        self.assertTrue(games["Featured Games/Klax (U).pce"].locked)
        rows = {row.folder: row.games for row in workbench_golden.golden_overview(self.roms)}
        self.assertEqual(rows["pcengine"], 4)
        profile = workbench_profiles.load_profiles(self.roms)[0]
        self.assertEqual(profile.by_hand, {"pcengine/Featured Games/Aero Blasters (USA).pce": True})

        for backend, places in (("batocera", "Featured Games/Aero Blasters (USA).pce"),
                                ("anbernic_android", "Featured Games/Aero Blasters (USA).pce"),
                                ("muos", "Featured Games/Aero Blasters (USA).pce"),
                                ("anbernic_linux", "Aero Blasters (USA).pce"), ("onion", "Aero Blasters (USA).pce")):
            plan = workbench_export.export_plan(self.roms, backend, self.config)
            names = next(platform.names for platform in plan.platforms if platform.folder == "pcengine")
            self.assertEqual(names["Featured Games/Aero Blasters (USA).pce"], places, backend)
            self.assertEqual(len(names), 3, backend)  # Klax is locked, the save game stays out
            self.assertEqual(plan.foreign_subfolders, {}, backend)

        keep_folder_numbers(self.roms, "pcengine/Featured Games", True)
        self.assertEqual(build(), ["Zipang (Japan).pce"])
        self.assertEqual(sorted(path.name for path in featured.glob("*.pce")),
                         ["001.Violent Soldier (J).pce", "003.Aero Blasters (USA).pce", "004.Klax (U).pce"])
        keep_folder_numbers(self.roms, "pcengine/Featured Games", False)
        choice = number_choice(self.roms, self.golden_game("Aero"), self.config)
        self.assertEqual(choice.lists, [("pcengine/Featured Games", True)])
        apply_choice(self.roms, aero, choice, answer)
        self.assertEqual(build(), plain)
        self.assertFalse(featured.exists())
        self.assertEqual(contents(), first)  # the gamelist.xml too
        assert_collection_unchanged(self, before)
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.locked_games(), {"pcengine/Klax (U).pce"})

    @mock.patch("workbench_golden.LIST_MINIMUM", 3)
    def test_media_of_a_game_in_a_folder_of_its_own(self):
        """Merkliste 147: ES-DE looks for the media of a subfolder in a subfolder of the same name, muOS and
        Anbernic by the file's name alone; a disc takes its tracks along."""
        import workbench_db
        import workbench_export
        import workbench_golden
        from workbench_numbers import keep_own_subfolder

        folder = self.roms / "psx" / "Best"
        folder.mkdir(parents=True)
        for name in ("Alpha", "Beta"):
            self.write("psx", f"Best/{name} (USA).cue", f'FILE "{name} (USA) (Track 1).bin" BINARY\n'.encode())
            self.write("psx", f"Best/{name} (USA) (Track 1).bin", name.encode())
        (folder / "a.png").write_bytes(b"\x89PNG")
        (folder / "gamelist.xml").write_text("<gameList><game><path>./Alpha (USA).cue</path><name>Alpha</name>"
                                             "<image>./a.png</image></game></gameList>", encoding="utf-8")
        self.write("psx", "Other (USA).cue", b'FILE "Other (USA).bin" BINARY\n')
        self.write("psx", "Other (USA).bin", b"other")
        workbench_db.integrate_subfolder(self.roms, "psx/Best")
        keep_own_subfolder(self.roms, "psx/Best", True)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(outcome.errors, [])
        golden = self.repository.folder / "Golden Copy" / "psx"
        self.assertEqual(sorted(path.relative_to(golden).as_posix() for path in golden.rglob("*") if path.is_file()),
                         ["Best/Alpha (USA) (Track 1).bin", "Best/Alpha (USA).cue", "Best/Beta (USA) (Track 1).bin",
                          "Best/Beta (USA).cue", "Media/a.png", "Other (USA).bin", "Other (USA).cue", "gamelist.xml"])

        def picture(backend):
            plan = workbench_export.export_plan(self.roms, backend, self.config)
            platform = next(platform for platform in plan.platforms if platform.folder == "psx")
            return [target.as_posix() for _source, target, _convert in platform.media]

        self.assertTrue(picture("anbernic_android")[0].endswith("/psx/covers/Best/Alpha (USA).png")
                        or "/Best/Alpha (USA).png" in picture("anbernic_android")[0], picture("anbernic_android"))
        self.assertTrue(picture("muos")[0].endswith("/box/Alpha (USA).png"), picture("muos"))
        self.assertTrue(picture("anbernic_linux")[0].endswith("/Imgs/Alpha (USA).png"), picture("anbernic_linux"))

    @mock.patch("workbench_golden.LIST_MINIMUM", 3)
    def test_the_number_key_in_the_window(self):
        build = self.numbered_list()
        build()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.open_golden()
        window.golden_panel.tree.selection_set("pcengine")
        window.golden_panel.open()
        panel = window.info_panel
        panel.tree.selection_set("pcengine/Klax (U).pce")
        with mock.patch.object(window, "ask", return_value="folder") as ask:
            panel.number()
        self.assertIn("(3 games with a number)", ask.call_args.args[2])
        self.assertIn("have their list numbers from the next F12 on", window.status.get())
        self.assertIn("004.Klax (U).pce", build())
        game = panel.games["pcengine/Zipang (Japan).pce"]
        with mock.patch.object(panel, "selected", return_value=game):
            panel.number()
        self.assertIn("no file of this game has a list number", window.status.get())
        from workbench_golden import golden_game_blocks
        self.assertIn(("note", "e edits the information."), golden_game_blocks(game)[2])  # Merkliste 145

    def test_a_subfolder_of_a_merged_platform_names_its_platform(self):
        """Merkliste 49: sfc goes into snes; sfc/Featured Games and snes/Featured Games both stand under snes."""
        import workbench_db

        for folder in ("sfc/Featured Games", "snes/Featured Games"):
            (self.roms / folder).mkdir(parents=True)
            for name in ("Axelay (USA).sfc", "Contra III (USA).sfc"):
                (self.roms / folder / name).write_bytes(folder.encode() + name.encode())
        self.write("sfc", "F-Zero (Japan).sfc", b"fz")
        self.write("snes", "Mario (USA).sfc", b"m")
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(rows["sfc"].merged_into, "snes")
        self.assertEqual(workbench_db.subfolder_label(rows["sfc/Featured Games"]),
                         "sfc/Featured Games  (not integrated)")
        self.assertEqual(workbench_db.subfolder_label(rows["snes/Featured Games"]), "Featured Games  (not integrated)")
        self.assertEqual(workbench_db.integrate_subfolder(self.roms, "sfc/Featured Games"), "snes")
        self.assertEqual(workbench_db.integrate_subfolder(self.roms, "snes/Featured Games"), "snes")
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(workbench_db.subfolder_label(rows["sfc/Featured Games"]), "sfc/Featured Games  → snes")
        self.assertEqual(workbench_db.subfolder_label(rows["snes/Featured Games"]), "Featured Games  → snes")

    def test_an_emulator_subfolder_goes_in_by_itself_only_with_roms(self):
        (self.roms / "famicom" / "fbneo").mkdir()
        self.write("famicom", "fbneo/Gradius (Japan).nes", b"gradius")
        self.write("famicom", "fbneo/Twinbee (Japan).nes", b"twinbee")
        (self.roms / "famicom" / "fba").mkdir()
        self.write("famicom", "fba/aburner.fs", b"FB1 FS1" * 300)  # only save states and NVRAM: stays out
        self.write("famicom", "fba/sf2.nv", b"nvram" * 300)
        rows = self.rows()
        self.assertEqual(rows["famicom/fbneo"].merged_into, "famicom")  # Merkliste 58
        self.assertFalse(getattr(rows.get("famicom/fba"), "merged_into", None))
        self.assertIsNone(rows["famicom/top100"].merged_into)  # any other name stays the user's decision

    def test_enter_on_a_subfolder_not_integrated_shows_what_it_holds(self):
        import rom_cleanup_workbench_window as wm
        import workbench_db

        self.write("famicom", "# PT-BR #/Contra (Japan).nes", b"other")  # the platform has this name
        text = workbench_db.subfolder_contents(self.roms, "famicom/# PT-BR #")
        self.assertIn("famicom/# PT-BR # is not integrated and not scanned: 3 game file(s), 1 of them already in "
                      "famicom", text)
        self.assertIn("✓ Contra (Japan).nes", text)
        self.assertIn("   Abadox (U) (PT-BR).nes", text)
        self.assertIn("... and 1 more", workbench_db.subfolder_contents(self.roms, "famicom/# PT-BR #", limit=2))
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("famicom/top100")
        with mock.patch.object(wm.messagebox, "showinfo") as info:
            window.overview_panel.open()
        self.assertIn("001 - Super Mario Bros. 3 (USA).nes", info.call_args.args[1])
        self.assertIsNotNone(window.overview_panel)  # nothing opened, nothing integrated
        self.assertIsNone(self.rows()["famicom/top100"].merged_into)

    def test_a_folder_left_out_with_n_is_yellow_and_italic_in_the_window(self):
        import workbench_db

        workbench_db.toggle_no_games(self.roms, "famicom", self.config)
        workbench_db.toggle_no_games(self.roms, "famicom", self.config)  # second n: left out
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.hide_empty.set(False)
        window.overview_panel._fill()
        self.assertEqual(self.rows()["famicom"].state, "omitted")
        self.assertIn("left_out", window.overview_panel.tree.item("famicom", "tags"))  # Merkliste 73

    def test_j_in_the_window_on_a_subfolder(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        self.assertEqual(panel.tree.parent("famicom/top100"), "famicom")
        self.assertEqual(panel.tree.item("famicom/top100", "text"), "top100  (not integrated)")
        self.assertIn("left_out", panel.tree.item("famicom/top100", "tags"))  # yellow and italic
        panel.tree.selection_set("famicom/top100")
        window._merge_key()
        self.finish(window)
        self.assertEqual(window.status.get(), "famicom/top100 goes into famicom: its games are analysed with it and "
                                              "reach the golden copy. j takes it back.")
        self.assertEqual(window.overview_panel.tree.item("famicom/top100", "text"), "top100  → famicom")
        self.assertNotIn("left_out", window.overview_panel.tree.item("famicom/top100", "tags"))
        window.overview_panel.tree.selection_set("famicom/top100")
        window._system_key()
        self.assertIn("is a collection subfolder", window.status.get())
class CollectionSubfolderTerminalTests(OverviewTerminalBase):

    async def test_enter_in_the_terminal_on_a_subfolder_not_integrated_shows_what_it_holds(self):
        sub = self.roms / "nes" / "top100"
        sub.mkdir()
        for number, name in enumerate(["A (USA)", "B (USA)", "C (USA)"], 1):
            (sub / f"{number:03d} - {name}.nes").write_bytes(name.encode())
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("nes/top100"))
            await pilot.press("enter")
            await pilot.pause()
            self.assertTrue(app.question_open())
            self.assertIn("001 - A (USA).nes", str(app.screen.query_one("#question-text").render()))

    async def test_a_folder_left_out_with_n_is_yellow_and_italic_in_the_terminal(self):
        import workbench_db

        for _ in range(2):  # the second n: left out (Merkliste 73)
            workbench_db.toggle_no_games(self.roms, "nes", self.config)
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            from textual.widgets import Checkbox

            app.screen.query_one("#overview-hide", Checkbox).value = False
            await self.settle(app, pilot)
            cell = app.screen.query_one("#overview-table").get_row("nes")[0]
            self.assertTrue(any("italic" in str(span.style) for span in cell.spans))

    async def test_j_in_the_terminal_on_a_subfolder(self):
        sub = self.roms / "nes" / "top100"
        sub.mkdir()
        for number, name in enumerate(["A (USA)", "B (USA)", "C (USA)"], 1):
            (sub / f"{number:03d} - {name}.nes").write_bytes(name.encode())
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            self.assertEqual(self.overview_rows(app)["nes/top100"][0], "top100  (not integrated)")
            table = app.screen.query_one("#overview-table")
            cell = table.get_row("nes/top100")[0]  # yellow and italic (Merkliste 56)
            self.assertTrue(any("italic" in str(span.style) for span in cell.spans))
            table.move_cursor(row=table.get_row_index("nes/top100"))
            await pilot.press("j")
            await self.settle(app, pilot)
            self.assertEqual(self.overview_rows(app)["nes/top100"][0], "top100  → nes")
class GameRepositoryTests(unittest.TestCase):
    """Step 1 of the golden copy: the database lives in the game repository, the collection is only read."""

    def setUp(self):
        import workbench_db

        translations.set_language("en")
        self.addCleanup(translations.set_language, "en")
        self.addCleanup(workbench_db.forget_repositories)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.roms = self.temp / "roms"
        for platform, names in {"nes": {"Title (USA).nes": b"u", "Title (Japan).nes": b"j"},
                                "snes": {"Game (USA).sfc": b"g"}}.items():
            (self.roms / platform).mkdir(parents=True)
            for name, content in names.items():
                (self.roms / platform / name).write_bytes(content)
        self.config = rules_config()

    def test_originals_inside_the_repository_are_named_relative(self):
        import workbench_db

        repository_folder = self.temp / "Game-Repository"
        originals = repository_folder / "Originals"
        originals.parent.mkdir()
        self.roms.rename(originals)
        repository, taken_over = workbench_db.create_repository(repository_folder, originals)
        self.assertFalse(taken_over)
        self.assertEqual(json.loads((repository_folder / "Database" / "repository.json").read_text(encoding="utf-8")),
                         {"originals": "Originals", "name": "Game-Repository", "system": workbench_db.this_system()})
        workbench_db.forget_repositories()  # found again from the folder around it
        self.assertEqual(workbench_db.repository_of(originals).folder, repository_folder)
        self.assertEqual(workbench_db.collection_root(originals / "nes"), originals)
        self.assertEqual(workbench_db.start_folder(originals / "nes"), repository_folder)
        self.assertEqual(workbench_db.originals_of(repository_folder), repository.originals)
        self.assertEqual(workbench_db.proposed_repository(originals), repository_folder)
        self.assertFalse(workbench_db.is_collection(repository_folder))  # the repository is no roms folder
        with workbench_db.Collection(originals) as collection:
            self.assertEqual([path.name for path in collection.platform_folders()], ["nes", "snes"])

    def test_a_collection_elsewhere_is_named_by_its_full_path(self):
        import workbench_db

        repository_folder = self.temp / "elsewhere" / "Repo"
        before = CollectionSnapshot(self.roms)
        workbench_db.create_repository(repository_folder, self.roms)
        reference = json.loads((repository_folder / "Database" / "repository.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(reference["originals"]), self.roms.absolute())
        workbench_db.scan_all(self.roms)
        assert_collection_unchanged(self, before)
        self.assertTrue((repository_folder / "Database" / "rom_cleanup_workbench.sqlite").is_file())
        workbench_db.forget_repositories()  # a new program start: only opening the repository makes it known
        self.assertIsNone(workbench_db.repository_of(self.roms))
        self.assertEqual(workbench_db.originals_of(repository_folder), self.roms.absolute())
        self.assertEqual(workbench_db.repository_of(self.roms).folder, repository_folder)

    def test_a_roms_folder_without_repository_is_refused_and_left_alone(self):
        import workbench_db

        before = CollectionSnapshot(self.roms)
        with self.assertRaises(workbench_db.NoRepository) as raised:
            workbench_db.Collection(self.roms)
        self.assertIn("has no game repository yet", str(raised.exception))
        with self.assertRaises(ValueError):
            workbench_db.scan_all(self.roms)
        self.assertIsNone(workbench_db.collection_root(self.roms / "nes"))
        self.assertTrue(workbench_db.is_collection(self.roms))
        self.assertIsNone(workbench_db.originals_of(self.roms))
        assert_collection_unchanged(self, before)

    def test_impossible_repositories_are_refused(self):
        import workbench_db

        with self.assertRaises(ValueError) as raised:
            workbench_db.create_repository(self.roms / "Repo", self.roms)
        self.assertIn("cannot lie inside the collection", str(raised.exception))
        with self.assertRaises(ValueError):
            workbench_db.create_repository(self.roms, self.roms)
        with self.assertRaises(ValueError) as raised:
            workbench_db.create_repository(self.temp / "Repo", self.temp / "gone")
        self.assertIn("does not exist", str(raised.exception))
        (self.temp / "other").mkdir()
        workbench_db.create_repository(self.temp / "Repo", self.roms)
        workbench_db.create_repository(self.temp / "Repo", self.roms)  # the same once more: fine
        with self.assertRaises(ValueError) as raised:
            workbench_db.create_repository(self.temp / "Repo", self.temp / "other")
        self.assertIn("is already the game repository of", str(raised.exception))
        self.assertFalse((self.roms / "Repo").exists())

    def test_the_proposal_lies_next_to_the_collection(self):
        import workbench_db

        self.assertEqual(workbench_db.proposed_repository(self.roms), self.temp / "Game-Repository")
        (self.temp / "Game-Repository").mkdir()  # taken by something else
        self.assertEqual(workbench_db.proposed_repository(self.roms), self.temp / "Game-Repository roms")

    def old_database(self) -> Path:
        """A collection as version 0.24 left it: the database in the hidden folder of the roms folder."""
        import workbench_db

        workbench_db.create_repository(self.temp / "made-by-0.24", self.roms)
        workbench_db.scan_all(self.roms)
        results = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        review = rf.Review(results, self.config, collection_root=self.roms, directory=self.roms / "nes")
        review.promote(results[0], results[0].marked[0])
        workbench_db.edit_game(self.roms / "nes", "Title (USA).nes", {"name": "Title", "developer": "Someone"})
        self.rows_of_0_24 = workbench_db.overview(self.roms, self.config)
        old = self.roms / ".rom_cleanup_workbench"
        old.mkdir()
        import shutil

        shutil.copyfile(self.temp / "made-by-0.24" / "Database" / "rom_cleanup_workbench.sqlite",
                        old / "rom_cleanup_workbench.sqlite")
        shutil.rmtree(self.temp / "made-by-0.24")
        workbench_db.forget_repositories()
        return old / "rom_cleanup_workbench.sqlite"

    @staticmethod
    def dump(path: Path) -> list[str]:
        import sqlite3

        with contextlib.closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as db:
            return list(db.iterdump())

    def test_a_database_of_version_0_24_is_copied_whole_and_left_where_it_was(self):
        import workbench_db

        old = self.old_database()
        before, old_dump = CollectionSnapshot(self.roms), self.dump(old)
        self.assertTrue(workbench_db.is_collection(self.roms))
        repository, taken_over = workbench_db.create_repository(self.temp / "Game-Repository", self.roms)
        self.assertTrue(taken_over)
        self.assertEqual(self.dump(repository.database / "rom_cleanup_workbench.sqlite"), old_dump)
        self.assertEqual(workbench_db.overview(self.roms, self.config), self.rows_of_0_24)
        self.assertEqual({row.folder: row.state for row in self.rows_of_0_24}, {"nes": "current", "snes": "current"})
        info = workbench_db.load_game_info(self.roms / "nes")
        self.assertEqual(info["Title (USA).nes"]["developer"], "Someone")
        assert_collection_unchanged(self, before)
        _again, taken_over = workbench_db.create_repository(self.temp / "Game-Repository", self.roms)
        self.assertFalse(taken_over)  # the copy is never replaced

    def test_scan_all_on_the_command_line_takes_the_repository_or_its_roms_folder(self):
        import workbench_db

        error, output = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(error), contextlib.redirect_stdout(output):
            self.assertEqual(rf.main([str(self.roms), "--scan-all"]), 1)
        self.assertIn("has no game repository yet", error.getvalue())
        self.assertFalse((self.roms / ".rom_cleanup_workbench").exists())
        workbench_db.create_repository(self.temp / "Repo", self.roms)
        workbench_db.forget_repositories()
        for folder in (self.temp / "Repo", self.roms):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(rf.main([str(folder), "--scan-all"]), 0)
            self.assertIn("2 platform(s) scanned", output.getvalue())

    def other_system_repository(self, noted: bool) -> tuple[Path, str]:
        """A game repository as the other operating system leaves it: with its system noted, or (older)
        only with the path of its collection; returns it and its repository.json as written."""
        import workbench_db

        other = workbench_db.LINUX if workbench_db.this_system() == workbench_db.WINDOWS else workbench_db.WINDOWS
        import shutil

        folder = self.temp / f"Game-Repository {'noted' if noted else 'by path'}"
        (folder / "Database").mkdir(parents=True)
        shutil.copytree(self.roms, folder / "Originals")
        data = {"originals": "/volume1/Spiele/BUDZ71" if other == workbench_db.LINUX else "O:\\Spiele\\BUDZ71",
                "name": "Elsewhere"}
        if noted:
            data = {"originals": "Originals", "name": "Elsewhere", "system": other}
        text = json.dumps(data)
        (folder / "Database" / "repository.json").write_text(text, encoding="utf-8")
        return folder, text

    def test_a_repository_of_the_other_system_is_refused_and_left_alone(self):
        import workbench_db

        system = "Linux" if workbench_db.this_system() == workbench_db.WINDOWS else "Windows"
        for noted in (True, False):
            with self.subTest(noted=noted):
                folder, text = self.other_system_repository(noted)
                self.assertIsNone(workbench_db.read_repository(folder))
                self.assertFalse(workbench_db.is_collection(folder))  # no question to create one
                for chosen in (folder, folder / "Originals", folder / "Originals" / "nes"):
                    message = workbench_db.other_system_message(chosen)
                    self.assertIn(f"{folder} is a game repository created under {system}", message)
                with self.assertRaises(ValueError) as refused:
                    workbench_db.create_repository(folder, folder / "Originals")
                self.assertIn("created under", str(refused.exception))
                self.assertEqual((folder / "Database" / "repository.json").read_text(encoding="utf-8"), text)
                error = io.StringIO()
                with contextlib.redirect_stderr(error), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(rf.main([str(folder), "--scan-all"]), 1)
                self.assertIn("stays on the operating system it was created on", error.getvalue())
                self.assertFalse((folder / "Database" / "rom_cleanup_workbench.sqlite").exists())

    def test_a_repository_of_this_system_or_with_a_relative_collection_opens(self):
        import workbench_db

        folder = self.temp / "Game-Repository"
        (folder / "Database").mkdir(parents=True)
        self.roms.rename(folder / "Originals")
        for data in ({"originals": "Originals"}, {"originals": "Originals", "system": workbench_db.this_system()},
                     {"originals": str((folder / "Originals").absolute())}):
            with self.subTest(data=data):
                (folder / "Database" / "repository.json").write_text(json.dumps(data), encoding="utf-8")
                self.assertIsNotNone(workbench_db.read_repository(folder))
                self.assertIsNone(workbench_db.other_system_message(folder))


class GameRepositoryWindowTests(OverviewWindowBase):
    """Step 1 in the window: a roms folder without a game repository asks for one."""

    def setUp(self):
        super().setUp()
        import workbench_db

        self.fill()
        self.plain = self.roms.parent / "plain"  # a second collection, without a game repository
        (self.plain / "gb").mkdir(parents=True)
        (self.plain / "gb" / "Clear (USA).gb").write_bytes(b"c")
        self.addCleanup(workbench_db.forget_repositories)

    def test_the_repository_opens_the_overview_and_names_both_folders(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms.parent)  # the game repository around roms
        self.assertIsNotNone(window.overview_panel)
        self.assertEqual(window.collection_root, self.roms)
        self.assertEqual(window.folder.get(), f"Game repository: {self.roms.parent}   Collection: {self.roms}")
        settings = json.loads((self.roms.parent / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["last_collection"], str(self.roms.parent))

    def test_a_roms_folder_without_repository_gets_one_next_to_it(self):
        window = self.make_window(self.roms)
        before = CollectionSnapshot(self.plain)
        with mock.patch.object(window, "ask", side_effect=["create", (True, " Retro ")]) as ask:
            window.open_folder(self.plain)
        question, name = ask.call_args_list
        self.assertIn("has no game repository yet", question.args[2])
        self.assertIn(str(self.roms.parent / "Game-Repository"), question.args[2])
        self.assertIn("Name of the game repository", name.args[2])
        self.assertEqual(name.kwargs["text"], "plain")  # proposed from the roms folder
        description = json.loads((self.roms.parent / "Game-Repository" / "Database" / "repository.json")
                                 .read_text(encoding="utf-8"))
        self.assertEqual(description["name"], "Retro")
        self.assertEqual(window.collection_root, self.plain)
        self.assertIsNotNone(window.overview_panel)
        self.assertIn("Game repository created", window.status.get())
        assert_collection_unchanged(self, before)

    def test_cancel_creates_nothing_and_elsewhere_lets_choose(self):
        window = self.make_window(self.roms)
        with mock.patch.object(window, "ask", return_value=None):
            window.open_folder(self.plain)
        self.assertFalse((self.roms.parent / "Game-Repository").exists())
        self.assertIsNone(window.overview_panel)
        with mock.patch.object(window, "ask", side_effect=["create", (False, "x")]):
            window.open_folder(self.plain)  # no name: nothing either
        self.assertFalse((self.roms.parent / "Game-Repository").exists())
        with mock.patch.object(window, "ask", side_effect=["elsewhere", (True, "Mine")]):
            window.open_folder(self.plain)
        self.assertIsNotNone(window.folder_panel)
        self.assertIn("Choose the folder for the game repository", window.status.get())
        (self.roms.parent / "mine").mkdir()
        window.folder_chosen(self.roms.parent / "mine")
        self.assertTrue((self.roms.parent / "mine" / "Database" / "repository.json").is_file())
        self.assertEqual(window.collection_root, self.plain)

    def test_an_old_database_is_taken_over_with_a_note(self):
        old = self.plain / ".rom_cleanup_workbench"
        old.mkdir()
        import shutil
        import workbench_db

        workbench_db.scan_all(self.roms)
        shutil.copyfile(self.repository.database / "rom_cleanup_workbench.sqlite", old / "rom_cleanup_workbench.sqlite")
        window = self.make_window(self.roms)
        with mock.patch.object(window, "ask", side_effect=["create", (True, "Plain")]), \
                mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window.open_folder(self.plain)
        self.assertIn("was copied into", info.call_args.args[1])
        self.assertIn("may be deleted", info.call_args.args[1])
        self.assertTrue(old.is_dir())

    def test_a_repository_of_the_other_system_is_refused_without_a_question(self):
        import workbench_db

        other = workbench_db.LINUX if workbench_db.this_system() == workbench_db.WINDOWS else workbench_db.WINDOWS
        description = self.repository.database / "repository.json"
        text = json.dumps({"originals": "roms", "system": other})
        description.write_text(text, encoding="utf-8")
        workbench_db.forget_repositories()
        window = self.make_window(self.roms)
        with mock.patch.object(window, "ask", side_effect=AssertionError("asked")), \
                mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
            window.open_folder(self.repository.folder)
        self.assertIn("created under", error.call_args.args[1])
        self.assertIsNone(window.overview_panel)
        self.assertEqual(description.read_text(encoding="utf-8"), text)


class ScanInOverviewTests(OverviewWindowBase):
    """r in the overview scans the highlighted platform there; Enter opens it."""

    def test_r_scans_the_platform_and_stays_in_the_overview(self):
        import workbench_db

        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("snes")
        with mock.patch.object(workbench_db, "scan_platform", wraps=workbench_db.scan_platform) as scanned:
            window.reanalyze()
            deadline = time.monotonic() + 10
            while window._batch is not None and time.monotonic() < deadline:
                window.root.update()
                time.sleep(0.01)
        self.assertEqual([call.args[1].name for call in scanned.call_args_list], ["snes"])  # only that one
        self.assertIsNotNone(window.overview_panel)
        self.assertIsNone(window.review)
        self.assertEqual(window.overview_panel.selected(), "snes")
        self.assertEqual(window.overview_panel.rows["snes"].state, "current")
        self.assertEqual(window.overview_panel.rows["nes"].state, "not_scanned")

    def test_only_scans_the_folders_analysed_together(self):
        import workbench_db

        self.fill()
        (self.roms / "famicom").mkdir()
        self.write("famicom", "Contra (Japan).nes", b"contra")
        with workbench_db.Collection(self.roms) as collection:
            collection.plan_merge("famicom", "nes")
        finished = workbench_db.scan_all(self.roms, only="famicom")
        self.assertEqual([key for key, _files, _read in finished], ["nes", "famicom"])


class GoldenButtonTests(OverviewWindowBase):
    """The overview updates the golden copy; its page exports it (Merkliste 167)."""

    def test_the_overview_updates_and_the_page_exports(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        texts = [button.cget("text") for button in panel.buttons]
        self.assertEqual(texts[-2:], ["View golden copy (g)", "Update golden copy... (F12)"])
        self.assertNotIn("Export...", texts)
        window.open_golden()
        with mock.patch.object(window, "ask", side_effect=AssertionError("asked")):
            window._export_key()  # there is none yet: says why
        self.assertIn("There is no golden copy in", window.status.get())
        self.assertIn("Export...", [button.cget("text") for button in window.golden_panel.controls[1:]])


class GoldenButtonTerminalTests(OverviewTerminalBase):
    async def test_the_overview_has_no_export(self):
        from textual.widgets import Button

        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            labels = [str(button.label) for button in app.screen.query(Button)]
            self.assertIn("Update golden copy... (F12)", labels)
            self.assertNotIn("Export...", labels)
            self.assertNotIn("Deep Scan", labels)


class ScanInOverviewTerminalTests(OverviewTerminalBase):
    async def test_r_scans_the_platform_and_stays_in_the_overview(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            screen = app.screen
            screen.select_after = None
            table = screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("snes"))
            await pilot.press("r")
            for _ in range(100):
                await self.settle(app, pilot)
                if app._batch is None:
                    break
            self.assertTrue(app.overview_open())
            self.assertEqual(app.screen.selected(), "snes")
            self.assertEqual(app.screen.rows["snes"].state, "current")


class CaseTwinsTests(OverviewWindowBase):
    """Folders that differ only in case (mame and MAME): Windows mixes them up on a network drive."""

    def test_case_twins_are_found(self):
        import workbench_db

        twins = workbench_db.case_twins(["MAME", "mame", "nes", "fbneo", "FBNEO", "snes"])
        self.assertEqual(twins, [["fbneo", "FBNEO"], ["mame", "MAME"]])
        self.assertEqual(workbench_db.twins_text(twins), "fbneo / FBNEO, mame / MAME")
        self.assertEqual(workbench_db.case_twins(["nes", "snes"]), [])

    def test_files_in_another_spelling_are_named_too(self):
        import workbench_db

        rows = [workbench_db.OverviewRow("nes", "current", file_twins=[["Qix (USA).zip", "QIX (USA).zip"]]),
                workbench_db.OverviewRow("snes", "current")]
        message = workbench_db.case_hint(rows)
        self.assertIn("These files differ only in upper and lower case: nes: Qix (USA).zip / QIX (USA).zip.",
                      message)
        self.assertNotIn("These folders", message)
        rows[1].file_twins = [[f"Game {number}.sfc", f"GAME {number}.sfc"] for number in range(10)]
        self.assertIn("and 3 more", workbench_db.case_hint(rows))
        self.assertIsNone(workbench_db.case_hint([workbench_db.OverviewRow("nes", "current")]))

    def test_a_scan_takes_size_and_time_from_the_listing(self):
        """On Windows a call by name finds either of two files that differ only in case: the scan must use
        the listing, as the state of the overview does, or the platform stays changed after every scan."""
        import workbench_db

        self.fill()
        workbench_db.scan_all(self.roms)
        (self.roms / "nes" / "New (USA).nes").write_bytes(b"new")
        original = Path.stat

        def by_name(path, *args, **kwargs):  # a game file asked by its name
            if path.suffix == ".nes":
                raise AssertionError(f"asked by name: {path.name}")
            return original(path, *args, **kwargs)

        with mock.patch.object(Path, "stat", by_name):
            workbench_db.scan_all(self.roms)  # quick: the new file is read, the others kept
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.state(self.roms / "nes"), "current")
        with mock.patch.object(Path, "stat", by_name):
            workbench_db.scan_all(self.roms, full=True)

    def test_the_golden_copy_gives_a_name_in_another_spelling_a_name_of_its_own(self):
        """QIX and Qix in one folder (possible on Linux): Windows and SD cards cannot hold both names."""
        import workbench_golden

        self.write("nes", "Qix (USA).nes", b"one")
        twin = self.roms.parent / "elsewhere" / "QIX (USA).nes"  # stands for the twin Windows cannot make
        twin.parent.mkdir()
        twin.write_bytes(b"two")
        taken = {"nes/qix (usa).nes": ("nes", twin)}
        names = workbench_golden._platform_jobs(self.roms, "nes", [], "nes", taken, {})
        self.assertEqual(names["Qix (USA).nes"], "Qix (USA) [2].nes")
        twin.write_bytes(b"one")  # the very same content: one is enough
        taken = {"nes/qix (usa).nes": ("nes", twin)}
        jobs = {}
        names = workbench_golden._platform_jobs(self.roms, "nes", [], "nes", taken, jobs)
        self.assertEqual(names["Qix (USA).nes"], "Qix (USA).nes")
        self.assertNotIn("nes/Qix (USA).nes", jobs)

    def test_no_hint_outside_windows(self):
        import workbench_db

        rows = [workbench_db.OverviewRow("mame", "current", file_twins=[["a.zip", "A.zip"]]),
                workbench_db.OverviewRow("MAME", "current")]
        self.assertIsNotNone(workbench_db.case_hint(rows))
        with mock.patch.object(sys, "platform", "linux"):
            self.assertIsNone(workbench_db.case_hint(rows))

    def test_the_overview_points_them_out_once(self):
        self.fill()
        window = self.make_window(self.roms)
        with mock.patch("workbench_db.case_twins", return_value=[["mame", "MAME"]]), \
                mock.patch("rom_cleanup_workbench_window.messagebox.showwarning") as warning:
            window.open_folder(self.roms)
            window.show_overview()
        warning.assert_called_once()
        self.assertEqual(warning.call_args.args[0], "Folders in another spelling")
        self.assertIn("mame / MAME", warning.call_args.args[1])
        self.assertIn("Rename one of them on the NAS", warning.call_args.args[1])


class CaseTwinsTerminalTests(OverviewTerminalBase):
    async def test_the_overview_points_them_out_once(self):
        app = self.app(self.roms)
        with mock.patch("workbench_db.case_twins", return_value=[["mame", "MAME"]]):
            async with app.run_test(size=(140, 30)) as pilot:
                await self.settle(app, pilot)
                self.assertIn("mame / MAME", app.screen.message)
                app.screen.dismiss(True)
                await self.settle(app, pilot)
                self.assertTrue(app.overview_open())
                app._hint_case_twins([])  # the same game repository: not again
                await self.settle(app, pilot)
                self.assertTrue(app.overview_open())


class RepositorySwitchTests(OverviewWindowBase):
    """f in the overview: with two or more known game repositories a small menu offers them by name."""

    def setUp(self):
        super().setUp()
        import workbench_db

        self.fill()
        self.plain = self.roms.parent / "plain"
        (self.plain / "gb").mkdir(parents=True)
        (self.plain / "gb" / "Clear (USA).gb").write_bytes(b"c")
        self.second, _taken_over = workbench_db.create_repository(self.roms.parent / "Second", self.plain, "Handhelds")
        self.addCleanup(workbench_db.forget_repositories)

    def test_the_name_is_stored_and_shown(self):
        import workbench_db

        self.assertEqual(self.second.name, "Handhelds")
        workbench_db.forget_repositories()
        self.assertEqual(workbench_db.read_repository(self.second.folder).name, "Handhelds")
        self.assertEqual(self.repository.name, self.repository.folder.name)  # without a name: the folder's

    def test_one_known_repository_opens_the_folder_choice(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms.parent)
        with mock.patch.object(window, "ask") as ask:
            window.choose_directory()
        ask.assert_not_called()
        self.assertIsNotNone(window.folder_panel)

    def test_two_known_repositories_offer_a_menu(self):
        from workbench_state import known_repositories

        window = self.make_window(self.roms)
        window.open_folder(self.roms.parent)
        window.open_folder(self.second.folder)
        self.assertEqual([repository.name for repository in known_repositories(window.settings_path)],
                         [self.repository.name, "Handhelds"])
        with mock.patch.object(window, "ask", return_value=self.roms.parent) as ask:
            window.choose_directory()
        buttons = ask.call_args.args[3]
        self.assertEqual([label for label, _value in buttons],
                         [self.repository.name, "Handhelds", "repository.other", "settings.cancel"])
        self.assertEqual(window.collection_root, self.roms)
        with mock.patch.object(window, "ask", return_value="other"):
            window.choose_directory()
        self.assertIsNotNone(window.folder_panel)

    def test_a_vanished_repository_is_left_out(self):
        import shutil

        from workbench_state import known_repositories

        window = self.make_window(self.roms)
        window.open_folder(self.roms.parent)
        window.open_folder(self.second.folder)
        shutil.rmtree(self.second.folder)
        self.assertEqual([repository.folder for repository in known_repositories(window.settings_path)],
                         [self.roms.parent])

    def test_in_a_platform_the_folder_is_chosen_in_the_overview(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.overview_panel.tree.selection_set("nes")
        window.overview_panel.open()
        self.wait(window)
        window.choose_directory()
        self.assertIsNone(window.folder_panel)
        self.assertIn("Esc, then f", window.status.get())


class GameRepositoryTerminalTests(OverviewTerminalBase):
    """Step 1 in the terminal version: the same question for a roms folder without a game repository."""

    async def test_a_roms_folder_without_repository_asks_and_gets_one(self):
        import workbench_db

        self.addCleanup(workbench_db.forget_repositories)
        plain = self.roms.parent / "plain"
        (plain / "gb").mkdir(parents=True)
        (plain / "gb" / "Clear (USA).gb").write_bytes(b"c")
        before = CollectionSnapshot(plain)
        app = self.app(plain)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)
            app.screen.dismiss("create")
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.NameScreen)  # then the name, proposed from the folder
            self.assertEqual(app.screen.query_one("#question-input").value, "plain")
            app.screen.dismiss("Retro")
            await self.settle(app, pilot)
            self.assertEqual(app.collection_root, plain)
            self.assertTrue(app.overview_open())
            self.assertIn("Game repository:", str(app.query_one("#folder").render()))
        description = self.roms.parent / "Game-Repository" / "Database" / "repository.json"
        self.assertEqual(json.loads(description.read_text(encoding="utf-8"))["name"], "Retro")
        assert_collection_unchanged(self, before)

    async def test_a_repository_of_the_other_system_is_refused(self):
        import workbench_db

        self.addCleanup(workbench_db.forget_repositories)
        other = workbench_db.LINUX if workbench_db.this_system() == workbench_db.WINDOWS else workbench_db.WINDOWS
        description = workbench_db.repository_of(self.roms).database / "repository.json"
        text = json.dumps({"originals": "roms", "system": other})
        description.write_text(text, encoding="utf-8")
        workbench_db.forget_repositories()
        app = self.app(self.roms.parent)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)
            self.assertIn("created under", str(app.screen.query_one("#question-text").render()))
            self.assertFalse(app.overview_open())
        self.assertEqual(description.read_text(encoding="utf-8"), text)


class IncludedCollectionsWindowTests(OverviewWindowBase):
    """Merkliste 67 and 69: Collections... in the window chooses the folder with the program's own folder
    choice; taking out a collection for information and media asks whether what it filled stays."""

    def setUp(self):
        super().setUp()
        self.write("snes", "Mario (USA).sfc", b"mario")
        apart = tempfile.TemporaryDirectory()
        self.addCleanup(apart.cleanup)
        self.donor = Path(apart.name) / "Scraped"
        (self.donor / "snes").mkdir(parents=True)
        (self.donor / "snes" / "Mario (USA).sfc").write_bytes(b"mario")
        (self.donor / "snes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Mario (USA).sfc</path><name>Mario</name><desc>From Scraped</desc></game>"
            "</gameList>", encoding="utf-8")

    def test_add_uses_the_own_folder_choice_and_asks_name_and_kind(self):
        import workbench_db

        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        self.assertFalse(hasattr(window, "_enrich_key"))  # Enrich... is gone (Merkliste 69)
        with mock.patch.object(window, "ask", return_value="add"), \
                mock.patch("tkinter.filedialog.askdirectory", side_effect=AssertionError("Windows dialog")):
            window._sources_key()
        self.assertIsNotNone(window.folder_panel)  # Merkliste 67
        self.assertTrue(window._choosing_source)
        with mock.patch.object(window, "ask", side_effect=[(True, "Scraped"), workbench_db.METADATA]):
            window.folder_chosen(self.donor)
        self.assertIsNone(window.folder_panel)
        self.assertIsNotNone(window.overview_panel)
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.donors(), [("Scraped", self.donor)])

    def test_removing_a_collection_for_information_can_keep_what_it_filled(self):
        import workbench_db
        import workbench_golden

        with workbench_db.Collection(self.roms) as collection:
            collection.add_source("Scraped", self.donor, workbench_db.METADATA)
        workbench_db.scan_all(self.roms)
        workbench_golden.golden_plan(self.roms, self.config, scan=True)
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        with mock.patch.object(window, "ask", side_effect=[(True, "Scraped"), True]) as ask:
            window.remove_source(["Scraped"])
        self.assertIn("Keep what it filled", ask.call_args.args[2])
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.donors(), [])
        info = workbench_db.load_game_info(self.roms / "snes")["Mario (USA).sfc"]
        self.assertEqual(info["description"], "From Scraped")  # kept
        self.assertIn("what it filled stays", window.status.get())


class IncludedCollectionsTerminalTests(OverviewTerminalBase):
    """Merkliste 50, step 5: Collections... in the terminal version, as in the window."""

    async def test_a_collection_is_included_and_taken_out_again(self):
        import workbench_db

        apart = tempfile.TemporaryDirectory()  # apart from the own collection and its game repository
        self.addCleanup(apart.cleanup)
        other = Path(apart.name) / "Paket2"
        (other / "SFC").mkdir(parents=True)
        (other / "SFC" / "Zelda (USA).sfc").write_bytes(b"zelda")
        before = CollectionSnapshot(other)
        app = self.app(self.roms)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            app.screen.action_sources()
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)
            app.screen.dismiss("add")
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.FolderScreen)
            app.screen.dismiss(other)
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.NameScreen)  # the short name, proposed from the folder
            self.assertEqual(app.screen.query_one("#question-input").value, "Paket2")
            app.screen.dismiss("Paket2")
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)  # whole or only information (Merkliste 54)
            app.screen.dismiss("whole")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            with workbench_db.Collection(self.roms) as collection:
                self.assertEqual(collection.sources(), [("Paket2", other)])
            app.screen.action_sources()
            await self.settle(app, pilot)
            app.screen.dismiss("remove")
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.NameScreen)
            app.screen.dismiss("Paket2")
            await self.settle(app, pilot)
            app.screen.dismiss(True)  # yes, take it out
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            with workbench_db.Collection(self.roms) as collection:
                self.assertEqual(collection.sources(), [])
        assert_collection_unchanged(self, before)


    async def test_taking_out_a_collection_for_information_asks_whether_to_keep(self):
        import workbench_db

        apart = tempfile.TemporaryDirectory()
        self.addCleanup(apart.cleanup)
        donor = Path(apart.name) / "Scraped"
        (donor / "snes").mkdir(parents=True)
        with workbench_db.Collection(self.roms) as collection:
            collection.add_source("Scraped", donor, workbench_db.METADATA)
        app = self.app(self.roms)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            self.assertFalse(hasattr(app.screen, "action_enrich"))  # Enrich... is gone (Merkliste 69)
            app.screen.action_sources()
            await self.settle(app, pilot)
            app.screen.dismiss("remove")
            await self.settle(app, pilot)
            app.screen.dismiss("Scraped")
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)  # keep or take back (Merkliste 69)
            app.screen.dismiss(True)
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            with workbench_db.Collection(self.roms) as collection:
                self.assertEqual(collection.donors(), [])


class PortsTests(OverviewWindowBase):
    """Merkliste 144: in ports only the start files are games; their data folders go along as they are."""

    DATA = {"Quake/id1/PAK0.PAK": b"pak", "Dinothawr/dinothawr.game": b"d1", "Dinothawr/second.game": b"d2",
            "wsd/one.zip": b"1", "wsd/config/wsd.cfg": b"cfg", "saves/start.sav": b"save"}

    def setUp(self):
        super().setUp()
        import workbench_db

        self.write("nes", "Title (USA).nes", b"usa")
        (self.roms / "ports").mkdir()
        for name in ("Quake.sh", "Dinothawr.sh"):
            self.write("ports", name, name.encode())
        for name, data in self.DATA.items():
            (self.roms / "ports" / name).parent.mkdir(parents=True, exist_ok=True)
            self.write("ports", name, data)
        (self.roms / "ports" / "gamelist.xml").write_text(
            "<gameList><game><path>./Quake.sh</path><name>Quake</name><desc>Shooter</desc></game>"
            "<game><path>./Dinothawr/second.game</path><name>No game</name></game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        self.golden = self.repository.folder / "Golden Copy" / "ports"

    def build(self):
        import workbench_golden

        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertIsNone(plan.problem)
        return workbench_golden.run_golden(plan)

    def files(self, folder):
        return {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}

    def test_only_the_start_files_count_and_no_folder_can_be_integrated(self):
        import workbench_db

        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(rows["ports"].games, 2)
        self.assertEqual([name for name in rows if name.startswith("ports/")], [])

    def test_the_golden_copy_holds_the_folders_as_they_are(self):
        self.build()
        self.assertEqual(self.files(self.golden), {"Quake.sh", "Dinothawr.sh", "gamelist.xml", *self.DATA})
        written = (self.golden / "gamelist.xml").read_text(encoding="utf-8")
        self.assertEqual(written.count("<game>"), 2)
        self.assertIn("Shooter", written)
        self.assertNotIn("second.game", written)

    def test_a_folder_integrated_by_an_earlier_version_is_released_and_its_loose_files_go(self):
        import workbench_db

        with mock.patch("workbench_ports.ports_folder", return_value=False), \
                mock.patch("workbench_ports.is_start_file", return_value=True):
            workbench_db.overview(self.roms, self.config)
            workbench_db.integrate_subfolder(self.roms, "ports/Dinothawr")
            self.build()
        self.assertIn("second.game", self.files(self.golden))  # loose, as 0.42 built it
        self.build()
        self.assertEqual(self.files(self.golden), {"Quake.sh", "Dinothawr.sh", "gamelist.xml", *self.DATA})
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.merges(), {})

    def test_the_export_takes_the_folders_along(self):
        from workbench_export import export_plan, run_export
        from workbench_profiles import Profile

        self.build()
        target = self.roms.parent / "card"
        profile = Profile("Card", "batocera", games_dir=str(target))
        plan = export_plan(self.roms, "batocera", self.config, profile=profile)
        self.assertIsNone(plan.problem)
        run_export(plan)
        self.assertLessEqual({"Quake.sh", "Dinothawr.sh", *self.DATA}, self.files(target / "ports"))
        self.assertEqual(export_plan(self.roms, "batocera", self.config, profile=profile).foreign, [])

    def test_data_under_the_same_name_in_two_collections_are_not_renamed(self):
        import workbench_db

        elsewhere = tempfile.TemporaryDirectory()
        self.addCleanup(elsewhere.cleanup)
        other = Path(elsewhere.name) / "PORTS"
        (other / "Quake" / "id1").mkdir(parents=True)
        (other / "Quake.sh").write_bytes(b"Quake.sh")
        (other / "Quake" / "id1" / "PAK0.PAK").write_bytes(b"another pak")
        with workbench_db.Collection(self.roms) as collection:
            collection.add_source("Card", other.parent)
        self.build()
        self.assertEqual((self.golden / "Quake/id1/PAK0.PAK").read_bytes(), b"pak")
        self.assertFalse([name for name in self.files(self.golden) if "[" in name])


class GoldenCopyTests(OverviewWindowBase):
    """Step 2: cleaning up builds the golden copy; the collection is only read."""

    def setUp(self):
        super().setUp()
        import workbench_db

        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")
        self.write("nes", "Other (USA).nes", b"other")
        self.write("snes", "057 Game (USA).sfc", b"g")
        (self.roms / "nes" / "images").mkdir()
        self.write("nes", "images/Title (USA)-image.png", b"png")
        self.write("nes", "images/Title (USA)-thumb.png", b"thumb")
        self.write("nes", "images/Title (Japan)-image.png", b"jpng")
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Title (USA).nes</path><name>Title</name><desc>The one</desc>"
            "<image>./images/Title (USA)-image.png</image><thumbnail>./images/Title (USA)-thumb.png</thumbnail></game>"
            "<game><path>./Title (Japan).nes</path><name>Title J</name>"
            "<image>./images/Title (Japan)-image.png</image></game></gameList>", encoding="utf-8")
        (self.roms / "genesis").mkdir()
        self.write("genesis", "Sonic (USA).gen", b"s")
        (self.roms / "bios").mkdir()
        self.write("bios", "scph1001.bin", b"bios")
        (self.roms / "bios" / "sub").mkdir()
        self.write("bios", "sub/more.bin", b"more")
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:
            collection.set_no_games("bios", True)
        self.golden = self.repository.folder / "Golden Copy"

    def plan(self):
        import workbench_golden

        return workbench_golden.golden_plan(self.roms, self.config)

    def build(self):
        import workbench_golden

        plan = self.plan()
        self.assertIsNone(plan.problem)
        return plan, workbench_golden.run_golden(plan)

    def files(self):
        return sorted(path.relative_to(self.golden).as_posix() for path in self.golden.rglob("*") if path.is_file())

    def test_only_what_is_kept_arrives_under_standard_names(self):
        before = CollectionSnapshot(self.roms)
        plan = self.plan()
        self.assertEqual(self.files() if self.golden.exists() else [], [])  # the dry run writes nothing
        self.assertIn("Update the golden copy in", plan.message())
        self.assertIn("megadrive (2)", plan.message())  # where something changes (Merkliste 140)
        outcome = self.build()[1]
        self.assertEqual(outcome.errors, [])
        self.assertEqual(self.files(), [
            "bios/scph1001.bin", "bios/sub/more.bin", "megadrive/Sonic (USA).gen", "megadrive/gamelist.xml",
            "nes/Media/Title (USA)-image.png", "nes/Media/Title (USA)-thumb.png", "nes/Other (USA).nes",
            "nes/Title (USA).nes", "nes/gamelist.xml", "snes/Game (USA).sfc", "snes/gamelist.xml"])
        self.assertEqual((self.golden / "snes" / "Game (USA).sfc").read_bytes(), b"g")
        gamelist = (self.golden / "nes" / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<path>./Title (USA).nes</path>", gamelist)
        self.assertIn("./Media/Title (USA)-thumb.png", gamelist)
        self.assertNotIn("Title (Japan)", gamelist)
        self.assertIn("Golden copy updated", outcome.message(plan))
        assert_collection_unchanged(self, before)

    def test_a_second_run_copies_nothing_and_a_new_mark_removes_exactly_one_file(self):
        import workbench_db

        self.build()
        plan = self.plan()
        self.assertFalse(plan.has_work())
        self.assertEqual(plan.current, 11)
        results = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        review = rf.Review(results, self.config, collection_root=self.roms, directory=self.roms / "nes")
        other = next(result for result in results if result.keep[0].path.name == "Other (USA).nes")
        review.demote(other, other.keep[0])  # x
        plan = self.plan()
        self.assertEqual(([job.path for job in plan.jobs], plan.deletions),
                         (["nes/gamelist.xml"], ["nes/Other (USA).nes"]))  # the gamelist loses its entry
        outcome = self.build()[1]
        self.assertEqual(outcome.deleted, 1)
        self.assertNotIn("nes/Other (USA).nes", self.files())
        self.assertTrue((self.roms / "nes" / "Other (USA).nes").is_file())

    def test_files_not_written_by_the_program_stay(self):
        self.golden.mkdir()
        (self.golden / "notes.txt").write_text("mine", encoding="utf-8")
        (self.golden / "nes").mkdir()
        (self.golden / "nes" / "Title (USA).nes").write_bytes(b"my own")
        plan, outcome = self.build()
        self.assertEqual([path for path, _reason in plan.skipped], ["nes/Title (USA).nes"])
        self.assertIn("were not written by the program", plan.message())
        self.assertEqual((self.golden / "nes" / "Title (USA).nes").read_bytes(), b"my own")
        self.assertEqual((self.golden / "notes.txt").read_text(encoding="utf-8"), "mine")
        self.assertFalse(self.plan().deletions)

    def test_all_media_of_a_platform_go_into_one_folder_media(self):
        import workbench_db

        for folder in ("wheel", "downloaded_images", "videos"):
            (self.roms / "snes" / folder).mkdir()
        self.write("snes", "wheel/Game (USA).png", b"wheel")
        self.write("snes", "downloaded_images/Game (USA).png", b"box")  # the same name in another folder
        self.write("snes", "videos/Game (USA).mp4", b"video")
        (self.roms / "snes" / "gamelist.xml").write_text(
            "<gameList><game><path>./057 Game (USA).sfc</path><name>Game</name>"
            "<wheel>./wheel/Game (USA).png</wheel><boxart>./downloaded_images/Game (USA).png</boxart>"
            "<video>./videos/Game (USA).mp4</video></game></gameList>", encoding="utf-8")
        workbench_db.scan_all(self.roms)
        self.build()
        snes = self.golden / "snes"
        self.assertEqual(sorted(path.name for path in snes.iterdir() if path.is_dir()), ["Media"])
        self.assertEqual(sorted(path.name for path in (snes / "Media").iterdir()),
                         ["Game (USA) [2].png", "Game (USA).mp4", "Game (USA).png"])
        gamelist = (snes / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("./Media/Game (USA).mp4", gamelist)
        self.assertEqual({(snes / "Media" / name).read_bytes() for name in ("Game (USA) [2].png", "Game (USA).png")},
                         {b"wheel", b"box"})

    def test_without_space_nothing_is_written(self):
        import workbench_golden

        with mock.patch.object(workbench_golden, "_free_space", return_value=3):
            plan = self.plan()
            self.assertIn("Not enough space", plan.problem)
            outcome = workbench_golden.run_golden(plan)
        self.assertEqual(outcome.copied, 0)
        self.assertFalse(self.golden.exists())

    def test_a_changed_platform_keeps_its_golden_copy(self):
        self.build()
        self.write("snes", "New (USA).sfc", b"n")  # changed since the scan
        plan = self.plan()
        self.assertEqual(plan.changed, ["snes"])
        self.assertNotIn("snes/Game (USA).sfc", plan.deletions)
        self.assertIn("changed since the last scan", plan.message())

    def test_the_overview_shows_the_state_of_the_golden_copy(self):
        import workbench_db
        import workbench_golden

        def states():
            return workbench_golden.golden_states(self.roms, self.config, workbench_db.overview(self.roms, self.config))

        self.assertEqual(states(), {"genesis": "missing", "nes": "missing", "snes": "missing"})
        self.build()
        self.assertEqual(states(), {"genesis": "current", "nes": "current", "snes": "current"})
        workbench_db.edit_game(self.roms / "nes", "Title (USA).nes", {"name": "Title", "developer": "Someone"})
        self.assertEqual(states()["nes"], "outdated")
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(rows["nes"].golden, "outdated")
        self.assertIsNone(rows["bios"].golden)

    def test_the_time_left_comes_from_the_bytes_written(self):
        import translations
        from workbench_golden import TimeLeft

        now = [0.0]
        left = TimeLeft(100_000, clock=lambda: now[0])
        now[0] = 10
        left.add(50_000)
        self.assertEqual(left.text(), "")  # the first 20 seconds: no guess yet
        now[0] = 600
        left.add(-1)
        self.assertEqual(left.text(), translations.tr("time.left", span=translations.tr("time.minutes", minutes=10)))
        left = TimeLeft(100_000, clock=lambda: now[0])
        now[0] += 3600
        left.add(25_000)  # a quarter in an hour: three hours to go (Merkliste 63)
        self.assertEqual(left.text(), translations.tr(
            "time.left", span=translations.tr("time.hours", hours=3, minutes=0)))
        now[0] += 1199  # 20 minutes for the last quarter: under a minute left, without "about" (Merkliste 100)
        left.add(74_000)
        self.assertEqual(left.text(), translations.tr("time.under_minute"))
        self.assertNotIn("about", left.text())

    def test_f12_shows_the_time_left(self):
        import workbench_db
        import workbench_golden

        workbench_db.scan_all(self.roms)
        plan = workbench_golden.golden_plan(self.roms, self.config)
        texts = []
        clock = iter(range(0, 10**6, 30))
        with mock.patch("time.monotonic", lambda: next(clock)):
            workbench_golden.run_golden(plan, progress=lambda text, done, total: texts.append(text))
        import translations

        marker = translations.tr("time.left", span="§").split("§")[0]  # the words, whatever the language
        self.assertGreater(len(plan.jobs), 2)
        self.assertNotIn(marker, texts[0])  # nothing written yet: no guess
        self.assertTrue(any(marker in text for text in texts[2:]), texts[:4])

    def test_files_named_only_with_a_number_get_their_games_name(self):
        import workbench_db

        (self.roms / "psx").mkdir()
        self.write("psx", "000501.cue", b'FILE "000501.bin" BINARY\n  TRACK 01 MODE2/2352\n')
        self.write("psx", "000501.bin", b"speed")
        self.write("psx", "000502.chd", b"spider")
        self.write("psx", "000503.chd", b"nameless")  # no name in the gamelist.xml: stays as it is
        (self.roms / "psx" / "gamelist.xml").write_text(
            "<gameList><game><path>./000501.cue</path><name>Speed: Racer</name></game>"
            "<game><path>./000502.chd</path><name>Spider-Man (USA)</name></game></gameList>", encoding="utf-8")
        (self.roms / "mame").mkdir()
        with zipfile.ZipFile(self.roms / "mame" / "1942.zip", "w") as archive:  # an arcade set: the number is
            archive.writestr("sr-01.c11", b"set")  # its name
        (self.roms / "mame" / "gamelist.xml").write_text(
            "<gameList><game><path>./1942.zip</path><name>1942 (Revision B)</name></game></gameList>",
            encoding="utf-8")
        workbench_db.scan_all(self.roms)
        _plan, outcome = self.build()
        self.assertEqual(outcome.errors, [])
        psx = sorted(path.name for path in (self.golden / "psx").iterdir() if path.is_file())
        self.assertIn("Speed - Racer.cue", psx)  # Merkliste 60
        self.assertIn("Speed - Racer.bin", psx)
        self.assertIn("Spider-Man (USA).chd", psx)
        self.assertIn("000503.chd", psx)
        self.assertNotIn("000501.cue", psx)
        self.assertIn('FILE "Speed - Racer.bin" BINARY', (self.golden / "psx" / "Speed - Racer.cue").read_text())
        gamelist = (self.golden / "psx" / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<path>./Spider-Man (USA).chd</path>", gamelist)
        self.assertTrue((self.golden / "mame" / "1942.zip").is_file())

    def test_esc_after_x_in_a_collection_does_not_ask_to_discard(self):
        import rom_cleanup_workbench_window as wm

        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.open_platform("nes")
        self.wait(window)
        result = window.review.results[0]
        window.review.demote(result, result.keep[0])  # x: in the database at once (Merkliste 62)
        self.assertEqual(window.review.moved_count(), 1)
        self.assertEqual(window.review.unsaved_moves(), 0)
        import rom_cleanup_workbench_window as wm

        with mock.patch.object(wm.messagebox, "askyesno", return_value=False) as ask:
            window.show_overview()
        ask.assert_not_called()
        self.assertIsNotNone(window.overview_panel)

    def test_f12_in_the_window_asks_once_and_builds_from_the_overview_and_from_a_platform(self):
        import rom_cleanup_workbench_window as wm

        before = CollectionSnapshot(self.roms)
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        self.assertEqual(window.overview_panel.tree.item("nes", "values")[-1], "missing")
        import rom_cleanup_workbench_window as wm

        with mock.patch.object(wm.messagebox, "askyesno", return_value=True) as ask, \
                mock.patch.object(wm.messagebox, "showinfo") as info:
            window.confirm_delete()  # F12 in the overview
            self.finish(window)
        self.assertIn("Update the golden copy in", ask.call_args.args[1])
        self.assertIn("Golden copy updated", info.call_args.args[1])
        self.assertTrue((self.golden / "nes" / "Title (USA).nes").is_file())
        self.assertEqual(window.overview_panel.tree.item("nes", "values")[-1], "current")
        window.open_platform("nes")
        self.wait(window)
        import rom_cleanup_workbench_window as wm

        with mock.patch.object(wm.messagebox, "askyesno", return_value=True) as ask, \
                mock.patch.object(wm.messagebox, "showinfo") as info:
            window.confirm_delete()  # F12 in the list: up to date already
            self.finish(window)
        ask.assert_not_called()
        self.assertIn("The golden copy is up to date", info.call_args.args[1])
        assert_collection_unchanged(self, before)



class LongWorkBannerTests(OverviewWindowBase):
    """Merkliste 1: scan all, the golden copy and the export show the red line that they can take long."""

    def run_slowly(self, window, module, name, start, text_start):
        import threading
        import tkinter as tk

        release = threading.Event()

        def slow(*_args, **_kwargs):
            release.wait(10)
            raise ValueError("stopped")

        def banners():
            return [widget.cget("text") for widget in window.root.pack_slaves() if isinstance(widget, tk.Label)
                    and ("patient" in widget.cget("text") or "Dry run" in widget.cget("text"))]

        with mock.patch.object(module, name, slow), mock.patch("rom_cleanup_workbench_window.messagebox.showerror"):
            start()
            window.root.update()
            shown = banners()
            release.set()
            deadline = time.monotonic() + 10
            while (window._busy is not None or window._batch is not None) and time.monotonic() < deadline:
                window.root.update()
                time.sleep(0.01)
        self.assertEqual(len(shown), 1)
        self.assertTrue(shown[0].startswith(text_start), shown)
        self.assertEqual(banners(), [])

    def test_scan_all_golden_copy_and_export_show_the_banner(self):
        import workbench_db
        import workbench_export
        import workbench_golden

        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        self.run_slowly(window, workbench_db, "scan_all", window.scan_all, "Scanning all platforms can take")
        self.run_slowly(window, workbench_golden, "golden_plan", window.confirm_delete, "The golden copy can take")
        self.run_slowly(window, workbench_export, "export_plan", lambda: window.export_to("batocera"),
                        "Dry run: nothing is copied yet")


class LongWorkBannerTerminalTests(OverviewTerminalBase):

    async def test_scan_all_and_golden_copy_show_the_banner(self):
        import threading

        import workbench_db
        import workbench_golden

        for module, name, key, text in ((workbench_db, "scan_all", "a", "Scanning all platforms can take"),
                                        (workbench_golden, "golden_plan", "f12", "The golden copy can take")):
            release = threading.Event()

            def slow(*_args, **_kwargs):
                release.wait(10)
                raise ValueError("stopped")

            app = self.app(self.roms)
            with mock.patch.object(module, name, slow):
                async with app.run_test(size=(140, 30)) as pilot:
                    await self.settle(app, pilot)
                    overview = app.screen
                    await pilot.press(key)
                    await pilot.pause()
                    self.assertTrue(str(overview.query_one("#overview-banner").render()).startswith(text))
                    release.set()
                    for _ in range(50):
                        await self.settle(app, pilot)
                        if not app.deleting and app._batch is None:
                            break
                    self.assertFalse(app.screen.query("#overview-banner"))


class NoGamesInAMergeTests(OverviewWindowBase):
    """n on a folder that goes into another (sms into mastersystem by itself): it leaves the merge and the
    overview shows it once, as "no games"; n again puts it back."""

    def setUp(self):
        super().setUp()
        for name in ("sms/Alex (USA).sms", "mastersystem/Wonder Boy (USA).sms"):
            (self.roms / name).parent.mkdir(exist_ok=True)
            (self.roms / name).write_bytes(name.encode())

    def test_n_in_the_window_on_a_folder_that_goes_into_another(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        self.assertEqual(panel.rows["sms"].merged_into, "mastersystem")
        for folder, state in (("sms", "no_games"), ("sms", "omitted"), ("sms", "not_scanned")):
            panel = window.overview_panel
            panel.tree.selection_set(folder)
            panel.tree.focus(folder)
            window._no_games_key()
            window.root.update()
            panel = window.overview_panel
            self.assertEqual(panel.rows[folder].state, state)
            self.assertTrue(panel.tree.exists(folder))
        self.assertEqual(panel.rows["sms"].merged_into, "mastersystem")  # back in by itself

    def test_n_on_the_folder_that_receives_takes_the_others_out(self):
        import workbench_db

        workbench_db.overview(self.roms, self.config)
        workbench_db.toggle_no_games(self.roms, "mastersystem", self.config)
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(rows["mastersystem"].state, "no_games")
        self.assertIsNone(rows["sms"].merged_into)  # its games are not lost with a folder without games


class NoGamesInAMergeTerminalTests(OverviewTerminalBase):

    async def test_n_in_the_terminal_on_a_folder_that_goes_into_another(self):
        for name in ("sms/Alex (USA).sms", "mastersystem/Wonder Boy (USA).sms"):
            (self.roms / name).parent.mkdir(exist_ok=True)
            (self.roms / name).write_bytes(name.encode())
        app = self.app(self.roms)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("sms"))
            await pilot.press("n")
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())
            self.assertEqual(self.overview_rows(app)["sms"][-2], "no games")


class ProgressNotesTests(OverviewWindowBase):
    """Merkliste 2 to 4: a note while the overview is read, a red line while j scans a subfolder, a note when an
    overview key has to wait, and the golden copy scans what is not current first."""

    def setUp(self):
        super().setUp()
        self.fill()

    def labels(self, window):
        import tkinter as tk

        return [widget.cget("text") for widget in window.root.pack_slaves() if isinstance(widget, tk.Label)]

    def test_reading_the_overview_shows_a_note(self):
        window = self.make_window(self.roms)
        with mock.patch.object(window, "_show_banner", wraps=window._show_banner) as banner:
            window.open_folder(self.roms)
        self.assertEqual(banner.call_args_list[0].args[0], "Reading the overview from the database …")
        self.assertEqual(self.labels(window), [])  # gone once it is shown

    def test_a_key_that_has_to_wait_says_so(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window._busy = "reading"  # something runs in the background
        with mock.patch.object(window, "_no_games_key") as key:
            self.assertTrue(window._overview_key_waits())
            key.assert_not_called()
        self.assertEqual(self.labels(window), ["Please wait: something is still running (see the line at the bottom). "
                                               "The key does nothing until it is done."])
        window._busy = None
        self.assertFalse(window._overview_key_waits())

    def test_j_on_a_subfolder_shows_the_red_line_while_it_scans(self):
        import threading

        import workbench_db

        sub = self.roms / "nes" / "top100"
        sub.mkdir()
        for number, name in enumerate(["A (USA)", "B (USA)", "C (USA)"], 1):
            (sub / f"{number:03d} - {name}.nes").write_bytes(name.encode())
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        release = threading.Event()
        real = workbench_db.integrate_subfolder

        def slow(*args, **kwargs):
            release.wait(10)
            return real(*args, **kwargs)

        with mock.patch.object(workbench_db, "integrate_subfolder", slow):
            window._integrate("nes/top100")
            window.root.update()
            shown = self.labels(window)
            release.set()
            self.finish(window)
        self.assertEqual(shown, ["nes/top100 is integrated and scanned. With many files on a network drive this can "
                                 "take some minutes."])
        self.assertEqual(self.labels(window), [])
        self.assertEqual(window.overview_panel.rows["nes/top100"].merged_into, "nes")

    def test_the_golden_copy_scans_what_is_not_current_first(self):
        import workbench_db
        import workbench_golden

        workbench_db.scan_all(self.roms)
        self.write("snes", "New (USA).sfc", b"n")  # changed since the scan
        (self.roms / "gb").mkdir()
        self.write("gb", "Tetris (World).gb", b"t")  # never scanned
        before = CollectionSnapshot(self.roms)
        scanned = []
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True,
                                            scanning=lambda platform, *_state: scanned.append(platform))
        self.assertEqual((plan.changed, plan.not_scanned), ([], []))
        self.assertEqual(sorted(set(scanned)), ["gb", "snes"])
        self.assertIn("snes/New (USA).sfc", [job.path for job in plan.jobs])
        self.assertIn("gb/Tetris (World).gb", [job.path for job in plan.jobs])
        assert_collection_unchanged(self, before)


class ProgressNotesTerminalTests(OverviewTerminalBase):

    async def test_a_key_that_has_to_wait_says_so(self):
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            app.screen.scanning = True
            await pilot.press("n")
            await pilot.pause()
            self.assertIn("Please wait", " ".join(str(note.message) for note in app._notifications))
            self.assertEqual(self.overview_rows(app)["nes"][-2], "not scanned")  # n did nothing


class EmptyStandardFolderTests(OverviewWindowBase):
    """Merkliste 6: the folder with the standard name receives the others even without games of its own."""

    def setUp(self):
        super().setUp()
        for folder in ("pcenginecd", "tg16cd", "PCECD"):
            (self.roms / folder).mkdir()
        self.write("pcenginecd", "gamelist.xml", b"<gameList/>")  # no games, only a gamelist
        self.write("tg16cd", "gamelist.xml", b"<gameList/>")
        self.write("PCECD", "Prince of Persia (USA).chd", b"pop")
        self.write("PCECD", "R-Type Complete CD (Japan).chd", b"rtype")

    def test_pcecd_goes_into_the_empty_pcenginecd(self):
        import workbench_db
        import workbench_golden

        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual(rows["PCECD"].merged_into, "pcenginecd")
        self.assertIsNone(rows["tg16cd"].merged_into)  # nothing to give, and not the standard name
        self.assertEqual(rows["pcenginecd"].sources, ["PCECD"])
        before = CollectionSnapshot(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        golden = self.repository.folder / "Golden Copy"
        self.assertEqual(sorted(path.name for path in (golden / "pcenginecd").glob("*.chd")),
                         ["Prince of Persia (USA).chd", "R-Type Complete CD (Japan).chd"])
        assert_collection_unchanged(self, before)

    def test_the_window_shows_it_below_pcenginecd_also_with_hide_empty(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        panel.hide_empty.set(True)
        panel._fill()
        self.assertEqual(panel.tree.parent("PCECD"), "pcenginecd")
        self.assertFalse(panel.tree.exists("tg16cd"))  # empty and hidden

    def test_n_with_hide_empty_says_where_the_folder_went(self):
        self.fill()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        panel.hide_empty.set(True)
        panel._fill()
        panel.tree.selection_set("nes")
        panel.tree.focus("nes")
        window._no_games_key()
        self.assertEqual(window.status.get(), "nes holds no games now and is hidden, since Hide empty is on: h "
                                              "shows it, n there takes it back.")
        self.assertFalse(window.overview_panel.tree.exists("nes"))


class EmptyStandardFolderTerminalTests(OverviewTerminalBase):

    async def test_n_with_hide_empty_says_where_the_folder_went(self):
        app = self.app(self.roms)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("h")  # Hide empty on
            await pilot.pause()
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("nes"))
            await pilot.press("n")
            await self.settle(app, pilot)
            self.assertIn("nes holds no games now and is hidden", str(app.screen.query_one("#overview-status").render()))
            self.assertNotIn("nes", self.overview_rows(app))


class GoldenViewTests(OverviewWindowBase):
    """Merkliste 7: g in the overview shows what the golden copy holds for a platform; o opens its folder."""

    def setUp(self):
        super().setUp()
        import workbench_db
        import workbench_golden

        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")
        (self.roms / "nes" / "images").mkdir()
        self.write("nes", "images/Title (USA)-image.png", b"png")
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Title (USA).nes</path><name>Title</name>"
            "<image>./images/Title (USA)-image.png</image></game></gameList>", encoding="utf-8")
        self.write("snes", "057 Game (USA).sfc", b"g")
        (self.roms / "famicom").mkdir()
        self.write("famicom", "Only (Japan).nes", b"only")  # goes into nes by itself
        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))

    def test_a_narrow_window_wraps_the_buttons_of_the_golden_copy_instead_of_cutting_them_off(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.open_golden()
        panel = window.golden_panel
        buttons = panel.controls[1:]
        for _ in range(5):
            window.root.update()
        row = panel.button_row
        needed = sum(button.winfo_reqwidth() + 8 for button in buttons)
        self.assertEqual(row.lines(needed), [buttons])
        self.assertLess(row.winfo_width(), needed)  # too narrow for one line
        self.assertEqual([button for line in row.lines(row.winfo_width()) for button in line], buttons)
        for button in buttons:
            self.assertGreaterEqual(button.winfo_x(), 0, button.cget("text"))
            self.assertLessEqual(button.winfo_x() + button.winfo_reqwidth(), row.winfo_width(), button.cget("text"))
            self.assertLessEqual(button.winfo_y() + button.winfo_reqheight(), row.winfo_height(), button.cget("text"))

    def test_the_labels_of_the_profile_form_make_room_for_its_fields(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.open_golden()
        window.new_profile()
        for _ in range(5):
            window.root.update()
        form = window.profile_form
        right = form.area.canvas.winfo_width()
        for widget in form._beside:
            self.assertLessEqual(widget.winfo_x() + widget.winfo_reqwidth(), right)

    def test_the_page_names_folder_files_origin_renames_and_media(self):
        import workbench_golden

        page = workbench_golden.golden_page(self.roms, "nes", "current")
        self.assertEqual(page.title, "Golden copy: nes")
        self.assertEqual(page.folder, self.repository.folder / "Golden Copy" / "nes")
        fields = {block[1]: block[2] for block in page.blocks if block[0] == "field"}
        self.assertEqual((fields["Games"], fields["Media in Media"], fields["gamelist.xml"], fields["State"]),
                         ("2", "1", "2 entries", "current"))
        self.assertEqual([(game.name, game.file, game.source_folder, game.media_count) for game in page.games],
                         [("Only", "Only (Japan).nes", "famicom", 0),
                          ("Title", "Title (USA).nes", "nes", 1)])
        page = workbench_golden.golden_page(self.roms, "snes")
        self.assertEqual([(game.file, game.source) for game in page.games],
                         [("Game (USA).sfc", "snes/057 Game (USA).sfc")])
        page = workbench_golden.golden_page(self.roms, "gb")
        self.assertIsNone(page.folder)
        self.assertIn("holds nothing of gb yet", page.blocks[0][1])

    def test_games_sort_by_each_column_those_without_a_value_last(self):
        import workbench_golden

        def game(name, size, **info):
            return workbench_golden.GoldenGame("nes", name + ".nes", "nes", "nes/" + name + ".nes", size,
                                               dict(info, name=name))

        games = [game("Bravo", 30, rating=0.4, players="1-4", release_date="1990-01-01", description="x"),
                 game("alpha", 10, rating=0.9, players="2", release_date="1985-05-05"),
                 game("Charlie", 20)]
        names = lambda column, down=False: [item.name for item in workbench_golden.sort_games(games, column, down)]
        self.assertEqual(names("name"), ["alpha", "Bravo", "Charlie"])
        self.assertEqual(names("name", True), ["Charlie", "Bravo", "alpha"])
        self.assertEqual(names("size", True), ["Bravo", "Charlie", "alpha"])
        self.assertEqual(names("rating", True), ["alpha", "Bravo", "Charlie"])
        self.assertEqual(names("rating"), ["Bravo", "alpha", "Charlie"])  # without a rating still last
        self.assertEqual(names("players", True), ["Bravo", "alpha", "Charlie"])
        self.assertEqual(names("year"), ["alpha", "Bravo", "Charlie"])
        self.assertEqual(names("desc", True), ["Bravo", "alpha", "Charlie"])
        self.assertEqual(games[1].facts(), {"rating": "★★★★½", "players": "2", "year": "1985"})

    def test_a_game_of_the_golden_copy_shows_its_file_origin_entry_and_media(self):
        import workbench_golden

        game = workbench_golden.golden_page(self.roms, "nes").games[1]
        title, subtitle, blocks = workbench_golden.golden_game_blocks(game, self.repository.folder / "Golden Copy")
        self.assertEqual((title, subtitle), ("Title", "Title (USA).nes"))
        fields = {block[1]: block[2] for block in blocks if block[0] == "field"}
        self.assertEqual(fields["File"], str(self.repository.folder / "Golden Copy" / "nes" / "Title (USA).nes"))
        self.assertEqual(fields["From"], "nes/Title (USA).nes")
        self.assertEqual(fields["image"], "./Media/Title (USA)-image.png")

    def test_buttons_in_the_window_switch_between_the_two_overviews(self):
        """Merkliste 18."""
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        view = next(button for button in panel.buttons if button.cget("text") == "View golden copy (g)")
        view.invoke()
        self.assertIsNotNone(window.golden_panel)
        self.assertEqual(window.golden_panel.back_button.cget("text"), "Back to the collection (g)")
        window.golden_panel.back_button.invoke()
        self.assertIsNone(window.golden_panel)
        self.assertTrue(panel.frame.winfo_manager())

    def test_g_in_the_window_shows_the_golden_copy_enter_a_folder_and_o_opens_it(self):
        import workbench_golden

        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        panel = window.overview_panel
        window._g_key()  # the golden copy, one row per folder
        golden = window.golden_panel
        self.assertEqual(sorted(golden.rows), ["nes", "snes"])
        self.assertEqual(golden.rows["nes"].sources, ["famicom", "nes"])
        self.assertEqual((golden.rows["nes"].games, golden.rows["nes"].media), (2, 1))
        self.assertFalse(panel.frame.winfo_manager())  # the overview waits behind it
        golden.tree.selection_set("nes")
        golden.open()  # Enter: the games of nes, in columns
        page = window.info_panel
        self.assertEqual(page.kind, "golden")
        self.assertEqual([page.tree.item(item, "text") for item in page.tree.get_children()],
                         ["Only", "Title"])
        self.assertEqual(page.tree.set("nes/Title (USA).nes", "media"), "1")
        page.sort_by("media")  # the most media first
        self.assertEqual(page.tree.get_children()[0], "nes/Title (USA).nes")
        self.assertIn("▼", page.tree.heading("media", "text"))
        page.sort_by("media")  # a second click: the other way round
        self.assertEqual(page.tree.get_children()[0], "nes/Only (Japan).nes")
        page.tree.selection_set("nes/Title (USA).nes")
        window._enter_key()  # the game
        self.assertEqual(window.info_panel.kind, "golden_game")
        self.assertEqual(str(window.info_panel.text.tag_cget("heading", "foreground")), "#e3b341")  # yellow
        self.assertIn("./Media/Title (USA)-image.png", window.info_panel.plain_text())
        window._on_escape()  # back to the games
        self.assertIs(window.info_panel, page)
        self.assertTrue(page.frame.winfo_manager())
        with mock.patch.object(workbench_golden, "open_in_file_manager", return_value=None) as opened:
            window._open_golden_folder()
        opened.assert_called_once_with(self.repository.folder / "Golden Copy" / "nes")
        window._g_key()  # back to the rows
        self.assertIsNone(window.info_panel)
        self.assertIsNotNone(window.golden_panel)
        window._on_escape()  # back to the overview
        self.assertIsNone(window.golden_panel)
        self.assertTrue(window.overview_panel.frame.winfo_manager())

class GoldenEditTests(GoldenViewTests):
    """Merkliste 32: e edits a game's information on the golden copy's page too, in the list of a folder's games
    and in a game's view. Stored in the database for its file in the collection, as e there; the collection stays
    as it is; the golden copy's gamelist.xml gets it at the next F12."""

    def test_the_edit_is_stored_for_the_file_in_the_collection_and_reaches_the_golden_copy_at_f12(self):
        import workbench_db
        import workbench_golden
        from workbench_view import form_values

        before = CollectionSnapshot(self.roms)
        page = workbench_golden.golden_page(self.roms, "snes")
        game = page.games[0]  # Game (USA).sfc, from snes/057 Game (USA).sfc
        self.assertEqual(game.source_rom, "057 Game (USA).sfc")
        form = form_values(workbench_golden.golden_game_info(self.roms, game))
        form.update(name="A Better Name", developer="Someone")
        changed = workbench_golden.edit_golden_game(self.roms, game, form)
        self.assertEqual(sorted(changed), ["developer", "name"])
        self.assertEqual((game.name, game.edited), ("A Better Name", {"developer", "name"}))
        info = workbench_db.load_game_info(self.roms / "snes")["057 Game (USA).sfc"]
        self.assertEqual((info["name"], info["edited"]), ("A Better Name", {"developer", "name"}))
        _title, _file, blocks = workbench_golden.golden_game_blocks(game)
        fields = {block[1]: block[2] for block in blocks if block[0] == "field"}
        self.assertEqual(fields["Name"], "A Better Name  ✎")
        self.assertIn("next F12", " ".join(block[1] for block in blocks if block[0] == "note"))
        page = workbench_golden.golden_page(self.roms, "snes")  # opened again: the mark stays
        self.assertEqual(page.games[0].edited, {"developer", "name"})
        assert_collection_unchanged(self, before)
        gamelist = self.repository.folder / "Golden Copy" / "snes" / "gamelist.xml"
        self.assertNotIn("A Better Name", gamelist.read_text(encoding="utf-8"))  # not yet
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertIn("<name>A Better Name</name>", gamelist.read_text(encoding="utf-8"))
        assert_collection_unchanged(self, before)

    def test_a_wrong_value_is_named_and_nothing_is_stored(self):
        import workbench_golden
        from workbench_view import form_values

        game = workbench_golden.golden_page(self.roms, "snes").games[0]
        form = form_values(workbench_golden.golden_game_info(self.roms, game))
        form["rating"] = "9"
        with self.assertRaises(ValueError):
            workbench_golden.edit_golden_game(self.roms, game, form)
        self.assertEqual(game.edited, set())

    def test_e_in_the_window_on_the_games_and_in_a_game_view(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window._g_key()
        golden = window.golden_panel
        golden.tree.selection_set("nes")
        golden.open()
        page = window.info_panel
        page.tree.selection_set("nes/Title (USA).nes")
        window._edit_key()  # e on the games: the form, in yellow, in place of the list
        edit = window.edit_panel
        self.assertIsNotNone(edit)
        self.assertFalse(page.frame.winfo_manager())
        self.assertEqual(edit.fields["name"].get(), "Title")
        window._g_key()  # g in the form does nothing
        window.demote_selected()  # nor does x
        self.assertIs(window.edit_panel, edit)
        self.assertFalse(page.games["nes/Title (USA).nes"].locked)
        edit.fields["name"].set("Title Edited")
        window.save_edit()
        self.assertIsNone(window.edit_panel)
        self.assertIs(window.info_panel, page)
        self.assertTrue(page.frame.winfo_manager())
        self.assertEqual(page.tree.item("nes/Title (USA).nes", "text"), "Title Edited")
        self.assertEqual(window.status.get(), "1 field(s) saved.")
        window._enter_key()  # the game's view
        view = window.info_panel
        self.assertEqual(view.kind, "golden_game")
        self.assertIn("Title Edited  ✎", view.plain_text())
        window._edit_key()  # e in the view
        window.edit_panel.fields["developer"].set("Dev")
        window.save_edit()
        self.assertEqual(window.info_panel.kind, "golden_game")  # its view again, with what was saved
        self.assertIn("Dev  ✎", window.info_panel.plain_text())
        window._edit_key()
        window._on_escape()  # Esc: back to the view, unsaved
        self.assertIsNone(window.edit_panel)
        self.assertEqual(window.info_panel.kind, "golden_game")
        window._on_escape()  # back to the games
        self.assertIs(window.info_panel, page)
        window._on_escape()  # back to the rows: e there edits the profile, as before
        self.assertIsNone(window.info_panel)
        self.assertIsNotNone(window.golden_panel)


class SideFileTests(GoldenViewTests):
    """Merkliste 12: save games and settings of an emulator stay with the games, but are no games. Merkliste 15:
    a name made from a file follows the file's new name. Merkliste 16: how complete the metadata are."""

    def test_a_save_game_and_a_setting_are_no_games_and_the_newest_save_is_taken(self):
        import os

        import workbench_db
        import workbench_golden

        self.write("nes", "Title (USA).srm", b"old save")
        self.write("famicom", "Title (USA).srm", b"new save")  # the same save, from the folder joined in
        os.utime(self.roms / "nes" / "Title (USA).srm", ns=(1_000_000_000, 1_000_000_000))
        os.utime(self.roms / "famicom" / "Title (USA).srm", ns=(2_000_000_000, 2_000_000_000))
        (self.roms / "nes" / "mame2010" / "cfg").mkdir(parents=True)
        self.write("nes", "mame2010/cfg/Title (USA).cfg", b"cfg")
        workbench_db.overview(self.roms, self.config)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertFalse(outcome.errors)
        golden = self.repository.folder / "Golden Copy" / "nes"
        self.assertEqual((golden / "Title (USA).srm").read_bytes(), b"new save")
        self.assertFalse([path.name for path in golden.iterdir() if "[" in path.name])  # no second copy
        self.assertTrue((golden / "mame2010" / "cfg" / "Title (USA).cfg").exists())
        gamelist = (golden / "gamelist.xml").read_text(encoding="utf-8")
        self.assertNotIn(".srm", gamelist)
        self.assertNotIn(".cfg", gamelist)
        page = workbench_golden.golden_page(self.roms, "nes")
        self.assertEqual([game.file for game in page.games], ["Only (Japan).nes", "Title (USA).nes"])
        fields = {block[1]: block[2] for block in page.blocks if block[0] == "field"}
        self.assertEqual(fields["Other files (tracks, data, saves, settings, BIOS)"], "2")

    def test_only_what_the_gamelist_names_counts_as_a_game(self):
        """Merkliste 23: data of an emulator and the tracks of a game are copied, but are no games of their
        own; a folder without a gamelist.xml (themes, ports) holds none (_games_among)."""
        import workbench_db
        import workbench_golden

        (self.roms / "nes" / "Minecraft30").mkdir()
        self.write("nes", "Minecraft30/terrain.png", b"png")
        self.write("nes", "Minecraft30/level.dat", b"dat")
        workbench_db.overview(self.roms, self.config)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertFalse(outcome.errors)
        golden = self.repository.folder / "Golden Copy"
        self.assertTrue((golden / "nes" / "Minecraft30" / "terrain.png").exists())  # still copied
        rows = {row.name: row for row in workbench_golden.golden_overview(self.roms)}
        self.assertEqual(rows["nes"].games, 2)  # Only (Japan).nes and Title (USA).nes
        page = workbench_golden.golden_page(self.roms, "nes")
        self.assertEqual([game.file for game in page.games], ["Only (Japan).nes", "Title (USA).nes"])
        fields = {block[1]: block[2] for block in page.blocks if block[0] == "field"}
        self.assertEqual((fields["Games"], fields["Other files (tracks, data, saves, settings, BIOS)"]), ("2", "2"))

    def test_without_a_readable_gamelist_every_file_counts_as_before(self):
        import workbench_golden

        self.assertEqual(workbench_golden._games_among(["a.nes", "a.srm", "sub/b.nes"], True, None),
                         ["a.nes", "sub/b.nes"])
        self.assertEqual(workbench_golden._games_among(["a.nes", "b.bin"], True, {"a.nes"}), ["a.nes"])
        self.assertEqual(workbench_golden._games_among(["a.nes"], False, None), [])

    def test_a_save_game_known_as_a_game_before_becomes_no_game_at_the_next_scan(self):
        from workbench_db import Collection

        with Collection(self.roms) as collection:
            collection._db.execute("INSERT INTO game_info (platform_id, rom, kind, name, created) "
                                   "VALUES (?, 'Old (USA).sav', 'game', 'Old (USA)', 1)",
                                   (collection._platform_id("nes"),))
            collection._db.commit()
            self.assertEqual(collection.ensure_entries("nes", ["Old (USA).sav", "New (USA).state2"]),
                             {"Old (USA).sav", "New (USA).state2"})

    def test_a_name_made_from_the_file_loses_the_number_the_file_loses(self):
        """Merkliste 15: 0010 Super King Kong 1 is copied as Super King Kong 1 and named so."""
        import workbench_golden

        gamelist = (self.repository.folder / "Golden Copy" / "snes" / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<path>./Game (USA).sfc</path>", gamelist)
        self.assertIn("<name>Game</name>", gamelist)
        self.assertNotIn("057", gamelist)
        self.assertEqual([game.name for game in workbench_golden.golden_page(self.roms, "snes").games], ["Game"])

    def test_the_golden_copy_shows_how_complete_its_metadata_are(self):
        """Merkliste 16: weighted as in the overview: Title has a picture (3 of 14 points), Only nothing."""
        import workbench_golden

        rows = {row.name: row for row in workbench_golden.golden_overview(self.roms)}
        self.assertEqual((rows["nes"].games, rows["nes"].points, rows["nes"].complete), (2, 3, 10))
        self.assertEqual(rows["snes"].complete, 0)
        self.assertEqual(workbench_golden.complete_of([rows["nes"], rows["snes"]]), 7)  # 3 of 3 x 14
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window._g_key()
        panel = window.golden_panel
        self.assertEqual(panel.tree.set("nes")["complete"], "10 %")
        self.assertEqual(panel.tree.set("*total*")["complete"], "7 %")
        self.assertEqual(panel.tree.heading("complete")["text"], "complete")

    def test_f12_compares_folder_by_folder_and_reports_its_progress(self):
        """Merkliste 19 and 20: one listing per folder, not one question per file; the comparison counts."""
        import os

        import workbench_golden

        counted = []
        listed = []  # the folders _Stamps lists, beforehand side by side or when first asked (Merkliste 52)
        real_list = workbench_golden._Stamps._list

        def list_folder(self, folder):
            listed.append(str(folder))
            return real_list(self, folder)

        with mock.patch.object(workbench_golden._Stamps, "_list", list_folder),                 mock.patch.object(workbench_golden, "_stamp", side_effect=AssertionError("one question per file")):
            plan = workbench_golden.golden_plan(self.roms, self.config, comparing=lambda done, total: counted.append(
                (done, total)))
        self.assertEqual(plan.jobs, [])  # all current, as built in setUp
        self.assertTrue(plan.current)
        self.assertEqual(counted[-1][0], counted[-1][1])
        self.assertTrue(listed)
        self.assertEqual(len(listed), len(set(listed)))  # each folder once

    def test_a_listing_knows_size_and_time_and_a_missing_folder(self):
        import workbench_golden

        stamps = workbench_golden._Stamps()
        game = self.roms / "nes" / "Title (USA).nes"
        status = game.stat()
        self.assertEqual(stamps.stamp(game), (status.st_size, status.st_mtime_ns))
        self.assertIsNone(stamps.stamp(self.roms / "nes" / "Gone.nes"))
        self.assertIsNone(stamps.stamp(self.roms / "nowhere" / "Gone.nes"))
        self.assertTrue(stamps.same(game, game))

    def test_which_files_are_side_files(self):
        from workbench_gamelist import is_side_file

        for name in ("Title.srm", "720.cfg", "mame2010/nvram/720.nv", "Title.state", "Title.state3", "x.mcr"):
            self.assertTrue(is_side_file(name), name)
        for name in ("Title.nes", "Title.zip", "Title (USA).chd", "statement.nes"):
            self.assertFalse(is_side_file(name), name)


class ScraperTakeBackTests(GoldenViewTests):
    """Merkliste 14: a scraper (ARRM) adds to the golden copy; F12 takes it into the database instead of
    writing over it, only into empty fields, and keeps its media in the repository."""

    def scrape(self):
        """What ARRM does: rewrites the golden copy's gamelist.xml with more in it and adds a medium."""
        golden = self.repository.folder / "Golden Copy" / "nes"
        (golden / "Media" / "Title (USA)-marquee.png").write_bytes(b"marquee")
        (golden / "gamelist.xml").write_text(
            "<gameList><game><path>./Title (USA).nes</path><name>Other Name</name><desc>Found online.</desc>"
            "<rating>0.7</rating><image>./Media/Title (USA)-image.png</image>"
            "<marquee>./Media/Title (USA)-marquee.png</marquee></game>"
            "<game><path>./Only (Japan).nes</path><name>Only Game</name><favorite>true</favorite></game>"
            "</gameList>", encoding="utf-8")
        return golden

    def entries(self, golden):
        import xml.etree.ElementTree as ET

        return {game.findtext("path"): game for game in ET.parse(golden / "gamelist.xml").getroot().iter("game")}

    def test_f12_takes_back_what_a_scraper_added_and_keeps_it(self):
        import workbench_golden

        before = CollectionSnapshot(self.roms)
        golden = self.scrape()
        self.assertEqual(workbench_golden.scraped_folders(self.roms), ["nes"])
        states = {row.name: row.state for row in workbench_golden.golden_overview(self.roms, {"nes": "current"})}
        self.assertEqual(states["nes"], "scraped")
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        back = plan.taken_back
        self.assertEqual((back.folders, back.games, back.fields, back.media), (["nes"], 2, 3, 1))
        self.assertIn("Scraped from the golden copy: nes", plan.message())
        self.assertEqual(workbench_golden.run_golden(plan).errors, [])
        entries = self.entries(golden)
        title = entries["./Title (USA).nes"]
        self.assertEqual((title.findtext("name"), title.findtext("desc"), title.findtext("rating")),
                         ("Title", "Found online.", "0.7"))  # its own name stays: only empty fields are filled
        self.assertEqual(title.findtext("marquee"), "./Media/Title (USA)-marquee.png")
        only = entries["./Only (Japan).nes"]
        self.assertEqual((only.findtext("name"), only.findtext("favorite")), ("Only Game", None))  # not personal
        kept = self.repository.folder / "Scraped" / "nes" / "Media" / "Title (USA)-marquee.png"
        self.assertEqual(kept.read_bytes(), b"marquee")
        self.assertEqual(workbench_golden.scraped_folders(self.roms), [])  # the gamelist.xml is ours again
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertEqual((plan.taken_back.folders, plan.skipped), ([], []))  # the marquee is one of ours now
        assert_collection_unchanged(self, before)

    def test_a_new_build_from_nothing_still_has_the_scraped_media(self):
        import shutil

        import workbench_golden

        golden = self.scrape()
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        shutil.rmtree(golden.parent)  # the golden copy deleted: built anew from the collection and the database
        self.assertEqual(workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config,
                                                                                  scan=True)).errors, [])
        self.assertEqual((golden / "Media" / "Title (USA)-marquee.png").read_bytes(), b"marquee")
        self.assertEqual(self.entries(golden)["./Title (USA).nes"].findtext("desc"), "Found online.")

    def test_f12_takes_media_no_gamelist_names(self):
        """Merkliste 127: Skraper puts only media into the golden copy and leaves its gamelist.xml alone."""
        import workbench_golden

        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        workbench_golden.run_golden(plan)  # its folders' times are known now
        before = CollectionSnapshot(self.roms)
        states = lambda: {row.name: row.state for row in workbench_golden.golden_overview(self.roms, {"nes": "current"})}
        self.assertEqual((workbench_golden.new_media(self.roms), states()["nes"]), ([], "current"))
        golden = self.repository.folder / "Golden Copy" / "nes"
        for path in ("Media/Title (USA)-marquee.png", "downloaded_images/Title (USA)-image.png",
                     "manuals/Only (Japan)_(jp).pdf", "downloaded_images/Unknown Game-image.png"):
            (golden / path).parent.mkdir(exist_ok=True)
            (golden / path).write_bytes(path.encode())
        # the game has an image already, and no game is called Unknown Game: both stay out
        expected = [("nes", "famicom", "Only (Japan).nes", "manual", "manuals/Only (Japan)_(jp).pdf"),
                    ("nes", "nes", "Title (USA).nes", "marquee", "Media/Title (USA)-marquee.png")]
        self.assertEqual(sorted(workbench_golden.new_media(self.roms), key=lambda item: item[3]), expected)
        self.assertEqual(sorted(workbench_golden.new_media(self.roms, quick=True), key=lambda item: item[3]), expected)
        self.assertEqual((workbench_golden.scraped_folders(self.roms), states()["nes"]), ([], "scraped"))
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        back = plan.taken_back
        self.assertEqual((back.folders, back.games, back.fields, back.media, back.errors), (["nes"], 2, 0, 2, []))
        self.assertEqual(workbench_golden.run_golden(plan).errors, [])
        entries = self.entries(golden)
        self.assertEqual(entries["./Title (USA).nes"].findtext("marquee"), "./Media/Title (USA)-marquee.png")
        manual = entries["./Only (Japan).nes"].findtext("manual")
        self.assertEqual((golden / manual).read_bytes(), b"manuals/Only (Japan)_(jp).pdf")
        self.assertTrue((self.repository.folder / "Scraped/nes/manuals/Only (Japan)_(jp).pdf").is_file())
        self.assertEqual((workbench_golden.new_media(self.roms), states()["nes"]), ([], "current"))  # only once
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertEqual((plan.taken_back.folders, plan.jobs), ([], []))
        self.assertTrue((golden / "downloaded_images" / "Unknown Game-image.png").is_file())  # never deleted
        assert_collection_unchanged(self, before)


class ScraperIncludedCollectionTests(OverviewWindowBase):
    """Merkliste 139: what a scraper added to games of an included collection is taken over as well; the database
    keeps their golden files with the whole path of the source."""

    def setUp(self):
        super().setUp()
        import workbench_db
        import workbench_golden

        self.write("nes", "Title (USA).nes", b"usa")
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        self.other = Path(other.name) / "Handheld"
        (self.other / "PORTS").mkdir(parents=True)
        (self.other / "PORTS" / "Quake.sh").write_bytes(b"quake")
        (self.other / "PORTS" / "Cave Story.sh").write_bytes(b"cave")
        workbench_db.overview(self.roms, self.config)
        with workbench_db.Collection(self.roms) as collection:
            collection.add_source("Handheld", self.other)
        self.golden = self.repository.folder / "Golden Copy"
        workbench_golden.run_golden(self.plan())

    def plan(self):
        import workbench_golden

        return workbench_golden.golden_plan(self.roms, self.config, scan=True)

    def scrape(self):
        ports = self.golden / "ports"
        self.assertTrue((ports / "Cave Story.sh").is_file())
        for path in ("downloaded_images/Quake-image.png", "manuals/Quake.pdf"):
            (ports / path).parent.mkdir(exist_ok=True)
            (ports / path).write_bytes(path.encode())
        (ports / "gamelist.xml").write_text(
            "<gameList><game><path>./Quake.sh</path><name>Quake</name><desc>Found online.</desc>"
            "<image>./downloaded_images/Quake-image.png</image></game>"
            "<game><path>./Cave Story.sh</path><name>Cave Story</name><desc>A cave.</desc></game>"
            "</gameList>", encoding="utf-8")

    def test_f12_takes_back_what_a_scraper_added_to_an_included_collection(self):
        import workbench_golden

        other_before = CollectionSnapshot(self.other)
        self.scrape()
        plan = self.plan()
        back = plan.taken_back
        self.assertEqual((back.folders, back.games, back.media, back.errors), (["ports"], 2, 2, []))
        self.assertEqual(workbench_golden.run_golden(plan).errors, [])
        written = (self.golden / "ports" / "gamelist.xml").read_text(encoding="utf-8")
        for text in ("Found online.", "A cave.", "Cave Story", "Quake-image", "Quake.pdf"):
            self.assertIn(text, written)
        self.assertEqual(self.plan().jobs, [])
        assert_collection_unchanged(self, other_before)

    def test_the_golden_page_knows_the_games_of_an_included_collection(self):
        import workbench_golden

        self.scrape()
        workbench_golden.run_golden(self.plan())
        page = workbench_golden.golden_page(self.roms, next(
            row.platform for row in workbench_golden.golden_overview(self.roms) if row.name == "ports"))
        games = {game.file: game for game in page.games}
        game = games["Cave Story.sh"]
        self.assertEqual(game.source_rom, "Cave Story.sh")
        self.assertEqual(workbench_golden.golden_game_info(self.roms, game)["name"], "Cave Story")

    def test_the_question_names_only_platforms_with_changes(self):
        """Merkliste 140 and 138."""
        import workbench_golden

        self.scrape()
        plan = self.plan()
        self.assertIn("Platforms with changes (files): ports (3)", plan.message())  # gamelist.xml and two media
        self.assertIn("Platforms already up to date: 1", plan.message())
        self.assertNotIn("→", plan.message())
        message = workbench_golden.run_golden(plan).message(plan)
        self.assertIn("Your original ROM folders were only read", message)


class ScanShareTests(unittest.TestCase):
    """Merkliste 137: the bar of scan all counts the platforms and moves on within one."""

    def test_the_bar_runs_through_once(self):
        from workbench_state import scan_share

        self.assertEqual(scan_share(1, 4, 0, 10), (0, 4))
        self.assertEqual(scan_share(2, 4, 5, 10), (1.5, 4))
        self.assertEqual(scan_share(4, 4, 10, 10), (4, 4))
        self.assertEqual(scan_share(3, 4, 0, 0), (2, 4))  # an empty folder
        self.assertEqual(scan_share(1, 1, 3, 10), (3, 10))  # one platform: its files


class ProfilePageTests(GoldenViewTests):
    """Merkliste 8: target profiles are chosen, made, changed, deleted and exported on the golden copy's page."""

    def page(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window._g_key()
        return window

    def test_while_the_page_works_its_controls_are_grey_and_esc_g_q_do_nothing(self):
        """Merkliste 37, 38: a profile's games are chosen, the export's dry run or the export runs."""
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("All", "batocera"))
        window = self.page()
        panel = window.golden_panel
        seen = {}
        real = window._wait_for

        def wait_for(work, _tick=None):  # looks at the page while the profile's games are chosen
            window._waiting = True
            seen["busy"] = window._golden_busy()
            seen["grey"] = [widget.instate(["disabled"]) for widget in panel.controls]
            window._waiting = False
            return real(work)

        with mock.patch.object(window, "_wait_for", wait_for):
            window.choose_profile(0)
        self.assertEqual((seen["busy"], set(seen["grey"])), (True, {True}))
        self.assertEqual({widget.instate(["disabled"]) for widget in panel.controls}, {False})  # free again
        self.assertTrue(panel.choice.instate(["readonly"]))
        window._busy = "reading"  # as during the export's dry run
        for key in (window._on_escape, window._g_key, window._quit_key, window.close_golden):
            key()
            self.assertIs(window.golden_panel, panel)
        panel.tree.selection_set("nes")
        panel.open()
        self.assertIsNone(window.info_panel)
        window._busy = None
        window._on_escape()
        self.assertIsNone(window.golden_panel)

    def test_the_bar_is_yellow_on_the_page_and_the_dry_run_says_nothing_is_copied_yet(self):
        """Merkliste 36, 39."""
        import translations

        window = self.page()
        self.assertEqual(str(window.bottom_progress.cget("style")), "Golden.Horizontal.TProgressbar")
        window._on_escape()  # back to the overview: green again
        self.assertEqual(str(window.bottom_progress.cget("style")), "Horizontal.TProgressbar")
        self.assertIn("nothing is copied yet", translations.tr("export.dry_run"))
        with mock.patch.object(window, "_in_background") as background:
            window._g_key()
            window.export_to("batocera")
        self.assertEqual(background.call_args.kwargs["banner"], translations.tr("export.dry_run"))

    def test_a_target_folder_is_chosen_with_the_program_s_own_folder_choice(self):
        """Merkliste 112: Choose... opens the own folder choice in place of the form, not Windows' dialog; it starts
        at the typed folder (or the nearest that exists), and Cancel brings the form back unchanged."""
        card = self.roms.parent / "card"
        (card / "ROMs").mkdir(parents=True)
        window = self.page()
        window.new_profile()
        form = window.profile_form
        form.games_dir.set(str(card / "ROMs" / "not yet"))
        with mock.patch("tkinter.filedialog.askdirectory", side_effect=AssertionError("Windows dialog")):
            form._choose_folder(form.games_dir)
        panel = form.choosing
        self.assertIsNotNone(panel)
        self.assertFalse(form.frame.winfo_manager())  # the folder choice in place of the form
        self.assertEqual(Path(panel.path.get()), card / "ROMs")
        panel.close()
        self.assertIsNone(form.choosing)
        self.assertTrue(form.frame.winfo_manager())
        self.assertEqual(form.games_dir.get(), str(card / "ROMs" / "not yet"))
        form._choose_folder(form.esde_dir)  # empty: starts at the home folder
        form.choosing.path.set(str(card))
        form.choosing.choose()
        self.assertEqual(form.esde_dir.get(), str(card))
        self.assertIsNone(form.choosing)
        self.assertIsNone(window.folder_panel)  # the window opened no folder
        self.assertIs(window.profile_form, form)
        window.close_profile_form()

    def test_the_form_scrolls_in_a_low_window_and_save_stays_visible(self):
        """Merkliste 118: without a scroll bar the lower fields and Save could not be reached."""
        window = self.page()
        window.root.deiconify()  # only a shown canvas moves what lies in it
        window.root.geometry("1100x450")
        window.change_font_size(5)
        window.new_profile()
        form, area = window.profile_form, window.profile_form.area
        for _ in range(3):
            window.root.update()
        self.assertTrue(area.scrolls())
        self.assertLessEqual(form.buttons.winfo_rooty() + form.buttons.winfo_height(),
                             window.middle.winfo_rooty() + window.middle.winfo_height())
        self.assertEqual(area.canvas.yview()[0], 0)
        area._wheel(mock.Mock(delta=-120))
        self.assertGreater(area.canvas.yview()[0], 0)
        area.canvas.yview_moveto(0)
        area.see(form.genres)  # as when Tab reaches it
        self.assertGreater(area.canvas.yview()[0], 0)
        window.root.update()
        self.assertLess(form.genres.winfo_rooty(), area.canvas.winfo_rooty() + area.canvas.winfo_height())
        window.change_font_size(-100)
        window.root.geometry("1100x1000")
        for _ in range(3):
            window.root.update()
        self.assertFalse(area.scrolls())  # everything fits: no scroll bar
        self.assertEqual(area.canvas.yview()[0], 0)
        window.close_profile_form()

    def test_a_new_profile_is_saved_from_its_form_and_the_rows_show_what_it_takes(self):
        import workbench_profiles

        window = self.page()
        window.new_profile()
        form = window.profile_form
        self.assertIsNotNone(form)
        self.assertFalse(window.golden_panel.frame.winfo_manager())  # the form in place of the rows
        form.name.set("Only snes")
        form.platforms.checked.add("snes")
        with mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
            window.save_profile()
        error.assert_not_called()
        self.assertIsNone(window.profile_form)
        self.assertEqual([item.name for item in workbench_profiles.load_profiles(self.roms)], ["Only snes"])
        panel = window.golden_panel
        self.assertEqual(panel.profile.platforms, ["snes"])
        self.assertEqual(panel.tree.set("nes", "taken"), "0 of 2")
        self.assertEqual(panel.tree.set("snes", "taken"), "1 of 1")
        self.assertIn("Profile Only snes", panel.summary.cget("text"))

    def test_platforms_and_genres_stand_side_by_side_as_wide_as_their_longest_entry(self):
        """Merkliste 34: on a wide window the lists stay together on the left; the free room is on the right."""
        from tkinter import font as tkfont

        window = self.make_window(self.roms)
        window.root.geometry("1800x900")
        window.open_folder(self.roms)
        window._g_key()
        window.new_profile()
        form = window.profile_form
        window.root.update()
        font = tkfont.nametofont("TkDefaultFont")
        for tree in (form.platforms, form.genres):
            longest = max(font.measure("☑ " + name) for name in tree.names.values())
            self.assertGreaterEqual(tree.column("#0", "width"), longest)
        platforms_end = form.platforms.winfo_rootx() + form.platforms.winfo_width()
        gap = form.genres.winfo_rootx() - platforms_end
        self.assertLess(gap, 60)  # the platform's scroll bar and a small margin between them
        free = form.frame.winfo_rootx() + form.frame.winfo_width() - (form.genres.winfo_rootx()
                                                                       + form.genres.winfo_width())
        self.assertGreater(free, 300)  # the room left over stays on the right
        window.close_profile_form()

    def test_the_form_ticks_the_metadata_a_game_must_have(self):
        import workbench_profiles

        window = self.page()
        window.new_profile()
        form = window.profile_form
        self.assertEqual(list(form.metadata), list(workbench_profiles.PROFILE_METADATA))
        form.name.set("Rated")
        form.metadata["rating"].set(True)
        with mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
            window.save_profile()
        error.assert_not_called()
        self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].metadata, ["rating"])
        window.edit_profile()
        self.assertTrue(window.profile_form.metadata["rating"].get())
        self.assertFalse(window.profile_form.metadata["video"].get())
        window.close_profile_form()

    def test_a_wrong_value_keeps_the_form_open(self):
        window = self.page()
        window.new_profile()
        window.profile_form.name.set("Old")
        window.profile_form.year_from.set("nineteen")
        with mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
            window.save_profile()
        self.assertIn("is no year", error.call_args.args[1])
        self.assertIsNotNone(window.profile_form)
        window.close_profile_form()  # Esc
        self.assertTrue(window.golden_panel.frame.winfo_manager())

    def test_p_goes_through_the_profiles_e_edits_and_delete_asks_first(self):
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("A", "batocera"))
        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("B", "batocera", year_to=1980))
        window = self.page()
        panel = window.golden_panel
        self.assertIsNone(panel.profile)
        window._p_key()
        self.assertEqual(panel.profile.name, "A")
        window._p_key()
        self.assertEqual(panel.profile.name, "B")
        self.assertEqual(panel.tree.set("nes", "taken"), "0 of 2")  # the NES came out in 1983
        window.edit_profile()
        self.assertEqual(window.profile_form.year_to.get(), "1980")
        window.profile_form.name.set("C")
        window.save_profile()
        self.assertEqual([item.name for item in workbench_profiles.load_profiles(self.roms)], ["A", "C"])
        self.assertEqual(panel.profile.name, "C")
        with mock.patch("rom_cleanup_workbench_window.messagebox.askyesno", return_value=False):
            window.delete_profile()
        self.assertEqual(len(workbench_profiles.load_profiles(self.roms)), 2)
        with mock.patch("rom_cleanup_workbench_window.messagebox.askyesno", return_value=True):
            window.delete_profile()
        self.assertEqual([item.name for item in workbench_profiles.load_profiles(self.roms)], ["A"])
        self.assertIsNone(panel.profile)
        window._p_key()
        window._p_key()  # after the last one the whole golden copy again
        self.assertIsNone(panel.profile)

    def test_b_exports_the_chosen_profile_into_its_own_folder(self):
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("Snes", "batocera", platforms=["snes"]))
        window = self.page()
        window.choose_profile(0)
        with mock.patch.object(window, "ask", side_effect=[True]) as ask,                 mock.patch("rom_cleanup_workbench_window.messagebox.showinfo") as info:
            window._export_key()
            self.finish(window)
            self.finish(window)
        self.assertEqual(ask.call_count, 1)  # no device to choose: the profile has one
        self.assertIn("exported", info.call_args.args[1])
        target = self.repository.folder / "Targets" / "Batocera" / "Snes"
        files = sorted(path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file())
        self.assertIn("roms/snes/Game (USA).sfc", files)
        self.assertFalse([name for name in files if "/nes/" in name])

    def test_the_folder_view_greys_what_the_profile_leaves_out(self):
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("Snes", "batocera", platforms=["snes"]))
        window = self.page()
        window.choose_profile(0)
        window.golden_panel.tree.selection_set("nes")
        window.golden_panel.open()
        page = window.info_panel
        self.assertEqual(list(page.tree.item("nes/Title (USA).nes", "tags")), ["out"])  # grey
        page.tree.selection_set("nes/Title (USA).nes")
        page.open()  # the game says why
        self.assertIn("not in the profile: platform", window.info_panel.plain_text())

    def test_stars_in_the_form(self):
        import workbench_profiles

        window = self.page()
        window.new_profile()
        window.profile_form.name.set("Good")
        window.profile_form.stars.set("4")
        with mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as error:
            window.save_profile()
        error.assert_not_called()
        self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].min_stars, 4)
        window.edit_profile()
        self.assertEqual(window.profile_form.stars.get(), "4")
        window.close_profile_form()

    def test_choosing_a_profile_shows_a_red_line_while_it_works(self):
        """Merkliste 28: choosing the games reads every gamelist.xml; the window says that it works."""
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("Snes", "batocera", platforms=["snes"]))
        window = self.page()
        shown = []
        original = window._show_banner

        def banner(text, *args):
            label = original(text, *args)
            shown.append((text, label))
            return label

        with mock.patch.object(window, "_show_banner", side_effect=banner):
            window.choose_profile(0)
        self.assertEqual([text for text, _label in shown], ["Choosing the games for Knulli / Batocera according to the profile Snes ..."])
        self.assertFalse(shown[0][1].winfo_exists())  # gone when the work is done
        self.assertEqual(window.golden_panel.tree.set("snes", "taken"), "1 of 1")

    def test_with_a_profile_every_column_fits_beside_from(self):
        """The profile's column comes in: From gives way, so that gamelist and state are not cut off on the right."""
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("All", "batocera"))
        window = self.page()
        window.root.geometry("900x600")
        window.root.update()
        window.choose_profile(0)
        window.root.update()
        tree = window.golden_panel.tree
        used = tree.column("#0", "width") + sum(tree.column(column, "width") for column in tree["displaycolumns"])
        self.assertLessEqual(used, tree.winfo_width())
        self.assertIn("taken", tree["displaycolumns"])
        window.choose_profile(None)  # back to the whole golden copy: From takes the room again
        window.root.update()
        used = tree.column("#0", "width") + sum(tree.column(column, "width") for column in tree["displaycolumns"])
        self.assertLessEqual(used, tree.winfo_width())
        self.assertGreater(used, tree.winfo_width() - 10)

    def games_page(self, window, folder="nes"):
        window.golden_panel.tree.selection_set(folder)
        window.golden_panel.open()
        return window.info_panel

    def test_x_locks_a_game_light_grey_and_k_frees_it(self):
        """Merkliste 29 in the window: x and k on a folder's games of the whole golden copy."""
        import workbench_db
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("All", "batocera"))
        window = self.page()
        page, item = self.games_page(window), "nes/Title (USA).nes"
        page.tree.selection_set(item)
        window.promote_selected()  # k on a game that is not locked
        self.assertIn("is not locked", window.status.get())
        window.demote_selected()  # x
        self.assertEqual(list(page.tree.item(item, "tags")), ["locked"])
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.locked_games(), {item})
        self.assertIn("locked", window.status.get())
        page.open()
        self.assertIn("Locked: no export takes it", window.info_panel.plain_text())
        window.close_info()
        window.close_info()
        window.choose_profile(0)
        self.assertEqual(window.golden_panel.tree.set("nes", "taken"), "1 of 2")
        page = self.games_page(window)
        page.tree.selection_set(item)
        window.promote_selected()  # the lock counts for every export: no profile brings it in
        self.assertIn("locked for every export", window.status.get())
        page.open()
        self.assertIn("locked: goes into no export", window.info_panel.plain_text())
        window.close_info()
        window.close_info()
        window.choose_profile(None)
        page = self.games_page(window)
        page.tree.selection_set(item)
        window.promote_selected()  # k
        self.assertEqual(list(page.tree.item(item, "tags")), [])
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.locked_games(), set())

    def test_x_and_k_with_a_profile_choose_for_it_alone(self):
        """Merkliste 153: the games a rule leaves out were grey, and k did nothing."""
        import workbench_db
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("Rated", "batocera",
                                                                              metadata=["rating"], min_stars=5))
        window = self.page()
        window.choose_profile(0)
        panel, item = window.golden_panel, "nes/Title (USA).nes"
        self.assertEqual(panel.tree.set("nes", "taken"), "0 of 2")
        page = self.games_page(window)
        page.tree.selection_set(item)
        self.assertEqual(list(page.tree.item(item, "tags")), ["out"])
        window.demote_selected()
        self.assertIn("not in the profile Rated anyway", window.status.get())
        window.promote_selected()  # k
        self.assertEqual(list(page.tree.item(item, "tags")), [])
        self.assertIn("is in the profile Rated", window.status.get())
        page.open()
        self.assertIn("brought in by hand", window.info_panel.plain_text())
        window.close_info()
        window.close_info()  # counted again
        self.assertEqual(panel.tree.set("nes", "taken"), "1 of 2")
        self.assertEqual(panel.tree.set("*total*", "taken"), "1 of 3")  # Merkliste 150
        self.assertIn("by hand: 1 in, 0 out", panel.summary.cget("text"))
        self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].by_hand, {item: True})
        with workbench_db.Collection(self.roms) as collection:
            self.assertEqual(collection.locked_games(), set())
        page = self.games_page(window)
        page.tree.selection_set(item)
        window.demote_selected()  # x takes it back: the rules leave it out anyway
        self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].by_hand, {})
        window.close_info()

        panel.tree.selection_set("nes")  # k on the folder: all of it
        with mock.patch.object(window, "ask", return_value=True) as ask:
            window.promote_selected()
        self.assertIn("0 of 2 games are in the profile Rated", ask.call_args.args[2])
        self.assertEqual(panel.tree.set("nes", "taken"), "2 of 2")
        self.assertIn("2 games brought into", window.status.get())
        with mock.patch.object(window, "ask") as ask:
            window.promote_selected()  # nothing left to bring in, but the rules can decide again
        self.assertEqual([value for _text, value in ask.call_args.args[3]], ["rules", None])
        with mock.patch.object(window, "ask", return_value="rules"):
            window.demote_selected()
        self.assertEqual(panel.tree.set("nes", "taken"), "0 of 2")
        window.choose_profile(None)
        with mock.patch.object(window, "ask") as ask:
            window.demote_selected()
        ask.assert_not_called()
        self.assertIn("Choose a profile first", window.status.get())

    def test_cancel_and_esc_ask_before_changes_of_a_profile_are_lost(self):
        """Merkliste 151: ticks were set, Esc pressed, and the profile silently stayed as it was."""
        import workbench_profiles

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("A", "batocera",
                                                                              by_hand={"nes/x.nes": True}))
        window = self.page()
        window.choose_profile(0)
        window.edit_profile()
        with mock.patch.object(window, "ask") as ask:
            window._on_escape()  # nothing changed: no question
        ask.assert_not_called()
        self.assertIsNone(window.profile_form)
        window.edit_profile()
        form = window.profile_form
        form.metadata["video"].set(True)
        form.doubles.current(2)
        with mock.patch.object(window, "ask", return_value=None):
            window.leave_profile_form()  # goes on editing
        self.assertIs(window.profile_form, form)
        with mock.patch.object(window, "ask", return_value="discard"):
            window.leave_profile_form()
        self.assertIsNone(window.profile_form)
        self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].metadata, [])
        window.edit_profile()
        window.profile_form.metadata["video"].set(True)
        window.profile_form.doubles.current(2)
        window.profile_form.name.set("B")
        with mock.patch.object(window, "ask", return_value="save"):
            window.leave_profile_form()
        [profile] = workbench_profiles.load_profiles(self.roms)
        self.assertEqual((profile.name, profile.metadata, profile.doubles), ("B", ["video"], "smaller"))
        self.assertEqual(profile.by_hand, {"nes/x.nes": True})  # the choices by hand stay with it

    def test_a_double_click_opens_every_row_of_a_platform(self):
        """Merkliste 156: on the row of the own folder below its platform only Enter opened it."""
        for item in ("nes", "famicom", "*own*nes"):
            window = self.make_window(self.roms)
            window.open_folder(self.roms)
            panel = window.overview_panel
            panel.tree.item("nes", open=True)
            with mock.patch.object(panel.tree, "identify_row", return_value=item), \
                    mock.patch.object(window, "open_platform") as opened:
                self.assertEqual(panel._open_clicked(mock.Mock(y=0)), "break", item)
            self.assertEqual(opened.call_args.args, (item.removeprefix("*own*"),), item)
        with mock.patch.object(panel.tree, "identify_row", return_value="*total*"):
            self.assertIsNone(panel._open_clicked(mock.Mock(y=0)))

    def test_the_keys_of_the_page_stand_in_one_line(self):
        """Merkliste 152."""
        window = self.page()
        text = window.golden_panel.hint.cget("text")
        self.assertIn("open the folder", text)
        self.assertIn("b export", text)
        self.assertNotIn("\n", text)


class GoldenViewTerminalTests(OverviewTerminalBase):

    async def test_the_golden_copy_page_has_the_buttons_of_the_window(self):
        """Merkliste 103: Profile, New..., Edit..., Delete, Export... as buttons beside the keys."""
        import workbench_db
        import workbench_golden
        import workbench_profiles

        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("All", "batocera"))
        app = self.app(self.roms)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("g")
            await self.settle(app, pilot)
            page = app.screen
            self.assertIsInstance(page, self.tui.GoldenOverviewScreen)
            labels = [str(button.label) for button in page.query("#golden-buttons > Button")]
            self.assertEqual(labels, ["Profile: Whole golden copy (p)", "New...", "Edit...", "Delete", "Export...",
                                      "Scrape...", "Back to the collection (g)"])
            page.query_one("#golden-profile").press()
            await self.settle(app, pilot)
            self.assertEqual(page.profile.name, "All")
            self.assertEqual(str(page.query_one("#golden-profile").label), "Profile: All (p)")
            page.query_one("#golden-new").press()
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.ProfileScreen)

    async def test_buttons_switch_between_the_two_overviews(self):
        """Merkliste 18: "View golden copy (g)" in the overview, "Back to the collection (g)" on the golden copy."""
        import workbench_db
        import workbench_golden

        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        app = self.app(self.roms)
        async with app.run_test(size=(160, 40)) as pilot:
            await self.settle(app, pilot)
            button = app.screen.query_one("#overview-golden-view")
            self.assertEqual(str(button.label), "View golden copy (g)")
            button.press()
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.GoldenOverviewScreen)
            back = app.screen.query_one("#golden-back")
            self.assertEqual(str(back.label), "Back to the collection (g)")
            back.press()
            await self.settle(app, pilot)
            self.assertTrue(app.overview_open())

    async def test_e_edits_a_game_of_the_golden_copy(self):
        """Merkliste 32: e on the games of a folder and in a game's view."""
        import workbench_db
        import workbench_golden

        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("g")
            await pilot.pause()
            golden_table = app.screen.query_one("#golden-table")
            golden_table.move_cursor(row=golden_table.get_row_index("nes"))
            await pilot.press("enter")
            await pilot.pause()
            games_screen = app.screen
            self.assertIsInstance(games_screen, self.tui.GoldenScreen)
            games = games_screen.query_one("#golden-games")
            games.move_cursor(row=games.get_row_index("nes/Title (USA).nes"))
            await pilot.press("e")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.EditScreen)
            app.screen.query_one("#edit-name").value = "Renamed"
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertIs(app.screen, games_screen)
            self.assertEqual(workbench_db.load_game_info(self.roms / "nes")["Title (USA).nes"]["name"], "Renamed")
            self.assertEqual(games_screen.games["nes/Title (USA).nes"].name, "Renamed")
            await pilot.press("enter")  # the game's view
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.GoldenGameScreen)
            await pilot.press("e")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.EditScreen)
            app.screen.query_one("#edit-developer").value = "Dev"
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.GoldenGameScreen)  # its view again, with what was saved
            self.assertIn("Dev  ✎", str(app.screen.query_one("#info-text").render()))
            await pilot.press("escape")
            await pilot.pause()
            self.assertIs(app.screen, games_screen)

    async def test_g_shows_the_golden_copy_and_esc_goes_back(self):
        import workbench_db
        import workbench_golden

        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        app = self.app(self.roms)
        async with app.run_test(size=(140, 30)) as pilot:
            await self.settle(app, pilot)
            table = app.screen.query_one("#overview-table")
            table.move_cursor(row=table.get_row_index("nes"))
            await pilot.press("g")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.GoldenOverviewScreen)  # one row per folder
            self.assertEqual(sorted(app.screen.rows), ["nes", "snes"])
            golden_table = app.screen.query_one("#golden-table")
            golden_table.move_cursor(row=golden_table.get_row_index("nes"))
            await pilot.press("enter")  # the games of nes, in columns
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.GoldenScreen)
            games = app.screen.query_one("#golden-games")
            self.assertIn("nes/Title (USA).nes", app.screen.order)
            names = list(app.screen.order)
            app.screen.sort_by("name")  # a second click on Name: the other way round
            await pilot.pause()
            self.assertEqual(app.screen.order, names[::-1])
            games.move_cursor(row=games.get_row_index("nes/Title (USA).nes"))
            await pilot.press("enter")  # the game
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.GoldenGameScreen)
            self.assertIn("Title (USA).nes", str(app.screen.query_one("#info-text").render()))
            button = app.screen.query_one("#game-export")  # Merkliste 168
            self.assertEqual(str(button.label), "Exclude from export (x)")
            await pilot.click("#game-export")
            await pilot.pause()
            self.assertEqual(str(button.label), "Allow export (k)")
            self.assertIn("Locked", str(app.screen.query_one("#info-text").render()))
            await pilot.press("k")
            await pilot.pause()
            self.assertEqual(str(button.label), "Exclude from export (x)")
            await pilot.press("x")
            await pilot.pause()
            with workbench_db.Collection(self.roms) as collection:
                self.assertEqual(set(collection.locked_games()), {"nes/Title (USA).nes"})
            await pilot.press("k")
            await pilot.pause()
            await pilot.press("enter")  # back to the games
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.GoldenScreen)
            with mock.patch.object(workbench_golden, "open_in_file_manager", return_value=None) as opened:
                await pilot.press("o")
                await pilot.pause()
            opened.assert_called_once()
            await pilot.press("escape")  # back to the rows
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.GoldenOverviewScreen)
            await pilot.press("g")  # back to the overview
            await pilot.pause()
            self.assertTrue(app.overview_open())


class GoldenPageLookTests(GoldenViewTests):
    """The golden copy's page: title and status bar in yellow; folders by manufacturer, oldest console first."""

    def test_bars_turn_yellow_and_back_and_the_rows_are_grouped(self):
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        status = window.status.get()
        window._g_key()
        self.assertEqual(str(window.status_label.cget("style")), "Golden.TLabel")
        self.assertEqual(str(window.title_row.cget("style")), "Golden.TFrame")
        self.assertEqual(window.status.get(), "2 folder(s) in the golden copy, 3 game(s)")
        tree = window.golden_panel.tree
        self.assertEqual(tree.get_children(), ("*maker*Nintendo", "*total*"))
        self.assertEqual(tree.get_children("*maker*Nintendo"), ("nes", "snes"))  # 1983 before 1990
        self.assertEqual(tree.selection(), ("nes",))
        window._on_escape()
        self.assertEqual(str(window.status_label.cget("style")), "Highlight.TLabel")
        self.assertEqual(window.status.get(), status)


    def test_the_folder_column_holds_the_longest_name_at_every_font_size(self):
        # Merkliste 124: megadrive was cut off, and zooming on the page left the columns as they were.
        import tkinter.font as tkfont

        import rom_cleanup_workbench_window as window_module
        import workbench_db
        import workbench_golden

        (self.roms / "mastersystem").mkdir()
        self.write("mastersystem", "Game (USA).sms", b"w")
        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window._g_key()
        tree, font = window.golden_panel.tree, tkfont.nametofont("TkDefaultFont")
        style = window_module.ttk.Style(window.root)
        style.configure("Treeview", indent=46)  # as wide as on a scaled 4K screen, where it was cut off
        for steps in (0, 8, -100):
            window.change_font_size(steps)
            window.root.update()
            tree.see("mastersystem")
            window.root.update()
            left, top, width, height = tree.bbox("mastersystem", "#0")
            start = next(x for x in range(left, left + width)
                         if tree.identify_element(x, top + height // 2) == "text")  # right of indent and triangle
            self.assertGreaterEqual(left + width - start, font.measure("mastersystem"), window.font_size)


class GoldenPageLookTerminalTests(OverviewTerminalBase):

    async def test_yellow_bars_and_rows_by_manufacturer(self):
        import workbench_db
        import workbench_golden

        (self.roms / "gb").mkdir()
        (self.roms / "gb" / "Tetris (World).gb").write_bytes(b"t")
        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("g")
            await pilot.pause()
            page = app.screen
            self.assertTrue(page.query_one("#title-row").has_class("golden-bar"))
            self.assertIn("3 folder(s) in the golden copy", str(page.query_one("#status").render()))
            table = page.query_one("#golden-table")
            keys = [key.value for key in table.rows]
            self.assertEqual(keys, ["*maker*Nintendo", "nes", "gb", "snes", "*total*"])  # 1983, 1989, 1990
            self.assertEqual(page.selected().name, "nes")
            await pilot.press("slash", *"tgb", "home", "delete")  # letters stay in the field; Merkliste 143
            await pilot.pause()
            self.assertEqual([key.value for key in table.rows], ["*maker*Nintendo", "gb", "*total*"])
            await pilot.press("enter")  # to the table, opens nothing
            await pilot.pause()
            self.assertIs(app.screen, page)
            self.assertIs(page.focused, table)
            await pilot.press("escape")  # clears the filter first
            await pilot.pause()
            self.assertIs(app.screen, page)
            self.assertEqual(len(table.rows), 5)


class NumberTerminalTests(OverviewTerminalBase):

    async def test_the_number_key_in_the_terminal(self):
        """Merkliste 146."""
        import workbench_db
        import workbench_golden

        (self.roms / "nes" / "057 - Robocop (USA).nes").write_bytes(b"robocop")
        workbench_db.overview(self.roms, self.config)
        build = lambda: workbench_golden.run_golden(  # noqa: E731
            workbench_golden.golden_plan(self.roms, self.config, scan=True))
        build()
        golden = workbench_golden.golden_folder(self.roms) / "nes"
        self.assertTrue((golden / "Robocop (USA).nes").is_file())
        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("g")
            await pilot.pause()
            table = app.screen.query_one("#golden-table")
            table.move_cursor(row=table.get_row_index("nes"))
            await pilot.press("enter")
            await pilot.pause()
            table = app.screen.query_one("#golden-games")
            table.move_cursor(row=table.get_row_index("nes/Robocop (USA).nes"))
            await pilot.press("number_sign")
            await pilot.pause()
            self.assertTrue(app.question_open())
            await pilot.press("enter")  # this number stays
            await pilot.pause()
            self.assertFalse(app.question_open())
        build()
        self.assertTrue((golden / "057 - Robocop (USA).nes").is_file())
        self.assertFalse((golden / "Robocop (USA).nes").exists())


class ProfilePageTerminalTests(OverviewTerminalBase):
    """Merkliste 8 in the terminal: profiles on the golden copy's page (p, +, e, Del, b)."""

    async def golden_page(self, app, pilot):
        import workbench_db
        import workbench_golden

        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        await self.settle(app, pilot)
        await pilot.press("g")
        await pilot.pause()
        self.assertIsInstance(app.screen, self.tui.GoldenOverviewScreen)
        return app.screen

    def taken(self, page, folder):
        table = page.query_one("#golden-table")
        return str(table.get_cell(folder, "taken")).strip()

    async def test_the_form_s_lists_stand_side_by_side_on_the_left(self):
        """Merkliste 34: on a wide terminal platforms and genres stay together; the free room is on the right."""
        app = self.app(self.roms)
        async with app.run_test(size=(220, 40)) as pilot:
            await self.golden_page(app, pilot)
            await pilot.press("plus")
            await pilot.pause()
            platforms = app.screen.query_one("#profile-platforms-box")
            genres = app.screen.query_one("#profile-genres-box")
            self.assertLess(genres.region.x - platforms.region.right, 4)
            self.assertGreater(220 - genres.region.right, 60)
            longest = max(len(option.prompt.plain) for option in
                          app.screen.query_one("#profile-genres")._options)
            self.assertGreaterEqual(genres.region.width, longest + 4)  # no entry is cut off

    async def test_the_form_stores_the_folders_of_the_export(self):
        """Merkliste 35 in the terminal: the folders are typed."""
        import workbench_profiles
        from textual.widgets import Input, Select

        card = str(self.roms.parent / "card" / "ROMs")
        app = self.app(self.roms)
        async with app.run_test(size=(160, 50)) as pilot:
            await self.golden_page(app, pilot)
            await pilot.press("plus")
            await pilot.pause()
            app.screen.query_one("#profile-name", Input).value = "Card"
            app.screen.query_one("#profile-backend", Select).value = "anbernic_android"
            app.screen.query_one("#profile-games-dir", Input).value = card
            await pilot.press("ctrl+s")
            await pilot.pause()
        [profile] = workbench_profiles.load_profiles(self.roms)
        self.assertEqual((profile.games_dir, profile.esde_dir), (card, None))

    async def test_a_target_folder_is_chosen_with_the_folder_choice(self):
        """Merkliste 112: the button behind the field opens the program's folder choice at the typed folder; the
        chosen folder goes into the field, Esc leaves it as it was."""
        from textual.widgets import Input

        card = self.roms.parent / "card"
        (card / "ROMs").mkdir(parents=True)
        app = self.app(self.roms)
        async with app.run_test(size=(160, 50)) as pilot:
            await self.golden_page(app, pilot)
            await pilot.press("plus")
            await pilot.pause()
            form = app.screen
            form.query_one("#profile-games-dir", Input).value = str(card / "ROMs" / "not yet")
            form.choose_folder("profile-games-dir")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.FolderScreen)
            self.assertEqual(Path(app.screen.start), card / "ROMs")
            await pilot.press("escape")
            await pilot.pause()
            self.assertIs(app.screen, form)
            self.assertEqual(form.query_one("#profile-games-dir", Input).value, str(card / "ROMs" / "not yet"))
            await pilot.click("#profile-esde-dir-choose")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.FolderScreen)
            app.screen.dismiss(card)
            await pilot.pause()
            self.assertIs(app.screen, form)
            self.assertEqual(form.query_one("#profile-esde-dir", Input).value, str(card))

    async def test_the_short_fields_can_be_told_apart(self):
        """Merkliste 111: year, size and stars stand one under the other; each has its own width and, when empty,
        a grey word, so that they do not look like one field three rows high."""
        from textual.widgets import Input

        app = self.app(self.roms)
        async with app.run_test(size=(125, 36)) as pilot:
            await self.golden_page(app, pilot)
            await pilot.press("plus")
            await pilot.pause()
            fields = [app.screen.query_one(f"#profile-{name}", Input) for name in ("year-from", "size", "stars")]
            self.assertEqual([field.region.height for field in fields], [1, 1, 1])
            self.assertEqual(len({field.region.width for field in fields}), 3)
            self.assertEqual([field.region.y - fields[0].region.y for field in fields], [0, 1, 2])
            self.assertEqual([field.placeholder for field in fields], ["from", "GB", "stars"])
            self.assertEqual(app.screen.query_one("#profile-year-to", Input).placeholder, "to")

    async def test_both_lists_of_the_form_begin_in_the_same_row(self):
        """Merkliste 110: the genres' heading wraps in its narrow column; the platforms' list still begins in the
        same row as the genres'."""
        app = self.app(self.roms)
        async with app.run_test(size=(160, 50)) as pilot:
            await self.golden_page(app, pilot)
            await pilot.press("plus")
            await pilot.pause()
            await pilot.pause()
            headings = list(app.screen.query(".profile-list-label"))
            self.assertGreater(max(heading.size.height for heading in headings), 1)  # it does wrap here
            platforms = app.screen.query_one("#profile-platforms")
            genres = app.screen.query_one("#profile-genres")
            self.assertEqual(platforms.region.y, genres.region.y)

    async def test_plus_makes_a_profile_p_chooses_e_edits_and_del_deletes(self):
        import workbench_profiles
        from textual.widgets import Input, SelectionList

        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            page = await self.golden_page(app, pilot)
            await pilot.press("plus")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.ProfileScreen)
            app.screen.query_one("#profile-name", Input).value = "Only snes"
            app.screen.query_one("#profile-platforms", SelectionList).select("snes")
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertIs(app.screen, page)
            self.assertEqual(page.profile.name, "Only snes")
            self.assertEqual((self.taken(page, "nes"), self.taken(page, "snes")), ("0 of 1", "1 of 1"))
            self.assertIn("Profile Only snes", str(page.query_one("#golden-summary").render()))
            await pilot.press("p")  # after the last one the whole golden copy again
            await pilot.pause()
            self.assertIsNone(page.profile)
            await pilot.press("e")  # no profile chosen: nothing to edit
            await pilot.pause()
            self.assertIs(app.screen, page)
            await pilot.press("p")
            await pilot.press("e")
            await pilot.pause()
            app.screen.query_one("#profile-year-to", Input).value = "nineteen"
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)  # no year: the form stays
            self.assertIn("is no year", str(app.screen.query_one("#question-text").render()))
            app.screen.query_one("#answer-0").press()
            await pilot.pause()
            app.screen.query_one("#profile-year-to", Input).value = "1990"
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].year_to, 1990)
            await pilot.press("delete")
            await pilot.pause()
            app.screen.query_one("#answer-0").press()  # yes
            await pilot.pause()
            self.assertIs(app.screen, page)
            self.assertEqual(workbench_profiles.load_profiles(self.roms), [])
            self.assertIsNone(page.profile)

    async def test_x_and_k_with_a_profile_and_esc_in_its_form(self):
        """Merkliste 150, 151, 153 and 155 in the terminal."""
        import workbench_profiles
        from textual.widgets import Checkbox, Select

        workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("Rated", "batocera", min_stars=5))
        app = self.app(self.roms)
        async with app.run_test(size=(140, 45)) as pilot:
            page = await self.golden_page(app, pilot)
            await pilot.press("k")  # no profile chosen: nothing happens but a note
            await pilot.pause()
            self.assertIs(app.screen, page)
            await pilot.press("p")
            await app.workers.wait_for_complete()
            await pilot.pause()
            table = page.query_one("#golden-table")
            self.assertEqual(self.taken(page, "nes"), "0 of 1")
            table.move_cursor(row=table.get_row_index("nes"))
            await pilot.press("k")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)
            await pilot.press("enter")  # bring all in
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()
            self.assertEqual(self.taken(page, "nes"), "1 of 1")
            self.assertEqual(self.taken(page, page.TOTAL), "1 of 2")
            table.move_cursor(row=table.get_row_index("nes"))
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("x")  # the one game, out again
            await pilot.pause()
            self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].by_hand, {})
            await pilot.press("escape")
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()
            self.assertEqual(self.taken(page, "nes"), "0 of 1")
            await pilot.press("e")
            await pilot.pause()
            form = app.screen
            form.query_one("#profile-metadata-video", Checkbox).value = True
            form.query_one("#profile-doubles", Select).value = "larger"
            await pilot.pause()
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.QuestionScreen)
            await pilot.press("escape")  # goes on editing
            await pilot.pause()
            self.assertIs(app.screen, form)
            form.action_cancel()
            await pilot.pause()
            app.screen.query_one("#answer-0").press()  # save
            await pilot.pause()
            [profile] = workbench_profiles.load_profiles(self.roms)
            self.assertEqual((profile.metadata, profile.doubles), (["video"], "larger"))

    async def test_the_form_ticks_the_metadata_a_game_must_have(self):
        import workbench_profiles
        from textual.widgets import Checkbox, Input

        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            await self.golden_page(app, pilot)
            await pilot.press("plus")
            await pilot.pause()
            app.screen.query_one("#profile-name", Input).value = "Described"
            app.screen.query_one("#profile-metadata-description", Checkbox).value = True
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].metadata, ["description"])
            await pilot.press("e")
            await pilot.pause()
            self.assertTrue(app.screen.query_one("#profile-metadata-description", Checkbox).value)
            self.assertFalse(app.screen.query_one("#profile-metadata-players", Checkbox).value)

    async def test_b_exports_the_chosen_profile(self):
        import workbench_profiles

        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("Snes", "batocera",
                                                                                  platforms=["snes"]))
            page = await self.golden_page(app, pilot)
            await pilot.press("p")
            await pilot.press("b")  # no device asked: the profile has one
            await self.settle(app, pilot)
            self.assertIn("Export for Knulli / Batocera", str(app.screen.query_one("#question-text").render()))
            app.screen.query_one("#answer-0").press()
            await self.settle(app, pilot)
            await self.settle(app, pilot)
            self.assertIn("file(s) exported", str(app.screen.query_one("#question-text").render()))
        target = self.repository.folder / "Targets" / "Batocera" / "Snes"
        self.assertTrue((target / "roms" / "snes" / "Game (USA).sfc").is_file())
        self.assertFalse((target / "roms" / "nes").exists())

    async def test_while_a_profile_is_chosen_no_key_acts(self):
        """Merkliste 37, 38 in the terminal: the profile's games are chosen in the background; meanwhile Esc and the
        other keys of the page do nothing and its button is greyed out."""
        import threading

        import workbench_profiles
        from textual.widgets import Button

        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("All", "batocera"))
            page = await self.golden_page(app, pilot)
            release, real = threading.Event(), workbench_profiles.select

            def select(root, profile, **options):  # progress: the platforms counted (Merkliste 82)
                release.wait(10)
                return real(root, profile, **options)

            with mock.patch.object(workbench_profiles, "select", select):
                await pilot.press("p")
                await pilot.pause()
                self.assertTrue(page.busy)
                self.assertTrue(page.query_one("#golden-back", Button).disabled)
                await pilot.press("escape")
                await pilot.press("g")
                await pilot.pause()
                self.assertIs(app.screen, page)
                release.set()
                await self.settle(app, pilot)
            self.assertFalse(page.busy)
            self.assertFalse(page.query_one("#golden-back", Button).disabled)
            self.assertEqual(self.taken(page, "nes"), "1 of 1")
            self.assertIs(app.screen, page)

    async def test_x_locks_a_game_and_k_frees_it(self):
        """Merkliste 29 in the terminal; the profile's figures are counted again on the way back."""
        import workbench_db
        import workbench_profiles
        from textual.widgets import Input

        app = self.app(self.roms)
        async with app.run_test(size=(140, 40)) as pilot:
            workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("All", "batocera"))
            page = await self.golden_page(app, pilot)  # the whole golden copy: the lock counts for every export
            table = page.query_one("#golden-table")
            table.move_cursor(row=table.get_row_index("nes"))
            await pilot.press("enter")
            await pilot.pause()
            games = app.screen
            self.assertIsInstance(games, self.tui.GoldenScreen)
            await pilot.press("x")
            await pilot.pause()
            with workbench_db.Collection(self.roms) as collection:
                self.assertEqual(collection.locked_games(), {"nes/Title (USA).nes"})
            self.assertTrue(games.selected().locked)
            await pilot.press("escape")
            await self.settle(app, pilot)
            self.assertIs(app.screen, page)
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("k")
            await pilot.pause()
            with workbench_db.Collection(self.roms) as collection:
                self.assertEqual(collection.locked_games(), set())
            await pilot.press("x")
            await pilot.pause()
            await pilot.press("escape")  # back to the rows: e there edits the profile (on the games: a game)
            await self.settle(app, pilot)
            await pilot.press("p")
            await self.settle(app, pilot)
            self.assertEqual(self.taken(page, "nes"), "0 of 1")
            await pilot.press("e")  # the form has the stars as well
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#profile-stars", Input).value, "")


class FrontendHelperFileTests(OverviewWindowBase):
    """Merkliste 11: Scan_for_new_games.alg (Batocera, Knulli) is no game, but stays in the golden copy."""

    def test_the_helper_is_copied_but_no_game(self):
        import workbench_db
        import workbench_golden

        (self.roms / "alg").mkdir()
        self.write("alg", "Scan_for_new_games.alg", b"scan")
        self.write("alg", "Mad Dog McCree.alg", b"maddog")
        workbench_db.scan_all(self.roms)
        info = workbench_db.load_game_info(self.roms / "alg")
        self.assertEqual(info["Scan_for_new_games.alg"]["kind"], "no_game")
        with workbench_db.Collection(self.roms) as collection:  # as 0.30 kept it: a game
            collection._db.execute("UPDATE game_info SET kind = 'game' WHERE rom = 'Scan_for_new_games.alg'")
            collection._db.commit()
        workbench_db.scan_all(self.roms, full=True)
        self.assertEqual(workbench_db.load_game_info(self.roms / "alg")["Scan_for_new_games.alg"]["kind"], "no_game")
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        golden = self.repository.folder / "Golden Copy" / "alg"
        self.assertTrue((golden / "Scan_for_new_games.alg").is_file())
        gamelist = (golden / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("Mad Dog McCree.alg", gamelist)
        self.assertNotIn("Scan_for_new_games", gamelist)

    def test_a_folder_with_only_helper_and_empty_files_holds_no_game(self):
        """Merkliste 45: easyrpg of ArkOS holds only Scan_for_new_games.easyrpg, an empty menu.ldb and a log.
        An empty file is no game; a folder with nothing else is no game folder, and what an earlier build copied
        of it leaves the golden copy."""
        import workbench_db
        import workbench_golden

        (self.roms / "easyrpg" / "EASYRPG").mkdir(parents=True)
        self.write("easyrpg", "Scan_for_new_games.easyrpg", b"#!/bin/bash\n")
        self.write("easyrpg", "menu.ldb", b"")
        self.write("easyrpg", "easyrpg_log.txt", b"log")
        self.write("easyrpg", "Game.easyrpg", b"game")  # a game at first: the folder reaches the golden copy
        workbench_db.scan_all(self.roms)
        self.assertEqual(workbench_db.load_game_info(self.roms / "easyrpg")["menu.ldb"]["kind"], "no_game")
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        golden = self.repository.folder / "Golden Copy" / "easyrpg"
        self.assertTrue((golden / "Game.easyrpg").is_file())
        rows = {row.name: row for row in workbench_golden.golden_overview(self.roms)}
        self.assertEqual(rows["easyrpg"].games, 1)  # the game, not menu.ldb

        (self.roms / "easyrpg" / "Game.easyrpg").unlink()
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertFalse(rows["easyrpg"].has_games)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertFalse(outcome.errors)
        self.assertFalse([path for path in golden.rglob("*") if path.is_file()] if golden.exists() else [])
        self.assertNotIn("easyrpg", {row.name for row in workbench_golden.golden_overview(self.roms)})

    def test_a_folder_with_only_emulator_settings_holds_no_game(self):
        """Merkliste 89: astrocde of R36Ultra holds only mame/cfg/astrocde.cfg and default.cfg."""
        import workbench_db
        import workbench_golden

        (self.roms / "astrocde" / "mame" / "cfg").mkdir(parents=True)
        self.write("astrocde", "mame/cfg/astrocde.cfg", b"<mameconfig/>")
        self.write("astrocde", "mame/cfg/default.cfg", b"<mameconfig/>")
        workbench_db.overview(self.roms, self.config)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertFalse(outcome.errors)
        self.assertFalse((self.repository.folder / "Golden Copy" / "astrocde").exists())
        self.assertNotIn("astrocde", {row.name for row in workbench_golden.golden_overview(self.roms)})

    def test_daphne_games_go_into_the_golden_copy_with_their_roms(self):
        """Merkliste 90: a Daphne game is a folder ace.daphne with its ROM in roms/ace.zip; the golden copy had
        the .daphne folders but neither roms/ (no game starts) nor the gamelist.xml (0 games)."""
        import workbench_db
        import workbench_export
        import workbench_golden

        for game in ("ace", "lair"):
            (self.roms / "daphne" / f"{game}.daphne").mkdir(parents=True)
            self.write("daphne", f"{game}.daphne/{game}.dat", b"dat")
            self.write("daphne", f"{game}.daphne/{game}.txt", b"framefile")
        (self.roms / "daphne" / "roms").mkdir()
        self.write("daphne", "roms/ace.zip", b"zip ace")
        self.write("daphne", "roms/lair.zip", b"zip lair")
        (self.roms / "daphne" / "boxart").mkdir()
        self.write("daphne", "boxart/ace.png", b"png")
        (self.roms / "daphne" / "gamelist.xml").write_text(
            "<gameList><game><path>./ace.daphne</path><name>Space Ace</name><image>./boxart/ace.png</image></game>"
            "<game><path>./lair.daphne</path><name>Dragon's Lair</name></game></gameList>", encoding="utf-8")
        self.assertEqual(workbench_db.collection_subfolders(self.roms / "daphne"), [])
        workbench_db.overview(self.roms, self.config)
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertFalse(outcome.errors)
        golden = self.repository.folder / "Golden Copy" / "daphne"
        for relative in ("ace.daphne/ace.dat", "roms/ace.zip", "roms/lair.zip", "boxart/ace.png", "gamelist.xml"):
            self.assertTrue((golden / relative).is_file(), relative)
        rows = {row.name: row for row in workbench_golden.golden_overview(self.roms)}
        self.assertEqual(rows["daphne"].games, 2)
        # Merkliste 97: its page lists the two folders as games, with the gamelist.xml copied as it is
        page = workbench_golden.golden_page(self.roms, "daphne")
        games = {game.file: game for game in page.games}
        self.assertEqual(set(games), {"ace.daphne", "lair.daphne"})
        self.assertEqual(games["ace.daphne"].name, "Space Ace")
        self.assertEqual(games["ace.daphne"].size, len(b"dat") + len(b"framefile"))
        self.assertEqual(games["ace.daphne"].source_rom, "ace.daphne")
        from translations import tr
        fields = {block[1]: block[2] for block in page.blocks if block[0] == "field"}
        self.assertEqual(fields["gamelist.xml"], tr("golden.view.entries", count=2))
        self.assertEqual(fields[tr("golden.view.games")], "2")
        plan = workbench_export.export_plan(self.roms, "batocera", self.config)
        workbench_export.run_export(plan)
        target = plan.target / "daphne"
        for relative in ("ace.daphne/ace.dat", "roms/ace.zip", "lair.daphne/lair.txt"):
            self.assertTrue((target / relative).is_file(), relative)
        self.assertIn("ace.daphne", (target / "gamelist.xml").read_text(encoding="utf-8"))

    def test_an_empty_file_known_as_a_game_becomes_no_game_at_the_next_scan(self):
        import workbench_db

        (self.roms / "scummvm").mkdir()
        self.write("scummvm", "menu.scummvm", b"")
        self.write("scummvm", "Game.scummvm", b"game")
        workbench_db.scan_all(self.roms)
        with workbench_db.Collection(self.roms) as collection:  # as 0.31 kept it: a game
            collection._db.execute("UPDATE game_info SET kind = 'game' WHERE rom = 'menu.scummvm'")
            collection._db.commit()
        workbench_db.scan_all(self.roms, full=True)
        info = workbench_db.load_game_info(self.roms / "scummvm")
        self.assertEqual((info["menu.scummvm"]["kind"], info["Game.scummvm"]["kind"]), ("no_game", "game"))
        self.assertFalse(workbench_db.has_game_files({"menu.ldb": (0, 1), "Scan_for_new_games.x": (9, 1)}))
        self.assertTrue(workbench_db.has_game_files({"menu.ldb": (0, 1), "Game.x": (9, 1)}))


class ArcadeIntoMameTests(OverviewWindowBase):
    """Merkliste 44: arcade is no platform of its own, it goes into mame by itself. Of two sets of one name with other
    content (other MAME versions), the one that fits MAME 2003-Plus stays, by the DAT the collection brings; a BIOS
    is there once; a profile that names arcade takes mame."""

    DAT = ('<game name="1941"><rom name="a.bin" size="4" crc="1"/><rom name="b.bin" size="3" crc="2"/></game>'
           '<game name="1942"><rom name="c.bin" size="2" crc="3"/></game>'
           '<game name="neogeo"><rom name="sp-s2.sp1" size="4" crc="4"/></game>')

    def setUp(self):
        super().setUp()
        (self.roms / "mame" / "clrmamepro" / "mame2003").mkdir(parents=True)
        (self.roms / "arcade").mkdir()
        (self.roms / "mame" / "clrmamepro" / "mame2003" / "mame2003.dat").write_text(self.DAT, encoding="utf-8")
        self.write_zip("mame", "1941.zip", {"a.bin": b"1234", "b.bin": b"12"})  # a newer MAME: b.bin differs
        self.write_zip("arcade", "1941.zip", {"a.bin": b"1234", "b.bin": b"123"})  # fits the DAT
        self.write_zip("mame", "1942.zip", {"c.bin": b"12"})  # fits the DAT
        self.write_zip("arcade", "1942.zip", {"c.bin": b"1", "d.bin": b"x"})
        self.write_zip("mame", "neogeo.zip", {"sp-s2.sp1": b"bios"})
        self.write_zip("arcade", "neogeo.zip", {"sp-s2.sp1": b"bios"})  # the same BIOS
        self.write_zip("arcade", "only.zip", {"o.bin": b"o"})

    def test_arcade_goes_into_mame_and_the_set_that_fits_mame_2003_plus_stays(self):
        import zipfile

        import workbench_db
        import workbench_golden
        from workbench_platforms import system_of

        self.assertEqual((system_of("arcade"), system_of("mame")), ("mame", "mame"))
        before = CollectionSnapshot(self.roms)
        rows = {row.folder: row for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual((rows["arcade"].merged_into, rows["mame"].sources), ("mame", ["arcade"]))
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertFalse(outcome.errors)
        golden = self.repository.folder / "Golden Copy"
        self.assertFalse((golden / "arcade").exists())
        self.assertEqual(sorted(path.name for path in (golden / "mame").glob("*.zip")),
                         ["1941.zip", "1942.zip", "neogeo.zip", "only.zip"])  # each set and the BIOS once
        with zipfile.ZipFile(golden / "mame" / "1941.zip") as archive:
            self.assertEqual(archive.read("b.bin"), b"123")  # the one from arcade: it fits the DAT
        with zipfile.ZipFile(golden / "mame" / "1942.zip") as archive:
            self.assertEqual(archive.namelist(), ["c.bin"])  # the one from mame
        results = {result.title: result for result in workbench_db.open_platform(self.roms, self.roms / "mame", self.config)}
        marked = results["1941"].marked[0]
        self.assertEqual(marked.path.parent.name, "mame")
        self.assertIn("arcade/1941.zip fits MAME 2003-Plus better", " ".join(marked.notes))
        assert_collection_unchanged(self, before)

    def test_without_a_dat_the_rules_decide_as_before(self):
        import workbench_db

        (self.roms / "mame" / "clrmamepro" / "mame2003" / "mame2003.dat").unlink()
        workbench_db._DAT_PLACES.clear()
        workbench_db.overview(self.roms, self.config)
        workbench_db.scan_all(self.roms)
        results = {result.title: result for result in workbench_db.open_platform(self.roms, self.roms / "mame", self.config)}
        self.assertEqual(results["1941"].keep[0].path.parent.name, "mame")

    def test_the_dat_is_read_by_name_and_size_merged_and_missing_roms_left_out(self):
        import workbench_db

        dat = self.roms / "x.dat"
        dat.write_text('<game name="Clone"><rom name="P.BIN" size="4" merge="p.bin"/><rom name="c.bin" size="2"/>'
                       '<rom name="n.bin" size="1" status="nodump"/></game>', encoding="utf-8")
        self.assertEqual(workbench_db.mame_dat(dat), {"clone": frozenset({("c.bin", 2)})})
        self.assertEqual(workbench_db.mame_dat(None), {})

    def test_a_profile_that_names_arcade_takes_mame(self):
        import workbench_db
        import workbench_golden
        import workbench_profiles

        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        profile = workbench_profiles.Profile("Arcade", "batocera", platforms=["arcade"])
        selection = workbench_profiles.select(self.roms, profile)
        taken = {choice.folder for choice in selection.choices if choice.files and not choice.reason}
        self.assertIn("mame", taken)


class TargetProfileTests(OverviewWindowBase):
    """Merkliste 8: profiles take games from the golden copy by platform, console year, genre and size."""

    def setUp(self):
        super().setUp()
        import workbench_db
        import workbench_golden

        (self.roms / "psx").mkdir()
        self.write("nes", "Contra (USA).nes", b"c" * 1000)
        self.write("nes", "Zelda (USA).nes", b"z" * 2000)
        self.write("nes", "Unrated (USA).nes", b"u" * 500)
        self.write("snes", "F-Zero (USA).sfc", b"f" * 3000)
        self.write("psx", "Tekken (USA).cue", b'FILE "Tekken (USA).bin" BINARY\n  TRACK 01 MODE2/2352\n')
        self.write("psx", "Tekken (USA).bin", b"t" * 4000)
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList>"
            "<game><path>./Contra (USA).nes</path><name>Contra</name><rating>0.8</rating><genre>Shoot'em Up</genre></game>"
            "<game><path>./Zelda (USA).nes</path><name>Zelda</name><rating>0.9</rating><genre>Adventure</genre>"
            "<genreid>512</genreid></game>"
            "<game><path>./Unrated (USA).nes</path><name>Unrated</name><rating>0</rating><genre>Action / Platform</genre></game>"
            "</gameList>", encoding="utf-8")
        (self.roms / "psx" / "gamelist.xml").write_text(
            "<gameList><game><path>./Tekken (USA).cue</path><name>Tekken</name><rating>1</rating>"
            "<genre>Fighting</genre></game></gameList>", encoding="utf-8")
        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))

    def taken(self, **rules):
        import workbench_profiles

        profile = workbench_profiles.Profile("Test", "anbernic_linux", **rules)
        selection = workbench_profiles.select(self.roms, profile)
        return sorted(f"{choice.folder}/{choice.rom}" for choice in selection.taken()), selection

    def test_a_profile_names_what_goes_to_the_target(self):
        """Merkliste 164: what is left out is neither copied nor counted, and a later export takes it away again."""
        import workbench_export
        import workbench_golden
        import workbench_profiles

        for name, size in (("Contra (USA)-image.png", 100), ("Contra (USA)-video.mp4", 5000), ("Contra (USA)-wheel.png", 10)):
            folder = self.roms / "nes" / "images"
            folder.mkdir(exist_ok=True)
            (folder / name).write_bytes(b"m" * size)
        (self.roms / "nes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Contra (USA).nes</path><name>Contra</name><desc>Run.</desc><rating>0.8</rating>"
            "<genre>Shooter</genre><genreid>260</genreid><players>2</players>"
            "<image>./images/Contra (USA)-image.png</image><video>./images/Contra (USA)-video.mp4</video>"
            "<wheel>./images/Contra (USA)-wheel.png</wheel></game></gameList>", encoding="utf-8")
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))

        def export(profile):
            plan = workbench_export.export_plan(self.roms, "batocera", self.config, profile=profile)
            self.assertIsNone(plan.problem)
            outcome = workbench_export.run_export(plan)
            self.assertEqual(outcome.errors, [])
            return plan.target / "nes"

        def size(profile):
            [contra] = [choice for choice in workbench_profiles.select(self.roms, profile).choices
                        if choice.rom == "Contra (USA).nes"]
            return contra.size

        everything = workbench_profiles.Profile("Card", "batocera", platforms=["nes"])
        target = export(everything)
        self.assertEqual(sorted(path.name for path in target.rglob("Contra*-*")),
                         ["Contra (USA)-image.png", "Contra (USA)-video.mp4", "Contra (USA)-wheel.png"])
        self.assertIn("<desc>Run.</desc>", (target / "gamelist.xml").read_text(encoding="utf-8"))
        fewer = workbench_profiles.profile_from_form(
            "Card", "batocera", ["nes"], "", "", "", [], transfer=["rating", "players", "boxart", "image", "manual"])
        self.assertEqual(fewer.leave_out, ["description", "details", "logo", "video", "other"])
        workbench_profiles.save_profile(self.roms, fewer)
        [fewer] = workbench_profiles.load_profiles(self.roms)
        self.assertEqual(size(everything) - size(fewer), 5010)
        export(fewer)
        self.assertEqual([path.name for path in target.rglob("Contra*-*")], ["Contra (USA)-image.png"])
        text = (target / "gamelist.xml").read_text(encoding="utf-8")
        for tag in ("<desc>", "<genre>", "<genreid>", "<video>", "<wheel>"):
            self.assertNotIn(tag, text)
        for tag in ("<name>Contra</name>", "<rating>0.8</rating>", "<players>2</players>", "<image>"):
            self.assertIn(tag, text)

    def test_a_film_counts_as_film_whatever_it_is_called(self):
        from workbench_profiles import transfer_group, transferred

        self.assertEqual([transfer_group(*medium) for medium in (
            ("snap", "a.mp4"), ("snap", "a.png"), ("cover", "a.jpg"), ("marquee", "a.png"), ("map", "a.png"))],
            ["video", "image", "boxart", "logo", "other"])
        item = {"name": "A", "description": "d", "media": {"image": ["a.png"]}, "extra": []}
        self.assertIs(transferred(item, []), item)  # a profile made before: everything, as it did
        self.assertEqual(transferred(item, ["image", "description"]), {"name": "A", "media": {}, "extra": []})
        self.assertEqual(item["description"], "d")

    def test_profiles_are_stored_renamed_and_deleted(self):
        import workbench_profiles

        profile = workbench_profiles.Profile("Bis 1999", "anbernic_linux", year_to=1999, genres=[0x0100])
        workbench_profiles.save_profile(self.roms, profile)
        [loaded] = workbench_profiles.load_profiles(self.roms)
        self.assertEqual((loaded.name, loaded.year_to, loaded.genres, loaded.platforms), ("Bis 1999", 1999, [256], []))
        loaded.name = "Retro"
        workbench_profiles.save_profile(self.roms, loaded, old_name="Bis 1999")
        self.assertEqual([item.name for item in workbench_profiles.load_profiles(self.roms)], ["Retro"])
        with self.assertRaises(ValueError):
            workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("a/b", "batocera"))
        with self.assertRaises(ValueError):
            workbench_profiles.save_profile(self.roms, workbench_profiles.Profile("RETRO", "batocera"))
        workbench_profiles.delete_profile(self.roms, "Retro")
        self.assertEqual(workbench_profiles.load_profiles(self.roms), [])

    def test_games_chosen_by_hand_go_before_the_rules(self):
        """Merkliste 153: also past the size limit and the platforms; a locked game stays out."""
        import workbench_db
        import workbench_export
        import workbench_profiles

        names, selection = self.taken(min_stars=4.4, by_hand={"nes/Unrated (USA).nes": True, "psx/Tekken (USA).cue": False})
        self.assertEqual(names, ["nes/Unrated (USA).nes", "nes/Zelda (USA).nes"])
        self.assertEqual({choice.rom: choice.reason for choice in selection.choices}["Tekken (USA).cue"], "hand")
        names, selection = self.taken(max_bytes=2600, by_hand={"nes/Contra (USA).nes": True, "nes/Unrated (USA).nes": True})
        self.assertEqual(names, ["nes/Contra (USA).nes", "nes/Unrated (USA).nes"])  # they fill it, Zelda has no room
        profile = workbench_profiles.Profile("Hand", "batocera", platforms=["psx"], by_hand={"nes/Contra (USA).nes": True})
        plan = workbench_export.export_plan(self.roms, "batocera", self.config, profile=profile)
        self.assertEqual({platform.folder: sorted(platform.names) for platform in plan.platforms},
                         {"nes": ["Contra (USA).nes"], "psx": ["Tekken (USA).bin", "Tekken (USA).cue"]})
        with workbench_db.Collection(self.roms) as collection:
            collection.set_locked("nes/Contra (USA).nes", True)
        self.assertNotIn("nes/Contra (USA).nes", self.taken(by_hand={"nes/Contra (USA).nes": True})[0])

    def test_of_a_game_there_twice_the_larger_or_the_smaller(self):
        """Merkliste 155: Power Stone 2 as .cdi and as .chd; discs count together, and none is lost."""
        from workbench_profiles import Choice, _one_version

        def left_out(size, files, folder="psx", titles=None, hand=()):
            choices = [Choice(folder, name, [name], [], length, None, None, game_size=length,
                              by_hand=True if name in hand else None) for name, length in files.items()]
            _one_version(choices, {(folder, name): title for name, title in (titles or {}).items()}, size)
            return [choice.rom for choice in choices if choice.reason == "double"]

        stone = {"Power Stone 2 (USA).cdi": 776, "Power Stone 2 (USA).chd": 266, "Power Stone (USA).cdi": 5}
        self.assertEqual(left_out("larger", stone), ["Power Stone 2 (USA).chd"])
        self.assertEqual(left_out("smaller", stone), ["Power Stone 2 (USA).cdi"])
        self.assertEqual(left_out("smaller", stone, hand=["Power Stone 2 (USA).cdi"]), ["Power Stone 2 (USA).chd"])
        discs = {"Game (USA) (Disc 1).chd": 5, "Game (USA) (Disc 2).chd": 5}
        self.assertEqual(left_out("smaller", discs), [])
        self.assertEqual(left_out("smaller", {**discs, "Game (USA) (Disc 1).pbp": 1}), ["Game (USA) (Disc 1).pbp"])
        self.assertEqual(left_out("larger", {**discs, "Game (USA) (Disc 3).pbp": 99}), [])
        self.assertEqual(left_out("smaller", {"Crazy Taxi (USA).cdi": 800, "Crazy Taxi (USA).A1.bin": 1}), [])
        marvel = {"Marvel vs. Capcom 2 (USA).cdi": 780, "Marvel vs. Capcom 2 - New Age of Heroes (USA).chd": 149}
        names = dict(zip(marvel, ("Marvel vs. Capcom 2 : New Age of Heroes", "Marvel vs. Capcom 2 - New Age of Heroes")))
        self.assertEqual(left_out("larger", marvel), [])
        self.assertEqual(left_out("larger", marvel, titles=names), [list(marvel)[1]])
        self.assertEqual(left_out("larger", {"a.zip": 1, "b.zip": 2}, "mame", {"a.zip": "Game", "b.zip": "Game"}), [])
        self.assertEqual(self.taken(doubles="larger")[0], self.taken()[0])  # nothing twice: nothing goes

    def test_a_bios_goes_with_its_folder_whatever_the_profile_asks(self):
        """Merkliste 43: neogeo.zip has no description, but no Neo Geo game starts without it."""
        import workbench_db
        import workbench_golden
        import workbench_profiles

        import zipfile

        (self.roms / "neogeo").mkdir()
        for name in ("neogeo", "mslug", "kof98"):
            with zipfile.ZipFile(self.roms / "neogeo" / f"{name}.zip", "w") as archive:
                archive.writestr(f"{name}.rom", name * 50)
        (self.roms / "neogeo" / "gamelist.xml").write_text(
            "<gameList><game><path>./neogeo.zip</path><name>Neo-Geo</name></game>"
            "<game><path>./mslug.zip</path><name>Metal Slug</name><desc>Run and gun.</desc></game>"
            "<game><path>./kof98.zip</path><name>KOF 98</name></game></gameList>", encoding="utf-8")
        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        profile = workbench_profiles.Profile("Described", "anbernic_android", platforms=["neogeo"],
                                             metadata=["description"])
        selection = workbench_profiles.select(self.roms, profile)
        self.assertEqual([(choice.rom, choice.reason) for choice in selection.choices if choice.folder == "neogeo"],
                         [("kof98.zip", "metadata"), ("mslug.zip", None)])
        self.assertNotIn("neogeo.zip", [choice.rom for choice in selection.choices])  # no game: never left out
        self.assertEqual(selection.files()["neogeo"], {"mslug.zip", "neogeo.zip"})

    def test_a_clone_takes_its_parent_set_along(self):
        """Merkliste 43: a clone does not start without its parent set; the DATs in the golden copy name it."""
        import workbench_db
        import workbench_export
        import workbench_golden
        import workbench_profiles

        import zipfile

        (self.roms / "mame").mkdir()
        for name in ("puckman", "mspacman", "pacplus", "galaga", "galagab"):
            with zipfile.ZipFile(self.roms / "mame" / f"{name}.zip", "w") as archive:
                archive.writestr(f"{name}.rom", name * 50)
        (self.roms / "mame" / "gamelist.xml").write_text(
            "<gameList><game><path>./puckman.zip</path><name>Puck Man</name></game>"
            "<game><path>./mspacman.zip</path><name>Ms. Pac-Man</name><desc>Maze.</desc></game>"
            "<game><path>./pacplus.zip</path><name>Pac-Man Plus</name><desc>Maze.</desc></game>"
            "<game><path>./galaga.zip</path><name>Galaga</name></game>"
            "<game><path>./galagab.zip</path><name>Galaga bootleg</name><desc>Shooter.</desc></game>"
            "</gameList>", encoding="utf-8")
        workbench_db.overview(self.roms, self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        golden = workbench_golden.golden_folder(self.roms)
        (golden / "mame" / "clrmamepro").mkdir()
        (golden / "mame" / "clrmamepro" / "mame.dat").write_text(  # Logiqx XML
            '<?xml version="1.0"?><datafile><game name="puckman"><description>Puck Man</description></game>'
            '<game name="pacplus" cloneof="pacman" romof="pacman"/>'  # a parent of another MAME version
            '<game name="galagab" cloneof="galaga" romof="galaga"/></datafile>', encoding="utf-8")
        (golden / "mame" / "clrmamepro" / "old.dat").write_text(  # clrmamepro's text format
            'clrmamepro (\n\tname "old"\n)\n\ngame (\n\tname mspacman\n\tcloneof puckman\n'
            '\trom ( name a size 1 crc 00000000 )\n)\n\ngame (\n\tname pacplus\n\tcloneof puckman\n)\n',
            encoding="utf-8")
        (golden / "mame" / "Media").mkdir(exist_ok=True)
        (golden / "mame" / "Media" / "ignored.dat").write_text('<game name="galaga" cloneof="galagab"/>')
        self.assertEqual(workbench_profiles.clone_parents(golden, ["mame"]),
                         {"pacplus": ["pacman", "puckman"], "galagab": ["galaga"], "mspacman": ["puckman"]})
        profile = workbench_profiles.Profile("Described", "anbernic_android", platforms=["mame"],
                                             metadata=["description"])
        selection = workbench_profiles.select(self.roms, profile)
        reasons = {choice.rom: (choice.reason, choice.parent_of) for choice in selection.choices}
        self.assertEqual(reasons["puckman.zip"], (None, "mspacman.zip"))
        self.assertEqual(reasons["galaga.zip"], (None, "galagab.zip"))
        self.assertEqual(len(selection.parents()), 2)
        self.assertEqual(selection.orphans, [])
        (golden / "mame" / "galaga.zip").unlink()
        workbench_db.overview(self.roms, self.config)
        with workbench_db.Collection(self.roms) as collection:
            collection.drop_golden_file("mame/galaga.zip")
        selection = workbench_profiles.select(self.roms, profile)
        self.assertEqual(selection.orphans, [("mame", "galagab.zip")])  # its parent is not there at all
        plan = workbench_export.export_plan(self.roms, "anbernic_android", self.config, profile=profile)
        self.assertEqual(plan.parents, 1)
        text = plan.message()
        self.assertIn("1 arcade parent set(s) go along", text)
        self.assertIn("1 clone(s) whose parent set is not in the golden copy", text)
        self.assertIn("mame/galagab.zip", text)

    def test_genres_from_the_number_or_the_text(self):
        from workbench_profiles import genre_matches, genre_number

        self.assertEqual(genre_number({"extra": [("genreid", "1538", {})]}), 1538)
        self.assertEqual(genre_number({"genre": "Shoot'em Up"}), 0x0104)
        self.assertEqual(genre_number({"genre": "Rollenspiel"}), 0x0300)  # the German name of the list
        self.assertEqual(genre_number({"genre": "Action / Platform"}), 0x0101)  # the more exact one
        self.assertIsNone(genre_number({"genre": "Something else"}))
        self.assertTrue(genre_matches(0x0104, {0x0100}))  # Action takes Shoot'em up
        self.assertFalse(genre_matches(0x0100, {0x0104}))  # but Shoot'em up alone not all of Action
        self.assertFalse(genre_matches(None, {0x0100}))

    def test_without_rules_everything_and_a_cue_takes_its_bin(self):
        taken, selection = self.taken()
        self.assertEqual(taken, ["nes/Contra (USA).nes", "nes/Unrated (USA).nes", "nes/Zelda (USA).nes",
                                 "psx/Tekken (USA).cue", "snes/F-Zero (USA).sfc"])
        self.assertEqual(sorted(selection.files()["psx"]), ["Tekken (USA).bin", "Tekken (USA).cue"])

    def test_platforms_years_and_genres_name_what_goes_in(self):
        self.assertEqual(self.taken(platforms=["snes"])[0], ["snes/F-Zero (USA).sfc"])
        self.assertEqual(self.taken(year_to=1990)[0], ["nes/Contra (USA).nes", "nes/Unrated (USA).nes",
                                                       "nes/Zelda (USA).nes", "snes/F-Zero (USA).sfc"])
        taken, selection = self.taken(genres=[0x0100])  # Action with its sub genres; no genre: out
        self.assertEqual(taken, ["nes/Contra (USA).nes", "nes/Unrated (USA).nes", "psx/Tekken (USA).cue"])
        reasons = {choice.rom: choice.reason for choice in selection.choices}
        self.assertEqual((reasons["Zelda (USA).nes"], reasons["F-Zero (USA).sfc"]), ("genre", "genre"))

    def test_a_size_is_filled_by_rating_and_no_rating_comes_last(self):
        taken, selection = self.taken(max_bytes=7000)
        # Tekken 1.0 (4000 + its cue), Zelda 0.9 (2000); Contra 0.8 (1000) no longer fits; Unrated (500)
        # comes last and still fits
        self.assertEqual(taken, ["nes/Unrated (USA).nes", "nes/Zelda (USA).nes", "psx/Tekken (USA).cue"])
        self.assertLessEqual(selection.size(), 7000)
        reasons = {choice.rom: choice.reason for choice in selection.choices}
        self.assertEqual(reasons["Contra (USA).nes"], "size")
        taken, _selection = self.taken(max_bytes=6200)
        self.assertEqual(taken, ["nes/Zelda (USA).nes", "psx/Tekken (USA).cue"])  # nothing else fits

    def test_a_size_limit_is_filled_platform_by_platform(self):
        """Merkliste 79: each platform in turn gives its next best game, so a platform of high ratings does not
        take the whole limit."""
        from workbench_profiles import Choice, _fill_limit

        choices = [Choice("gba", f"g{number}.gba", [], [], 100, 1.0, None) for number in range(5)]
        choices += [Choice("snes", "best.sfc", [], [], 100, 0.8, None), Choice("snes", "good.sfc", [], [], 100, 0.7, None),
                    Choice("nes", "fine.nes", [], [], 100, 0.6, None)]
        _fill_limit(choices, {"snes": 50}, 600)
        taken = sorted(choice.rom for choice in choices if choice.reason is None)
        # gba g0, nes fine, snes best (+50 once); gba g1, snes good: 550; gba g2 no longer fits
        self.assertEqual(taken, ["best.sfc", "fine.nes", "g0.gba", "g1.gba", "good.sfc"])
        self.assertEqual({choice.rom for choice in choices if choice.reason == "size"}, {"g2.gba", "g3.gba", "g4.gba"})

    def test_the_size_counts_only_the_media_the_target_gets(self):
        """Merkliste 81: Anbernic Linux gets one picture per game, Android one per ES-DE folder, Batocera all."""
        from workbench_export import exported_media

        media = {"video": ["v.mp4"], "image": ["i.png"], "boxart": ["b.jpg"], "manual": ["m.pdf"],
                 "screenshot": ["s.png"]}
        self.assertEqual(exported_media("anbernic_linux", media), ["b.jpg"])
        self.assertEqual(sorted(exported_media("anbernic_android", media)), ["b.jpg", "i.png", "m.pdf", "v.mp4"])
        self.assertEqual(sorted(exported_media("batocera", media)), ["b.jpg", "i.png", "m.pdf", "s.png", "v.mp4"])
        self.assertEqual(exported_media("anbernic_linux", {"video": ["v.mp4"]}), [])

    def test_a_subfolder_is_no_helper_file_and_the_platforms_are_counted(self):
        """Merkliste 86: files of nes/HACKS without an entry went along with the first nes game as helper files
        (95 MB of the size limit); Merkliste 88: the status row counts the platforms read."""
        import workbench_db
        import workbench_golden
        import workbench_profiles

        hacks = workbench_golden.golden_folder(self.roms) / "nes" / "HACKS"  # as the golden copy got it before
        hacks.mkdir()
        (hacks / "Hack One.nes").write_bytes(b"h" * 9000)
        (hacks / "Hack Two.nes").write_bytes(b"h" * 9000)
        with workbench_db.Collection(self.roms) as collection:
            for name in ("Hack One.nes", "Hack Two.nes"):
                collection.set_golden_file(f"nes/HACKS/{name}", "nes", f"nes/HACKS/{name}", 9000, 0)
        counted = []
        profile = workbench_profiles.Profile("Test", "muos", max_bytes=10 ** 6)
        selection = workbench_profiles.select(self.roms, profile, progress=lambda *args: counted.append(args))
        self.assertNotIn("HACKS/Hack One.nes", selection.extra.get("nes", []))
        self.assertEqual([(done, total) for _text, done, total in counted], [(1, 3), (2, 3), (3, 3)])
        self.assertIn("nes", counted[0][0])

    def test_the_export_reads_only_the_platforms_of_the_profile(self):
        """Merkliste 76: a profile of nes alone reads no other folder's gamelist.xml."""
        from unittest import mock

        import workbench_export
        import workbench_profiles

        profile = workbench_profiles.Profile("Nur NES", "batocera", platforms=["nes"])
        read = []
        original = workbench_export._golden_info

        def spy(folder):
            read.append(folder.name)
            return original(folder)

        with mock.patch.object(workbench_export, "_golden_info", spy):
            selection = workbench_profiles.select(self.roms, profile, only_taken=True)
        self.assertEqual(set(read), {"nes"})
        self.assertEqual(sorted(choice.folder for choice in selection.taken()), ["nes", "nes", "nes"])
        read.clear()
        with mock.patch.object(workbench_export, "_golden_info", spy):
            workbench_profiles.select(self.roms, profile)  # the profile page: all, for its numbers
        self.assertEqual(set(read), {"nes", "psx", "snes"})

    def test_only_games_with_a_manual(self):
        """Merkliste 75: a manual is a condition of its own."""
        from workbench_db import has_metadata, metadata_score
        from workbench_profiles import PROFILE_METADATA

        self.assertIn("manual", PROFILE_METADATA)
        self.assertTrue(has_metadata("manual", {}, ["manual", "image"]))
        self.assertFalse(has_metadata("manual", {}, ["image"]))
        self.assertEqual(metadata_score({}, ["manual"]), 0)  # no points of its own
        self.assertEqual(self.taken(metadata=["manual"])[0], [])

    def test_only_games_with_the_ticked_metadata(self):
        import workbench_profiles

        # Merkliste 17: a rating above 0 has Contra, Zelda and Tekken; Unrated has 0, F-Zero none at all
        taken, selection = self.taken(metadata=["rating"])
        self.assertEqual(taken, ["nes/Contra (USA).nes", "nes/Zelda (USA).nes", "psx/Tekken (USA).cue"])
        reasons = {choice.rom: choice.reason for choice in selection.choices}
        self.assertEqual((reasons["Unrated (USA).nes"], reasons["F-Zero (USA).sfc"]), ("metadata", "metadata"))
        self.assertEqual(self.taken(metadata=["rating", "description"])[0], [])  # every ticked one
        profile = workbench_profiles.profile_from_form("Rated", "batocera", [], "", "", "", [],
                                                       ["players", "rating", "unknown"])
        self.assertEqual(profile.metadata, ["rating", "players"])
        workbench_profiles.save_profile(self.roms, profile)
        self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].metadata, ["rating", "players"])

    def test_a_medium_or_a_text_counts_as_metadata(self):
        from workbench_db import has_metadata

        self.assertTrue(has_metadata("image", {}, ["screenshot"]))
        self.assertFalse(has_metadata("video", {}, ["image"]))
        self.assertTrue(has_metadata("rating", {"rating": "0.6"}, []))
        self.assertFalse(has_metadata("rating", {"rating": "none"}, []))
        self.assertFalse(has_metadata("description", {"description": "  "}, []))

    def test_the_export_of_a_profile_takes_only_its_games_and_removes_what_it_no_longer_takes(self):
        import workbench_export
        import workbench_profiles

        profile = workbench_profiles.Profile("Fighting", "batocera", genres=[0x0106])
        plan = workbench_export.export_plan(self.roms, "anbernic_linux", self.config, profile=profile)
        self.assertIsNone(plan.problem)
        self.assertEqual(plan.backend, "batocera")  # the profile's device
        self.assertEqual(plan.target, self.repository.folder / "Targets" / "Batocera" / "Fighting" / "roms")
        self.assertIn("Profile Fighting:", plan.message())
        outcome = workbench_export.run_export(plan)
        self.assertEqual(outcome.errors, [])
        base = plan.target.parent
        exported = sorted(path.relative_to(base).as_posix() for path in base.rglob("*")
                          if path.is_file() and path.name != ".rcw-export.json")
        self.assertEqual(exported, ["roms/psx/Tekken (USA).bin", "roms/psx/Tekken (USA).cue", "roms/psx/gamelist.xml"])
        (base / "roms" / "psx" / "mine.txt").write_text("mine", encoding="utf-8")  # not written by the export
        profile.genres = [0x0104]  # now Shoot'em up: Contra
        plan = workbench_export.export_plan(self.roms, "batocera", self.config, profile=profile)
        self.assertEqual(len(plan.deletions), 3)
        self.assertIn("no longer taken", plan.message())
        outcome = workbench_export.run_export(plan)
        self.assertEqual(outcome.removed, 3)
        self.assertTrue((base / "roms" / "nes" / "Contra (USA).nes").is_file())
        self.assertFalse((base / "roms" / "psx" / "Tekken (USA).bin").exists())
        self.assertTrue((base / "roms" / "psx" / "mine.txt").is_file())  # what it did not write stays

    def test_at_least_so_many_stars(self):
        """Merkliste 30: the rating 0 to 1 is 0 to 5 stars; no rating is no star."""
        import workbench_profiles

        taken, selection = self.taken(min_stars=4.5)
        self.assertEqual(taken, ["nes/Zelda (USA).nes", "psx/Tekken (USA).cue"])  # 0.9 and 1.0
        reasons = {choice.rom: choice.reason for choice in selection.choices}
        self.assertEqual((reasons["Contra (USA).nes"], reasons["Unrated (USA).nes"], reasons["F-Zero (USA).sfc"]),
                         ("rating", "rating", "rating"))
        self.assertEqual(self.taken(min_stars=4)[0], ["nes/Contra (USA).nes", "nes/Zelda (USA).nes",
                                                     "psx/Tekken (USA).cue"])
        profile = workbench_profiles.profile_from_form("Good", "batocera", [], "", "", "", [], [], "3,5")
        self.assertEqual(profile.min_stars, 3.5)
        workbench_profiles.save_profile(self.roms, profile)
        self.assertEqual(workbench_profiles.load_profiles(self.roms)[0].min_stars, 3.5)
        for wrong in ("6", "0", "many"):
            with self.assertRaises(ValueError):
                workbench_profiles.profile_from_form("Good", "batocera", [], "", "", "", [], [], wrong)

    def test_a_locked_game_goes_into_no_export_and_leaves_an_earlier_one(self):
        """Merkliste 29: locked by hand on the golden copy's page; it stays in the golden copy."""
        import workbench_export
        import workbench_golden
        import workbench_profiles

        whole = workbench_export.export_plan(self.roms, "batocera", self.config)
        workbench_export.run_export(whole)
        shooters = workbench_profiles.Profile("Shooters", "batocera", genres=[0x0104])
        workbench_export.run_export(workbench_export.export_plan(self.roms, "batocera", self.config, profile=shooters))
        exported = whole.target / "nes" / "Contra (USA).nes"
        in_profile = self.repository.folder / "Targets" / "Batocera" / "Shooters" / "roms" / "nes" / "Contra (USA).nes"
        self.assertTrue(exported.is_file() and in_profile.is_file())

        page = workbench_golden.golden_page(self.roms, "nes")
        contra = next(game for game in page.games if game.file == "Contra (USA).nes")
        self.assertTrue(workbench_golden.lock_game(self.roms, contra, True))
        self.assertFalse(workbench_golden.lock_game(self.roms, contra, True))  # already locked
        self.assertTrue(next(game for game in workbench_golden.golden_page(self.roms, "nes").games
                             if game.file == "Contra (USA).nes").locked)
        taken, selection = self.taken()
        self.assertNotIn("nes/Contra (USA).nes", taken)
        self.assertEqual({choice.rom: choice.reason for choice in selection.choices}["Contra (USA).nes"], "locked")

        plan = workbench_export.export_plan(self.roms, "batocera", self.config)
        self.assertIn(exported, plan.deletions)
        self.assertNotIn("Contra (USA).nes", plan.message().split("no longer")[0].split("\n")[0])
        workbench_export.run_export(plan)
        self.assertFalse(exported.exists())
        self.assertTrue((whole.target / "nes" / "Zelda (USA).nes").is_file())
        self.assertNotIn("Contra", (whole.target / "nes" / "gamelist.xml").read_text(encoding="utf-8"))
        workbench_export.run_export(workbench_export.export_plan(self.roms, "batocera", self.config, profile=shooters))
        self.assertFalse(in_profile.exists())
        self.assertTrue((self.repository.folder / "Golden Copy" / "nes" / "Contra (USA).nes").is_file())

        workbench_golden.lock_game(self.roms, contra, False)  # free again: the next export brings it back
        workbench_export.run_export(workbench_export.export_plan(self.roms, "batocera", self.config))
        self.assertTrue(exported.is_file())


class ExportFolderTests(TargetProfileTests):
    """Merkliste 35: a profile exports into a folder of its own choice (an SD card), warns about games no export
    of it put there, mixes its entries into the gamelist.xml there and never touches what is not its own."""

    def card(self, *parts):
        return self.base / "card" / Path(*parts) if parts else self.base / "card"

    def setUp(self):
        super().setUp()
        self.base = self.roms.parent

    def profile(self, **rules):
        import workbench_profiles

        rules.setdefault("games_dir", str(self.card("roms")))
        return workbench_profiles.Profile("Card", rules.pop("backend", "batocera"), **rules)

    def export(self, profile, fresh=False):
        import workbench_export

        plan = workbench_export.export_plan(self.roms, profile.backend, self.config, profile=profile, fresh=fresh)
        self.assertIsNone(plan.problem)
        return plan, workbench_export.run_export(plan)

    def test_the_planning_lists_folders_asks_no_single_file_and_says_how_far_it_is(self):
        """Merkliste 119: 14,521 media of one platform took 100 s on a NAS, without a word."""
        import workbench_export

        self.export(self.profile())
        read, said, real = [], [], workbench_export._golden_info
        with mock.patch.object(workbench_export, "_golden_info",
                               lambda folder: read.append(folder.name) or real(folder)), \
                mock.patch.object(workbench_export._Listings, "stat", autospec=True,
                                  side_effect=workbench_export._Listings.stat) as asked:
            plan = workbench_export.export_plan(self.roms, "batocera", self.config, profile=self.profile(),
                                                progress=lambda text, done, total: said.append(text))
        self.assertEqual(sorted(read), sorted(set(read)))  # each gamelist.xml once
        self.assertTrue(asked.called)
        self.assertEqual(plan.files, 0)  # sizes and times from the listing: everything is there already
        self.assertTrue([text for text in said if text.startswith("Checking the media: ")])
        self.assertTrue([text for text in said if text.startswith("Checking the target: ")])

    def test_the_folders_are_stored_and_checked(self):
        import workbench_profiles

        profile = workbench_profiles.profile_from_form("Card", "anbernic_android", [], "", "", "", [], [], "",
                                                       str(self.card("ROMs")), str(self.card("ES-DE")))
        workbench_profiles.save_profile(self.roms, profile)
        [loaded] = workbench_profiles.load_profiles(self.roms)
        self.assertEqual((loaded.games_dir, loaded.esde_dir), (str(self.card("ROMs")), str(self.card("ES-DE"))))
        other = workbench_profiles.profile_from_form("Linux", "anbernic_linux", [], "", "", "", [], [], "", "",
                                                     str(self.card("ES-DE")))
        self.assertEqual((other.games_dir, other.esde_dir), (None, None))  # ES-DE's folder is Android's only
        with self.assertRaises(ValueError):
            workbench_profiles.profile_from_form("Card", "batocera", [], "", "", "", [], [], "", "ROMs")

    def test_the_export_goes_into_the_chosen_folder_and_keeps_its_list_there(self):
        import json

        plan, outcome = self.export(self.profile())
        self.assertEqual(outcome.errors, [])
        self.assertEqual(plan.target, self.card("roms"))
        self.assertTrue(self.card("roms", "nes", "Contra (USA).nes").is_file())
        listed = json.loads(self.card("roms", ".rcw-export.json").read_text(encoding="utf-8"))
        self.assertIn("nes/Contra (USA).nes", listed)
        self.assertFalse((self.repository.folder / "Targets" / "Batocera" / "Card").exists())
        self.card("roms", "nes", "Mine (USA).nes").write_bytes(b"mine")
        plan, outcome = self.export(self.profile(platforms=["snes"]))  # nes no longer taken
        self.assertFalse(self.card("roms", "nes", "Contra (USA).nes").exists())
        self.assertTrue(self.card("roms", "nes", "Mine (USA).nes").is_file())  # not its own: stays

    def test_games_no_export_put_there_are_named_before_copying(self):
        import shutil

        import workbench_export

        (self.card("roms", "nes")).mkdir(parents=True)
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"other")
        golden = self.repository.folder / "Golden Copy" / "nes"
        shutil.copy2(golden / "Zelda (USA).nes", self.card("roms", "nes", "Zelda (USA).nes"))  # a copy by hand
        self.card("roms", "nes", "Contra (USA).nes").write_bytes(b"another Contra")  # same name, other content
        plan = workbench_export.export_plan(self.roms, "batocera", self.config, profile=self.profile())
        self.assertEqual(plan.foreign, [("nes", 2)])
        self.assertIn("nes: 2", plan.message())
        self.assertIn("Copy anyway", plan.message())
        workbench_export.run_export(plan)  # copy anyway
        self.assertTrue(self.card("roms", "nes", "Other (USA).nes").is_file())
        self.assertEqual(self.card("roms", "nes", "Contra (USA).nes").read_bytes(), b"c" * 1000)
        again = workbench_export.export_plan(self.roms, "batocera", self.config, profile=self.profile())
        self.assertEqual(again.foreign, [("nes", 1)])  # Contra and Zelda are its own now

    def test_emptying_the_folders_deletes_only_those_it_writes_into(self):
        import workbench_export

        for folder in ("nes", "gba"):
            self.card("roms", folder).mkdir(parents=True)
            self.card("roms", folder, "Other (USA).x").write_bytes(b"other")
        self.card("roms", "nes", "Other (USA).srm").write_bytes(b"save")
        plan = workbench_export.export_plan(self.roms, "batocera", self.config, profile=self.profile())
        self.assertEqual(plan.foreign, [("nes", 1)])
        self.assertIn("nes: 1", workbench_export.foreign_text(plan))
        fresh, outcome = workbench_export.clear_and_export(plan, self.roms, self.config, self.profile())
        self.assertEqual(outcome.errors, [])
        self.assertFalse(self.card("roms", "nes", "Other (USA).x").exists())
        self.assertFalse(self.card("roms", "nes", "Other (USA).srm").exists())
        self.assertTrue(self.card("roms", "nes", "Contra (USA).nes").is_file())
        self.assertTrue(self.card("roms", "gba", "Other (USA).x").is_file())  # a folder it does not write into
        self.assertTrue(fresh.fresh)

    def plan_with_room(self, free, fresh=False):
        import workbench_export

        with mock.patch("workbench_golden._free_space", return_value=free):
            return workbench_export.export_plan(self.roms, "batocera", self.config, profile=self.profile(),
                                                fresh=fresh)

    def test_a_full_card_with_other_games_still_asks(self):
        """Merkliste 128: the space check came first, the question about the games on the card never."""
        import workbench_export

        self.card("roms", "nes").mkdir(parents=True)
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"o" * 50_000)
        plan = self.plan_with_room(10)
        self.assertIsNone(plan.problem)
        self.assertEqual(plan.foreign, [("nes", 1)])
        self.assertTrue(plan.clear_only)
        self.assertEqual(plan.cleared_free, 50_010)
        self.assertEqual([key for key, _value in workbench_export.foreign_choices(plan)],
                         ["export.clear", "settings.cancel"])
        self.assertNotIn("Copy anyway", plan.message())
        self.assertIn("not enough space to copy beside them", plan.message())
        roomy = self.plan_with_room(10 ** 9)
        self.assertFalse(roomy.clear_only)
        self.assertEqual([key for key, _value in workbench_export.foreign_choices(roomy)],
                         ["export.clear", "export.copy_anyway", "settings.cancel"])
        self.assertIn("Copy anyway", roomy.message())

    def test_a_card_too_small_even_when_emptied_deletes_nothing(self):
        import workbench_export

        self.card("roms", "nes").mkdir(parents=True)
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"o" * 20)
        plan = self.plan_with_room(10)
        self.assertIn("would not be enough either", plan.problem)
        self.assertEqual(workbench_export.run_export(plan).copied, 0)
        self.assertTrue(self.card("roms", "nes", "Other (USA).nes").is_file())

    def full_card(self):
        """Merkliste 129: what fills the card lies in folders of platforms the profile does not take."""
        for folder, size in (("nes", 20), ("gba", 900), ("Saturn", 50_000), ("ports", 70_000), ("holiday pictures", 90_000)):
            self.card("roms", folder).mkdir(parents=True)
            self.card("roms", folder, "Other (USA).x").write_bytes(b"o" * size)
        self.card("DCIM").mkdir()
        self.card("DCIM", "picture.jpg").write_bytes(b"p")

    def test_a_card_filled_by_other_platforms_offers_them_one_by_one(self):
        import workbench_export

        self.full_card()
        plan = self.plan_with_room(10)
        self.assertIsNone(plan.problem)
        self.assertTrue(plan.clear_others)
        self.assertFalse(plan.clear_only)
        # only platform folders beside the games, the largest first: no pictures, no ports, nothing outside
        self.assertEqual(plan.others, [("Saturn", 50_000), ("gba", 900)])
        self.assertEqual(plan.missing, plan.cleared_needed - plan.cleared_free)
        self.assertEqual([key for key, _value in workbench_export.foreign_choices(plan)],
                         ["export.choose_others", "settings.cancel"])
        self.assertIn("folders of other platforms", plan.message())
        self.assertEqual([ticked for _text, _possible, ticked in workbench_export.other_choices(plan)], [False, False])
        self.assertFalse(workbench_export.others_suffice(plan, []))
        self.assertTrue(workbench_export.others_suffice(plan, ["Saturn"]))
        self.assertIn("not enough", workbench_export.others_question(plan, ["gba"]))
        text = workbench_export.foreign_text(plan, ["Saturn"])
        self.assertIn("nes: 1", text)
        self.assertIn("Saturn: ", text)
        self.assertNotIn("gba", text)
        fresh, outcome = workbench_export.clear_and_export(plan, self.roms, self.config, self.profile(),
                                                           others=["Saturn", "holiday pictures", "ports"])
        self.assertEqual(outcome.errors, [])
        self.assertFalse(any(self.card("roms", "Saturn").iterdir()))
        self.assertFalse(self.card("roms", "nes", "Other (USA).x").exists())
        self.assertTrue(self.card("roms", "nes", "Contra (USA).nes").is_file())
        for kept in (("roms", "gba", "Other (USA).x"), ("roms", "ports", "Other (USA).x"),
                     ("roms", "holiday pictures", "Other (USA).x"), ("DCIM", "picture.jpg")):
            self.assertTrue(self.card(*kept).is_file(), kept)

    def test_without_games_of_others_in_its_own_folders_only_the_chosen_ones_are_emptied(self):
        import workbench_export

        self.export(self.profile())
        self.card("roms", "nes", "Contra (USA).srm").write_bytes(b"save")
        self.card("roms", "nes", "Contra (USA).nes").unlink()  # to be copied again
        self.card("roms", "gba").mkdir()
        self.card("roms", "gba", "Other (USA).gba").write_bytes(b"o" * 50_000)
        plan = self.plan_with_room(10)
        self.assertEqual((plan.foreign, plan.clear_others), ([], True))
        self.assertNotIn("nes", workbench_export.foreign_text(plan, ["gba"]))
        fresh, outcome = workbench_export.clear_and_export(plan, self.roms, self.config, self.profile(), others=["gba"])
        self.assertEqual(outcome.errors, [])
        self.assertTrue(self.card("roms", "nes", "Contra (USA).srm").is_file())
        self.assertTrue(self.card("roms", "nes", "Contra (USA).nes").is_file())
        self.assertFalse(self.card("roms", "gba", "Other (USA).gba").exists())

    def test_a_card_too_small_says_what_fills_it(self):
        import workbench_export

        self.card("roms", "gba").mkdir(parents=True)
        self.card("roms", "gba", "Other (USA).gba").write_bytes(b"o" * 20)
        with mock.patch.object(workbench_export, "_used_space", return_value=50 * 1024 ** 3):
            plan = self.plan_with_room(10)
        self.assertFalse(plan.clear_others)
        self.assertIn("are missing", plan.problem)
        self.assertIn("gba: 0 KB", plan.problem)
        self.assertIn("Another 51,200 MB", plan.problem)
        self.assertIn("size at most", plan.problem)

    def test_the_question_names_every_folder_that_is_emptied(self):
        import workbench_export

        self.export(self.profile())
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"o")
        plan = workbench_export.export_plan(self.roms, "batocera", self.config, profile=self.profile())
        self.assertEqual(plan.foreign, [("nes", 1)])
        lines = workbench_export.foreign_text(plan).split("\n")
        targets = {platform.target for platform in plan.platforms}
        self.assertGreater(len(targets), 1)
        self.assertEqual(len(lines), len(targets))

    def test_the_exports_own_files_count_again_after_emptying(self):
        self.export(self.profile())
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"o" * 20)
        self.card("roms", "nes", "Contra (USA).nes").write_bytes(b"")  # to be copied again
        own = self.card("roms", "nes", "Zelda (USA).nes").stat().st_size
        plan = self.plan_with_room(0)
        self.assertGreater(own, 0)
        self.assertGreaterEqual(plan.cleared_needed, plan.size + own)

    def test_what_the_export_replaces_counts_as_free(self):
        self.export(self.profile())
        self.card("roms", "nes", "Contra (USA).nes").write_bytes(b"d" * 999)  # 1 byte smaller than the new one
        plan = self.plan_with_room(1)
        self.assertEqual((plan.size, plan.needed), (1000, 1))
        self.assertIsNone(plan.problem)
        self.assertIn("not enough space on the target", self.plan_with_room(0).problem.casefold())

    def test_the_window_lets_choose_the_other_folders_until_they_suffice(self):
        """Merkliste 129."""
        self.full_card()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        answers = ["others", (True, [False, True]), (True, [True, False]), True]
        with mock.patch.object(window, "ask", side_effect=answers) as ask, \
                mock.patch("rom_cleanup_workbench_window.messagebox.showinfo"), \
                mock.patch("rom_cleanup_workbench_window.messagebox.showwarning"), \
                mock.patch("workbench_golden._free_space", side_effect=[10, 10 ** 9]):
            window.export_to("batocera", asked=True, profile=self.profile())
            self.finish(window)
            self.finish(window)
        self.assertEqual(ask.call_count, 4)
        self.assertEqual([ticked for *_rest, ticked in ask.call_args_list[1].kwargs["choices"]], [False, False])
        self.assertIn("not enough", ask.call_args_list[2].args[2])  # gba alone (900 bytes) was too little
        self.assertIn("Saturn", ask.call_args_list[3].args[2])
        self.assertNotIn("gba", ask.call_args_list[3].args[2])
        self.assertFalse(self.card("roms", "Saturn", "Other (USA).x").exists())
        self.assertTrue(self.card("roms", "gba", "Other (USA).x").is_file())
        self.assertTrue(self.card("roms", "nes", "Contra (USA).nes").is_file())

    def test_the_window_deletes_nothing_when_the_choice_is_cancelled(self):
        self.full_card()
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        with mock.patch.object(window, "ask", side_effect=["others", (False, [True, True])]) as ask, \
                mock.patch("workbench_golden._free_space", return_value=10):
            window.export_to("batocera", asked=True, profile=self.profile())
            self.finish(window)
        self.assertEqual(ask.call_count, 2)
        for folder in ("nes", "gba", "Saturn"):
            self.assertTrue(self.card("roms", folder, "Other (USA).x").is_file())

    def test_the_window_asks_on_a_full_card_and_exports_after_emptying(self):
        self.card("roms", "nes").mkdir(parents=True)
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"o" * 50_000)
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        free = [10, 50_010]  # before and after the folders were emptied
        with mock.patch.object(window, "ask", side_effect=["clear", True]) as ask, \
                mock.patch("workbench_golden._free_space", side_effect=lambda _folder: free.pop(0)), \
                mock.patch("rom_cleanup_workbench_window.messagebox.showerror") as failed, \
                mock.patch("rom_cleanup_workbench_window.messagebox.showinfo"):
            window.export_to("batocera", asked=True, profile=self.profile())
            self.finish(window)
            self.finish(window)
        failed.assert_not_called()
        self.assertEqual([key for key, _value in ask.call_args_list[0].args[3]], ["export.clear", "settings.cancel"])
        self.assertFalse(self.card("roms", "nes", "Other (USA).nes").exists())
        self.assertTrue(self.card("roms", "nes", "Contra (USA).nes").is_file())

    def test_emptied_but_still_too_small_is_said(self):
        """The folders could not be emptied completely, or the card filled up meanwhile."""
        import workbench_export

        self.card("roms", "nes").mkdir(parents=True)
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"o" * 50_000)
        plan = self.plan_with_room(10)
        with mock.patch("workbench_golden._free_space", return_value=10):
            fresh, outcome = workbench_export.clear_and_export(plan, self.roms, self.config, self.profile())
        self.assertEqual(outcome.copied, 0)
        self.assertIn("Not enough space on the target", outcome.message(fresh))

    def test_its_entries_are_mixed_into_the_gamelist_the_device_keeps(self):
        import workbench_export

        self.export(self.profile())
        gamelist = self.card("roms", "nes", "gamelist.xml")
        text = gamelist.read_text(encoding="utf-8")
        self.assertIn("Contra", text)
        played = text.replace("<name>Contra</name>",
                              "<name>Contra</name><playcount>7</playcount><favorite>true</favorite>")
        played = played.replace("</gameList>", "<game><path>./Other (USA).nes</path><name>Other</name></game>"
                                               "</gameList>")
        gamelist.write_text(played, encoding="utf-8")
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"other")
        plan, outcome = self.export(self.profile(min_stars=4.5))  # Contra (0.8) and Unrated no longer taken
        self.assertEqual(outcome.errors, [])
        text = gamelist.read_text(encoding="utf-8")
        self.assertIn("<name>Other</name>", text)  # foreign: stays
        self.assertNotIn("Contra", text)  # its own, no longer taken: goes
        self.assertIn("Zelda", text)
        self.assertEqual(self.card("roms", "nes", "gamelist.xml.bak").read_text(encoding="utf-8"), played)
        plan, outcome = self.export(self.profile())  # Contra back: an entry of its own again, the device's fields
        text = gamelist.read_text(encoding="utf-8")
        self.assertIn("<name>Other</name>", text)
        self.assertIn("Contra", text)
        merged = workbench_export.merge_gamelist(
            played, played.replace("<playcount>7</playcount><favorite>true</favorite>", ""),
            self.card("roms", "nes"), {self.card("roms", "nes", "Contra (USA).nes")})
        self.assertIn("<playcount>7</playcount>", merged)  # the device's fields stay with a replaced entry
        self.assertIn("<favorite>true</favorite>", merged)

    def test_a_gamelist_with_only_its_own_entries_goes_with_them(self):
        self.export(self.profile())
        self.assertTrue(self.card("roms", "psx", "gamelist.xml").is_file())
        self.export(self.profile(platforms=["nes"]))
        self.assertFalse(self.card("roms", "psx", "gamelist.xml").exists())
        self.assertTrue(self.card("roms", "psx", "gamelist.xml.bak").is_file())

    def test_android_puts_es_de_into_its_own_folder(self):
        import json

        profile = self.profile(backend="anbernic_android", games_dir=str(self.card("ROMs")),
                               esde_dir=str(self.base / "internal" / "ES-DE"))
        plan, outcome = self.export(profile)
        self.assertEqual(outcome.errors, [])
        self.assertTrue(self.card("ROMs", "nes", "Contra (USA).nes").is_file())
        self.assertTrue((self.base / "internal" / "ES-DE" / "gamelists" / "nes" / "gamelist.xml").is_file())
        self.assertFalse(self.card("ROMs", "nes", "gamelist.xml").exists())
        listed = json.loads((self.base / "internal" / "ES-DE" / ".rcw-export.json").read_text(encoding="utf-8"))
        self.assertIn("gamelists/nes/gamelist.xml", listed)

    def test_the_list_of_an_export_before_is_read_and_moved(self):
        """An export into Targets before Merkliste 35 kept one list beside roms."""
        import json

        import workbench_profiles

        profile = workbench_profiles.Profile("Old", "batocera")
        plan, _outcome = self.export(profile)
        folder = plan.target.parent
        listed = json.loads((plan.target / ".rcw-export.json").read_text(encoding="utf-8"))
        (plan.target / ".rcw-export.json").unlink()
        (folder / ".rcw-export.json").write_text(json.dumps([f"roms/{name}" for name in listed]), encoding="utf-8")
        plan, _outcome = self.export(workbench_profiles.Profile("Old", "batocera", platforms=["snes"]))
        self.assertEqual(plan.foreign, [])
        self.assertFalse((plan.target / "nes" / "Contra (USA).nes").exists())
        self.assertFalse((folder / ".rcw-export.json").exists())
        self.assertTrue((plan.target / ".rcw-export.json").is_file())

    def test_the_window_asks_twice_before_it_empties_the_folders(self):
        import time

        self.card("roms", "nes").mkdir(parents=True)
        self.card("roms", "nes", "Other (USA).nes").write_bytes(b"other")
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        asked = []

        def ask(kind, title, message, buttons, default, *args, **kwargs):
            asked.append((kind, [value for _key, value in buttons]))
            return {1: "clear", 2: True}.get(len(asked), None)

        with mock.patch.object(window, "ask", ask), \
                mock.patch("rom_cleanup_workbench_window.messagebox.showinfo"), \
                mock.patch("rom_cleanup_workbench_window.messagebox.showwarning"):
            window.export_to("batocera", asked=True, profile=self.profile())
            deadline = time.monotonic() + 20
            while (window._busy is not None or len(asked) < 2 or not self.card("roms", "nes", "Contra (USA).nes").exists()) \
                    and time.monotonic() < deadline:
                window.root.update()
                time.sleep(0.01)
        self.assertEqual(asked, [("warning", ["clear", "go", None]), ("warning", [True, False])])
        self.assertFalse(self.card("roms", "nes", "Other (USA).nes").exists())
        self.assertTrue(self.card("roms", "nes", "Contra (USA).nes").is_file())


class IncludedCollectionsTests(CollectionDatabaseBase):
    """Merkliste 50, step 1: another collection is included in the own one, only in the database; its folders
    are platforms with the key "+<name>|<folder>", scanned and shown like the own ones."""

    def setUp(self):
        super().setUp()
        self.write("snes", "Mario (USA).sfc", b"mario")
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        self.other = Path(other.name) / "Paket2"
        (self.other / "SFC").mkdir(parents=True)
        (self.other / "SFC" / "Zelda (USA).sfc").write_bytes(b"zelda")
        (self.other / "gb").mkdir()
        (self.other / "gb" / "Tetris (World).gb").write_bytes(b"tetris")
        (self.other / "gb" / "Kirby (USA).gb").write_bytes(b"kirby")

    def include(self):
        with self.open() as collection:
            collection.add_source("Paket2", self.other)

    def rows(self):
        import workbench_db

        return {row.folder: row for row in workbench_db.overview(self.roms, self.config)}

    def test_a_folder_of_an_included_collection_goes_into_the_own_platform_of_its_system(self):
        import workbench_db

        before, other_before = CollectionSnapshot(self.roms), CollectionSnapshot(self.other)
        self.include()
        workbench_db.scan_all(self.roms)
        rows = self.rows()
        self.assertEqual(rows["+Paket2|SFC"].merged_into, "snes")
        self.assertEqual(rows["+Paket2|SFC"].files, 1)
        self.assertEqual(rows["snes"].files, 2)  # its own and the one of Paket2
        self.assertEqual(rows["snes"].games, 2)
        self.assertEqual(workbench_db.shown_key("+Paket2|SFC"), "Paket2: SFC")
        assert_collection_unchanged(self, before)
        assert_collection_unchanged(self, other_before)

    def test_a_system_only_the_included_collection_has_comes_in_with_its_own_name(self):
        import workbench_db

        self.include()
        workbench_db.scan_all(self.roms)
        row = self.rows()["+Paket2|gb"]
        self.assertIsNone(row.merged_into)
        self.assertEqual(row.games, 2)
        self.assertEqual(workbench_db.golden_target(row), "gb")

    def test_keys_and_paths_go_both_ways_also_after_opening_again(self):
        import workbench_db

        self.include()
        workbench_db.forget_repositories()
        workbench_db._sources.clear()
        with self.open() as collection:
            self.assertEqual(collection.key(self.other / "SFC"), "+Paket2|SFC")
            self.assertEqual(collection.key(self.other / "SFC" / "Hacks"), "+Paket2|SFC/Hacks")
            self.assertEqual(workbench_db.folder_path(self.roms, "+Paket2|SFC/Hacks"), self.other / "SFC" / "Hacks")
            self.assertEqual(workbench_db.folder_path(self.roms, "snes"), self.roms / "snes")
            self.assertEqual(collection.sources(), [("Paket2", self.other)])

    def test_an_unreachable_collection_keeps_its_platforms_and_removing_it_drops_them(self):
        import workbench_db

        self.include()
        workbench_db.scan_all(self.roms)
        away = self.other.with_name("Paket2-away")
        self.other.rename(away)
        self.assertNotIn("+Paket2|gb", self.rows())  # not shown while it cannot be reached ...
        with self.open() as collection:
            self.assertEqual(collection.platform("+Paket2|gb").files, 2)  # ... but nothing is forgotten
        away.rename(self.other)
        self.assertEqual(self.rows()["+Paket2|gb"].games, 2)
        with self.open() as collection:
            self.assertEqual(collection.remove_source("Paket2"), 2)
            self.assertEqual(collection.sources(), [])
            self.assertIsNone(collection.platform("+Paket2|gb").last_scan)
        self.assertEqual(sorted(self.rows()), ["nes", "snes"])
        self.assertTrue((self.other / "gb" / "Tetris (World).gb").is_file())  # the folder itself stays

    def test_a_collection_that_cannot_be_included_is_refused(self):
        with self.open() as collection:
            for name, folder in (("", self.other), ("a|b", self.other), ("a/b", self.other),
                                 ("Own", self.roms / "nes"), ("Repo", self.repository.folder),
                                 ("Gone", self.other / "missing")):
                with self.subTest(name=name, folder=folder), self.assertRaises(ValueError):
                    collection.add_source(name, folder)
            collection.add_source("Paket2", self.other)
            with self.assertRaises(ValueError):
                collection.add_source("paket2", self.other.parent / "elsewhere")
            with self.assertRaises(ValueError):
                collection.add_source("Inner", self.other / "gb")

    def test_each_collection_is_read_in_its_own_family_of_folder_names(self):
        import workbench_db

        for name in ("FC", "MD", "GBA"):
            (self.other / name).mkdir()
            (self.other / name / f"Game {name} (USA).zip").write_bytes(name.encode())
        self.include()
        families = workbench_db.families(["nes", "snes", "+Paket2|SFC", "+Paket2|FC", "+Paket2|MD", "+Paket2|GBA"])
        self.assertEqual(families[None], "es")
        self.assertEqual(families["Paket2"], "stock")
        workbench_db.scan_all(self.roms)
        rows = self.rows()
        self.assertEqual(rows["+Paket2|FC"].merged_into, "nes")
        self.assertEqual(rows["+Paket2|MD"].system, "megadrive")

    def test_on_a_tie_the_own_collection_wins_and_the_game_view_names_the_origin(self):
        import workbench_db
        from workbench_view import shown_name

        self.write("snes", "Zelda (USA).sfc", b"zelda")  # the same content as Paket2's, whose folder is less deep
        self.include()
        workbench_db.scan_all(self.roms)
        self.rows()  # the overview joins Paket2's SFC into snes
        results = workbench_db.open_platform(self.roms, self.roms / "snes", self.config)
        zelda = next(result for result in results if result.title.startswith("Zelda"))
        self.assertEqual([entry.path for entry in zelda.keep], [self.roms / "snes" / "Zelda (USA).sfc"])
        self.assertEqual([entry.path for entry in zelda.marked], [self.other / "SFC" / "Zelda (USA).sfc"])
        self.assertEqual(shown_name(zelda.marked[0], self.roms / "snes"), "Zelda (USA).sfc  [Paket2: SFC]")
        self.assertEqual(shown_name(zelda.keep[0], self.roms / "snes"), "Zelda (USA).sfc")

    def test_a_folder_of_an_included_collection_finds_the_database_of_the_own_one(self):
        import workbench_db

        self.include()
        workbench_db.scan_all(self.roms)
        self.assertEqual(workbench_db.root_of(self.other / "gb"), self.roms)
        self.assertEqual(workbench_db.root_of(self.other / "SFC" / "Hacks"), self.roms)
        self.assertIn("Tetris (World).gb", workbench_db.load_game_info(self.other / "gb"))
        with self.open() as collection:
            collection.remove_source("Paket2")
        self.assertIsNone(workbench_db.root_of(self.other / "gb"))

    def test_a_file_of_the_same_name_and_other_content_gets_the_collections_name_in_the_golden_copy(self):
        import workbench_db
        import workbench_golden

        self.write("snes", "Zelda (USA).sfc", b"the own zelda")
        self.include()
        workbench_db.scan_all(self.roms)
        self.rows()
        results = workbench_db.open_platform(self.roms, self.roms / "snes", self.config)
        zelda = next(result for result in results if result.title.startswith("Zelda"))
        self.assertEqual([entry.path for entry in zelda.keep], [self.roms / "snes" / "Zelda (USA).sfc"])  # a tie
        review = rf.Review(results, self.config, collection_root=self.roms, directory=self.roms / "snes")
        for entry in list(zelda.marked):
            review.promote(zelda, entry)  # k: both stay
        outcome = workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(outcome.errors, [])
        golden = workbench_golden.golden_folder(self.roms) / "snes"
        self.assertEqual((golden / "Zelda (USA).sfc").read_bytes(), b"the own zelda")
        self.assertEqual((golden / "Zelda (USA) [Paket2].sfc").read_bytes(), b"zelda")

    def test_when_the_included_collections_file_wins_the_own_information_goes_with_it(self):
        import workbench_db
        import workbench_golden

        self.write("snes", "Zelda (Japan).sfc", b"japan")  # loses to Paket2's USA file by the region
        (self.roms / "snes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Zelda (Japan).sfc</path><name>The Legend of Zelda</name>"
            "<desc>A long description of the own collection, written with care.</desc><genre>Adventure</genre>"
            "</game></gameList>", encoding="utf-8")
        (self.other / "SFC" / "gamelist.xml").write_text(
            "<gameList><game><path>./Zelda (USA).sfc</path><name>Zelda</name><desc>Short.</desc>"
            "<publisher>Nintendo</publisher><genre>Action</genre></game></gameList>", encoding="utf-8")
        self.include()
        workbench_db.scan_all(self.roms)
        self.rows()
        workbench_db.edit_game(self.roms / "snes", "Zelda (Japan).sfc", {  # the form, only the genre changed by hand
            "name": "The Legend of Zelda", "description": "A long description of the own collection, written with care.",
            "genre": "Action RPG"})
        results = workbench_db.open_platform(self.roms, self.roms / "snes", self.config)
        zelda = next(result for result in results if result.title.startswith("Zelda"))
        self.assertEqual([entry.path for entry in zelda.keep], [self.other / "SFC" / "Zelda (USA).sfc"])
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        text = (workbench_golden.golden_folder(self.roms) / "snes" / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<path>./Zelda (USA).sfc</path>", text)
        self.assertIn("A long description of the own collection", text)  # the longer one wins
        self.assertIn("<publisher>Nintendo</publisher>", text)  # Paket2's own fields stay
        self.assertIn("<genre>Action RPG</genre>", text)  # a change by hand wins
        self.assertIn("<name>Zelda</name>", text)  # a field both have and nobody changed: the winner's

    def test_the_question_before_f12_names_a_collection_that_cannot_be_reached(self):
        import workbench_db
        import workbench_golden

        self.include()
        workbench_db.scan_all(self.roms)
        away = self.other.with_name("Paket2-away")
        self.other.rename(away)
        self.addCleanup(lambda: away.exists() and away.rename(self.other))
        plan = workbench_golden.golden_plan(self.roms, self.config)
        self.assertEqual(plan.away, [("Paket2", self.other)])
        self.assertIn(f"Paket2 ({self.other})", plan.message())

    def test_a_no_games_folder_of_an_included_collection_goes_under_its_own_name(self):
        import workbench_db
        import workbench_golden

        (self.roms / "bios").mkdir()
        self.write("bios", "a.bin", b"own")
        (self.other / "bios").mkdir()
        (self.other / "bios" / "a.bin").write_bytes(b"theirs")
        (self.other / "bios" / "b.bin").write_bytes(b"only theirs")
        self.include()
        for folder in ("bios", "+Paket2|bios"):
            workbench_db.toggle_no_games(self.roms, folder, self.config)
        workbench_db.scan_all(self.roms)
        plan = workbench_golden.golden_plan(self.roms, self.config)
        self.assertFalse([job.path for job in plan.jobs if "|" in job.path])  # no name on Windows
        self.assertIn(("+Paket2|bios", "bios"), plan.platforms)
        workbench_golden.run_golden(plan)
        golden = workbench_golden.golden_folder(self.roms)
        self.assertEqual((golden / "bios" / "a.bin").read_bytes(), b"own")  # the own file stays the own
        self.assertEqual((golden / "bios" / "b.bin").read_bytes(), b"only theirs")

    def test_a_collection_only_for_information_fills_at_f12_and_only_when_something_changed(self):
        import os

        import workbench_db
        import workbench_golden

        donor = self.other.parent / "R11"
        (donor / "snes").mkdir(parents=True)
        (donor / "snes" / "Mario (USA).sfc").write_bytes(b"mario")
        gamelist = donor / "snes" / "gamelist.xml"
        gamelist.write_text("<gameList><game><path>./Mario (USA).sfc</path><name>Mario</name>"
                            "<desc>From R11</desc></game></gameList>", encoding="utf-8")
        with self.open() as collection:
            collection.add_source("R11", donor, workbench_db.METADATA)
            self.assertEqual(collection.sources(), [])  # its games stay out (Merkliste 54)
            self.assertEqual(collection.donors(), [("R11", donor)])
            self.assertIn("R11", workbench_db.listed_sources(collection)[1])
        workbench_db.scan_all(self.roms)
        self.assertNotIn("+R11|snes", self.rows())
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertEqual(plan.enriched, [("R11", 1)])
        self.assertIn("R11", plan.message())
        info = workbench_db.load_game_info(self.roms / "snes")
        self.assertEqual(info["Mario (USA).sfc"]["description"], "From R11")
        self.assertEqual(workbench_golden.golden_plan(self.roms, self.config, scan=True).enriched, [])  # unchanged
        gamelist.write_text(gamelist.read_text(encoding="utf-8").replace("From R11", "From R11, longer now"),
                            encoding="utf-8")
        os.utime(gamelist, ns=(gamelist.stat().st_atime_ns, gamelist.stat().st_mtime_ns + 5_000_000_000))
        self.assertEqual(workbench_golden.golden_plan(self.roms, self.config, scan=True).enriched, [("R11", 1)])
        info = workbench_db.load_game_info(self.roms / "snes")
        self.assertEqual(info["Mario (USA).sfc"]["description"], "From R11, longer now")  # the longer wins
        with self.open() as collection:
            collection.remove_source("R11")  # what it gave goes with it
        info = workbench_db.load_game_info(self.roms / "snes")
        self.assertNotEqual(info["Mario (USA).sfc"].get("description"), "From R11, longer now")

    def test_f12_keeps_the_media_of_another_collection_so_that_it_may_go(self):
        import shutil

        import workbench_db
        import workbench_golden

        donor = self.other.parent / "Old Golden"
        (donor / "snes" / "images").mkdir(parents=True)
        (donor / "snes" / "Mario (USA).sfc").write_bytes(b"mario")
        (donor / "snes" / "images" / "Mario (USA)-image.png").write_bytes(b"box")
        (donor / "snes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Mario (USA).sfc</path><name>Mario</name><desc>Old</desc>"
            "<image>./images/Mario (USA)-image.png</image></game></gameList>", encoding="utf-8")
        with self.open() as collection:
            collection.add_source("Old Golden", donor, workbench_db.METADATA)
        workbench_db.scan_all(self.roms)
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertEqual(len(plan.to_keep), 1)  # Merkliste 66
        self.assertIn(workbench_golden.DONOR_MEDIA_FOLDER, plan.message())
        outcome = workbench_golden.run_golden(plan)
        self.assertEqual((outcome.kept, outcome.errors), (1, []))
        self.assertIn(workbench_golden.DONOR_MEDIA_FOLDER, outcome.message(plan))
        golden = workbench_golden.golden_folder(self.roms)
        shown = [path for path in golden.rglob("*.png")]
        self.assertEqual([path.read_bytes() for path in shown], [b"box"])
        repository = workbench_db.repository_of(self.roms).folder
        kept = list((repository / workbench_golden.DONOR_MEDIA_FOLDER).rglob("Mario (USA)-image.png"))
        self.assertEqual([path.read_bytes() for path in kept], [b"box"])
        with self.open() as collection:
            self.assertEqual(collection.donor_media_to_keep(), [])
        # The other collection goes: the next F12 has everything still and writes nothing again.
        with self.open() as collection:
            collection._db.execute("DELETE FROM sources WHERE name = 'Old Golden'")  # gone, not taken out
            collection._db.commit()
        shutil.rmtree(donor)
        again = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertEqual((again.files, again.deletions, again.missing, again.to_keep), (0, [], [], []))
        self.assertEqual(workbench_golden.golden_states(self.roms, self.config, self.rows().values()).get("snes"),
                         "current")
        self.assertEqual([path.read_bytes() for path in shown], [b"box"])

    def test_a_scrapers_media_folder_without_gamelist_fills_media_and_manuals(self):
        import workbench_db
        import workbench_golden

        donor = self.other.parent / "Scraped"
        images, manuals = donor / "snes" / "downloaded_images", donor / "snes" / "manuals"
        images.mkdir(parents=True)
        manuals.mkdir()
        (images / "Mario (USA)-boxart.png").write_bytes(b"box")
        (images / "Mario (USA)-video.mp4").write_bytes(b"vid")
        (images / "Unknown Game-boxart.png").write_bytes(b"other")
        (manuals / "Mario (USA)_(us).pdf").write_bytes(b"pdf")
        with self.open() as collection:
            collection.add_source("Scraped", donor, workbench_db.METADATA)
        workbench_db.scan_all(self.roms)
        plan = workbench_golden.golden_plan(self.roms, self.config, scan=True)
        self.assertEqual(plan.enriched, [("Scraped", 1)])  # Merkliste 70
        media = workbench_db.load_game_info(self.roms / "snes")["Mario (USA).sfc"]["media"]
        self.assertEqual(sorted(media), ["boxart", "manual", "video"])
        self.assertTrue(media["manual"][0].endswith("Mario (USA)_(us).pdf"))
        self.assertEqual(workbench_golden.golden_plan(self.roms, self.config, scan=True).enriched, [])  # unchanged
        (images / "Mario (USA)-wheel.png").write_bytes(b"wheel")  # a new medium: the folder's time changes
        import os
        os.utime(images, ns=(images.stat().st_atime_ns, images.stat().st_mtime_ns + 5_000_000_000))
        self.assertEqual(workbench_golden.golden_plan(self.roms, self.config, scan=True).enriched, [("Scraped", 1)])

    def test_discarding_a_donor_also_drops_its_kept_media(self):
        import workbench_db
        import workbench_golden

        donor = self.other.parent / "Old Golden"
        (donor / "snes" / "images").mkdir(parents=True)
        (donor / "snes" / "Mario (USA).sfc").write_bytes(b"mario")
        (donor / "snes" / "images" / "Mario (USA)-image.png").write_bytes(b"box")
        (donor / "snes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Mario (USA).sfc</path><name>Mario</name>"
            "<image>./images/Mario (USA)-image.png</image></game></gameList>", encoding="utf-8")
        with self.open() as collection:
            collection.add_source("Old Golden", donor, workbench_db.METADATA)
        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        repository = workbench_db.repository_of(self.roms).folder
        kept = list((repository / workbench_golden.DONOR_MEDIA_FOLDER).rglob("*.png"))
        self.assertEqual(len(kept), 1)
        with self.open() as collection:
            self.assertEqual(collection.enrichment_of("Old Golden", str(donor.absolute()))[1], 1)
            collection.remove_source("Old Golden")
        self.assertFalse(kept[0].exists())

    def test_n_twice_leaves_a_folder_out_and_f12_removes_it_from_the_golden_copy(self):
        import workbench_db
        import workbench_golden

        (self.other / "teamzt").mkdir()
        (self.other / "teamzt" / "arcade.sh.x").write_bytes(b"\x7fELF")
        self.include()
        folder = "+Paket2|teamzt"
        row = workbench_db.toggle_no_games(self.roms, folder, self.config)
        self.assertEqual(row.state, workbench_db.NO_GAMES)
        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        golden = workbench_golden.golden_folder(self.roms)
        self.assertTrue((golden / "teamzt" / "arcade.sh.x").is_file())  # no games: copied whole
        row = workbench_db.toggle_no_games(self.roms, folder, self.config)
        self.assertEqual(row.state, workbench_db.OMITTED)  # Merkliste 64
        plan = workbench_golden.golden_plan(self.roms, self.config)
        self.assertNotIn(folder, [name for name, _golden in plan.platforms])
        self.assertIn("teamzt/arcade.sh.x", plan.deletions)
        workbench_golden.run_golden(plan)
        self.assertFalse((golden / "teamzt" / "arcade.sh.x").exists())
        row = workbench_db.toggle_no_games(self.roms, folder, self.config)
        self.assertNotIn(row.state, workbench_db.NO_GAMES_STATES)  # a third n: a normal folder again

    def test_case_twins_of_an_included_collection_stay_out_and_are_named(self):
        import workbench_db

        self.include()
        real = workbench_db._platform_children

        def children(folder):
            found = real(folder)
            return found + [Path(folder) / "MAME", Path(folder) / "mame"] if Path(folder) == self.other else found

        with mock.patch.object(workbench_db, "_platform_children", children), self.open() as collection:
            with mock.patch.object(sys, "platform", "linux"):  # kept apart there: both come in (Merkliste 134)
                self.assertTrue({self.other / "MAME", self.other / "mame"} <= set(collection.platform_folders()))
                self.assertIsNone(workbench_db.case_hint([], self.roms))
            with mock.patch.object(sys, "platform", "win32"):
                folders = collection.platform_folders()
        self.assertNotIn(self.other / "MAME", folders)
        self.assertNotIn(self.other / "mame", folders)
        self.assertIn(self.other / "gb", folders)
        with mock.patch.object(sys, "platform", "win32"):
            self.assertIn("Paket2: mame / Paket2: MAME", workbench_db.case_hint([], self.roms))

    def test_the_golden_copy_takes_the_games_of_an_included_collection_and_keeps_them_while_it_is_away(self):
        import workbench_db
        import workbench_golden

        self.include()
        workbench_db.scan_all(self.roms)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config))
        golden = workbench_golden.golden_folder(self.roms)
        self.assertTrue((golden / "snes" / "Zelda (USA).sfc").is_file())
        self.assertTrue((golden / "snes" / "Mario (USA).sfc").is_file())
        self.assertTrue((golden / "gb" / "Tetris (World).gb").is_file())
        away = self.other.with_name("Paket2-away")
        self.other.rename(away)
        self.addCleanup(lambda: away.exists() and away.rename(self.other))
        plan = workbench_golden.golden_plan(self.roms, self.config)
        self.assertFalse([path for path in plan.deletions if "Zelda" in path or path.startswith("gb/")],
                         plan.deletions)


class DockerContainerTests(unittest.TestCase):
    """Merkliste 99: the terminal version in a Docker container; the program lies in the image, its
    settings and redundanz_config.json in the folder ROM_CLEANUP_WORKBENCH_CONFIG names (/config)."""

    HERE = Path(__file__).parent

    def paths_with(self, environment: dict) -> list[str]:
        import subprocess

        code = ("import rom_cleanup_workbench as r, workbench_state as s; "
                "print(r.DEFAULT_CONFIG_PATH); print(s.SETTINGS_PATH)")
        env = {key: value for key, value in os.environ.items() if key != "ROM_CLEANUP_WORKBENCH_CONFIG"}
        env.update(environment)
        result = subprocess.run([sys.executable, "-c", code], cwd=self.HERE, env=env, capture_output=True,
                                text=True, check=True)
        return result.stdout.split("\n")[:2]

    def test_the_settings_go_where_the_variable_says(self):
        with tempfile.TemporaryDirectory() as folder:
            config, settings = self.paths_with({"ROM_CLEANUP_WORKBENCH_CONFIG": folder})
            self.assertEqual(Path(config), Path(folder) / "redundanz_config.json")
            self.assertEqual(Path(settings), Path(folder) / "rom_cleanup_workbench_settings.json")

    def test_without_the_variable_they_stay_next_to_the_program(self):
        config, settings = self.paths_with({})
        self.assertEqual(Path(config), self.HERE / "redundanz_config.json")
        self.assertEqual(Path(settings), self.HERE / "rom_cleanup_workbench_settings.json")

    def test_the_image_leaves_out_nothing_the_program_needs(self):
        """.dockerignore keeps tests, documents and this computer's settings out of the image; no module
        the program imports may be among them."""
        ignored = {line.strip() for line in (self.HERE / ".dockerignore").read_text(encoding="utf-8").splitlines()
                   if line.strip() and not line.startswith("#")}
        for name in ("rom_cleanup_workbench_settings.json", "redundanz_config.json", "docs/"):
            self.assertIn(name, ignored)
        program = [path for path in self.HERE.glob("*.py") if path.name not in ignored]
        for path in program:
            for module in re.findall(r"^\s*(?:from|import) (\w+)", path.read_text(encoding="utf-8"), re.M):
                self.assertNotIn(f"{module}.py", ignored, f"{path.name} imports {module}")
        dockerfile = (self.HERE / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("ROM_CLEANUP_WORKBENCH_CONFIG=/config", dockerfile)
        self.assertIn('"/app/rom_cleanup_workbench.py", "--tui"', dockerfile)
        # the container runs with the starting user's ID; files from a Synology share may be the owner's only
        self.assertIn("chmod -R a+rX /app", dockerfile)
        # the NAS's time zone, so that scan times are not in UTC
        script = (self.HERE / "workbench-docker.sh").read_text(encoding="utf-8")
        self.assertIn("-v /etc/localtime:/etc/localtime:ro", script)


class PackagedProgramTests(unittest.TestCase):
    """Merkliste 114 and 116: the packaged program lies in a folder of its installation; its settings go to
    %APPDATA%\\Rom Cleanup Workbench on Windows and to ~/.config/rom-cleanup-workbench on Linux."""

    def folder(self, platform: str, environment: dict) -> Path:
        import workbench_state

        env = {key: value for key, value in os.environ.items()
               if key not in ("ROM_CLEANUP_WORKBENCH_CONFIG", "XDG_CONFIG_HOME", "APPDATA")}
        env.update(environment)
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "platform", platform), \
                mock.patch.object(sys, "frozen", True, create=True):
            return workbench_state.config_folder()

    def test_linux_keeps_the_settings_in_the_xdg_folder(self):
        with tempfile.TemporaryDirectory() as home:
            folder = self.folder("linux", {"XDG_CONFIG_HOME": home})
            self.assertEqual(folder, Path(home) / "rom-cleanup-workbench")
            self.assertTrue(folder.is_dir())

    def test_windows_keeps_the_settings_in_appdata(self):
        with tempfile.TemporaryDirectory() as appdata:
            self.assertEqual(self.folder("win32", {"APPDATA": appdata}), Path(appdata) / "Rom Cleanup Workbench")

    def test_the_variable_wins_also_for_the_package(self):
        with tempfile.TemporaryDirectory() as chosen:
            self.assertEqual(self.folder("linux", {"ROM_CLEANUP_WORKBENCH_CONFIG": chosen}), Path(chosen))


class ScreenScraperBase(CollectionDatabaseBase):
    """Merkliste 163: a server of our own on this computer that plays ScreenScraper. Never the real one."""

    USER = {"maxthreads": "1", "maxrequestspermin": "1000", "maxrequestsperday": "100", "maxrequestskoperday": "20",
            "requeststoday": "3", "requestskotoday": "1"}
    PNG = b"\x89PNG\r\n\x1a\n" + b"picture" * 20
    UNKNOWN = "Erreur : Rom/Iso/Dossier non trouvée !".encode("utf-8")

    def setUp(self):
        super().setUp()
        import http.server
        import urllib.parse

        import workbench_screenscraper

        self.ss = workbench_screenscraper
        self.requests = []  # (page, parameters)
        self.replies = []  # (status, body or dict) in order; the last one stays
        test = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                parts = urllib.parse.urlsplit(self.path)
                test.requests.append((parts.path.strip("/"), dict(urllib.parse.parse_qsl(parts.query))))
                status, body = test.replies.pop(0) if len(test.replies) > 1 else test.replies[0]
                if isinstance(body, dict):
                    body = json.dumps({"header": {}, "response": body}).encode("utf-8")
                self.send_response(status)
                if status == 302:
                    self.send_header("Location", body.decode())
                    body = b""
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}/"
        self.now = 0.0
        self.waits = []

    def wait(self, seconds):
        self.waits.append(seconds)
        self.now += seconds
        return False

    def client(self, **values):
        values = {"url": self.url, "clock": lambda: self.now, "wait": self.wait, **values}
        return self.ss.Client(self.ss.Login("program", "dev secret"), self.ss.Login("player", "my secret"), **values)

    def game(self, content=b"", **values):
        address = ("https://api.screenscraper.fr/api2/mediaJeu.php?devid=program&devpassword=dev%20secret&softname=x"
                   "&ssid=player&sspassword=my%20secret&systemeid=3&jeuid=7&media=box-2D(us)")
        return {"ssuser": dict(self.USER), "jeu": {
            "id": "7", "noms": [{"region": "us", "text": "Title"}, {"region": "jp", "text": "タイトル"}],
            "medias": [{"type": "box-2D", "url": address}],
            "roms": [{"romsha1": hashlib.sha1(content).hexdigest().upper()}], **values}}

    def failure(self, call) -> str:
        with self.assertRaises(self.ss.ScreenScraperError) as caught:
            call()
        return caught.exception.kind

    def some(self):
        return self.ss.Checksums("a", "b", "c", "d", 4)


class ScreenScraperTests(ScreenScraperBase):
    def test_the_certificates_of_other_distributions(self):
        """The Linux package's OpenSSL knows only where Ubuntu keeps them."""
        import ssl

        bundle = self.roms.parent / "ca-bundle.crt"
        bundle.write_text("certificates", encoding="ascii")
        paths = ssl.DefaultVerifyPaths(None, None, "", "/usr/lib/ssl/cert.pem", "", "/usr/lib/ssl/certs")
        with mock.patch.object(self.ss, "CERTIFICATES", ("/nowhere/ca.crt", str(bundle))), \
                mock.patch.object(self.ss.sys, "platform", "linux"), \
                mock.patch.object(ssl, "get_default_verify_paths", return_value=paths), \
                mock.patch.object(ssl.SSLContext, "load_verify_locations") as load:
            context = self.ss.secure_context()
            self.assertIn(mock.call(str(bundle)), load.call_args_list)
            load.reset_mock()
            found = paths._replace(capath="/usr/lib/ssl/certs")
            with mock.patch.object(ssl, "get_default_verify_paths", return_value=found):
                self.ss.secure_context()
            self.assertNotIn(mock.call(str(bundle)), load.call_args_list)
        self.assertEqual((context.verify_mode, context.check_hostname), (ssl.CERT_REQUIRED, True))

    """Merkliste 163, step 1: checksums, requests, errors, limits and the kept answers."""

    # checksums

    def test_checksums_have_the_known_values(self):
        self.write("nes", "check.nes", b"123456789")
        self.write_zip("nes", "check.zip", {"inner.nes": b"123456789"})
        found = self.ss.checksums_of(self.roms / "nes" / "check.nes")
        self.assertEqual((found.crc, found.md5, found.sha1, found.size),
                         ("cbf43926", "25f9e794323b453885f5181f1b624d0b", "f7c3bc1d808e04732adf679965ccc34ca7ae3441", 9))
        self.assertEqual(found.sha256, hashlib.sha256(b"123456789").hexdigest())
        self.assertEqual(self.ss.checksums_of(self.roms / "nes" / "check.zip", "inner.nes"), found)
        self.assertNotEqual(self.ss.checksums_of(self.roms / "nes" / "check.zip"), found)  # the ZIP itself

    def test_the_crc_keeps_its_leading_zeros(self):
        self.write("nes", "empty.nes", b"")
        self.assertEqual(self.ss.checksums_of(self.roms / "nes" / "empty.nes").crc, "00000000")

    def test_unreadable_files_have_no_checksums(self):
        self.write("nes", "broken.zip", b"PK no archive")
        self.write_zip("nes", "good.zip", {"a.nes": b"a"})
        self.assertIsNone(self.ss.checksums_of(self.roms / "nes" / "gone.nes"))
        self.assertIsNone(self.ss.checksums_of(self.roms / "nes" / "broken.zip", "a.nes"))
        self.assertIsNone(self.ss.checksums_of(self.roms / "nes" / "good.zip", "b.nes"))

    # asking

    def test_a_game_is_asked_for_with_everything_the_api_wants(self):
        self.replies = [(200, self.game())]
        game = self.client().find_game(self.some(), 3, "folder/Title & more (USA).nes")
        self.assertEqual(game["id"], "7")
        [(page, values)] = self.requests
        self.assertEqual(page, "jeuInfos.php")
        self.assertEqual(values, {
            "devid": "program", "devpassword": "dev secret", "softname": "RomCleanupWorkbench", "ssid": "player",
            "sspassword": "my secret", "output": "json", "crc": "b", "md5": "c", "sha1": "d", "romtaille": "4",
            "systemeid": "3", "romtype": "rom", "romnom": "Title & more (USA).nes"})

    def test_answers_come_without_the_credentials(self):
        self.replies = [(200, self.game())]
        game = self.client().find_game(self.some(), 3, "a.nes")
        self.assertNotIn("secret", json.dumps(game))
        self.assertNotIn("player", json.dumps(game))
        self.assertEqual(game["medias"][0]["url"],
                         "https://api.screenscraper.fr/api2/mediaJeu.php?systemeid=3&jeuid=7&media=box-2D(us)")
        self.assertEqual(self.ss.without_credentials("x?a=1&amp;ssid=me&amp;sspassword=you"), "x?a=1&amp;")

    def test_search_by_name(self):
        self.replies = [(200, {"ssuser": {}, "jeux": [{"id": "7"}, {"id": "8"}]})]
        self.assertEqual([game["id"] for game in self.client().search("Title", 3)], ["7", "8"])
        self.assertEqual(self.requests[0][1]["recherche"], "Title")
        self.replies = [(200, {"jeux": [{}]})]
        self.assertEqual(self.client().search("Title", 3), [])
        self.replies = [(404, self.UNKNOWN)]
        self.assertEqual(self.client().search("Title", 3), [])

    def test_the_account_tells_its_limits(self):
        self.replies = [(200, {"ssuser": {**self.USER, "maxthreads": "?", "maxrequestskoperday": None}})]
        limits = self.client().account()
        self.assertEqual((limits.threads, limits.per_minute, limits.per_day, limits.unknown_per_day, limits.today),
                         (None, 1000, 100, None, 3))
        other = self.ss.Limits()
        other.read({"maxrequestsperdmin": 60})  # the other spelling of the description
        self.assertEqual(other.per_minute, 60)

    # errors

    def test_every_status_has_its_meaning(self):
        for status, kind in ((400, self.ss.BAD_REQUEST), (401, self.ss.BUSY), (403, self.ss.DEVELOPER),
                             (423, self.ss.CLOSED), (426, self.ss.BLOCKED), (430, self.ss.DAY_USED),
                             (431, self.ss.UNKNOWN_USED), (418, self.ss.BAD_ANSWER)):
            with self.subTest(status=status):
                self.requests.clear()
                self.replies = [(status, b"no")]
                self.assertEqual(self.failure(lambda: self.client().find_game(self.some(), 3, "a.nes")), kind)
                self.assertEqual(len(self.requests), 1)  # not tried again
        self.assertEqual(self.waits, [])

    def test_a_wrong_password_of_the_user_is_told_apart(self):
        self.replies = [(403, "Erreur de login : Vérifier les identifiants utilisateurs !".encode("utf-8"))]
        client = self.client()
        self.assertEqual(self.failure(client.account), self.ss.LOGIN)
        self.assertEqual(self.failure(client.account), self.ss.LOGIN)
        self.assertEqual(len(self.requests), 1)
        self.replies = [(403, "Erreur de login : Vérifier vos identifiants développeur !".encode("utf-8"))]
        self.assertEqual(self.failure(self.client().account), self.ss.DEVELOPER)

    def test_a_refused_program_does_not_ask_again(self):
        self.replies = [(426, b"blacklisted")]
        client = self.client()
        for _ in range(3):
            self.assertEqual(self.failure(lambda: client.find_game(self.some(), 3, "a.nes")), self.ss.BLOCKED)
        self.assertEqual(len(self.requests), 1)

    def test_too_fast_waits_and_tries_again(self):
        self.replies = [(429, b"slow"), (429, b"slow"), (200, self.game())]
        self.assertEqual(self.client().find_game(self.some(), 3, "a.nes")["id"], "7")
        self.assertEqual(self.waits, [5, 15])
        self.replies, self.waits[:] = [(429, b"slow")], []
        self.assertEqual(self.failure(lambda: self.client().find_game(self.some(), 3, "a.nes")), self.ss.TOO_FAST)
        self.assertEqual(self.waits, [5, 15, 30, 60])

    def test_a_failing_server_is_tried_once_more(self):
        self.replies = [(502, b"gateway"), (200, self.game())]
        self.assertEqual(self.client().find_game(self.some(), 3, "a.nes")["id"], "7")
        self.assertEqual(self.waits, [5])

    def test_without_a_connection(self):
        import socket

        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            client = self.client(url=f"http://127.0.0.1:{free.getsockname()[1]}/")
            with mock.patch.object(self.ss, "TIMEOUT", 2):
                self.assertEqual(self.failure(client.account), self.ss.OFFLINE)

    def test_something_else_than_an_answer(self):
        for body in (b"<html>hello</html>", b"[]", b"{}", {"jeu": []}, {"jeu": {"id": ""}}, {}):
            with self.subTest(body=body):
                self.replies = [(200, body)]
                self.assertEqual(self.failure(lambda: self.client().find_game(self.some(), 3, "a.nes")),
                                 self.ss.BAD_ANSWER)

    def test_no_error_shows_an_address_or_a_password(self):
        import traceback

        for status in (400, 403, 404, 418, 430, 502):
            self.replies = [(status, b"x")]
            try:
                self.client().find_game(self.some(), 3, "a.nes")
            except self.ss.ScreenScraperError:
                text = traceback.format_exc()
            for secret in ("secret", "player", "127.0.0.1", "devid="):
                self.assertNotIn(secret, text)
        self.assertNotIn("secret", repr(self.ss.Login("player", "my secret")))

    def test_credentials_go_nowhere_else(self):
        with self.assertRaises(ValueError):
            self.client(url="http://api.screenscraper.fr/api2/")
        self.replies = [(302, b"http://localhost:1/else")]
        self.assertEqual(self.failure(lambda: self.client().account()), self.ss.BAD_ANSWER)
        self.assertEqual(len(self.requests), 1)

    # limits

    def test_no_more_requests_in_a_minute_than_allowed(self):
        self.replies = [(200, {"ssuser": {**self.USER, "maxrequestspermin": "2"}})]
        client = self.client()
        sent = []
        for _ in range(6):
            client.account()
            sent.append(self.now)
        for first, third in zip(sent, sent[2:]):
            self.assertGreaterEqual(third - first, 60)

    def test_one_request_a_second_before_the_limits_are_known(self):
        self.replies = [(200, {})]
        client = self.client()
        for _ in range(3):
            client.account()
        self.assertEqual(self.now, 2)

    def test_used_up_days_are_not_asked_against(self):
        for used, kind in (({"requeststoday": "100"}, self.ss.DAY_USED), ({"requestskotoday": "20"}, self.ss.UNKNOWN_USED)):
            with self.subTest(kind=kind):
                self.requests.clear()
                self.replies = [(200, {"ssuser": {**self.USER, **used}})]
                client = self.client()
                client.account()
                self.assertEqual(self.failure(lambda: client.find_game(self.some(), 3, "a.nes")), kind)
                self.assertEqual({page for page, _values in self.requests}, {"ssuserInfos.php"})

    def test_a_new_day_goes_on(self):
        self.replies = [(200, {"ssuser": {**self.USER, "requeststoday": "100"}}),
                        (200, {"ssuser": {**self.USER, "requeststoday": "1"}}), (200, self.game())]
        client = self.client()
        client.account()
        self.assertEqual(client.find_game(self.some(), 3, "a.nes")["id"], "7")

    def test_the_count_of_the_server_may_run_behind(self):
        limits = self.ss.Limits(today=29, unknown_today=4)
        limits.read({"requeststoday": "20", "requestskotoday": "0"})
        self.assertEqual((limits.today, limits.unknown_today), (29, 4))
        limits.read({"requeststoday": "40"})
        self.assertEqual(limits.today, 40)
        limits = self.ss.Limits(today=900)
        limits.read({"requeststoday": "0"})  # a new day
        self.assertEqual(limits.today, 0)

    def test_unknown_files_are_counted_between_the_answers(self):
        self.replies = [(200, {"ssuser": dict(self.USER)}), (404, self.UNKNOWN)]
        client = self.client()
        client.account()
        for _ in range(2):
            self.assertEqual(self.failure(lambda: client.find_game(self.some(), 3, "a.nes")), self.ss.NOT_FOUND)
        self.assertEqual((client.limits.today, client.limits.unknown_today), (5, 3))

    def test_stop_ends_a_wait(self):
        self.replies = [(429, b"slow")]
        stop = threading.Event()
        client = self.client(stop=stop, wait=lambda seconds: stop.set() or True)
        with self.assertRaises(self.ss.Stopped):
            client.account()
        with self.assertRaises(self.ss.Stopped):
            client.account()
        self.assertEqual(len(self.requests), 1)

    # the kept answers

    def test_a_game_is_asked_for_only_once(self):
        self.write("nes", "a.nes", b"one")
        self.replies = [(200, self.game(b"one"))]
        path = self.roms / "nes" / "a.nes"
        store = self.ss.AnswerStore(self.open())
        first = self.ss.look_up(self.client(), store, path, 3)
        self.assertEqual((first.game, first.same_content), (7, True))
        self.assertEqual(first.data["noms"][1], {"region": "jp", "text": "タイトル"})  # every name is kept
        self.assertNotIn("roms", first.data)
        path.unlink()  # with the checksum of the scan the file is not even read
        again = self.ss.look_up(self.client(), self.ss.AnswerStore(self.open()), path, 3,
                                sha256=hashlib.sha256(b"one").hexdigest())
        self.assertEqual((again.game, again.data, again.same_content), (7, first.data, True))
        self.assertEqual(len(self.requests), 1)

    def test_a_hit_by_name_only_is_told_apart(self):
        self.write("nes", "a.nes", b"one")
        self.replies = [(200, self.game(b"other"))]
        answer = self.ss.look_up(self.client(), self.ss.AnswerStore(self.open()), self.roms / "nes" / "a.nes", 3)
        self.assertEqual((answer.game, answer.same_content), (7, False))

    def test_only_the_same_content_can_be_no_game(self):
        path = self.roms / "nes" / "a.nes"
        self.write("nes", "a.nes", b"one")
        store = self.ss.AnswerStore(self.open())
        for system, content, no_game in ((3, b"one", True), (4, b"other", False)):
            self.replies = [(200, self.game(content, notgame="true"))]
            self.assertEqual(self.ss.look_up(self.client(), store, path, system).no_game, no_game)
        self.replies = [(200, self.game(b"one", notgame="false"))]
        self.assertFalse(self.ss.look_up(self.client(), store, path, 5).no_game)

    def test_a_file_in_a_zip_is_asked_for_by_its_content(self):
        self.write_zip("nes", "a.zip", {"inner/a.nes": b"one"})
        self.replies = [(200, self.game(b"one"))]
        self.ss.look_up(self.client(), self.ss.AnswerStore(self.open()), self.roms / "nes" / "a.zip", 3, "inner/a.nes")
        self.assertEqual((self.requests[0][1]["romnom"], self.requests[0][1]["sha1"]),
                         ("a.nes", hashlib.sha1(b"one").hexdigest()))

    def test_unknown_files_are_kept_for_a_while(self):
        from datetime import datetime, timedelta

        self.write("nes", "a.nes", b"one")
        self.replies = [(404, self.UNKNOWN)]
        path, store, day = self.roms / "nes" / "a.nes", self.ss.AnswerStore(self.open()), datetime(2026, 12, 18)
        for days, asked in ((0, 1), (89, 1), (90, 2)):
            answer = self.ss.look_up(self.client(), store, path, 3, now=day + timedelta(days=days))
            self.assertIsNone(answer.game)
            self.assertEqual(len(self.requests), asked)

    def test_a_failure_is_never_kept_as_unknown(self):
        self.write("nes", "a.nes", b"one")
        store = self.ss.AnswerStore(self.open())
        for status in (401, 404, 430, 431, 502):  # 404 of another page: not ScreenScraper's words
            self.replies = [(status, b"<h1>Not Found</h1>")]
            self.failure(lambda: self.ss.look_up(self.client(), store, self.roms / "nes" / "a.nes", 3))
        self.replies = [(200, self.game(b"one"))]
        self.assertEqual(self.ss.look_up(self.client(), store, self.roms / "nes" / "a.nes", 3).game, 7)

    def test_a_file_changed_since_the_scan(self):
        self.write("nes", "a.nes", b"new")
        self.replies = [(200, self.game(b"new"))]
        store = self.ss.AnswerStore(self.open())
        for _ in range(2):
            self.ss.look_up(self.client(), store, self.roms / "nes" / "a.nes", 3, sha256="of the old content")
        self.assertIsNone(store.answer("of the old content", 3))
        self.assertEqual(len(self.requests), 1)

    def test_the_tables_come_only_when_needed_and_the_collection_stays(self):
        self.write("nes", "a.nes", b"one")
        before = CollectionSnapshot(self.roms)
        collection = self.open()
        tables = "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name LIKE 'scraper%'"
        self.assertEqual(collection._db.execute(tables).fetchone()[0], 0)
        self.replies = [(200, self.game(b"one"))]
        self.ss.look_up(self.client(), self.ss.AnswerStore(collection), self.roms / "nes" / "a.nes", 3)
        self.assertEqual(collection._db.execute(tables).fetchone()[0], 3)
        self.open()  # the database still opens as before
        self.assertEqual(before.changes(CollectionSnapshot(self.roms)), [])
        self.assertNotIn(b"my secret", self.repository.database.joinpath("rom_cleanup_workbench.sqlite").read_bytes())

    # media

    ADDRESS = "https://neoclone.screenscraper.fr/api2/mediaJeu.php?systemeid=3&jeuid=7&media=box-2D(us)"

    def test_a_medium_is_loaded_by_its_parameters_only(self):
        target = self.roms.parent / "media" / "cover"
        self.replies = [(200, self.PNG)]
        path = self.client().medium(self.ADDRESS + "&evil=1", target)
        self.assertEqual((path.name, path.read_bytes()), ("cover.png", self.PNG))
        [(page, values)] = self.requests  # our server, not the one the address names
        self.assertEqual((page, values["media"], values["jeuid"], "evil" in values),
                         ("mediaJeu.php", "box-2D(us)", "7", False))
        self.assertEqual([path.name for path in target.parent.iterdir()], ["cover.png"])
        self.assertIsNone(self.client().medium("https://elsewhere/x.php?systemeid=3&jeuid=7&media=a", target))
        self.assertIsNone(self.client().medium("https://elsewhere/mediaJeu.php?jeuid=7", target))
        self.assertEqual(len(self.requests), 1)

    def test_what_is_no_medium_leaves_no_file(self):
        target = self.roms.parent / "media" / "cover"
        self.replies = [(200, b"NOMEDIA")]
        self.assertIsNone(self.client().medium(self.ADDRESS, target))
        self.replies = [(200, b"<html>sorry</html>")]
        self.assertEqual(self.failure(lambda: self.client().medium(self.ADDRESS, target)), self.ss.BAD_ANSWER)
        self.replies = [(430, b"quota")]
        self.assertEqual(self.failure(lambda: self.client().medium(self.ADDRESS, target)), self.ss.DAY_USED)
        self.assertEqual(list(target.parent.iterdir()), [])

    def test_the_limit_of_unknown_files_does_not_stop_media(self):
        self.replies = [(200, self.PNG)]
        client = self.client()
        client.limits.unknown_per_day, client.limits.unknown_today = 5, 5
        self.assertIsNotNone(client.medium(self.ADDRESS, self.roms.parent / "a"))
        client.limits.per_day, client.limits.today = 5, 5
        self.replies = [(200, {"ssuser": {"requeststoday": "5"}})]
        self.assertEqual(self.failure(lambda: client.medium(self.ADDRESS, self.roms.parent / "b")), self.ss.DAY_USED)

    def test_a_full_disk_is_no_network_error(self):
        self.replies = [(200, self.PNG)]
        (self.roms.parent / "cover.part").mkdir()  # cannot be written
        with self.assertRaises(OSError), mock.patch.object(Path, "unlink"):
            self.client().medium(self.ADDRESS, self.roms.parent / "cover")
        self.assertEqual((len(self.requests), self.waits), (1, []))


class ScrapeTests(ScreenScraperBase):
    """Merkliste 163, step 2: the systems, what an answer means to our fields, and its media."""

    JEU = {
        "id": "7", "notgame": "false",
        "noms": [{"region": "ss", "text": "Title 2"}, {"region": "jp", "text": "Taitoru"}],
        "synopsis": [{"langue": "en", "text": "A &quot;good&quot; game.\r\nReally."}, {"langue": "de", "text": "Gut."}],
        "note": {"text": "15"}, "joueurs": {"text": "1-2"}, "editeur": {"id": "1", "text": "Tom &amp; Co"},
        "developpeur": {"id": "2", "text": "Dev"},
        "dates": [{"region": "us", "text": "1994-11-01"}, {"region": "eu", "text": "1995"},
                  {"region": "jp", "text": "1993-02"}],
        "genres": [{"id": "10", "parentid": "5", "noms": [{"langue": "en", "text": "Sports / Wrestling"},
                                                           {"langue": "de", "text": "Sport / Wrestling"}]},
                   {"id": "5", "parentid": "0", "noms": [{"langue": "en", "text": "Sports"}]}],
        "medias": [{"type": kind, "region": region, "format": "png",
                    "url": f"https://x/api2/{page}?systemeid=3&jeuid=7&media={kind}({region})"}
                   for kind, region, page in (
                       ("box-2D", "ss", "mediaJeu.php"), ("box-2D", "jp", "mediaJeu.php"),
                       ("box-2D", "us", "mediaJeu.php"), ("ss", "wor", "mediaJeu.php"),
                       ("video", "", "mediaVideoJeu.php"), ("video-normalized", "", "mediaVideoJeu.php"),
                       ("wheel", "eu", "mediaJeu.php"), ("manuel", "us", "mediaManuelJeu.php"))],
    }

    def setUp(self):
        super().setUp()
        import workbench_scrape

        self.scrape = workbench_scrape
        self.all = [*workbench_scrape.FIELDS, *workbench_scrape.MEDIA]

    def answer(self, same=True, **values):
        from datetime import datetime

        return self.ss.Answer(7, {**self.JEU, **values}, same, datetime(2026, 12, 18))

    # systems

    def test_systems_have_their_number(self):
        import workbench_platforms

        for folder, number in (("snes", 4), ("SFC", 4), ("famicom/# PT-BR #", 3), ("+35XXPro|A2600", 26), ("GENESIS", 1),
                               ("cps1", 75), ("hbmame", 75), ("mame/mame2003-plus", 75), ("neogeo", 142), ("pico", 250),
                               ("ports", None), ("collections", None), ("my own folder", None)):
            self.assertEqual(self.scrape.system_number(folder), number, folder)
        self.assertEqual(self.scrape.system_number("my own folder", "nes"), 3)
        self.assertEqual([name for name in workbench_platforms.CATALOG if self.scrape.system_number(name) is None],
                         ["ports"])

    # which answer fits

    def test_a_hit_by_name_needs_our_name(self):
        fits = self.scrape.fits
        self.assertTrue(fits(self.answer(), "something else.nes"))
        self.assertTrue(fits(self.answer(False), "Title II (USA).nes"))  # II is 2 by our rules
        self.assertFalse(fits(self.answer(False), "Title 3 (USA).nes"))
        self.assertFalse(fits(self.answer(False, notgame="true"), "Title 2.nes"))
        self.assertTrue(fits(self.answer(False, rom={"romfilename": "mtrap.zip"}), "MTRAP.zip"))

    def test_a_zip_is_asked_for_by_its_content_then_by_itself(self):
        self.write_zip("nes", "Title 2.zip", {"inner.nes": b"one"})
        path, whole = self.roms / "nes" / "Title 2.zip", self.roms.joinpath("nes", "Title 2.zip").read_bytes()
        members = [("inner.nes", hashlib.sha256(b"one").hexdigest())]
        for replies, asked, game, same in (
                ([(200, self.game(b"one"))], 1, 7, True),
                ([(404, self.UNKNOWN), (200, self.game(whole))], 2, 7, True),
                ([(404, self.UNKNOWN)], 2, None, False),
                ([(200, self.game(b"other", notgame="true"))], 2, None, False)):
            with self.subTest(game=game, asked=asked):
                self.requests.clear()
                self.replies = list(replies)
                collection = self.open()
                store = self.ss.AnswerStore(collection)
                with collection._db:
                    collection._db.execute("DELETE FROM scraper_answers")
                answer = self.scrape.find(self.client(), store, path, 3, members=members)
                self.assertEqual((answer.game, answer.same_content, answer.no_game, len(self.requests)),
                                 (game, same, False, asked))

    def test_an_arcade_zip_is_asked_for_itself(self):
        self.write_zip("nes", "mtrap.zip", {"a.bin": b"one"})
        self.replies = [(200, self.game(b"other", rom={"romfilename": "mtrap.zip"}))]
        answer = self.scrape.find(self.client(), self.ss.AnswerStore(self.open()), self.roms / "nes" / "mtrap.zip", 75,
                                  arcade=True, members=[("a.bin", None)])
        self.assertEqual((answer.game, [values["romnom"] for _page, values in self.requests]), (7, ["mtrap.zip"]))

    # the fields

    def test_the_fields_of_an_answer(self):
        gift = self.scrape.translate(self.JEU, self.all, ["de", "en"], ["eu", "us", "wor"])
        self.assertEqual(gift.values, {
            "description": "Gut.", "rating": 0.75, "players": "1-2", "publisher": "Tom & Co", "developer": "Dev",
            "release_date": "1995-01-01", "genre": "Sport / Wrestling"})
        self.assertEqual({category: (medium["type"], medium["region"]) for category, medium in gift.media.items()}, {
            "boxart": ("box-2D", "us"), "video": ("video-normalized", ""), "image": ("ss", "wor"),
            "wheel": ("wheel", "eu"), "manual": ("manuel", "us")})
        other = self.scrape.translate(self.JEU, self.all, ["ja", "en"], ["fr"])
        self.assertEqual(other.values["description"], 'A "good" game.\nReally.')
        self.assertEqual(other.values["release_date"], "1993-02-01")  # the earliest
        self.assertEqual(other.media["boxart"]["region"], "jp")  # any before ScreenScraper's own

    def test_only_gaps_are_filled(self):
        gift = self.scrape.translate(self.JEU, ["rating", "boxart"], ["en"], ["us"])
        self.assertEqual((list(gift.values), list(gift.media)), (["rating"], ["boxart"]))

    def test_odd_answers_give_nothing(self):
        for data in ({}, {"note": {"text": "?"}, "dates": [{"text": "soon"}], "synopsis": {}, "medias": None, "genres": 3},
                     {"note": {"text": "21"}, "joueurs": None, "editeur": "x", "medias": [None, {"type": "box-2D"}],
                      "dates": [{"region": "us", "text": "0000-00-00"}]}):
            gift = self.scrape.translate(data, self.all, ["en"], ["us"])
            self.assertEqual((gift.values, gift.media), ({}, {}))

    def test_the_regions_of_the_file_come_first(self):
        self.assertEqual(self.scrape.region_codes("Title (Japan).nes", self.config)[0], "jp")
        self.assertEqual(self.scrape.region_codes("Title (E).nes", self.config)[0], "eu")
        self.assertEqual(self.scrape.region_codes("Title.nes", self.config)[:2], ["us", "eu"])
        self.assertIn("wor", self.scrape.region_codes("Title.nes", self.config))

    def test_what_is_missing(self):
        missing = self.scrape.missing
        self.assertEqual(set(missing(None)), self.scrape.DEFAULT_WANTED)
        info = {"description": "x", "rating": 0.0, "edited": {"publisher"}, "media": {"box": ["a"], "mix": ["b"]}}
        self.assertEqual(missing(info), ["players", "release_date", "video"])
        self.assertEqual(missing(info, {"image", "wheel"}), ["wheel"])

    # filling

    def fill(self, collection, rom="Title 2 (USA).nes", **values):
        client = self.client()
        client.limits.per_minute = 1000
        return self.scrape.fill(client, collection, "nes", rom, values.pop("answer", self.answer()), 3, self.config,
                                ["en"], **values)

    def test_a_game_is_filled_and_can_be_taken_back(self):
        collection = self.open()
        with collection._db:
            collection.enrich("nes", "Title 2 (USA).nes", {"publisher": "Mine"}, None, [], "Other/x")
        self.replies = [(200, self.PNG)]
        gift = self.fill(collection, wanted={"description", "publisher", "boxart"})
        self.assertEqual(list(gift.values), ["description"])
        info = collection.game_info("nes")["Title 2 (USA).nes"]
        self.assertEqual((info["publisher"], info["donor"]["description"]), ("Mine", "ScreenScraper/3/7"))
        [path] = info["media"]["boxart"]
        self.assertEqual(info["media"]["image"], [path])  # no picture at all: the box serves as one
        self.assertEqual(Path(path).parent, self.scrape.media_folder(collection) / "3")
        self.assertEqual(collection.donor_media_to_keep(), [])
        # once more there is nothing to do, and another version of the game takes the same file
        self.assertEqual(self.fill(collection, wanted={"description", "publisher", "boxart"}), self.scrape.Gift())
        self.fill(collection, rom="Title 2 (USA) (Rev 1).nes", wanted={"boxart"})
        self.assertEqual(len(self.requests), 1)
        collection.discard_enrichment("ScreenScraper", str(self.scrape.media_folder(collection)))
        info = collection.game_info("nes")["Title 2 (USA).nes"]
        self.assertEqual((info["publisher"], info["description"], info["media"]), ("Mine", None, {}))
        self.assertFalse(Path(path).exists())

    def test_a_game_with_a_picture_keeps_it(self):
        collection = self.open()
        with collection._db:
            collection.enrich("nes", "Title 2 (USA).nes", {}, None, [("screenshot", "media/a.png")], "Other/x")
        self.replies = [(200, self.PNG)]
        self.fill(collection, wanted={"boxart"})
        self.assertEqual(set(collection.game_info("nes")["Title 2 (USA).nes"]["media"]), {"screenshot", "boxart"})

    def test_an_interrupted_game_is_unchanged(self):
        collection = self.open()
        self.replies = [(200, self.PNG), (430, b"quota")]
        self.assertEqual(self.failure(lambda: self.fill(collection)), self.ss.DAY_USED)
        self.assertEqual(collection.game_info("nes"), {})
        self.replies = [(200, b"\0\0\0\x20ftypisom")]  # the next day: only the video is still asked for
        self.requests.clear()
        self.assertEqual(set(self.fill(collection).media), {"boxart", "video", "image"})
        self.assertEqual([page for page, _values in self.requests], ["mediaVideoJeu.php"])

    def test_no_game_and_unknown_fill_nothing(self):
        collection = self.open()
        self.replies = [(200, self.PNG)]
        self.fill(collection, answer=self.answer(notgame="true"))
        self.fill(collection, answer=self.ss.Answer(None, {}, False, self.answer().asked))
        self.assertEqual((self.requests, collection.game_info("nes")), ([], {}))


class ScrapeRunBase(ScreenScraperBase):
    """Merkliste 163, step 4: games with gaps in a small collection."""

    MEDIUM = "https://x/api2/mediaJeu.php?systemeid=3&jeuid=7&media=box-2D(us)"

    def setUp(self):
        super().setUp()
        import workbench_db
        import workbench_scrape_run

        self.run = workbench_scrape_run
        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")  # goes: nothing is asked about it
        self.write("nes", "Other (USA) [h1].nes", b"hack")
        self.write("snes", "Game (USA).sfc", b"g")
        (self.roms / "ports").mkdir()
        self.write("ports", "Port.sh", b"p")
        workbench_db.overview(self.roms, self.config)
        workbench_db.scan_all(self.roms, config=self.config)
        self.wanted = {"publisher", "boxart"}

    def plan(self, **values):
        return self.run.scrape_plan(self.roms, self.config, values.pop("wanted", self.wanted), ["en"], **values)

    def full(self, content, **values):
        return self.game(content, **{"editeur": {"id": "1", "text": "Maker"}, "medias": [
            {"type": "box-2D", "region": "us", "url": self.MEDIUM}], **values})

    def info(self, folder, rom):
        return self.open().game_info(folder)[rom]


class ScrapeRunTests(ScrapeRunBase):

    # the account and the choice

    def test_the_password_is_not_readable_in_the_file(self):
        settings = self.roms.parent / "settings.json"
        self.assertIsNone(self.run.load_account(settings))
        self.run.save_account(settings, self.ss.Login("player", "geheim\u00e4 1"))
        account = self.run.load_account(settings)
        self.assertEqual((account.name, account.password), ("player", "geheim\u00e4 1"))
        self.assertFalse(settings.exists())  # a file of its own
        path = settings.with_name(self.run.ACCOUNT_FILE)
        self.assertNotIn("geheim", path.read_text(encoding="utf-8"))
        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        path.write_text('{"name": "player", "password": "%%%"}', encoding="utf-8")
        self.assertIsNone(self.run.load_account(settings))
        self.run.save_account(settings, None)
        self.assertFalse(path.exists())

    def test_the_choice_is_kept(self):
        settings = self.roms.parent / "settings.json"
        self.assertEqual(self.run.load_choice(settings), (self.run.DEFAULT_WANTED, None))
        self.run.save_choice(settings, {"genre", "wheel"}, "fr")
        self.assertEqual(self.run.load_choice(settings), (frozenset({"genre", "wheel"}), "fr"))
        self.run.save_choice(settings, [], None)
        self.assertEqual(self.run.load_choice(settings), (frozenset(), None))
        self.assertEqual((self.run.languages_of("fr"), self.run.languages_of(None)), (["fr", "en"], ["en"]))

    def test_the_access_of_the_program_comes_from_a_file_outside(self):
        path = self.roms.parent / "access.txt"
        with mock.patch.dict(os.environ, {self.run.DEVELOPER_VARIABLE: ""}):
            self.assertIsNone(self.run.developer_login())
        with mock.patch.dict(os.environ, {self.run.DEVELOPER_VARIABLE: str(path)}):
            self.assertIsNone(self.run.developer_login())
            path.write_text("# x\ndevid = me\ndevpassword = a=b\nssid = no\n", encoding="utf-8")
            login = self.run.developer_login()
        self.assertEqual((login.name, login.password), ("me", "a=b"))

    def test_the_packages_hold_the_access_masked(self):
        folder = self.roms.parent
        source = Path(__file__).parent / "installer" / "developer_access.py"
        spec = importlib.util.spec_from_file_location("developer_access", source)
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        path = folder / "access.txt"
        path.write_text("devid = somebody\ndevpassword = a=b\u00e4c\nssid = player\nsspassword = own\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {build.VARIABLE: ""}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(build.module(folder), ([], []))
        with mock.patch.dict(os.environ, {build.VARIABLE: str(path)}):
            (made,), (name,) = build.module(folder)
        self.assertEqual((build.VARIABLE, name), (self.run.DEVELOPER_VARIABLE, self.run.DEVELOPER_MODULE))
        text = (Path(made) / f"{name}.py").read_text(encoding="utf-8")
        for value in ("somebody", "a=b", "player", "own"):
            self.assertNotIn(value, text)
        with mock.patch.dict(os.environ, {build.VARIABLE: ""}), mock.patch.object(sys, "path", [made, *sys.path]):
            self.addCleanup(sys.modules.pop, name, None)
            importlib.invalidate_caches()
            login = self.run.developer_login()
        self.assertEqual((login.name, login.password), ("somebody", "a=b\u00e4c"))
        path.write_text("devid = somebody\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {build.VARIABLE: str(path)}), self.assertRaises(SystemExit):
            build.module(folder)

    # the plan

    def test_only_kept_games_with_gaps_are_planned(self):
        plan = self.plan()
        self.assertEqual([(job.folder, job.rom) for job in plan.jobs],
                         [("nes", "Title (USA).nes"), ("snes", "Game (USA).sfc"), ("nes", "Other (USA) [h1].nes")])
        self.assertEqual((plan.requests, plan.no_system, self.requests), (6, ["ports"], []))
        self.assertEqual([job.rom for job in self.plan(only="snes").jobs], ["Game (USA).sfc"])
        self.assertEqual(self.plan(wanted=set()).jobs, [])
        text = plan.message()
        for part in ("Games with gaps: 3", "Publisher: 3", "Box art: 3", "nes: 2", "snes: 1"):
            self.assertIn(part, text)

    def test_what_another_version_hands_over_is_no_gap(self):
        collection = self.open()
        with collection._db:
            collection.enrich("nes", "Title (Japan).nes", {}, None, [("boxart", "media/a.png")], "Other/x")
        job = next(job for job in self.plan().jobs if job.rom == "Title (USA).nes")
        self.assertEqual(job.gaps, ["publisher"])

    def test_folders_to_scan_and_files_that_are_no_game_stay_out(self):
        self.write("snes", "New (USA).sfc", b"new")
        self.open().set_no_game("nes", "Title (USA).nes", True)
        plan = self.plan()
        self.assertEqual((plan.not_ready, [job.rom for job in plan.jobs]), (["snes"], ["Other (USA) [h1].nes"]))
        self.assertIn("snes", plan.message())

    def test_the_tracks_of_a_disc_are_no_games(self):
        sheets = ["disc/game (usa)"]
        self.assertTrue(self.run._is_track("Disc/Game (USA) (Track 1).bin", sheets))
        self.assertFalse(self.run._is_track("Disc/Game (USA).cue", sheets))
        self.assertFalse(self.run._is_track("Other.iso", sheets))

    def test_the_question_says_when_the_day_is_too_short(self):
        plan = self.plan()
        plan.limits = self.ss.Limits(per_day=100, today=98)
        self.assertIn("2 of 100", plan.message())
        self.assertIn("not enough", plan.message())
        plan.limits.today = 0
        self.assertNotIn("not enough", plan.message())

    # the run

    def go(self, plan=None, stop=None, client=None):
        return self.run.run_scrape(plan or self.plan(), client or self.client(), self.config, None, stop)

    def test_a_run_fills_reports_and_is_not_repeated(self):
        self.replies = [(200, self.full(b"usa")), (200, self.PNG), (404, self.UNKNOWN),
                        (200, self.full(b"hack", id="8", medias=[]))]
        outcome = self.go()
        self.assertEqual((outcome.filled, dict(outcome.media), outcome.unknown, outcome.remaining, outcome.error),
                         ([("nes", "Title (USA).nes"), ("nes", "Other (USA) [h1].nes")], {"boxart": 1},
                          [("snes", "Game (USA).sfc")], 0, None))
        info = self.info("nes", "Title (USA).nes")
        self.assertEqual((info["publisher"], sorted(info["media"])), ("Maker", ["boxart", "image"]))
        for part in ("Games filled: 2", "Box art 1", "F12", "Game (USA).sfc"):
            self.assertIn(part, outcome.message())
        self.assertNotIn("Screenshot", outcome.message())  # the box that serves as picture is no second medium
        plan = self.plan()  # what ScreenScraper does not have is no longer asked for
        self.assertEqual((plan.jobs, plan.known_gaps), ([], 2))

    def several(self, threads=3):
        """A client whose account may ask several times at once, and a server that answers by the content asked for;
        returns (client, what was asked)."""
        answers = {hashlib.sha1(content).hexdigest(): (content, str(number))
                   for number, content in enumerate((b"usa", b"hack", b"g"), 7)}
        together, most, lock = [0], [0], threading.Lock()
        client = self.client(clock=time.monotonic, wait=lambda seconds: False)
        client.limits.threads, client.limits.per_minute = threads, 1000
        send = client._send

        def sent(page, values, read):
            with lock:
                together[0] += 1
                most[0] = max(most[0], together[0])
                self.asked.append((page, dict(values)))
            try:
                time.sleep(0.05)
                if page == "jeuInfos.php":
                    if values["sha1"] not in answers:
                        raise self.ss.ScreenScraperError(self.ss.NOT_FOUND, 404)
                    content, number = answers[values["sha1"]]
                    return self.full(content, id=number, medias=[{"type": "box-2D", "region": "us", "url":
                                     self.MEDIUM.replace("jeuid=7", f"jeuid={number}")}])
                self.replies = [(200, self.PNG)]
                return send(page, values, read)
            finally:
                with lock:
                    together[0] -= 1

        self.asked = []
        client._send = sent
        return client, most

    def test_several_games_at_once_as_the_account_allows(self):
        for threads, expected in ((1, 1), (3, 3)):
            with self.subTest(threads):
                client, most = self.several(threads)
                outcome = self.go(client=client)
                self.assertEqual((len(outcome.filled), outcome.media["boxart"], outcome.remaining, outcome.error),
                                 (3, 3, 0, None))
                self.assertEqual(most[0], expected)
                for folder, rom in outcome.filled:
                    info = self.info(folder, rom)
                    self.assertEqual((info["publisher"], "boxart" in info["media"]), ("Maker", True))
                self.run.discard_scraped(self.roms)
                with self.open()._db as database:
                    database.execute("DELETE FROM scraper_answers")
        self.assertEqual(self.ss.Limits(threads=50).at_once, self.ss.AT_ONCE)

    def test_the_same_content_at_once_is_asked_for_and_loaded_once(self):
        import workbench_db

        self.write("snes", "Copy (USA).sfc", b"g")
        self.write("snes", "Twin (USA).sfc", b"g")
        workbench_db.scan_all(self.roms, config=self.config)
        plan = self.plan(only="snes")
        client, _most = self.several(4)
        self.go(plan, client=client)
        games = [values["sha1"] for page, values in self.asked if page == "jeuInfos.php"]
        media = [values["jeuid"] for page, values in self.asked if page == "mediaJeu.php"]
        self.assertEqual((len(games), media), (1, ["9"]))

    def test_an_error_ends_all_threads_and_none_is_lost(self):
        client, _most = self.several(3)

        def refused(page, values, read):
            raise self.ss.ScreenScraperError(self.ss.LOGIN, 403)

        client._send = refused
        outcome = self.go(client=client)
        self.assertEqual((outcome.error, outcome.filled, outcome.remaining), (self.ss.LOGIN, [], 3))
        client, _most = self.several(3)
        with mock.patch.object(self.run, "find", side_effect=RuntimeError("a fault of the program")):
            with self.assertRaises(RuntimeError):
                self.go(client=client)

    def test_the_golden_copy_is_outdated_afterwards(self):
        import workbench_db
        import workbench_golden

        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))

        def state():
            rows = workbench_db.overview(self.roms, self.config)
            return next(row.golden for row in rows if row.folder == "snes")

        self.assertEqual(state(), "current")
        self.replies = [(200, self.full(b"g")), (200, self.PNG)]
        self.go(self.plan(only="snes"))
        self.assertEqual(state(), "outdated")
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(state(), "current")
        golden = self.repository.folder / "Golden Copy" / "snes"
        self.assertIn("Maker", (golden / "gamelist.xml").read_text(encoding="utf-8"))
        self.assertEqual(len(list((golden / "Media").glob("*.png"))), 1)

    def test_a_file_that_is_no_game_leaves_the_golden_copy_until_k(self):
        import workbench_db

        self.replies = [(200, self.game(b"usa", notgame="true", noms=[{"region": "ss", "text": "ZZZ(notgame):#NONGAME"}])),
                        (404, self.UNKNOWN)]
        outcome = self.go()
        self.assertEqual(outcome.no_games, [("nes", "Title (USA).nes")])
        results = workbench_db.open_platform(self.roms, self.roms / "nes", self.config)
        marked = {entry.path.name for result in results for entry in result.marked}
        self.assertIn("Title (USA).nes", marked)
        self.assertNotIn("Title (USA).nes", [job.rom for job in self.plan().jobs])
        self.open().discard_enrichment("ScreenScraper", str(self.repository.folder / "Donor Media" / "ScreenScraper"))
        self.assertEqual(self.info("nes", "Title (USA).nes")["name"], "Title")

    def test_the_end_of_the_day_keeps_what_was_done(self):
        self.replies = [(200, self.full(b"usa")), (200, self.PNG), (430, b"quota")]
        outcome = self.go()
        self.assertEqual((outcome.error, len(outcome.filled), outcome.remaining), (self.ss.DAY_USED, 1, 2))
        self.assertIn("Tomorrow", outcome.message())
        self.assertEqual(len(self.plan().jobs), 2)

    def test_stop_ends_before_the_next_game(self):
        stop = threading.Event()
        stop.set()
        outcome = self.go(stop=stop)
        self.assertEqual((outcome.stopped, outcome.remaining, self.requests), (True, 3, []))

    def test_one_odd_game_does_not_end_the_run_but_three_do(self):
        odd = (200, b"<html>")
        self.replies = [odd, (200, self.full(b"g", medias=[])), (404, self.UNKNOWN)]
        outcome = self.go()
        self.assertEqual((outcome.error, outcome.failed, len(outcome.filled)),
                         (None, [("nes", "Title (USA).nes")], 1))
        self.replies = [odd]
        self.write("nes", "Third (USA).nes", b"3")
        self.write("nes", "Fourth (USA).nes", b"4")
        self.write("nes", "Fifth (USA).nes", b"5")
        import workbench_db

        workbench_db.scan_all(self.roms, config=self.config)
        self.assertEqual(self.go().error, self.ss.BAD_ANSWER)

    def test_a_server_that_fails_for_one_game_only(self):
        fails = (500, b"")
        self.replies = [fails, fails, (200, {"ssuser": dict(self.USER)}), (404, self.UNKNOWN)]
        outcome = self.go()
        self.assertEqual((outcome.error, outcome.failed, len(outcome.unknown)), (None, [("nes", "Title (USA).nes")], 2))
        self.replies = [fails]
        outcome = self.go()
        self.assertEqual((outcome.error, outcome.remaining), (self.ss.OFFLINE, 1))

    def test_a_kept_answer_needs_no_reading_of_the_file(self):
        import workbench_db

        self.write_zip("snes", "Zipped (USA).zip", {"z.sfc": b"z"})
        workbench_db.scan_all(self.roms, config=self.config)
        self.replies = [(404, self.UNKNOWN)]
        self.go(self.plan(only="snes"))
        self.requests.clear()
        with mock.patch("workbench_screenscraper.checksums_of", side_effect=AssertionError("read")):
            plan = self.plan(only="snes")
        self.assertEqual((plan.jobs, plan.known_gaps), ([], 2))

    def test_every_error_has_its_text(self):
        for kind in (*self.ss._KINDS.values(), self.ss.LOGIN, self.ss.OFFLINE, self.ss.BAD_ANSWER):
            for language in translations.LANGUAGES:
                translations.set_language(language)
                self.assertTrue(self.run.error_text(kind))


class ScrapeSearchTests(ScrapeRunBase):
    """Merkliste 163, step 5: a game searched by its name, and discarding everything from ScreenScraper."""

    def one(self, folder="nes", rom="Title (USA).nes", **values):
        return self.run.one_game(self.roms, folder, rom, values.get("wanted", self.wanted), ["en"], self.config)

    def found(self, *games):
        return {"ssuser": dict(self.USER), "jeux": list(games)}

    def entry(self, number, name, maker="Maker", **values):
        return {"id": str(number), "noms": [{"region": "us", "text": name}, {"region": "jp", "text": "J"}],
                "editeur": {"id": "1", "text": maker}, "dates": [{"region": "us", "text": "1990"}],
                "medias": [{"type": "box-2D", "region": "us", "url": self.MEDIUM.replace("jeuid=7", f"jeuid={number}")}],
                **values}

    def media_files(self):
        return sorted(path.name for path in (self.repository.folder / "Donor Media").rglob("*") if path.is_file())

    def test_the_text_to_search_for(self):
        for rom, text in (("011 Mario Bros.nes", "Mario Bros"), ("1942 (USA).nes", "1942"),
                          ("sub/Dr. Mario (W) (V1.1).gb", "Dr. Mario"), ("10 Yard Fight.nes", "10 Yard Fight"),
                          ("007.nes", "007")):
            self.assertEqual(self.run.search_text(self.one(rom=rom)), text)
        self.assertEqual(self.run.search_text(self.one("mame", "005 x.zip")), "005 x")

    def test_the_games_found_and_what_they_would_fill(self):
        self.replies = [(200, self.found(self.entry(7, "Title &amp; Co", synopsis=[{"langue": "en", "text": "About"}]),
                                         self.entry(8, "Demo", notgame="true"), self.entry(9, "ZZZ(notgame):x"),
                                         self.entry(10, "Bare", editeur=None, medias=[])))]
        one = self.one()
        self.assertEqual((one.gaps, one.taken), (["publisher", "boxart"], set()))
        hits = self.run.search_games(self.client(), one, " title ")
        self.assertEqual([(hit.game, hit.name, hit.year, hit.publisher, hit.about) for hit in hits],
                         [(7, "Title & Co", "1990", "Maker", "About"), (10, "Bare", "1990", "", "")])
        self.assertEqual((list(hits[0].gift.values), list(hits[0].gift.media), hits[0].replaces),
                         (["publisher"], ["boxart"], False))
        self.assertFalse(hits[1].gift.values or hits[1].gift.media)
        page, values = self.requests[0]
        self.assertEqual((page, values["recherche"], values["systemeid"]), ("jeuRecherche.php", "title", "3"))

    def test_the_game_picked_fills_and_is_remembered(self):
        self.write_zip("nes", "Zipped (USA).zip", {"z.nes": b"z"})
        import workbench_db

        workbench_db.scan_all(self.roms, config=self.config)
        self.replies = [(200, self.found(self.entry(7, "Other name"))), (200, self.PNG)]
        client = self.client()
        one = self.one(rom="Zipped (USA).zip")
        hit = self.run.search_games(client, one, "x")[0]
        gift = self.run.take_hit(client, one, hit)
        self.assertEqual((gift.values, sorted(gift.media)), ({"publisher": "Maker"}, ["boxart", "image"]))
        info = self.info("nes", "Zipped (USA).zip")
        self.assertEqual((info["publisher"], info["donor"]["publisher"]), ("Maker", "ScreenScraper/3/7"))
        self.assertNotIn("Zipped (USA).zip", [job.rom for job in self.plan().jobs])
        asked = len(self.requests)  # what is chosen later comes from the answer that was picked
        job = next(job for job in self.plan(wanted={"release_date"}).jobs if job.rom == "Zipped (USA).zip")
        self.assertEqual((job.requests, job.gaps, len(self.requests)), (0, ["release_date"], asked))

    def test_another_game_replaces_the_first_and_the_same_one_adds(self):
        self.replies = [(200, self.found(self.entry(7, "Wrong", "Wrong maker"), self.entry(8, "Right", "Right maker"))),
                        (200, self.PNG)]
        client = self.client()
        one = self.one()
        wrong = self.run.search_games(client, one, "x")[0]
        self.run.take_hit(client, one, wrong)
        self.assertEqual(self.media_files(), ["7-box-2D-us.png"])
        one = self.one(wanted={"publisher", "boxart", "release_date"})
        self.assertEqual((one.taken, one.gaps), ({(3, 7)}, ["publisher", "release_date", "boxart"]))
        self.replies = [(200, self.found(self.entry(7, "Wrong", "Wrong maker"), self.entry(8, "Right", "Right maker"))),
                        (200, self.PNG)]
        same, right = self.run.search_games(client, one, "x")
        self.assertEqual((list(same.gift.values), list(same.gift.media), same.replaces), (["release_date"], [], False))
        self.assertEqual((list(right.gift.values), right.replaces), (["publisher", "release_date"], True))
        self.run.take_hit(client, one, right)
        info = self.info("nes", "Title (USA).nes")
        self.assertEqual((info["publisher"], set(info["donor"].values())), ("Right maker", {"ScreenScraper/3/8"}))
        self.assertEqual(self.media_files(), ["8-box-2D-us.png"])  # the wrong picture is gone

    def test_a_failed_download_keeps_what_was_there(self):
        self.replies = [(200, self.found(self.entry(7, "Wrong"), self.entry(8, "Right"))), (200, self.PNG)]
        client = self.client()
        one = self.one()
        self.run.take_hit(client, one, self.run.search_games(client, one, "x")[0])
        self.replies = [(200, self.found(self.entry(8, "Right"))), (430, b"quota")]
        one = self.one()
        hit = self.run.search_games(client, one, "x")[0]
        self.assertEqual(self.failure(lambda: self.run.take_hit(client, one, hit)), self.ss.DAY_USED)
        self.assertEqual(self.info("nes", "Title (USA).nes")["donor"]["publisher"], "ScreenScraper/3/7")
        self.assertEqual(self.media_files(), ["7-box-2D-us.png"])

    def test_edited_fields_and_other_collections_stay(self):
        collection = self.open()
        with collection._db:
            collection.enrich("nes", "Title (USA).nes", {"publisher": "Theirs"}, None, [("boxart", "media/a.png")],
                              "Other/x")
        one = self.one()
        self.assertEqual((one.gaps, one.taken), ([], set()))
        self.open().save_edits("snes", "Game (USA).sfc", {"publisher": "Mine"})
        self.assertEqual(self.one("snes", "Game (USA).sfc").gaps, ["boxart"])

    def test_discarding_everything_also_frees_files_that_are_no_game(self):
        import workbench_db
        import workbench_golden

        collection = self.open()
        with collection._db:
            collection.enrich("snes", "Game (USA).sfc", {"players": "2"}, None, [], "Other/x")
        self.replies = [(200, self.game(b"usa", notgame="true", noms=[{"region": "ss", "text": "ZZZ(notgame):#NONGAME"}])),
                        (200, self.full(b"g")), (200, self.PNG), (404, self.UNKNOWN)]
        self.run.run_scrape(self.plan(), self.client(), self.config)
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        golden = self.repository.folder / "Golden Copy" / "snes"
        self.assertEqual(len(list((golden / "Media").glob("*.png"))), 1)
        self.assertEqual(self.run.scraped_games(self.roms), [("nes", "Title (USA).nes"), ("snes", "Game (USA).sfc")])
        self.run.discard_scraped(self.roms)
        self.assertEqual(self.run.scraped_games(self.roms), [])
        self.assertFalse((self.repository.folder / "Donor Media" / "ScreenScraper").exists())
        info = self.info("snes", "Game (USA).sfc")
        self.assertEqual((info["publisher"], info["media"], info["players"]), (None, {}, "2"))
        rows = {row.folder: row.golden for row in workbench_db.overview(self.roms, self.config)}
        self.assertEqual((rows["nes"], rows["snes"]), ("outdated", "outdated"))
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        self.assertEqual(list(golden.rglob("*.png")), [])
        self.assertNotIn("Maker", (golden / "gamelist.xml").read_text(encoding="utf-8"))
        self.assertTrue((self.repository.folder / "Golden Copy" / "nes" / "Title (USA).nes").exists())

    def test_media_alone_are_found_and_discarded(self):
        self.replies = [(200, self.full(b"g")), (200, self.PNG)]
        self.run.run_scrape(self.plan(only="snes", wanted={"boxart"}), self.client(), self.config)
        self.assertEqual(self.run.scraped_games(self.roms), [("snes", "Game (USA).sfc")])
        self.assertEqual(self.one("snes", "Game (USA).sfc").taken, {(4, 7)})
        self.run.discard_scraped(self.roms)
        self.assertEqual(self.info("snes", "Game (USA).sfc")["media"], {})


class ScrapeWindowTests(ScrapeRunBase, OverviewWindowBase):
    """Scrape... on the golden copy's page and ScreenScraper... in the settings."""

    def setUp(self):
        super().setUp()
        import workbench_golden

        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        access = self.roms.parent / "access.txt"
        access.write_text("devid=program\ndevpassword=dev secret\n", encoding="utf-8")
        for patch in (mock.patch.dict(os.environ, {self.run.DEVELOPER_VARIABLE: str(access)}),
                      mock.patch.object(self.ss.Client.__init__, "__defaults__",
                                        (self.url, *self.ss.Client.__init__.__defaults__[1:]))):
            patch.start()
            self.addCleanup(patch.stop)
        self.settings = self.roms.parent / "settings.json"

    def page(self, account=True):
        if account:
            self.run.save_account(self.settings, self.ss.Login("player", "my secret"))
            self.run.save_choice(self.settings, self.wanted, None)
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.open_golden()
        return window

    def until_idle(self, window):
        deadline = time.monotonic() + 20
        while window.scrape_stop is not None and time.monotonic() < deadline:
            window.root.update()
            time.sleep(0.01)
        self.assertIsNone(window.scrape_stop)

    def test_a_run_from_the_button_to_the_report(self):
        window = self.page()
        window.golden_panel.tree.selection_set("snes")
        self.replies = [(200, {"ssuser": dict(self.USER)}), (200, self.full(b"g")), (200, self.PNG)]
        asked = []

        def ask(_kind, _title, message, buttons, default, **_more):
            asked.append((message, [key for key, _value in buttons]))
            return default

        with mock.patch.object(window, "ask", ask):
            window.golden_panel.scrape_button.invoke()
            self.assertEqual(window.golden_panel.scrape_button.cget("text"), "Stop")
            self.assertFalse(window.golden_panel.scrape_button.instate(["disabled"]))
            self.assertTrue(window.golden_panel.back_button.instate(["disabled"]))
            self.until_idle(window)
        self.assertEqual(asked[0][1], ["Only snes", "scrape.all", "settings.cancel"])
        self.assertIn("Games with gaps: 1", asked[1][0])
        self.assertIn("97 of 100", asked[1][0])
        self.assertIn("Games filled: 1", asked[2][0])
        panel = window.golden_panel
        self.assertEqual((panel.scrape_button.cget("text"), panel.selected().name), ("Scrape...", "snes"))
        self.assertEqual(panel.rows["snes"].state, "outdated")
        self.assertEqual(self.info("snes", "Game (USA).sfc")["publisher"], "Maker")

    def test_the_page_stays_open_after_a_run(self):
        window = self.page()
        panel, overview_panel = window.golden_panel, window.overview_panel
        panel.tree.selection_set("snes")
        self.replies = [(200, {"ssuser": dict(self.USER)}), (200, self.full(b"g")), (200, self.PNG)]
        seen = []

        def ask(_kind, _title, _message, _buttons, default, **_more):
            seen.append((window.golden_panel is panel, bool(panel.frame.winfo_manager()), panel.rows["snes"].state))
            return default

        with mock.patch.object(window, "ask", ask), \
                mock.patch.object(window, "show_overview", side_effect=AssertionError("the collection")):
            window.scrape()
            self.until_idle(window)
        self.assertEqual(seen[-1], (True, True, "outdated"))  # up to date already while the report shows
        self.assertIs(window.golden_panel, panel)
        self.assertEqual((overview_panel.frame.winfo_manager(), panel.selected().name), ("", "snes"))
        self.assertEqual((panel.rows["nes"].state, overview_panel.rows["snes"].golden), ("current", "outdated"))
        window.close_golden()
        self.assertIs(window.overview_panel, overview_panel)

    def test_the_report_comes_even_if_the_states_cannot_be_read(self):
        window = self.page()
        window.golden_panel.tree.selection_set("snes")
        self.replies = [(200, {"ssuser": dict(self.USER)}), (200, self.full(b"g")), (200, self.PNG)]
        messages = []
        with mock.patch.object(window, "ask", lambda _kind, _title, message, _buttons, default, **_more:
                               messages.append(message) or default), \
                mock.patch.object(window, "_refresh_golden_states", side_effect=OSError("drive gone")):
            window.scrape()
            self.until_idle(window)
        self.assertIn("Games filled: 1", messages[-1])
        self.assertIsNotNone(window.golden_panel)

    def test_cancel_asks_for_no_game(self):
        window = self.page()
        self.replies = [(200, {"ssuser": dict(self.USER)})]
        answers = ["", False]
        with mock.patch.object(window, "ask", lambda *_args, **_more: answers.pop(0)):
            window.scrape()
            self.until_idle(window)
        self.assertEqual([page for page, _values in self.requests], ["ssuserInfos.php"])
        self.assertEqual(window.golden_panel.scrape_button.cget("text"), "Scrape...")

    def test_stop_during_the_run(self):
        window = self.page()
        self.replies = [(200, {"ssuser": dict(self.USER)}), (404, self.UNKNOWN)]
        reports = []

        def ask(_kind, _title, message, _buttons, default, **_more):
            reports.append(message)
            return default

        real = self.run._one_game

        def one(*args):
            report = real(*args)
            window.scrape_stop.set()  # as the button does, after the first game
            return report

        window.golden_panel.tree.selection_remove(*window.golden_panel.tree.selection())
        with mock.patch.object(window, "ask", ask), mock.patch.object(self.run, "_one_game", one):
            window.scrape()
            self.until_idle(window)
        self.assertIn("Not reached: 2", reports[-1])

    def test_a_wrong_password_is_named(self):
        window = self.page()
        self.replies = [(403, "Erreur de login : Vérifier les identifiants utilisateurs !".encode())]
        messages = []
        with mock.patch.object(window, "ask", lambda kind, _title, message, _buttons, default, **_more:
                               messages.append((kind, message)) or default):
            window.scrape()
            self.until_idle(window)
        self.assertEqual(messages[-1][0], "error")
        self.assertIn("user name", messages[-1][1])

    def test_without_access_the_button_says_so(self):
        window = self.page()
        messages = []
        with mock.patch.dict(os.environ, {self.run.DEVELOPER_VARIABLE: ""}), \
                mock.patch.object(window, "ask", lambda _kind, _title, message, *_rest: messages.append(message)):
            window.scrape()
        self.assertIn("no access", messages[0])
        self.assertIsNone(window.scrape_stop)

    def test_the_account_is_asked_for_once_and_checked(self):
        import rom_cleanup_workbench_window as window_module

        window = self.page(account=False)
        self.replies = [(200, {"ssuser": dict(self.USER)})]
        seen = []

        panels = []
        real = window_module.ScreenScraperPanel

        def make(*args):
            panels.append(real(*args))
            window.root.after(10, work)
            return panels[-1]

        def work():
            panel = panels[-1]
            panel.name.set("player")
            panel.save()  # no password: stays open
            seen.append((panel.result.cget("text"), panel.answer.get()))
            panel.password.set("my secret")
            panel.check()
            seen.append(panel.result.cget("text"))
            panel.wanted["genre"].set(True)
            panel.save()

        with mock.patch.object(window_module, "ScreenScraperPanel", make), \
                mock.patch.object(window, "ask", return_value=None) as ask:
            window.scrape()
        self.assertEqual(seen[0], ("Enter a user name and a password.", -1))
        self.assertIn("97 of 100", seen[1])
        self.assertEqual(self.run.load_account(self.settings).password, "my secret")
        self.assertIn("genre", self.run.load_choice(self.settings)[0])
        ask.assert_called_once()  # then the question which games
        self.assertEqual(window._questions, [])

    def test_the_settings_lead_to_the_account(self):
        window = self.page()
        window.close_golden()
        window.config_file = rf.ConfigFile(self.roms.parent / "config.json") if hasattr(rf, "ConfigFile") else None
        if window.config_file is None:
            self.skipTest("no settings")
        window.open_settings()

        def look():
            self.locked = window._list_locked()
            window._on_escape()

        window.root.after(10, look)
        self.assertFalse(window.open_screenscraper())
        self.assertTrue(self.locked)
        self.assertIsNotNone(window.settings_panel)  # Esc only leaves the account

    # a game by its name, and discarding (step 5)

    def entry(self, number, name, maker):
        return {"id": str(number), "noms": [{"region": "us", "text": name}], "editeur": {"id": "1", "text": maker},
                "synopsis": [{"langue": "en", "text": f"About {name}"}],
                "medias": [{"type": "box-2D", "region": "us", "url": self.MEDIUM.replace("jeuid=7", f"jeuid={number}")}]}

    def searching(self, window, work):
        """Calls work(panel) as soon as the panel has its first hits; then the search ends with Esc, if it has not."""
        import rom_cleanup_workbench_window as window_module

        panels = []
        real = window_module.ScreenScraperSearch

        def make(*args):
            panels.append(real(*args))
            window.root.after(10, wait)
            return panels[-1]

        def wait():
            if window._waiting or not panels[-1].result.cget("text"):
                window.root.after(20, wait)
                return
            work(panels[-1])
            if panels[-1].answer.get() == -1:
                window._on_escape()

        with mock.patch.object(window_module, "ScreenScraperSearch", make):
            window.search_game()
        self.assertEqual(window._questions, [])
        return panels

    def test_a_game_of_the_golden_copy_searched_by_name(self):
        window = self.page()
        window.open_golden_view("snes", "current")
        window.info_panel.open()
        view = window.info_panel
        self.assertEqual((view.kind, view.search_button.cget("text")), ("golden_game", "Search ScreenScraper..."))
        self.replies = [(200, {"ssuser": dict(self.USER), "jeux": [self.entry(8, "First", "A"),
                                                                   self.entry(9, "Second", "B")]}), (200, self.PNG)]
        seen = []

        def work(panel):
            seen.append((panel.text.get(), panel.result.cget("text"), panel.tree.selection(),
                         panel.take_button.instate(["!disabled"])))
            panel.tree.selection_set("1")
            window.root.update()
            seen.append(panel.details.get("1.0", "end"))
            panel.take()

        self.searching(window, work)
        self.assertEqual(seen[0], ("Game", "Games found: 2", ("0",), True))
        self.assertIn("Fills: Publisher, Box art", seen[1])
        self.assertIn("About Second", seen[1])
        self.assertEqual(self.info("snes", "Game (USA).sfc")["publisher"], "B")
        self.assertEqual(window.info_panel.kind, "golden_game")
        self.assertIn("Publisher: B", window.info_panel.plain_text())
        self.assertIn("From ScreenScraper: Publisher, Box art", window.status.get())
        window.close_info()
        window.close_info()
        self.assertEqual((window.golden_panel.rows["snes"].state, window.golden_panel.rows["nes"].state),
                         ("outdated", "current"))

    def test_a_game_of_the_list_searched_by_name(self):
        window = self.page()
        window.close_golden()
        window.overview_panel.select("snes")
        window.overview_panel.open()
        self.until(window, lambda: window.review is not None and window._files)
        row = next(row for row, (_result, entry) in window._files.items() if entry.path.name == "Game (USA).sfc")
        window.tree.selection_set(row)
        window.tree.focus(row)
        window.open_info("game")
        self.replies = [(200, {"ssuser": dict(self.USER), "jeux": [{}]}),
                        (200, {"ssuser": dict(self.USER), "jeux": [self.entry(8, "First", "A")]}), (200, self.PNG)]

        def work(panel):
            self.assertIn("Nothing found", panel.result.cget("text"))
            self.assertTrue(panel.take_button.instate(["disabled"]))
            panel.text.set("First")
            panel.search()
            panel.take()

        self.searching(window, work)
        self.assertEqual(window.info_panel.kind, "game")
        text = window.info_panel.plain_text()
        self.assertIn("Publisher: A  \u21d0", text)
        self.assertIn("ScreenScraper/4/8", text)

    def until(self, window, done):
        deadline = time.monotonic() + 20
        while not done() and time.monotonic() < deadline:
            window.root.update()
            time.sleep(0.01)
        self.assertTrue(done())

    def test_an_error_stays_in_the_search_and_esc_changes_nothing(self):
        window = self.page()
        window.open_golden_view("snes", "current")
        window.info_panel.open()
        view = window.info_panel
        self.replies = [(430, b"quota")]
        seen = []
        self.searching(window, lambda panel: seen.append(panel.result.cget("text")))
        self.assertIn("used up", seen[0])
        self.assertIs(window.info_panel, view)
        self.assertIsNone(self.info("snes", "Game (USA).sfc")["publisher"])

    def test_a_complete_game_is_not_searched(self):
        window = self.page()
        self.run.save_choice(self.settings, [], None)
        window.open_golden_view("snes", "current")
        window.info_panel.open()
        messages = []
        with mock.patch.object(window, "ask", lambda _kind, _title, message, *_rest: messages.append(message)):
            window.search_game()
        self.assertIn("lacks nothing", messages[0])
        self.assertEqual(window._questions, [])

    def test_discarding_from_the_settings(self):
        window = self.page()
        self.replies = [(200, self.full(b"g")), (200, self.PNG)]
        self.run.run_scrape(self.plan(only="snes"), self.client(), self.config)
        seen = []

        def look():
            frame, _answer, *_rest = window._questions[-1]
            panel = panels[-1]
            with mock.patch.object(window, "ask", return_value=False):
                panel.discard()
            seen.append(self.info("snes", "Game (USA).sfc")["publisher"])
            with mock.patch.object(window, "ask", return_value=True) as ask:
                panel.discard()
            seen.append(ask.call_args.args[2])
            seen.append(panel.discarded.cget("text"))
            panel.discard()
            seen.append(panel.discarded.cget("text"))
            window._on_escape()

        import rom_cleanup_workbench_window as window_module

        panels, real = [], window_module.ScreenScraperPanel
        with mock.patch.object(window_module, "ScreenScraperPanel",
                               lambda *args: panels.append(real(*args)) or panels[-1]):
            window.root.after(10, look)
            window.open_screenscraper()
        self.assertEqual(seen[0], "Maker")
        self.assertIn("ScreenScraper: 1.", seen[1])
        self.assertIn("Games cleared: 1", seen[2])
        self.assertIn("No game has", seen[3])
        self.assertIsNone(self.info("snes", "Game (USA).sfc")["publisher"])
        self.assertEqual(window.golden_panel.rows["snes"].state, "outdated")  # its entry stays, empty


class ScrapeTerminalTests(ScrapeRunBase, unittest.IsolatedAsyncioTestCase):
    """The same in the terminal version: the run, the account, a game by its name, discarding."""

    def setUp(self):
        super().setUp()
        try:
            import rom_cleanup_workbench_tui as tui
        except ImportError as error:
            self.skipTest(f"Textual missing: {error}")
        import workbench_golden

        self.tui = tui
        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        access = self.roms.parent / "access.txt"
        access.write_text("devid=program\ndevpassword=dev secret\n", encoding="utf-8")
        for patch in (mock.patch.dict(os.environ, {self.run.DEVELOPER_VARIABLE: str(access)}),
                      mock.patch.object(self.ss.Client.__init__, "__defaults__",
                                        (self.url, *self.ss.Client.__init__.__defaults__[1:]))):
            patch.start()
            self.addCleanup(patch.stop)
        self.settings = self.roms.parent / "settings.json"

    analyze, app = OverviewTerminalBase.analyze, OverviewTerminalBase.app

    def account(self):
        self.run.save_account(self.settings, self.ss.Login("player", "my secret"))
        self.run.save_choice(self.settings, self.wanted, None)

    async def settle(self, app, pilot):
        for _ in range(3):
            await app.workers.wait_for_complete()
            await pilot.pause()

    async def golden(self, app, pilot):
        await self.settle(app, pilot)
        await pilot.press("g")
        await self.settle(app, pilot)
        page = app.screen
        self.assertIsInstance(page, self.tui.GoldenOverviewScreen)
        table = page.query_one("#golden-table")
        table.move_cursor(row=table.get_row_index("snes"))
        await pilot.pause()
        return page

    async def test_a_run_from_the_button_to_the_report(self):
        self.account()
        self.replies = [(200, {"ssuser": dict(self.USER)}), (200, self.full(b"g")), (200, self.PNG)]
        app = self.app(self.roms)
        async with app.run_test(size=(160, 45)) as pilot:
            page = await self.golden(app, pilot)
            page.query_one("#golden-scrape").press()
            await self.settle(app, pilot)
            self.assertEqual(app.screen.labels, ["Only snes", "All platforms", "Cancel"])
            await pilot.press("enter")
            await self.settle(app, pilot)
            self.assertIn("Games with gaps: 1", app.screen.message)
            await pilot.press("enter")
            await self.settle(app, pilot)
            self.assertIn("Games filled: 1", app.screen.message)
            await pilot.press("enter")
            await pilot.pause()
            self.assertIs(app.screen, page)
            self.assertFalse(app.deleting)
            self.assertEqual((str(page.query_one("#golden-scrape").label), page.rows["snes"].state),
                             ("Scrape...", "outdated"))
        self.assertEqual(self.info("snes", "Game (USA).sfc")["publisher"], "Maker")

    async def test_the_button_stops_a_run(self):
        self.account()
        self.replies = [(200, {"ssuser": dict(self.USER)})]
        begun, go_on = threading.Event(), threading.Event()
        self.addCleanup(go_on.set)

        def slow(_plan, _client, _config, report, stop):
            report("snes: Game", 0, 1)
            begun.set()
            go_on.wait(20)
            outcome = self.run.ScrapeOutcome()
            outcome.remaining = 1 if stop.is_set() else 0
            return outcome

        app = self.app(self.roms)
        with mock.patch.object(self.run, "run_scrape", slow):
            async with app.run_test(size=(160, 45)) as pilot:
                page = await self.golden(app, pilot)
                page.query_one("#golden-scrape").press()
                await self.settle(app, pilot)
                await pilot.press("enter")
                await self.settle(app, pilot)
                await pilot.press("enter")
                while not begun.is_set():
                    await pilot.pause(0.01)
                button = page.query_one("#golden-scrape")
                self.assertEqual((str(button.label), button.disabled, page.query_one("#golden-back").disabled),
                                 ("Stop", False, True))
                await pilot.press("escape")  # nothing leaves the page meanwhile
                self.assertIs(app.screen, page)
                button.press()
                await pilot.pause()
                self.assertTrue(button.disabled)
                go_on.set()
                await self.settle(app, pilot)
                self.assertIn("Not reached: 1", app.screen.message)

    async def test_without_an_account_it_is_asked_first(self):
        self.replies = [(200, {"ssuser": dict(self.USER)})]
        app = self.app(self.roms)
        async with app.run_test(size=(120, 45)) as pilot:
            page = await self.golden(app, pilot)
            page.query_one("#golden-scrape").press()
            await self.settle(app, pilot)
            form = app.screen
            self.assertIsInstance(form, self.tui.ScreenScraperScreen)
            form.query_one("#scraper-name").value = "player"
            await pilot.press("ctrl+s")
            await pilot.pause()
            self.assertIs(app.screen, form)  # the password is missing
            form.query_one("#scraper-password").value = "my secret"
            form.check()
            await self.settle(app, pilot)
            self.assertIn("97 of 100", str(form.query_one("#scraper-result").render()))
            form.query_one("#scraper-want-genre").value = True
            form.query_one("#scraper-language").value = "fr"
            await pilot.press("ctrl+s")
            await self.settle(app, pilot)
            self.assertEqual(app.screen.values, ["snes", "", None])  # then the question which games
            await pilot.press("escape")
        self.assertEqual(self.run.load_account(self.settings).password, "my secret")
        wanted, language = self.run.load_choice(self.settings)
        self.assertIn("genre", wanted)
        self.assertEqual(language, "fr")

    def found(self, *games):
        return {"ssuser": dict(self.USER), "jeux": list(games)}

    def entry(self, number, name, maker):
        return ScrapeWindowTests.entry(self, number, name, maker)

    async def test_a_game_of_the_golden_copy_searched_by_name(self):
        self.account()
        self.replies = [(200, self.found(self.entry(8, "First", "A"), self.entry(9, "Second", "B"))), (200, self.PNG)]
        app = self.app(self.roms)
        async with app.run_test(size=(160, 45)) as pilot:
            page = await self.golden(app, pilot)
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("enter")
            await self.settle(app, pilot)
            self.assertIn("MISSING\n  Publisher, Box art", app.screen.text().plain)
            await pilot.press("s")
            await self.settle(app, pilot)
            search = app.screen
            self.assertIsInstance(search, self.tui.ScreenScraperSearchScreen)
            self.assertEqual(search.query_one("#search-text").value, "Game")
            await pilot.press("down")
            await pilot.pause()
            self.assertIn("About Second", str(search.query_one("#search-details").render()))
            await pilot.press("enter")
            await self.settle(app, pilot)
            self.assertIsInstance(app.screen, self.tui.GoldenGameScreen)
            text = app.screen.text().plain
            self.assertIn("Publisher: B", text)
            self.assertNotIn("MISSING", text)
            self.assertEqual(page.rows["snes"].state, "outdated")
        self.assertEqual(self.info("snes", "Game (USA).sfc")["publisher"], "B")

    async def test_a_game_of_the_list_searched_by_name_and_esc(self):
        self.account()
        self.replies = [(200, self.found()), (200, self.found(self.entry(8, "First", "A"))), (200, self.PNG)]
        app = self.app(self.roms / "snes")
        async with app.run_test(size=(160, 45)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("enter")
            await pilot.pause()
            view = app.screen
            await pilot.press("s")
            await self.settle(app, pilot)
            search = app.screen
            self.assertIn("Nothing found", str(search.query_one("#search-result").render()))
            self.assertTrue(search.query_one("#search-take").disabled)
            await pilot.press("escape")
            await pilot.pause()
            self.assertIs(app.screen, view)
            await pilot.press("s")
            await self.settle(app, pilot)
            await pilot.press("ctrl+s")
            await self.settle(app, pilot)
            self.assertIs(app.screen, view)
            self.assertIn("Publisher: A  \u21d0", view.text().plain)

    async def test_discarding_everything(self):
        self.account()
        self.replies = [(200, self.full(b"g")), (200, self.PNG)]
        self.run.run_scrape(self.plan(only="snes"), self.client(), self.config)
        app = self.app(self.roms)
        async with app.run_test(size=(120, 50)) as pilot:
            await self.settle(app, pilot)
            app.push_screen(self.tui.ScreenScraperScreen())
            await pilot.pause()
            form = app.screen
            form.discard()
            await pilot.pause()
            self.assertIn("ScreenScraper: 1.", app.screen.message)
            await pilot.press("left", "enter")
            await self.settle(app, pilot)
            self.assertIn("Games cleared: 1", str(form.query_one("#scraper-discarded").render()))
            form.discard()
            self.assertIn("No game has", str(form.query_one("#scraper-discarded").render()))
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsNot(app.screen, form)
        self.assertIsNone(self.info("snes", "Game (USA).sfc")["publisher"])

    async def test_the_settings_lead_to_the_account(self):
        app = self.app(self.roms)
        app.config_file = rf.ConfigFile(self.roms.parent / "config.json", self.roms.parent / "config.json")
        async with app.run_test(size=(120, 50)) as pilot:
            await self.settle(app, pilot)
            app.push_screen(self.tui.SettingsScreen(app.config_file))
            await pilot.pause()
            app.screen.query_one("#settings-scraper").press()
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.ScreenScraperScreen)
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, self.tui.SettingsScreen)


def _png(width=20, height=10):
    import zlib

    def chunk(kind, data):
        return len(data).to_bytes(4, "big") + kind + data + zlib.crc32(kind + data).to_bytes(4, "big")

    rows = (b"\0" + b"\xff\x00\x00" * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", width.to_bytes(4, "big") + height.to_bytes(4, "big")
                                         + b"\x08\x02\0\0\0") + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class NewGameViewTests(OverviewWindowBase):
    """Merkliste 165: the media as pictures and tiles, what is missing, the next game."""

    LIST = """<gameList>
      <game><path>./Title (USA).nes</path><name>Title Fight</name><desc>A game.</desc><rating>0.8</rating>
        <players>1-2</players><publisher>Maker</publisher><boxart>./m/box.png</boxart><image>./m/box.png</image>
        <video>./m/film.mp4</video><fanart>./m/broken.png</fanart></game>
      <game><path>./Only (Japan).nes</path><name>Only One</name><screenshot>./m/shot.png</screenshot></game>
    </gameList>"""

    def setUp(self):
        super().setUp()
        self.write("nes", "Title (USA).nes", b"usa")
        self.write("nes", "Title (Japan).nes", b"jap")
        self.write("nes", "Only (Japan).nes", b"only")
        folder = self.roms / "nes"
        (folder / "m").mkdir()
        for name, data in (("box.png", _png(20, 40)), ("shot.png", _png()), ("film.mp4", b"film"),
                           ("broken.png", b"\x89PNG\r\n\x1a\nno")):
            (folder / "m" / name).write_bytes(data)
        (folder / "gamelist.xml").write_text(self.LIST, encoding="utf-8")
        import workbench_db

        workbench_db.overview(self.roms, self.config)
        workbench_db.scan_all(self.roms, config=self.config)

    def opened(self, name="Title (USA).nes"):
        window = self.make_window(self.roms / "nes")
        window.root.geometry("1200x800")
        window.root.deiconify()
        window.open_folder(self.roms / "nes")
        self.wait(window)
        row = next(row for row, (_result, entry) in window._files.items() if entry.path.name == name)
        window.tree.selection_set(row)
        window.tree.focus(row)
        window._enter_key()
        return window, window.info_panel

    def until(self, window, done):
        deadline = time.monotonic() + 20
        while not done() and time.monotonic() < deadline:
            window.root.update()
            time.sleep(0.005)
        self.assertTrue(done())

    def pictures(self, window, panel):
        """Waits until every picture of the view is read."""
        self.until(window, lambda: panel._asked and panel._job is None and panel._asked <= panel.photos.keys())
        return {key[0].name: photo for key, photo in panel.photos.items()}

    def test_tiles_and_what_is_missing(self):
        window, panel = self.opened()
        tiles = {tile.label: tile for tile in panel.view.tiles}
        self.assertEqual(list(tiles), ["Box art", "Screenshot", "Logo", "Video", "Manual", "fanart"])
        self.assertEqual(tiles["Box art"].path, self.roms / "nes" / "m" / "box.png")
        self.assertIsNone(tiles["Screenshot"].path)  # the same file as the box art is shown once
        self.assertEqual(panel.view.gaps, ["release_date"])
        self.assertFalse(tiles["Manual"].lacking)  # not chosen in the settings
        text = panel.plain_text()
        self.assertIn("MISSING\nReleased\n", text)
        self.assertIn("★★★★☆  4 / 5", text)
        self.assertIn("- Title (Japan).nes", text)
        photos = self.pictures(window, panel)
        self.assertIsNotNone(photos["box.png"])
        self.assertIsNone(photos["broken.png"])  # said so on its tile, nothing else happens
        panel.view.rating = 0.9
        panel.show(panel.view)
        self.assertIn("★★★★½  4.5 / 5", panel.plain_text())

    def test_arrows_choose_enter_opens_esc_closes(self):
        import workbench_golden

        window, panel = self.opened()
        self.assertEqual(panel.view.tiles[panel.chosen].category, "boxart")
        panel.step(1)
        self.assertEqual(panel.view.tiles[panel.chosen].category, "video")  # what is not there is passed over
        with mock.patch.object(workbench_golden, "open_in_file_manager", return_value=None) as opened:
            window._enter_key()
            opened.assert_called_once_with(self.roms / "nes" / "m" / "film.mp4")
            window._open_golden_folder()
            opened.assert_called_with(self.roms / "nes")
        self.assertIs(window.info_panel, panel)
        panel.step(9)
        panel.step(-9)
        self.assertEqual(panel.view.tiles[panel.chosen].category, "boxart")
        window._on_escape()
        self.assertIsNone(window.info_panel)

    def test_a_click_chooses_a_tile(self):
        window, panel = self.opened()
        self.pictures(window, panel)
        left, top, right, bottom, _index = next(box for box in panel._boxes if box[4] == 3)
        event = type("Event", (), {"x": (left + right) // 2, "y": (top + bottom) // 2})()
        self.assertTrue(panel._clicked(event))
        self.assertEqual(panel.chosen, 3)
        left, top, right, bottom, _index = next(box for box in panel._boxes if box[4] == 4)
        self.assertFalse(panel._clicked(type("Event", (), {"x": left + 2, "y": top + 2})()))  # no manual there
        self.assertEqual(panel.chosen, 3)

    def test_a_program_named_by_a_gamelist_is_never_started(self):
        import workbench_gameview
        import workbench_golden

        path = self.roms / "nes" / "m" / "box.exe"
        path.write_bytes(b"MZ")
        with mock.patch.object(workbench_golden, "open_in_file_manager") as opened:
            text = workbench_gameview.open_medium(workbench_gameview.Tile("boxart", "Box art", path))
        opened.assert_not_called()
        self.assertIn("box.exe", text)

    def test_the_next_game_and_the_end_of_the_list(self):
        window, panel = self.opened("Only (Japan).nes")
        self.assertEqual((panel.view.title, panel.place.cget("text")), ("Only One", "1 / 2"))
        self.assertTrue(panel.previous_button.instate(["disabled"]))
        window.page_game(1)
        self.assertIs(window.info_panel, panel)
        self.assertEqual((panel.view.title, panel.place.cget("text")), ("Title Fight", "2 / 2"))
        window.page_game(1)
        self.assertIn("No further game", window.status.get())
        window._on_escape()
        self.assertEqual(window._highlighted()[1].path.name, "Title (USA).nes")  # the list follows

    def test_the_golden_copy_shows_the_discarded_versions(self):
        import workbench_golden

        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))
        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.open_golden()
        window.open_golden_view("nes", "current")
        page = window.info_panel
        page.tree.selection_set("nes/Title (USA).nes")
        page.open()
        panel = window.info_panel
        self.until(window, lambda: "- Title (Japan).nes" in panel.plain_text())
        self.assertEqual(panel.view.tiles[0].path.parent, page.folder / "Media")
        self.assertTrue(panel.view.tiles[0].path.is_file())
        window.page_game(-1)
        self.assertEqual(panel.view.title, "Only One")
        self.assertNotIn("Japan).nes   1 KB   discarded", panel.plain_text())
        self.assertEqual(page.selected().name, "Only One")
        window._on_escape()
        self.assertIs(window.info_panel, page)

    def test_a_game_of_the_golden_copy_is_excluded_from_the_export(self):
        """Merkliste 168: the button, x and k in the game's view."""
        import workbench_golden
        from workbench_db import Collection

        workbench_golden.run_golden(workbench_golden.golden_plan(self.roms, self.config, scan=True))

        def locked():
            with Collection(self.roms) as collection:
                return set(collection.locked_games())

        window = self.make_window(self.roms)
        window.open_folder(self.roms)
        window.open_golden()
        window.open_golden_view("nes", "current")
        page = window.info_panel
        page.tree.selection_set("nes/Title (USA).nes")
        page.open()
        panel = window.info_panel
        self.assertEqual(panel.export_button.cget("text"), "Exclude from export (x)")
        panel.export_button.invoke()
        self.assertEqual(locked(), {"nes/Title (USA).nes"})
        self.assertIn("no export takes it", window.status.get())
        self.assertIn("Locked", panel.plain_text())
        self.assertEqual(panel.export_button.cget("text"), "Allow export (k)")
        self.assertTrue(page.changed)
        window.demote_selected()  # x: excluded already
        self.assertEqual(locked(), {"nes/Title (USA).nes"})
        window.page_game(-1)  # the button follows the game shown
        self.assertEqual(panel.export_button.cget("text"), "Exclude from export (x)")
        window.page_game(1)
        self.assertEqual(panel.export_button.cget("text"), "Allow export (k)")
        window.promote_selected()  # k
        self.assertEqual(locked(), set())
        self.assertEqual(panel.export_button.cget("text"), "Exclude from export (x)")
        window._on_escape()
        self.assertEqual(page.selected().file, "Title (USA).nes")

    def test_pictures_without_pillow(self):
        import workbench_gameview

        folder = self.roms / "nes" / "m"
        (folder / "box.jpg").write_bytes(b"\xff\xd8\xff")
        with mock.patch.dict(sys.modules, {"PIL": None}):
            self.assertEqual(workbench_gameview.load_picture(folder / "box.png", 10, 10), _png(20, 40))
            self.assertIsNone(workbench_gameview.load_picture(folder / "box.jpg", 10, 10))
        self.assertIsNone(workbench_gameview.load_picture(folder / "missing.png", 10, 10))


class NewGameViewTerminalTests(OverviewTerminalBase):
    async def test_the_next_game_and_the_folder(self):
        import workbench_golden

        (self.roms / "nes" / "Only (Japan).nes").write_bytes(b"o")
        app = self.app(self.roms / "nes")
        async with app.run_test(size=(120, 40)) as pilot:
            await self.settle(app, pilot)
            await pilot.press("enter")
            await pilot.pause()
            view = app.screen
            self.assertIn("Only (Japan).nes", view.text().plain)
            self.assertIn("MISSING", view.text().plain)
            await pilot.press("pagedown")
            await pilot.pause()
            self.assertIs(app.screen, view)
            self.assertIn("- Title (Japan).nes", view.text().plain)
            await pilot.press("pagedown")  # the last one
            await pilot.pause()
            self.assertIn("- Title (Japan).nes", view.text().plain)
            with mock.patch.object(workbench_golden, "open_in_file_manager", return_value=None) as opened:
                await pilot.press("o")
            opened.assert_called_once_with(self.roms / "nes")
            await pilot.press("pageup", "enter")
            await pilot.pause()
            self.assertIsNot(app.screen, view)
            self.assertEqual(app._highlighted()[1].path.name, "Only (Japan).nes")

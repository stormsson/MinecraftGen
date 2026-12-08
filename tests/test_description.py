import copy
import unittest
from pathlib import Path

import yaml

from postprocess import DescriptionError, load_description, validate_description
from postprocess.description import schema
from rules.locks import COLORS, TOOL

SAMPLE = Path(__file__).parent.parent / "examples" / "adventures" / "golden_carrot.yaml"

MINIMAL = {"schema_version": 1, "title": "Tiny"}


def lock(id_, color, **kw):
    return {"id": id_, "tool": "colored_lock", "color": color, **kw}


class DescriptionTest(unittest.TestCase):
    def problems(self, data):
        with self.assertRaises(DescriptionError) as cm:
            validate_description(data)
        return "\n".join(cm.exception.problems)

    def with_content(self, *entries, **top):
        return {**MINIMAL, **top, "content": list(entries)}

    # valid files

    def test_sample_is_valid(self):
        desc = load_description(SAMPLE)
        self.assertEqual(desc["title"], "The Golden Carrot")
        ids = [e["id"] for e in desc["content"]]
        self.assertIn("grumble", ids)

    def test_minimal_gets_defaults(self):
        desc = validate_description(copy.deepcopy(MINIMAL))
        self.assertEqual((desc["language"], desc["audience"], desc["content"]), ("en", "kids", []))

    def test_entry_defaults(self):
        desc = validate_description(self.with_content(
            lock("red_door", "red"),
            {"id": "food", "tool": "item", "item": "bread"},
        ))
        door, food = desc["content"]
        self.assertEqual((door["required"], door["key"]), (False, {"spare": False}))
        self.assertEqual((food["count"], food["in"]), (1, "chest"))

    def test_puzzle_key(self):
        desc = validate_description(self.with_content(lock("red_door", "red", key={"puzzle": "simon"})))
        self.assertEqual(desc["content"][0]["key"], {"spare": False, "puzzle": "simon", "difficulty": 1})
        desc = validate_description(self.with_content(
            lock("red_door", "red", key={"puzzle": "switchboard", "difficulty": 3, "distance": "close"})))
        self.assertEqual(desc["content"][0]["key"]["difficulty"], 3)

    def test_puzzle_key_errors(self):
        self.assertIn("maze", self.problems(self.with_content(lock("d", "red", key={"puzzle": "maze"}))))
        self.assertIn("4", self.problems(self.with_content(lock("d", "red", key={"puzzle": "simon", "difficulty": 4}))))
        self.assertIn("spare and puzzle", self.problems(self.with_content(
            lock("d", "red", key={"puzzle": "simon", "spare": True}))))
        self.assertIn("difficulty needs a puzzle", self.problems(self.with_content(lock("d", "red", key={"difficulty": 2}))))

    def test_puzzle_enum_matches_rule(self):
        from rules.puzzles import TYPES
        enum = schema()["$defs"]["colored_lock"]["properties"]["key"]["properties"]["puzzle"]["enum"]
        self.assertEqual(sorted(enum), sorted(TYPES))

    # schema errors

    def test_missing_title(self):
        self.assertIn("'title' is a required property", self.problems({"schema_version": 1}))

    def test_unknown_top_field(self):
        self.assertIn("items", self.problems({**MINIMAL, "items": []}))

    def test_unknown_tool(self):
        self.assertIn("content/0", self.problems(self.with_content({"id": "x", "tool": "laser"})))

    def test_unknown_field_on_tool(self):
        msg = self.problems(self.with_content(lock("red_door", "red", lines=["no"])))
        self.assertIn("lines", msg)

    def test_unknown_field_on_key(self):
        self.assertIn("colour", self.problems(self.with_content(lock("red_door", "red", key={"colour": "red"}))))

    def test_bad_color(self):
        self.assertIn("purple", self.problems(self.with_content(lock("d", "purple"))))

    def test_sign_max_four_lines(self):
        sign = {"id": "s", "tool": "sign", "lines": ["a", "b", "c", "d", "e"]}
        self.assertIn("content/0/lines", self.problems(self.with_content(sign)))

    def test_sign_line_too_long(self):
        sign = {"id": "s", "tool": "sign", "lines": ["this line is far too long"]}
        self.assertIn("content/0/lines/0", self.problems(self.with_content(sign)))

    def test_path_off_is_a_yaml_boolean(self):
        data = yaml.safe_load("schema_version: 1\ntitle: T\ncontent:\n"
                              "  - {id: m, tool: monster, mob: zombie, path: off}\n")
        self.assertIn("content/0/path", self.problems(data))

    def test_bad_id(self):
        self.assertIn("Red Door", self.problems(self.with_content(lock("Red Door", "red"))))

    # cross-checks

    def test_duplicate_id(self):
        self.assertIn("duplicate id 'a'", self.problems(self.with_content(lock("a", "red"), lock("a", "blue"))))

    def test_same_color_twice(self):
        self.assertIn("color red already used", self.problems(self.with_content(lock("a", "red"), lock("b", "red"))))

    def test_unknown_reference(self):
        sign = {"id": "s", "tool": "sign", "lines": ["hi"], "near": "ghost"}
        self.assertIn("near 'ghost' is not a content id", self.problems(self.with_content(sign)))

    def test_behind_must_be_a_lock(self):
        sign = {"id": "s", "tool": "sign", "lines": ["hi"]}
        book = {"id": "b", "tool": "book", "title": "T", "pages": ["p"], "behind": "s"}
        self.assertIn("behind 's' must be a colored_lock", self.problems(self.with_content(sign, book)))

    def test_key_behind_own_door(self):
        msg = self.problems(self.with_content(lock("red_door", "red", key={"behind": "red_door"})))
        self.assertIn("key cannot be behind its own door", msg)

    def test_key_near_own_door_is_fine(self):
        validate_description(self.with_content(lock("red_door", "red", key={"near": "red_door"})))

    def test_lock_loop(self):
        msg = self.problems(self.with_content(lock("a", "red", behind="b"), lock("b", "blue", behind="a")))
        self.assertIn("loop", msg)
        self.assertEqual(msg.count("loop"), 1)

    def test_drop_must_be_special_item(self):
        boss = {"id": "boss", "tool": "boss", "mob": "zombie", "name": "B", "drops": ["s"]}
        sign = {"id": "s", "tool": "sign", "lines": ["hi"]}
        self.assertIn("must be a special_item", self.problems(self.with_content(boss, sign)))

    def test_dropped_item_needs_in_drop(self):
        boss = {"id": "boss", "tool": "boss", "mob": "zombie", "name": "B", "drops": ["gem"]}
        gem = {"id": "gem", "tool": "special_item", "item": "diamond", "name": "Gem"}
        self.assertIn("needs in: drop", self.problems(self.with_content(boss, gem)))

    def test_in_drop_without_boss(self):
        gem = {"id": "gem", "tool": "special_item", "item": "diamond", "name": "Gem", "in": "drop"}
        self.assertIn("no boss drops it", self.problems(self.with_content(gem)))

    def test_kids_reject_creeper(self):
        msg = self.problems({**MINIMAL, "monsters": {"amount": "few", "mobs": ["creeper"]}})
        self.assertIn("'creeper' is not kid-friendly", msg)

    def test_normal_audience_allows_creeper(self):
        validate_description({**MINIMAL, "audience": "normal", "monsters": {"mobs": ["minecraft:creeper"]}})

    def test_too_many_locks(self):
        # only 4 colors exist, so a 5th lock also repeats a color
        locks = [lock(f"d{i}", c) for i, c in enumerate([*COLORS, "red"])]
        self.assertIn("max 4", self.problems(self.with_content(*locks)))

    def test_all_problems_reported(self):
        msg = self.problems(self.with_content(lock("a", "red"), lock("a", "red")))
        self.assertIn("duplicate id", msg)
        self.assertIn("already used", msg)

    def test_yaml_syntax_error(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.yaml"
            bad.write_text("title: [unclosed\n", encoding="utf-8")
            with self.assertRaises(DescriptionError) as cm:
                load_description(bad)
            self.assertIn("YAML", cm.exception.problems[0])


class SchemaMatchesToolsTest(unittest.TestCase):
    """The schema is hand-written; these keep it in line with the rules' TOOL dicts."""

    def test_lock_colors(self):
        self.assertEqual(schema()["$defs"]["color"]["enum"], list(TOOL["params"]["color"]))

    def test_lock_tool_name(self):
        tools = schema()["$defs"]["entry"]["properties"]["tool"]["enum"]
        self.assertIn(TOOL["name"], tools)

    def test_max_locks(self):
        from postprocess.description import MAX_LOCKS
        self.assertEqual(MAX_LOCKS, TOOL["max_per_level"])

    def test_sample_round_trips_through_yaml(self):
        data = yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))
        validate_description(data)


if __name__ == "__main__":
    unittest.main()

"""The tool registry (postprocess/registry.py) against the rules and the docs."""
import re
import unittest
from pathlib import Path

from postprocess import registry
from rules import RULES

DOCS = Path(__file__).resolve().parent.parent / "docs"


def table_rows(path: Path) -> dict[str, list[str]]:
    """First-column `name` -> cells, for every markdown table row of the page."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        m = re.fullmatch(r"`([a-z_]+)`", cells[0]) if line.startswith("|") else None
        if m:
            out[m.group(1)] = cells
    return out


def plain(md: str) -> str:
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)


class RegistryTest(unittest.TestCase):
    def test_every_tool_has_a_docs_row_with_its_status(self):
        rows = table_rows(DOCS / "post-processing" / "tools.md")
        for name, tool in registry.TOOLS.items():
            self.assertIn(name, rows, f"tool {name} has no row in docs/post-processing/tools.md")
            self.assertEqual(plain(rows[name][-1]), tool.status, name)
        self.assertEqual(set(rows) - set(registry.TOOLS), set(), "docs rows without a registered tool")

    def test_every_rule_has_a_docs_page(self):
        index = (DOCS / "rules" / "index.md").read_text(encoding="utf-8")
        for name in RULES:
            page = name.replace("_", "-") + ".md"
            self.assertIn(f"]({page})", index, f"rule {name}: no link in docs/rules/index.md")
            self.assertTrue((DOCS / "rules" / page).exists(), page)

    def test_tool_rules_exist(self):
        for tool in registry.TOOLS.values():
            if tool.rule is not None:
                self.assertIn(tool.rule, RULES, tool.name)

    def test_placers_write_registered_tools(self):
        names = [p.name for p in registry.PLACERS]
        self.assertEqual(len(names), len(set(names)))
        for p in registry.PLACERS:
            for t in p.tools:
                self.assertIn(t, registry.TOOLS, p.name)
            for t in p.places:
                self.assertTrue(any(t in tool.description for tool in registry.TOOLS.values()), t)
        self.assertEqual(names[-1], "decoration")   # last: it fills what the others left free

    def test_each_marker_kind_belongs_to_one_tool(self):
        kinds = [k for t in registry.TOOLS.values() for k in t.markers]
        self.assertEqual(len(kinds), len(set(kinds)))


if __name__ == "__main__":
    unittest.main()

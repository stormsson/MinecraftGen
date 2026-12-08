"""Package layering (CLAUDE.md): which package may import which.

- mccommon imports none of the other packages;
- postprocess and mcexport never import each other's __main__;
- mcgen imports neither postprocess, mcexport nor rules, except mcgen/build.py.
"""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ("mccommon", "mcgen", "mcexport", "rules", "postprocess")
# The one exception: mcgen/build.py is the whole-pipeline orchestrator (python -m mcgen.build), so it
# runs postprocess and mcexport. It imports them inside functions; nothing else in mcgen imports it.
MCGEN_ORCHESTRATOR = "mcgen/build"


def imports(package: str) -> dict[str, set[str]]:
    """Absolute module names imported by each .py file of `package` (relative imports resolved)."""
    out = {}
    for path in sorted((ROOT / package).rglob("*.py")):
        rel = path.relative_to(ROOT).with_suffix("")
        mod_parts = list(rel.parts)
        pkg_parts = mod_parts[:-1]          # the package a relative import starts from
        found = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base = pkg_parts[:len(pkg_parts) - node.level + 1]
                    name = ".".join(base + ([node.module] if node.module else []))
                else:
                    name = node.module or ""
                found.add(name)
                found |= {f"{name}.{a.name}" for a in node.names}   # "from pkg import __main__"
        out["/".join(rel.parts)] = found
    return out


def offenders(package: str, banned) -> list[str]:
    return [f"{f} imports {m}" for f, mods in imports(package).items() for m in sorted(mods) if banned(m)]


def top(m: str) -> str:
    return m.split(".")[0]


class LayeringTest(unittest.TestCase):
    def test_mccommon_imports_no_other_package(self):
        self.assertEqual(offenders("mccommon", lambda m: top(m) in PACKAGES and top(m) != "mccommon"), [])

    def test_postprocess_and_mcexport_do_not_import_each_others_main(self):
        self.assertEqual(offenders("postprocess", lambda m: m.startswith("mcexport.__main__")), [])
        self.assertEqual(offenders("mcexport", lambda m: m.startswith("postprocess.__main__")), [])

    def test_mcgen_imports_neither(self):
        found = offenders("mcgen", lambda m: top(m) in ("postprocess", "mcexport", "rules"))
        self.assertEqual([f for f in found if not f.startswith(MCGEN_ORCHESTRATOR + " ")], [])

    def test_no_mcgen_module_imports_the_orchestrator(self):
        users = [f for f, mods in imports("mcgen").items() if "mcgen.build" in mods and f != MCGEN_ORCHESTRATOR]
        self.assertEqual(users, [])
        self.assertIn(MCGEN_ORCHESTRATOR, imports("mcgen"))       # the exemption names a real module

    def test_resolves_relative_imports(self):
        mods = imports("mcexport")["mcexport/__main__"]
        self.assertIn("mcexport.datapack", mods)


if __name__ == "__main__":
    unittest.main()

"""The docs say what is true: claims found stale stay out, and every command they name can be run.

Two checks, read from the files without running anything:
- phrases that were once true and are no longer (the studio's requests have gone to live providers since
  13 December 2026; the site starts Cloud Run runs; the bucket's object count is an old one) do not come back, in
  README.md, docs/*.md or studio/providers.py, however a line wraps them;
- every `python -m studio.<module>` in README.md and docs/*.md names a module of studio/ (or a package with a
  __main__.py) that has a top-level main() and runs it when started with -m. A module still being written is left
  out of the docs until it is there.
"""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]

# phrase -> what is true instead (the message when it comes back)
STALE = {
    "no request has been sent to a live provider":
        "requests have gone to live providers since 13 December 2026 (docs/MODELS.md, Status, Live)",
    "no request has been sent to a live account":
        "requests have gone to live accounts since 13 December 2026 (docs/MODELS.md, Status, Live)",
    "so far everything offline":
        "the routes were also used with live accounts (docs/MODELS.md, Status, Live)",
    "This path has not been tried yet":
        "the proxy's network secrets carried the keys for every live request of December 2026",
    "Not checked**: every route against a live account":
        "most api routes have gone through live; only the runway routes and a route's first use are unchecked",
    "The site's part is not in place yet":
        "studio/webapp/hosted.py starts, follows and stops Cloud Run runs (tests/test_hosted_cloud.py)",
    "starts runs once the site's part is in place":
        "the site's part is in place; only the Cloud Run job is not deployed",
    "checked on 16 December 2026: 9,192 objects":
        "that count was taken at the GPT film's version 15; later saves are not in it",
}

COMMAND = re.compile(r"\bpython3? -m (studio(?:\.[A-Za-z_]\w*)+)")


def flat(text: str) -> str:
    """The text with every run of blanks and line ends made one space, so a phrase is found across a wrapped line."""
    return " ".join(text.split())


def module_file(name: str) -> Path | None:
    """The file `python -m name` runs: name.py, or a package's __main__.py; None when there is neither."""
    base = ROOT.joinpath(*name.split("."))
    if base.is_dir():
        main = base / "__main__.py"
        return main if main.is_file() else None
    path = base.with_suffix(".py")
    return path if path.is_file() else None


def runs_main(path: Path) -> tuple[bool, bool]:
    """(the module defines main() at its top level, it has an `if __name__ == "__main__":` block)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    defines = any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "main" for n in tree.body)
    guard = any(isinstance(n, ast.If) and "__main__" in ast.unparse(n.test) for n in tree.body)
    return defines, guard


class StaleClaimsTest(unittest.TestCase):
    def test_stale_claims_stay_out(self):
        files = [*DOCS, ROOT / "studio" / "providers.py"]
        for path in files:
            text = flat(path.read_text(encoding="utf-8"))
            for phrase, instead in STALE.items():
                with self.subTest(file=path.relative_to(ROOT).as_posix(), phrase=phrase):
                    self.assertNotIn(flat(phrase), text, f"stale: {instead}")

    def test_the_phrase_check_sees_a_wrapped_line(self):
        self.assertIn(flat("no request has been sent to a live provider"),
                      flat("and no request has been sent\nto a live   provider."))


class CommandsTest(unittest.TestCase):
    def commands(self) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for path in DOCS:
            for name in COMMAND.findall(path.read_text(encoding="utf-8")):
                found.setdefault(name, []).append(path.relative_to(ROOT).as_posix())
        return found

    def test_the_docs_name_commands(self):
        # the pattern still finds them: a check that matched nothing would pass whatever the docs said
        found = self.commands()
        for name in ("studio.produce", "studio.store", "studio.webapp", "studio.webapp.cloudrun"):
            self.assertIn(name, found)

    def test_every_command_is_a_module_with_main(self):
        for name, where in sorted(self.commands().items()):
            with self.subTest(module=name, named_in=sorted(set(where))):
                path = module_file(name)
                self.assertIsNotNone(path, f"python -m {name}: no such module under studio/")
                defines, guard = runs_main(path)
                self.assertTrue(defines, f"{path.relative_to(ROOT)} has no top-level main()")
                self.assertTrue(guard, f"{path.relative_to(ROOT)} does not run main() when started with -m")

    def test_a_missing_module_is_caught(self):
        self.assertIsNone(module_file("studio.no_such_step"))
        self.assertEqual(module_file("studio.webapp"), ROOT / "studio" / "webapp" / "__main__.py")
        self.assertEqual(module_file("studio.webapp.cloudrun"), ROOT / "studio" / "webapp" / "cloudrun.py")


class PointersTest(unittest.TestCase):
    def test_the_method_the_readme_points_to_is_there(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for rel in re.findall(r"`(\.claude/skills/[^`\s]+)`", readme):
            with self.subTest(path=rel):
                self.assertTrue((ROOT / rel).exists(), f"README.md names {rel}, which is not there")
        self.assertIn(".claude/skills/film-studio/SKILL.md", readme)


if __name__ == "__main__":
    unittest.main()

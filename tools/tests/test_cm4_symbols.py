import tempfile
import unittest
from pathlib import Path

from tools.cm4_symbols import inspect_symbols


class Cm4SymbolsTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2])
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_source(self, relative_path, source):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        return path

    def test_outline_and_symbol_source_include_nested_unicode_and_decorator(self):
        self.write_source(
            "module.py",
            "@decorator\nclass Outer:\n    @staticmethod\n    async def inner():\n        return 'café'\n",
        )

        outline = inspect_symbols(self.root, "module.py")
        selected = inspect_symbols(self.root, "module.py", "Outer.inner")

        self.assertEqual(
            [(item["name"], item["kind"], item["start_line"], item["end_line"])
             for item in outline["symbols"]],
            [("Outer", "class", 1, 5), ("Outer.inner", "async_function", 3, 5)],
        )
        self.assertEqual(selected["source"], "    @staticmethod\n    async def inner():\n        return 'café'\n")

    def test_duplicate_qualified_name_is_rejected_as_ambiguous(self):
        self.write_source("module.py", "def repeated():\n    pass\n\ndef repeated():\n    pass\n")

        with self.assertRaisesRegex(ValueError, "Ambiguous symbol"):
            inspect_symbols(self.root, "module.py", "repeated")

    def test_path_traversal_is_rejected(self):
        outside = Path(self.temp_dir.name).parent / f"{self.root.name}-outside.py"
        relative_outside = f"../{outside.name}"
        outside.write_text("def unsafe(): pass\n", encoding="utf-8")
        try:
            with self.assertRaisesRegex(ValueError, "within the repository"):
                inspect_symbols(self.root, relative_outside)
        finally:
            outside.unlink(missing_ok=True)

    def test_source_is_parsed_without_executing_module(self):
        marker = self.root / "executed.txt"
        self.write_source(
            "module.py",
            f"from pathlib import Path\nPath({str(marker)!r}).write_text('executed')\ndef safe():\n    pass\n",
        )

        outline = inspect_symbols(self.root, "module.py")

        self.assertTrue(any(item["name"] == "safe" for item in outline["symbols"]))
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()

"""Independent regressions for exact-byte source pin validation."""
from pathlib import Path
import tempfile
import unittest

from pipeline_v2.experiments.cm4_r32_runtime_compat import core

REPO = Path(__file__).resolve().parents[4]
RUNTIMES = (
    "638ebda3692a0a97057db63a38004526883d7a71",
    "a250c887cd636630c6b33bcf67c2e17d1c06d528",
    "fcd2e0ffeab91742978bb5a20b3db72934b0a77c",
)


class ExactPinTests(unittest.TestCase):
    def test_historical_trees_are_read_as_raw_git_blobs(self):
        for revision in RUNTIMES:
            with self.subTest(revision=revision):
                sources = core.git_sources(REPO, revision)
                self.assertTrue(sources)
                self.assertIn("pipeline_v2/experiments/context_manager_v2/engine.py", sources)
                self.assertTrue(all(isinstance(data, bytes) for data in sources.values()))

    def test_compare_distinguishes_missing_and_byte_level_line_ending_changes(self):
        original = b"first\nsecond\n"
        code = {
            "module.py": core.sha(original),
            "missing.py": core.sha(b"not present"),
        }
        result = core.compare_sources({"module.py": original.replace(b"\n", b"\r\n")}, code)
        self.assertEqual((result["matched"], result["missing"], result["mismatched"]), (0, 1, 1))
        self.assertEqual({row["status"] for row in result["rows"]}, {"MISSING", "MISMATCH"})

    def test_validate_root_does_not_normalize_crlf_or_accept_missing_pin(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "module.py").write_bytes(b"line\r\n")
            result = core.validate_root(root, {
                "module.py": core.sha(b"line\n"),
                "required.py": core.sha(b"exists"),
            })
        self.assertEqual((result["matched"], result["missing"], result["mismatched"]), (0, 1, 1))

    def test_pin_path_cannot_escape_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                core.validate_root(root, {"../outside.py": core.sha(b"x")})


if __name__ == "__main__":
    unittest.main()

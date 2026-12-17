"""Tokenizer availability and exact protocol rendering tests (no model asset loads)."""
from pathlib import Path
import tempfile
import unittest

from pipeline_v2.experiments.context_manager_v2.reranker_protocol import INSTRUCTION, MAX_TOKENS, REVISION
from pipeline_v2.reviews.cm4_quality_r2_7b.token_limits import (
    PREFIX,
    SUFFIX,
    check,
    load_local,
)


class RecordingTokenizer:
    def __init__(self, forced_count=None):
        self.calls = []
        self.forced_count = forced_count

    def encode(self, text, add_special_tokens=False):
        self.calls.append((text, add_special_tokens))
        if self.forced_count is not None and "<Instruct>:" in text:
            return list(range(self.forced_count))
        return text.split()


class TokenLimitTests(unittest.TestCase):
    def test_missing_local_tokenizer_reports_unknown_without_download(self):
        self.assertIsNone(load_local())
        result = check("q", ["d"], None)
        self.assertEqual(result["token_status"], "UNKNOWN")
        self.assertIsNone(result["pair_tokens"])
        self.assertEqual(result["over_limit_indices"], [])

    def test_only_exact_pinned_hf_snapshot_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "snapshots" / "wrong-revision"
            wrong.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "exact pinned HF snapshot"):
                load_local(wrong)

            wrong_model = Path(tmp) / "models--another-model" / "snapshots" / REVISION
            wrong_model.mkdir(parents=True)
            (wrong_model / "tokenizer.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exact pinned HF snapshot"):
                load_local(wrong_model)

    def test_missing_asset_or_transformers_stays_unknown_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "models--Qwen--Qwen3-Reranker-0.6B" / "snapshots" / REVISION
            snapshot.mkdir(parents=True)
            self.assertIsNone(load_local(snapshot))

            (snapshot / "tokenizer.json").write_text("local-only-fixture", encoding="utf-8")
            import builtins
            original_import = builtins.__import__

            def fail_transformers(name, *args, **kwargs):
                if name == "transformers":
                    raise ModuleNotFoundError("transformers intentionally unavailable")
                return original_import(name, *args, **kwargs)

            from unittest.mock import patch
            with patch("builtins.__import__", side_effect=fail_transformers):
                self.assertIsNone(load_local(snapshot))

    def test_protocol_prefix_instruction_documents_and_suffix_are_counted_per_pair(self):
        tokenizer = RecordingTokenizer()
        documents = ["doc one", "doc deux"]
        result = check("query", documents, tokenizer)
        self.assertEqual(result["token_status"], "READY")
        self.assertEqual(len(result["pair_tokens"]), 2)
        self.assertEqual(tokenizer.calls[0], (PREFIX, False))
        self.assertEqual(tokenizer.calls[1], (SUFFIX, False))
        self.assertEqual(tokenizer.calls[2][0], f"<Instruct>: {INSTRUCTION}\n<Query>: query\n<Document>: doc one")
        self.assertEqual(tokenizer.calls[3][0], f"<Instruct>: {INSTRUCTION}\n<Query>: query\n<Document>: doc deux")
        self.assertTrue(all(not add_special for _, add_special in tokenizer.calls))

    def test_over_limit_pair_is_reported_by_index_without_dropping_other_pairs(self):
        tokenizer = RecordingTokenizer(forced_count=MAX_TOKENS + 1)
        docs = ["must retain 0", "must retain 1"]
        result = check("q", docs, tokenizer)
        self.assertEqual(result["token_status"], "INVALID")
        self.assertEqual(result["over_limit_indices"], [0, 1])
        expected = MAX_TOKENS + 1 + len(PREFIX.split()) + len(SUFFIX.split())
        self.assertEqual(result["pair_tokens"], [expected, expected])
        self.assertEqual([call[0].split("<Document>: ")[-1] for call in tokenizer.calls if "<Document>:" in call[0]], docs)
        self.assertEqual(REVISION, "e61197ed45024b0ed8a2d74b80b4d909f1255473")


if __name__ == "__main__":
    unittest.main()

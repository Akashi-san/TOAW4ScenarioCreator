import csv
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.source_archive import archive


class ArchiveTests(unittest.TestCase):
    def test_cache_and_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = b"archived reference"
            row = dict(
                path="a/doc.pdf",
                url="https://example.org/source",
                sha256=hashlib.sha256(data).hexdigest(),
            )
            with (
                patch.dict(os.environ, ATLAS_OFFLINE="0"),
                patch("requests.get") as fetch,
            ):
                fetch.return_value.content = data
                archive(root, [row])
                archive(root, [row])
                fetch.assert_called_once()
                row["sha256"] = "0" * 64
                archive(root, [row])
                self.assertEqual((root / row["path"]).read_bytes(), data)
                self.assertIn(
                    "待核对", (root / "00 来源清单.csv").read_text("utf-8-sig")
                )
            with (
                patch.dict(os.environ, ATLAS_OFFLINE="1"),
                patch("requests.get") as fetch,
            ):
                archive(root, [row, dict(path="input", local="inputs/blank.gam")])
                fetch.assert_not_called()
                with (root / "00 来源清单.csv").open(encoding="utf-8-sig") as f:
                    rows = list(csv.reader(f))
                self.assertTrue(rows[1][-1].startswith("待核对"))
                self.assertEqual(rows[2][-1], "已保存")
            with self.assertRaises(ValueError):
                archive(root, [dict(path="../file", local="inputs/free")])
            with self.assertRaises(ValueError):
                archive(root, [])


if __name__ == "__main__":
    unittest.main()

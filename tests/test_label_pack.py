"""The labeling pack (scripts/label_pack.py): split before labeling, Abraham kept out of test, no label prefilled."""

import json
import re
import tempfile
import unittest
from pathlib import Path


class LabelPackTest(unittest.TestCase):
    def build(self):
        from scripts import label_pack
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        summary = label_pack.build(Path(folder.name))
        pages = {name: (Path(folder.name) / f"{name}.html").read_text(encoding="utf-8") for name in summary["labelers"]}
        return summary, pages

    @staticmethod
    def rows(page):
        raw = re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S).group(1)
        return json.loads(raw.replace("<\\/", "</"))

    def test_splits_are_disjoint_and_assigned_evenly(self):
        summary, pages = self.build()
        splits = summary["splits"]
        self.assertEqual({k: len(v) for k, v in splits.items()}, {"examples": 5, "tuning": 10, "test": 20})
        ids = [i for v in splits.values() for i in v]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual({n: s["judgments"] for n, s in summary["labelers"].items()},
                         {"abraham": 15, "myron": 15, "claudea": 15})
        abraham = {r["run_id"] for r in self.rows(pages["abraham"])}
        self.assertFalse(abraham & set(splits["test"]), "the judge's owner must not see the test split")
        myron = {r["run_id"] for r in self.rows(pages["myron"])}
        claudea = {r["run_id"] for r in self.rows(pages["claudea"])}
        self.assertEqual(len(myron & claudea), 10)
        self.assertEqual(myron | claudea, set(splits["test"]))

    def test_pages_carry_no_label_and_no_check_verdict(self):
        _, pages = self.build()
        for page in pages.values():
            for row in self.rows(page):
                self.assertNotIn("passed", row)
                self.assertNotIn("check", row)
                self.assertRegex(row["output_sha256"], r"^[0-9a-f]{64}$")

    def test_the_same_seed_gives_the_same_pack(self):
        from scripts import label_pack
        records = label_pack.saved_records()
        first = {k: [r["run_id"] for r in v] for k, v in label_pack.choose(records, 3).items()}
        second = {k: [r["run_id"] for r in v] for k, v in label_pack.choose(label_pack.saved_records(), 3).items()}
        self.assertEqual(first, second)

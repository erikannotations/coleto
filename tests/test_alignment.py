"""Conformance with the alignment cases also run by Collatus's Rust tests."""
import json
import tempfile
import unittest
from pathlib import Path

from coleto import coleto_diff as diff
from coleto import coleto_analyze as analyze


class AlignmentTests(unittest.TestCase):
    def test_shared_cases(self):
        fixture = Path(__file__).parent / "fixtures" / "alignment.json"
        for case in json.loads(fixture.read_text(encoding="utf-8")):
            with self.subTest(case=case["name"]), tempfile.TemporaryDirectory() as tmp:
                witnesses = []
                for side in ("a", "b"):
                    path = Path(tmp) / side
                    path.write_text(case[side], encoding="utf-8")
                    witnesses.append(diff._prepare_witness(str(path), "english", None))
                (a, starts1, _), (b, starts2, _) = witnesses
                prep = diff.PreprocessResult(a, b, {}, max(len(a), 1), starts1, starts2)
                edits, moves = diff._build_diff_items(prep, 0.85)
                rows = [analyze._classify_edit(e, 5) for e in edits]
                rows += [analyze._classify_transposition(m, 5) for m in moves]
                actual = [
                    {"id": r["itemid"], "a": r["version1"], "b": r["version2"],
                     "type": r["main-type"], "category": r["category"]}
                    for r in rows
                ]
                self.assertEqual(actual, case["edits"])

    def test_chapter_starts_after_wrapped_paragraph(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "text"
            path.write_text("A wrapped\nparagraph.\n\n[CHAPTER: Two]\nAnother paragraph.\n",
                            encoding="utf-8")
            sentences, starts, markers = diff._prepare_witness(str(path), "english", None)
            self.assertEqual(sentences, ["A wrapped paragraph.", "Another paragraph."])
            self.assertEqual(starts, {0, 1})
            self.assertEqual(markers, {2: "Two"})

"""정답표와 비교. 정답/은 이 시험만 읽는다."""
import re
import unittest

from checker.criteria import load
from checker.runner import Session
from tests.helpers import CRIT, ROOT, temp_copy


def answers():
    rows = []
    for line in (ROOT / "정답" / "이상정답.md").read_text(encoding="utf-8").splitlines():
        if not re.match(r"^\| \d+ \|", line):
            continue
        c = [x.strip() for x in line.strip("|").split("|")]
        rows.append({"no": int(c[0]), "file": c[1], "sheet": c[2], "cell": c[3], "kind": c[4], "show": "표시해야" in c[7]})
    return rows


def row_of(cell):
    return int(re.sub(r"\D", "", cell))


class AnswerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ans = answers()

    def setUp(self):
        self.s = Session(load(CRIT))
        self.s.analyze([temp_copy(self)])
        self.fs = self.s.review.findings

    def test_answer_table_parsed(self):
        self.assertEqual(sum(a["show"] for a in self.ans), 22)
        self.assertEqual(sum(not a["show"] for a in self.ans), 2)

    def test_every_answer_found(self):
        for a in (a for a in self.ans if a["show"]):
            hit = [f for f in self.fs if f.source == a["file"] and f.sheet == a["sheet"] and a["cell"] in f.cells]
            self.assertTrue(hit, f"#{a['no']} {a['file']} {a['cell']} 를 찾지 못함")

    def test_traps_not_flagged(self):
        for a in (a for a in self.ans if not a["show"]):
            r = row_of(a["cell"])
            hit = [f for f in self.fs if f.source == a["file"] and f.sheet == a["sheet"] and r in f.rows]
            self.assertFalse(hit, f"함정 #{a['no']} 가 표시됨: {[f.title for f in hit]}")

    def test_no_unrelated_findings(self):
        """모든 의심 항목은 정답표 어느 항목과 같은 설비·같은 시트에 있어야 함 (엉뚱한 곳을 띄우지 않음)."""
        import openpyxl
        equip_of = {}
        for a in (a for a in self.ans if a["show"]):
            equip_of.setdefault((a["file"], a["sheet"]), set()).add(row_of(a["cell"]))
        for f in self.fs:
            self.assertIn((f.source, f.sheet), equip_of, f"{f.source} {f.title}")
            rows = equip_of[(f.source, f.sheet)]
            eq_rows = {r for r in rows}
            # 같은 설비 행이 정답에 있는지: 기록에서 행 → 설비
            recs = {r.row: r.equip for r in self.s.loaded.records if r.source == f.source and r.sheet == f.sheet}
            self.assertIn(f.equip, {recs.get(r) for r in eq_rows}, f"정답에 없는 설비: {f.equip} {f.title} {f.date_text}")

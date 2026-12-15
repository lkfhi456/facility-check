"""사람 결정 지점(H1·H2·H3), 원본 보존, 결과 파일, 빈 양식."""
import hashlib
import unittest
from pathlib import Path

from checker.criteria import load
from checker.forms import FORMS, make_template
from checker.reader import load as load_files
from checker.review import ReviewError
from checker.runner import Session
from tests.helpers import CRIT, ROOT, temp_copy, temp_dir


def digest(d: Path):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.glob("*.xlsx"))}


class Gate(unittest.TestCase):
    def setUp(self):
        self.dir = temp_copy(self)
        self.s = Session(load(CRIT))
        self.s.analyze([self.dir])

    def test_cannot_confirm_with_pending(self):
        with self.assertRaises(ReviewError):
            self.s.review.confirm("홍길동")

    def test_cannot_confirm_without_name(self):
        for f in self.s.review.findings:
            self.s.review.decide(f.id, "관찰 유지")
        with self.assertRaises(ReviewError):
            self.s.review.confirm("  ")
        self.s.review.confirm("홍길동")
        self.assertTrue(self.s.review.confirmed)

    def test_change_after_confirm_unconfirms(self):
        for f in self.s.review.findings:
            self.s.review.decide(f.id, "정상")
        self.s.review.confirm("홍길동")
        self.s.review.decide(self.s.review.findings[0].id, "이상 확정")
        self.assertFalse(self.s.review.confirmed)

    def test_draft_has_no_action_file(self):
        paths = self.s.write()
        self.assertNotIn("조치요청", paths)
        self.assertIn("초안", paths["보고서"].read_text(encoding="utf-8"))

    def test_action_only_confirmed_abnormal(self):
        fs = self.s.review.findings
        for i, f in enumerate(fs):
            self.s.review.decide(f.id, "이상 확정" if i == 0 else "오측정", "베어링 교체 요청" if i == 0 else "")
        self.s.review.confirm("홍길동")
        paths = self.s.write()
        text = paths["조치요청"].read_text(encoding="utf-8")
        self.assertIn("베어링 교체 요청", text)
        self.assertIn(fs[0].title, text)
        self.assertEqual(text.count("   내용:"), 1)
        html = paths["보고서"].read_text(encoding="utf-8")
        self.assertIn("검토필", html)
        self.assertIn("홍길동", html)

    def test_rejudge_keeps_decisions(self):
        f = self.s.review.findings[0]
        self.s.review.decide(f.id, "관찰 유지", "메모")
        self.s.rejudge()
        self.assertEqual(self.s.review.decision_of(f).memo, "메모")

    def test_originals_unchanged_and_output_dir(self):
        before = digest(self.dir)
        paths = self.s.write()
        self.assertEqual(before, digest(self.dir))
        self.assertEqual(paths["보고서"].parent, self.dir / "점검판정결과")
        # 결과 폴더는 다시 판정할 때 읽지 않음
        again = Session(load(CRIT))
        again.analyze([self.dir])
        self.assertEqual(len(again.review.findings), len(self.s.review.findings))


class Template(unittest.TestCase):
    def test_template_roundtrip(self):
        import openpyxl
        d = temp_dir(self)
        for form in FORMS:
            p = make_template(form, d / f"{form.key}.xlsx")
            wb = openpyxl.load_workbook(p)
            ws = wb.worksheets[0]
            for c, v in form.abnormal_example.items():
                ws.cell(row=2, column=[x.name for x in form.columns].index(c) + 1, value=v)
            wb.save(p)
        r = load_files([d])
        self.assertEqual(r.errors, [])
        self.assertEqual({s.form for s in r.sheets if s.form}, {f.key for f in FORMS})
        s = Session(load(CRIT))
        s.analyze([d])
        self.assertTrue({f.form_key for f in s.review.findings} >= {"몰드변압기", "유입변압기", "전동기", "절연저항", "절연유분석"})


class Rules(unittest.TestCase):
    def test_program_never_reads_answers(self):
        for p in (ROOT / "checker").rglob("*.py"):
            self.assertNotIn("정답", p.read_text(encoding="utf-8"), p.name)
        self.assertNotIn("정답", (ROOT / "main.py").read_text(encoding="utf-8"))

    def test_no_network_code(self):
        for p in (ROOT / "checker").rglob("*.py"):
            t = p.read_text(encoding="utf-8")
            for bad in ("urllib", "requests", "socket", "http.client", "smtplib"):
                self.assertNotIn(f"import {bad}", t, p.name)

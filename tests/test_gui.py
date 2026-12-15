"""화면: 예시 불러오기 → 판정 → 확정 → 결과, 직접 입력, 기준 변경 승인. (대화상자는 가짜로 바꿈)"""
import shutil
import unittest
from tkinter import messagebox
from unittest import mock

from checker.gui import app as A
from checker.gui import pages as P
from tests.helpers import CRIT, temp_copy, temp_dir


class GuiTest(unittest.TestCase):
    def setUp(self):
        self.dir = temp_copy(self)
        d = temp_dir(self)
        self.crit = d / "판정기준.json"
        shutil.copy2(CRIT, self.crit)
        shutil.copy2(CRIT.parent / "판정기준_기본값.json", d / "판정기준_기본값.json")
        for name in ("askyesno", "showinfo", "showerror", "showwarning"):
            p = mock.patch.object(messagebox, name, return_value=False)
            p.start()
            self.addCleanup(p.stop)
        self.app = A.App(criteria_path=self.crit)
        self.app.root.withdraw()
        self.addCleanup(self.app.close)
        self.app.root.update()

    def test_full_flow(self):
        app = self.app
        app.pages["files"].run([self.dir])
        rv = app.session.review
        self.assertEqual(len(rv.findings), 27)
        app.show("dash")
        app.root.update()
        page = app.pages["review"]
        app.show("review")
        app.root.update()
        self.assertEqual(str(page.confirm_btn["state"]), "disabled")
        # 사람 판정: 화면 버튼으로
        for _ in range(len(rv.findings)):
            page.pick("관찰 유지")
            page.save_decision()
            app.root.update()
        self.assertEqual(len(rv.pending()), 0)
        self.assertEqual(str(page.confirm_btn["state"]), "disabled")   # 검토자 이름 없음
        page.reviewer.set("홍길동")
        app.root.update()
        self.assertEqual(str(page.confirm_btn["state"]), "normal")
        with mock.patch.object(messagebox, "askyesno", return_value=True), \
                mock.patch.object(app, "open_path") as op:
            page.confirm()
            page.write(final=True)
            op.assert_called()
        self.assertTrue(rv.confirmed)
        out = self.dir / "점검판정결과"
        self.assertTrue((out / "점검판정보고서.html").exists())
        self.assertTrue((out / "조치요청_초안.txt").exists())

    def test_manual_live_and_add(self):
        app = self.app
        app.show("manual")
        m = app.pages["manual"]
        m.example(True)
        app.root.update()
        self.assertEqual(m.big.state, "이상")
        self.assertEqual(m.lamps["권선온도 V(℃)"].state, "이상")
        m.example(False)
        self.assertEqual(m.big.state, "정상")
        m.vars["권선온도 U(℃)"].set("뜨거움")
        m.evaluate()
        self.assertEqual(m.lamps["권선온도 U(℃)"].state, "확인 필요")
        m.example(True)
        m.add()
        m.add()   # 두 번 넣어도 따로 들어감
        n = len(app.session.review.findings)
        self.assertGreater(n, 0)
        self.assertEqual(n % 2, 0)

    def test_criteria_change_needs_approval(self):
        app = self.app
        app.pages["files"].run([self.dir])
        app.show("criteria")
        c = app.pages["criteria"]
        c.tree.selection_set("mold_temp")
        c.edit()
        c.ed_vars["주의"].set("100")
        c.apply_edit()
        before = self.crit.read_text(encoding="utf-8")
        with mock.patch.object(P, "DiffDialog") as dlg:
            dlg.return_value.ok = False
            c.save()
        self.assertEqual(before, self.crit.read_text(encoding="utf-8"))   # 승인 안 하면 그대로
        with mock.patch.object(P, "DiffDialog") as dlg:
            dlg.return_value.ok = True
            c.save()
            changes = dlg.call_args[0][1]
        self.assertTrue(any("120 → 100" in x for x in changes))
        self.assertEqual(app.session.crit.by_id("mold_temp")["주의"], 100)
        self.assertTrue(self.crit.with_suffix(".json.bak").exists())
        # 바꾼 기준으로 다시 판정됨 (TR-2 권선온도 주의가 더 많이)
        self.assertTrue(any(f.rule_id == "mold_temp" for f in app.session.review.findings))

    def test_bad_value_rejected(self):
        c = self.app.pages["criteria"]
        self.app.show("criteria")
        c.tree.selection_set("mold_temp")
        c.edit()
        c.ed_vars["주의"].set("140")   # 주의가 이상(130)보다 큼
        c.apply_edit()
        r = next(r for r in c.work["규칙"] if r["id"] == "mold_temp")
        self.assertEqual(r["주의"], 120)

    def test_broken_criteria_starts(self):
        self.crit.write_text("{ 깨짐", encoding="utf-8")
        app = A.App(criteria_path=self.crit)
        app.root.withdraw()
        self.addCleanup(app.close)
        app.root.update()
        self.assertIsNone(app.session)
        self.assertTrue(app.crit_error)
        self.assertFalse(app.analyze([self.dir]))


if __name__ == "__main__":
    unittest.main()

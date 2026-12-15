"""잘못된 입력에도 꺼지지 않고 한국어로 알려주는지."""
import io
import json
import unittest
from contextlib import redirect_stdout

from checker import cli
from checker.criteria import CriteriaError, load
from checker.reader import load as load_files
from tests.helpers import CRIT, temp_copy, temp_dir


def run_cli(*args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = cli.main(["--cli", *args])
    return code, buf.getvalue()


class Files(unittest.TestCase):
    def test_broken_and_foreign_files(self):
        d = temp_copy(self)
        (d / "깨진파일.xlsx").write_bytes(b"not a zip")
        (d / "메모.txt").write_text("x", encoding="utf-8")
        import openpyxl
        wb = openpyxl.Workbook()
        wb.active.append(["이름", "전화"])
        wb.save(d / "다른표.xlsx")
        r = load_files([d])
        names = [f for f, _ in r.errors]
        self.assertIn("깨진파일.xlsx", names)
        self.assertTrue(all(any("가" <= ch <= "힣" for ch in m) for _, m in r.errors))
        self.assertTrue(any(s.form is None and s.file == "다른표.xlsx" for s in r.sheets))
        self.assertGreater(len(r.records), 200)

    def test_cli_exit_codes(self):
        d = temp_copy(self)
        code, out = run_cli("--input", str(d), "--criteria", str(CRIT))
        self.assertEqual(code, 0, out)
        self.assertIn("초안", out)
        (d / "깨진파일.xlsx").write_bytes(b"x")
        code, out = run_cli("--input", str(d), "--criteria", str(CRIT))
        self.assertEqual(code, 1)
        code, out = run_cli("--input", str(d / "없는폴더"))
        self.assertEqual(code, 2)
        self.assertIn("찾을 수 없습니다", out)


class BadCriteria(unittest.TestCase):
    def test_not_json(self):
        p = temp_dir(self) / "판정기준.json"
        p.write_text("{ 이건 json 아님", encoding="utf-8")
        with self.assertRaises(CriteriaError) as e:
            load(p)
        self.assertRegex(str(e.exception), "[가-힣]")
        code, out = run_cli("--input", str(p.parent), "--criteria", str(p))
        self.assertEqual(code, 2)

    def test_missing_file(self):
        with self.assertRaises(CriteriaError):
            load(temp_dir(self) / "없음.json")

    def test_bad_rule_skipped_with_warning(self):
        data = json.loads(CRIT.read_text(encoding="utf-8"))
        data["규칙"][0]["주의"] = "높음"
        p = temp_dir(self) / "판정기준.json"
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        c = load(p)
        self.assertTrue(c.warnings)
        self.assertEqual(len(c.rules), len(data["규칙"]) - 1)


if __name__ == "__main__":
    unittest.main()

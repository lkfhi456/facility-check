"""빌드한 dist/FacilityCheck.exe 시험. 임시 '배포' 폴더에 복사해서 돌린다 (동료 PC에 놓은 모양).
exe가 없으면 건너뛴다 → 먼저 build.bat."""
import locale
import shutil
import subprocess
import time
import unittest

from tests.helpers import ROOT, temp_dir

DIST = ROOT / "dist"
EXE = "FacilityCheck.exe"


def _decode(b: bytes) -> str:
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode(locale.getpreferredencoding(False), errors="replace")


@unittest.skipUnless((DIST / EXE).exists(), "dist/FacilityCheck.exe 없음 (build.bat 먼저)")
class ExeTest(unittest.TestCase):
    def setUp(self):
        self.app = temp_dir(self) / "배포"
        shutil.copytree(DIST, self.app, ignore=shutil.ignore_patterns("점검판정결과"))
        self.exe = self.app / EXE

    def run_cli(self, *args):
        p = subprocess.run([str(self.exe), "--cli", *map(str, args)], capture_output=True, timeout=180)
        return p.returncode, _decode(p.stdout) + _decode(p.stderr)

    def test_example_folder(self):
        code, out = self.run_cli("--input", self.app / "예시자료")
        self.assertEqual(code, 0, out)
        self.assertIn("의심 항목 27건", out)
        res = self.app / "예시자료" / "점검판정결과"
        self.assertTrue((res / "점검판정보고서.html").exists())
        self.assertTrue((res / "판정결과.xlsx").exists())
        self.assertFalse((res / "조치요청_초안.txt").exists())   # 사람 확정 전이므로 없음

    def test_criteria_next_to_exe_is_used(self):
        (self.app / "기준" / "판정기준.json").write_text("{ 깨짐", encoding="utf-8")
        code, out = self.run_cli("--input", self.app / "예시자료")
        self.assertEqual(code, 2)
        self.assertIn("판정 기준", out)

    def test_criteria_not_inside_exe(self):
        data = self.exe.read_bytes()
        for w in ("mold_temp", "판정기준_기본값", "TR-2"):
            self.assertNotIn(w.encode("utf-8"), data, w)

    def test_gui_starts(self):
        p = subprocess.Popen([str(self.exe)])
        try:
            time.sleep(6)
            self.assertIsNone(p.poll(), "화면 모드가 바로 꺼짐")
        finally:
            p.kill()
            p.wait(10)


if __name__ == "__main__":
    unittest.main()

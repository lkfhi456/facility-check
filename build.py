"""FacilityCheck.exe 빌드: dist/FacilityCheck.exe + dist/기준/ + dist/예시자료/

판정 기준·예시 자료는 exe 안에 넣지 않는다 (기준은 exe 옆에서 실행 때마다 읽음).
사용: .venv\\Scripts\\python build.py   (또는 build.bat)
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"


def main() -> int:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
           "--name", "FacilityCheck", "--distpath", str(DIST), "--workpath", str(ROOT / "build"),
           "--specpath", str(ROOT / "build"), str(ROOT / "main.py")]
    if subprocess.call(cmd, cwd=ROOT) != 0:
        print("빌드 실패")
        return 1
    crit = DIST / "기준"
    crit.mkdir(parents=True, exist_ok=True)
    for name in ("판정기준.json", "판정기준_기본값.json"):
        shutil.copy2(ROOT / "기준" / name, crit / name)
    ex = DIST / "예시자료"
    if ex.exists():
        shutil.rmtree(ex)
    ex.mkdir()
    for f in (ROOT / "예시자료").glob("*.xlsx"):
        shutil.copy2(f, ex / f.name)
    exe = DIST / "FacilityCheck.exe"
    print(f"\n완료: {exe} ({exe.stat().st_size / 1e6:.1f} MB)")
    print("배포할 때는 FacilityCheck.exe, '기준' 폴더, '예시자료' 폴더를 같은 곳에 함께 두세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

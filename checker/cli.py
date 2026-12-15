"""명령줄 모드: 화면 없이 판정하고 '초안' 보고서를 만든다 (사람 판정은 화면에서).

예) FacilityCheck.exe --cli --input 예시자료
종료 코드: 0 성공 / 1 읽지 못한 파일 있음 / 2 진행 불가
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .criteria import CriteriaError, load as load_criteria
from .runner import Session


def _console() -> None:
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        if sys.stdout is None:
            if k32.AttachConsole(-1):
                sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)
                sys.stderr = sys.stdout
            return
        cp = k32.GetConsoleOutputCP()
        if not cp and k32.AttachConsole(-1):
            cp = k32.GetConsoleOutputCP()
            k32.FreeConsole()
        if cp:
            for s in (sys.stdout, sys.stderr):
                try:
                    s.reconfigure(encoding="utf-8" if cp == 65001 else f"cp{cp}", errors="replace")
                except (AttributeError, LookupError, ValueError):
                    pass
    except Exception:
        pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"입력 오류: {message}")
        raise SystemExit(2)


def main(argv: list[str]) -> int:
    _console()
    p = _Parser(prog="FacilityCheck.exe --cli", description="전기설비 점검 도우미 (명령줄 모드)")
    p.add_argument("--input", "-i", required=True, help="점검 엑셀 파일 또는 폴더")
    p.add_argument("--criteria", default=None, help="판정 기준 파일 (생략하면 프로그램 옆 기준/판정기준.json)")
    args = p.parse_args([a for a in argv if a != "--cli"])
    try:
        crit = load_criteria(args.criteria)
    except CriteriaError as e:
        print(f"판정 기준 오류: {e}")
        return 2
    for w in crit.warnings:
        print("경고: " + w)
    target = Path(args.input)
    if not target.exists():
        print(f"진행하지 않았습니다: 파일이나 폴더를 찾을 수 없습니다: {target}")
        return 2
    s = Session(crit)
    loaded = s.analyze([target])
    for sh in loaded.sheets:
        print(f"  {sh.file} / {sh.sheet}: " + (f"{sh.form} {sh.rows}행" if sh.form else f"건너뜀 ({sh.note})"))
    for f, m in loaded.errors:
        print(f"  읽지 못함: {f} ({m})")
    fs = s.review.findings
    by = {lv: sum(f.level == lv for f in fs) for lv in ("이상", "주의", "확인 필요")}
    print(f"의심 항목 {len(fs)}건 (이상 {by['이상']}, 주의 {by['주의']}, 확인 필요 {by['확인 필요']})")
    for f in fs:
        print(f"  [{f.level}] {f.equip} {f.date_text} {f.title}: {f.summary}")
    try:
        paths = s.write()
    except OSError as e:
        print(f"결과를 저장하지 못했습니다: {e.strerror or e}")
        return 2
    print("사람 판정 전이라 보고서는 '초안'입니다. 판정·확정은 화면에서 하세요.")
    for k, v in paths.items():
        print(f"{k}: {v}")
    return 1 if loaded.errors else 0

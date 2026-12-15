"""판정 기준 파일(기준/판정기준.json) 읽기·검사·저장."""
from __future__ import annotations

import copy
import json
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .forms import BY_KEY

CRITERIA_DIR = "기준"
CRITERIA_FILE = "판정기준.json"
DEFAULT_FILE = "판정기준_기본값.json"
KINDS = {"상한", "하한", "상간차", "불균형", "조건", "상태", "연속상승", "주위보다낮음", "튐", "결측", "감소율"}
LEVELS = ("이상", "주의", "확인 필요")


class CriteriaError(Exception):
    """기준 파일을 쓸 수 없음. 메시지는 한국어."""


@dataclass
class Criteria:
    path: Path
    data: dict
    rules: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def version(self) -> str:
        return str(self.data.get("버전", ""))

    def common(self, key: str, default):
        return self.data.get("공통", {}).get(key, default)

    def for_form(self, form_key: str) -> list[dict]:
        return [r for r in self.rules if r["양식"] == form_key]

    def by_id(self, rid: str) -> dict | None:
        return next((r for r in self.rules if r["id"] == rid), None)


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def default_path() -> Path:
    return app_dir() / CRITERIA_DIR / CRITERIA_FILE


def _num_or_none(v) -> bool:
    return v is None or (isinstance(v, (int, float)) and not isinstance(v, bool))


def validate_rule(r: dict) -> str | None:
    """잘못된 점을 한국어로. 문제 없으면 None."""
    name = r.get("항목") or r.get("id") or "(이름 없음)"
    if not isinstance(r, dict):
        return "규칙은 { } 형식이어야 합니다"
    for k in ("id", "양식", "항목", "종류", "열"):
        if k not in r:
            return f"'{name}' 규칙에 '{k}'가 없습니다"
    if r["양식"] not in BY_KEY:
        return f"'{name}' 규칙의 양식 '{r['양식']}'을 알 수 없습니다 (가능: {', '.join(BY_KEY)})"
    if r["종류"] not in KINDS:
        return f"'{name}' 규칙의 종류 '{r['종류']}'를 알 수 없습니다"
    if not isinstance(r["열"], list) or not r["열"] or not all(isinstance(c, str) for c in r["열"]):
        return f"'{name}' 규칙의 '열'은 열 이름 목록이어야 합니다"
    form = BY_KEY[r["양식"]]
    for c in r["열"] + [r.get("주위열"), r.get("상태열"), r.get("비교열")]:
        if c and form.col(c) is None:
            return f"'{name}' 규칙의 열 '{c}'이(가) '{form.key}' 양식에 없습니다"
    for k in ("주의", "이상", "기준값", "최소_상승폭"):
        if k in r and not _num_or_none(r[k]):
            return f"'{name}' 규칙의 '{k}' 값은 숫자여야 합니다 (지금: {r[k]!r})"
    kind = r["종류"]
    if kind in ("상한", "하한", "상간차", "불균형", "감소율") and r.get("주의") is None and r.get("이상") is None:
        return f"'{name}' 규칙에 '주의'나 '이상' 값이 하나는 있어야 합니다"
    if kind == "상한" and None not in (r.get("주의"), r.get("이상")) and r["주의"] > r["이상"]:
        return f"'{name}' 규칙: 상한은 주의({r['주의']}) 값이 이상({r['이상']}) 값보다 작아야 합니다"
    if kind == "하한" and None not in (r.get("주의"), r.get("이상")) and r["주의"] < r["이상"]:
        return f"'{name}' 규칙: 하한은 주의({r['주의']}) 값이 이상({r['이상']}) 값보다 커야 합니다"
    if kind == "조건" and (not r.get("상태열") or not isinstance(r.get("나쁜값"), list) or r.get("기준값") is None):
        return f"'{name}' 규칙(조건)에는 '기준값', '상태열', '나쁜값'이 필요합니다"
    if kind == "상태" and not isinstance(r.get("정상값"), list):
        return f"'{name}' 규칙(상태)에는 '정상값' 목록이 필요합니다"
    if kind == "감소율" and not r.get("비교열"):
        return f"'{name}' 규칙(감소율)에는 '비교열'이 필요합니다"
    return None


def load(path: Path | str | None = None) -> Criteria:
    path = Path(path) if path else default_path()
    if not path.is_file():
        raise CriteriaError(f"판정 기준 파일을 찾을 수 없습니다: {path}\n"
                            f"프로그램 옆에 '{CRITERIA_DIR}' 폴더와 '{CRITERIA_FILE}' 파일이 있는지 확인하세요.")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        raise CriteriaError(f"판정 기준 파일을 UTF-8로 읽을 수 없습니다: {path}")
    except json.JSONDecodeError as e:
        raise CriteriaError(f"판정 기준 파일 형식(JSON)이 잘못되었습니다: {e.lineno}번째 줄 {e.colno}번째 글자 근처.\n"
                            f"쉼표·따옴표·괄호를 확인하세요. 파일: {path}")
    except OSError as e:
        raise CriteriaError(f"판정 기준 파일을 열 수 없습니다: {path} ({e.strerror})")
    if not isinstance(data, dict) or not isinstance(data.get("규칙"), list) or not data["규칙"]:
        raise CriteriaError(f"판정 기준 파일에 '규칙' 목록이 없거나 비어 있습니다: {path}")
    rules, warnings, seen = [], [], set()
    for r in data["규칙"]:
        err = validate_rule(r) if isinstance(r, dict) else "규칙은 { } 형식이어야 합니다"
        if not err and r["id"] in seen:
            err = f"규칙 id '{r['id']}'가 두 번 나옵니다"
        if err:
            warnings.append(f"{err} → 이 규칙은 빼고 판정합니다.")
            continue
        seen.add(r["id"])
        rules.append(r)
    return Criteria(path=path, data=data, rules=rules, warnings=warnings)


def changes(old: Criteria, new_data: dict) -> list[str]:
    """저장 전 확인용: 바뀐 주의·이상 값 목록 (사람이 승인)."""
    out = []
    old_by = {r["id"]: r for r in old.data.get("규칙", []) if isinstance(r, dict) and "id" in r}
    for r in new_data.get("규칙", []):
        o = old_by.get(r.get("id"))
        if not o:
            out.append(f"[추가] {r.get('양식')} · {r.get('항목')}")
            continue
        for k in ("주의", "이상", "기준값", "최소_상승폭"):
            if o.get(k) != r.get(k):
                out.append(f"{r['양식']} · {r['항목']} · {k}: {o.get(k)} → {r.get(k)}")
    return out


def save(crit: Criteria, new_data: dict) -> Criteria:
    """백업(.bak)을 남기고 저장한 뒤 다시 읽는다."""
    for r in new_data.get("규칙", []):
        err = validate_rule(r)
        if err:
            raise CriteriaError(err)
    try:
        if crit.path.exists():
            shutil.copy2(crit.path, crit.path.with_suffix(".json.bak"))
        crit.path.write_text(json.dumps(new_data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as e:
        raise CriteriaError(f"판정 기준 파일을 저장할 수 없습니다: {crit.path} ({e.strerror or e})")
    return load(crit.path)


def default_data(crit: Criteria) -> dict | None:
    """같은 폴더의 판정기준_기본값.json (기본값으로 되돌리기용)."""
    p = crit.path.parent / DEFAULT_FILE
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None


def clone(data: dict) -> dict:
    return copy.deepcopy(data)

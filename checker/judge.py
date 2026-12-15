"""판정 엔진: 점검 기록 → 의심 항목(Finding).

프로그램은 '의심'과 근거만 낸다. 이상인지 아닌지 최종 판정은 사람이 한다(review.py).
기준값은 판정기준.json에서만 온다.
"""
from __future__ import annotations

import datetime as dt
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from .criteria import Criteria
from .forms import BY_KEY, Form

LEVEL_ORDER = {"이상": 0, "주의": 1, "확인 필요": 2, "정상": 3}
CATEGORY = {"상한": "기준 초과", "하한": "기준 미달", "상간차": "상간 편차", "불균형": "불균형",
            "조건": "설비 상태", "상태": "설비 상태", "연속상승": "추세", "감소율": "추세",
            "주위보다낮음": "오측정 의심", "튐": "오측정 의심", "결측": "빈칸", "형식": "입력 형식"}
MEASURE_ERROR_KINDS = ("주위보다낮음", "튐")


@dataclass
class Record:
    form: Form
    source: str                       # 파일 이름(또는 '직접 입력')
    path: Path | None
    sheet: str
    row: int                          # 엑셀 행 번호
    date: dt.date | None
    equip: str
    values: dict
    cells: dict = field(default_factory=dict)   # 열 이름 → 셀 주소
    label: str = ""

    @property
    def stopped(self) -> bool:
        f = self.form
        return bool(f.stop_col) and str(self.values.get(f.stop_col) or "").strip() in f.stop_values


@dataclass
class Hit:
    idx: int
    level: str
    cols: list[str]
    text: str        # 값 설명 (예: V상 128.2℃)


@dataclass
class Finding:
    id: str
    rule_id: str
    title: str                 # 항목
    kind: str                  # 규칙 종류
    category: str              # 화면 분류
    level: str                 # 이상 / 주의 / 확인 필요
    form_key: str
    source: str
    path: Path | None
    sheet: str
    equip: str
    equip_label: str
    rows: list[int]
    dates: list[dt.date | None]
    cols: list[str]
    cells: list[str]
    value_text: str
    basis: str
    chart: dict | None = None

    @property
    def days(self) -> int:
        return len(self.rows)

    @property
    def date_text(self) -> str:
        ds = [d for d in self.dates if d]
        if not ds:
            return ""
        if len(ds) == 1 or ds[0] == ds[-1]:
            return f"{ds[0]:%m/%d}"
        return f"{ds[0]:%m/%d}~{ds[-1]:%m/%d}"

    @property
    def summary(self) -> str:
        more = f" ({self.days}일 계속)" if self.days > 1 else ""
        return f"{self.value_text}{more}"


# ---------------- 값 다루기 ----------------

def num(v):
    """숫자로. 빈칸은 None, 숫자가 아니면 ValueError."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, bool):
        raise ValueError
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "")
    return float(s)


def short(col: str) -> str:
    """'권선온도 V(℃)' → 'V상', '베어링온도 부하측(℃)' → '베어링 부하측'"""
    base = re.sub(r"\(.*?\)", "", col).strip()
    m = re.match(r"^(권선온도|2차전류|전류) ([UVWRST])$", base)
    if m:
        return f"{m.group(2)}상"
    m = re.match(r"^2차전압 ([RST]-[RST])$", base)
    if m:
        return m.group(1)
    return base.replace("베어링온도", "베어링")


def unit_of(form: Form, col: str) -> str:
    c = form.col(col)
    return c.unit if c else ""


def fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def _basis(rule: dict, crit: Criteria) -> str:
    k, u = rule["종류"], rule.get("단위", "")
    w, a = rule.get("주의"), rule.get("이상")
    if k == "상한":
        return " / ".join(x for x in (f"주의 {fmt(w)}{u} 초과" if w is not None else "",
                                       f"이상 {fmt(a)}{u} 초과" if a is not None else "") if x)
    if k == "하한":
        return " / ".join(x for x in (f"주의 {fmt(w)}{u} 미만" if w is not None else "",
                                       f"이상 {fmt(a)}{u} 미만" if a is not None else "") if x)
    if k == "상간차":
        return f"상간 차 {fmt(w)}{u} 초과면 주의"
    if k == "불균형":
        return f"3상 불균형률 {fmt(w)}% 초과면 주의"
    if k == "조건":
        return f"{fmt(rule['기준값'])}{u} 이상인데 {rule['상태열']} '{'/'.join(rule['나쁜값'])}'"
    if k == "상태":
        s = f"정상: {', '.join(rule['정상값'])}"
        if rule.get("주의값"):
            s += f" / 주의: {', '.join(rule['주의값'])}"
        return s
    if k == "연속상승":
        n = crit.common("연속상승_횟수", 5)
        amb = " (주위온도를 뺀 상승분)" if rule.get("주위열") else ""
        high = ", 그 전 기간 최고값보다 높아짐" if crit.common("추세_신고점_필요", True) else ""
        return f"{n}회 연속 상승, 합계 {fmt(rule.get('최소_상승폭', 0))}{u} 이상{high}{amb}"
    if k == "감소율":
        return f"{rule['비교열'].split('(')[0]} 대비 {fmt(w)}% 넘게 감소면 주의"
    if k == "주위보다낮음":
        return "주위온도보다 낮음 → 측정·기입 오류일 수 있음"
    if k == "튐":
        return (f"앞뒤 {crit.common('튐_비교일수', 3)}일 중앙값과 {fmt(crit.common('튐_배수', 3))}배 넘게 차이 "
                "→ 측정·기입 오류일 수 있음")
    if k == "결측":
        return "필수 칸이 비어 있음"
    return ""


def _limit_level(rule: dict, v: float) -> str | None:
    w, a = rule.get("주의"), rule.get("이상")
    if rule["종류"] == "상한":
        if a is not None and v > a:
            return "이상"
        if w is not None and v > w:
            return "주의"
    else:
        if a is not None and v < a:
            return "이상"
        if w is not None and v < w:
            return "주의"
    return None


def _worst(levels) -> str:
    return min(levels, key=lambda x: LEVEL_ORDER[x])


# ---------------- 한 설비 묶음 판정 ----------------

def _judge_group(recs: list[Record], crit: Criteria) -> list[tuple[dict, list[Hit]]]:
    form = recs[0].form
    rules = crit.for_form(form.key)
    vals: list[dict] = []
    out: list[tuple[dict, list[Hit]]] = []
    fmt_hits: list[Hit] = []

    # 숫자 칸 정리 (숫자가 아니면 '입력 형식' 확인 필요)
    for i, r in enumerate(recs):
        d = {}
        for c in form.columns:
            raw = r.values.get(c.name)
            if c.kind == "num":
                try:
                    d[c.name] = num(raw)
                except (ValueError, TypeError):
                    d[c.name] = None
                    fmt_hits.append(Hit(i, "확인 필요", [c.name], f"{short(c.name)} '{raw}' (숫자가 아님)"))
            else:
                d[c.name] = None if raw is None or (isinstance(raw, str) and not raw.strip()) else str(raw).strip()
        vals.append(d)
    if fmt_hits:
        out.append(({"id": "_format", "항목": "숫자 칸에 글자", "종류": "형식", "열": [], "양식": form.key},
                    fmt_hits))

    suspect: set[tuple[int, str]] = set()
    amb_col = form.ambient_col

    def unit(c):
        return unit_of(form, c)

    # 1) 오측정 의심: 주위보다 낮음 → 튐 (같은 칸은 한 번만)
    for rule in sorted((r for r in rules if r["종류"] in MEASURE_ERROR_KINDS), key=lambda r: r["종류"] != "주위보다낮음"):
        hits = []
        for c in rule["열"]:
            for i, r in enumerate(recs):
                v = vals[i].get(c)
                if v is None or r.stopped or (i, c) in suspect:
                    continue
                if rule["종류"] == "주위보다낮음":
                    amb = vals[i].get(rule.get("주위열") or amb_col)
                    if amb is not None and v < amb:
                        hits.append(Hit(i, "확인 필요", [c], f"{short(c)} {fmt(v)}{unit(c)} (주위 {fmt(amb)}{unit(c)})"))
                        suspect.add((i, c))
                else:
                    k = int(crit.common("튐_비교일수", 3))
                    ratio = float(crit.common("튐_배수", 3))
                    nb = [vals[j].get(c) for j in range(max(0, i - k), min(len(recs), i + k + 1))
                          if j != i and not recs[j].stopped and (j, c) not in suspect and vals[j].get(c) is not None]
                    if len(nb) < 2:
                        continue
                    med = statistics.median(nb)
                    if med > 0 and (v > med * ratio or v < med / ratio):
                        hits.append(Hit(i, "확인 필요", [c], f"{short(c)} {fmt(v)}{unit(c)} (앞뒤 날 중앙값 {fmt(round(med, 1))})"))
                        suspect.add((i, c))
        if hits:
            out.append((rule, hits))

    # 2) 한 줄 판정
    for rule in rules:
        kind = rule["종류"]
        hits: list[Hit] = []
        if kind in MEASURE_ERROR_KINDS or kind == "연속상승":
            continue
        for i, r in enumerate(recs):
            v = vals[i]
            cols = [c for c in rule["열"] if (i, c) not in suspect]
            if kind == "결측":
                empty = [c for c in rule["열"] if v.get(c) is None and (i, c) not in suspect
                         and not (r.stopped and form.col(c).kind == "num")
                         and not any(h.idx == i and c in h.cols for h in fmt_hits)]
                if empty:
                    hits.append(Hit(i, "확인 필요", empty, ", ".join(short(c) for c in empty) + " 빈칸"))
                continue
            if kind == "상태":
                for c in cols:
                    s = v.get(c)
                    if s is None or s in rule["정상값"]:
                        continue
                    lv = "주의" if s in rule.get("주의값", []) else rule.get("그밖의_등급", "주의")
                    hits.append(Hit(i, lv, [c], f"{short(c)} '{s}'"))
                continue
            if r.stopped:
                continue
            nums = [(c, v.get(c)) for c in cols if v.get(c) is not None]
            if kind in ("상한", "하한"):
                bad = [(c, x, _limit_level(rule, x)) for c, x in nums]
                bad = [b for b in bad if b[2]]
                if bad:
                    hits.append(Hit(i, _worst([b[2] for b in bad]), [b[0] for b in bad],
                                    ", ".join(f"{short(c)} {fmt(x)}{unit(c)}" for c, x, _ in bad)))
            elif kind == "상간차" and len(nums) >= 2:
                xs = [x for _, x in nums]
                diff = max(xs) - min(xs)
                lv = _limit_level({"종류": "상한", "주의": rule.get("주의"), "이상": rule.get("이상")}, diff)
                if lv:
                    hits.append(Hit(i, lv, [c for c, _ in nums],
                                    " / ".join(f"{short(c)} {fmt(x)}" for c, x in nums) + f" (차 {fmt(round(diff, 1))}{rule.get('단위', '')})"))
            elif kind == "불균형" and len(nums) >= 2:
                xs = [x for _, x in nums]
                mean = sum(xs) / len(xs)
                if mean > 0:
                    rate = max(abs(x - mean) for x in xs) / mean * 100
                    lv = _limit_level({"종류": "상한", "주의": rule.get("주의"), "이상": rule.get("이상")}, rate)
                    if lv:
                        hits.append(Hit(i, lv, [c for c, _ in nums],
                                        " / ".join(f"{short(c)} {fmt(x)}" for c, x in nums) + f" (불균형률 {rate:.1f}%)"))
            elif kind == "조건" and nums:
                top = max(x for _, x in nums)
                state = v.get(rule["상태열"])
                if top >= rule["기준값"] and state in rule["나쁜값"]:
                    hits.append(Hit(i, rule.get("등급", "이상"), [c for c, _ in nums] + [rule["상태열"]],
                                    f"최고 {fmt(top)}{rule.get('단위', '')}인데 {rule['상태열']} '{state}'"))
            elif kind == "감소율":
                prev, now = v.get(rule["비교열"]), v.get(rule["열"][0])
                if prev and now is not None and prev > 0 and (rule["열"][0] not in [s[1] for s in suspect if s[0] == i]):
                    rate = (prev - now) / prev * 100
                    lv = _limit_level({"종류": "상한", "주의": rule.get("주의"), "이상": rule.get("이상")}, rate)
                    if lv:
                        hits.append(Hit(i, lv, [rule["열"][0], rule["비교열"]],
                                        f"{fmt(prev)} → {fmt(now)}{unit(rule['열'][0])} ({rate:.0f}% 감소)"))
        if hits:
            out.append((rule, hits))

    # 3) 추세: N회 연속 상승 + 합계 상승폭
    n_need = int(crit.common("연속상승_횟수", 5))
    for rule in (r for r in rules if r["종류"] == "연속상승"):
        hits = []
        for c in rule["열"]:
            pts = []
            for i, r in enumerate(recs):
                x = vals[i].get(c)
                if x is None or r.stopped or (i, c) in suspect:
                    continue
                if rule.get("주위열"):
                    amb = vals[i].get(rule["주위열"])
                    if amb is None:
                        continue
                    x = x - amb
                pts.append((i, x))
            start = 0
            for k in range(1, len(pts) + 1):
                if k < len(pts) and pts[k][1] > pts[k - 1][1]:
                    continue
                run = pts[start:k]
                prior = [x for i, x in pts if i < run[0][0]] if run else []
                new_high = (not crit.common("추세_신고점_필요", True) or len(prior) < 3
                            or (run and run[-1][1] > max(prior)))
                if len(run) - 1 >= n_need and run[-1][1] - run[0][1] >= rule.get("최소_상승폭", 0) and new_high:
                    first_v = vals[run[0][0]][c]
                    last_v = vals[run[-1][0]][c]
                    for i, _ in run:
                        hits.append(Hit(i, rule.get("등급", "주의"), [c],
                                        f"{short(c)} {fmt(first_v)} → {fmt(last_v)}{unit(c)} ({len(run) - 1}회 연속 상승)"))
                start = k
        if hits:
            out.append((rule, hits))
    return out


def _chart(rule: dict, form: Form, recs: list[Record], idxs: list[int]) -> dict | None:
    """추세 그림 자료: x(날짜), 계열(열별 값), 기준선, 강조 위치."""
    kind = rule["종류"]
    if kind == "감소율":
        r = recs[idxs[0]]
        return {"x": ["전월", "이번"], "series": {short(rule["열"][0]): [
            _safe(r.values.get(rule["비교열"])), _safe(r.values.get(rule["열"][0]))]},
            "lines": _lines(rule), "hi": [1], "unit": unit_of(form, rule["열"][0])}
    cols = [c for c in rule["열"] if form.col(c) and form.col(c).kind == "num"]
    if not cols:
        return None
    xs = [(r.date.strftime("%m/%d") if r.date else str(r.row)) for r in recs]
    series = {short(c): [None if r.stopped else _safe(r.values.get(c)) for r in recs] for c in cols}
    lines = _lines(rule)
    if kind == "조건":
        lines = [(rule["기준값"], "주의", f"{rule['상태열']} 기준 {fmt(rule['기준값'])}")]
    return {"x": xs, "series": series, "lines": lines, "hi": idxs, "unit": unit_of(form, cols[0])}


def _lines(rule):
    if rule["종류"] in ("상한", "하한"):
        return [(rule[k], k, f"{k} {fmt(rule[k])}") for k in ("주의", "이상") if rule.get(k) is not None]
    return []


def _safe(v):
    try:
        return num(v)
    except (ValueError, TypeError):
        return None


def judge(records: list[Record], crit: Criteria) -> list[Finding]:
    """모든 기록 판정 → 의심 항목 목록 (여러 날 이어지는 것은 하나로 묶음)."""
    groups: dict[tuple, list[Record]] = {}
    for r in records:
        groups.setdefault((r.form.key, r.source, r.sheet, r.equip), []).append(r)
    findings: list[Finding] = []
    for (fkey, source, sheet, equip), recs in groups.items():
        recs.sort(key=lambda r: (r.date or dt.date.min, r.row))
        form = BY_KEY[fkey]
        for rule, hits in _judge_group(recs, crit):
            by_idx: dict[int, list[Hit]] = {}
            for h in hits:
                by_idx.setdefault(h.idx, []).append(h)
            idxs = sorted(by_idx)
            runs, cur = [], [idxs[0]]
            for i in idxs[1:]:
                if i == cur[-1] + 1:
                    cur.append(i)
                else:
                    runs.append(cur)
                    cur = [i]
            runs.append(cur)
            for run in runs:
                hs = [h for i in run for h in by_idx[i]]
                cols = list(dict.fromkeys(c for h in hs for c in h.cols))
                rows = [recs[i].row for i in run]
                first = by_idx[run[0]][0]
                worst = _worst([h.level for h in hs])
                peak = next(h for h in hs if h.level == worst)
                text = first.text if peak is first else f"{first.text} → 가장 심한 날 {recs[peak.idx].date:%m/%d} {peak.text}" \
                    if recs[peak.idx].date else first.text
                findings.append(Finding(
                    id=f"{source}|{sheet}|{equip}|{rule['id']}|{rows[0]}",
                    rule_id=rule["id"], title=rule["항목"], kind=rule["종류"],
                    category=CATEGORY.get(rule["종류"], rule["종류"]), level=worst,
                    form_key=fkey, source=source, path=recs[0].path, sheet=sheet, equip=equip,
                    equip_label=recs[0].label, rows=rows, dates=[recs[i].date for i in run], cols=cols,
                    cells=[recs[i].cells.get(c, "") for i in run for c in cols if recs[i].cells.get(c)],
                    value_text=text, basis=_basis(rule, crit) if rule["id"] != "_format" else "숫자 칸에는 숫자만",
                    chart=_chart(rule, form, recs, run) if rule["id"] != "_format" else None,
                ))
    findings.sort(key=lambda f: (LEVEL_ORDER[f.level], f.form_key, f.equip, f.rows[0]))
    return findings


def judge_single(form: Form, values: dict, crit: Criteria, row: int = 1) -> list[Finding]:
    """직접 입력 한 줄 판정 (추세·튐처럼 여러 날이 필요한 규칙은 빠진다)."""
    rec = Record(form=form, source="직접 입력", path=None, sheet="", row=row,
                 date=values.get(form.date_col) if isinstance(values.get(form.date_col), dt.date) else dt.date.today(),
                 equip=str(values.get(form.equip_col) or "직접 입력"), values=values,
                 label=str(values.get(form.equip_label_col) or "") if form.equip_label_col else "")
    return judge([rec], crit)

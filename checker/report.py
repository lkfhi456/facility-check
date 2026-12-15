"""결과물: 점검판정보고서.html, 조치요청_초안.txt, 판정결과.xlsx.

확정 전에는 보고서에 '초안'이 찍히고, 조치 요청서는 만들지 않는다 (사람 판정 전이므로).
디자인: 설비 명판(짙은 차콜 판·흰 각인 글자), 배전반 회백색 바탕, 표시등 색은 상태에만.
"""
from __future__ import annotations

import datetime as dt
from collections import Counter
from html import escape
from pathlib import Path

from . import chart as C
from .criteria import Criteria
from .judge import LEVEL_ORDER, Finding
from .reader import LoadResult
from .review import Review

REPORT = "점검판정보고서.html"
ACTION = "조치요청_초안.txt"
XLSX = "판정결과.xlsx"
LAMP = {"이상": "#D23A2E", "주의": "#E3A21A", "확인 필요": "#3B78B8", "정상": "#2FA84F", "미판정": "#8A9099"}

_CSS = """
:root{--plate:#2B2F33;--engrave:#ECEAE3;--panel:#D9D7CE;--panel2:#E9E7E0;--ink:#22272B;--muted:#5F6368;--rule:#BDBAB0}
*{box-sizing:border-box}
html{background:var(--panel)}
body{margin:0;padding:28px 14px 48px;color:var(--ink);font:14px/1.6 'Malgun Gothic','맑은 고딕',sans-serif}
.num,.plate .id{font-family:Bahnschrift,'Malgun Gothic',sans-serif;font-variant-numeric:tabular-nums}
.wrap{max-width:1060px;margin:0 auto}
.plate{position:relative;background:var(--plate);color:var(--engrave);border-radius:6px;padding:22px 30px 20px;
  box-shadow:inset 0 0 0 2px #3a3f44,inset 0 0 0 4px #24282b,0 10px 24px -14px rgba(0,0,0,.6);
  display:flex;justify-content:space-between;align-items:center;gap:20px}
.plate::before,.plate::after,.plate .s1,.plate .s2{content:'';position:absolute;width:10px;height:10px;border-radius:50%;
  background:radial-gradient(circle at 35% 35%,#9aa0a6,#4b5056 70%);box-shadow:inset 0 0 0 1px #1d2023}
.plate::before{left:10px;top:10px}.plate::after{right:10px;top:10px}.plate .s1{left:10px;bottom:10px}.plate .s2{right:10px;bottom:10px}
.plate h1{margin:0;font-size:25px;letter-spacing:.04em;font-weight:700}
.plate p{margin:4px 0 0;color:#B9B7AF;font-size:13px}
.stamp{flex:none;width:130px;height:64px}
.sheet{background:#fff;margin-top:16px;border:1px solid var(--rule);border-radius:4px;padding:24px 28px 28px}
h2{font-size:17px;margin:30px 0 10px;display:flex;align-items:center;gap:8px}
h2:first-child{margin-top:0}
h2::before{content:'';width:8px;height:18px;background:var(--plate);border-radius:1px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{border:1px solid var(--rule);padding:7px 10px;text-align:left;vertical-align:top}
thead th{background:var(--panel2);white-space:nowrap}
.form th{width:150px;background:var(--panel2)}
.n{text-align:right}
.tally{display:grid;grid-template-columns:repeat(6,1fr);border:1px solid var(--plate);border-radius:4px;overflow:hidden;margin-top:14px}
.tally div{padding:12px 14px;border-left:1px solid var(--rule);background:#FAFAF7}
.tally div:first-child{border-left:0}
.tally b{display:block;font:600 26px/1.15 Bahnschrift,'Malgun Gothic',sans-serif}
.tally span{color:var(--muted);font-size:12px}
.lamp{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px;
  box-shadow:0 0 0 2px #fff,0 0 0 3px #9b9990}
.item{border:1px solid var(--rule);border-radius:4px;margin:14px 0;overflow:hidden;break-inside:avoid}
.item header{display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center;background:var(--panel2);padding:9px 14px;border-bottom:1px solid var(--rule)}
.item header .id{font:600 16px Bahnschrift,'Malgun Gothic',sans-serif}
.item header .t{font-weight:700}
.item header .d{color:var(--muted)}
.item header .v{margin-left:auto;font-weight:700}
.item .body{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:16px;padding:12px 14px}
.item dl{margin:0;display:grid;grid-template-columns:86px 1fr;gap:4px 10px;font-size:13px}
.item dt{color:var(--muted)} .item dd{margin:0}
.badge{display:inline-block;padding:1px 9px;border-radius:10px;font-size:12px;font-weight:700;border:1px solid}
.pending{color:#6B6F75;border-color:#A9ADB3;background:#F1F2F3}
.draft{border:2px dashed #9B9990;color:#6B6F75;border-radius:4px;padding:10px 14px;margin-bottom:16px;background:#FAFAF7}
footer{margin-top:24px;color:var(--muted);font-size:12px;border-top:1px solid var(--rule);padding-top:10px}
@media (max-width:760px){.item .body{grid-template-columns:1fr}.tally{grid-template-columns:repeat(3,1fr)}.plate{flex-direction:column;align-items:flex-start}}
@media print{html,body{background:#fff;padding:0}.plate,.lamp,.badge{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
@page{size:A4;margin:12mm}
"""


def _seal(final: bool) -> str:
    color, word = ("#B3261E", "검토필") if final else ("#8A8F96", "초 안")
    return (f"<svg class='stamp' viewBox='0 0 130 64' role='img' aria-label='{word}'>"
            f"<g transform='rotate(-6 65 32)' fill='none' stroke='{color}'>"
            "<rect x='6' y='8' width='118' height='48' stroke-width='3.5' rx='4'/>"
            "<rect x='12' y='14' width='106' height='36' stroke-width='1.2' rx='2'/>"
            f"<text x='65' y='33' text-anchor='middle' dominant-baseline='middle' font-size='25' font-weight='700' "
            f"letter-spacing='3' fill='{color}' stroke='none' font-family=\"'HY견명조','바탕',serif\">{word}</text></g></svg>")


def _period(load: LoadResult) -> str:
    ds = [r.date for r in load.records if r.date]
    if not ds:
        return ""
    a, b = min(ds), max(ds)
    return f"{a:%Y-%m-%d} ~ {b:%Y-%m-%d}"


def write_report(out: Path, load: LoadResult, review: Review, crit: Criteria, final: bool) -> Path:
    e = escape
    fs = review.findings
    counts = review.counts()
    now = dt.datetime.now()
    title = "전기설비 점검 판정 보고서"
    h = [f"<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>{title} {now:%Y-%m-%d}</title><style>{_CSS}</style></head><body><div class='wrap'>"]
    h.append(f"<div class='plate'><i class='s1'></i><i class='s2'></i><div><h1>{title}</h1>"
             f"<p>점검 기간 {e(_period(load)) or '-'} · 판정 기준 {e(crit.version)}</p></div>{_seal(final)}</div>")
    h.append("<div class='sheet'>")
    if not final:
        h.append("<div class='draft'><b>초안입니다.</b> 프로그램이 고른 의심 항목이며, 사람이 모든 항목을 판정하고 "
                 "검토자가 확정해야 보고서가 완성됩니다. 조치 요청서는 확정 뒤에 만들어집니다.</div>")

    h.append("<h2>기본 사항</h2><table class='form'>")
    files = sorted({r.source for r in load.records} | {f.source for f in fs})
    equips = sorted({(r.form.key, r.equip) for r in load.records})
    for k, v in [("판정 대상", ", ".join(files) or "-"),
                 ("점검 기간", _period(load) or "-"),
                 ("설비·회로 수", f"{len(equips)}개 ({len(load.records)}행)"),
                 ("판정 기준", f"{crit.version} ({crit.path.name})"),
                 ("검토자", review.reviewer if final else "확정 전"),
                 ("확정 시각", f"{review.confirmed_at:%Y-%m-%d %H:%M}" if final and review.confirmed_at else "확정 전"),
                 ("작성 시각", f"{now:%Y-%m-%d %H:%M}")]:
        h.append(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>")
    h.append("</table>")
    h.append("<div class='tally'>" + "".join(
        f"<div><b>{n}</b><span>{e(lbl)}</span></div>" for n, lbl in [
            (len(fs), "의심 항목"), (counts["이상 확정"], "이상 확정"), (counts["관찰 유지"], "관찰 유지"),
            (counts["오측정"], "오측정"), (counts["정상"], "정상"), (counts["미판정"], "미판정")]) + "</div>")

    # 설비별 요약
    h.append("<h2>설비별 상태</h2><table><thead><tr><th>설비</th><th>양식</th><th class='n'>기록</th>"
             "<th class='n'>의심 항목</th><th>상태 (사람 판정 반영)</th></tr></thead><tbody>")
    rec_count = Counter((r.form.key, r.equip) for r in load.records)
    by_eq: dict[tuple, list[Finding]] = {}
    for f in fs:
        by_eq.setdefault((f.form_key, f.equip), []).append(f)
    for key in sorted(set(rec_count) | set(by_eq), key=lambda k: (k[0], k[1])):
        items = by_eq.get(key, [])
        if items:
            if any(review.decision_of(f) is None for f in items):
                state = "미판정"
            else:
                state = min((review.effective_level(f) for f in items), key=lambda x: LEVEL_ORDER[x])
        else:
            state = "정상"
        h.append(f"<tr><td class='num'>{e(key[1])}</td><td>{e(key[0])}</td><td class='n num'>{rec_count.get(key, 0)}</td>"
                 f"<td class='n num'>{len(items)}</td><td><span class='lamp' style='background:{LAMP[state]}'></span>{e(state)}</td></tr>")
    h.append("</tbody></table>")

    # 의심 항목
    h.append("<h2>의심 항목과 사람 판정</h2>")
    if not fs:
        h.append("<p>의심 항목이 없습니다.</p>")
    for i, f in enumerate(fs, start=1):
        d = review.decision_of(f)
        verdict = (f"<span class='badge' style='color:{LAMP[review.effective_level(f)]};border-color:currentColor'>{e(d.decision)}</span>"
                   if d else "<span class='badge pending'>미판정</span>")
        where = f"{f.source} · {f.sheet} · {', '.join(f.cells[:4])}{' 외' if len(f.cells) > 4 else ''}" if f.sheet else f.source
        h.append(f"<section class='item'><header><span class='lamp' style='background:{LAMP[f.level]}'></span>"
                 f"<span class='num'>{i}</span><span class='id'>{e(f.equip)}</span><span class='t'>{e(f.title)}</span>"
                 f"<span class='d num'>{e(f.date_text)}</span><span class='v'>{verdict}</span></header><div class='body'><dl>"
                 f"<dt>값</dt><dd>{e(f.summary)}</dd>"
                 f"<dt>기준</dt><dd>{e(f.basis)}</dd>"
                 f"<dt>분류</dt><dd>{e(f.category)} · 프로그램 등급 <b>{e(f.level)}</b></dd>"
                 f"<dt>위치</dt><dd>{e(where)}</dd>"
                 f"<dt>사람 메모</dt><dd>{e(d.memo) if d and d.memo else '-'}</dd></dl>"
                 f"<div>{C.to_svg(f.chart, 520, 210, f'{f.equip} {f.title} 추세') if f.chart else ''}</div></div></section>")

    if load.errors or any(s.form is None for s in load.sheets):
        h.append("<h2>읽지 못한 파일·시트</h2><table><thead><tr><th>파일</th><th>시트</th><th>이유</th></tr></thead><tbody>")
        h += [f"<tr><td>{e(f)}</td><td></td><td>{e(m)}</td></tr>" for f, m in load.errors]
        h += [f"<tr><td>{e(s.file)}</td><td>{e(s.sheet)}</td><td>{e(s.note)}</td></tr>" for s in load.sheets if s.form is None]
        h.append("</tbody></table>")
    h.append("<footer>판정 기준값은 예시이며 현장 기준으로 확인해야 합니다. 프로그램은 의심 항목만 고르고, "
             "이상 여부와 조치는 사람이 결정합니다. 이 보고서는 어디에도 자동으로 보내지 않습니다.</footer>")
    h.append("</div></div></body></html>")
    out.mkdir(parents=True, exist_ok=True)
    path = out / REPORT
    path.write_text("\n".join(h), encoding="utf-8")
    return path


def write_action(out: Path, review: Review) -> Path | None:
    """이상 확정 항목만으로 조치 요청서 초안. 확정 전에는 만들지 않는다."""
    if not review.confirmed:
        return None
    items = [f for f in review.findings if (d := review.decision_of(f)) and d.decision == "이상 확정"]
    lines = ["조치 요청서 (초안)", "=" * 40,
             f"작성: {review.reviewer}  /  확정 {review.confirmed_at:%Y-%m-%d %H:%M}",
             "※ 이 파일은 초안입니다. 내용을 확인한 뒤 직접 전달하세요. 프로그램은 아무에게도 보내지 않습니다.", ""]
    if not items:
        lines.append("이상 확정 항목이 없습니다.")
    for i, f in enumerate(items, start=1):
        d = review.decision_of(f)
        lines += [f"{i}. [{f.equip}{' ' + f.equip_label if f.equip_label else ''}] {f.title}  ({f.date_text})",
                  f"   내용: {f.summary}",
                  f"   기준: {f.basis}",
                  f"   요청 조치: {d.memo or '(검토 메모 없음 — 요청 조치를 적어 주세요)'}", ""]
    path = out / ACTION
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_xlsx(out: Path, load: LoadResult, review: Review) -> Path:
    """원본 행 + 판정 열. 의심 칸은 색으로 표시 (원본 파일은 건드리지 않음)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    fill = {"이상": "F6D3CF", "주의": "FBEBC6", "확인 필요": "D6E4F3"}
    by_row: dict[tuple, list[Finding]] = {}
    for f in review.findings:
        for r in f.rows:
            by_row.setdefault((f.source, f.sheet, r), []).append(f)
    wb = Workbook()
    wb.remove(wb.active)
    groups: dict[tuple, list] = {}
    for rec in load.records:
        groups.setdefault((rec.source, rec.sheet), []).append(rec)
    for (src, sheet), recs in groups.items():
        name = f"{Path(src).stem[:18]}_{sheet}"[:31]
        ws = wb.create_sheet(name)
        cols = list(recs[0].values.keys())
        ws.append(cols + ["프로그램 판정", "근거", "사람 판정", "메모"])
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="2B2F33")
        for rec in recs:
            items = by_row.get((src, sheet, rec.row), [])
            lv = min((f.level for f in items), key=lambda x: LEVEL_ORDER[x]) if items else "정상"
            decs = [review.decision_of(f) for f in items]
            ws.append([rec.values.get(c) for c in cols] + [
                lv, " / ".join(f"{f.title}: {f.basis}" for f in items),
                " / ".join(d.decision if d else "미판정" for d in decs) if items else "",
                " / ".join(d.memo for d in decs if d and d.memo)])
            r = ws.max_row
            for f in items:
                for c in f.cols:
                    if c in cols:
                        ws.cell(row=r, column=cols.index(c) + 1).fill = PatternFill("solid", fgColor=fill.get(f.level, "FFFFFF"))
            if items:
                ws.cell(row=r, column=len(cols) + 1).fill = PatternFill("solid", fgColor=fill.get(lv, "FFFFFF"))
            for i, c in enumerate(cols, start=1):
                if c in (recs[0].form.date_col,):
                    ws.cell(row=r, column=i).number_format = "yyyy-mm-dd"
        ws.freeze_panes = "A2"
        for i in range(1, len(cols) + 5):
            ws.column_dimensions[get_column_letter(i)].width = 14
        ws.column_dimensions[get_column_letter(len(cols) + 2)].width = 60
    if not wb.worksheets:
        wb.create_sheet("판정결과").append(["판정한 점검 기록이 없습니다."])
    path = out / XLSX
    out.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path

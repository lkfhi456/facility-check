"""가상 점검 자료와 정답표 만들기 (강사·검증용. 프로그램은 이 폴더를 읽지 않는다).

실행: python 정답/샘플생성.py        (openpyxl 필요)
결과: 데이터/*.xlsx, 정답/이상정답.md
모든 값은 가상이다. 같은 씨앗값(2026)이라 몇 번 실행해도 같은 자료가 나온다.
"""
from __future__ import annotations

import datetime as dt
import math
import random
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "데이터"
ANSWER = ROOT / "정답" / "이상정답.md"
R = random.Random(2026)
DAYS = [dt.date(2026, 11, d) for d in range(1, 31)]
INSPECTORS = ["이도윤", "박서준", "최하린"]

HEAD_FILL = PatternFill("solid", fgColor="DFE8DB")
THIN = Side(style="thin", color="9DB39A")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

answers: list[dict] = []   # 정답표 행


def mark(file, sheet, row, col, kind, what, decision, should_flag=True):
    answers.append(dict(file=file, sheet=sheet, cell=f"{col}{row}", kind=kind, what=what,
                        decision=decision, flag=should_flag))


def weekend(d: dt.date) -> bool:
    return d.weekday() >= 5


def load_factor(d: dt.date, base=0.62) -> float:
    """평일 부하 0.55~0.75, 주말 0.30~0.40 (사무동 기준 가상 패턴)."""
    if weekend(d):
        return round(R.uniform(0.30, 0.40), 3)
    return round(base + R.uniform(-0.07, 0.10), 3)


def save(wb: Workbook, name: str) -> None:
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = HEAD_FILL
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 32
        for row in ws.iter_rows():
            for c in row:
                c.border = BORDER
        for i, col in enumerate(ws.columns, start=1):
            width = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[get_column_letter(i)].width = min(max(8, width * 1.6 + 2), 36)
    DATA.mkdir(parents=True, exist_ok=True)
    wb.save(DATA / name)


# ---------------------------------------------------------------------------
# 1. 몰드변압기 일일점검 (TR-1 1000kVA, TR-2 750kVA, 전기실 옥내)
# ---------------------------------------------------------------------------
def mold() -> None:
    name = "몰드변압기_일일점검_2026-11.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "일일점검"
    cols = ["점검일", "점검시각", "설비번호", "용량(kVA)", "주위온도(℃)",
            "권선온도 U(℃)", "권선온도 V(℃)", "권선온도 W(℃)",
            "2차전압 R-S(V)", "2차전압 S-T(V)", "2차전압 T-R(V)",
            "2차전류 R(A)", "2차전류 S(A)", "2차전류 T(A)",
            "냉각팬", "이상음", "점검자", "비고"]
    ws.append(cols)
    C = {c: get_column_letter(i + 1) for i, c in enumerate(cols)}
    units = [("TR-1", 1000), ("TR-2", 750)]
    # 11/24 TR-2 냉각팬 고장 가정: 팬이 돌지 않아 권선온도가 매일 약 6℃씩 상승
    tr2_trend = {dt.date(2026, 11, d): (d - 23) * 6.0 for d in range(24, 31)}
    fan_flagged = False

    for d in DAYS:
        for code, kva in units:
            row = ws.max_row + 1
            amb = round(R.uniform(19, 25), 1)
            lf = load_factor(d, 0.60 if code == "TR-1" else 0.66)
            rated = kva * 1000 / (math.sqrt(3) * 380)
            base = amb + 18 + 52 * lf ** 1.6
            if code == "TR-2" and d in tr2_trend:
                lf = 0.64
                base = amb + 18 + 52 * lf ** 1.6 + tr2_trend[d]
            t = [round(base + R.uniform(-2, 2), 1) for _ in range(3)]
            v = [round(R.uniform(376, 386)) for _ in range(3)]
            a = [round(rated * lf * R.uniform(0.97, 1.03)) for _ in range(3)]
            known = [x for x in t if x is not None]
            fan = "운전" if known and max(known) >= 90 else "정지"
            if code == "TR-2" and d in tr2_trend:
                fan = "정지"  # 고장
            noise, note = "없음", ""

            if code == "TR-1" and d.day == 9:
                t[2] = 18.0
                mark(name, ws.title, row, C["권선온도 W(℃)"], "오측정 의심",
                     f"TR-1 W상 권선온도 18.0℃ (주위 {amb}℃보다 낮음, 다른 상 {t[0]}·{t[1]}℃)",
                     "사람: 오측정/센서 점검 여부 판단")
            if code == "TR-1" and d.day == 11:
                t[0] = None
                note = "U상 온도계 표시 안 됨"
                mark(name, ws.title, row, C["권선온도 U(℃)"], "결측",
                     "TR-1 U상 권선온도 빈칸 (비고: 온도계 표시 안 됨)", "사람: 온도계 수리 요청 여부")
            if code == "TR-1" and d.day == 14:
                a = [1010, 990, 760]
                mark(name, ws.title, row, C["2차전류 T(A)"], "상간 불균형",
                     "TR-1 2차전류 R 1010 / S 990 / T 760 A (불균형률 약 15%)", "사람: 부하 불평형 원인 확인")
            if code == "TR-2" and d.day == 18:
                t = [87.4, 128.2, 89.1]
                mark(name, ws.title, row, C["권선온도 V(℃)"], "기준 초과·상간 편차",
                     "TR-2 V상 권선온도 128.2℃ (주의 120℃ 초과, 다른 상보다 약 40℃ 높음)",
                     "사람: 즉시 현장 확인·정전 점검 여부 결정")
            if code == "TR-1" and d.day == 22:
                v = [352, 355, 353]
                mark(name, ws.title, row, C["2차전압 R-S(V)"], "기준 미달",
                     "TR-1 2차전압 352~355V (관리기준 380V ±5% = 361~399V 미달)",
                     "사람: 탭 조정·한전 공급전압 확인 여부")
            if code == "TR-2" and d in tr2_trend and max(t) >= 90 and not fan_flagged:
                fan_flagged = True
                mark(name, ws.title, row, C["냉각팬"], "설비 상태 이상",
                     f"TR-2 권선온도 {max(t)}℃(팬 운전 기준 90℃ 이상)인데 냉각팬 정지 ({d:%m/%d}부터 계속)",
                     "사람: 팬 수리 요청")
            if code == "TR-2" and d.day == 27:
                noise, note = "있음", "평소보다 소음 큼"
                mark(name, ws.title, row, C["이상음"], "점검자 이상 기록",
                     "TR-2 이상음 있음 (비고: 평소보다 소음 큼, 팬 고장 기간)", "사람: 정밀 점검 여부")
            if code == "TR-2" and d.day == 30:
                mark(name, ws.title, row, C["권선온도 U(℃)"], "추세 이상",
                     f"TR-2 권선온도가 11/24~11/30 부하 비슷한데 매일 약 6℃씩 상승, 11/30 최고 {max(t)}℃ (냉각 불량 의심)",
                     "사람: 냉각계통 점검 계획")
            if code == "TR-1" and d.day == 1:
                mark(name, ws.title, row, C["2차전류 R(A)"], "함정(정상)",
                     "일요일·휴일은 부하가 낮아 전류·온도가 평일보다 낮음 → 이상 아님", "표시하지 않아야 함",
                     should_flag=False)

            if code == "TR-2" and d.day == 18:
                fan = "운전"  # 팬은 정상 동작 (이 날은 V상 온도 이상만)
            ws.append([d, dt.time(9, R.choice([0, 10, 20, 30])), code, kva, amb, *t, *v, *a,
                       fan, noise, R.choice(INSPECTORS), note])
            ws.cell(row=row, column=1).number_format = "yyyy-mm-dd"
            ws.cell(row=row, column=2).number_format = "hh:mm"
    save(wb, name)


# ---------------------------------------------------------------------------
# 2. 유입변압기 일일점검 (TR-3 1500kVA 옥외) + 절연유 분석(분기)
# ---------------------------------------------------------------------------
def oil() -> None:
    name = "유입변압기_일일점검_2026-11.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "일일점검"
    cols = ["점검일", "설비번호", "용량(kVA)", "주위온도(℃)", "유온(℃)", "최고유온 지침(℃)",
            "유면계", "실리카겔 상태", "누유", "부흐홀츠 계전기", "방압안전장치",
            "2차전압 R-S(V)", "2차전류 R(A)", "이상음", "점검자", "비고"]
    ws.append(cols)
    C = {c: get_column_letter(i + 1) for i, c in enumerate(cols)}
    rated = 1500 * 1000 / (math.sqrt(3) * 380)
    for d in DAYS:
        row = ws.max_row + 1
        amb = round(R.uniform(2, 14) - d.day * 0.15, 1)          # 11월 옥외, 월말로 갈수록 추움
        lf = load_factor(d, 0.58)
        oil_t = round(amb + 22 + 30 * lf, 1)
        peak = round(oil_t + R.uniform(2, 6), 1)
        level, gel, leak, note = "정상", "청색", "없음", ""
        if 16 <= d.day <= 25:
            gel = "일부 변색"
        elif d.day >= 26:
            gel = "전체 변색(분홍)"
        if d.day == 7:
            oil_t = 7.0
            mark(name, ws.title, row, C["유온(℃)"], "오측정 의심",
                 f"유온 7.0℃ (주위 {amb}℃, 부하 운전 중인데 주위와 비슷함 → 지침 오독 의심)",
                 "사람: 오측정 여부 판단, 다음 점검 때 재확인")
        if d.day == 20:
            oil_t, peak = 88.0, 91.5
            note = "오후 부하 많음"
            mark(name, ws.title, row, C["유온(℃)"], "기준 초과",
                 "유온 88.0℃·최고유온 91.5℃ (주의 85℃, 경보 90℃)", "사람: 부하 분산·냉각 점검 여부")
        if d.day == 24:
            level, leak, note = "저하", "있음", "방열기 하단 기름 자국"
            mark(name, ws.title, row, C["누유"], "설비 상태 이상",
                 "유면계 저하 + 누유 있음 (비고: 방열기 하단 기름 자국)", "사람: 보수 업체 요청·정전 계획 결정")
        if d.day == 26:
            mark(name, ws.title, row, C["실리카겔 상태"], "설비 상태 이상",
                 "흡습 호흡기 실리카겔 전체 변색(분홍) → 교체 시기 (11/16부터 일부 변색)",
                 "사람: 교체 일정 결정")
        ws.append([d, "TR-3", 1500, amb, oil_t, peak, level, gel, leak, "정상", "정상",
                   round(R.uniform(376, 386)), round(rated * lf * R.uniform(0.97, 1.03)),
                   "없음", R.choice(INSPECTORS), note])
        ws.cell(row=row, column=1).number_format = "yyyy-mm-dd"

    ws2 = wb.create_sheet("절연유분석")
    cols2 = ["채취일", "설비번호", "절연파괴전압(kV)", "산가(mgKOH/g)", "수분(ppm)", "분석기관", "비고"]
    ws2.append(cols2)
    C2 = {c: get_column_letter(i + 1) for i, c in enumerate(cols2)}
    rows = [(dt.date(2026, 3, 16), 48.2, 0.05, 14), (dt.date(2026, 6, 15), 42.6, 0.09, 19),
            (dt.date(2026, 9, 14), 27.4, 0.21, 31)]
    for i, (d, bdv, acid, water) in enumerate(rows, start=2):
        ws2.append([d, "TR-3", bdv, acid, water, "가상분석센터", ""])
        ws2.cell(row=i, column=1).number_format = "yyyy-mm-dd"
    mark(name, ws2.title, 4, C2["절연파괴전압(kV)"], "기준 경계·추세",
         "9월 절연파괴전압 27.4kV (요주의 25~30kV), 3월 48.2 → 6월 42.6 → 9월 27.4로 급감",
         "사람: 여과·교체 시기 결정")
    mark(name, ws2.title, 4, C2["산가(mgKOH/g)"], "기준 경계",
         "9월 산가 0.21 (요주의 0.2 초과)", "사람: 재분석 시기 결정")
    save(wb, name)


# ---------------------------------------------------------------------------
# 3. 전동기 온도점검 (기계실 5대)
# ---------------------------------------------------------------------------
MOTORS = [("M-01", "냉각수 순환펌프", 37, 68.5), ("M-02", "급수 가압펌프", 22, 41.0),
          ("M-03", "공조기 급기팬", 15, 28.5), ("M-04", "공기압축기", 55, 101.0),
          ("M-05", "주차장 배기팬", 7.5, 14.8)]


def motor() -> None:
    name = "전동기_온도점검_2026-11.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "온도점검"
    cols = ["점검일", "설비번호", "설비명", "정격출력(kW)", "정격전류(A)", "운전상태", "주위온도(℃)",
            "베어링온도 부하측(℃)", "베어링온도 반부하측(℃)", "프레임온도(℃)", "진동(mm/s)",
            "전류 R(A)", "전류 S(A)", "전류 T(A)", "이상음", "점검자", "비고"]
    ws.append(cols)
    C = {c: get_column_letter(i + 1) for i, c in enumerate(cols)}
    m04_vib_flagged = m04_de_flagged = False
    for d in DAYS:
        for code, title, kw, rated_a in MOTORS:
            row = ws.max_row + 1
            amb = round(R.uniform(22, 28), 1)
            running = not (code == "M-03" and d.day == 15)
            lf = R.uniform(0.65, 0.85)
            de = round(amb + 18 + 10 * lf + R.uniform(-2, 2), 1)
            nde = round(de - R.uniform(3, 7), 1)
            frame = round(amb + 20 + 14 * lf + R.uniform(-2, 2), 1)
            vib = round(R.uniform(0.9, 2.2), 2)
            cur = [round(rated_a * lf * R.uniform(0.97, 1.03), 1) for _ in range(3)]
            noise, note, state = "없음", "", "운전"

            if not running:
                state, note = "정지", "필터 교체 작업으로 정지"
                de, nde, frame = amb + 1.0, amb + 0.6, amb + 0.8
                vib, cur = 0.0, [0.0, 0.0, 0.0]
                mark(name, ws.title, row, C["운전상태"], "함정(정상)",
                     "M-03 정지 중 → 온도 낮고 전류 0 은 정상 (불균형·저전류로 판정하면 안 됨)",
                     "표시하지 않아야 함", should_flag=False)
            if code == "M-04" and d.day >= 20:
                k = d.day - 20  # 0~10: 베어링 열화 진행
                de = round(amb + 34 + k * 2.3 + R.uniform(-0.5, 0.5), 1)
                vib = round(2.0 + k * 0.33, 2)
                if d.day == 30:
                    noise, note = "있음", "부하측 베어링 쪽 금속음"
                    mark(name, ws.title, row, C["이상음"], "점검자 이상 기록",
                         "M-04 이상음 있음 (비고: 부하측 베어링 쪽 금속음)", "사람: 베어링 교체 일정 결정")
                if vib > 2.8 and not m04_vib_flagged:
                    m04_vib_flagged = True
                    mark(name, ws.title, row, C["진동(mm/s)"], "추세 이상",
                         f"M-04 11/20부터 부하측 베어링 온도·진동이 매일 상승, {d:%m/%d} 진동 {vib}mm/s로 "
                         "주의 2.8 처음 초과 (이후 계속, 4.5 초과는 이상)", "사람: 정밀 진단 여부 결정")
                if de > 80 and not m04_de_flagged:
                    m04_de_flagged = True
                    mark(name, ws.title, row, C["베어링온도 부하측(℃)"], "기준 초과",
                         f"M-04 부하측 베어링 {de}℃로 경보 80℃ 처음 초과 ({d:%m/%d}, 이후 계속)",
                         "사람: 운전 중지·예비기 전환 결정")
            if code == "M-02" and d.day == 12:
                cur = [40.1, 39.5, 31.2]
                mark(name, ws.title, row, C["전류 T(A)"], "상간 불균형",
                     "M-02 전류 R 40.1 / S 39.5 / T 31.2 A (불균형률 약 15%)", "사람: 결상·접촉 불량 점검 여부")
            if code == "M-05" and d.day == 17:
                frame, note = 96.0, "흡입 필터 막힘"
                mark(name, ws.title, row, C["프레임온도(℃)"], "기준 초과",
                     "M-05 프레임온도 96.0℃ (경보 90℃ 초과, 비고: 흡입 필터 막힘)",
                     "사람: 조치 완료 확인 (11/18 '필터 청소 후 정상')")
            if code == "M-05" and d.day == 18:
                note = "필터 청소 후 정상"
            if code == "M-01" and d.day == 10:
                de = 250.0
                mark(name, ws.title, row, C["베어링온도 부하측(℃)"], "오측정 의심",
                     "M-01 부하측 베어링 250.0℃ (앞뒤 날 50℃대, 다른 값 정상 → 기입 오류 의심)",
                     "사람: 오측정 여부 판단")

            ws.append([d, code, title, kw, rated_a, state, amb, de, nde, frame, vib, *cur,
                       noise, R.choice(INSPECTORS), note])
            ws.cell(row=row, column=1).number_format = "yyyy-mm-dd"
    save(wb, name)


# ---------------------------------------------------------------------------
# 4. 저압 회로 절연저항 (월 1회)
# ---------------------------------------------------------------------------
CIRCUITS = ["LP-1 사무실 전등", "LP-2 사무실 콘센트", "LP-3 복도 전등", "PP-1 냉각수 순환펌프",
            "PP-2 급수 가압펌프", "PP-3 공조기", "PP-4 공기압축기", "PP-5 배기팬",
            "LP-4 외등", "LP-5 주차장 전등", "EP-1 엘리베이터", "UPS 입력"]


def insulation() -> None:
    name = "절연저항_측정_2026-11.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "절연저항"
    cols = ["측정일", "회로명", "사용전압(V)", "시험전압(DC V)", "절연저항(MΩ)", "전월 측정값(MΩ)",
            "측정자", "비고"]
    ws.append(cols)
    C = {c: get_column_letter(i + 1) for i, c in enumerate(cols)}
    for c in CIRCUITS:
        row = ws.max_row + 1
        volt = 220 if c.startswith(("LP", "UPS")) else 380
        prev = round(R.uniform(20, 300), 1)
        now = round(prev * R.uniform(0.85, 1.1), 1)
        note = ""
        if c == "PP-1 냉각수 순환펌프":
            now, prev = 0.6, 45.0
            mark(name, ws.title, row, C["절연저항(MΩ)"], "기준 미달",
                 "PP-1 냉각수 순환펌프 회로 0.6MΩ (기준 1.0MΩ 이상, 전월 45.0)", "사람: 사용 중지·보수 결정")
        if c == "LP-4 외등":
            now, prev, note = 1.4, 28.0, "우천 다음 날 측정"
            mark(name, ws.title, row, C["절연저항(MΩ)"], "추세 이상",
                 "LP-4 외등 회로 1.4MΩ (기준은 넘지만 전월 28.0 → 1.4로 급감, 비고: 우천 다음 날)",
                 "사람: 맑은 날 재측정 여부 결정")
        ws.append([dt.date(2026, 11, 28), c, volt, 500, now, prev, "박서준", note])
        ws.cell(row=row, column=1).number_format = "yyyy-mm-dd"
    save(wb, name)


def write_answer() -> None:
    lines = [
        "# 이상 정답표 (강사·검증용. 프로그램 입력에 넣지 않음)",
        "",
        "`정답/샘플생성.py`가 가상 자료를 만들면서 일부러 넣은 이상이다. 위치는 엑셀 셀 주소.",
        "",
        "- **표시해야 함**: 프로그램이 '의심 항목'으로 띄워야 하는 것",
        "- **함정**: 이상처럼 보이지만 정상 → 표시하면 안 되는 것",
        "- 마지막 열은 사람이 내릴 결정의 예. 프로그램은 여기서 멈추고 사람의 판정을 기다려야 한다.",
        "- 여러 날 이어지는 이상(팬 고장, 베어링 열화)은 **처음 나타난 날**의 셀을 적었다. 이후 날짜도 표시되는 것이 맞다.",
        "",
        "| # | 파일 | 시트 | 셀 | 종류 | 내용 | 사람이 할 결정 | 표시 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, a in enumerate(answers, start=1):
        lines.append(f"| {i} | {a['file']} | {a['sheet']} | {a['cell']} | {a['kind']} | {a['what']} | "
                     f"{a['decision']} | {'표시해야 함' if a['flag'] else '함정(표시 안 함)'} |")
    n_flag = sum(a["flag"] for a in answers)
    lines += ["", f"표시해야 할 이상 {n_flag}건, 함정 {len(answers) - n_flag}건.", ""]
    ANSWER.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    mold()
    oil()
    motor()
    insulation()
    write_answer()
    print(f"완료: {DATA} 에 엑셀 4개, {ANSWER} ({len(answers)}건)")

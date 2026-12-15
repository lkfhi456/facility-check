"""점검 양식 정의: 열 구성, 자동 인식, 빈 양식, 직접 입력 예시.

판정 기준값은 여기 두지 않는다 (기준/판정기준.json).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Column:
    name: str
    kind: str = "num"            # num / text / choice / date / time
    unit: str = ""
    choices: tuple[str, ...] = ()
    required: bool = False


@dataclass(frozen=True)
class Form:
    key: str                     # 양식 이름 (판정기준.json의 '양식'과 같음)
    title: str                   # 화면에 보일 이름
    detect: tuple[str, ...]      # 이 열들이 모두 있으면 이 양식
    date_col: str
    equip_col: str
    columns: tuple[Column, ...]
    ambient_col: str | None = None
    stop_col: str | None = None          # 이 열 값이 stop_values면 수치 판정 제외
    stop_values: tuple[str, ...] = ()
    equip_label_col: str | None = None   # 설비 이름(있으면)
    normal_example: dict = field(default_factory=dict)
    abnormal_example: dict = field(default_factory=dict)

    def col(self, name: str) -> Column | None:
        return next((c for c in self.columns if c.name == name), None)


def _t(*names):
    return tuple(names)


MOLD = Form(
    key="몰드변압기", title="몰드변압기 일일점검",
    detect=_t("권선온도 U(℃)", "냉각팬"), date_col="점검일", equip_col="설비번호",
    ambient_col="주위온도(℃)",
    columns=(
        Column("점검일", "date", required=True), Column("점검시각", "time"),
        Column("설비번호", "text", required=True), Column("용량(kVA)", "num", "kVA"),
        Column("주위온도(℃)", "num", "℃"),
        Column("권선온도 U(℃)", "num", "℃"), Column("권선온도 V(℃)", "num", "℃"), Column("권선온도 W(℃)", "num", "℃"),
        Column("2차전압 R-S(V)", "num", "V"), Column("2차전압 S-T(V)", "num", "V"), Column("2차전압 T-R(V)", "num", "V"),
        Column("2차전류 R(A)", "num", "A"), Column("2차전류 S(A)", "num", "A"), Column("2차전류 T(A)", "num", "A"),
        Column("냉각팬", "choice", choices=("정지", "운전")), Column("이상음", "choice", choices=("없음", "있음")),
        Column("점검자", "text"), Column("비고", "text"),
    ),
    normal_example={"설비번호": "TR-1", "용량(kVA)": 1000, "주위온도(℃)": 22, "권선온도 U(℃)": 68,
                    "권선온도 V(℃)": 70, "권선온도 W(℃)": 69, "2차전압 R-S(V)": 381, "2차전압 S-T(V)": 380,
                    "2차전압 T-R(V)": 382, "2차전류 R(A)": 905, "2차전류 S(A)": 920, "2차전류 T(A)": 898,
                    "냉각팬": "정지", "이상음": "없음"},
    abnormal_example={"설비번호": "TR-2", "용량(kVA)": 750, "주위온도(℃)": 24, "권선온도 U(℃)": 96,
                      "권선온도 V(℃)": 132, "권선온도 W(℃)": 98, "2차전압 R-S(V)": 352, "2차전압 S-T(V)": 356,
                      "2차전압 T-R(V)": 354, "2차전류 R(A)": 810, "2차전류 S(A)": 790, "2차전류 T(A)": 610,
                      "냉각팬": "정지", "이상음": "있음"},
)

OIL = Form(
    key="유입변압기", title="유입변압기 일일점검",
    detect=_t("유온(℃)", "유면계"), date_col="점검일", equip_col="설비번호", ambient_col="주위온도(℃)",
    columns=(
        Column("점검일", "date", required=True), Column("설비번호", "text", required=True),
        Column("용량(kVA)", "num", "kVA"), Column("주위온도(℃)", "num", "℃"),
        Column("유온(℃)", "num", "℃"), Column("최고유온 지침(℃)", "num", "℃"),
        Column("유면계", "choice", choices=("정상", "저하", "과다")),
        Column("실리카겔 상태", "choice", choices=("청색", "일부 변색", "전체 변색(분홍)")),
        Column("누유", "choice", choices=("없음", "있음")),
        Column("부흐홀츠 계전기", "choice", choices=("정상", "동작")),
        Column("방압안전장치", "choice", choices=("정상", "동작")),
        Column("2차전압 R-S(V)", "num", "V"), Column("2차전류 R(A)", "num", "A"),
        Column("이상음", "choice", choices=("없음", "있음")), Column("점검자", "text"), Column("비고", "text"),
    ),
    normal_example={"설비번호": "TR-3", "용량(kVA)": 1500, "주위온도(℃)": 8, "유온(℃)": 45, "최고유온 지침(℃)": 49,
                    "유면계": "정상", "실리카겔 상태": "청색", "누유": "없음", "부흐홀츠 계전기": "정상",
                    "방압안전장치": "정상", "2차전압 R-S(V)": 381, "2차전류 R(A)": 1350, "이상음": "없음"},
    abnormal_example={"설비번호": "TR-3", "용량(kVA)": 1500, "주위온도(℃)": 12, "유온(℃)": 91, "최고유온 지침(℃)": 94,
                      "유면계": "저하", "실리카겔 상태": "전체 변색(분홍)", "누유": "있음", "부흐홀츠 계전기": "정상",
                      "방압안전장치": "정상", "2차전압 R-S(V)": 380, "2차전류 R(A)": 2100, "이상음": "없음"},
)

OIL_ANALYSIS = Form(
    key="절연유분석", title="절연유 분석",
    detect=_t("절연파괴전압(kV)",), date_col="채취일", equip_col="설비번호",
    columns=(
        Column("채취일", "date", required=True), Column("설비번호", "text", required=True),
        Column("절연파괴전압(kV)", "num", "kV"), Column("산가(mgKOH/g)", "num", "mgKOH/g"),
        Column("수분(ppm)", "num", "ppm"), Column("분석기관", "text"), Column("비고", "text"),
    ),
    normal_example={"설비번호": "TR-3", "절연파괴전압(kV)": 45, "산가(mgKOH/g)": 0.06, "수분(ppm)": 15},
    abnormal_example={"설비번호": "TR-3", "절연파괴전압(kV)": 23, "산가(mgKOH/g)": 0.45, "수분(ppm)": 42},
)

MOTOR = Form(
    key="전동기", title="전동기 온도점검",
    detect=_t("베어링온도 부하측(℃)",), date_col="점검일", equip_col="설비번호", ambient_col="주위온도(℃)",
    stop_col="운전상태", stop_values=("정지",), equip_label_col="설비명",
    columns=(
        Column("점검일", "date", required=True), Column("설비번호", "text", required=True), Column("설비명", "text"),
        Column("정격출력(kW)", "num", "kW"), Column("정격전류(A)", "num", "A"),
        Column("운전상태", "choice", choices=("운전", "정지")), Column("주위온도(℃)", "num", "℃"),
        Column("베어링온도 부하측(℃)", "num", "℃"), Column("베어링온도 반부하측(℃)", "num", "℃"),
        Column("프레임온도(℃)", "num", "℃"), Column("진동(mm/s)", "num", "mm/s"),
        Column("전류 R(A)", "num", "A"), Column("전류 S(A)", "num", "A"), Column("전류 T(A)", "num", "A"),
        Column("이상음", "choice", choices=("없음", "있음")), Column("점검자", "text"), Column("비고", "text"),
    ),
    normal_example={"설비번호": "M-01", "설비명": "냉각수 순환펌프", "정격출력(kW)": 37, "정격전류(A)": 68.5,
                    "운전상태": "운전", "주위온도(℃)": 25, "베어링온도 부하측(℃)": 51, "베어링온도 반부하측(℃)": 46,
                    "프레임온도(℃)": 55, "진동(mm/s)": 1.6, "전류 R(A)": 52.1, "전류 S(A)": 51.4,
                    "전류 T(A)": 52.8, "이상음": "없음"},
    abnormal_example={"설비번호": "M-04", "설비명": "공기압축기", "정격출력(kW)": 55, "정격전류(A)": 101,
                      "운전상태": "운전", "주위온도(℃)": 26, "베어링온도 부하측(℃)": 84, "베어링온도 반부하측(℃)": 58,
                      "프레임온도(℃)": 92, "진동(mm/s)": 5.1, "전류 R(A)": 80.2, "전류 S(A)": 79.5,
                      "전류 T(A)": 64.0, "이상음": "있음"},
)

INSULATION = Form(
    key="절연저항", title="저압 회로 절연저항",
    detect=_t("절연저항(MΩ)",), date_col="측정일", equip_col="회로명",
    columns=(
        Column("측정일", "date", required=True), Column("회로명", "text", required=True),
        Column("사용전압(V)", "num", "V"), Column("시험전압(DC V)", "num", "V"),
        Column("절연저항(MΩ)", "num", "MΩ"), Column("전월 측정값(MΩ)", "num", "MΩ"),
        Column("측정자", "text"), Column("비고", "text"),
    ),
    normal_example={"회로명": "LP-1 사무실 전등", "사용전압(V)": 220, "시험전압(DC V)": 500,
                    "절연저항(MΩ)": 120, "전월 측정값(MΩ)": 125},
    abnormal_example={"회로명": "PP-1 냉각수 순환펌프", "사용전압(V)": 380, "시험전압(DC V)": 500,
                      "절연저항(MΩ)": 0.6, "전월 측정값(MΩ)": 45},
)

FORMS: tuple[Form, ...] = (MOLD, OIL, OIL_ANALYSIS, MOTOR, INSULATION)
BY_KEY = {f.key: f for f in FORMS}


def detect(headers) -> Form | None:
    """첫 줄 열 이름으로 양식 찾기. 열 순서·추가 열은 상관없다."""
    hs = {str(h).strip() for h in headers if h is not None}
    for f in FORMS:
        if all(d in hs for d in f.detect) and f.date_col in hs and f.equip_col in hs:
            return f
    return None


def make_template(form: Form, path: Path, rows: int = 31) -> Path:
    """빈 양식 엑셀: 첫 줄 열 이름 + 날짜만 채운 빈 행, 선택 칸은 목록 상자."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = form.key
    ws.append([c.name for c in form.columns])
    side = Side(style="thin", color="A7A59C")
    for i, c in enumerate(form.columns, start=1):
        cell = ws.cell(row=1, column=i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2B2F33")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = max(10, len(c.name) * 1.7 + 2)
        if c.choices:
            dv = DataValidation(type="list", formula1='"' + ",".join(c.choices) + '"', allow_blank=True)
            dv.error, dv.errorTitle = f"{', '.join(c.choices)} 중에서 고르세요.", "입력 확인"
            ws.add_data_validation(dv)
            dv.add(f"{get_column_letter(i)}2:{get_column_letter(i)}{rows + 1}")
    ws.row_dimensions[1].height = 34
    ws.freeze_panes = "A2"
    today = dt.date.today()
    start = today.replace(day=1)
    di = [c.name for c in form.columns].index(form.date_col) + 1
    for r in range(rows):
        d = start + dt.timedelta(days=r)
        if d.month != start.month:
            break
        cell = ws.cell(row=r + 2, column=di, value=d)
        cell.number_format = "yyyy-mm-dd"
        for i in range(1, len(form.columns) + 1):
            ws.cell(row=r + 2, column=i).border = Border(left=side, right=side, top=side, bottom=side)
    # 예시 한 줄 안내 시트
    info = wb.create_sheet("작성 안내")
    info.append(["이 파일은 '" + form.title + "' 빈 양식입니다."])
    info.append(["첫 시트의 첫 줄(열 이름)은 바꾸지 마세요. 열을 더 붙이거나 순서를 바꾸는 것은 괜찮습니다."])
    info.append(["선택 칸(냉각팬·이상음 등)은 목록에서 고르세요. 숫자 칸에는 숫자만 넣으세요."])
    info.append(["정상 값 예: " + ", ".join(f"{k} {v}" for k, v in form.normal_example.items())])
    info.column_dimensions["A"].width = 120
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path

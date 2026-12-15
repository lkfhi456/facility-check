"""엑셀 → 점검 기록. 첫 줄 열 이름으로 양식을 알아본다."""
from __future__ import annotations

import datetime as dt
import os
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .forms import detect
from .judge import Record

RESULT_DIR = "점검판정결과"


class ReadError(Exception):
    """파일 하나를 읽지 못함 (한국어 메시지)."""


@dataclass
class SheetInfo:
    file: str
    sheet: str
    form: str | None      # 인식한 양식 이름, 못 하면 None
    rows: int
    note: str = ""


@dataclass
class LoadResult:
    records: list[Record] = field(default_factory=list)
    sheets: list[SheetInfo] = field(default_factory=list)
    errors: list[tuple[str, str]] = field(default_factory=list)   # (파일, 이유)
    files: list[Path] = field(default_factory=list)


def collect(paths: list[Path]) -> list[Path]:
    """파일·폴더 → .xlsx 목록 (결과 폴더·임시 파일 제외)."""
    out = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = sorted(d for d in dirnames if d != RESULT_DIR)
                out += [Path(dirpath) / f for f in sorted(filenames)
                        if f.lower().endswith(".xlsx") and not f.startswith("~$")]
        elif p.suffix.lower() == ".xlsx" and not p.name.startswith("~$"):
            out.append(p)
    return out


def _to_date(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str):
        for f in ("%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d"):
            try:
                return dt.datetime.strptime(v.strip(), f).date()
            except ValueError:
                pass
    return None


def read_file(path: Path, result: LoadResult) -> None:
    import openpyxl
    from openpyxl.utils import get_column_letter
    from openpyxl.utils.exceptions import InvalidFileException
    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except PermissionError:
        raise ReadError("다른 프로그램(엑셀 등)에서 열려 있어 읽을 수 없습니다. 파일을 닫고 다시 시도하세요.")
    except (zipfile.BadZipFile, InvalidFileException, KeyError, OSError) as e:
        raise ReadError(f"엑셀 파일을 읽을 수 없습니다. 손상되었거나 암호가 걸린 파일일 수 있습니다. ({type(e).__name__})")
    try:
        for ws in wb.worksheets:
            rows = ws.iter_rows()
            header_cells = next(rows, None)
            if not header_cells:
                result.sheets.append(SheetInfo(path.name, ws.title, None, 0, "빈 시트"))
                continue
            headers = [str(c.value).strip() if c.value is not None else None for c in header_cells]
            form = detect(headers)
            if not form:
                result.sheets.append(SheetInfo(path.name, ws.title, None, 0, "점검 양식이 아님 (첫 줄 열 이름으로 알아보지 못함)"))
                continue
            idx = {h: i for i, h in enumerate(headers) if h}
            count = 0
            letters = {h: get_column_letter(i + 1) for h, i in idx.items()}
            for row_no, cells in enumerate(rows, start=2):
                vals = {h: (cells[i].value if i < len(cells) else None) for h, i in idx.items()}
                if all(v is None or (isinstance(v, str) and not v.strip())
                       for k, v in vals.items() if k != form.date_col):
                    continue  # 날짜만 있는 빈 줄 (빈 양식)
                coords = {h: f"{letters[h]}{row_no}" for h in idx}
                equip = vals.get(form.equip_col)
                result.records.append(Record(
                    form=form, source=path.name, path=path, sheet=ws.title, row=row_no,
                    date=_to_date(vals.get(form.date_col)), equip=str(equip).strip() if equip else "(설비번호 없음)",
                    values=vals, cells=coords,
                    label=str(vals.get(form.equip_label_col) or "") if form.equip_label_col else ""))
                count += 1
            result.sheets.append(SheetInfo(path.name, ws.title, form.key, count))
    finally:
        wb.close()


def load(paths: list[Path]) -> LoadResult:
    result = LoadResult()
    files = collect(paths)
    result.files = files
    for f in files:
        try:
            read_file(f, result)
        except ReadError as e:
            result.errors.append((f.name, str(e)))
    return result

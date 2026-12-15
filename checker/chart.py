"""추세 그림 배치. 같은 배치를 화면(tk Canvas)과 보고서(SVG)가 함께 쓴다.

- 계열 색: 검증한 3색 (갈 #a0522d / 파랑 #257de0 / 청록 #00b894). 상(U·V·W, R·S·T)은 항상 같은 색.
- 기준선: 주의 황색·이상 적색 점선 + 글자 이름표 (상태색은 기준선에만).
- 강조: 의심 날짜 구간을 옅은 띠로, 그 날의 점을 테두리 있는 큰 점으로.
- 계열이 둘 이상이면 범례 + 선 끝 이름표 (색만으로 구분하지 않음).
"""
from __future__ import annotations

import math
from html import escape

SERIES = ["#a0522d", "#257de0", "#00b894"]
PHASE_SLOT = {"U": 0, "R": 0, "V": 1, "S": 1, "W": 2, "T": 2}
LINE = {"주의": "#C98A00", "이상": "#D23A2E"}
TEXT = "#2B2F33"
TEXT2 = "#5F6368"
GRID = "#E3E1D9"
BAND = "#FBEFD6"
SURFACE = "#FFFFFF"


def _color(name: str, i: int, n: int) -> str:
    if name and name[0] in PHASE_SLOT and name.endswith("상"):
        return SERIES[PHASE_SLOT[name[0]]]
    if n == 1:
        return SERIES[1]
    return [SERIES[1], SERIES[0], SERIES[2]][i % 3]


def _nice(lo: float, hi: float) -> tuple[float, float, float]:
    """보기 좋은 눈금: 4~5칸, 1·2·2.5·5 단위."""
    if hi == lo:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.06
    lo, hi = lo - pad, hi + pad
    raw = (hi - lo) / 4
    mag = 10 ** math.floor(math.log10(raw))
    step = mag
    for m in (1, 2, 2.5, 5, 10):
        step = m * mag
        if (hi - lo) / step <= 5:
            break
    return math.floor(lo / step) * step, math.ceil(hi / step) * step, step


def layout(chart: dict, w: int = 560, h: int = 220) -> list[tuple]:
    xs, series, lines, hi = chart["x"], chart["series"], chart.get("lines", []), set(chart.get("hi", []))
    unit = chart.get("unit", "")
    n = len(xs)
    vals = [v for s in series.values() for v in s if v is not None] + [ln[0] for ln in lines]
    if not vals:
        return [("text", w / 2, h / 2, "그릴 값이 없습니다", TEXT2, 10, "middle")]
    lo, hi_v, step = _nice(min(vals), max(vals))
    multi = len(series) > 1
    L, R, T, B = 46, 44 if multi else 16, 30 if multi else 14, 26
    pw, ph = w - L - R, h - T - B

    def X(i):
        return L + (pw * i / (n - 1) if n > 1 else pw / 2)

    def Y(v):
        return T + ph - (v - lo) / (hi_v - lo) * ph

    p: list[tuple] = [("rect", 0, 0, w, h, SURFACE)]
    # 의심 구간 띠
    if hi:
        idx = sorted(hi)
        runs, cur = [], [idx[0]]
        for i in idx[1:]:
            if i == cur[-1] + 1:
                cur.append(i)
            else:
                runs.append(cur)
                cur = [i]
        runs.append(cur)
        half = pw / (n - 1) / 2 if n > 1 else 12
        for r in runs:
            x0, x1 = max(L, X(r[0]) - half), min(L + pw, X(r[-1]) + half)
            p.append(("rect", x0, T, x1 - x0, ph, BAND))
    # 격자·y 눈금
    v = lo
    while v <= hi_v + 1e-9:
        y = Y(v)
        p.append(("line", L, y, L + pw, y, GRID, 1, None))
        p.append(("text", L - 6, y, f"{v:g}", TEXT2, 9, "end"))
        v += step
    if unit:
        p.append(("text", L - 6, T - 12 if not multi else 10, unit, TEXT2, 9, "end"))
    # x 눈금 (최대 7개)
    every = max(1, round(n / 7))
    for i in range(0, n, every):
        p.append(("text", X(i), T + ph + 14, xs[i], TEXT2, 9, "middle"))
    # 기준선
    tags = []
    for value, level, label in lines:
        if lo <= value <= hi_v:
            y = Y(value)
            p.append(("line", L, y, L + pw, y, LINE.get(level, TEXT2), 1.5, (5, 4)))
            tags.append([y, label])
    # 계열
    names = list(series)
    ends = []
    for si, name in enumerate(names):
        color = _color(name, si, len(names))
        pts = [(X(i), Y(val)) for i, val in enumerate(series[name]) if val is not None]
        segs, cur = [], []
        for i, val in enumerate(series[name]):
            if val is None:
                if cur:
                    segs.append(cur)
                cur = []
            else:
                cur.append((X(i), Y(val)))
        if cur:
            segs.append(cur)
        for s in segs:
            if len(s) > 1:
                p.append(("poly", s, color, 2))
        for i, val in enumerate(series[name]):
            if val is None:
                continue
            tip = f"{xs[i]} {name} {val:g}{unit}"
            if i in hi:
                p.append(("dot", X(i), Y(val), 4.5, color, tip))
            else:
                p.append(("hit", X(i), Y(val), 6, tip))
        if pts:
            ends.append([pts[-1][1], name, color, pts[-1][0]])
    # 기준선 이름표: 왼쪽 위, 바탕을 깔아 선과 겹쳐도 읽히게. 서로 가까우면 아래쪽 것은 선 아래로
    tags.sort()
    prev = -99.0
    for y, label in tags:
        ty = y - 8
        if ty - prev < 13:
            ty = y + 8
        prev = ty
        tw = 7 * len(str(label)) + 8
        p.append(("rect", L + 3, ty - 7, tw, 14, SURFACE))
        p.append(("text", L + 7, ty, label, TEXT, 9, "start"))
    # 선 끝 이름표 (겹치지 않게 아래로 밀기)
    if multi:
        ends.sort()
        for k in range(1, len(ends)):
            if ends[k][0] - ends[k - 1][0] < 12:
                ends[k][0] = ends[k - 1][0] + 12
        for y, name, color, x in ends:
            p.append(("text", L + pw + 8, y, name, TEXT, 9, "start"))
        # 범례
        lx = L
        for si, name in enumerate(names):
            color = _color(name, si, len(names))
            p.append(("line", lx, 10, lx + 16, 10, color, 2, None))
            p.append(("text", lx + 20, 10, name, TEXT, 9, "start"))
            lx += 34 + len(name) * 9
    return p


def to_svg(chart: dict, w: int = 560, h: int = 220, title: str = "") -> str:
    out = [f"<svg viewBox='0 0 {w} {h}' width='100%' role='img' aria-label='{escape(title)}' "
           "style='max-width:{0}px;font-family:Bahnschrift,\"Malgun Gothic\",sans-serif'>".format(w)]
    for prim in layout(chart, w, h):
        k = prim[0]
        if k == "rect":
            _, x, y, rw, rh, fill = prim
            out.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{rw:.1f}' height='{rh:.1f}' fill='{fill}'/>")
        elif k == "line":
            _, x1, y1, x2, y2, c, wd, dash = prim
            d = f" stroke-dasharray='{dash[0]} {dash[1]}'" if dash else ""
            out.append(f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' stroke='{c}' stroke-width='{wd}'{d}/>")
        elif k == "poly":
            _, pts, c, wd = prim
            out.append("<polyline fill='none' stroke-linejoin='round' stroke-linecap='round' "
                       f"stroke='{c}' stroke-width='{wd}' points='" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "'/>")
        elif k == "dot":
            _, x, y, r, c, tip = prim
            out.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r}' fill='{c}' stroke='#fff' stroke-width='2'>"
                       f"<title>{escape(tip)}</title></circle>")
        elif k == "hit":
            _, x, y, r, tip = prim
            out.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r}' fill='transparent'><title>{escape(tip)}</title></circle>")
        elif k == "text":
            _, x, y, t, c, size, anchor = prim
            out.append(f"<text x='{x:.1f}' y='{y:.1f}' fill='{c}' font-size='{size + 1}' text-anchor='{anchor}' "
                       f"dominant-baseline='middle'>{escape(str(t))}</text>")
    out.append("</svg>")
    return "".join(out)


def draw_canvas(canvas, chart: dict, w: int, h: int, font_family: str = "Bahnschrift") -> None:
    canvas.delete("all")
    anchors = {"start": "w", "end": "e", "middle": "center"}
    for prim in layout(chart, w, h):
        k = prim[0]
        if k == "rect":
            _, x, y, rw, rh, fill = prim
            canvas.create_rectangle(x, y, x + rw, y + rh, fill=fill, outline="")
        elif k == "line":
            _, x1, y1, x2, y2, c, wd, dash = prim
            canvas.create_line(x1, y1, x2, y2, fill=c, width=wd, dash=dash or "")
        elif k == "poly":
            _, pts, c, wd = prim
            canvas.create_line(*[v for pt in pts for v in pt], fill=c, width=wd, smooth=False,
                               capstyle="round", joinstyle="round")
        elif k == "dot":
            _, x, y, r, c, _tip = prim
            canvas.create_oval(x - r - 2, y - r - 2, x + r + 2, y + r + 2, fill="#ffffff", outline="")
            canvas.create_oval(x - r, y - r, x + r, y + r, fill=c, outline="")
        elif k == "text":
            _, x, y, t, c, size, anchor = prim
            canvas.create_text(x, y, text=t, fill=c, anchor=anchors[anchor], font=(font_family, size))

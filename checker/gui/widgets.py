"""화면 부품: 배전반 표시등, 명판, 설비 타일, 검토필 도장.

색 규칙: 표시등 색(초록·주황·빨강·파랑)은 상태에만 쓴다. 바탕은 배전반 회백색, 글자는 명판 각인색.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

PANEL = "#C9C7BC"      # 배전반 바탕
PANEL2 = "#E4E2DA"     # 밝은 면
CARD = "#F4F3EF"       # 내용 면
PLATE = "#2B2F33"      # 명판
PLATE2 = "#3A3F44"
ENGRAVE = "#ECEAE3"    # 명판 각인 글자
MUTED = "#5F6368"
INK = "#22272B"
LINE = "#A7A59C"
ACCENT = "#1F4E79"
SEAL = "#B3261E"

LAMP = {"정상": "#2FA84F", "주의": "#E3A21A", "이상": "#D23A2E", "확인 필요": "#3B78B8", "미판정": "#8A9099", "꺼짐": "#6E7276"}
LAMP_DIM = {"정상": "#1E5E31", "주의": "#7A5A14", "이상": "#6E2420", "확인 필요": "#24476B", "미판정": "#55595E", "꺼짐": "#4A4E52"}

UI = "맑은 고딕"
NUM = "Bahnschrift"
SERIF = "바탕"


def setup_fonts(root: tk.Misc) -> None:
    global UI, NUM, SERIF
    fams = set(tkfont.families(root))
    if "맑은 고딕" not in fams and "Malgun Gothic" in fams:
        UI = "Malgun Gothic"
    if "Bahnschrift" not in fams:
        NUM = UI
    for cand in ("HY견명조", "바탕", "Batang", UI):
        if cand in fams:
            SERIF = cand
            break


def f(size: int = 10, weight: str = "normal", fam: str | None = None):
    return (fam or UI, size, weight)


def n(size: int = 12, weight: str = "normal"):
    return (NUM, size, weight)


# ---------------- 표시등 ----------------

class Lamp(tk.Canvas):
    """배전반 표시등. 상태가 바뀌면 세 번 깜빡인 뒤 켜진다 (화면 움직임은 이것과 도장뿐)."""

    def __init__(self, master, size: int = 18, state: str = "꺼짐", bg: str | None = None):
        bg = bg or master.cget("bg")
        super().__init__(master, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
        self.size, self.state, self._job = size, None, None
        self.set(state, animate=False)

    def _draw(self, lit: bool) -> None:
        s, st = self.size, self.state
        self.delete("all")
        self.create_oval(0, 0, s - 1, s - 1, fill="#8E8C84", outline="#6B6962")          # 테두리 링
        self.create_oval(2, 2, s - 3, s - 3, fill="#2A2D30", outline="")
        col = LAMP.get(st, LAMP["꺼짐"]) if lit else LAMP_DIM.get(st, LAMP_DIM["꺼짐"])
        self.create_oval(3, 3, s - 4, s - 4, fill=col, outline="")
        if lit and s >= 12:
            self.create_oval(s * .28, s * .22, s * .52, s * .42, fill="#ffffff", outline="", stipple="gray50")

    def set(self, state: str, animate: bool = True) -> None:
        if state == self.state:
            return
        self.state = state
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        if not animate:
            self._draw(True)
            return
        seq = [False, True, False, True, False, True]

        def step(i=0):
            if i >= len(seq):
                self._job = None
                return
            self._draw(seq[i])
            self._job = self.after(110, step, i + 1)
        step()

    def destroy(self):
        if self._job:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
        super().destroy()


# ---------------- 명판 ----------------

def screws(cv: tk.Canvas, w: int, h: int, r: int = 5, m: int = 9) -> None:
    for x, y in ((m, m), (w - m, m), (m, h - m), (w - m, h - m)):
        cv.create_oval(x - r, y - r, x + r, y + r, fill="#7D8389", outline="#1D2023")
        cv.create_line(x - r + 2, y + r - 2, x + r - 2, y - r + 2, fill="#4B5056", width=1.5)


class Plate(tk.Canvas):
    """짙은 명판: 나사 네 개 + 각인 제목. 너비에 맞춰 다시 그림."""

    def __init__(self, master, title: str, sub: str = "", height: int = 70, right: str = "", **kw):
        super().__init__(master, height=height, bg=master.cget("bg"), highlightthickness=0, bd=0, **kw)
        self.title, self.sub, self.right = title, sub, right
        self.bind("<Configure>", lambda e: self.redraw())

    def set(self, title=None, sub=None, right=None):
        if title is not None:
            self.title = title
        if sub is not None:
            self.sub = sub
        if right is not None:
            self.right = right
        self.redraw()

    def redraw(self):
        w, h = self.winfo_width(), int(self.cget("height"))
        if w < 10:
            return
        self.delete("all")
        self.create_rectangle(1, 1, w - 2, h - 2, fill=PLATE, outline="#1D2023", width=2)
        self.create_rectangle(4, 4, w - 5, h - 5, outline=PLATE2)
        screws(self, w, h)
        big = 17 if h >= 64 else 15
        if self.sub:
            y = h / 2 - big * .62
            self.create_text(28, y, text=self.title, anchor="w", fill=ENGRAVE, font=f(big, "bold"))
            self.create_text(29, y + big * 1.05 + 10, text=self.sub, anchor="w", fill="#B9B7AF", font=f(9))
        else:
            self.create_text(28, h / 2, text=self.title, anchor="w", fill=ENGRAVE, font=f(big, "bold"))
        if self.right:
            self.create_text(w - 28, h / 2, text=self.right, anchor="e", fill="#B9B7AF", font=f(9))


# ---------------- 설비 타일 ----------------

class Tile(tk.Frame):
    """설비 하나: 위쪽 명판(설비번호·표시등), 아래 요약. 누르면 on_click."""

    def __init__(self, master, equip: str, kind: str, label: str, state: str, lines: list[str], on_click=None):
        super().__init__(master, bg=LINE, padx=1, pady=1, cursor="hand2" if on_click else "")
        top = tk.Frame(self, bg=PLATE, padx=12, pady=8)
        top.pack(fill="x")
        tk.Label(top, text=equip, bg=PLATE, fg=ENGRAVE, font=n(15, "bold")).pack(side="left")
        self.lamp = Lamp(top, 20, state, bg=PLATE)
        self.lamp.pack(side="right")
        body = tk.Frame(self, bg=CARD, padx=12, pady=8)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=kind + (f" · {label}" if label else ""), bg=CARD, fg=MUTED, font=f(9), anchor="w").pack(fill="x")
        tk.Label(body, text=state, bg=CARD, fg=INK, font=f(11, "bold"), anchor="w").pack(fill="x", pady=(2, 0))
        for ln in lines:
            tk.Label(body, text=ln, bg=CARD, fg=MUTED, font=f(9), anchor="w", justify="left").pack(fill="x")
        if on_click:
            for w in (self, top, body, *top.winfo_children(), *body.winfo_children()):
                w.bind("<Button-1>", lambda e: on_click())


# ---------------- 도장 ----------------

def stamp(cv: tk.Canvas, x: float, y: float, text: str = "검토필", color: str = SEAL, scale: float = 1.0, animate: bool = True):
    """사각 도장. animate면 크게 찍혔다가 제자리로 (확정할 때 한 번)."""
    tag = "stamp"
    cv.delete(tag)

    def draw(k: float):
        cv.delete(tag)
        w, h = 118 * scale * k, 48 * scale * k
        cv.create_rectangle(x - w / 2, y - h / 2, x + w / 2, y + h / 2, outline=color, width=3 * scale, tags=tag)
        cv.create_rectangle(x - w / 2 + 6 * scale * k, y - h / 2 + 6 * scale * k, x + w / 2 - 6 * scale * k,
                            y + h / 2 - 6 * scale * k, outline=color, width=1, tags=tag)
        cv.create_text(x, y, text=text, fill=color, font=(SERIF, max(8, int(20 * scale * k)), "bold"), tags=tag)

    if not animate:
        draw(1.0)
        return
    ks = [1.6, 1.35, 1.15, 1.0, 0.96, 1.0]

    def step(i=0):
        if i < len(ks):
            try:
                draw(ks[i])
                cv.after(45, step, i + 1)
            except tk.TclError:
                pass
    step()


# ---------------- 버튼 ----------------

def button(master, text: str, cmd, kind: str = "normal", **kw) -> tk.Button:
    """kind: primary(짙은 명판색) / normal(밝은 면) / quiet(글자만)."""
    styles = {
        "primary": dict(bg=PLATE, fg=ENGRAVE, activebackground=PLATE2, activeforeground="#ffffff"),
        "normal": dict(bg=PANEL2, fg=INK, activebackground="#D6D4CB", activeforeground=INK),
        "quiet": dict(bg=master.cget("bg"), fg=ACCENT, activebackground=master.cget("bg"), activeforeground=ACCENT),
    }[kind]
    b = tk.Button(master, text=text, command=cmd, relief="flat", bd=0, cursor="hand2",
                  font=f(10, "bold" if kind == "primary" else "normal"), padx=14, pady=6,
                  highlightthickness=1, highlightbackground=LINE if kind == "normal" else styles["bg"],
                  disabledforeground="#9A9890", **styles, **kw)
    return b


def section(master, text: str, bg: str = CARD) -> tk.Frame:
    """굵은 짧은 막대 + 제목."""
    fr = tk.Frame(master, bg=bg)
    tk.Frame(fr, bg=PLATE, width=6, height=18).pack(side="left", padx=(0, 8))
    tk.Label(fr, text=text, bg=bg, fg=INK, font=f(12, "bold")).pack(side="left")
    return fr

"""다섯 메뉴 화면: 현황판, 파일 판정, 직접 입력, 검토, 판정 기준."""
from __future__ import annotations

import datetime as dt
import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .. import criteria as CR
from ..chart import draw_canvas
from ..forms import BY_KEY, FORMS, make_template
from ..judge import LEVEL_ORDER, judge_single
from ..review import DECISION_HELP, DECISIONS, ReviewError
from ..runner import example_dir
from . import widgets as W

BG = W.CARD


class Page:
    def __init__(self, app):
        self.app = app
        self.frame = tk.Frame(app.content, bg=BG)
        self.build()

    @property
    def s(self):
        return self.app.session

    def build(self):
        pass

    def on_show(self, **kw):
        pass

    def on_state(self):
        pass

    def head(self, title: str, sub: str = "") -> tk.Frame:
        fr = tk.Frame(self.frame, bg=BG, padx=24, pady=18)
        fr.pack(fill="x")
        W.section(fr, title, BG).pack(side="left")
        if sub:
            tk.Label(fr, text=sub, bg=BG, fg=W.MUTED, font=W.f(9)).pack(side="left", padx=14)
        return fr


class Scroll(tk.Frame):
    """세로 스크롤 영역. 내용은 .inner에."""

    def __init__(self, master, bg=BG):
        super().__init__(master, bg=bg)
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.cv.yview)
        self.inner = tk.Frame(self.cv, bg=bg)
        self.win = self.cv.create_window(0, 0, window=self.inner, anchor="nw")
        self.cv.configure(yscrollcommand=sb.set)
        self.cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(self.win, width=e.width))
        self.cv.bind("<Enter>", lambda e: self.cv.bind_all("<MouseWheel>", self._wheel))
        self.cv.bind("<Leave>", lambda e: self.cv.unbind_all("<MouseWheel>"))

    def _wheel(self, e):
        if self.inner.winfo_height() > self.cv.winfo_height():
            self.cv.yview_scroll(int(-e.delta / 120), "units")


def lamp_image(master, state: str, size: int = 14) -> tk.PhotoImage:
    """Treeview에 넣을 표시등 그림."""
    img = tk.PhotoImage(master=master, width=size, height=size)
    col = W.LAMP.get(state, W.LAMP["미판정"])
    c, r = (size - 1) / 2, size / 2 - 1
    for y in range(size):
        row = []
        for x in range(size):
            d = ((x - c) ** 2 + (y - c) ** 2) ** .5
            row.append(col if d <= r - 1 else ("#6B6962" if d <= r + .3 else "#FFFFFF"))
        img.put("{" + " ".join(row) + "}", to=(0, y))
    return img


def equip_state(rv, items) -> str:
    if not items:
        return "정상"
    return min((rv.effective_level(f) for f in items), key=lambda x: LEVEL_ORDER[x])


# ======================= 현황판 =======================

class DashPage(Page):
    def build(self):
        self.head("현황판", "판정한 설비의 상태를 표시등으로 보여 줍니다")
        self.body = tk.Frame(self.frame, bg=BG)
        self.body.pack(fill="both", expand=True)

    def on_show(self, **kw):
        self.render()

    def on_state(self):
        if self.app.current == "dash":
            self.render()

    def render(self):
        for w in self.body.winfo_children():
            w.destroy()
        s = self.s
        if not s or not (s.loaded.records or s.manual):
            self._empty()
            return
        rv = s.review
        fs = rv.findings
        # 계기 줄
        meters = tk.Frame(self.body, bg=W.PLATE, padx=1, pady=1)
        meters.pack(fill="x", padx=24)
        cells = [("의심 항목", len(fs), None),
                 ("이상", sum(f.level == "이상" for f in fs), "이상"),
                 ("주의", sum(f.level == "주의" for f in fs), "주의"),
                 ("확인 필요", sum(f.level == "확인 필요" for f in fs), "확인 필요"),
                 ("사람 판정 남음", len(rv.pending()), None)]
        for i, (lbl, v, st) in enumerate(cells):
            c = tk.Frame(meters, bg="#FAFAF7", padx=16, pady=10)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 1, 0))
            meters.columnconfigure(i, weight=1)
            top = tk.Frame(c, bg="#FAFAF7")
            top.pack(anchor="w")
            if st:
                W.Lamp(top, 12, st, bg="#FAFAF7").pack(side="left", padx=(0, 6))
            tk.Label(top, text=lbl, bg="#FAFAF7", fg=W.MUTED, font=W.f(9)).pack(side="left")
            tk.Label(c, text=str(v), bg="#FAFAF7", fg=W.INK, font=W.n(26, "bold")).pack(anchor="w")
        tk.Label(self.body, text="이상·주의·확인 필요는 프로그램이 매긴 등급입니다. 실제 이상인지는 검토에서 사람이 정합니다.",
                 bg=BG, fg=W.MUTED, font=W.f(9)).pack(anchor="w", padx=24, pady=(6, 0))
        # 멈춤 안내 띠
        band = tk.Frame(self.body, bg=W.PANEL2, padx=16, pady=10, highlightthickness=1, highlightbackground=W.LINE)
        band.pack(fill="x", padx=24, pady=(12, 8))
        pend = len(rv.pending())
        if not fs:
            st, msg, btn = "정상", "의심 항목이 없습니다. 판정 기준을 넘은 값이 없었습니다.", None
        elif pend:
            st, msg, btn = "주의", f"사람 판정을 기다리는 항목이 {pend}건 있습니다. 프로그램은 여기서 멈추고 기다립니다.", "검토하러 가기"
        elif not rv.confirmed:
            st, msg, btn = "확인 필요", "모든 항목을 판정했습니다. 검토자 이름을 넣고 확정하면 보고서가 완성됩니다.", "확정하러 가기"
        else:
            st, msg, btn = "정상", f"{rv.reviewer} 님이 {rv.confirmed_at:%m/%d %H:%M}에 확정했습니다.", "결과 폴더 열기"
        W.Lamp(band, 18, st, bg=W.PANEL2).pack(side="left", padx=(0, 10))
        tk.Label(band, text=msg, bg=W.PANEL2, fg=W.INK, font=W.f(10, "bold")).pack(side="left")
        if btn:
            cmd = (lambda: self.app.open_path(s.out_dir())) if rv.confirmed else (lambda: self.app.show("review"))
            W.button(band, btn, cmd, "primary").pack(side="right")
        # 설비 타일
        sc = Scroll(self.body)
        sc.pack(fill="both", expand=True, padx=(24, 8), pady=(4, 12))
        by_eq: dict[tuple, list] = {}
        for f in fs:
            by_eq.setdefault((f.form_key, f.equip), []).append(f)
        eqs: dict[tuple, str] = {}
        for r in s.loaded.records:
            eqs.setdefault((r.form.key, r.equip), r.label)
        for f in fs:
            eqs.setdefault((f.form_key, f.equip), f.equip_label)
        order = [fm.key for fm in FORMS]
        cols = 5
        cur_form, grid, i = None, None, 0
        for key in sorted(eqs, key=lambda k: (order.index(k[0]) if k[0] in order else 99, k[1])):
            if key[0] != cur_form:
                cur_form = key[0]
                tk.Label(sc.inner, text=BY_KEY[cur_form].title if cur_form in BY_KEY else cur_form, bg=BG, fg=W.MUTED,
                         font=W.f(10, "bold")).pack(anchor="w", pady=(10, 4))
                grid = tk.Frame(sc.inner, bg=BG)
                grid.pack(fill="x")
                for c in range(cols):
                    grid.columnconfigure(c, weight=1, uniform="t")
                i = 0
            items = by_eq.get(key, [])
            st = equip_state(rv, items)
            left = sum(rv.decision_of(f) is None for f in items)
            lines = [f"의심 {len(items)}건" + (f" · 판정 남음 {left}" if left else "")] if items else ["의심 항목 없음"]
            if items:
                top = min(items, key=lambda f: LEVEL_ORDER[f.level])
                lines.append(f"{top.title} {top.date_text}")
            t = W.Tile(grid, key[1], key[0], eqs[key], st if not left else f"{st}", lines,
                       on_click=(lambda k=key: self.app.show("review", equip=k)) if items else None)
            t.grid(row=i // cols, column=i % cols, sticky="nsew", padx=(0, 10), pady=(0, 10))
            i += 1

    def _empty(self):
        box = tk.Frame(self.body, bg=BG)
        box.place(relx=.5, rely=.42, anchor="center")
        lamps = tk.Frame(box, bg=BG)
        lamps.pack(pady=(0, 16))
        for _ in range(5):
            W.Lamp(lamps, 26, "꺼짐", bg=BG).pack(side="left", padx=6)
        tk.Label(box, text="아직 판정한 점검 자료가 없습니다", bg=BG, fg=W.INK, font=W.f(16, "bold")).pack()
        tk.Label(box, text="예시 자료로 바로 해 보거나, 점검 엑셀을 고르거나, 값을 직접 넣어 보세요.",
                 bg=BG, fg=W.MUTED, font=W.f(10)).pack(pady=(6, 18))
        row = tk.Frame(box, bg=BG)
        row.pack()
        W.button(row, "예시 자료 불러오기", self.app.pages["files"].load_example, "primary").pack(side="left", padx=4)
        W.button(row, "점검 파일 고르기", lambda: self.app.show("files")).pack(side="left", padx=4)
        W.button(row, "값 직접 넣어 보기", lambda: self.app.show("manual")).pack(side="left", padx=4)


# ======================= 파일 판정 =======================

class FilesPage(Page):
    def build(self):
        self.head("파일 판정", "점검 엑셀(.xlsx)을 고르면 양식을 알아보고 판정합니다. 원본 파일은 고치지 않습니다")
        top = tk.Frame(self.frame, bg=BG, padx=24)
        top.pack(fill="x")
        W.button(top, "파일 고르기", self.pick_files, "primary").pack(side="left")
        W.button(top, "폴더 고르기", self.pick_folder).pack(side="left", padx=8)
        W.button(top, "예시 자료 불러오기", self.load_example).pack(side="left")
        self.go = W.button(top, "검토하러 가기", lambda: self.app.show("review"), "primary")
        self.result = tk.Label(self.frame, text="", bg=BG, fg=W.INK, font=W.f(10, "bold"), anchor="w", padx=24, pady=12)
        self.result.pack(fill="x")
        tf = tk.Frame(self.frame, bg=BG, padx=24)
        tf.pack(fill="both", expand=True)
        cols = ("file", "sheet", "form", "rows", "note")
        self.tree = ttk.Treeview(tf, columns=cols, show="headings", height=8)
        for c, t, w in zip(cols, ("파일", "시트", "알아본 양식", "행", "비고"), (330, 110, 130, 60, 330)):
            self.tree.heading(c, text=t, anchor="w")
            self.tree.column(c, width=w, anchor="e" if c == "rows" else "w", stretch=c in ("file", "note"))
        self.tree.pack(fill="both", expand=True)
        self.out = tk.Label(self.frame, text="", bg=BG, fg=W.MUTED, font=W.f(9), anchor="w", padx=24, pady=6)
        self.out.pack(fill="x")
        # 빈 양식
        tpl = tk.Frame(self.frame, bg=W.PANEL2, padx=20, pady=14, highlightthickness=1, highlightbackground=W.LINE)
        tpl.pack(fill="x", padx=24, pady=(6, 20))
        W.section(tpl, "빈 양식 만들기", W.PANEL2).pack(anchor="w")
        tk.Label(tpl, text="이 프로그램이 알아보는 점검표 양식을 엑셀로 만들어 드립니다. 값을 채워 위에서 판정해 보세요.",
                 bg=W.PANEL2, fg=W.MUTED, font=W.f(9)).pack(anchor="w", pady=(4, 8))
        row = tk.Frame(tpl, bg=W.PANEL2)
        row.pack(anchor="w")
        self.tpl_form = ttk.Combobox(row, values=[f.title for f in FORMS], state="readonly", width=24, font=W.f(10))
        self.tpl_form.current(0)
        self.tpl_form.pack(side="left")
        W.button(row, "빈 양식 저장", self.make_tpl, "primary").pack(side="left", padx=8)

    def pick_files(self):
        ps = filedialog.askopenfilenames(parent=self.app.root, title="점검 엑셀 고르기",
                                         filetypes=[("엑셀 파일", "*.xlsx"), ("모든 파일", "*.*")])
        if ps:
            self.run([Path(p) for p in ps])

    def pick_folder(self):
        p = filedialog.askdirectory(parent=self.app.root, title="점검 엑셀이 든 폴더 고르기")
        if p:
            self.run([Path(p)])

    def load_example(self):
        d = example_dir()
        if not d.is_dir() or not any(d.glob("*.xlsx")):
            messagebox.showerror("예시 자료가 없습니다",
                                 f"프로그램 옆 '예시자료' 폴더를 찾을 수 없습니다.\n{d}", parent=self.app.root)
            return
        if self.run([d]):
            self.app.show("dash")

    def run(self, paths) -> bool:
        if not self.app.analyze(paths):
            return False
        self.fill()
        return True

    def fill(self):
        s = self.s
        self.tree.delete(*self.tree.get_children())
        if not s:
            return
        for sh in s.loaded.sheets:
            self.tree.insert("", "end", values=(sh.file, sh.sheet, sh.form or "알아보지 못함", sh.rows if sh.form else "",
                                                 "" if sh.form else sh.note))
        for f, m in s.loaded.errors:
            self.tree.insert("", "end", values=(f, "", "읽지 못함", "", m))
        n = len(s.review.findings)
        if s.loaded.files or s.loaded.errors:
            if not s.loaded.records:
                self.result.configure(text="판정할 점검 기록을 찾지 못했습니다. 첫 줄의 열 이름이 양식과 같은지 확인하세요 (빈 양식 참고).")
                self.go.pack_forget()
            else:
                self.result.configure(text=f"점검 기록 {len(s.loaded.records)}행을 판정했습니다 → 의심 항목 {n}건. "
                                           "사람의 판정을 기다립니다.")
                self.go.pack(side="right")
            self.out.configure(text=f"결과는 검토 화면에서 만들며, 이 폴더에 저장됩니다: {s.out_dir()}")

    def on_show(self, **kw):
        self.fill()

    def make_tpl(self):
        form = FORMS[self.tpl_form.current()]
        p = filedialog.asksaveasfilename(parent=self.app.root, title="빈 양식 저장", defaultextension=".xlsx",
                                         initialfile=f"{form.key}_점검양식.xlsx", filetypes=[("엑셀 파일", "*.xlsx")])
        if not p:
            return
        make_template(form, Path(p))
        if messagebox.askyesno("빈 양식을 만들었습니다", f"{p}\n\n지금 엑셀로 열까요?", parent=self.app.root):
            self.app.open_path(Path(p))


# ======================= 직접 입력 =======================

SKIP = {"점검시각", "점검자", "측정자", "비고", "분석기관"}


class ManualPage(Page):
    def build(self):
        self.head("직접 입력", "값을 넣는 대로 판정합니다. 여러 날이 필요한 추세·튐 판정은 파일 판정에서만 합니다")
        seg = tk.Frame(self.frame, bg=BG, padx=24)
        seg.pack(fill="x")
        self.seg_btns = []
        for i, fm in enumerate(FORMS):
            b = tk.Label(seg, text=fm.key, bg=W.PANEL2, fg=W.INK, font=W.f(10, "bold"), padx=16, pady=7, cursor="hand2",
                         highlightthickness=1, highlightbackground=W.LINE)
            b.pack(side="left", padx=(0, 4))
            b.bind("<Button-1>", lambda e, k=i: self.set_form(k))
            self.seg_btns.append(b)
        main = tk.Frame(self.frame, bg=BG, padx=24, pady=14)
        main.pack(fill="both", expand=True)
        self.fields_box = tk.Frame(main, bg=BG)
        self.fields_box.pack(side="left", fill="both", expand=True)
        # 오른쪽 판정 판
        side = tk.Frame(main, bg=W.PLATE, width=330, padx=1, pady=1)
        side.pack(side="right", fill="y", padx=(18, 0))
        side.pack_propagate(False)
        self.verdict_plate = W.Plate(side, "판정", height=54)
        self.verdict_plate.pack(fill="x")
        inner = tk.Frame(side, bg=W.CARD, padx=16, pady=14)
        inner.pack(fill="both", expand=True)
        row = tk.Frame(inner, bg=W.CARD)
        row.pack(fill="x")
        self.big = W.Lamp(row, 40, "꺼짐", bg=W.CARD)
        self.big.pack(side="left")
        self.big_txt = tk.Label(row, text="값을 넣어 보세요", bg=W.CARD, fg=W.INK, font=W.f(15, "bold"))
        self.big_txt.pack(side="left", padx=12)
        self.list = tk.Frame(inner, bg=W.CARD)
        self.list.pack(fill="both", expand=True, pady=(14, 8))
        b = tk.Frame(inner, bg=W.CARD)
        b.pack(fill="x", side="bottom")
        self.add_btn = W.button(b, "검토 목록에 넣기", self.add, "primary")
        self.add_btn.pack(fill="x")
        ex = tk.Frame(inner, bg=W.CARD)
        ex.pack(fill="x", side="bottom", pady=(0, 8))
        W.button(ex, "정상 예", lambda: self.example(False)).pack(side="left", expand=True, fill="x")
        W.button(ex, "이상 예", lambda: self.example(True)).pack(side="left", expand=True, fill="x", padx=4)
        W.button(ex, "지우기", self.clear).pack(side="left", expand=True, fill="x")
        self.vars: dict[str, tk.StringVar] = {}
        self.lamps: dict[str, W.Lamp] = {}
        self._job = None
        self.form = None
        self.set_form(0)

    def set_form(self, k: int):
        self.form = FORMS[k]
        for i, b in enumerate(self.seg_btns):
            on = i == k
            b.configure(bg=W.PLATE if on else W.PANEL2, fg=W.ENGRAVE if on else W.INK)
        for w in self.fields_box.winfo_children():
            w.destroy()
        self.vars.clear()
        self.lamps.clear()
        cols = [c for c in self.form.columns if c.kind not in ("date", "time") and c.name not in SKIP]
        half = (len(cols) + 1) // 2
        for i, c in enumerate(cols):
            col, r = (0, i) if i < half else (1, i - half)
            cell = tk.Frame(self.fields_box, bg=BG)
            cell.grid(row=r, column=col, sticky="ew", padx=(0, 22), pady=4)
            self.fields_box.columnconfigure(col, weight=1, uniform="c")
            lamp = W.Lamp(cell, 14, "꺼짐", bg=BG)
            lamp.pack(side="left", padx=(0, 8))
            tk.Label(cell, text=c.name, bg=BG, fg=W.INK, font=W.f(10), width=18, anchor="w").pack(side="left")
            v = tk.StringVar()
            if c.choices:
                e = ttk.Combobox(cell, textvariable=v, values=list(c.choices), state="readonly", width=16, font=W.f(10))
            else:
                e = tk.Entry(cell, textvariable=v, width=18, font=W.n(11), relief="solid", bd=1,
                             highlightthickness=1, highlightcolor=W.ACCENT, highlightbackground=W.LINE)
            e.pack(side="left", fill="x", expand=True, ipady=3)
            v.trace_add("write", lambda *a: self.schedule())
            self.vars[c.name] = v
            self.lamps[c.name] = lamp
        note = tk.Label(self.fields_box, bg=BG, fg=W.MUTED, font=W.f(9), justify="left", anchor="w",
                        text="칸 옆 표시등은 그 칸의 판정입니다. 숫자 칸에 글자를 넣거나 비워 두면 '확인 필요'로 알려 줍니다.\n"
                             "'검토 목록에 넣기'를 누르면 파일에서 나온 항목과 똑같이 사람이 판정하고 확정합니다.")
        note.grid(row=half + 1, column=0, columnspan=2, sticky="w", pady=(18, 0))
        self.example(False)

    def values(self) -> dict:
        out = {}
        for k, v in self.vars.items():
            t = v.get().strip()
            out[k] = t if t else None
        out[self.form.date_col] = dt.date.today()
        return out

    def schedule(self):
        if self._job:
            self.frame.after_cancel(self._job)
        self._job = self.frame.after(120, self.evaluate)

    def evaluate(self):
        self._job = None
        if not self.s:
            return
        vals = self.values()
        if not any(vals.get(k) for k in self.vars):
            fs = []
        else:
            fs = judge_single(self.form, vals, self.s.crit)
        self.findings = fs
        per: dict[str, str] = {}
        for f in fs:
            for c in f.cols:
                if c not in per or LEVEL_ORDER[f.level] < LEVEL_ORDER[per[c]]:
                    per[c] = f.level
        for k, lamp in self.lamps.items():
            lamp.set(per.get(k, "정상" if self.vars[k].get().strip() else "꺼짐"))
        for w in self.list.winfo_children():
            w.destroy()
        if not any(vals.get(k) for k in self.vars):
            self.big.set("꺼짐")
            self.big_txt.configure(text="값을 넣어 보세요")
            return
        worst = min((f.level for f in fs), key=lambda x: LEVEL_ORDER[x]) if fs else "정상"
        self.big.set(worst)
        self.big_txt.configure(text=worst if fs else "정상 범위")
        if not fs:
            tk.Label(self.list, text="판정 기준을 넘은 값이 없습니다.", bg=W.CARD, fg=W.MUTED, font=W.f(10)).pack(anchor="w")
        for f in fs[:7]:
            r = tk.Frame(self.list, bg=W.CARD)
            r.pack(fill="x", pady=3)
            W.Lamp(r, 12, f.level, bg=W.CARD).pack(side="left", anchor="n", pady=4, padx=(0, 8))
            tk.Label(r, text=f"{f.title}\n{f.value_text}", bg=W.CARD, fg=W.INK, font=W.f(9), justify="left",
                     wraplength=250, anchor="w").pack(side="left", fill="x")
        if len(fs) > 7:
            tk.Label(self.list, text=f"외 {len(fs) - 7}건", bg=W.CARD, fg=W.MUTED, font=W.f(9)).pack(anchor="w")

    def example(self, bad: bool):
        ex = self.form.abnormal_example if bad else self.form.normal_example
        for k, v in self.vars.items():
            v.set("" if ex.get(k) is None else str(ex.get(k)))
        self.evaluate()

    def clear(self):
        for v in self.vars.values():
            v.set("")
        self.evaluate()

    def add(self):
        if not self.s:
            return
        vals = self.values()
        if not any(vals.get(k) for k in self.vars):
            messagebox.showinfo("넣을 값이 없습니다", "값을 먼저 넣어 주세요.", parent=self.app.root)
            return
        self.app.manual_seq += 1
        fs = judge_single(self.form, vals, self.s.crit, row=self.app.manual_seq)
        if not fs:
            messagebox.showinfo("의심 항목이 없습니다", "판정 기준을 넘은 값이 없어 검토 목록에 넣을 것이 없습니다.",
                                parent=self.app.root)
            return
        n = self.s.add_manual(fs)
        self.app.refresh()
        if messagebox.askyesno("검토 목록에 넣었습니다", f"의심 항목 {n}건을 검토 목록에 넣었습니다.\n지금 검토하러 갈까요?",
                               parent=self.app.root):
            self.app.show("review")

    def on_show(self, **kw):
        self.evaluate()


# ======================= 검토 =======================

class ReviewPage(Page):
    def build(self):
        self.imgs = {st: lamp_image(self.frame, st) for st in ("이상", "주의", "확인 필요", "정상", "미판정")}
        self.sel: str | None = None
        self.equip_filter = None
        hd = self.head("검토", "프로그램이 고른 의심 항목을 사람이 하나씩 판정합니다")
        self.filter = ttk.Combobox(hd, state="readonly", width=20, font=W.f(10),
                                   values=["전체 보기", "판정 남은 것만", "판정한 것만"])
        self.filter.current(0)
        self.filter.pack(side="right")
        self.filter.bind("<<ComboboxSelected>>", lambda e: (setattr(self, "equip_filter", None), self.fill()))
        self.filter_note = tk.Label(hd, text="", bg=BG, fg=W.ACCENT, font=W.f(9, "bold"))
        self.filter_note.pack(side="right", padx=10)

        # 아래 확정 줄 (먼저 pack해서 항상 보이게)
        bar = tk.Frame(self.frame, bg=W.PLATE, padx=18, pady=10)
        bar.pack(side="bottom", fill="x")
        self.prog = tk.Canvas(bar, width=220, height=34, bg=W.PLATE, highlightthickness=0)
        self.prog.pack(side="left")
        tk.Label(bar, text="검토자", bg=W.PLATE, fg=W.ENGRAVE, font=W.f(10)).pack(side="left", padx=(20, 6))
        self.reviewer = tk.StringVar()
        self.reviewer.trace_add("write", lambda *a: self.update_bar())
        tk.Entry(bar, textvariable=self.reviewer, width=12, font=W.f(11), relief="flat",
                 highlightthickness=1, highlightbackground="#555", highlightcolor=W.ENGRAVE).pack(side="left", ipady=4)
        self.seal = tk.Canvas(bar, width=140, height=50, bg=W.PLATE, highlightthickness=0)
        self.seal.pack(side="right", padx=(10, 0))
        self.report_btn = W.button(bar, "보고서 만들기", self.make_report)
        self.report_btn.pack(side="right", padx=4)
        self.confirm_btn = W.button(bar, "확정", self.confirm, "primary")
        self.confirm_btn.configure(bg="#4A6E8F", activebackground="#5A82A6", highlightbackground="#4A6E8F")
        self.confirm_btn.pack(side="right", padx=4)
        self.bar_note = tk.Label(bar, text="", bg=W.PLATE, fg="#B9B7AF", font=W.f(9))
        self.bar_note.pack(side="left", padx=14)

        main = tk.Frame(self.frame, bg=BG, padx=24)
        main.pack(fill="both", expand=True, pady=(0, 12))
        left = tk.Frame(main, bg=BG, width=490)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        cols = ("equip", "title", "date", "dec")
        self.tree = ttk.Treeview(left, columns=cols, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="등급", anchor="w")
        self.tree.column("#0", width=88, stretch=False)
        for c, t, w in zip(cols, ("설비", "항목", "날짜", "사람 판정"), (92, 130, 86, 74)):
            self.tree.heading(c, text=t, anchor="w")
            self.tree.column(c, width=w, stretch=c == "title")
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.select())
        self.tree.tag_configure("done", foreground="#6B6F75")

        right = tk.Frame(main, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=(18, 0))
        self.detail_plate = W.Plate(right, "항목을 고르세요", height=56)
        self.detail_plate.pack(fill="x")
        info = tk.Frame(right, bg=BG, pady=8)
        info.pack(fill="x")
        self.info = {}
        for i, k in enumerate(("값", "기준", "분류", "위치")):
            tk.Label(info, text=k, bg=BG, fg=W.MUTED, font=W.f(9), width=6, anchor="nw").grid(row=i, column=0, sticky="nw", pady=2)
            lb = tk.Label(info, text="", bg=BG, fg=W.INK, font=W.f(10), anchor="w", justify="left", wraplength=560)
            lb.grid(row=i, column=1, sticky="w", pady=2)
            self.info[k] = lb
        self.chart = tk.Canvas(right, height=200, bg="#FFFFFF", highlightthickness=1, highlightbackground=W.LINE)
        self.chart.pack(fill="x")
        self.chart.bind("<Configure>", lambda e: self.draw_chart())
        # 사람 결정
        dec = tk.Frame(right, bg=W.PANEL2, padx=14, pady=10, highlightthickness=1, highlightbackground=W.LINE)
        dec.pack(fill="x", pady=(10, 0))
        top = tk.Frame(dec, bg=W.PANEL2)
        top.pack(fill="x")
        self.stop_lamp = W.Lamp(top, 14, "주의", bg=W.PANEL2)
        self.stop_lamp.pack(side="left", padx=(0, 8))
        tk.Label(top, text="프로그램은 여기서 멈춥니다. 이 항목을 어떻게 볼지 정해 주세요.", bg=W.PANEL2, fg=W.INK,
                 font=W.f(10, "bold")).pack(side="left")
        opts = tk.Frame(dec, bg=W.PANEL2)
        opts.pack(fill="x", pady=(8, 0))
        self.choice = tk.StringVar()
        self.opt_btns = {}
        for i, d in enumerate(DECISIONS):
            b = tk.Label(opts, text=d, bg="#FFFFFF", fg=W.INK, font=W.f(10, "bold"), pady=7, cursor="hand2",
                         highlightthickness=1, highlightbackground=W.LINE)
            b.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            opts.columnconfigure(i, weight=1, uniform="o")
            b.bind("<Button-1>", lambda e, d=d: self.pick(d))
            b.bind("<Enter>", lambda e, d=d: self.help.configure(text=f"{d}: {DECISION_HELP[d]}"))
            b.bind("<Leave>", lambda e: self.show_help())
            self.opt_btns[d] = b
        self.help = tk.Label(dec, text="", bg=W.PANEL2, fg=W.MUTED, font=W.f(9), anchor="w")
        self.help.pack(fill="x", pady=(4, 6))
        mrow = tk.Frame(dec, bg=W.PANEL2)
        mrow.pack(fill="x")
        tk.Label(mrow, text="메모 (요청 조치 등)", bg=W.PANEL2, fg=W.MUTED, font=W.f(9)).pack(side="left")
        self.memo = tk.Entry(mrow, font=W.f(10), relief="solid", bd=1)
        self.memo.pack(side="left", fill="x", expand=True, padx=8, ipady=3)
        self.memo.bind("<Return>", lambda e: self.save_decision())
        self.save_btn = W.button(mrow, "판정 저장 · 다음", self.save_decision, "primary")
        self.save_btn.pack(side="left")
        W.button(mrow, "판정 지우기", self.clear_decision, "quiet").pack(side="left")

    # ---- 목록 ----
    def on_show(self, equip=None, **kw):
        if equip:
            self.equip_filter = equip
        self.fill()
        if self.s and self.s.review.confirmed:
            W.stamp(self.seal, 70, 25, scale=.95, animate=False)
        else:
            self.seal.delete("all")

    def on_state(self):
        if self.app.current == "review":
            self.fill()
        self.update_bar()

    def visible(self):
        if not self.s:
            return []
        rv = self.s.review
        fs = rv.findings
        mode = self.filter.current()
        if mode == 1:
            fs = [f for f in fs if rv.decision_of(f) is None]
        elif mode == 2:
            fs = [f for f in fs if rv.decision_of(f) is not None]
        if self.equip_filter:
            fs = [f for f in fs if (f.form_key, f.equip) == self.equip_filter]
        return fs

    def fill(self):
        keep = self.sel
        self.tree.delete(*self.tree.get_children())
        if not self.s:
            return
        rv = self.s.review
        self.filter_note.configure(text=f"{self.equip_filter[1]}만 보는 중" if self.equip_filter else "")
        fs = self.visible()
        for f in fs:
            d = rv.decision_of(f)
            self.tree.insert("", "end", iid=f.id, text=f" {f.level}", image=self.imgs[f.level],
                             values=(f.equip, f.title, f.date_text, d.decision if d else "—"), tags=("done",) if d else ())
        if keep and self.tree.exists(keep):
            self.tree.selection_set(keep)
            self.tree.see(keep)
        elif fs:
            first = next((f for f in fs if rv.decision_of(f) is None), fs[0])
            self.tree.selection_set(first.id)
            self.tree.see(first.id)
        else:
            self.sel = None
            self.show_detail(None)
        self.update_bar()

    def current(self):
        if not self.s or not self.sel:
            return None
        return next((f for f in self.s.review.findings if f.id == self.sel), None)

    def select(self):
        sel = self.tree.selection()
        self.sel = sel[0] if sel else None
        self.show_detail(self.current())

    def show_detail(self, f):
        self.cur_f = f
        if not f:
            empty = not (self.s and self.s.review.findings)
            self.detail_plate.set(title="의심 항목이 없습니다" if empty else "항목을 고르세요", sub="")
            for lb in self.info.values():
                lb.configure(text="")
            self.chart.delete("all")
            self.choice.set("")
            self.paint_opts()
            return
        self.detail_plate.set(title=f"{f.equip}  {f.title}",
                              sub=f"{f.equip_label + ' · ' if f.equip_label else ''}{f.form_key} · {f.date_text} · 프로그램 등급 {f.level}")
        where = f"{f.source}" + (f" · {f.sheet} · {', '.join(f.cells[:5])}{' 외' if len(f.cells) > 5 else ''}" if f.sheet else "")
        for k, v in (("값", f.summary), ("기준", f.basis), ("분류", f.category), ("위치", where)):
            self.info[k].configure(text=v)
        self.draw_chart()
        d = self.s.review.decision_of(f)
        self.choice.set(d.decision if d else "")
        self.memo.delete(0, "end")
        if d and d.memo:
            self.memo.insert(0, d.memo)
        self.paint_opts()

    def draw_chart(self):
        f = getattr(self, "cur_f", None)
        w, h = self.chart.winfo_width(), self.chart.winfo_height()
        if w < 50:
            return
        self.chart.delete("all")
        if f and f.chart:
            draw_canvas(self.chart, f.chart, w, h, W.NUM)
        elif f:
            self.chart.create_text(w / 2, h / 2, text="그래프로 볼 숫자 값이 없는 항목입니다 (상태·빈칸·직접 입력).",
                                   fill=W.MUTED, font=W.f(10))

    # ---- 결정 ----
    def pick(self, d):
        if not getattr(self, "cur_f", None):
            return
        self.choice.set(d)
        self.paint_opts()
        self.memo.focus_set()

    def paint_opts(self):
        ch = self.choice.get()
        for d, b in self.opt_btns.items():
            on = d == ch
            b.configure(bg=W.PLATE if on else "#FFFFFF", fg=W.ENGRAVE if on else W.INK,
                        highlightbackground=W.PLATE if on else W.LINE)
        self.show_help()

    def show_help(self):
        ch = self.choice.get()
        self.help.configure(text=f"{ch}: {DECISION_HELP[ch]}" if ch else "판정을 고르면 설명이 여기에 나옵니다. 마우스를 올려도 볼 수 있습니다.")

    def save_decision(self):
        f = getattr(self, "cur_f", None)
        if not f:
            return
        ch = self.choice.get()
        if not ch:
            messagebox.showinfo("판정을 고르세요", "이상 확정·관찰 유지·오측정·정상 중 하나를 고른 뒤 저장하세요.",
                                parent=self.app.root)
            return
        memo = self.memo.get()
        if ch == "이상 확정" and not memo.strip() and not messagebox.askyesno(
                "메모 없이 저장할까요?", "이상 확정 항목은 메모가 조치 요청서의 '요청 조치'로 들어갑니다.\n메모 없이 저장할까요?",
                parent=self.app.root):
            return
        self.s.review.decide(f.id, ch, memo)
        self.seal.delete("all")
        nxt = self.next_pending(f.id)
        self.sel = nxt
        self.app.refresh()

    def next_pending(self, after_id):
        rv = self.s.review
        fs = self.visible()
        ids = [f.id for f in fs]
        start = ids.index(after_id) + 1 if after_id in ids else 0
        for f in fs[start:] + fs[:start]:
            if rv.decision_of(f) is None:
                return f.id
        return after_id

    def clear_decision(self):
        f = getattr(self, "cur_f", None)
        if f:
            self.s.review.undecide(f.id)
            self.seal.delete("all")
            self.app.refresh()

    # ---- 확정·보고서 ----
    def update_bar(self):
        cv = self.prog
        cv.delete("all")
        if not self.s:
            return
        rv = self.s.review
        tot = len(rv.findings)
        done = tot - len(rv.pending())
        cv.create_text(0, 9, text=f"사람 판정 {done} / {tot}", anchor="w", fill=W.ENGRAVE, font=W.f(10, "bold"))
        cv.create_rectangle(0, 22, 218, 30, fill="#1D2023", outline="#555")
        if tot:
            cv.create_rectangle(1, 23, 1 + 216 * done / tot, 29, fill=W.LAMP["정상"] if done == tot else W.LAMP["주의"], outline="")
        ok, why = rv.can_confirm(self.reviewer.get())
        self.confirm_btn.configure(state="normal" if ok and not rv.confirmed else "disabled")
        if rv.confirmed:
            self.bar_note.configure(text=f"확정됨 · {rv.reviewer} · {rv.confirmed_at:%m/%d %H:%M}")
        else:
            left = len(rv.pending())
            note = (f"{left}건을 더 판정하면 확정할 수 있습니다" if left else
                    "검토자 이름을 넣으면 확정할 수 있습니다" if not ok else "확정할 수 있습니다")
            self.bar_note.configure(text=note if tot else "")
        self.report_btn.configure(state="normal" if tot or self.s.loaded.records else "disabled",
                                  text="결과 다시 만들기" if rv.confirmed else "초안 보고서 만들기")

    def confirm(self):
        rv = self.s.review
        name = self.reviewer.get().strip()
        c = rv.counts()
        if not messagebox.askyesno(
                "검토를 확정할까요?",
                f"검토자: {name}\n\n이상 확정 {c['이상 확정']} · 관찰 유지 {c['관찰 유지']} · 오측정 {c['오측정']} · 정상 {c['정상']}\n\n"
                "확정하면 보고서에 '검토필'이 찍히고, 이상 확정 항목으로 조치 요청서 초안을 만듭니다.\n"
                "조치 요청서는 파일로만 저장되며 어디에도 보내지 않습니다.", parent=self.app.root):
            return
        try:
            rv.confirm(name)
        except ReviewError as e:
            messagebox.showwarning("확정할 수 없습니다", str(e), parent=self.app.root)
            return
        W.stamp(self.seal, 70, 25, scale=.95)
        self.app.refresh()
        self.frame.after(400, lambda: self.write(final=True))

    def make_report(self):
        self.write(final=self.s.review.confirmed)

    def write(self, final: bool):
        try:
            paths = self.s.write()
        except PermissionError:
            messagebox.showerror("저장하지 못했습니다", "결과 파일이 엑셀이나 브라우저에서 열려 있습니다. 닫고 다시 해 주세요.",
                                 parent=self.app.root)
            return
        lines = "\n".join(f"· {k}: {v.name}" for k, v in paths.items())
        head = "확정본을 만들었습니다." if final else "초안을 만들었습니다. (사람 판정과 확정이 끝나야 완성본이 됩니다)"
        if messagebox.askyesno("결과를 만들었습니다", f"{head}\n\n{lines}\n\n폴더: {paths['보고서'].parent}\n\n보고서를 열까요?",
                               parent=self.app.root):
            self.app.open_path(paths["보고서"])


# ======================= 판정 기준 =======================

EDIT_KEYS = {"상한": ("주의", "이상"), "하한": ("주의", "이상"), "상간차": ("주의", "이상"), "불균형": ("주의", "이상"),
             "감소율": ("주의", "이상"), "조건": ("기준값",), "연속상승": ("최소_상승폭",)}
COMMON_KEYS = [("연속상승_횟수", "연속 상승 일수 (추세)"), ("튐_배수", "튐 판정 배수"), ("튐_비교일수", "튐 비교 일수")]


class CriteriaPage(Page):
    def build(self):
        hd = self.head("판정 기준", "값을 바꾸면 저장하기 전에 바뀌는 내용을 보여 드립니다. 저장해야 적용됩니다")
        self.path_lbl = tk.Label(self.frame, text="", bg=BG, fg=W.MUTED, font=W.f(9), anchor="w", padx=24)
        self.path_lbl.pack(fill="x")
        bar = tk.Frame(self.frame, bg=BG, padx=24, pady=10)
        bar.pack(side="bottom", fill="x")
        self.dirty_lbl = tk.Label(bar, text="", bg=BG, fg=W.ACCENT, font=W.f(10, "bold"))
        self.dirty_lbl.pack(side="left")
        W.button(bar, "저장…", self.save, "primary").pack(side="right")
        W.button(bar, "바꾼 것 되돌리기", self.revert).pack(side="right", padx=8)
        W.button(bar, "기본값으로", self.defaults).pack(side="right")
        main = tk.Frame(self.frame, bg=BG, padx=24)
        main.pack(fill="both", expand=True, pady=(8, 0))
        left = tk.Frame(main, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        self.form_pick = ttk.Combobox(left, state="readonly", width=18, font=W.f(10), values=["전체"] + [f.key for f in FORMS])
        self.form_pick.current(0)
        self.form_pick.pack(anchor="w", pady=(0, 8))
        self.form_pick.bind("<<ComboboxSelected>>", lambda e: self.fill())
        cols = ("form", "item", "kind", "warn", "alarm")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        for c, t, w in zip(cols, ("양식", "항목", "종류", "주의", "이상"), (100, 190, 90, 110, 110)):
            self.tree.heading(c, text=t, anchor="w")
            self.tree.column(c, width=w, stretch=c == "item")
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.tag_configure("changed", background="#FBEFD6")
        self.tree.tag_configure("fixed", foreground="#7A7E84")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.edit())
        # 오른쪽 편집
        self.ed = tk.Frame(main, bg=W.PANEL2, width=330, padx=16, pady=14, highlightthickness=1, highlightbackground=W.LINE)
        self.ed.pack(side="right", fill="y", padx=(18, 0))
        self.ed.pack_propagate(False)
        self.ed_title = tk.Label(self.ed, text="규칙을 고르세요", bg=W.PANEL2, fg=W.INK, font=W.f(12, "bold"),
                                 anchor="w", justify="left", wraplength=290)
        self.ed_title.pack(fill="x")
        self.ed_sub = tk.Label(self.ed, text="", bg=W.PANEL2, fg=W.MUTED, font=W.f(9), anchor="w", justify="left", wraplength=290)
        self.ed_sub.pack(fill="x", pady=(2, 10))
        self.ed_fields = tk.Frame(self.ed, bg=W.PANEL2)
        self.ed_fields.pack(fill="x")
        self.ed_btn = W.button(self.ed, "이 값으로 바꾸기", self.apply_edit, "primary")
        tk.Frame(self.ed, bg=W.LINE, height=1).pack(fill="x", pady=14, side="bottom")
        self.common_box = tk.Frame(self.ed, bg=W.PANEL2)
        self.common_box.pack(side="bottom", fill="x")
        self.ed_vars: dict[str, tk.StringVar] = {}
        self.work = None
        self.rid = None

    def on_show(self, **kw):
        if self.work is None:
            self.reset_work()
        self.fill()

    def base(self):
        return self.s.crit if self.s else None

    def reset_work(self):
        c = self.base()
        self.work = CR.clone(c.data) if c else None

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        c = self.base()
        if not c or self.work is None:
            self.path_lbl.configure(text=f"판정 기준을 읽지 못했습니다: {self.app.crit_error}\n'기본값으로'를 누르면 기본 기준으로 되돌립니다.",
                                    fg=W.LAMP["이상"])
            return
        self.path_lbl.configure(text=f"파일: {c.path}   ·   버전 {c.version}", fg=W.MUTED)
        old = {r["id"]: r for r in c.data["규칙"] if isinstance(r, dict) and "id" in r}
        pick = self.form_pick.get()
        for r in self.work["규칙"]:
            if not isinstance(r, dict) or (pick != "전체" and r.get("양식") != pick):
                continue
            keys = EDIT_KEYS.get(r.get("종류"))
            unit = r.get("단위", "")
            if not keys:
                warn, alarm, tag = "—", "—", "fixed"
                if r.get("종류") == "상태":
                    warn = ", ".join(r.get("주의값") or []) or "—"
                    alarm = f"정상값 외 ({r.get('그밖의_등급')})"
            elif keys == ("주의", "이상"):
                warn = "사용 안 함" if r.get("주의") is None else f"{r['주의']:g}{unit}"
                alarm = "사용 안 함" if r.get("이상") is None else f"{r['이상']:g}{unit}"
                tag = ""
            else:
                k = keys[0]
                warn, alarm, tag = f"{k.replace('_', ' ')} {r.get(k):g}{unit}", r.get("등급", ""), ""
            o = old.get(r.get("id"), {})
            if any(o.get(k) != r.get(k) for k in ("주의", "이상", "기준값", "최소_상승폭")):
                tag = "changed"
            self.tree.insert("", "end", iid=r["id"], values=(r["양식"], r["항목"], r["종류"], warn, alarm), tags=(tag,))
        if self.rid and self.tree.exists(self.rid):
            self.tree.selection_set(self.rid)
        n = len(CR.changes(c, self.work)) + self.common_changes()
        self.dirty_lbl.configure(text=f"저장하지 않은 변경 {n}건" if n else "")
        self.fill_common()

    def common_changes(self) -> int:
        c = self.base()
        return sum(c.data.get("공통", {}).get(k) != self.work.get("공통", {}).get(k) for k, _ in COMMON_KEYS)

    def fill_common(self):
        for w in self.common_box.winfo_children():
            w.destroy()
        tk.Label(self.common_box, text="여러 날 판정 설정", bg=W.PANEL2, fg=W.INK, font=W.f(10, "bold")).pack(anchor="w")
        self.common_vars = {}
        for k, lbl in COMMON_KEYS:
            row = tk.Frame(self.common_box, bg=W.PANEL2)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=lbl, bg=W.PANEL2, fg=W.INK, font=W.f(9), width=20, anchor="w").pack(side="left")
            v = tk.StringVar(value=str(self.work.get("공통", {}).get(k, "")))
            tk.Entry(row, textvariable=v, width=7, font=W.n(11), relief="solid", bd=1).pack(side="left")
            v.trace_add("write", lambda *a, k=k, v=v: self.set_common(k, v))
            self.common_vars[k] = v

    def set_common(self, k, v):
        try:
            val = float(v.get())
        except ValueError:
            return
        self.work.setdefault("공통", {})[k] = int(val) if val.is_integer() else val
        n = len(CR.changes(self.base(), self.work)) + self.common_changes()
        self.dirty_lbl.configure(text=f"저장하지 않은 변경 {n}건" if n else "")

    def edit(self):
        sel = self.tree.selection()
        if not sel:
            return
        self.rid = sel[0]
        r = next(r for r in self.work["규칙"] if isinstance(r, dict) and r.get("id") == self.rid)
        self.ed_title.configure(text=f"{r['양식']} · {r['항목']}")
        self.ed_sub.configure(text=f"종류: {r['종류']}\n대상 열: {', '.join(r['열'])}")
        for w in self.ed_fields.winfo_children():
            w.destroy()
        self.ed_vars.clear()
        keys = EDIT_KEYS.get(r["종류"])
        self.ed_btn.pack_forget()
        if not keys:
            tk.Label(self.ed_fields, text="이 규칙은 숫자 기준이 없어 여기서 바꾸지 않습니다.\n"
                                          "(상태 목록·빈칸·튐 판정은 판정기준.json에서 고칠 수 있습니다)",
                     bg=W.PANEL2, fg=W.MUTED, font=W.f(9), justify="left").pack(anchor="w")
            return
        hint = {"상한": "이 값을 넘으면", "하한": "이 값보다 낮으면", "상간차": "상 사이 차이가 이 값을 넘으면",
                "불균형": "불균형률(%)이 이 값을 넘으면", "감소율": "전월보다 이 비율(%) 넘게 줄면",
                "조건": f"이 값 이상인데 {r.get('상태열')} '{', '.join(r.get('나쁜값', []))}'이면",
                "연속상승": "연속 상승한 전체 폭이 이 값 이상이면"}[r["종류"]]
        tk.Label(self.ed_fields, text=hint + " 표시합니다. 비우면 그 등급은 쓰지 않습니다.",
                 bg=W.PANEL2, fg=W.MUTED, font=W.f(9), justify="left", wraplength=290).pack(anchor="w", pady=(0, 6))
        for k in keys:
            row = tk.Frame(self.ed_fields, bg=W.PANEL2)
            row.pack(fill="x", pady=3)
            if k in ("주의", "이상"):
                W.Lamp(row, 14, k, bg=W.PANEL2).pack(side="left", padx=(0, 8))
            tk.Label(row, text=k.replace("_", " "), bg=W.PANEL2, fg=W.INK, font=W.f(10), width=9, anchor="w").pack(side="left")
            v = tk.StringVar(value="" if r.get(k) is None else f"{r[k]:g}")
            e = tk.Entry(row, textvariable=v, width=10, font=W.n(13), relief="solid", bd=1)
            e.pack(side="left", ipady=2)
            e.bind("<Return>", lambda ev: self.apply_edit())
            tk.Label(row, text=r.get("단위", ""), bg=W.PANEL2, fg=W.MUTED, font=W.f(10)).pack(side="left", padx=6)
            self.ed_vars[k] = v
        self.ed_btn.pack(in_=self.ed_fields, anchor="w", pady=(10, 0))

    def apply_edit(self):
        r = next(r for r in self.work["규칙"] if isinstance(r, dict) and r.get("id") == self.rid)
        new = dict(r)
        for k, v in self.ed_vars.items():
            t = v.get().strip().replace(",", "")
            if not t:
                if k in ("기준값", "최소_상승폭"):
                    messagebox.showwarning("값이 필요합니다", f"'{k}'는 비울 수 없습니다.", parent=self.app.root)
                    return
                new[k] = None
                continue
            try:
                val = float(t)
            except ValueError:
                messagebox.showwarning("숫자가 아닙니다", f"'{k}'에는 숫자를 넣어 주세요. (지금: {t})", parent=self.app.root)
                return
            new[k] = int(val) if val.is_integer() else val
        err = CR.validate_rule(new)
        if err:
            messagebox.showwarning("바꿀 수 없습니다", err, parent=self.app.root)
            return
        r.update(new)
        self.fill()

    def revert(self):
        self.reset_work()
        self.fill()
        if self.rid:
            self.edit()

    def defaults(self):
        c = self.base()
        if not c:
            self.restore_broken()
            return
        d = CR.default_data(c)
        if not d:
            messagebox.showerror("기본값이 없습니다", f"{c.path.parent / CR.DEFAULT_FILE} 파일을 찾을 수 없습니다.",
                                 parent=self.app.root)
            return
        self.work = d
        self.fill()
        messagebox.showinfo("기본값을 불러왔습니다", "기본 기준 값을 불러왔습니다. 노란 줄이 바뀌는 항목입니다.\n"
                                              "'저장…'을 눌러야 적용됩니다.", parent=self.app.root)

    def restore_broken(self):
        p = CR.default_path()
        dp = p.parent / CR.DEFAULT_FILE
        try:
            data = json.loads(dp.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            messagebox.showerror("기본값이 없습니다", f"{dp} 파일을 찾을 수 없습니다.", parent=self.app.root)
            return
        if not messagebox.askyesno("기본 기준으로 되돌릴까요?",
                                   f"지금 판정 기준 파일을 기본값으로 바꿉니다. 원래 파일은 .bak으로 남깁니다.\n{p}",
                                   parent=self.app.root):
            return
        try:
            crit = CR.save(CR.Criteria(path=p, data={}, rules=[], warnings=[]), data)
        except CR.CriteriaError as e:
            messagebox.showerror("저장하지 못했습니다", str(e), parent=self.app.root)
            return
        from ..runner import Session
        self.app.session = Session(crit)
        self.app.crit_error = ""
        self.reset_work()
        self.app.refresh()
        self.fill()

    def save(self):
        c = self.base()
        if not c:
            return
        ch = CR.changes(c, self.work)
        ch += [f"공통 · {lbl}: {c.data.get('공통', {}).get(k)} → {self.work.get('공통', {}).get(k)}"
               for k, lbl in COMMON_KEYS if c.data.get("공통", {}).get(k) != self.work.get("공통", {}).get(k)]
        if not ch:
            messagebox.showinfo("바뀐 값이 없습니다", "저장할 변경이 없습니다.", parent=self.app.root)
            return
        if not DiffDialog(self.app.root, ch).ok:
            return
        try:
            crit = CR.save(c, self.work)
        except CR.CriteriaError as e:
            messagebox.showerror("저장하지 못했습니다", str(e), parent=self.app.root)
            return
        s = self.s
        s.crit = crit
        had = bool(s.loaded.records)
        if had:
            s.rejudge()
        self.reset_work()
        self.app.refresh()
        self.fill()
        messagebox.showinfo("저장했습니다", f"판정 기준을 저장했습니다 (이전 파일은 .bak).\n"
                                        + ("불러온 점검 자료를 새 기준으로 다시 판정했습니다. 남아 있는 같은 항목의 사람 판정은 유지되고, 확정은 풀렸습니다."
                                           if had else ""), parent=self.app.root)


class DiffDialog(tk.Toplevel):
    """기준 변경 승인 (사람 결정 지점 H4)."""

    def __init__(self, master, changes: list[str]):
        super().__init__(master, bg=W.CARD)
        self.ok = False
        self.title("판정 기준 변경 확인")
        self.transient(master)
        self.resizable(False, False)
        W.Plate(self, "이렇게 바뀝니다", f"{len(changes)}건 · 저장하면 다음 판정부터 적용됩니다", height=64,
                width=520).pack(fill="x", padx=12, pady=(12, 0))
        box = tk.Frame(self, bg="#FFFFFF", highlightthickness=1, highlightbackground=W.LINE)
        box.pack(fill="both", padx=12, pady=10)
        t = tk.Text(box, height=min(14, len(changes) + 1), width=64, font=W.f(10), relief="flat", bg="#FFFFFF",
                    padx=10, pady=8, wrap="word")
        t.insert("1.0", "\n".join(changes))
        t.configure(state="disabled")
        t.pack()
        tk.Label(self, text="기준 값은 설비 안전과 직결됩니다. 제조사 사양·사내 기준과 맞는지 확인한 뒤 저장하세요.",
                 bg=W.CARD, fg=W.MUTED, font=W.f(9)).pack(padx=12, anchor="w")
        row = tk.Frame(self, bg=W.CARD)
        row.pack(fill="x", padx=12, pady=12)
        W.button(row, "확인했고 저장", self.yes, "primary").pack(side="right")
        W.button(row, "취소", self.destroy).pack(side="right", padx=8)
        self.bind("<Escape>", lambda e: self.destroy())
        self.grab_set()
        self.wait_window()

    def yes(self):
        self.ok = True
        self.destroy()

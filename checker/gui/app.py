"""화면 틀: 명판 머리, 왼쪽 메뉴(표시등), 내용, 아래 상태줄."""
from __future__ import annotations

import os
import sys
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import messagebox, ttk

from ..criteria import CriteriaError, load as load_criteria
from ..runner import Session
from . import widgets as W

MENUS = [("dash", "현황판"), ("files", "파일 판정"), ("manual", "직접 입력"), ("review", "검토"), ("criteria", "판정 기준")]


class App:
    def __init__(self, root: tk.Tk | None = None, criteria_path: Path | None = None):
        self.root = root or tk.Tk()
        r = self.root
        W.setup_fonts(r)
        r.title("전기설비 점검 도우미")
        r.configure(bg=W.PANEL)
        r.geometry("1280x820")
        r.minsize(1100, 700)
        r.report_callback_exception = self._on_error
        self._style()
        self.crit_error = ""
        try:
            crit = load_criteria(criteria_path)
        except CriteriaError as e:
            self.crit_error = str(e)
            crit = None
        self.session = Session(crit) if crit else None
        self.manual_seq = 0

        # 머리 명판
        head = tk.Frame(r, bg=W.PANEL, padx=14, pady=12)
        head.pack(fill="x")
        self.plate = W.Plate(head, "전기설비 점검 도우미",
                             "점검 기록에서 의심 항목을 골라 드립니다. 이상 여부와 조치는 사람이 결정합니다.", height=72)
        self.plate.pack(fill="x")

        body = tk.Frame(r, bg=W.PANEL)
        body.pack(fill="both", expand=True, padx=14)
        # 왼쪽 메뉴
        self.nav = tk.Frame(body, bg=W.PANEL, width=176)
        self.nav.pack(side="left", fill="y", padx=(0, 12))
        self.nav.pack_propagate(False)
        self.nav_items: dict[str, dict] = {}
        for key, text in MENUS:
            self._nav_item(key, text)
        tk.Frame(self.nav, bg=W.PANEL).pack(fill="both", expand=True)
        legend = tk.Frame(self.nav, bg=W.PANEL)
        legend.pack(fill="x", pady=(0, 8))
        for st in ("이상", "주의", "확인 필요", "정상"):
            row = tk.Frame(legend, bg=W.PANEL)
            row.pack(fill="x", pady=1)
            W.Lamp(row, 12, st, bg=W.PANEL).pack(side="left", padx=(6, 6))
            tk.Label(row, text=st, bg=W.PANEL, fg=W.MUTED, font=W.f(9)).pack(side="left")

        # 내용
        self.content = tk.Frame(body, bg=W.CARD, highlightthickness=1, highlightbackground=W.LINE)
        self.content.pack(side="left", fill="both", expand=True)

        # 상태줄
        self.status = tk.Label(r, bg=W.PANEL, fg=W.MUTED, font=W.f(9), anchor="w", padx=16, pady=6)
        self.status.pack(fill="x")

        from .pages import CriteriaPage, DashPage, FilesPage, ManualPage, ReviewPage
        self.pages = {"dash": DashPage(self), "files": FilesPage(self), "manual": ManualPage(self),
                      "review": ReviewPage(self), "criteria": CriteriaPage(self)}
        self.current = None
        self.show("dash")
        self.refresh()
        if self.crit_error:
            r.after(200, lambda: messagebox.showerror(
                "판정 기준을 읽지 못했습니다",
                f"{self.crit_error}\n\n프로그램 옆 '기준' 폴더의 판정기준.json을 확인하세요. "
                "판정 기준 메뉴에서 '기본값으로'를 눌러 되돌릴 수 있습니다.", parent=r))
        elif self.session and self.session.crit.warnings:
            r.after(200, lambda: messagebox.showwarning(
                "판정 기준 일부를 건너뛰었습니다", "\n".join(self.session.crit.warnings[:8]), parent=r))

    # ---------------- 꾸밈 ----------------
    def _style(self):
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure("Treeview", background="#FFFFFF", fieldbackground="#FFFFFF", foreground=W.INK,
                    rowheight=30, font=W.f(10), bordercolor=W.LINE, borderwidth=1)
        s.configure("Treeview.Heading", background=W.PANEL2, foreground=W.INK, font=W.f(10, "bold"),
                    relief="flat", bordercolor=W.LINE, padding=(6, 6))
        s.map("Treeview", background=[("selected", "#DCE6F0")], foreground=[("selected", W.INK)])
        s.map("Treeview.Heading", background=[("active", "#D6D4CB")])
        s.configure("TCombobox", padding=5, arrowsize=14, fieldbackground="#FFFFFF", background=W.PANEL2,
                    bordercolor=W.LINE, lightcolor=W.LINE, darkcolor=W.LINE)
        s.configure("Vertical.TScrollbar", background=W.PANEL2, troughcolor=W.CARD, bordercolor=W.LINE,
                    arrowcolor=W.MUTED, lightcolor=W.PANEL2, darkcolor=W.PANEL2)
        self.root.option_add("*TCombobox*Listbox.font", W.f(10))

    def _nav_item(self, key, text):
        fr = tk.Frame(self.nav, bg=W.PANEL, cursor="hand2", padx=12, pady=10)
        fr.pack(fill="x", pady=(0, 4))
        lamp = W.Lamp(fr, 14, "꺼짐", bg=W.PANEL)
        lamp.pack(side="left", padx=(0, 10))
        lbl = tk.Label(fr, text=text, bg=W.PANEL, fg=W.INK, font=W.f(11, "bold"), anchor="w")
        lbl.pack(side="left", fill="x", expand=True)
        badge = tk.Label(fr, text="", bg=W.PANEL, fg=W.MUTED, font=W.n(10, "bold"))
        badge.pack(side="right")
        for w in (fr, lamp, lbl, badge):
            w.bind("<Button-1>", lambda e, k=key: self.show(k))
        self.nav_items[key] = dict(frame=fr, lamp=lamp, label=lbl, badge=badge)

    def _paint_nav(self):
        for key, it in self.nav_items.items():
            on = key == self.current
            bg = W.PLATE if on else W.PANEL
            for w in ("frame", "label", "badge"):
                it[w].configure(bg=bg)
            it["lamp"].configure(bg=bg)
            it["label"].configure(fg=W.ENGRAVE if on else W.INK)
            it["badge"].configure(fg=W.ENGRAVE if on else W.MUTED)

    # ---------------- 이동·갱신 ----------------
    def show(self, key: str, **kw):
        if self.current:
            self.pages[self.current].frame.pack_forget()
        self.current = key
        page = self.pages[key]
        page.frame.pack(fill="both", expand=True)
        page.on_show(**kw)
        self._paint_nav()

    def refresh(self):
        """판정·검토 상태가 바뀌면 부름: 메뉴 표시등, 상태줄, 머리 명판."""
        s = self.session
        rv = s.review if s else None
        loaded = bool(s and (s.loaded.records or s.manual))
        pend = len(rv.pending()) if rv else 0
        nav = self.nav_items
        nav["dash"]["lamp"].set(self._worst() if loaded else "꺼짐")
        nav["files"]["lamp"].set("정상" if s and s.loaded.records else "꺼짐")
        nav["manual"]["lamp"].set("정상" if s and s.manual else "꺼짐")
        if not rv or not rv.findings:
            nav["review"]["lamp"].set("꺼짐")
            nav["review"]["badge"].configure(text="")
        elif rv.confirmed:
            nav["review"]["lamp"].set("정상")
            nav["review"]["badge"].configure(text="확정")
        else:
            nav["review"]["lamp"].set("주의" if pend else "확인 필요")
            nav["review"]["badge"].configure(text=str(pend) if pend else "확정 전")
        nav["criteria"]["lamp"].set("이상" if self.crit_error else "정상")
        if not s:
            self.status.configure(text="판정 기준을 읽지 못해 판정할 수 없습니다. 판정 기준 메뉴에서 확인하세요.")
        else:
            files = len(s.loaded.files)
            txt = f"판정 기준 {s.crit.version}   ·   점검 파일 {files}개, 기록 {len(s.loaded.records)}행"
            if rv.findings:
                txt += f"   ·   의심 항목 {len(rv.findings)}건, 사람 판정 남음 {pend}건"
                txt += "   ·   확정됨" if rv.confirmed else ""
            self.status.configure(text=txt)
            self.plate.set(right=f"판정 기준  {s.crit.version}")
        for p in self.pages.values():
            p.on_state()

    def _worst(self) -> str:
        from ..judge import LEVEL_ORDER
        rv = self.session.review
        if not rv.findings:
            return "정상"
        return min((rv.effective_level(f) for f in rv.findings), key=lambda x: LEVEL_ORDER[x])

    # ---------------- 공통 동작 ----------------
    def analyze(self, paths: list[Path]) -> bool:
        if not self.session:
            messagebox.showerror("판정할 수 없습니다", "판정 기준을 먼저 바로잡아 주세요.", parent=self.root)
            return False
        had = self.session.review.decisions
        if had and not messagebox.askyesno(
                "다시 판정할까요?", "새 파일로 판정하면 이전 파일의 의심 항목은 목록에서 빠집니다. "
                "같은 항목의 사람 판정은 유지됩니다.\n\n계속할까요?", parent=self.root):
            return False
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            self.session.analyze(paths)
        finally:
            self.root.configure(cursor="")
        self.refresh()
        return True

    def open_path(self, p: Path):
        try:
            os.startfile(str(p))  # noqa: S606 (사용자 PC의 연결 프로그램으로 열기)
        except OSError as e:
            messagebox.showerror("열지 못했습니다", f"{p}\n{e.strerror or e}", parent=self.root)

    def _on_error(self, exc, val, tb):
        detail = "".join(traceback.format_exception_only(exc, val)).strip()
        try:
            self.root.configure(cursor="")
        except tk.TclError:
            pass
        if isinstance(val, PermissionError):
            msg = "파일이 다른 프로그램(엑셀 등)에서 열려 있어 쓸 수 없습니다. 닫고 다시 해 주세요."
        elif isinstance(val, OSError):
            msg = f"파일을 다루다 문제가 생겼습니다: {val.strerror or val}"
        else:
            msg = "예상하지 못한 문제가 생겼습니다. 하던 일을 다시 해 보시고, 계속되면 아래 내용을 알려 주세요."
        messagebox.showerror("문제가 생겼습니다", f"{msg}\n\n({detail})", parent=self.root)

    def close(self):
        try:
            for job in self.root.tk.splitlist(self.root.tk.call("after", "info")):
                self.root.after_cancel(job)
            self.root.destroy()
        except tk.TclError:
            pass


def _dpi():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def main():
    _dpi()
    app = App()
    app.root.mainloop()

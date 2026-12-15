"""사람 검토 단계 (H1·H2). 프로그램은 여기서 멈추고 사람의 판정을 기다린다."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .judge import Finding, LEVEL_ORDER

DECISIONS = ("이상 확정", "관찰 유지", "오측정", "정상")
DECISION_HELP = {
    "이상 확정": "실제 이상. 조치 요청서 초안에 들어갑니다",
    "관찰 유지": "지금은 조치하지 않고 다음 점검 때 다시 봅니다",
    "오측정": "측정·기입 실수. 설비는 정상입니다",
    "정상": "기준에는 걸렸지만 설비는 정상입니다",
}
EFFECT = {"이상 확정": "이상", "관찰 유지": "주의", "오측정": "정상", "정상": "정상"}


class ReviewError(Exception):
    """확정할 수 없음 (한국어 이유)."""


@dataclass
class Decision:
    decision: str
    memo: str = ""
    at: dt.datetime = field(default_factory=dt.datetime.now)


@dataclass
class Review:
    findings: list[Finding] = field(default_factory=list)
    decisions: dict[str, Decision] = field(default_factory=dict)
    reviewer: str = ""
    confirmed_at: dt.datetime | None = None

    # ---- 항목 ----
    def add(self, new: list[Finding]) -> int:
        """의심 항목 추가 (같은 id는 건너뜀). 확정 뒤에 추가하면 확정이 풀린다."""
        have = {f.id for f in self.findings}
        added = [f for f in new if f.id not in have]
        self.findings += added
        self.findings.sort(key=lambda f: (LEVEL_ORDER[f.level], f.form_key, f.equip, f.rows[0]))
        if added:
            self.confirmed_at = None
        return len(added)

    def replace(self, findings: list[Finding]) -> None:
        """다시 판정한 결과로 바꾼다. 같은 id의 사람 판정은 유지."""
        keep = {f.id for f in findings}
        self.findings = sorted(findings, key=lambda f: (LEVEL_ORDER[f.level], f.form_key, f.equip, f.rows[0]))
        self.decisions = {k: v for k, v in self.decisions.items() if k in keep}
        self.confirmed_at = None

    def decide(self, fid: str, decision: str, memo: str = "") -> None:
        if decision not in DECISIONS:
            raise ReviewError(f"알 수 없는 판정: {decision}")
        if fid not in {f.id for f in self.findings}:
            raise ReviewError("목록에 없는 항목입니다")
        self.decisions[fid] = Decision(decision, memo.strip())
        self.confirmed_at = None

    def undecide(self, fid: str) -> None:
        self.decisions.pop(fid, None)
        self.confirmed_at = None

    # ---- 상태 ----
    def pending(self) -> list[Finding]:
        return [f for f in self.findings if f.id not in self.decisions]

    def decision_of(self, f: Finding) -> Decision | None:
        return self.decisions.get(f.id)

    def effective_level(self, f: Finding) -> str:
        """사람 판정 반영 등급. 판정 전이면 프로그램 등급 그대로."""
        d = self.decisions.get(f.id)
        return EFFECT[d.decision] if d else f.level

    def can_confirm(self, reviewer: str | None = None) -> tuple[bool, str]:
        reviewer = (reviewer if reviewer is not None else self.reviewer).strip()
        if not self.findings:
            return False, "판정할 의심 항목이 없습니다. 먼저 점검 자료를 판정하세요."
        left = len(self.pending())
        if left:
            return False, f"사람 판정이 남은 항목이 {left}건 있습니다. 모두 판정해야 확정할 수 있습니다."
        if not reviewer:
            return False, "검토자 이름을 입력해야 확정할 수 있습니다."
        return True, ""

    def confirm(self, reviewer: str) -> None:
        ok, why = self.can_confirm(reviewer)
        if not ok:
            raise ReviewError(why)
        self.reviewer = reviewer.strip()
        self.confirmed_at = dt.datetime.now()

    @property
    def confirmed(self) -> bool:
        return self.confirmed_at is not None

    def counts(self) -> dict[str, int]:
        c = {d: 0 for d in DECISIONS}
        for d in self.decisions.values():
            c[d.decision] += 1
        c["미판정"] = len(self.pending())
        return c

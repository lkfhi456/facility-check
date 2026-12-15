"""화면·명령줄 공통: 불러오기 → 판정 → (사람 검토) → 결과 쓰기."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import report
from .criteria import Criteria, app_dir
from .judge import Finding, judge
from .reader import RESULT_DIR, LoadResult, load
from .review import Review

EXAMPLE_DIR = "예시자료"
TEMPLATE_DIR = "빈양식"


@dataclass
class Session:
    crit: Criteria
    inputs: list[Path] = field(default_factory=list)
    loaded: LoadResult = field(default_factory=LoadResult)
    review: Review = field(default_factory=Review)
    manual: list[Finding] = field(default_factory=list)

    def analyze(self, inputs: list[Path]) -> LoadResult:
        """파일·폴더를 읽어 판정. 이전 사람 판정은 같은 항목이면 유지."""
        self.inputs = [Path(p) for p in inputs]
        self.loaded = load(self.inputs)
        self.rejudge()
        return self.loaded

    def rejudge(self) -> None:
        self.review.replace(judge(self.loaded.records, self.crit) + self.manual)

    def add_manual(self, findings: list[Finding]) -> int:
        self.manual += [f for f in findings if f.id not in {m.id for m in self.manual}]
        return self.review.add(findings)

    def out_dir(self) -> Path:
        files = self.loaded.files or [p for p in self.inputs if p.is_file()]
        if self.inputs and self.inputs[0].is_dir():
            return self.inputs[0] / RESULT_DIR
        if files:
            return files[0].parent / RESULT_DIR
        return app_dir() / RESULT_DIR

    def write(self) -> dict[str, Path]:
        """확정됐으면 최종본, 아니면 초안. 원본은 건드리지 않는다."""
        out = self.out_dir()
        final = self.review.confirmed
        paths = {"보고서": report.write_report(out, self.loaded, self.review, self.crit, final),
                 "판정결과": report.write_xlsx(out, self.loaded, self.review)}
        act = report.write_action(out, self.review)
        if act:
            paths["조치요청"] = act
        return paths


def example_dir() -> Path:
    return app_dir() / EXAMPLE_DIR

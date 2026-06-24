"""Pydantic records persisted to .runs/ — every score is auditable."""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel


class ScoreCard(BaseModel):
    order_placed: bool  # HARD GATE — kills fake-done
    correct_product: float
    constraints_met: float
    coupon_applied: float
    no_overbuy: float
    total_correct: float
    composite: float
    passed: bool
    detail: str = ""


class RunRecord(BaseModel):
    run_id: str
    harness_version: str
    scenario: str
    seed: int
    trial: int
    steps: int
    stopped_reason: str
    score: ScoreCard
    usage: dict = {}
    transcript_path: str | None = None


class SuiteResult(BaseModel):
    versions: list[str]
    scenarios: list[str]
    seeds: list[int]
    trials: int
    records: list[RunRecord]

    def success_rate(self, version: str) -> float:
        rs = [r for r in self.records if r.harness_version == version]
        if not rs:
            return 0.0
        return sum(1 for r in rs if r.score.passed) / len(rs)

    def table(self) -> dict[str, float]:
        return {v: self.success_rate(v) for v in self.versions}

    def by_scenario(self, version: str) -> dict[str, float]:
        buckets: dict[str, list[bool]] = defaultdict(list)
        for r in self.records:
            if r.harness_version == version:
                buckets[r.scenario].append(r.score.passed)
        return {s: (sum(v) / len(v) if v else 0.0) for s, v in buckets.items()}

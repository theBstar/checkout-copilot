"""Eval plumbing (runner -> suite -> report) with a fake client — no API calls."""

from __future__ import annotations

from checkout.eval.report import render_report
from checkout.eval.suite import load_latest_suite, parse_seeds, parse_versions, run_suite

from .fake_model import FakeClient


def _always_fake_done_factory(transcript):
    # empty script -> FakeClient just ends the turn every time (never buys)
    return FakeClient([])


def test_suite_runs_saves_and_reports(tmp_path):
    result = run_suite(
        ["v0", "v1"], ["starter"], [0, 1], trials=1,
        runs_dir=tmp_path, workers=1, client_factory=_always_fake_done_factory,
    )
    assert len(result.records) == 4
    # nobody actually bought anything -> 0% everywhere (fake-done)
    assert result.success_rate("v0") == 0.0
    assert result.success_rate("v1") == 0.0

    # persisted + reloadable
    assert (tmp_path / "suite.json").exists()
    reloaded = load_latest_suite(tmp_path)
    assert len(reloaded.records) == 4

    text = render_report(result)
    assert "Success rate by harness version" in text
    assert "`v1`" in text


def test_parsers():
    assert parse_versions("v0,v1, v3") == ["v0", "v1", "v3"]
    assert parse_seeds("0-4") == [0, 1, 2, 3, 4]
    assert parse_seeds("0,2,5") == [0, 2, 5]

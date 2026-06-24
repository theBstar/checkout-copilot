"""Deterministic evaluation: grade an outcome, run the matrix, report the table."""

from .grader import correct_product, grade
from .schema import RunRecord, ScoreCard, SuiteResult

__all__ = ["grade", "correct_product", "ScoreCard", "RunRecord", "SuiteResult"]

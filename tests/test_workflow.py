"""Tests for the Structured Decision & Review Protocol (src/workflow.py).

All deterministic: the Mock provider and the rule checks decide the
verdicts, so no API key and no network are needed.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.company import Company  # noqa: E402
from src.memory import Blackboard  # noqa: E402
from src.workflow import (  # noqa: E402
    ApprovalLoop,
    Artifact,
    Reviewer,
    criteria_for,
    run_workflow,
)


def _company(tmp):
    return Company(provider="mock", workspace=str(Path(tmp) / "workspace"))


GOOD_CODE = """# Launch checklist
```python
def launch_checklist():
    return ["scope", "build", "test", "launch"]
```

## Tests
- Unit tests added: test_launch_checklist returns the four phases.
- Run with: python -m unittest discover -s tests -v
"""

GOOD_BUDGET = """# Launch budget
## Line items (source: vendor quotes, owner: Finance)
- Hosting: $120
- Marketing test: $350
- Tools: $80

Total: $550

Budget limit: $2000
"""

GOOD_SPEC = """# Launch spec
## Overview
Ship a small v1: capture and search.

## Scope
In scope: the core launch. Out of scope: sharing and sync (v2).

## Success criteria
- Activation above 40% and week-2 retention above 25%.
- 1,000 sign-ups in the first 30 days.
"""


class TestCriteria(unittest.TestCase):
    def test_each_kind_has_three_criteria(self):
        for kind in ("code", "budget", "spec"):
            self.assertEqual(len(criteria_for(kind)), 3, kind)

    def test_unknown_kind_falls_back_to_spec(self):
        self.assertEqual(len(criteria_for("mystery")), 3)


class TestReviewer(unittest.TestCase):
    def test_good_code_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            verdict = Reviewer(company.get("data_analyst"), "code").evaluate(
                Artifact("Checklist", "code", GOOD_CODE, author="Kai"), provider=company.provider)
            self.assertTrue(verdict.passed, verdict)
            self.assertTrue(all(c["passed"] for c in verdict.criteria_results))

    def test_code_without_tests_fails_has_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            artifact = Artifact("Checklist", "code", "# Code\n```python\nx = 1\n```\n", author="Kai")
            verdict = Reviewer(company.get("data_analyst"), "code").evaluate(artifact)
            self.assertFalse(verdict.passed)
            failed = {c["criterion"] for c in verdict.criteria_results if not c["passed"]}
            self.assertIn("has_tests", failed)

    def test_code_with_secret_fails_no_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            artifact = Artifact("X", "code", GOOD_CODE + "\napi_key = 'sk-abcdefgh12345678'\n")
            verdict = Reviewer(company.get("data_analyst"), "code").evaluate(artifact)
            self.assertFalse(verdict.passed)
            failed = {c["criterion"] for c in verdict.criteria_results if not c["passed"]}
            self.assertIn("no_secrets", failed)

    def test_budget_with_wrong_total_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            bad = GOOD_BUDGET.replace("Total: $550", "Total: $999")
            verdict = Reviewer(company.get("finance_officer"), "budget").evaluate(
                Artifact("Budget", "budget", bad, author="Nora"))
            self.assertFalse(verdict.passed)
            failed = {c["criterion"] for c in verdict.criteria_results if not c["passed"]}
            self.assertIn("totals_add_up", failed)

    def test_good_budget_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            verdict = Reviewer(company.get("finance_officer"), "budget").evaluate(
                Artifact("Budget", "budget", GOOD_BUDGET, author="Nora"))
            self.assertTrue(verdict.passed, verdict)

    def test_spec_without_metrics_fails_measurable(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            artifact = Artifact("Spec", "spec", "# Spec\n## Overview\nBe nice.\n## Scope\nIn scope: everything.\n")
            verdict = Reviewer(company.get("data_analyst"), "spec").evaluate(artifact)
            self.assertFalse(verdict.passed)
            failed = {c["criterion"] for c in verdict.criteria_results if not c["passed"]}
            self.assertIn("measurable", failed)

    def test_good_spec_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            verdict = Reviewer(company.get("data_analyst"), "spec").evaluate(
                Artifact("Spec", "spec", GOOD_SPEC, author="Lena"))
            self.assertTrue(verdict.passed, verdict)


class TestApprovalLoop(unittest.TestCase):
    def test_pass_first_time_commits_to_blackboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            board = Blackboard()
            loop = ApprovalLoop(company.get("software_engineer"),
                                Reviewer(company.get("data_analyst"), "code"),
                                blackboard=board)
            result = loop.run(Artifact("Checklist", "code", GOOD_CODE, author="Kai"),
                              provider=company.provider)
            self.assertEqual(result.status, "approved")
            self.assertEqual(result.iterations, 1)
            self.assertEqual(result.artifact.status, "approved")
            self.assertIn("checklist", board.list_artifacts())

    def test_fail_then_retry_then_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            board = Blackboard()
            loop = ApprovalLoop(company.get("software_engineer"),
                                Reviewer(company.get("data_analyst"), "code"),
                                blackboard=board)
            bad_code = "# Launch checklist\n```python\ndef f():\n    return 1\n```\n"
            result = loop.run(Artifact("Checklist", "code", bad_code, author="Kai"),
                              provider=company.provider)
            self.assertEqual(result.status, "approved")
            self.assertEqual(result.iterations, 2)
            self.assertFalse(result.history[0]["passed"])
            self.assertTrue(result.history[1]["passed"])
            self.assertIn("checklist", board.list_artifacts())
            self.assertIn("Tests", result.artifact.content)

    def test_fail_three_times_needs_human_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            board = Blackboard()
            loop = ApprovalLoop(company.get("software_engineer"),
                                Reviewer(company.get("data_analyst"), "code"),
                                blackboard=board, max_iterations=3)
            never_improves = lambda artifact, feedback: artifact  # noqa: E731
            result = loop.run(Artifact("Checklist", "code", "# x\n", author="Kai"),
                              improve=never_improves)
            self.assertEqual(result.status, "needs-human-review")
            self.assertEqual(result.iterations, 3)
            self.assertEqual(result.artifact.status, "needs-human-review")
            self.assertNotIn("checklist", board.list_artifacts())

    def test_budget_fail_then_fix_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            board = Blackboard()
            loop = ApprovalLoop(company.get("finance_officer"),
                                Reviewer(company.get("ceo"), "budget"),
                                blackboard=board)
            bad = GOOD_BUDGET.replace("Total: $550", "Total: $999")
            result = loop.run(Artifact("Launch budget", "budget", bad, author="Nora"),
                              provider=company.provider)
            self.assertEqual(result.status, "approved")
            self.assertEqual(result.iterations, 2)
            self.assertIn("Total: $550", result.artifact.content)


class TestRunWorkflowEndToEnd(unittest.TestCase):
    def test_workflow_budget_approved_and_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            company = _company(tmp)
            result = run_workflow(
                company, task="Write a launch budget", worker_key="finance_officer",
                reviewer_key="ceo", kind="budget", title="Launch budget",
                workspace=str(workspace),
            )
            self.assertEqual(result.status, "approved")
            self.assertIsNotNone(result.artifact_path)
            self.assertTrue(Path(result.artifact_path).exists())
            self.assertIn("Total: $550", Path(result.artifact_path).read_text())
            self.assertIn("launch-budget", company.blackboard.list_artifacts())

    def test_workflow_spec_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            result = run_workflow(
                company, task="Write the launch spec", worker_key="product_manager",
                reviewer_key="data_analyst", kind="spec", title="Launch spec",
                workspace=str(Path(tmp) / "workspace"),
            )
            self.assertEqual(result.status, "approved")
            self.assertIn("launch-spec", company.blackboard.list_artifacts())

    def test_workflow_code_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            result = run_workflow(
                company, task="Write the launch checklist code", worker_key="software_engineer",
                reviewer_key="data_analyst", kind="code", title="Launch checklist",
                workspace=str(Path(tmp) / "workspace"),
            )
            self.assertEqual(result.status, "approved")
            self.assertIn("launch-checklist", company.blackboard.list_artifacts())


if __name__ == "__main__":
    unittest.main()

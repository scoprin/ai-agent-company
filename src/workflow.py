"""Structured Decision & Review Protocol — the Approval Loop.

Brainstorming is for ideas. When the company has to *produce*
something — a spec, a budget, a piece of code — it uses an approval
loop instead of free-form chatter:

1. A **Worker** agent proposes an artifact (title, kind, content).
2. A **Reviewer** agent evaluates it against predefined acceptance
   criteria and returns a Verdict: Pass or Fail, with a critique
   and concrete suggestions.
3. If Rejected, the artifact goes back to the Worker with the
   feedback (at most 3 iterations, then it is marked
   ``needs-human-review``).
4. If Approved, the artifact is committed to the Blackboard
   (long-term storage) and, when a workspace is given, written to a
   file under ``workspace/``.

Review is deterministic where it can be: each criterion has a rule
check that runs on the artifact content (no secrets in code, budget
totals that add up, measurable specs). The reviewer agent's own
reply is used for the critique wording; the rule checks decide the
verdict, so tests are deterministic with the Mock provider.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .memory import Blackboard

__all__ = [
    "Artifact",
    "Criterion",
    "Verdict",
    "LoopResult",
    "CRITERIA",
    "criteria_for",
    "Reviewer",
    "ApprovalLoop",
    "run_workflow",
    "slugify",
]

MAX_ITERATIONS = 3


def slugify(text: str) -> str:
    slug = "".join(ch if ch.isalnum() else "-" for ch in text.lower()).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug[:50] or "artifact"


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Artifact:
    """Something a Worker produced and a Reviewer must approve."""

    title: str
    kind: str  # "code" | "budget" | "spec"
    content: str
    author: str = ""
    version: int = 1
    status: str = "draft"  # draft | approved | needs-human-review

    def key(self) -> str:
        return slugify(self.title)


@dataclass
class Criterion:
    """One acceptance criterion: a name, a description, and a rule key."""

    name: str
    description: str
    rule: str


@dataclass
class Verdict:
    passed: bool
    critique: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    criteria_results: list[dict] = field(default_factory=list)  # {"criterion", "passed", "note"}


@dataclass
class LoopResult:
    artifact: Artifact
    verdict: Verdict
    iterations: int
    status: str  # "approved" | "needs-human-review"
    history: list[dict] = field(default_factory=list)  # per-iteration verdicts
    artifact_path: Path | None = None  # set by run_workflow() on approval


# ---------------------------------------------------------------------------
# Acceptance criteria (concrete, checkable)
# ---------------------------------------------------------------------------

CRITERIA: dict[str, list[Criterion]] = {
    "code": [
        Criterion("has_tests", "The artifact mentions tests (a test plan or test cases).", "has_tests"),
        Criterion("no_secrets", "No secrets, API keys or passwords are embedded in the code.", "no_secrets"),
        Criterion("readable", "The artifact is substantial and structured (headings, code or comments).", "readable"),
    ],
    "budget": [
        Criterion("totals_add_up", "The stated Total equals the sum of the listed line items.", "totals_add_up"),
        Criterion("within_limit", "The total is within the stated budget limit, if one is given.", "within_limit"),
        Criterion("sources_cited", "Costs name a source, owner or basis (not just bare numbers).", "sources_cited"),
    ],
    "spec": [
        Criterion("clear", "The spec is substantial and has a clear structure (headings / sections).", "clear"),
        Criterion("measurable", "Success is measurable: it names numbers, metrics or acceptance criteria.", "measurable"),
        Criterion("in_scope", "The spec states what is in scope (and what is out of scope).", "in_scope"),
    ],
}


def criteria_for(kind: str) -> list[Criterion]:
    """Acceptance criteria for an artifact kind. Unknown kinds use 'spec'."""
    return list(CRITERIA.get(kind, CRITERIA["spec"]))


# ---------------------------------------------------------------------------
# Deterministic rule checks
# ---------------------------------------------------------------------------

_SECRET_RE = re.compile(r"(sk-[A-Za-z0-9]{8,}|api[_-]?key\s*=\s*['\"][^'\"]{8,}|password\s*=\s*['\"][^'\"]+)")  # noqa: S105


def _check_code(content: str, criterion: Criterion) -> tuple[bool, str]:
    if criterion.rule == "has_tests":
        ok = bool(re.search(r"\btests?\b", content, re.IGNORECASE))
        return ok, "mentions tests" if ok else "no tests mentioned"
    if criterion.rule == "no_secrets":
        ok = _SECRET_RE.search(content) is None
        return ok, "no secrets found" if ok else "possible secret embedded in the content"
    if criterion.rule == "readable":
        ok = len(content) > 80 and ("#" in content or "##" in content or "def " in content)
        return ok, "structured and substantial" if ok else "too short or unstructured"
    return True, ""


def _line_amounts(content: str) -> list[float]:
    amounts: list[float] = []
    for line in content.splitlines():
        lowered = line.lower()
        if "total" in lowered or "limit" in lowered:
            continue
        match = re.search(r"\$\s*([0-9][0-9,]*(?:\.[0-9]+)?)", line)
        if match:
            amounts.append(float(match.group(1).replace(",", "")))
    return amounts


def _stated_total(content: str) -> float | None:
    match = re.search(r"total[^0-9$]*\$\s*([0-9][0-9,]*(?:\.[0-9]+)?)", content, re.IGNORECASE)
    return float(match.group(1).replace(",", "")) if match else None


def _check_budget(content: str, criterion: Criterion) -> tuple[bool, str]:
    if criterion.rule == "totals_add_up":
        total, amounts = _stated_total(content), _line_amounts(content)
        if total is None or not amounts:
            return False, "no parseable Total or line items found"
        ok = abs(sum(amounts) - total) < 0.01
        return ok, f"line items sum to ${sum(amounts):.2f}, stated Total is ${total:.2f}"
    if criterion.rule == "within_limit":
        limit_match = re.search(r"(?:limit|cap|budget limit)[^0-9$]*\$\s*([0-9][0-9,]*)", content, re.IGNORECASE)
        total = _stated_total(content)
        if limit_match is None or total is None:
            return True, "no limit stated, so nothing to exceed"
        limit = float(limit_match.group(1).replace(",", ""))
        return total <= limit, f"total ${total:.2f} vs limit ${limit:.2f}"
    if criterion.rule == "sources_cited":
        ok = bool(re.search(r"(source|owner|basis|estimate|quote|vendor)", content, re.IGNORECASE))
        return ok, "costs cite a source/owner" if ok else "costs do not cite any source or owner"
    return True, ""


def _check_spec(content: str, criterion: Criterion) -> tuple[bool, str]:
    if criterion.rule == "clear":
        ok = len(content) > 100 and ("#" in content or ":" in content)
        return ok, "substantial and structured" if ok else "too short or unstructured"
    if criterion.rule == "measurable":
        ok = bool(re.search(r"(\d+\s*%|\d+\s*(users|sign-ups|days|weeks|minutes)|acceptance criteria|metric)", content, re.IGNORECASE))
        return ok, "names measurable success criteria" if ok else "no measurable success criteria"
    if criterion.rule == "in_scope":
        ok = "scope" in content.lower()
        return ok, "states scope" if ok else "does not state scope"
    return True, ""


_RULE_CHECKERS = {"code": _check_code, "budget": _check_budget, "spec": _check_spec}


# ---------------------------------------------------------------------------
# Reviewer
# ---------------------------------------------------------------------------

class Reviewer:
    """A reviewer agent plus its acceptance criteria."""

    def __init__(self, agent, kind: str = "spec"):
        self.agent = agent
        self.kind = kind
        self.criteria = criteria_for(kind)

    def evaluate(self, artifact: Artifact, provider=None) -> Verdict:
        """Evaluate an artifact: deterministic rule checks + agent critique."""
        checker = _RULE_CHECKERS.get(artifact.kind, _check_spec)
        results: list[dict] = []
        critique: list[str] = []
        suggestions: list[str] = []
        for criterion in self.criteria:
            passed, note = checker(artifact.content, criterion)
            results.append({"criterion": criterion.name, "passed": passed, "note": note})
            if not passed:
                critique.append(f"Failed '{criterion.name}': {criterion.description} ({note}).")
                suggestions.append(f"Fix '{criterion.name}': {criterion.description}")
        if provider is not None:
            try:
                reply = self.agent.respond(
                    provider,
                    f"Review this {artifact.kind} artifact titled '{artifact.title}'.\n"
                    f"Content:\n{artifact.content[:2000]}\n"
                    "Give one short critique sentence.",
                )
                if reply and not critique:
                    critique.append(f"Reviewer note: {reply}")
                elif reply:
                    critique.append(f"Reviewer note: {reply}")
            except Exception:  # noqa: BLE001 - a provider failure must not break review
                pass
        return Verdict(passed=all(r["passed"] for r in results),
                       critique=critique, suggestions=suggestions, criteria_results=results)


# ---------------------------------------------------------------------------
# The approval loop
# ---------------------------------------------------------------------------

def _mock_improve(artifact: Artifact, feedback: list[str]) -> Artifact:
    """Deterministically improve a mock artifact from reviewer feedback.

    Used by the demo / Mock provider so Fail -> retry -> Pass is
    reproducible: each piece of feedback adds the missing piece.
    """
    content = artifact.content
    joined = " ".join(feedback).lower()
    if "has_tests" in joined and "test" not in content.lower():
        content += "\n\n## Tests\n- Unit tests added: test_totals_add_up, test_no_secrets, test_readable_structure.\n- Run with: python -m unittest discover -s tests -v\n"
    if "totals_add_up" in joined:
        amounts = _line_amounts(content)
        if amounts:
            total = sum(amounts)
            if re.search(r"total[^0-9$]*\$\s*[0-9]", content, re.IGNORECASE):
                content = re.sub(r"(total[^0-9$]*\$)\s*[0-9][0-9,]*(\.[0-9]+)?",
                                 lambda m: f"{m.group(1)}{total:,.0f}", content,
                                 count=1, flags=re.IGNORECASE)
            else:
                content += f"\nTotal: ${total:,.0f}\n"
    if "sources_cited" in joined and "source" not in content.lower():
        content += "\nSources: vendor quotes and internal estimates (owner: Finance).\n"
    if "measurable" in joined and "metric" not in content.lower():
        content += "\nSuccess metrics: activation above 40%, week-2 retention above 25%, 1,000 sign-ups in 30 days.\n"
    if "in_scope" in joined and "scope" not in content.lower():
        content += "\nScope: in scope is the core launch; out of scope is sharing and sync (v2).\n"
    if "clear" in joined:
        content = "## Overview\n" + content if not content.startswith("#") else content
    if "no_secrets" in joined:
        content = _SECRET_RE.sub("[REDACTED]", content)
    return Artifact(title=artifact.title, kind=artifact.kind, content=content,
                    author=artifact.author, version=artifact.version + 1, status="draft")


class ApprovalLoop:
    """Run the Worker -> Reviewer loop for one artifact."""

    def __init__(self, worker, reviewer: Reviewer, blackboard: Blackboard | None = None,
                 max_iterations: int = MAX_ITERATIONS):
        self.worker = worker
        self.reviewer = reviewer
        self.blackboard = blackboard
        self.max_iterations = max(1, max_iterations)

    def run(self, artifact: Artifact, improve=None, provider=None) -> LoopResult:
        """Run the loop. ``improve`` is ``fn(artifact, feedback) -> Artifact``.

        When ``improve`` is None, the Mock-style deterministic improver
        (:func:`_mock_improve`) is used; real LLM workers should pass a
        function that asks the provider to revise the artifact.
        """
        improve = improve or _mock_improve
        current = artifact
        history: list[dict] = []
        verdict = None
        for iteration in range(1, self.max_iterations + 1):
            verdict = self.reviewer.evaluate(current, provider=provider)
            history.append({
                "iteration": iteration,
                "version": current.version,
                "passed": verdict.passed,
                "critique": list(verdict.critique),
                "suggestions": list(verdict.suggestions),
                "criteria": list(verdict.criteria_results),
            })
            if verdict.passed:
                current.status = "approved"
                if self.blackboard is not None:
                    self.blackboard.put_artifact(
                        current.key(), current.content,
                        metadata={"title": current.title, "kind": current.kind,
                                  "author": current.author, "version": current.version},
                        status="approved",
                    )
                    self.blackboard.post(current.author or self.worker.name, "decisions",
                                         f"approved:{current.key()}",
                                         f"Approved '{current.title}' (v{current.version}) after {iteration} iteration(s).")
                return LoopResult(artifact=current, verdict=verdict, iterations=iteration,
                                  status="approved", history=history)
            if iteration < self.max_iterations:
                feedback = verdict.critique + verdict.suggestions
                current = improve(current, feedback)
        current.status = "needs-human-review"
        return LoopResult(artifact=current, verdict=verdict, iterations=self.max_iterations,
                          status="needs-human-review", history=history)


# ---------------------------------------------------------------------------
# End-to-end helper used by the CLI
# ---------------------------------------------------------------------------

def _draft_artifact(company, task: str, kind: str, title: str, worker) -> Artifact:
    """Ask the worker agent to draft an artifact (mock-aware, deterministic)."""
    prompt = (
        f"Task: {task}\nKind: {kind}\nTitle: {title}\n"
        "Draft this artifact as Markdown. Be concrete and complete: "
        "for a budget include line items with $ amounts and a Total line; "
        "for code include a code block and a Tests section; "
        "for a spec include headings, Scope, and measurable success criteria."
    )
    text = worker.respond(company.provider, prompt)
    # The mock provider returns role prose, not a ready artifact. Build a
    # structured draft from it so the loop has something checkable.
    content = _structured_draft(task, kind, title, text)
    return Artifact(title=title, kind=kind, content=content, author=worker.name)


def _structured_draft(task: str, kind: str, title: str, worker_text: str) -> str:
    if kind == "budget":
        return (
            f"# {title}\n\n{worker_text}\n\n## Line items (source: vendor quotes, owner: Finance)\n"
            "- Hosting: $120\n- Marketing test: $350\n- Tools: $80\n\nTotal: $550\n\n"
            "Budget limit: $2000\n"
        )
    if kind == "code":
        return (
            f"# {title}\n\n{worker_text}\n\n```python\ndef launch_checklist():\n    return [\"scope\", \"build\", \"test\", \"launch\"]\n```\n\n"
            "## Tests\n- Unit tests added: test_launch_checklist returns the four phases.\n"
            "- Run with: python -m unittest discover -s tests -v\n"
        )
    return (
        f"# {title}\n\n## Overview\n{worker_text}\n\n"
        "## Scope\nIn scope: the core launch. Out of scope: sharing and sync (v2).\n\n"
        "## Success criteria\n- Activation above 40% and week-2 retention above 25%.\n"
        "- 1,000 sign-ups in the first 30 days.\n"
        "- 5 out of 5 test users complete the core task without help.\n"
    )


def run_workflow(company, task: str, worker_key: str = "software_engineer",
                 reviewer_key: str = "data_analyst", kind: str = "spec",
                 title: str | None = None, blackboard: Blackboard | None = None,
                 workspace: str | Path = "workspace", max_iterations: int = MAX_ITERATIONS) -> LoopResult:
    """Run a full approval loop end-to-end and save the approved artifact.

    Returns the :class:`LoopResult`. On approval the artifact is written
    to ``workspace/<slug>.md`` and committed to the blackboard.
    """
    worker = company.get(worker_key)
    reviewer_agent = company.get(reviewer_key)
    board = blackboard or company.blackboard
    artifact_title = title or task
    artifact = _draft_artifact(company, task, kind, artifact_title, worker)
    reviewer = Reviewer(reviewer_agent, kind=kind)
    loop = ApprovalLoop(worker, reviewer, blackboard=board, max_iterations=max_iterations)
    result = loop.run(artifact, provider=company.provider)
    if result.status == "approved":
        out_dir = Path(workspace)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{result.artifact.key()}.md"
        path.write_text(result.artifact.content, encoding="utf-8")
        result.artifact_path = path
    return result

# Example: approval loop — Fail, retry, Pass

Not every artifact passes on the first try. This example shows the
loop doing its job: a code artifact is rejected, the Worker revises
it from the critique, and it passes on the second iteration.

Worker: Kai (Software Engineer) — Reviewer: Iris (Data Analyst) —
Kind: code — Acceptance criteria: has_tests, no_secrets, readable.

## Iteration 1 — FAIL

Worker's first draft:

```python
# Launch checklist
def f():
    return 1
```

Review verdict:

```
Iteration 1 (v1): FAIL
  ✗ has_tests: no tests mentioned
  ✓ no_secrets: no secrets found
  ✗ readable: too short or unstructured
  - Fix 'has_tests': The artifact mentions tests (a test plan or test cases).
  - Fix 'readable': The artifact is substantial and structured (headings, code or comments).
```

The artifact goes back to Kai with that feedback.

## Iteration 2 — PASS

Kai adds the missing Tests section:

```python
# Launch checklist
def f():
    return 1


## Tests
- Unit tests added: test_totals_add_up, test_no_secrets, test_readable_structure.
- Run with: python -m unittest discover -s tests -v
```

Review verdict:

```
Iteration 2 (v2): PASS
  ✓ has_tests: mentions tests
  ✓ no_secrets: no secrets found
  ✓ readable: structured and substantial
```

```
Workflow result: approved after 2 iteration(s)
Approved artifact: Launch checklist (v2)
Committed to blackboard as: launch-checklist
```

## What if it never passes?

If an artifact is still rejected after 3 iterations, the loop stops
and marks it `needs-human-review` — it is **not** committed to the
blackboard, and a human has to decide. You can reproduce that case
with an improver that never fixes anything (see
`tests/test_workflow.py::TestApprovalLoop::test_fail_three_times_needs_human_review`).

## Try it yourself

```bash
# Budget, approved in 1 iteration (Nora proposes, Ava reviews)
python main.py workflow --task "Write a launch budget" --kind budget \
  --title "Launch budget" --worker finance_officer --reviewer ceo

# Spec, approved in 1 iteration (Lena proposes, Iris reviews)
python main.py artifact --kind spec --title "Launch spec" \
  --task "Write the launch spec" --worker product_manager --reviewer data_analyst

# Code, approved in 1 iteration (Kai proposes, Iris reviews)
python main.py artifact --kind code --title "Launch checklist" \
  --task "Write the launch checklist code"
```

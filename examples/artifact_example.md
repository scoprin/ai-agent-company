# Example: approved artifact — Launch budget

This is a real artifact produced by the approval loop in demo mode
(no API key). It shows what an approved artifact looks like, and the
review trail that approved it.

Generate it yourself with:

```bash
python main.py workflow --task "Write a launch budget" --kind budget \
  --title "Launch budget" --worker finance_officer --reviewer ceo
```

The approved artifact is saved to `workspace/launch-budget.md` and
committed to the blackboard as `launch-budget`
(`workspace/blackboard.json`).

## Approved artifact: Launch budget (v1)

Worker: Nora (Finance Officer) — Reviewer: Ava (CEO) — Kind: budget

```markdown
# Launch budget

For 'Write a launch budget', the numbers first. A small launch should
cost little: mostly engineering time, plus hosting and a modest
marketing test. I would set a hard budget cap for the first 3 months
and a break-even target: we need enough paying users to cover hosting
and support before we scale spend.

## Line items (source: vendor quotes, owner: Finance)
- Hosting: $120
- Marketing test: $350
- Tools: $80

Total: $550

Budget limit: $2000
```

## Review trail

```
Workflow result: approved after 1 iteration(s)
  Iteration 1 (v1): PASS
    ✓ totals_add_up: line items sum to $550.00, stated Total is $550.00
    ✓ within_limit: total $550.00 vs limit $2000.00
    ✓ sources_cited: costs cite a source/owner

Approved artifact: Launch budget (v1)
Saved to: workspace/launch-budget.md
Committed to blackboard as: launch-budget
```

## Deliverables summary (from the blackboard)

```
Deliverables summary:
Approved artifacts:
  - Launch budget [launch-budget] — approved
Decisions:
  - Nora: Approved 'Launch budget' (v1) after 1 iteration(s).
```

## Why it passed

* **totals_add_up** — the line items ($120 + $350 + $80) sum to the
  stated Total of $550.
* **within_limit** — $550 is under the stated budget limit of $2000.
* **sources_cited** — every line item names a source ("vendor
  quotes") and an owner ("Finance").

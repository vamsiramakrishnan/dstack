# Test the reviewers

A loop that ends clean shows that the reviewers stopped finding things. It does not show that they would have found a fault. Once a still has a merged round, you can check that on the still itself.

```bash
python3 scripts/dstack_cli.py review bench-plant <project> --out <folder>
# For each id in "to_review": run its "pack_argv" from manifest.json, start the reviewers, save the replies,
# then: python3 scripts/dstack_cli.py review merge <project> --target <id>
python3 scripts/dstack_cli.py review bench-score <project> --manifest <folder>/manifest.json
```

- `bench-plant` copies the last reviewed render and plants one defect in each copy: a required text hidden, a required text made faint, a required object hidden, a stray line of text, a stray shape. One copy is left unchanged. It runs the measured gate on each copy and writes `manifest.json`, which says what was planted where. A required item that shares its cells with a neighbour is skipped, and the result says so.
- Each copy is reviewed as an ordinary first round under its own target (`p1`, `p2`, ...). A packet does not say the still was altered. Do not show a reviewer the manifest or the bench folder.
- `bench-score` gives each defect one state: `caught` (the gate refused the copy, or a finding of an expected class is at the place), `near` (some other finding is at the place), `missed`, or `not_run`. The unchanged copy is `clear` or a `false_alarm`. Exit 0 only when nothing is missed or not run and the unchanged copy is clear.

A catch covers only what this tool can draw. It says nothing about faults of composition or taste.

The loop itself is described in [Review loop](review-loop.md). `<folder>` must be empty: a bench is planted once.

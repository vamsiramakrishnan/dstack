# Design outcomes pilot

Compare stock Antigravity, a pinned dstack release and a candidate dstack commit on the same four design briefs. The pilot measures whether art directors prefer the result, viewers can use it and an edit preserves the brief's facts. The harness prepares packets and scores observations locally. It makes zero model or network calls. Python 3.12 and Pillow are sufficient.

## Freeze the comparison

From the repository root, copy the example protocol, enter the exact installed host and browser builds, Google model IDs, two Git commit SHAs and the same spending, elapsed-time and turn caps for all arms. The example limits are illustrative. Pin the same accounts/entitlements, model settings, region, screen size, device scale, fonts and capture point. List any auxiliary media model in the protocol for every arm. Keep the model temperature, available tools/assets, investigator help and retry policy identical. Disable unrelated skills in all three environments. Install only the named commit's dstack suite in each dstack arm. Both revisions need the same sibling-skill installation procedure.

```sh
cp benchmarks/design-outcomes/protocol.example.json /tmp/design-protocol.json
# Edit the protocol pins and study caps first.
python -B benchmarks/design-outcomes/benchmark.py init /tmp/design-study --protocol /tmp/design-protocol.json
```

`plan.json` freezes the briefs, protocol and private randomization seed. `runs.json` contains the randomized execution order. Give each operator only the initial brief in a separate clean session. Reserve the correction until the first version is built and captured. Withhold the task answer, preference rubric and protected-check sheet from all generators. Apply the identical correction once and capture the final state as specified. Use the exact two captures, including a poor first version. No cross-condition assets or cherry-picking. Keep the full cost and elapsed time for retries. Report repeated generation as a new study with a fresh plan.

## Record each attempt

In each row of `runs.json`, change `status` to `complete` or `failed`. For completed runs provide study-relative paths to two opaque, same-size PNG screenshots, the runnable artifact entry point and private evidence. For failed runs record the reason, the evidence and costs actually incurred. Retain immutable local copies of linked assets with each running artifact. The pack stores SHA-256 for submitted files. Include a recursive manifest for multi-file builds in private evidence.

Record elapsed minutes, direct human minutes, API or metered spend in USD and consumed agent turns under the same accounting definition. Use numeric zero for measured zero. Include all operator corrections and retries. A separate sponsor reviews the revised work without condition identifiers and records `accepted`. Mark each protected check `pass`, `fail` or `unverified` and keep the supporting observation or machine output in the evidence file. An inaccessible asset, hidden control, missed numeric fact or failed keyboard path belongs in that evidence. Show unknown costs separately while collecting them; the final pack requires numeric costs for every run.

```sh
python -B benchmarks/design-outcomes/benchmark.py pack /tmp/design-study
```

Packing requires a final row for all twelve attempts. It creates one sealed snapshot under `pack/`. A build over any cap counts as a failed arm in its paired comparison. Production artifacts, original captures, paths, traces, the answer key and budget logs stay private. Re-encoding discards PNG metadata, profiles and trailing bytes. Inspect the rendered captures for visible author or arm identifiers before packing. Generate all captures using the same colour profile. The design's own appearance may still identify its origin to a familiar reviewer.

Keep the original files at their study-relative paths through scoring. The report rechecks the packed SHA-256 digests for every submitted file, including failed attempts. It also checks the blinded captures, comparison pages and viewer questions. Only the ballot and viewer response files should change. Restore the original files if scoring reports a mismatch. Older packs lack hashes of the blinded material and report `stimuli_verified: false`. The private key is the trusted record. The checks detect file drift, so keep an independent copy of that key.

## Collect blinded observations

Assign six independent directors to slots R1–R6. Give each only their own `pack/public/directors/R*/` directory. Follow the randomized ticket order in that director's `ballot.json`. Open each ticket's `index.html`, inspect the first and revised captures at full size, choose `X`, `Y` or `TIE` and record one concrete observation. Return the completed ballot to its original location. Three directors judge each candidate/control pairing. Each director sees a given brief once. Each pairing counterbalances left/right placement 2–1 or 1–2 and rotates who sees which comparison. Directors evaluate visuals. A separate user trial evaluates the interaction.

Assign representative viewers to opaque tickets in randomized order (sort the random ticket IDs). Each participant sees a given brief once, including across arms. Give each participant only their `pack/public/viewers/<ticket>/task.json`. The coordinator looks up the ticket in private `pack/key.json` and launches the corresponding revised artifact in an identical kiosk/browser environment at a neutral origin with the URL bar and developer tools hidden. Do not give participants the source files or key. Record the chosen answer verbatim, a pseudonymous participant ID, elapsed seconds and the study-relative observation file in private `pack/viewer-responses.json`. Use `NO_ANSWER` for an observed timeout or abstention. Leave an uncollected ticket unchanged. A screenshot of the starting state cannot substitute for operating an interactive artifact.

## Score and interpret

```sh
python -B benchmarks/design-outcomes/benchmark.py report /tmp/design-study > /tmp/design-study/report.json
python -B -m unittest discover -s benchmarks/design-outcomes/tests -v
```

Each contrast gets one verdict per brief. Two of three director votes for a design win the brief. Other complete splits tie. Missing ballots stay pending. The report calls out runs lost to a failure/cap and cases where both arms failed separately from preference votes. It retains individual case counts, raw resource consumption, observed task accuracy, response times, missing observations and protected-check failures. `verified_accepts` requires sponsor acceptance, eligibility and every protected check passing. Cost and human minutes per verified acceptance include spending on **every** attempt in that arm.

Four purposively selected briefs support descriptive results. Do not calculate population-level confidence or generalize a multiplier from these tickets. Publish the denominator for preferences and observed tasks separately and preserve failed builds in the attempt count. For a confirmatory study, collect held-out briefs from intended users, preregister a practical improvement threshold and sample size, randomize independent runs, and estimate paired uncertainty by resampling briefs. Multiple raters, frames or repeated generations of one brief share the same unit of inference.

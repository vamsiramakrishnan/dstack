# Review loop

You made the render, so you know what it is meant to show and cannot see it as new. The review loop hands it to reviewers with no history, turns their answers into findings, makes you decide each finding, and stops on a stated rule.

dstack never starts a reviewer. It measures, builds a folder per reviewer, checks the replies and keeps the state. You render, start the reviewers, save their replies, apply fixes and ask the user.

## Shortest path

```bash
python3 scripts/dstack_cli.py review status <project>            # read "state" and "next"
python3 scripts/dstack_cli.py review pack <project> <render>     # measures; opens a round of five packets
# Start one new reviewer per packet with the "spawn" line and that packet's "prompt" path.
# Save each reply, unchanged, to that packet's "reply" path.
python3 scripts/dstack_cli.py review merge <project>             # exit 1: retry the listed packets once, then add --final
# Read report.md. Write decisions.json: fix, keep or ask for each finding.
python3 scripts/dstack_cli.py review resolve <project> --decisions decisions.json
python3 scripts/dstack_cli.py review status <project>            # repeat from pack until CONVERGED or ASK
```

Every verb prints one JSON object. Read `state` in it and do what the [states table](#states) says. The exit code cannot tell "continue" from "ask the user".

The project needs an approved spec first ([Project spec](project-spec.md)). A loop reviews one still. For a second still or another size, add `--target <name>` to every verb; each target is its own loop.

## The verbs

All verbs take `<project>` and `--target NAME` (default `main`). Exit codes:

- `pack`, `merge`, `resolve`: 0 when the step worked, 1 when a check failed or the step must wait, 2 on an input or integrity error, with `{"ok": false, "error": "..."}` on stderr. A step the state never takes is exit 2.
- `status`: 0 only at `CONVERGED`, else 1, also for `INTEGRITY`.
- A misspelt flag prints usage text, not JSON.

`pack`, `merge`, `resolve` and `status` always print `state`, `reasons`, `round`, `dir` (the loop folder), `log_head` and `next`. `reasons` is the list behind an `ASK`. `reason` is a code from a refused `pack` and a sentence from `status`. `next.argv` is the argument list for the next call of `dstack_cli.py`, or null while the user must answer. Put your own path where it holds `<render>` or `<decisions.json>`. `next.needs_render` is true when the next pack needs a new render.

### `review pack <project> <render>`

- `--scene S1`: the scene row of `<project>/design.md` this render shows. Default: the `S<digits>` in the file name, or the spec's only scene.
- `--cap N`: rounds before the loop asks the user, 2 to 10, default 5.
- `--packet-root DIR`: where the packet folders are built. Default: `<project>/.essay/reviews/.packets/<hash>/`.

The first pack stores these three. Leave them out later; a different value is exit 2.

Exit 0 prints five `packets` (each with `pid`, `lens`, `instance`, `prompt`, `reply`, `schema`), the `spawn` line, `gate`, `warnings`, `instruction_files` and `spec_read`. Packing the same render on an open round prints the same packets, with `created` false, and builds a lost packet folder again.

Exit 1 prints `reason` and `detail`:

| reason | meaning | do |
|---|---|---|
| `FIX_MEASURED` | A Tier 0 check (the basic checks of `pixel-audit`) or a measured rule failed; `tier0` and `failures` give value and bound. No round, no reviewer. | Change the render until they pass. Pack again. |
| `NO_CHANGE` | The last round has a fix, but this is the same image. | Apply the fixes, render, pack. |
| `SPEC_NOT_APPROVED` | The spec has errors or an unapproved file (`open_items`). | Finish the spec with the user. |
| `SPEC_CHANGED` | The spec differs from the last round's; `spec_change` shows old and new. | Show the user; record their answer ([Stops](#stops)). |
| `ROUND_OPEN`, `RESOLVE`, `ASK`, `CONVERGED`, `ACCEPTED`, `HALTED` | A round is open on another render, or the loop is in that state. | Follow the states table. Remove any file listed in `packet_problems`. |

Exit 2 with `PACKET_LEAK`: the packet folder's path would tell a reviewer something (a word of the required text, the name of a model or its maker, a folder name that reads as a sentence). Nothing was recorded. Pack again with `--packet-root <a folder outside the project without it>`.

### `review merge <project>`

Checks the open round's saved replies. With all five valid it writes `findings.json` and `report.md` in the round folder and prints their paths, `counts`, `blocking` and `clean`. Exit 0 means merged, not clean; read `clean`.

When a reply is missing or invalid it writes nothing and exits 1 with `not_run`: the packets to retry, each with `prompt`, `reply` and an `error`. Start one new reviewer for each, save the reply, then run `review merge <project> --final`, which records a reviewer that still has no valid reply as not run. `--final` is not taken while no reply at all is saved. Unsure whether you retried? Retry again.

A lens is one kind of reviewer: `cold`, `structure` or `brief`. A reviewer that did not run never counts as one with nothing to report. The cold lens needs two of its three replies; the others need their one. If a lens did not run, the round is not clean.

### `review resolve <project>`

`--decisions FILE` records your decision on each finding ([the decisions file](#the-decisions-file)). `--answer KIND --user-words "<their words>"` records the user's answer to a stop ([Stops](#stops)).

### `review status <project>`

Reads only. It prints the state, `reason`, `wait_for_user`, and what the state needs: `pending` (packets with no reply), `undecided` (blocking findings), `questions`, `fixes`, `failures`, `tier0`, `spec_change`, the `findings` and `report` paths, `reviewers_started` (packets plus retries per round) and `human_gate`. `log_torn`: the last log line was cut off and is ignored; run its step again.

Pass `--after <log_head>` with the `log_head` you last saw: a log cut or rewritten since then is `INTEGRITY`.

`stale_render` and `stale_spec` are true when the render's pixels or the spec changed after the last pack (a file saved again with the same content is no change). At `CONVERGED` either one turns the state back to `PACK`; convergence then needs two clean rounds on the new image.

`review spec` is under [Review the spec before approval](#review-the-spec-before-approval).

## States

| state | meaning | what you do |
|---|---|---|
| `NO_LOOP` | Nothing is packed for this target. | `review pack` |
| `FIX_MEASURED` | The last render failed the measured gate. | Change the render until `failures` and `tier0` pass. `review pack` |
| `PACK` | Ready for the next round. | With `next.needs_render` true: apply all `fixes` as one batch, render once, pack the new file. Otherwise pack the same file again. |
| `REVIEW` | A round is open. | One new reviewer per `pending` packet. Save the replies. `review merge`. If a packet folder is missing or changed, pack the same render again. |
| `RESOLVE` | The round is merged. | Read the report. Write the decisions file. `review resolve --decisions` |
| `ASK` | The loop waits for the user; `reasons` says why. | See [Stops](#stops). |
| `CONVERGED` | Two clean rounds in a row on one image and one spec. | See [At CONVERGED](#at-converged). Stop. |
| `ACCEPTED`, `HALTED` | The user ended the loop. | Report the state and the round count. Stop. Neither means passed. |
| `INTEGRITY` | A file or the log does not match the record. | Tell the user. Stop. See [Stops](#stops). |

A round is **clean** when every lens ran and it has no blocking finding. That is decided at merge and never changes: fixing or keeping its findings does not make a round clean. So the fewest rounds that can converge is two, on the same render, each with new reviewers. A new render restarts the pair, so fix nits together with the last blocking fixes, or leave them.

## Reviewers

A round has five reviewers: three `cold` readers who see only the image, one `structure` reader who also sees the declared break, and one `brief` reader who holds the brief and locates what it asks for. Each gets a packet folder with `prompt.md`, the image and a copy with a labelled 8 by 8 grid. Places are grid cells, such as `C2` or `C2:E4`. Reviewers report what they see; they neither grade nor propose. `review merge` derives findings and severity from a fixed table.

Rules for every harness:

1. Start one **new** reviewer per packet, every round. Never resume, fork or message an earlier one.
2. The reviewer's whole prompt is the `spawn` line with `<prompt>` replaced by the packet's `prompt` path. Add nothing: no summary, no hint, no word on what changed.
3. Give reviewers read-only tools that can open images.
4. Save the reviewer's reply byte for byte; never edit a reply file. The reply is one JSON object (one code fence around it is accepted) and goes to the packet's `reply` path. If your harness can force structured output, pass the packet's `schema` and save the returned object as JSON.
5. Start reviewers in parallel only within one round. The context that runs the verbs starts them; they start no one.
6. Never write a reply yourself, and put nothing into a packet folder.
7. At `ASK` and `CONVERGED`, change nothing more. Show the user the report path and `human_gate`, and ask one question, alone in its turn.
8. Keep the brief, the direction, the intent rows and review results out of `AGENTS.md`, `GEMINI.md` and `CLAUDE.md`: some hosts hand those to new subagents. `instruction_files` lists the ones found and whether they mention an intent row; tell the user.
9. Fix what a finding points at. A label, caption or decoration added to quiet a reviewer is not a fix.

A reply with the wrong packet id or code is recorded as not run. The code is drawn into the grid image: a reviewer that could not see it cannot give it.

## The loop on each harness

### Claude Code, Agent tool

The main session is the author and runs the verbs. Follow the states table; call `review status <project> --after <log_head>` after each step. In state `REVIEW`:

- In ONE message, make one Agent call per `pending` entry: `subagent_type` is `general-purpose`, the prompt is the `spawn` line with the entry's `prompt` path.
- Write each returned text unchanged to the entry's `reply`. Run `review merge`.
- On exit 1, make one new Agent call per `not_run` entry, save those replies, run `review merge --final`.

If the user follows along, show the report path after every `RESOLVE` and ask before the next pack. If they asked, in their own words, for the loop to run on its own, run to the cap, but stop at every `ASK`.

### Claude Code, Workflow script

A Workflow script cannot run a shell or write files, so each verb is one agent call that runs the command and returns its output. One run covers one round's review; deciding, fixing and rendering stay with the author:

```
run(argv)    = agent("Run: python3 scripts/dstack_cli.py " + argv + ". Return only the exit code and the JSON it printed (on exit 2: stderr).")
review(list) = parallel(for e in list: agent(spawn line with e.prompt))    # new agents, read-only
               for each reply t: agent("Write exactly this text to " + e.reply + ". Change no character.\n" + t)

s = run("review status P");  if s.state != "REVIEW": return s
review(s.pending)
m = run("review merge P")
if m.exit == 2: return m
if m.exit == 1: review(m.not_run); run("review merge P --final")
return run("review status P")
```

### Antigravity

The root agent is the author and runs the verbs. Define one subagent with `define_subagent`: `enable_write_tools`, `enable_mcp_tools` and `enable_subagent_tools` all false, system prompt "Read the file you are given and do what it says." In state `REVIEW`, start one `invoke_subagent` per pending packet in one flat batch, each with the spawn line; the reviewer opens images with `view_file`. The root writes each reply unchanged to its `reply` path and runs `review merge` as above. Ask the user through `ask_question`, alone in its turn. Plugin subagents cannot start others; the root starts the reviewers.

### Plain shell loop

`REVIEWER` is any command that takes the spawn line as its one argument, starts a new agent session that reads files and opens images but writes none, and prints its final message. Start in the skill folder; the loop works in a temporary one. Needs `jq`.

```bash
CLI="python3 $PWD/scripts/dstack_cli.py"; P=/abs/project; R=/abs/out/poster-S1.png; cd "$(mktemp -d)"
reviewers() {
  jq -r ".$1[] | [.prompt, .reply] | @tsv" "$2" | while IFS="$(printf '\t')" read -r prompt reply; do
    $REVIEWER "Read the file $prompt and do what it says. Reply with the JSON object it asks for and nothing else." \
      < /dev/null > "$reply"
  done
}
while :; do
  $CLI review status "$P" > s.json; [ $? -eq 2 ] && exit 2
  case "$(jq -r .state s.json)" in
    NO_LOOP|PACK|FIX_MEASURED)
      if [ "$(jq -r .next.needs_render s.json)" = true ]; then
        jq '{fixes, failures, tier0}' s.json; read -r -p "Apply these as one batch, render to $R, then Enter " _
      fi
      $CLI review pack "$P" "$R" > p.json; [ $? -eq 2 ] && exit 2
      case "$(jq -r '.reason // ""' p.json)" in
        ""|FIX_MEASURED|NO_CHANGE) ;;
        *) jq '{reason, detail}' p.json; break ;;
      esac ;;
    REVIEW)
      reviewers pending s.json
      $CLI review merge "$P" > m.json; code=$?; [ $code -eq 2 ] && exit 2
      [ $code -eq 1 ] && { reviewers not_run m.json; $CLI review merge "$P" --final > m.json || exit; } ;;
    RESOLVE)
      read -r -p "Read $(jq -r .report s.json), write $PWD/decisions.json, then Enter " _
      $CLI review resolve "$P" --decisions decisions.json > r.json || jq '{detail, errors}' r.json ;;
    *) jq '{state, reasons, reason, report, human_gate}' s.json; break ;;
  esac
done
```

The loop stops wherever the user is needed; record their answer, then start it again. On `PACKET_LEAK`, run the first pack by hand with `--packet-root`; later packs remember the folder.

## Findings and the report

Each finding in `report.md` has an id such as `f2.1`, a class, cells, what the reviewers said, what the spec asks and its source replies. Severity is fixed by class; nobody can change it.

- **Blocker**: required text is wrong or missing; a required object is missing; text two readers could not read measures under 4.5:1 or is garbled or cut off.
- **Major**: the first read lands away from `intent.first`; two readers cannot say what the piece is; a declared intent item cannot be found; the motif appears somewhere with no job; a project eye rule is broken at named cells; text nobody asked for; text two readers could not read at 4.5:1 or more; two readers report a thing with no visible job or no identity; text touching text.
- **Nit**: everything else. Three kinds (an element as heavy as the first, a different heaviest element at small size, an object nobody asked for) become major when the next round reports them again.

Blockers and majors are **blocking**. Each finding has a status. `new`: first seen. `reopened`: you chose fix in an earlier round and it is back; it blocks again. `settled`: kept in an earlier round; it is listed, never blocks, and takes no decision.

One cause gives one finding: a misspelt required string is not also listed as missing and as stray text. The report also prints what is never scored: each cold reader's gist and reading order, "Counters" (faces, sizes and effects against round 1), and each eye rule as `pass`, `fail` or `not_judged` (also when the brief reader says `cannot tell`), with the findings filed under it. Measured rules and Tier 0 checks are not findings: they are the gate in `review pack` and cannot be kept.

## The decisions file

```json
{"round": 2, "purpose_match": true,
 "decisions": {
   "f2.1": {"decision": "fix", "change": "Raise the title size and move the tide line to row 7.", "cells": "A2:H7"},
   "f2.2": {"decision": "keep", "reason": "The overlap is the declared break.",
            "user_words": "Leave the overlap, that is the point."},
   "f2.3": {"decision": "ask", "question": "Should the motif appear in this still?"}}}
```

- `round`: the latest merged round.
- `purpose_match`: compare each cold reader's gist in the report with the brief. `true` when they describe the piece the brief asks for, else `false`. Required when the cold lens ran. `false` makes the round not clean and needs an entry `purpose` whose decision is `fix` or `ask`.
- `fix`: `change` says what will change, in at least 10 characters. `cells` (optional): where the pixels should change. A fix never settles a finding; the next round's reviewers do.
- `keep`: `reason` is required. `user_words`, quoted from the user, is also required for a blocker, a major, and the three nits that can become major. Never write `user_words` yourself: ask first. A keep settles the finding for all later rounds; without `user_words` it does not settle a more severe finding at the same place.
- `ask`: `question`, one sentence ending in `?`. The loop stops at `ASK` until you replace the entry.
- Every blocking finding needs an entry. Nits may be left out. A settled finding takes none.

Exit 1 lists each broken rule under `errors` with the finding id; correct the file and run again. Exit 2: not a decisions file (not JSON, the wrong round, an unknown id or decision, a `severity` key anywhere). You can replace the decisions until the next pack, but not while a spec change or a third failed render waits for the user, nor once the loop has converged or ended. The same file again is exit 0 with `changed` false.

## Stops

**`ASK`.** Show the user `reason`, the report path and `human_gate`. Ask one question. Record what they said:

| `reasons` | what happened | record |
|---|---|---|
| `question` | A decision is `ask`; see `questions`. | A new decisions file where each `ask` is now `fix` or `keep`. |
| `spec` | The spec changed; see `spec_change`. | Answer `spec-change`, or put the spec back and pack again. |
| `cap` | The round cap is reached without convergence. | `--answer continue`, `accept` or `back`. |
| `stuck` | A finding came back after two fixes, or one measured rule failed three packs running. | The same three. |
| `churn` | Fixes brought new blocking findings where the pixels changed, and no fewer block. | The same three. |

```bash
python3 scripts/dstack_cli.py review resolve <project> --answer continue --user-words "<their words>"
```

- `--user-words` quotes the user. An answer the state does not allow is exit 2.
- `continue` raises the cap to at least the current round plus `--add-rounds N` (default 2), never above 10. After three failed packs it allows three more.
- `accept` ends the loop as `ACCEPTED`: the user takes the work as it is. `back` ends it as `HALTED`: back to the direction or the spec. Both are final and also taken in `PACK` and `FIX_MEASURED`; `back` also in `REVIEW`, the way out of a round that cannot be merged. Neither is taken at `CONVERGED`. To review again, use a new `--target`.

**`FIX_MEASURED`.** The ways on: a render that passes, or a spec change the user agrees to.

**`INTEGRITY`.** A reply, a findings file, a report, a round image, a decisions file or the log no longer matches the record; `reason` names it. This loop can no longer be trusted. Tell the user. No verb repairs it. To review again, start a new loop with `--target <another name>`.

## At CONVERGED

CONVERGED means two rounds of fresh reviewers found no unsettled blocker or major in this exact image against this exact spec. It does not mean approved.

If the loop reviewed more than one image, let the user compare first and last without knowing which is which (`<loop>` is the printed `dir`, `round-NN` the last round):

```bash
python3 scripts/dstack_cli.py blind-pack <loop>/round-01/S1.png <loop>/round-NN/S1.png <out-dir> --labels first,last
```

Move `answer_key.json` out of `<out-dir>`, show `blind_sheet.jpg` and `human_gate`, and ask which the user prefers. If it is the first, the loop made the piece worse by their eye: say so and offer the first render. Acceptance is the user's. On blind pairs: [playbooks](playbooks.md) 3.2 and 3.6.

## What only the user decides

`review status` prints `human_gate` in every state. Show it to the user before you call the work done: what was kept on the user's words (with the quote and how often it came back), counts of what you kept, fixed and saw reopened, each spec file's `status`, spec changes the user agreed to, `spec_read`, reviewers completed and not run per round, rules that could not be measured, the cap and every answer that moved it, `instruction_files`, `other_targets` (the project's other loops), `stale_render` and `stale_spec`.

Only the user decides: the four intent rows, each spec approval and every threshold; whether a first-read miss changes the image or the intent; whether the piece is generic (the redraw list and effect counts are evidence, not a score); rhythm, kerning and colour differences too small to measure; who is right when readers disagree; whether to pass the cap or go back; any new rule in `<project>/taste.md` (a nit the user agrees with is proposed there); whether the last render beats the first.

## Without a way to start a fresh reviewer

Packing and the measured gate need no subagent tool; look for one at the `REVIEW` step. If you have none:

1. Do not review in your own context or write reply files.
2. Run the measured checks and report which rules passed or failed, with values; every eye rule as "not judged"; and "no fresh review was run".

   ```bash
   python3 scripts/dstack_cli.py spec check <project> <render>
   python3 scripts/dstack_cli.py pixel-audit <render>
   ```
3. Offer the manual route: `review pack`, then one new chat or command-line session per packet, with only the spawn line and that packet folder. The user saves each reply to its `reply` path, and the loop goes on.

## Review the spec before approval

Before the user approves a spec, two readers who have seen no reference and no render describe the image the three files call for.

```bash
python3 scripts/dstack_cli.py review spec <project>
```

- Exit 1, state `REVIEW`: `pending` lists two packets. Start one new reviewer for each with the `spawn` line, save each reply to its `reply` path, run the command again. An invalid reply stays in `pending` with an `error`.
- Exit 1, state `QUESTIONS`: the readings differ, or a reader had to decide something alone. `questions` lists each as `{"field", "a", "b", "ask"}`; `report` is the same as a page. Put every `ask` to the user. They edit the spec or say the point is intended. "Intended" is not recorded: `spec_read` stays `questions_open`. An edited spec gets two new readers on the next run.
- Exit 0, state `AGREED`: both describe the same image and neither had to decide anything.
- Exit 1, state `SPEC_ERRORS`: fix the listed errors first.

It keeps no log and blocks nothing: approval, the intent rows and the thresholds are the user's. `review pack` and `human_gate` repeat the result as `spec_read`: `agreed`, `questions_open` or `not_run`. On exit 2 with `PACKET_LEAK`, pass `--packet-root` as for `review pack`, on every call.

[Spec standard](spec-standard.md) says what a spec must decide and leave out. If your host lists the skill `egm-review-loop`, run it after `review spec` on each draft spec file: its `comprehension` and `implementation_readiness` reviewers, the absolute path of `references/spec-standard.md` as the standard for the second, the other two spec files as context. Findings on an intent row, a threshold or a `status` go to the user.

## Files

Everything is under `<project>/.essay/reviews/<target>/`, the `dir` of every output: `log.jsonl`, a `round-NN/` folder per round (image, replies, `findings.json`, `report.md`, `decisions.json`) and `spec-read/`. Packet folders are beside it, in `.essay/reviews/.packets/`. Change nothing there except to save a reply at its `reply` path: every verb checks the files against the log. Write your decisions file elsewhere.

## Limits

- No live trial with real reviewers has been run yet. The tests show the commands keep their rules, not that reviewers answer these prompts well.
- No command can check who wrote a reply file, whether a reviewer started without history or was restarted until its reply suited, whether `user_words` are the user's, or whether a loop folder or its log was rebuilt by hand. A harness that keeps each step's `log_head` and passes it as `--after` closes that last gap.
- A round can be clean with one cold reader missing. `human_gate.reviewers` shows it.
- Whether the PNG is what ships, and whether a pixel change answers its finding, is yours and the user's to check.
- Sentences in the approved spec, text in the render and instruction files the host adds can lead a reviewer. So can reading outside its folder.

# Review loop

You made the render, so you cannot review it. A review in the same context is not a fresh review. The review loop hands the render to reviewers that have no history with it, turns their answers into findings, makes you decide each finding, and stops on a stated rule.

dstack never starts a reviewer. It measures, builds one folder per reviewer, checks the replies and keeps the state. You render, start the reviewers, save their replies, apply fixes and ask the user.

## Shortest path

```bash
python3 scripts/dstack_cli.py review status <project>            # read "state" and "next"
python3 scripts/dstack_cli.py review pack <project> <render>     # measures; opens a round with five packets
# Start one new reviewer per packet with the "spawn" line and that packet's "prompt" path.
# Save each reply, unchanged, to that packet's "reply" path.
python3 scripts/dstack_cli.py review merge <project>             # exit 1: retry the listed packets once, then add --final
# Read report.md. Write decisions.json: fix, keep or ask for each finding.
python3 scripts/dstack_cli.py review resolve <project> --decisions decisions.json
python3 scripts/dstack_cli.py review status <project>            # repeat from pack until CONVERGED or ASK
```

Every verb prints one JSON object. Read `state` in it and do what the [states table](#states) says. The exit code alone cannot tell "continue" from "ask the user".

The project needs an approved spec first ([Project spec](project-spec.md)). The loop reviews one still. For a second still or another size, add `--target <name>` to every verb; each target is its own loop.

## The verbs

All verbs take `<project>` and `--target NAME` (default `main`). They exit 0 when the step worked, 1 when a check failed or the state refuses the verb, and 2 on a usage, input or integrity error, with `{"ok": false, "error": "..."}` on stderr.

Output of `pack`, `merge`, `resolve` and `status` always has `state`, `round`, `dir` (the loop folder), `log_head` and `next`. `next.argv` is the argument list for the next call of `dstack_cli.py`, or null when you must wait for the user. It can hold the placeholder `<render>` or `<decisions.json>`; put your own path there. `next.needs_render` is true when a new render is needed before the next pack.

### `review pack <project> <render>`

- `--scene S1`: the scene row of `<project>/design.md` this render shows. Default: the `S<digits>` in the file name, or the only scene of the spec.
- `--cap N`: rounds before the loop stops and asks the user, 2 to 10, default 5.
- `--packet-root DIR`: where the packet folders are built. Default: inside the loop folder.

These three are read on the first pack and stored. Leave them out later; a different value is exit 2.

Exit 0 prints `packets` (five entries, each with `pid`, `lens`, `instance`, `prompt`, `reply`, `schema`), the `spawn` line, `gate`, `warnings`, `instruction_files` and `spec_read`. Packing the same render on an open round prints the same packets again, with `created` false.

Exit 1 prints a `reason` and a one-sentence `detail`:

| reason | meaning | do |
|---|---|---|
| `FIX_MEASURED` | A Tier 0 check or a measured rule failed; `tier0` and `failures` give each value and bound. No round, no reviewer. | Change the render until they pass. Pack again. |
| `NO_CHANGE` | The last round has a fix decision, but this is the same image. | Apply the fixes, render, pack. |
| `SPEC_NOT_APPROVED` | The spec has errors or an unapproved file; see `open_items`. | Finish the spec with the user. |
| `SPEC_CHANGED` | The spec differs from the last round's; `spec_change` shows old and new. | Show the user. Record their answer ([Stops](#stops)). |
| `ROUND_OPEN`, `RESOLVE`, `ASK`, `CONVERGED`, `ACCEPTED`, `HALTED` | A round is open on another render, or the loop is in that state. | Follow the states table. |

Exit 2 with `PACKET_LEAK` means the packet folder's path would tell a reviewer something: a word of the required text, or the name of a model or its maker. Nothing was recorded. Run the same pack again with `--packet-root <a folder outside the project whose path does not hold that word>`.

### `review merge <project>`

Checks the saved replies of the open round. With all five valid it writes `findings.json` and `report.md` in the round folder and prints their paths, `counts`, `blocking` and `clean`. Exit 0 means the round is merged, not that it is clean; read `clean`.

When a reply is missing or invalid it writes nothing and exits 1 with `not_run`: the packets to retry, each with `prompt`, `reply` and a one-line `error`. Start one new reviewer for each, save the reply, then run `review merge <project> --final`. With `--final` a reviewer that still has no valid reply is recorded as not run. If you cannot remember whether you retried, retry once more.

A reviewer that did not run is never counted as one with nothing to report. The cold lens needs two of its three replies; the other two need their one. A lens that did not run makes the round not clean.

### `review resolve <project>`

Two forms. `--decisions FILE` records your decision on each finding ([the decisions file](#the-decisions-file)). `--answer KIND --user-words "<their words>"` records the user's answer when the loop has stopped ([Stops](#stops)).

### `review status <project>`

Reads only. It prints the state, a one-sentence `reason`, `wait_for_user`, and what the state needs: `pending` (packets with no saved reply, each with `prompt`, `reply` and `schema`), `undecided` (ids of blocking findings), `questions`, `fixes`, `failures`, `tier0`, `spec_change`, the `findings` and `report` paths, and `human_gate`. It exits 0 only in state `CONVERGED`.

Pass `--after <log_head>` with the `log_head` you last saw. If the log was cut or rewritten since then, the state is `INTEGRITY`.

`stale_render` and `stale_spec` are true when the render file or a spec file changed after the last pack. In state `CONVERGED` either one turns the state back to `PACK`.

The fifth verb, `review spec`, is under [Review the spec before approval](#review-the-spec-before-approval).

## States

| state | meaning | what you do |
|---|---|---|
| `NO_LOOP` | Nothing has been packed for this target. | `review pack` |
| `FIX_MEASURED` | The last render failed the measured gate. | Change the render so `failures` and `tier0` pass. `review pack` |
| `PACK` | Ready for the next round. | With `next.needs_render` true: apply every entry of `fixes` as one batch, render once, pack the new file. Otherwise pack the same file again. |
| `REVIEW` | A round is open. | One new reviewer per `pending` packet. Save the replies. `review merge` |
| `RESOLVE` | The round is merged. | Read the report. Write the decisions file. `review resolve --decisions` |
| `ASK` | The loop waits for the user. `reasons` says why: `question`, `spec`, `cap`, `stuck` or `churn`. | See [Stops](#stops). |
| `CONVERGED` | Two clean rounds in a row on the same image and the same spec. | See [At CONVERGED](#at-converged). Stop. |
| `ACCEPTED`, `HALTED` | The user ended the loop. | Report the state and the round count. Stop. Never report either as passed. |
| `INTEGRITY` | A file or the log does not match what was recorded. | Tell the user. Stop. See [Stops](#stops). |

A round is **clean** when every lens ran and it has no blocking finding. That is decided at merge and never changes: fixing or keeping a round's findings does not make that round clean. So the fewest rounds that can converge is two, on the same render, each with its own new reviewers. A new render restarts the pair, so fix nits together with the last blocking fixes, or leave them.

## Reviewers

A round has five reviewers: three `cold` readers who see only the image, one `structure` reader who also sees the declared break, and one `brief` reader who holds the brief and locates what it asks for. Each gets one packet folder with `prompt.md`, the image and a copy with a labelled 8 by 8 grid. Places are named as grid cells, such as `C2` or `C2:E4`. Reviewers report what they see; they do not grade or propose changes. `review merge` derives the findings and their severity from a fixed table.

Rules for every harness:

1. Start one **new** reviewer per packet, every round. Never resume, fork or message an earlier reviewer.
2. The reviewer's whole prompt is the `spawn` line with `<prompt>` replaced by the packet's `prompt` path. Add nothing: no summary, no hint, no description of what changed.
3. Give reviewers read-only tools. They must be able to open images.
4. Save the reviewer's reply byte for byte; never edit a reply file. The reply is one JSON object and goes to the packet's `reply` path. A reply inside one code fence is accepted. If your harness can force structured output, pass the packet's `schema` and save the returned object as JSON.
5. Start reviewers in parallel only within one round. The context that runs the verbs starts them; reviewers start no one.
6. Never write a reply yourself, and put nothing into a packet folder.
7. At `ASK` and `CONVERGED`, change nothing more. Show the user the report path and `human_gate`, and ask one question as the only tool call of that turn.
8. Keep the brief, the chosen direction, the intent rows and review results out of `AGENTS.md`, `GEMINI.md` and `CLAUDE.md`: some hosts give those files to a new subagent. `instruction_files` lists the ones found and whether they mention an intent row; tell the user.
9. Do not add a label, caption or ornament only to satisfy a reviewer.

A reply with the wrong packet id or code is recorded as not run. The code is drawn into the grid image, so a reviewer that could not see the image cannot give it.

## The loop on each harness

### Claude Code, Agent tool

The main session is the author and runs the verbs. Follow the states table, and call `review status <project> --after <log_head>` after each step. In state `REVIEW`:

- In ONE message, make one Agent call per `pending` entry: `subagent_type` is `general-purpose`, the prompt is the `spawn` line with the entry's `prompt` path.
- Write each returned text unchanged to the entry's `reply`. Run `review merge`.
- On exit 1, make one new Agent call per `not_run` entry, save those replies, and run `review merge --final`.

When the user is following along, show the report path after every `RESOLVE` and ask before the next pack. When the user asked, in their own words, for the loop to run on its own, run to the cap without asking, but stop at every `ASK`.

### Claude Code, Workflow script

A Workflow script cannot run a shell or write files, so each verb is one agent call that runs the command and returns what it printed. One run covers one round's review; deciding, fixing and rendering stay in the session that made the render. This is an outline; map it onto the script API you have.

```
run(argv)    = agent("Run: python3 scripts/dstack_cli.py " + argv + ". Return its stdout JSON and exit code only.")
review(list) = parallel(for e in list: agent(spawn line with e.prompt))    # new agents, read-only
               for each e with a reply t: agent("Write exactly this text to " + e.reply + ". Do not change a character.\n" + t)

s = run("review status P");  if s.state != "REVIEW": return s
review(s.pending)
m = run("review merge P")
if m.exit == 1: review(m.not_run); run("review merge P --final")
return run("review status P")
```

### Antigravity

The root agent is the author and runs the verbs. Define one subagent with `define_subagent`: `enable_write_tools: false`, `enable_mcp_tools: false`, `enable_subagent_tools: false`, and the system prompt "Read the file you are given and do what it says." In state `REVIEW`, start one `invoke_subagent` per pending packet in one flat batch, each with the spawn line. The reviewer opens the images with `view_file`. The root writes each reply unchanged to its `reply` path, then runs `review merge` as above. Ask the user through `ask_question`, alone in its turn. Subagents bundled with a plugin are read-only and cannot start others, so the root must start the reviewers itself.

### Plain shell loop

`REVIEWER` is any command that takes the spawn line as its one argument, starts a new agent session that can read files and open images, and prints that session's final message. Needs `jq`.

```bash
CLI="python3 scripts/dstack_cli.py"; P=/abs/project; R=/abs/out/poster-S1.png
reviewers() {  # $1: pending or not_run; $2: the file that lists them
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
      $CLI review merge "$P" > m.json || { reviewers not_run m.json; $CLI review merge "$P" --final > m.json; } ;;
    RESOLVE)
      read -r -p "Read $(jq -r .report s.json), write decisions.json, then Enter " _
      $CLI review resolve "$P" --decisions decisions.json > r.json || jq '{detail, errors}' r.json ;;
    *) jq '{state, reasons, reason, report, human_gate}' s.json; break ;;
  esac
done
```

The loop branches on `state` and stops wherever the user is needed; after you record their answer, start it again. If the first pack exits 2 with `PACKET_LEAK`, run that one pack by hand with `--packet-root`; later packs remember the folder.

## Findings and the report

Each finding in `report.md` has an id such as `f2.1`, a class, cells, what the reviewers said (`observed`), what the spec asks (`expected`) and the replies it came from. Severity is fixed by class; nobody can change it.

- **Blocker**: required text is wrong or missing, a required object is missing, or text that two readers could not read measures under 4.5:1 or is garbled or cut off.
- **Major**: the first read lands away from `intent.first`; two readers cannot say what the piece is; a declared intent item cannot be found; a project eye rule is broken at named cells; text nobody asked for; two readers report a thing with no visible job or no identity; text touching text.
- **Nit**: everything else. Three kinds (an element as heavy as the first, a different heaviest element at small size, an object nobody asked for) become major when the next round's reviewer reports the same thing.

Blockers and majors are **blocking**. Each finding also has a status. `new`: first time seen. `reopened`: you chose fix in an earlier round and it is back; it blocks again. `settled`: it was kept in an earlier round; it is listed, never blocks, and takes no decision.

The report also prints what is never scored: each cold reader's gist and reading order, counts against round 1, and each eye rule as `pass`, `fail` or `not_judged`. Measured rules and Tier 0 checks are not findings: they are the gate in `review pack` and can never be kept.

## The decisions file

```json
{"round": 2, "purpose_match": true,
 "decisions": {
   "f2.1": {"decision": "fix", "change": "Raise the title size and move the tide line to row 7.", "cells": "A2:H7"},
   "f2.2": {"decision": "keep", "reason": "The overlap is the break declared in intent.broken.",
            "user_words": "Leave the overlap, that is the point of the piece."},
   "f2.3": {"decision": "ask", "question": "The brief reader found no motif. Should it appear in this still?"}}}
```

- `round`: the latest merged round.
- `purpose_match`: compare each cold reader's gist in the report with the brief. Write `true` when they describe the piece the brief asks for, `false` when they do not. Required when the cold lens ran. `false` makes the round not clean and needs an entry with the id `purpose` whose decision is `fix` or `ask`.
- `fix`: `change` says what will change, in at least 10 characters. `cells` is optional: where the pixels should change. A fix never settles a finding; the next round's reviewers do.
- `keep`: `reason` is required. `user_words`, quoted from the user, is also required for a blocker, a major, and the three kinds of nit that can become major. Never write `user_words` yourself: ask first. A keep settles the finding for all later rounds.
- `ask`: `question`, one sentence that ends in `?`. The loop stops at `ASK` until you replace the entry.
- Every blocking finding needs an entry. Nits may be left out. A settled finding takes none.
- A `severity` key anywhere is an error.

Exit 1 lists each broken rule under `errors` with the finding id; correct the file and run it again. Exit 2 means it could not be read as a decisions file: not JSON, the wrong round, an unknown id or decision, or a `severity` key. You can replace the decisions until the next pack.

## Stops

**`ASK`.** Show the user `reason`, the report path and `human_gate`. Ask one question. Then record what they said:

| reason | what happened | record |
|---|---|---|
| `question` | A decision is `ask`. `questions` lists them. | A new decisions file where each `ask` is now `fix` or `keep`. |
| `spec` | The spec changed between rounds. `spec_change` shows old and new values. | `--answer spec-change`, or put the spec back and pack again. |
| `cap` | The round cap is reached without convergence. | `--answer continue`, `accept` or `back`. |
| `stuck` | A finding came back after two fixes, or one measured rule failed three packs in a row. | The same three. |
| `churn` | Fixes brought new blocking findings where the pixels changed, and no fewer findings block. | The same three. |

```bash
python3 scripts/dstack_cli.py review resolve <project> --answer continue --user-words "<their words>"
```

- The answer is `continue`, `accept`, `back` or `spec-change`. `--user-words` is what the user said, quoted. An answer the state does not allow is exit 2.
- `continue` raises the cap to the current round plus `--add-rounds N` (default 2). The cap never goes above 10.
- `accept` ends the loop as `ACCEPTED`: the user takes the work as it is. `back` ends it as `HALTED`: the user returns to the direction or the spec. Both are final and are also taken in state `PACK`. To review again afterwards, use a new `--target`.

**`FIX_MEASURED`.** The only ways out are a render that passes, or a spec change the user agrees to.

**`INTEGRITY`.** A reply, a findings file, a round image, a decisions file or the log no longer matches what was recorded; `reason` names it. This loop can no longer be trusted. Tell the user. No verb repairs a loop. To review again, start a new loop with `--target <another name>`.

## At CONVERGED

CONVERGED means two rounds of fresh reviewers found no unsettled blocker or major in this exact image against this exact spec. It does not mean approved.

If the loop reviewed more than one image, let the user compare the first and the last without knowing which is which. `<loop>` is the `dir` the verbs print, and `round-NN` is the last round:

```bash
python3 scripts/dstack_cli.py blind-pack <loop>/round-01/S1.png <loop>/round-NN/S1.png <out-dir> --labels first,last
```

Move `answer_key.json` out of `<out-dir>` before you show `blind_sheet.jpg`. Show the sheet and `human_gate`, and ask which one the user prefers. If they prefer the first, the loop made the piece worse by their eye: say so and offer round 1's render. Acceptance is the user's. Sections 3.2 and 3.6 of the [playbooks](playbooks.md) say more about blind pairs.

After `CONVERGED`, packing a changed render or spec opens a new round, and convergence then needs two clean rounds on the new image.

## What only the user decides

`review status` prints `human_gate` in every state. Show it to the user before you call the work done. It holds what was kept on the user's words (`kept_on_user_words`, each with the quote and how often it was raised again), counts of what you kept, fixed and saw reopened, every spec change the user agreed to, the `spec_read` result, reviewers completed and not run per round, measured rules that could not be measured, the cap with every answer that moved it, `instruction_files`, `stale_render` and `stale_spec`.

Only the user decides: the four intent rows, each spec approval and every threshold; whether a first-read miss changes the image or the intent; whether the piece is generic (the redraw list and the effect counts are evidence, not a score); rhythm, kerning and colour differences too small to measure; which side is right when readers disagree; whether to pass the cap or go back; any new rule in `<project>/taste.md` (a nit the user agrees with becomes a proposed rule there); and whether the last render is better than the first.

## Without a way to start a fresh reviewer

Look for a subagent tool only at the `REVIEW` step. Packing and the measured gate work without one. If you have none:

1. Do not review in your own context or write reply files yourself.
2. Run the measured checks and report them: which rules passed or failed, with values; every eye rule as "not judged"; and "no fresh review was run".

   ```bash
   python3 scripts/dstack_cli.py spec check <project> <render>
   python3 scripts/dstack_cli.py pixel-audit <render>
   ```
3. Offer the user the manual route: `review pack` as usual, then one new chat or command-line session per packet, each given only the spawn line and access to that packet folder. The user saves each reply to its `reply` path. Each such session is a fresh context, so the loop goes on as usual.

## Review the spec before approval

A spec that two people read differently makes every later round argue about the spec. So before the user approves it, have two readers who have seen no reference and no render describe the image the three files call for.

```bash
python3 scripts/dstack_cli.py review spec <project>
```

- Exit 1, state `REVIEW`: `pending` lists two packets. Start one new reviewer for each with the `spawn` line, save each reply to its `reply` path, and run the command again. A reply that fails its check stays in `pending` with an `error`.
- Exit 1, state `QUESTIONS`: the readings differ, or a reader had to decide something alone. `questions` lists each as `{"field", "a", "b", "ask"}`; `report` is the same as a page. Put every `ask` to the user. They edit the spec or say the open point is intended. An edited spec gets two new readers on the next run.
- Exit 0, state `AGREED`: both readers describe the same image and neither had to decide anything.
- Exit 1, state `SPEC_ERRORS`: fix the listed errors first.

This verb keeps no log and blocks nothing: approval, the intent rows and the thresholds are the user's, and no reader's answer changes them. `review pack` and `human_gate` repeat the result as `spec_read`. If the command exits 2 with `PACKET_LEAK`, pass `--packet-root` as for `review pack`, on every call.

[Spec standard](spec-standard.md) says what a spec must decide and what it must leave out. If your host lists the skill `egm-review-loop`, run `review spec` first, then that skill on each draft spec file in turn: the full file as target, its `comprehension` and `implementation_readiness` reviewers, the absolute path of `references/spec-standard.md` as the standard for the second, and the other two spec files as context. Hand any finding that touches an intent row, a threshold or a `status` to the user.

## Files

Everything is under `<project>/.essay/reviews/<target>/`, the `dir` of every output: `log.jsonl` (the state, one event per line), a `round-NN/` folder per round (the image as reviewed, the replies, `findings.json`, `report.md`, `decisions.json`), `packets/` and `spec-read/`. Change nothing there except to save a reply at its `reply` path; every verb checks the files against the log. Write your decisions file somewhere else.

## Limits

- No live trial with real reviewers has been run yet. The tests show that the commands keep their rules, not that a reviewer answers these prompts well.
- No command can check who wrote a reply file, whether a reviewer really started without history, whether one was started again until its reply suited, whether `user_words` are the user's, or whether a loop folder was deleted and rebuilt when nobody kept a `log_head`.
- Whether the PNG is what ships, and whether a pixel change answers its finding, is for you and the user to check.
- Sentences in the approved spec, text drawn into the render and instruction files the host adds can lead a reviewer. So can a reviewer that reads outside its folder.

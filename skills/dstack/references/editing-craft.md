# Video Editing Craft Study, Cut-Seam Dissection & Reusable Editing Skills

Great edits are learnable when reduced to **causal cut seams and removal tests**. Instead of saving vague vibes from reference videos, `dstack` watches reference links or clips **with sound on**, flags any broken or inaccessible link without stopping, dissects both sides of every cut, and compiles the studied choices into one **reusable editing skill** (`<skill>/SKILL.md` + `<skill>/references/editing-playbook.json` + `<skill>/references/cut-seams.md`) you can drop into your next project and enforce deterministically with `edit-audit`.

## 1. The Watch-With-Sound-On Study Protocol

Apply these five questions to every reference video (or let `dstack_cli.py edit-study --backend gemini` extract them into strict structured JSON):

1. **Watch with sound on & keep going on broken links:** Never analyze edits on mute alone—dialogue cadence, breath pauses, music pickup transients, room tone, and J/L audio leads carry half the cut. Flag any unreachable, private, or truncated link (`truncated_url`, `file_not_found`, `unreachable_or_private`) in `flagged_sources` and keep moving through the rest of the list.
2. **State the editor's choice concretely:** Describe exact picture + audio timing (zero empty adjectives; checked against `lint-critique --unslop`).
3. **Run the removal test (*what breaks if you remove it?*):** Name what cognitive, rhythmic, or causal thread collapses if you undo the cut, pause, or sound lead.
4. **Record *why it works*, *when to skip it*, and *how to spot it in another edit*:** Every rule needs an explicit escape hatch (skip condition) and an observable diagnostic tell (script/timeline/audio symptom) so you know when to apply it—and when not to—on a different project.
5. **Compare both sides of each cut:** Inspect `before_cut` (visual + audio + narrative state) -> `cut_point` (timing relation + signed `audio_offset_ms`) -> `after_cut` (visual + audio + narrative state), and name **what pulls you into the next shot**.

## 2. Cut-Seam Pull Taxonomy

Every intentional cut pulls the viewer across the splice with at least one concrete mechanism:

| Pull Mechanism | Direction Across the Cut | Observable Audio / Visual Tell |
|---|---|---|
| `object-anchor` | Same physical object stays in a matching screen region across an angle or scale switch | Eye does not hunt across the frame after the splice |
| `motion-match` | Action velocity and trajectory from shot A continue smoothly into shot B | Outgoing gesture finishes inside the incoming angle |
| `sound-lead-j-cut` | Incoming audio enters `120–800ms` *before* the picture cuts (`audio_offset_ms < 0`) | Voice, room change, or SFX arrives first and pulls eyes forward |
| `sound-carry-l-cut` | Outgoing audio bridges `120–800ms` *over* the incoming shot (`audio_offset_ms > 0`) | Prior line or sound friction lingers while the new picture responds |
| `beat-anticipation` | Cut enters `100–350ms` *before* the music transient so visual action hits squarely on the beat | Visual impact—not the bare frame splice—locks onto the downbeat |
| `rhythm-break` | A steady 2–3 beat cadence is abruptly broken by stillness, a tighter cutaway, or music drop | Sudden collapse of the established clock sharpens a punchline or reveal |
| `meaning-pause` | `250–700ms` of live room tone lets an assumption sink in before the next line flips it | Cutting the pause changes the line's subtext, irony, or weight |
| `causal-need` | Shot A creates a felt visual or audible problem that shot B resolves (*therefore / but*) | Removing shot A makes shot B feel unmotivated; cannot swap order |
| `eyeline-match` | Subject gaze or pointer aims directly at the zone where shot B places the answer | Viewer follows sightline straight into the incoming focal subject |
| `graphic-match` | Shared silhouette, horizon, or geometric axis carries eye focus across a scene jump | Composition geometry bridges an otherwise large jump in time or place |

## 3. Built-In Seed Canon: Pacing and Story (`--seed pacing-and-story`)

Guiding question: **When do you cut, pause, or let a beat land?** (Entries 02–05 below include observed cut seams from live sound-on Gemini 4 study; entry 01 pairs the verified URL and sound profile with its seed rule.)

| # | Choice & Verified Lineage | Core Move (Observed Timestamps) | What Breaks If Removed | When to Skip | Spot It in Another Edit | Primary Pull |
|---|---|---|---|---|---|---|
| 01 | **Compressing an Action** ([The Power of SIMPLE Editing / Andrew](https://www.youtube.com/watch?v=pdLEHfkwgV8)) | Skip repeated middle steps and keep the same object in view across angle cuts, glued by close-mic foley (`00:03-00:05`, `00:53-00:58`). | Routine repetition drains momentum; switching angles without a shared object breaks orientation. | When repetition *is* the emotional point (exhaustion, ritual, dread) or an intermediate step fails. | Watch on mute: 3+ beats repeating the same gesture without state change, or eye hunting after angle cuts. | `object-anchor` |
| 02 | **Cutting on the Beat** ([The ONLY 5 Editing Secrets You Need to Tell Any Story / Tim Runia](https://www.youtube.com/watch?v=dhpazqW_OaU)) | Cut in `200–350ms` early so physical action inside the frame—eyebrow snap (`00:15`, `09:06`) or book drop (`08:30`)—hits the drum transient. | Cutting bare frames strictly on downbeats turns the edit into a flat metronome and makes reactions land late. | Unscripted documentary testimony or emotional dialogue; cap strict on-beat montages at 4–6 bars. | Run `video-qa --cues` or inspect waveform: picture splices lock on kicks for >8s while intra-shot gestures peak late. | `beat-anticipation` |
| 03 | **How to Land a Joke** ([How to Edit like a GOD / Sleepy Charlie](https://www.youtube.com/watch?v=D6N_0QChktI)) | Hold 4s of steady pace, then cut music dead on the rupture (`07:59` `"NO!"` -> 2.2s stare -> `"He's fine."` -> 2.5s hold -> `"I think."`; or `06:57` sour guitar strum + 1.8s groan). | Leaving music ducked under the rupture or cutting away early clips the shock and erases the second punchline tag. | Urgent operational walkthroughs, sincere brand spots, or short hooks where static holds trigger swipes. | Check `edit-audit` / `script-rehearse`: punchline shares identical duration, WPM, and music bed as setup beats, or ends <15 frames after the save. | `rhythm-break` |
| 04 | **When to Leave a Pause** ([My Edits Have 100M+ Views. Here's How I Know When to Cut. / Tommy DeWitt](https://www.youtube.com/watch?v=o1kDjW1xXSQ)) | Cut pauses first, play back with sound, and restore any hold whose removal changes meaning (`08:42-08:55` 3.5s breath + 5s exhale before `"So proud of her though"` vs. zero-pause banter `06:11-06:17`). | Ripple-deleting `08:42-08:54` flattens heartbreak into a stoic debrief; keeping gaps in `06:11-06:17` kills rapid wit. | Dead logistical air with no micro-expression or subtext shift, or tight comedic call-and-response volleys. | Run `edit-audit` on `<project>/script.srt`: test `0ms` smashes before pivots (`Yet`, `But`, `Nobody`) and `2-5s` gaps after trailing conjunctions. | `meaning-pause` |
| 05 | **Setting Up the Next Feature** ([This Is How You Should Actually Make Launch Videos / Y Combinator](https://www.youtube.com/watch?v=v12aSIZIXUs)) | Let Feature 1 trigger felt friction solved by Feature 2 (`35:52-36:04` Spotify blasts AC/DC too loud -> voice drops volume 50% -> Stripe `$140` check; `13:20-13:49` basic dictation exposes blank-page gap -> screen-aware dictation). | Pre-mixing polite audio or skipping the skepticism objection collapses the story into disconnected parlor tricks. | Under-10s spots, category-fatigued feeds needing the differentiator in frame 1, or compliance demos. | Read consecutive feature beats in `script-rehearse`: if B and C can swap order freely, rewrite the end of A to create friction B fixes. | `causal-need` |

## 4. CLI Workflow (`edit-study` + `edit-audit`)

### Step A — Study Reference Links / Clips & Compile a Reusable Editing Skill

`dstack_cli.py edit-study` accepts YouTube URLs, local video files (`.mp4`/`.webm`/`.mov`), Gemini `files/<id>` URIs, or a curated `.md`/`.txt`/`.json` study list (including numbered `01 / topic` lists). It defaults to `--backend local` (zero network calls); pass `--backend gemini` to watch public YouTube URLs and uploaded local clips **with sound on** via Gemini 4 (`gemini-4-hydrogen` default; `--processing agentic` for long videos):

```bash
# Live sound-on study of a curated link list -> reusable skill + offline Cut-Seam Study Room
python3 scripts/dstack_cli.py edit-study <project>/editing-links.md \
  --backend gemini \
  --out <out>/editing-playbook.json \
  --emit-skill <project>/.agents/skills/pacing-and-story \
  --out-room <out>/cut-seam-study.html

# Offline local mode: triage links (flagging truncated/broken URLs), probe local MP4 A/V cut seams,
# or compile the built-in pacing-and-story canon into a reusable skill for your next project
python3 scripts/dstack_cli.py edit-study --seed pacing-and-story \
  --out <out>/pacing-playbook.json \
  --emit-skill <project>/.agents/skills/pacing-and-story \
  --out-room <out>/cut-seam-study.html

# Accumulate multiple study sessions into one evolving editing skill
python3 scripts/dstack_cli.py edit-study <project>/more-links.md \
  --merge <out>/pacing-playbook.json \
  --backend gemini \
  --emit-skill <project>/.agents/skills/my-editing-craft
```

**Link resilience & honesty:** Truncated YouTube IDs (e.g., `youtube.com/watch?v=pdLEHf…` with fewer than 11 ID chars), missing files, private/unlisted videos, or silent clips are recorded in `flagged_sources[]` while processing continues through every remaining source. Pass `--keep-flagged-notes` only if you want author-supplied notes from flagged links preserved under explicit `note_seeded_unwatched` provenance—`edit-study` never fabricates watched observations for an unopened link.

### Step B — Apply the Compiled Skill to Your Next Project (`edit-audit`)

Run `dstack_cli.py edit-audit` on your next project's `<project>/script.srt`, `<project>/edit.json`, or `<project>/rough-cut.mp4` against the saved `<skill>/references/editing-playbook.json` (or the built-in `pacing-and-story` canon):

```bash
# Spot zero-pause meaning pivots, uncarried gaps, flat cadence, and rushed beats before rendering
python3 scripts/dstack_cli.py edit-audit <project>/script.srt \
  --playbook <project>/.agents/skills/pacing-and-story/references/editing-playbook.json

# Verify cut-seam audio lead/lag (J-cut / beat-hit / L-cut), missing audio tracks, and shot monotony on MP4
python3 scripts/dstack_cli.py edit-audit <out>/rough-cut.mp4 \
  --playbook <out>/editing-playbook.json --strict
```

Pair `edit-audit` with [Checks & Stage](checks-and-stage.md): rehearse copy order in `script-rehearse`, inspect cut pairs frame-by-frame in `motion-pair`, audition pauses and J/L audio leads in `listen-room`, and lock Rec.709 / audio transient sync with `video-qa`.

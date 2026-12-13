# Direct a design in Antigravity

## Show the decision at the right fidelity

Start with an actual brief, an audience and a surface. Use the existing app or source material when available. Keep the same copy, numbers, viewport, product state and asset scale across alternatives unless one of those is the variable under review.

| Designer's question | Artifact to show | Specialist to load |
|---|---|---|
| Can the operator recover from this failure? | Two short task flows with the same broken record and recovery goal | dstack product modes |
| Which hierarchy makes this data legible? | The same passage or figure rendered at desktop and phone width | dstack browser and pixel audits |
| Does the opening earn the claim? | One opening and its first piece of evidence, seen in sequence | visual-essay or the cinema guide |
| Which movement explains the change? | A seekable clip of one cause and effect with shared inputs | visual-essay-studio |
| Does the approved art direction survive this local edit? | A registered before/after crop plus the full frame | essay-gemini-art-director for a generated asset |

When a direction is given, make the proof directly. When a consequential decision remains open, offer a small visual comparison with the same content. Ask which specific change helps and preserve the reason. Show technical controls only when they can change the result.

## Produce directions

Run `pitch-worlds SUBJECT --mode MODE` for local proof assignments. Supply a source excerpt via `--reference TEXT`. These assignments tell the author what a proof should demonstrate. Antigravity or a designer can author concrete directions as a JSON array with `id`, `name`, `claim`, `evidence` and `proof` in each entry. Quote `evidence` verbatim from the brief or reference. Give each direction a distinct claim and testable proof. Pass the file to `pitch-worlds SUBJECT --directions FILE`, with the same reference and mode, and save its JSON. `genome evolve --subject SUBJECT --directions FILE` accepts the saved board. Render the alternatives before requesting a visual preference.

For an open `operate` brief, compare two ways to make the same decision. One keeps evidence and controls beside the affected fields. The other opens a detail pane to inspect the proposed change before confirming. Keep the record, type, colors and failure identical. In each version ask the operator to complete the task, explain a failure and recover with the keyboard. Record where they hesitate or commit the wrong change. A supplied reference still produces one aligned study.

For a quantitative explanation, check the exact clause selected for the scale study. If several quantities compete, supply an authored direction with the decisive quote and show how the other quantities bear on it.

Use Antigravity's built-in agent to draft directions in the current session. For independent studies a native fork or explicitly requested swarm can render disjoint candidates. All authors receive the same brief, facts, protected elements and budget. Keep the identity key out of the blind review. Record both ties and losses.

## Return a region comment to source

In the Antigravity App, save the screenshot as an image artifact. The designer can select a rectangle, add a comment and submit it from Review. Carry the submitted feedback into the pin-up or supported revision manifest. Native comments require an explicit handoff by the agent. To prepare reviewable proof from an editable project, run `comp-sheet --manifest project.json --out pinup.html --blind --key-out private/key.json`. This captures the authored reference sources and binds the ballot to their snapshot. Share only the pin-up HTML. A CLI user can select the region in that saved artifact.

1. Identify the rendered revision, asset, viewport, scene or time and current frame dimensions. Resolve the selected region to the source element or layer before editing. Preserve readable text in the source.
2. Capture the requested change, the reason, and whether it applies to this region, one beat, or the project. Ask only if scope would materially change the result. Treat a global preference as an explicit decision.
3. For a supported editable project, run `revise --manifest project.json --asset cover --verdict verdict.json --out-dir review`. A blind verdict also takes `--key PATH` to the private answer key. Review the candidate at delivery size. `accept-revision --out-dir review --candidate ID` promotes the selected candidate in that review project. Use `undo-revision --out-dir review --candidate ID` to undo its acceptance. For a different source format, edit its source directly and review a new capture.
4. For a final photographic lighting revision, use `rebake INPUT --out OUTPUT --regions FILE`. Define protected rectangles for labels and logos, an editable area for the intended subject and a separate area for its shadow. Work in the source's pixel coordinates. Review the result and recorded region checks.

Pin-up region selections use normalized `[x, y, width, height]`. Photographic `rebake --regions` uses integer `[left, top, right, bottom)` rectangles on the source image. Convert between those spaces using the displayed image bounds, including any crop or letterboxing. [Runnable scoped revision](scoped-revisions.md)

[Google's guide to screenshot review](https://antigravity.google/docs/screenshots/)

## Choose the execution path

| Operation | Path | Evidence and cost |
|---|---|---|
| Source layout, typography, argument structure and state changes | Local CLI and installed renderers | Replay the local inputs and measure the result. npm or browser installation may use the network once. |
| Authored alternatives | Current Antigravity session, a supplied directions file, or explicit `pitch-worlds --gemini-model MODEL` | The local CLI can ingest a file without inference. Antigravity uses its own entitlement. The model option makes a separate Gemini Developer API request. |
| Masked material changes or foreground layers | Google Nano Banana 3 via the configured image endpoint | Keep the approved plate, mask and model ID. Verify alpha, registration, protected regions and output dimensions. |
| Perceptual similarity and narrow quality questions | Local `taste` / `jury` with `--backend local`, or explicitly select the Google backend | Preserve the reported backend. A failed live call and a local estimate have different evidentiary value. Use a human pin-up for tradeoffs. |
| Video, audio and animated transitions | The installed first-party Google media surface with the required capability | Record cost and duration. Start with keyed stills and measured playback. Author a video or audio pass only when the motion or sound contributes to the brief. |

For any live execution, select a model the account and endpoint expose for that task and agree a call or spend limit. Keep the model, operation, attempt count, latency, reported usage and output provenance with the run. Credentials for a Gemini Developer API request must be configured for that endpoint. The CLI's direct model dispatch uses its supported API path. A signed-in Antigravity App, an enterprise SDK endpoint, and local scripts have distinct authentication and billing paths. Keep credentials out of artifacts and logs. Explicit local commands remain available after dependencies are installed.

[Antigravity authentication](https://antigravity.google/docs/sdk/authentication/) · [Google image generation](https://aistudio.google.com/docs/image-generation) · [Google Decisions API](https://aistudio.google.com/docs/decisions-api)

## Choose production details after direction

- HTML and SVG own product controls, figures, factual type, accessible names and responsive layout. Use `design-md` to extract a starting design vocabulary from an existing app. Capture actual recovery and empty states.
- Use prepared 2D layers and small camera motion for parallax. Use real geometry and material maps when viewers need to orbit. Match the light, color space, alpha and camera before evaluating the composite. The darkroom and cinema references specify the deeper rendering paths.
- For a narrative, define the opening question, causal change, observable consequence and reader action. Inspect the sequence with explanatory copy hidden, at normal reading speed, and with reduced motion. Save the smallest proof that resolves the disputed beat.

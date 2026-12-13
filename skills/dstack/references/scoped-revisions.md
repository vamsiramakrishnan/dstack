# Apply a pin-up decision

Use a scoped revision when the studio has editable HTML and a reviewer wants to carry one choice from a reference into a cover or series. A reviewer can choose a preferred composition, borrow the masthead from another, and keep the existing lighting. The result is a new HTML file that can be opened and inspected at any viewport.

## Run the example

The coastal field-study example contains two editable publications, two editable reference directions and a sample verdict. From the dstack skill directory (the installed skill, or `skills/dstack` in a checkout):

```bash skill-audit:run
CLI=scripts/dstack_cli.py
EX=examples/scoped-revision

python3 "$CLI" revise --manifest "$EX/project.json" --asset cover \
  --verdict "$EX/verdict.json" --out-dir review
```

Open the files in `previews`. Both publications now use the larger Signal masthead. Their titles, folios, ink, paper and contour placement are preserved. The receipt records the source layer, its normalized reference crop, the reviewer's note, the before/after CSS values, the locks and the affected assets. Copy the returned candidate ID for acceptance:

```bash
python3 "$CLI" accept-revision --out-dir review --candidate <candidate-id>
python3 "$CLI" undo-revision --out-dir review --candidate <candidate-id>
```

Acceptance updates `review/state.json` for all affected assets in one operation. Its ordered history points to the immutable decisions in `review/candidates/<id>/revision.json`. Subsequent revisions use the active version. The mutable state is separate from the original editable source. Only the latest accepted decision can be undone.

### Collect a real verdict

```bash
python3 "$CLI" comp-sheet --manifest "$EX/project.json" \
  --blind --out review/pinup.html \
  --key-out review/private/answer_key.json
```

This captures both HTML directions at the manifest’s proof viewport and binds the sheet to the editable source files. A source change invalidates the review. Share the HTML sheet. Keep the answer key with the producer. After the reviewer exports their verdict, pass that JSON to `revise` with `--key review/private/answer_key.json`. The key resolves the public slot to its manifest direction. A ballot and key with different review IDs fail validation. Older ballots work with their matching untagged keys.

## Bind an existing composition

Use self-contained HTML with embedded styles and assets so opening a staged preview at a different path preserves the composition. Provide one literal `:root` block in `<style id="dstack-tokens">`. Reference those tokens from the styles that render the artifact:

```html
<style id="dstack-tokens">
:root {
  --heading-font: Georgia, serif;
  --heading-size: 16vw;
}
</style>
<style>h1 { font-family: var(--heading-font); font-size: var(--heading-size) }</style>
```

The manifest maps each transferable property (`geometry`, `light`, `typography`) to a list of CSS tokens. Each token belongs to one property. Each direction points to its own editable reference source. Optional authored zones map a property to a named layer, a normalized `[x,y,width,height]` box on its proof and a subset of that property's tokens. The example provides separate masthead and folio zones under typography. Source paths resolve relative to the manifest.

A normal `prefer/graft/notes` verdict works as exported. The optional fields `scope`, `regions`, `reference_notes` and `locks` describe the edit more narrowly. An explicit graft changes only its chosen properties. A preference without grafts transfers the winner's available unlocked properties. A tie requires an explicit graft. A selected crop must overlap one named reference zone with its center inside that zone and at least half its area covered.

Asset scope targets one publication. Series scope considers current publications sharing its explicit series ID. Each publication receives only bound, unlocked tokens whose values change. Unchanged assets keep their existing revisions. Project-level asset locks persist across decisions. Accepting a ballot lock preserves that property on each scoped asset in future revisions. Undoing that acceptance restores its previous locks. Series scope covers the members present in the reviewed manifest. The receipt records enough information to propose the same selection for future members.

This renderer edits declared CSS variables inside self-contained HTML. A photo-only reference needs a corresponding editable source and source-region mapping. Regenerating pixels from a crop, reconstructing arbitrary HTML/CSS, and applying a previously accepted decision to future series members require separate integrations.

## Scoped revisions on Playable 3D Worlds

Self-contained 3D World bundles emitted by `cinema-bundle` include a canonical `<style id="dstack-tokens">` block mapping cleanly onto the same three transferable properties:

- `geometry`: `--world-fov-scale`, `--world-zoom-default`
- `light`: `--world-exposure`, `--world-sun-intensity`, `--world-env-intensity`, `--world-cyclorama-opacity`, `--world-pbr-normal-scale`
- `typography`: `--pin-card-bg`, `--pin-card-ink`, `--pin-accent`, `--pin-title-size`

To capture offline WebGL reference directions for a blind pin-up (`comp-sheet --manifest project.json --blind`), set `"webgl_proof": true` in `project.json` (with optional per-direction `"proof_hash": "agentic-loop-2"`). `dstack_pinup.py` renders each self-contained 3D world under the offline synthetic origin `https://proof.invalid/?freeze=1`, blocks any external network or relative-file leak, waits for `window.__DSTACK_READY__ === true` (after embedded PBR and cyclorama textures decode), and binds the contact sheet to `project_snapshot(manifest)` so `revise --scope series`, `accept-revision`, and `undo-revision` work identically across 2D editorial compositions and 3D world series.

## Automated critique-to-patch loop

When a Playwright render diverges from its visual canon (lighting exposure, surface grain, depth-plate placement, or postprocessing bloom), run `critique-patch` (`--backend auto|local|gemini`, defaulting to `auto` with `--model gemini-4-neon` over `v1beta/interactions`; pass `--backend local` for offline heuristics) to emit strictly validated executable edits (`token_patch` on `tokens.json` / `<style id="dstack-tokens">`, unique verbatim `code_hunk` replacements on editable files, and `media_regen` asset prompts) plus a unified `.patch` diff, then apply atomically behind a bundle + QA rollback gate:

```bash
python3 scripts/dstack_cli.py critique-patch <render.png> <project-dir> \
  --ref <canon.png> --backend gemini --model gemini-4-neon \
  --out-json patch.json --out-patch fix.patch

python3 scripts/dstack_cli.py apply-patch patch.json <project-dir> \
  --verify-html <out.html> --qa-dir <qa-out>
```

Every `code_hunk` is verified verbatim and unique in memory before any write, `observations` are checked against `lint-critique --unslop`, paths escaping `<project-dir>` are rejected, `--dry-run` previews unified diffs without touching disk, `--run-media-regen` re-synthesizes targeted world media assets, and any bundle or `cinema-qa` regression restores `<project-dir>/.dstack_patch_backups/<timestamp>/` automatically unless `--no-rollback` is set.



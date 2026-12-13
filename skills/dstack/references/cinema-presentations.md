# Directing a playable 3D scene

Start with a question someone can answer by watching. Pick an input they can change, a consequence they can see, and a fixed point that lets them judge the difference. In a technical explanation, the model should drive both the picture and its description. State which parts are measured, simulated or illustrative.

## Try the experiment

From the dstack skill directory, with the locked runtime installed, run the following offline.

```sh
cli=scripts/dstack_cli.py
python3 "$cli" cinema-scaffold cradle --title "Newton’s cradle"
python3 "$cli" cinema-bundle cradle --out cradle.html
python3 "$cli" cinema-qa cradle.html --out-dir frames
```

Open the HTML. Tap the red ball or choose **Release**. Open the gap and watch where the swing ends. Try the third shot with two red balls. This is a kinematic illustration of ideal transfer between equal masses. The contact pause and the held apex give the viewer time to compare. Real collisions dissipate energy.

The generated `<project>/scene-common.js` owns the instrument, materials, camera framing and pose calculation. The numbered files under `<project>/scenes/` choose the framing, initial gap and ball count. Edit a single shot to change its argument. Edit the shared model when a change should survive every shot. The bundler loads it once before the numbered files. An existing project can still define each scene independently.

## Direct the first four seconds

| Time | What the viewer can infer | What to check |
| --- | --- | --- |
| 0–1.2 s | The red ball is raised. The rest touch. | The lift and the complete path fit inside the phone crop. The answer is still open. |
| 1.2–1.94 s | Gravity brings the input down. | The wires pivot around the rail. Their length stays fixed. The other end stays still. |
| 1.94–2.06 s | The input reaches its neighbor. | The camera stays fixed. No outgoing ball moves before contact. |
| 2.06–2.8 s | The last touching ball swings out. | Follow the receiver. With a gap the far bank remains motionless. |
| 2.8–4 s | The viewer can compare the two extremes. | Hold the exact pose. Remove camera drift, decorative loops and premature cuts. |

Replace the cradle with the subject of the brief. Keep the fixed reference and the order of events. A camera move earns its place when it reveals something hidden, such as the missing contact in a side view. Cut between experiments so the viewer can compare them.

## Build the interaction

- Use a `THREE.Group` for parts that move together. Put the origin at the actual hinge. Share geometry and materials across repeated pieces. Use a bevel and a broad reflection to show curvature. Check the silhouette with textures disabled.
- Compute the pose on each render from `state.rawAt(n)` for linear beat time or `state.at(n)` for eased motion. Keep elapsed frame deltas out of the model. With reduced motion the live player advances directly to the beat endpoint. Explicit seeks still allow frame inspection.
- Use `intervention: {label, initial, describe(enabled, state)}` for a keyboard-accessible change. Drive the geometry and the description from the same value. Set `caption` to a short series name for a fixed heading and labeled dock. Leave it unset for projected `hotspots` with an `id`, `pos`, `beat`, `label`, `title` and `body`.
- For a wordless experience set `"ui": "diegetic"` in `<project>/manifest.json`. Register a part with `registerInteractive(mesh, {id, kind: "mechanism", onClick})` or mount a physical switch with `createDiegeticSwitch({id, position})`. Exercise the same action from a script with `deck.triggerHotspot(id)`. An unknown ID returns `null`.
- Drag to orbit, scroll or pinch to zoom, and Shift-drag to pan. Use R to reset, X to toggle the intervention and brackets to change scenes. On touchscreens, swipe from the edge to change scenes. Check that the gesture never hides the outcome.

## Review the cut

Capture the opening, contact and result at the same camera position. In the browser console run each time separately and save a frame after the promise resolves.

```js
async function frame(seconds, split) {
  deck.setIntervention(split);
  window.renderAt(seconds);
  await deck.whenReady();
}
await frame(2.0, false);
```

Try 0.5, 2.0 and 3.1 seconds. Seek back to 2.0. The contact frame should match exactly. Repeat with the gap open. If a cold viewer misses the change, compare silhouette, timing and framing before adding a label. Test the controls again after reloading at phone width with reduced motion enabled.

`cinema-qa` checks playback, decoded textures, browser errors and flat frames. It compares sampled beats at 0° and a 32° yaw with 16° pitch. Review `same_beat`, the paired images and the contact sheet. A large pixel difference can come from a lighting change. Check foreground occlusion and relative motion yourself. Use `--manifold` only with a relevant reference set.

## Add media when it carries information

Run `world-media` with a media spec before bundling. The default backend runs offline. Set `style_bible_prompt` to generate a shared material reference with Gemini. This adds a billable image request. Swatches with explicit `ref_images` use those references instead.

- With `--backend gemini`, set `"pbr_size": 1024` and `"pbr_perception": true` for tileable albedo, normals, roughness, occlusion and relative depth. Choose `plate_perception` for cutout relief. Use a 2K dome for reflected light. The runtime uses AgX. Add GTAO or Bokeh via `createCinemaComposer` only when they improve depth cues without hiding the subject.
- A video shot plays once and retains the ending. Ambient textures loop. Use `createOmniVideoTexture(name)` on a surface or `createOmniPortal({video: name})` for a framed clip. See [Directing video](directing-video.md) for a six-second example and a frame-by-frame review.
- Choose `bundle_mode: "inline"` for standalone HTML. In `"assets"` mode keep the sibling assets directory with the HTML and serve the output over HTTP. QA starts a temporary local server automatically.

The builder checks requests and file hashes in `<project>/assets/world_media_manifest.json`. A changed swatch rebuilds its maps. A missing plate map can be repaired from the saved cutout. Changing bundle mode reuses matching images. Use `--force` to rebuild everything.

**Cost on upgrade.** Older manifests lack input hashes. The first rebuild with `--backend gemini` can regenerate the entire kit and incur charges. Local video requires FFmpeg with the `libvpx-vp9` encoder. If a requested asset fails, the command returns a nonzero exit code and lists the affected assets in `errors`. Resolve those errors before bundling.

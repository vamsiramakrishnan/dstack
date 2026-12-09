# Sub-Skill: Isolated `?p=` Stills Capture, Deterministic `render-mp4` & Multimodal QA Gates

*"Stills take seconds; video takes minutes; stills lie about motion."* Run the fast isolated Stills Gate (`bin/vstudio qa`) **before** MP4 encoding, render deterministically via `window.renderAt(t)`, and **always watch the final `.mp4` via `view_file`**.

## 1. Stage A · Isolated-Context `?p=` Stills, `K52` Counterfactual Sheet & `Gemini Omni` Sensor
- **Single-Browser Isolated Passes**: Run `bin/vstudio qa index.html review/ --scroll 0,0.35,0.7,1.0` (add `--orbit 32,16` for Mode A) plus `bin/vstudio seek-gate index.html --time 5.0` so software WebGL (`SwiftShader`) never hits shared-context memory limits.
- **Pass Bars**: `bin/vstudio verify-contract .` (`0` violations); `bin/vstudio qa` (`0` console/page errors, `0px` overflow, `0` overlaps, `slop_flags = []`); Mode B `bin/vstudio essay gate . --block` & `bin/vstudio essay measure .` (`M50/M51 <= 0.6`); **`K52` Normal-vs-Break-It Contact Sheet** via `view_file`; `blind_eye_reviewer` (`Prefer: B`).

## 2. Stage B · Deterministic `bin/vstudio render-mp4`, Audio Mastering & Gates
```bash
bin/vstudio doctor
bin/vstudio soundtrack soundtrack.wav --sec 48 --bpm 120
bin/vstudio render-mp4 index.html final.mp4 --size landscape --fps 24 --sec 48 --wav soundtrack.wav
bin/vstudio motion-gate final.mp4
bin/vstudio audio-gate final.mp4
```
- **1-Active-Lens Redraw Rule**: Redraw ONLY the active primary `p5.js` lens per frame (`if (!isPrimary) continue;`) for fast `CanvasTexture` renders under SwiftShader.
- **`D16` `#scroll-track` Invariant**: Never scroll `document.documentElement.scrollHeight` past `#scroll-track` into `<main id="essay-prose">`.
- **Mandatory Final Watch**: Open `final.mp4` via `view_file` (`Gemini Omni` video understanding) to verify every timestamp, cutaway, and Break-It pulse beat-by-beat.

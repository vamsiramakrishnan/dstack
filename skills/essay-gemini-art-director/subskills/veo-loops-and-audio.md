# Sub-Skill: `Veo 3.1` Bridges, `VideoTexture` Loops & `Lyria` / `soundtrack` Stems

## 1. `Veo 3.1` & `Gemini Omni Flash` Video Rules

- **Never Fake 3D Flight With Flat Video/JPEG Cross-Fades**: Camera motion across space belongs in `Three.js`. Use `Veo 3.1` and `Gemini Omni Flash` strictly for:
  1. **Masked Organic Loops (`4–6 s`)**: Water caustics, botanical wind sway, or ink diffusion mapped onto 3D geometry via `THREE.VideoTexture` (`SRGBColorSpace`) or crisp SVG/Bayer masks.
  2. **First-Frame → Last-Frame Act Bridges**: Pass exact rendered WebGL canvas stills `frame_A.png` and `frame_B.png` into `Veo 3.1` only for deliberate surreal metamorphosis transitions approved in `motion.md`.
- **Seek-Safe Video Capture**: In `window.renderAt(t)` / `?p=` mode, seek `<video>` deterministically (`video.pause(); video.currentTime = t % duration`) and wait for `seeked` before `renderer.render(...)` (`M50`).

## 2. `Lyria`, `beat-grid` & Deterministic `soundtrack` Mixing Rules

- Keep `Lyria` ambient beds at `-18` to `-24 LUFS` (mute-first feeds punish loud beds) and layer crisp Web Audio or synthesized micro-foley `+1 frame` after visual impact per `timing.json`.
- Generate deterministic beat grids and fallback 48 kHz 16-bit stereo PCM WAV soundtracks, then gate both motion and post-AAC audio on the mastered MP4:

```bash
# <skills> is the folder that holds this skill and visual-essay-studio
VSTUDIO="<skills>/visual-essay-studio/bin/vstudio"

# 1. Emit deterministic beat/bar/frame +1f foley grid
python3 -B "$VSTUDIO" beat-grid --bpm 120 --fps 24 --sec 18 --out timing.json

# 2. Synthesize deterministic 48kHz stereo PCM WAV bed (or mix Lyria stems to same spec)
python3 -B "$VSTUDIO" soundtrack soundtrack.wav --sec 18 --bpm 120 --seed 777333

# 3. Render & mux MP4, then run mandatory motion + audio gates
python3 -B "$VSTUDIO" render-mp4 index.html out.mp4 --fps 24 --sec 18 --wav soundtrack.wav
python3 -B "$VSTUDIO" motion-gate out.mp4 --loop
python3 -B "$VSTUDIO" audio-gate out.mp4
```

Python SDK equivalents (`visual_essay_sdk.audio`, `visual_essay_sdk.cinema`):

```python
from visual_essay_sdk import audio, cinema

grid = audio.beat_grid(bpm=120.0, fps=24, sec=18.0, out_path="timing.json")
wav = audio.synthesize_wav("soundtrack.wav", dur_sec=18.0, bpm=120.0, seed=777333)
mg = cinema.motion_gate("out.mp4", check_loop=True)   # 0 freezes, loop seam continuity
ag = cinema.audio_gate("out.mp4")                     # True Peak <= -2.0 dBTP, LUFS, 0.0s A/V drift
```

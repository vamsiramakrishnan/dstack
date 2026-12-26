# Darkroom (Nano Banana 3) & Video (Gemini Omni 1.2 Flash)

If the picture has to say something, start with [Pictures](pictures.md): a camera and a film stock give a finish, not an idea, and the same recipe on every picture is what makes a set look generated. This page is for the tools, and for plates where finish is the point: textures, sets, product shots and clips.

Keep media prompts **lean (<180 words)**. Say what is there and where the light comes from. Name a lens or film only when you want what it does to the picture. Avoid 400-word adjective piles.

## Nano Banana 3 Primitives

| Task | Command |
|---|---|
| Distill 6-slot Text-SREF | `python3 scripts/dstack_cli.py dna extract <ref.png> --out <out>/dna.json --save-sref <name> --backend gemini` |
| New picture | `python3 scripts/dstack_cli.py shoot --prompt "<prompt>" --out <out>/plate.png --aspect-ratio 3:4 --image-size 1K --backend gemini`. Add `--optical-preset` only for a film look. |
| Weighted SREF chord | Add `--sref noir::4.5 velvia::1.8 --raw` to `shoot` or `refine`. |
| Iterative refinement loop | `python3 scripts/dstack_cli.py refine --stage1 <out>/plate.png --edit "<single concrete fix>" --lock "<what stays fixed>" --out-dir <out>/refined --backend gemini` |
| Photochemical 35mm print | `python3 scripts/dstack_cli.py film-finish <out>/plate.png --out <out>/print.png --profile 2383-noir` |
| Finish & integration audit | `python3 scripts/dstack_cli.py finish-audit <out>/print.png --backend gemini` |
| Metric depth & 3D normals | `python3 scripts/dstack_cli.py perceive <out>/print.png --out-dir <out>/maps --mode depth --backend gemini` (repeat `--mode normals` or `--mode segment --target "..."`) |
| Single-call RGBA layers | `python3 scripts/dstack_cli.py decompose <out>/print.png --out-dir <out>/layers --backend gemini` |
| 3D-extrudable layered SVG | `python3 scripts/dstack_cli.py svg-layer --prompt "<vector emblem/frame>" --image <out>/print.png --out-dir <out>/svg --extrude-ready` |
| Geometry-locked light marriage | `python3 scripts/dstack_cli.py rebake <out>/composite.png --regions <out>/regions.json --out <out>/final.png` |

**Finals:** `--image-size 4K`, or `8K` if a camera goes near it, with the draft as `--ref base:<draft>`. The sizes in the table are for drafts.

## Gemini Omni 1.2 Flash (`omni`)

`dstack_cli.py omni` exposes the full **Gemini Omni 1.2 Flash** API (`360p|720p|1080p|4k`, `16:9` & `9:16`, `3..15s`, native audio preserved by default, pure stdlib Files API upload/poll/download or `google-genai` SDK).

### 1. Native Zero-Ghosting Seamless Loop (`--seamless-loop`)
Locks `--first-frame` and `--last-frame` to the same approved NB3 plate (`3..10s`). Eliminates FFmpeg crossfade ghosting and drops directly into Three.js `THREE.VideoTexture`:
```bash
python3 scripts/dstack_cli.py omni \
  "Locked tripod camera, single unbroken shot, no cuts. Subtle atmospheric mist drifts past the stone arch while sodium reflections ripple gently across wet travertine." \
  --first-frame <out>/print.png --seamless-loop \
  --resolution 1080p --aspect-ratio 9:16 --duration 5 \
  --out <out>/loop.mp4 --also-webm <out>/loop.webm --no-audio \
  --backend gemini
```

### 2. Keyframe Transition, R2V, Extension & Turn-by-Turn Editing
- **Start -> End transition (`3..10s`):** `--first-frame <out>/a.png --last-frame <out>/b.png --resolution 1080p`
  - **The model invents everything between the two pictures.** In a test, a move across one room passed a pillar that was not there, a sea in daylight outside a night window, and a second poster, and the floor crawled. Both end pictures were perfect. So make a picture of the **middle** as well and split the move there, and pass the plates of what it passes with `--image`. Then step through the middle of the clip at full size and compare it with the place.
  - **A place that the camera crosses more than once is better built than imagined:** a few simple surfaces in Three.js with the 4K plates on them, and one camera path. Then nothing can change between two looks, and small print stays readable while it moves. Keep the video model for what lives: people, water, weather.
  - **A built place gives itself away up close.** Stretched planks, smeared legs and a soft floor look like a game, even when the print on them is sharp. So where the camera stops near something, stop on a photograph: a 4K plate made from that very angle, with the real shadows, and the design laid into it. Use the built place only to travel between such stops.
  - **A blend does not hide a join.** Where a filmed clip meets a built move, both must show the same picture: same pose, same objects, same edges. Otherwise text doubles and a head jumps. Start the move from the clip's own last frame, and end it on the next clip's first frame. If they still differ, cut hard on a sound. Look at every frame of the join.
  - **Nothing fades in or out while the camera moves.** Moving a blend from the join into the middle of the move only moves the fault: a thing on a table turns to glass and is gone. What the camera can see stands there, solid, in every frame, and it is the same thing from far and from near. If two views of it cannot be made to agree, do not travel between them. Cut on a sound; a clean cut looks chosen, a ghost looks broken.
  - **After a repair, look at the whole move again, not only at the repaired spot.** One sheet shows it: `ffmpeg -ss <start> -i <out>/film.mp4 -vf "select='not(mod(n,4))',scale=500:-1,tile=4x3" -frames:v 1 <out>/move.png`. Make one for each move, from its first frame to its last. Look for ghosts, for pale edges around people that were cut out, and for shadows without an owner.
- **Reference-to-Video (R2V):** up to 6 `--image <ref.png>` and up to 3 `--video-reference <ref_3s.mp4>` (1 max for `11..15s`, new generation only).
- **Video extension (`3..10s`/turn, up to `30s`):** `--extend <out>/clip.mp4 --duration 8` (optionally with `--image <new_prop.png>`).
- **Turn-by-turn edit without re-uploading:** read `"interaction_id"` from the JSON receipt and pass `--previous-interaction-id "<id>"` with a concise edit (`"Shift lighting to cool twilight blue. Keep everything else the same."`).
- **Audio:** preserved by default; pass `--strip-audio` on a `--video` edit to force Omni to regenerate all sound from scratch, or `--no-audio` for silent WebGL textures.

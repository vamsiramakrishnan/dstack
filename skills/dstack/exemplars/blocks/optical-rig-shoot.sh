#!/usr/bin/env bash
# Atomic Block 06: End-to-End 4-Engine Pipeline (NB3 -> Film-Finish -> Perceive -> SVG-Layer -> Omni 1080p Loop -> Three.js Kit).
# Mutate variables and re-run individual steps in your evolutionary coding loop.
set -euo pipefail

CLI="skills/dstack/scripts/dstack_cli.py"
OUT="${1:-build/specimen}"
mkdir -p "$OUT"

# 1. Nano Banana 3 hero plate with optical rig (<180-word physical prompt, zero bloat)
python3 "$CLI" shoot \
  --prompt "Monolithic vermilion travertine arch in quiet slate mist at dusk, single warm architectural sodium spill along the wet stone threshold, unhurried stillness." \
  --out "$OUT/hero_raw.png" \
  --aspect-ratio 3:4 --image-size 2K \
  --optical-preset hasselblad-portra-daylight \
  --backend gemini

# 2. Deterministic photochemical 35mm print finishing + adversarial finish audit
python3 "$CLI" film-finish "$OUT/hero_raw.png" --out "$OUT/hero_print.png" --profile 2383-noir
python3 "$CLI" finish-audit "$OUT/hero_print.png" --backend local

# 3. Pixel-aligned 3D geometry maps (metric depth + 3D surface normals)
python3 "$CLI" perceive "$OUT/hero_print.png" --out-dir "$OUT/maps" --mode depth  --backend gemini
python3 "$CLI" perceive "$OUT/hero_print.png" --out-dir "$OUT/maps" --mode normals --backend gemini

# 4. Editable layered SVG tuned for Three.js SVGLoader + ExtrudeGeometry
python3 "$CLI" svg-layer \
  --prompt "Minimal Swiss architectural emblem and hairline registration frame inspired by a vermilion travertine arch, solid brass #D4A45A and warm bone #EFECE4 vector shapes." \
  --image "$OUT/hero_print.png" \
  --out-dir "$OUT/svg" --aspect-ratio 3:4 --prefix emblem --extrude-ready

# 5. Gemini Omni 1.2 Flash 1080p native seamless loop (first_frame == last_frame, zero crossfade ghosting!)
python3 "$CLI" omni \
  "Subtle atmospheric mist drifts horizontally past the motionless travertine arch while warm sodium reflection shimmers softly on wet stone. Locked tripod camera, single unbroken shot, no cuts." \
  --first-frame "$OUT/hero_print.png" --seamless-loop \
  --resolution 1080p --aspect-ratio 9:16 --duration 5 \
  --out "$OUT/living_loop.mp4" --also-webm "$OUT/living_loop.webm" --no-audio \
  --backend gemini

# 6. Zero-CDN Three.js 0.187.0 offline add-on kit
python3 "$CLI" bundle --addons svg,lines,rect-light,controls,env --out "$OUT/three-kit.js"

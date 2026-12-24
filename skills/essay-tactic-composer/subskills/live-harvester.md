# Sub-Skill: Polite Live Open-URL Reference Auditing

Use **only** when the user provides a live, open `200 OK` reference URL to analyze before designing an essay's layout, palette, typography, and motion budget.

## 1. Strict Access & Anti-Bot Compliance

- **NEVER** bypass, solve, click through, or wait out CAPTCHAs, Cloudflare Turnstile, anti-bot gates, login walls, or HTTP `401`/`403`/`429` responses. If a target URL gates access or returns status `>= 400`, stop immediately and report the block.
- Extract **measured structural and chromatic facts** only—never copy proprietary illustrations, 3D meshes, photography, or prose from a reference site.

## 2. Capture, Inspect & Observe Workflow (CLI + Python SDK)

Run a single multi-viewport Playwright capture + slop audit, inspect the contact sheet and color/zone metrics, and emit objective `R1..R7` observations for `design.md` / `aesthetics.md`:

```bash
# <skills> is the folder that holds this skill and visual-essay-studio
VSTUDIO="<skills>/visual-essay-studio/bin/vstudio"

# 1. Capture desktop (1280x720 across scroll stops) + mobile (390x844), slop audit, and contact_sheet.jpg
python3 -B "$VSTUDIO" qa "<https://open-site.example>" ./ref_audit --scroll 0,0.35,0.7

# 2. Extract dimensions, warmth, dominant 6-hex palette chord, and safe negative zones
python3 -B "$VSTUDIO" overlay inspect ./ref_audit/desktop_000.png

# 3. Extract visual-essay spec observations (colours, pixel shares, lightness, horizontal lines)
python3 -B "$VSTUDIO" essay observe ./ref_audit/desktop_000.png --label R1
```

Python SDK equivalents (`visual_essay_sdk`):

```python
from visual_essay_sdk import qa, overlays

qa_report = qa.capture_and_audit(
    "https://open-site.example",
    "./ref_audit",
    scroll_stops=(0.0, 0.35, 0.7),
    check_gestures=True,
)
plate_metrics = overlays.inspect_photo("./ref_audit/desktop_000.png")
```

## 3. Audit Outputs Written to `./ref_audit/`

- `contact_sheet.jpg`: Tiled visual strip across captured desktop scroll stops and mobile `0.0` (open it and look).
- `qa_report.json`: Console/page errors, failed requests, `overflow_px`, `gesture_probe`, cross-scroll slop flags, and per-shot `luma` / layout measurements.
- `desktop_*.png` & `mobile_000.png`: Clean viewport captures ready for `overlay inspect` and `essay observe`.

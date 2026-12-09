# Sub-Skill: Numbers Not Adjectives, Closed-Form Springs & Midpoint Proof Law

Models cannot execute *"smooth, bouncy, cinematic"* — replace every adjective with a token or measured number.

## 1. Adjective → Number Translation
| Banished Adjective | Write Exact Numbers / Tokens Instead |
|---|---|
| `"premium / classy"` | `field.share: 58–74%`, `accent.share <= 2%`, `bayer-print` 2-tone `8×8` + `1px` crease outline |
| `"smooth"` | Reveal `cubic-bezier(0.18, 0.82, 0.24, 1)`, UI `cubic-bezier(0.16, 1, 0.3, 1)`, Exit `cubic-bezier(0.3, -0.16, 0.62, 0)` |
| `"bouncy / mechanical"` | Closed-form spring $\zeta$: `1.0` (UI/copy), `0.85` (1-axis user lever), `0.62` (horological ratchet/pawl snap) |
| `"off-centre"` | Desktop `baseX = 0.78` world units (`~0.60` viewport width) + `-0.28` to `-0.34 rad` Y-yaw facing prose (`T12`) |
| `"good pacing"` | `bin/vstudio beat-grid`: `frames_per_beat = fps * 60 / BPM`, `text.hold = 20%` |

## 2. The `localP <= 0.38` Midpoint Proof Law
Review contact sheets (`desktop_overview.jpg`), social thumbnails, and skimming readers sample each scene at its **`50%` midpoint (`localP = 0.50`)**.
- **Rule**: Complete every scene's decisive mechanical state change (caliper jaw lock, MCP weight shed, stop-pawl drop into `VERIFY() === 0` halt notch) by **`localP = 0.38` (`<= 0.42`)** so the `50%` midpoint frame holds the **resolved proof state**, never an unfinished `"PENDING"` pre-state!

## 3. Pure Closed-Form Spring & `+1 Frame` Score Clock (`timing.json`)
```js
export function closedFormSpring(dt, zeta = 0.85, omega0 = 14.0) {
  if (dt <= 0) return 0;
  if (zeta < 0.999) {
    const sq = Math.sqrt(1 - zeta * zeta), wd = omega0 * sq;
    return 1 - Math.exp(-zeta * omega0 * dt) * (Math.cos(wd * dt) + (zeta / sq) * Math.sin(wd * dt));
  }
  return 1 - (1 + omega0 * dt) * Math.exp(-omega0 * dt);
}
```
- Generate `timing.json` via `bin/vstudio beat-grid`: land every foley hit **`+1` frame after visual impact** (`+41.7 ms` @ `24 fps`), hard-limit WAV sample peaks `<= 0.42` (`~ -7.6 dBTP` post-AAC, `-20 LUFS`), and freeze all idle/pointer offsets when `?p=` or `window.renderAt(t)` runs (`M50`).

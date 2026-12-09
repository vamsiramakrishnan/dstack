# Stage 0 — Concept-First Visual Storytelling & Anti-Delusion Protocol

> **THE IRON LAW OF `dstack`:** Mechanical green checks (`dom-audit: ok`, `pixel-audit: ok`, `a11y: ok`) **NEVER** mean an image or presentation is interesting, memorable, or good art. They only verify the absence of broken layout or illegible contrast. **Never praise or ship mediocre work because the CLI printed `"ok": true`.**

---

## 1. The Four Mandatory Stage 0 Rules (Before Generating a Full Deck or App)

1. **Pass the Hide-the-Text Test (`dstack_cli.py concept-check`):**
   - Cover every word on screen. Can a stranger tell what the image is about in 2 seconds?
   - **FAIL:** An abstract glass marble, brass circle, fluted prism, or pendant lamp sitting in an empty beige or black room. (Looks like a hotel lobby catalog; says nothing about the topic.)
   - **PASS:** Concrete visual storytelling with causal action, humor, human scale, or physical contrast (e.g., a frantic 1960s switchboard operator buried in 200 tangled red cords vs one crisp click-in plug; an intricate architectural cutaway of a tiny pilot inside a giant steel locomotive; bold *New Yorker* editorial ink satire).
2. **Ban BOTH Cliché Basins — Purple AI Slop AND Beige Hotel-Lobby Slop:**
   - Never default to **Purple AI Slop** (*neon cyan/purple gradients, glowing holographic brains, floating glassmorphism cards, 3-column icon grids*).
   - Never default to **`dstack`'s Own Beige Prop Slop** (*travertine plinths, fluted crystal prisms, brushed brass vernier rings, glass orbs on dark slate, north-window Kinfolk empty rooms*) unless the brief is literally about horology or stone architecture!
   - Always run `python3 scripts/dstack_cli.py concept-check --text "<prompt>" --presentation` before shooting a series.
3. **Pitch 4 Radically Different Narrative Visual Worlds First (`dstack_cli.py pitch-worlds`):**
   - Never lock one aesthetic style behind closed doors and generate 8 slides before the human sees a single frame!
   - Generate **1 proof frame across 4 completely different visual idioms**:
     1. **Editorial Conceptual Wit** (*The New Yorker / Christoph Niemann / Malika Favre* bold graphic visual pun)
     2. **Intricate Cutaway & Living Cross-Section** (*Stephen Biesty / isometric technical cutaway / Studio Ghibli machinery*)
     3. **High-Chroma Print Manifesto & Photomontage** (*Paula Scher / Swiss Constructivism / risograph zine collage*)
     4. **Surreal Human-Scale Documentary Cinema** (*Spike Jonze / Michel Gondry / real humans & practical props in impossible scale inversions*)
   - Inspect all 4 with `view_file`, throw away any dull frame, and **let the user pick the winning world** before producing the full set.
4. **Use `expressive-narrative` When Auditing Rich Art or Illustration:**
   - Do **not** run `--preset minimal` or `--preset editorial` on vibrant illustration, comics, photomontage, or rich cinematic storytelling — those presets demand `>= 50%` empty quiet ground and `<= 2` hue clusters, which actively pushes prompts toward sterile beige minimalism!
   - Use `pixel-audit --preset expressive-narrative` (`min_calm: 0.12`, unconstrained hue richness, `ΔE >= 16`) so hygiene checks protect legibility without lobotomizing color, wit, or visual density.

---

## 2. Quick CLI Flow

```bash
# 1. Generate 4 radically orthogonal Narrative Visual Worlds (zero beige-prop defaults)
python3 scripts/dstack_cli.py pitch-worlds "Evolution of AI Agents: Tools -> MCP -> Loop -> Fleet -> Harnesses"

# 2. Gate every prompt/storyboard against the Hide-the-Text & Anti-Cliché scanner
python3 scripts/dstack_cli.py concept-check storyboard.md --presentation

# 3. Audit vivid artwork without beige-minimalist penalties
python3 scripts/dstack_cli.py pixel-audit proof_plate.png --preset expressive-narrative
```

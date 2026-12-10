# Stage 0 — Writing First → Mechanistic Imagery Second → Design Third

> **THE TWO IRON LAWS OF `dstack`:**
> 1. **Never let visual props write the copy:** Lock the **first-principles causal argument** (plain, exact technical/editorial writing) *before* inventing imagery, and derive imagery strictly from those mechanisms *before* styling layout/design.
> 2. **Query-driven, never house-mandated:** Mechanical green checks (`ok: true`) only verify runtime hygiene, and no palette, lighting mood, or material is globally banned or mandated — every choice must be earned by the **user's query, domain mechanics, and references**.

---

## 1. The Mandatory 3-Phase Creation Order

Never jump from a user prompt straight into props, shaders, or layout:

1. **Phase 0A — First-Principles Causal Spine & Evolutionary Ladder (Writing First, Zero Props Yet):**
   - For multi-stage evolutionary narratives, structure every layer $k$ as an explicit causal rung (`ladder-check`): **Solves Problem $X_k$** (what broke at layer $k-1$) $\rightarrow$ **Mechanism $M_k$** (concrete domain nouns & verbs) $\rightarrow$ **What It Unblocked $U_k$** $\rightarrow$ **Next Problem $X_{k+1}$** (the higher-order bottleneck that forces layer $k+1$). Never collapse technical mechanisms into vague 4-word slogans.
2. **Phase 0B — Playable 3D Mechanisms & 1P Materiality (Derived Strictly From Phase 0A):**
   - Only *after* the causal ladder is verified, design **gesture-explorable, playable 3D mechanisms** whose moving parts enact Phase 0A's exact operation from all 360° orbit angles (`+32°/+16°` Orbit-Proof Gate) AND include an interactive **Counterfactual / Stress-Test Toggle** (`playKey: "counterfactual"`) so the reader can physically break/test what happens without that layer.
   - Clothe surfaces in cohesive 1P generative media (`dstack_cli.py world-media`: Nano Banana 3 `visual_essay_sdk` Sobel PBR relief + 360° cyclorama enclosures, Gemini Omni 1.2 Flash `VideoTexture` optical portals, and looping `-20 LUFS` Lyria soundscapes).
3. **Phase 0C — Dynamic Spatial Pop-Up Typography & Gesture Design (Serving Phases 0A & 0B):**
   - Never dump a static top-left slide paragraph over an active 3D mechanism. Keep the corner header whisper-quiet and attach **3D Spatial Action Hotspots** (`hotspots: [{ pos: [x,y,z], badge, title, body, bridge, playKey }]`) so causal explanations dynamically pop up on `45°` SVG leader pins right where the action happens as the user plays, orbits, and zooms.

---

## 2. Earned Choices vs. Unearned Defaults (`ladder-check` · `concept-check --query`)

- **Earned by Query (Always Valid):** Any motif, lighting key, or material native to the user's prompt or reference (glowing plasma/toruses for fusion; dark phosphor for sonar; travertine/brass for architecture; cotton paper/wood for tactile studio craft).
- **Unearned Default / Broken Causal Link (Flagged):** Non-sequitur jumps between layers (`L2-broken-causal-handoff`), unprompted stock tropes disconnected from `--query`, or `--technical` scripts that starve mechanisms into empty poetic riddles.

```bash
# 1. Validate multi-layer evolutionary causal continuity (Solves -> Mechanism -> Unblocks -> Next Problem)
python3 -B scripts/dstack_cli.py ladder-check causal_ladder.md --query "<user query>"

# 2. Verify single-storyboard writing substance + query-conditioned visual concept
python3 -B scripts/dstack_cli.py concept-check storyboard.md --query "<user query>" --presentation --technical

# 3. Fork 4 query-derived visual worlds once the writing spine is locked
python3 -B scripts/dstack_cli.py pitch-worlds "<user query>"
```

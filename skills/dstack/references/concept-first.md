# Stage 0 — Writing First → Mechanistic Imagery Second → Design Third

> **THE TWO IRON LAWS OF `dstack`:**
> 1. **Never let visual props write the copy:** Lock the **first-principles causal argument** (plain, exact technical/editorial writing) *before* inventing imagery, and derive imagery strictly from those mechanisms *before* styling layout/design.
> 2. **Query-driven, never house-mandated:** Mechanical green checks (`ok: true`) only verify runtime hygiene, and no palette, lighting mood, or material is globally banned or mandated — every choice must be earned by the **user's query, domain mechanics, and references**.

---

## 1. The Mandatory 3-Phase Creation Order

Never jump from a user prompt straight into props, shaders, or layout:

1. **Phase 0A — First-Principles Causal Spine (Writing First, Zero Props Yet):**
   - Build an unbroken deductive chain from first principles: *What does base mechanism $A$ actually do? Where is its hard boundary? What independent primitive $B$ exists? What happens when $A + B$ combine, and what exact bottleneck forces step $C$?* (Show the deduction directly through concrete nouns and verbs — never announce meta-labels for logical forms, and never collapse technical mechanisms into vague 4-word fortune-cookie slogans.)
2. **Phase 0B — Mechanistic Imagery (Derived Strictly From Phase 0A):**
   - Only *after* the writing spine is locked, design physical/spatial mechanisms whose **moving parts enact Phase 0A's exact operation** (Pass the **Hide-the-Text & Match-the-Mechanism Test**: if the writing explains on-demand catalog lookup `list -> get -> call`, the visual mechanism must enact *indexing and pulling one item on demand*, not generic "tangled wires").
   - When the aesthetic register is open, fork **3–4 genuinely distinct query-derived worlds** (`pitch-worlds`), render 1 fast proof frame per fork, and align with the user.
3. **Phase 0C — Visual & Typographic Design (Serving Phases 0A & 0B):**
   - Pair a crisp causal headline with a concrete mechanism sub-line (50–65ch editorial measure, WCAG contrast) + accurate diegetic labels inside the scene, and match lighting/audit presets to the query's chosen world.

---

## 2. Earned Choices vs. Unearned Defaults (`concept-check --query`)

- **Earned by Query (Always Valid):** Any motif, lighting key, or material native to the user's prompt or reference (glowing plasma/toruses for fusion; dark phosphor for sonar; travertine/brass for architecture; cotton paper/wood for tactile studio craft).
- **Unearned Default / Slogan Starvation (Flagged):** Unprompted stock tropes disconnected from `--query`, or `--technical` scripts that starve real mechanisms into empty poetic riddles without concrete causal clauses.

```bash
# 1. Verify technical/causal writing substance + query-conditioned visual concept
python3 -B scripts/dstack_cli.py concept-check storyboard.md --query "<user query>" --presentation --technical

# 2. Fork 4 query-derived visual worlds once the writing spine is locked
python3 -B scripts/dstack_cli.py pitch-worlds "<user query>"
```

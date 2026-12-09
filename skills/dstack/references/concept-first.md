# Stage 0 — Query-Grounded Concept Derivation & Visual Forking

> **THE IRON LAW OF `dstack`:** Mechanical green checks (`dom-audit: ok`, `pixel-audit: ok`, `console_errors: []`) only verify layout and runtime hygiene — **never** conceptual fit or visual taste. And **taste is never a hardcoded house palette or prop list**: every aesthetic, lighting key, material, and metaphor must be earned by the **user's query, domain, and references**.

---

## 1. Earned Choices vs. Unearned LLM Defaults

Nothing is globally banned or globally mandated across all queries:
- **Earned by Query (Always Valid):** Any visual motif, lighting mood, or material native to the user's prompt, subject epistemology, or reference — e.g., glowing plasma & magnetic toruses for a fusion physics query; pitch-dark bioluminescence or phosphor for deep-sea/sonar; travertine & brass for stone architecture; high-chroma neon for Tokyo nightlife; tactile paper/wood for an analog craft metaphor.
- **Unearned Default (What Causes "Slop" & "Tackiness"):** Reaching for high-probability model habits *when the user's query didn't ask for them and the subject doesn't earn them* — e.g., unprompted purple SaaS cards, unprompted hotel-lobby glass orbs, or unprompted sci-fi holograms pasted onto an unrelated topic.

Use `concept-check --query "<user query>"` to check whether abstract/stock tropes in a draft prompt are **earned by the user's query** vs **unearned filler**.

---

## 2. The Four Query-Driven Stage 0 Steps

1. **Derive From the Query First (Subject Epistemology):**
   - Ask: *What is the user's topic, intent, tone, and audience? Did they share a reference URL/file? How is this domain naturally seen, built, or experienced?* (Composes directly with `visual-essay-studio` Wave 0.)
2. **Pass the Hide-the-Text Test (For Narrative / Explainer Queries):**
   - If you hide the headline, does the visual structure or causal motion still communicate the query's specific mechanism or mood — rather than an interchangeable stock decoration that could sit on any random slide?
3. **Fork Divergent Candidate Worlds Before Full Production (`pitch-worlds` / `W0.5`):**
   - When the user hasn't locked a specific aesthetic, propose **3–4 genuinely distinct directions derived from their query** (spanning literal domain materiality, spatial/causal analogy, graphic/editorial distillation, and an uncharted wildcard free of named presets), shoot 1 fast proof frame per fork, and align with the user before building an entire multi-scene artifact.
4. **Match the Audit Preset & Manifold to the Chosen World:**
   - Choose the `pixel-audit` preset (`minimal`, `editorial`, `chromatic-poster`, `dense-instrument`, `expressive-narrative`) and optional `taste` manifold ($T^+$/$T^-$ seeded from the user's own reference or chosen proof frame) that fit **that query's world** — never force a dark or high-chroma query through a quiet-daylight filter, or vice versa.

---

## 3. Quick CLI Flow

```bash
# 1. Generate 4 orthogonal candidate world axes tailored to the user's query
python3 -B scripts/dstack_cli.py pitch-worlds "<user query>"

# 2. Check draft storyboard against unearned defaults while honoring all query-native terms
python3 -B scripts/dstack_cli.py concept-check storyboard.md --query "<user query>" --presentation

# 3. Audit rendered proof using the preset matching the user's chosen world
python3 -B scripts/dstack_cli.py pixel-audit proof.png --preset expressive-narrative
```

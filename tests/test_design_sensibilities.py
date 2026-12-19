"""Comprehensive tests for the 24-Lineage Design Sensibilities Canon, borrowable UI/motion/data blocks,
pixel-audit swiss-grid/product-ui presets, AestheticsDB canon seeds, and Playwright dom-audit --craft."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/dstack/scripts"
CLI = SCRIPTS / "dstack_cli.py"
BLOCKS = ROOT / "skills/dstack/exemplars/blocks"
REFS = ROOT / "skills/dstack/references"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import dstack_aesthetics_seeds  # noqa: E402
import dstack_tooling  # noqa: E402

from dstack_commands.audit import AUDIT_PRESETS, contrast_check, pixel_audit  # noqa: E402


def test_all_24_design_sensibilities_present_in_canon_and_grammar():
    canon = (REFS / "design-sensibilities.md").read_text(encoding="utf-8")
    grammar = (REFS / "craft-grammar.md").read_text(encoding="utf-8")
    combined = f"{canon}\n{grammar}"

    required_lineages = [
        "Müller-Brockmann",
        "Bringhurst",
        "Dondis",
        "Albers",
        "Sanzo Wada",
        "Dieter Rams",
        "Paul Rand",
        "IBM Graphic Design Guide",
        "Vignelli",
        "SBB CFF FFS",
        "Kenya Hara",
        "Tufte",
        "Susan Kare",
        "Don Norman",
        "Steve Krug",
        "Human Interface Guidelines",
        "Bret Victor",
        "WWDC 2018",
        "Refactoring UI",
        "Teenage Engineering",
        "Bloomberg Terminal",
        "Linear",
        "Stripe",
        "Emil Kowalski",
    ]
    for name in required_lineages:
        assert name in canon, f"Missing '{name}' in references/design-sensibilities.md"
        assert name in combined, f"Missing '{name}' across canon + craft-grammar"


def test_swiss_typographic_tokens_all_relational_chords_pass_wcag_aa():
    css = (BLOCKS / "swiss-typographic-tokens.css").read_text(encoding="utf-8")
    blocks: list[tuple[str, str]] = []

    root_m = re.search(r":root\s*\{([^}]+)\}", css, re.S)
    assert root_m is not None
    blocks.append(("default-wada-vermilion-bone", root_m.group(1)))

    for m in re.finditer(r'\[data-chord="([^"]+)"\]\s*\{([^}]+)\}', css, re.S):
        blocks.append((m.group(1), m.group(2)))

    assert len(blocks) == 8, f"Expected 8 relational chords, found {len(blocks)}"

    def parse_vars(body: str) -> dict[str, str]:
        return {k.strip(): v.strip() for k, v in re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", body)}

    for name, body in blocks:
        tokens = parse_vars(body)
        for key in ("--ground", "--surface", "--ink", "--muted", "--accent", "--accent-secondary"):
            assert key in tokens, f"Chord '{name}' missing token {key}"
        for fg_key, bg_key in (
            ("--ink", "--ground"),
            ("--ink", "--surface"),
            ("--muted", "--ground"),
            ("--accent", "--ground"),
            ("--accent-secondary", "--ground"),
        ):
            res = contrast_check(tokens[fg_key], tokens[bg_key])
            assert res["aa_normal"], (
                f"Chord '{name}' failed WCAG AA on {fg_key} ({tokens[fg_key]}) vs "
                f"{bg_key} ({tokens[bg_key]}): ratio={res['contrast_ratio']}"
            )


def test_js_atomic_blocks_execute_cleanly_in_node():
    node_script = f"""
    import assert from "node:assert/strict";
    import * as motion from {(BLOCKS / "fluid-ui-motion.js").as_uri()!r};
    import * as cmd from {(BLOCKS / "keyboard-command-surface.js").as_uri()!r};
    import * as data from {(BLOCKS / "tufte-data-micro.js").as_uri()!r};

    // 1. Emil Kowalski frequency gate & timing ceiling
    assert.equal(motion.shouldAnimate({{ isKeyboard: true, reducedMotion: false }}), false);
    assert.equal(motion.shouldAnimate({{ frequency: "high", reducedMotion: false }}), false);
    assert.equal(motion.shouldAnimate({{ frequency: "low", reducedMotion: true }}), false);
    assert.equal(motion.shouldAnimate({{ frequency: "low", purpose: "spatial", reducedMotion: false }}), true);
    assert.ok(motion.UI_DURATION_MS.ceiling <= 300);

    // 2. WWDC 2018 velocity projection, rubber-banding, and interruptible spring
    const proj = motion.projectVelocity(1000, 0.998);
    assert.ok(proj > 450 && proj < 550);
    const rb1 = motion.rubberBand(50, 400);
    const rb2 = motion.rubberBand(200, 400);
    assert.ok(rb1 > 0 && rb1 < 50 && rb2 > rb1 && rb2 < 200);

    const spr = motion.createSpring({{ value: 0, target: 100, response: 0.25, dampingFraction: 0.9 }});
    let stepRes = null;
    for (let i = 0; i < 120; i++) {{
      stepRes = spr.step(1 / 60);
      if (i === 10) spr.setTarget(40); // Mid-flight interruption
    }}
    assert.equal(stepRes.settled, true);
    assert.equal(stepRes.value, 40);

    // Never scale(0) on popover origin
    const pop = motion.computePopoverOrigin(
      {{ left: 20, top: 10, width: 40, height: 24 }},
      {{ left: 20, top: 40, width: 200, height: 120 }}
    );
    assert.ok(pop.initialScale >= 0.9 && pop.initialScale < 1);
    assert.ok(pop.durationMs <= 300);

    // Adjacent tooltip delay suppression
    const tips = motion.createTooltipDelayGroup({{ openDelayMs: 400, cooldownMs: 300 }});
    assert.equal(tips.getDelayMs(1000), 400);
    tips.markOpened(1000);
    assert.equal(tips.getDelayMs(1150), 0);
    assert.equal(tips.getDelayMs(1500), 400);

    // 3. Linear fuzzy command search & Apple HIG undo/redo stack
    const cmds = [
      {{ label: "Toggle Swiss Grid Overlay", shortcut: "G" }},
      {{ label: "Export SVG Specimen", shortcut: "E" }},
      {{ label: "Undo Revision", shortcut: "Cmd+Z" }},
    ];
    const filtered = cmd.filterCommands(cmds, "swgr");
    assert.equal(filtered[0].label, "Toggle Swiss Grid Overlay");

    const undo = cmd.createUndoStack("v1", {{ maxDepth: 3 }});
    undo.push("v2");
    undo.push("v3");
    assert.equal(undo.undo(), "v2");
    assert.equal(undo.redo(), "v3");
    undo.undo();
    undo.push("v2b");
    assert.equal(undo.canRedo, false);
    assert.equal(undo.state, "v2b");

    // 4. Tufte sparklines, shared-scale small multiples, Vignelli octilinear path, Susan Kare crisp icons
    const spark = data.renderSparklineSVG([12, 18, 15, 27, 24], {{ band: [14, 22], label: "Latency" }});
    assert.ok(spark.includes("<path") && spark.includes("<circle") && spark.includes('role="img"'));

    const multiples = data.renderSmallMultiples([
      {{ label: "Series A", values: [10, 20, 30] }},
      {{ label: "Series B", values: [5, 50, 45] }},
    ]);
    assert.deepEqual(multiples[0].domain, [5, 50]);
    assert.deepEqual(multiples[1].domain, [5, 50]);

    const pathStr = data.octilinearPath(10, 20, 110, 60);
    const coords = [...pathStr.matchAll(/[ML](-?\\d+(?:\\.\\d+)?) (-?\\d+(?:\\.\\d+)?)/g)].map(
      (m) => [Number(m[1]), Number(m[2])]
    );
    assert.ok(coords.length >= 2);
    for (let i = 1; i < coords.length; i++) {{
      const dx = Math.abs(coords[i][0] - coords[i - 1][0]);
      const dy = Math.abs(coords[i][1] - coords[i - 1][1]);
      assert.ok(dx < 1e-6 || dy < 1e-6 || Math.abs(dx - dy) < 1e-6, `Non-octilinear segment: ${{dx}},${{dy}}`);
    }}

    const icon = data.renderCrispIcon("command", {{ size: 16, title: "Command" }});
    assert.ok(icon.includes('viewBox="0 0 16 16"') && icon.includes('aria-label="Command"'));

    console.log(JSON.stringify({{ ok: true }}));
    """
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(proc.stdout)["ok"] is True


def test_pixel_audit_swiss_grid_and_product_ui_presets(tmp_path: Path):
    assert "swiss-grid" in AUDIT_PRESETS
    assert "product-ui" in AUDIT_PRESETS

    # High-key Swiss editorial plate: calm off-white ground + dark charcoal ink + single surgical vermilion bar
    im = Image.new("RGB", (600, 400), (244, 239, 228))
    draw = ImageDraw.Draw(im)
    draw.rectangle((40, 40, 560, 72), fill=(30, 27, 24))
    draw.rectangle((40, 96, 220, 108), fill=(182, 51, 34))
    plate = tmp_path / "swiss_plate.png"
    im.save(plate)

    res_swiss = pixel_audit(plate, preset="swiss-grid")
    assert res_swiss["ok"] is True
    assert res_swiss["preset"] == "swiss-grid"

    res_ui = pixel_audit(plate, preset="product-ui")
    assert res_ui["ok"] is True
    assert res_ui["preset"] == "product-ui"


def test_aesthetics_seeds_have_unique_slugs_and_new_design_canon():
    entries = dstack_aesthetics_seeds.WORLD_TRADITIONS
    slugs = [slug for _, slug, _, _ in entries]
    assert len(slugs) == len(set(slugs)), "Duplicate slugs detected in WORLD_TRADITIONS"

    expected_slugs = {
        "muller-brockmann-radial-arc",
        "bringhurst-classical-book-spread",
        "dondis-visual-syntax-tension",
        "albers-interaction-of-color-plates",
        "sanzo-wada-haishoku-mineral-chords",
        "dieter-rams-braun-functional-grid",
        "paul-rand-geometric-wit-system",
        "ibm-graphic-design-guide-8bar",
        "vignelli-1972-nyc-subway-diagram",
        "swiss-railway-tabular-timetable",
        "kenya-hara-ma-haptic-emptiness",
        "tufte-sparkline-small-multiples",
        "susan-kare-1984-mac-1bit-icons",
        "apple-1987-macintosh-hig-desktop",
        "bret-victor-explorable-causal-canvas",
        "refactoring-ui-boxless-hierarchy",
        "teenage-engineering-tactile-grid",
        "bloomberg-terminal-high-density-grid",
        "linear-keyboard-first-calm-chrome",
        "stripe-two-column-progressive-docs",
    }
    missing = expected_slugs - set(slugs)
    assert not missing, f"Missing expected design-canon seeds: {sorted(missing)}"


def _require_chromium() -> None:
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as driver:
        exe = os.getenv("DSTACK_TEST_CHROMIUM")
        if not exe and not Path(driver.chromium.executable_path).is_file():
            pytest.skip("Playwright Chromium not installed")


@pytest.mark.browser
def test_dom_audit_craft_passes_well_crafted_page_and_catches_slop(tmp_path: Path):
    _require_chromium()

    tokens_css = (BLOCKS / "swiss-typographic-tokens.css").read_text(encoding="utf-8")
    good_html = tmp_path / "crafted.html"
    good_html.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Crafted Swiss Specimen</title>
<style>
{tokens_css}
main {{ padding: 32px 0; }}
.header-bar {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; }}
.metrics {{ width: 100%; border-collapse: collapse; margin-top: 24px; }}
.metrics th, .metrics td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--rule); }}
.metrics td.num {{ text-align: right; }}
</style>
</head>
<body>
<main class="swiss-grid">
  <div class="span-12 band-structural header-bar">
    <div>
      <div class="label-caps">Operational Proof</div>
      <h1>Zurich Timetable Discrepancy</h1>
    </div>
    <button type="button" class="ui-btn ui-btn--primary" style="min-height:44px;">
      Command <kbd class="keycap">K</kbd>
    </button>
  </div>
  <div class="span-8">
    <p>
      Good typographic measure keeps running prose between forty-five and seventy-five characters per line so the eye returns effortlessly to the left margin without skipping lines or fighting full-viewport sprawl across wide monitors.
    </p>
    <table class="metrics">
      <thead><tr><th>Route</th><th>Scheduled</th><th>Delta</th></tr></thead>
      <tbody>
        <tr><td>IC 1 Zurich HB</td><td class="num">08:02</td><td class="num">+0.4%</td></tr>
        <tr><td>IR 36 Basel SBB</td><td class="num">08:17</td><td class="num">-1.2%</td></tr>
      </tbody>
    </table>
  </div>
  <dialog class="ui-dialog" aria-label="Command palette"></dialog>
</main>
</body>
</html>
""",
        encoding="utf-8",
    )

    good_res = dstack_tooling.run_dom_audit(
        good_html,
        out_png=tmp_path / "good.png",
        responsive=True,
        check_a11y=True,
        check_craft=True,
    )
    assert good_res["ok"] is True, json.dumps(good_res, indent=2)
    assert good_res["craft"]["ok"] is True
    assert good_res["craft"]["violation_count"] == 0
    assert good_res["craft"]["telemetry"]["has_focus_visible_css"] is True
    assert good_res["craft"]["telemetry"]["has_reduced_motion_css"] is True
    assert good_res["craft"]["telemetry"]["has_kbd_hints"] is True
    assert good_res["craft"]["telemetry"]["has_dialog_element"] is True

    # Now build an intentionally sloppy page violating every deterministic craft rule.
    slop_html = tmp_path / "slop.html"
    slop_html.write_text(
        """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Slop Fixture</title>
<style>
body { margin: 0; padding: 24px; background: #ffffff; color: #222222; font-family: Arial, sans-serif; }
*:focus { outline: none; }
.wide { width: 1320px; font-size: 14px; line-height: 1.05; }
.low-contrast { color: #b5b5b5; background: #ffffff; font-size: 14px; }
.slop-btn {
  padding: 10px 16px;
  background: #222;
  color: #fff;
  border: 0;
  transition: width 650ms ease-in;
}
@keyframes badPop { from { transform: scale(0); opacity: 0; } to { transform: scale(1); opacity: 1; } }
.box1, .box2, .box3 { border: 1px solid #999999; padding: 12px; }
.fake-btn { cursor: pointer; display: inline-block; padding: 6px; }
</style>
</head>
<body>
<main>
  <h1>Slop Check</h1>
  <p class="wide">
    This unrestrained paragraph stretches straight across thirteen hundred pixels without any typographic measure constraint and sets crushed line height so Bringhurst readers lose their place every single return sweep across the viewport while testing measure and leading simultaneously.
  </p>
  <p class="low-contrast">Low contrast muted copy failing Albers relational contrast.</p>
  <button type="button" class="slop-btn">Slow Ease-In Width</button>
  <div class="fake-btn" onclick="void 0">Fake Clickable Div</div>
  <table><tbody><tr><td>$1,420.50</td><td>98.4%</td></tr></tbody></table>
  <div class="box1"><div class="box2"><div class="box3">Nested border soup</div></div></div>
</main>
</body>
</html>
""",
        encoding="utf-8",
    )

    proc = subprocess.run(
        [
            sys.executable,
            str(CLI),
            "dom-audit",
            str(slop_html),
            "--viewport",
            "1440x900",
            "--craft",
            "--out-png",
            str(tmp_path / "slop.png"),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1
    slop_res = json.loads(proc.stdout)
    assert slop_res["ok"] is False
    assert slop_res["craft"]["ok"] is False
    fired_rules = {v["rule"] for v in slop_res["craft"]["violations"]}
    for expected in (
        "craft-measure",
        "craft-leading",
        "craft-tabular-nums",
        "craft-motion-duration",
        "craft-motion-ease-in",
        "craft-layout-animation",
        "craft-scale-zero",
        "craft-focus-stripped",
        "craft-border-soup",
        "craft-clickable-nonsemantic",
        "craft-computed-contrast",
    ):
        assert expected in fired_rules, f"Expected '{expected}' to fire; got {sorted(fired_rules)}"

(function () {
  "use strict";

  /* ------------------------------------------------------------------
   * 1. Hero 4-Surface Specimen Switcher
   * ------------------------------------------------------------------ */
  var SURFACE_SPECIMENS = {
    experience: {
      img: "assets/plates/00_agents_cinema_3d.jpg",
      width: 1400,
      height: 875,
      alt: "Playable 3D Atlas of Agentic Systems rendered with Nano Banana 3 PBR materials and Three.js.",
      title: "Experience · Playable 3D Atlas (15 Worlds)",
      cmd: "dstack_cli.py world-media \u2192 cinema-bundle \u2192 cinema-qa",
      receipt: "Orbit +32 deg / +16 deg verified · 0.4x to 2.35x dolly · counterfactual toggles",
      href: "agents-cinema.html",
      cta: "Open 3D Cinema Atlas"
    },
    persuade: {
      img: "assets/plates/19_spec_review_loop.jpg",
      width: 1400,
      height: 815,
      alt: "Tide Line coastal almanac poster undergoing v7.4.0 spec validation and 5-reviewer loop.",
      title: "Persuade · Project Spec & Review Loop (v7.4.0)",
      cmd: "dstack_cli.py spec draft \u2192 spec validate \u2192 review pack \u2192 merge",
      receipt: "spec validate: ok=true (0 errors) · 5 fresh reviewers · 2 clean rounds \u2192 CONVERGED",
      href: "demos/spec-review-loop.html",
      cta: "Open Spec & Review Loop"
    },
    operate: {
      img: "assets/plates/18_operate_invoice_discrepancy.jpg",
      width: 1400,
      height: 815,
      alt: "Operate Mode invoice price discrepancy workbench showing Treatment A, Treatment B, and mobile view.",
      title: "Operate · Invoice Discrepancy Workbench",
      cmd: "dstack_cli.py pitch-worlds --mode operate \u2192 dom-audit --responsive --a11y",
      receipt: "2 treatments over identical facts · 503 failure & retry · 0 overflows at 390px",
      href: "demos/invoice-discrepancy-operate.html",
      cta: "Open Operate Workbench"
    },
    read: {
      img: "assets/plates/20_scoped_editorial_series.jpg",
      width: 1400,
      height: 815,
      alt: "Read Mode editorial passage with live Notan contrast instrument and Estuary/Channel scoped revision.",
      title: "Read · Scoped Editorial Series Studio",
      cmd: "dstack_cli.py revise --asset cover \u2192 pixel-diff \u2192 accept-revision",
      receipt: "65ch reading measure · Notan & Delta E readout · 0.00% drift outside locked box",
      href: "demos/scoped-editorial-series.html",
      cta: "Open Scoped Series Studio"
    }
  };

  var surfaceTabs = Array.from(document.querySelectorAll(".surface-tab"));
  var heroImg = document.getElementById("hero-specimen-img");
  var heroTitle = document.getElementById("hero-specimen-title");
  var heroCmd = document.getElementById("hero-specimen-cmd");
  var heroReceipt = document.getElementById("hero-specimen-receipt");
  var heroLaunch = document.getElementById("hero-specimen-launch");

  surfaceTabs.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var key = btn.dataset.surface;
      var spec = SURFACE_SPECIMENS[key];
      if (!spec) return;
      surfaceTabs.forEach(function (t) {
        t.setAttribute("aria-selected", String(t === btn));
      });
      heroImg.src = spec.img;
      heroImg.width = spec.width;
      heroImg.height = spec.height;
      heroImg.alt = spec.alt;
      heroTitle.textContent = spec.title;
      heroCmd.textContent = spec.cmd;
      heroReceipt.textContent = spec.receipt;
      heroLaunch.href = spec.href;
      heroLaunch.textContent = spec.cta + " \u2192";
    });
  });

  /* ------------------------------------------------------------------
   * 2. Optical Darkroom Stage Showcase Filters
   * ------------------------------------------------------------------ */
  var showcaseFilters = Array.from(document.querySelectorAll("[data-showcase-filter]"));
  var showcaseCards = Array.from(document.querySelectorAll(".showcase-card"));
  var showcaseGrid = document.getElementById("showcase-grid");
  var showcaseStatus = document.getElementById("showcase-filter-status");

  showcaseFilters.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var filter = btn.dataset.showcaseFilter;
      showcaseFilters.forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === btn));
      });
      if (showcaseGrid) {
        showcaseGrid.classList.toggle("is-all-view", filter === "all");
      }
      var visibleCount = 0;
      showcaseCards.forEach(function (card) {
        var tags = (card.dataset.tags || "").split(/\s+/);
        var match = filter === "all" || tags.indexOf(filter) !== -1;
        card.hidden = !match;
        if (match) visibleCount += 1;
      });
      if (showcaseStatus) {
        showcaseStatus.textContent = "Showing " + visibleCount + " of " + showcaseCards.length + " interactive showcases";
      }
    });
  });

  /* ------------------------------------------------------------------
   * 3. Studio Proof Plates Filter & Native <dialog> Lightbox
   * ------------------------------------------------------------------ */
  var plateFilters = Array.from(document.querySelectorAll("[data-plate-filter]"));
  var plateCards = Array.from(document.querySelectorAll(".plate-card"));
  var plateStatus = document.getElementById("plate-filter-status");

  plateFilters.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var filter = btn.dataset.plateFilter;
      plateFilters.forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === btn));
      });
      var visibleCount = 0;
      plateCards.forEach(function (card) {
        var cat = card.dataset.category || "";
        var match = filter === "all" || cat === filter;
        card.hidden = !match;
        if (match) visibleCount += 1;
      });
      if (plateStatus) {
        plateStatus.textContent = "Showing " + visibleCount + " of " + plateCards.length + " proof plates";
      }
    });
  });

  var lightbox = document.getElementById("plate-lightbox");
  var lbTitle = document.getElementById("lightbox-title");
  var lbImg = document.getElementById("lightbox-img");
  var lbIndex = document.getElementById("lightbox-index");
  var lbCmd = document.getElementById("lightbox-cmd");
  var lbCategory = document.getElementById("lightbox-category");
  var lbNotes = document.getElementById("lightbox-notes");
  var lbDemo = document.getElementById("lightbox-demo-link");
  var lbPrev = document.getElementById("lightbox-prev");
  var lbNext = document.getElementById("lightbox-next");
  var activePlateIdx = 0;

  function visiblePlateCards() {
    return plateCards.filter(function (c) { return !c.hidden; });
  }

  function renderLightboxAt(card) {
    if (!card) return;
    var trigger = card.querySelector(".plate-trigger");
    var img = card.querySelector("img");
    var list = visiblePlateCards();
    var pos = list.indexOf(card);
    activePlateIdx = pos >= 0 ? pos : 0;

    lbTitle.textContent = card.dataset.title || "Studio Plate";
    lbImg.src = img.getAttribute("src");
    lbImg.alt = img.getAttribute("alt") || card.dataset.title || "Studio proof plate";
    lbIndex.textContent = "Plate " + (card.dataset.num || "") + " (" + (activePlateIdx + 1) + " of " + list.length + ")";
    lbCmd.textContent = card.dataset.cmd || "dstack_cli.py";
    lbCategory.textContent = card.dataset.catlabel || "Studio Proof";
    lbNotes.textContent = card.dataset.notes || "";

    var demoHref = card.dataset.demo || "";
    if (demoHref) {
      lbDemo.href = demoHref;
      lbDemo.hidden = false;
      lbDemo.textContent = "Open " + (card.dataset.demolabel || "Interactive Demo") + " \u2192";
    } else {
      lbDemo.hidden = true;
    }

    if (trigger) {
      trigger.dataset.lastOpened = "true";
    }
  }

  plateCards.forEach(function (card) {
    var btn = card.querySelector(".plate-trigger");
    if (!btn) return;
    btn.addEventListener("click", function () {
      renderLightboxAt(card);
      if (lightbox && typeof lightbox.showModal === "function") {
        lightbox.showModal();
      }
    });
  });

  if (lbPrev) {
    lbPrev.addEventListener("click", function () {
      var list = visiblePlateCards();
      if (!list.length) return;
      var nextPos = (activePlateIdx - 1 + list.length) % list.length;
      renderLightboxAt(list[nextPos]);
    });
  }

  if (lbNext) {
    lbNext.addEventListener("click", function () {
      var list = visiblePlateCards();
      if (!list.length) return;
      var nextPos = (activePlateIdx + 1) % list.length;
      renderLightboxAt(list[nextPos]);
    });
  }

  if (lightbox) {
    lightbox.addEventListener("keydown", function (e) {
      if (!lightbox.open) return;
      if (e.key === "ArrowLeft" && lbPrev) {
        e.preventDefault();
        lbPrev.click();
      } else if (e.key === "ArrowRight" && lbNext) {
        e.preventDefault();
        lbNext.click();
      }
    });

    // Progressive enhancement click-outside fallback when closedBy is unsupported
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      var outside = function (e, dlg) {
        var r = dlg.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      var pressedOutside = false;
      lightbox.addEventListener("pointerdown", function (e) {
        pressedOutside = outside(e, lightbox);
      });
      lightbox.addEventListener("pointerup", function (e) {
        if (pressedOutside && outside(e, lightbox)) lightbox.close();
      });
    }
  }

  /* ------------------------------------------------------------------
   * 4. Interactive 5-Group CLI Explorer
   * ------------------------------------------------------------------ */
  var CLI_GROUPS = {
    direction: {
      example: [
        "$ python3 dstack_cli.py pitch-worlds \"Resolve invoice discrepancy\" --mode operate --count 2",
        "$ python3 dstack_cli.py spec draft ./tide-line ref1.png ref2.jpg --brief \"Coastal almanac poster\" --size 1080x1350",
        "$ python3 dstack_cli.py spec validate ./tide-line"
      ].join("\n"),
      commands: [
        { name: "spec", desc: "Draft aesthetics.md, design.md, taste.md from measured references, validate rules, and check renders (v7.4.0)." },
        { name: "concept-check", desc: "Verify Stage 0 concept and causal mechanism clauses while rejecting unprompted stock defaults." },
        { name: "ladder-check", desc: "Validate multi-layer causal evolution ladders (Layer k solves X \u2192 mechanism \u2192 Layer k+1 problem)." },
        { name: "pitch-worlds", desc: "Draft 2 to 4 structurally different directions grounded in the brief (--mode operate|read|persuade|experience)." },
        { name: "dream-web", desc: "Synthesize full-page non-box web studies (watercolor, monograph, vellum) before writing CSS." },
        { name: "transmute-web", desc: "Extract WCAG 2.1 AA CSS custom properties, organic SVG masks, and zero-CDN DOM scaffold." },
        { name: "genome", desc: "Validate 6-gene Visual Genomes (B=3.0) or evolve 3 orthogonal Exploit / Crossbreed / Transgression forks." },
        { name: "collide", desc: "Pair polar aesthetic axes into 9 combinatorial recipes and 3x3 contact-sheet prompts." },
        { name: "steer", desc: "Apply 8 human steering verbs (bolder, quieter, distill, opticalize, reframe, harden, adapt, polish)." },
        { name: "design-md", desc: "Scan an existing HTML/CSS/TSX codebase into portable DESIGN.md tokens with WCAG contrast telemetry." }
      ]
    },
    review: {
      example: [
        "$ python3 dstack_cli.py review status ./tide-line",
        "$ python3 dstack_cli.py review pack ./tide-line render.png",
        "$ python3 dstack_cli.py review merge ./tide-line && python3 dstack_cli.py review resolve ./tide-line --decisions decisions.json"
      ].join("\n"),
      commands: [
        { name: "review", desc: "Run fresh-context 5-reviewer loops (pack, merge, resolve, status, spec) until two clean rounds, plus bench-plant/bench-score defect checks (v7.4.0)." },
        { name: "comp-sheet", desc: "Compile a zero-CDN interactive Comp-Sheet Arena HTML pin-up (--manifest or --blind)." },
        { name: "blind-pack", desc: "Seal 2 to 6 candidate renders into leak-free anonymous CANDIDATE X..U sheets with separated key." },
        { name: "blind-lint", desc: "Scan prompts, filenames, and reviewer packets for blinding leaks and contamination terms." },
        { name: "grade-ab", desc: "Unseal dual-pass or blind A/B human verdicts and emit deterministic KEEP / REVERT / TUNE." },
        { name: "read-proof", desc: "Pose a finite-choice comprehension ballot to check what a cold viewer actually reads." },
        { name: "lint-critique", desc: "Reject empty aesthetic adjectives and AI slop filler phrases (--unslop) in critique text." },
        { name: "diversity-check", desc: "Audit portfolio palette Delta E separation, value polarity spread, and operator entropy." },
        { name: "ledger", desc: "Append hypotheses, diagnose habit streaks, and export pstack TSV decision trails." },
        { name: "revise / accept / undo", desc: "Apply hash-verified regional edits to <style id=\"dstack-tokens\"> across series and promote or roll back." },
        { name: "critique-patch", desc: "Critique renders against canon references (gemini-4-neon or --backend local) and emit validated JSON + unified .patch diffs (v7.5.0)." },
        { name: "apply-patch", desc: "Atomically apply validated token_patch, verbatim code_hunk, and media_regen edits behind a cinema-bundle/QA rollback gate (v7.5.0)." }
      ]
    },
    checks: {
      example: [
        "$ python3 dstack_cli.py contrast \"#0E44B8\" \"#F4F0E8\"",
        "$ python3 dstack_cli.py dom-audit docs/index.html --responsive --a11y --out-png audit.png",
        "$ python3 dstack_cli.py pixel-diff before.png after.png --expect-change"
      ].join("\n"),
      commands: [
        { name: "dom-audit", desc: "Sweep 1440x900, 768x1024, and 390x844 in Playwright Chromium for 0 overflow, 0 rbush text overlaps, and a11y." },
        { name: "contrast", desc: "Measure exact WCAG 2.1 luminance ratio, CIE76 Lab Delta E, AA/AAA pass flags, and auto-suggested fg hex." },
        { name: "pixel-audit", desc: "Measure luma, grain, calm ground ratio, accent share, hue clusters, and entropy against domain presets." },
        { name: "pixel-diff", desc: "Compute pixel-level CIE76 Delta E heatmap and verify protected regions stayed unchanged." },
        { name: "gate-render", desc: "Run unified DOM/rbush + safe-zone + pixel-audit + taste/jury gate in one command." },
        { name: "safe-zone", desc: "Check aspect ratio tolerances and render deterministic safe-margin/masthead guides." },
        { name: "crop-cell", desc: "Extract a single verified cell or split all tiles from a generated 3x3 contact sheet." },
        { name: "md-ast", desc: "Parse Markdown specs via unified/remark AST into baseline intermediate representations." },
        { name: "precompute", desc: "Precompute offline ELK graphs, OKLCH/APCA scales, OpenType paths, and d3-contour geometry." }
      ]
    },
    darkroom: {
      example: [
        "$ python3 dstack_cli.py dna extract plate_a.jpg plate_b.jpg --out world_dna.json",
        "$ python3 dstack_cli.py perceive camera.jpg --mode normals --out-dir ./maps --backend local",
        "$ python3 dstack_cli.py jury render.png --spec ./tide-line --backend local"
      ].join("\n"),
      commands: [
        { name: "dna extract", desc: "Distill repeatable World DNA (Lab HEX chords, lighting, grain invariants) from reference boards." },
        { name: "shoot", desc: "Run multi-reference & multi-turn Nano Banana 3 studio shoots gated by pixel-audit and taste." },
        { name: "perceive", desc: "Extract pixel-aligned normals, metric depth, or referring segmentation masks into regions.json." },
        { name: "decompose", desc: "Split flat editorial plates into de-occluded background + native RGBA foreground layers." },
        { name: "svg-layer", desc: "Generate editable multi-layer SVG compositions with live <text> and stripped CDN imports." },
        { name: "rebake", desc: "Re-bake shadows, contact occlusion, and bounce reflections with protected region checks." },
        { name: "sandwich", desc: "Assemble a 5-plane Hybrid Z-Sandwich interactive parallax HTML viewer." },
        { name: "matte / relief", desc: "Key alpha cutouts and extract Sobel tangent-space normal, depth, and roughness maps locally." },
        { name: "taste / jury", desc: "Score candidates against T+/T- manifolds and route renders against project specs or presets." }
      ]
    },
    stage: {
      example: [
        "$ python3 dstack_cli.py portal-bundle skills/dstack/examples/gears --out working-parts.html",
        "$ python3 dstack_cli.py world-media ./world --spec media.json --backend local",
        "$ python3 dstack_cli.py cinema-bundle ./deck --out dist.html && python3 dstack_cli.py cinema-qa dist.html --out-dir ./qa"
      ].join("\n"),
      commands: [
        { name: "portal-bundle", desc: "Bundle an HTML article and scroll-aligned Three.js PortalGL figures sharing one WebGL canvas." },
        { name: "world-media", desc: "Synthesize 1K perception PBR + crevice AO, 2K 360 domes, RGBA depth plates, Omni video, and -20 LUFS Lyria audio (--backend local|gemini, inline or bundle_mode: assets)." },
        { name: "cinema-scaffold", desc: "Create a modular zero-chrome Three.js 3D Cinema project with isolated per-scene scripts." },
        { name: "cinema-bundle", desc: "Bundle cached Three.js, procedural foley audio, and all scenes into one zero-CDN HTML file." },
        { name: "cinema-qa", desc: "Capture every scene/beat and +32/+16 deg orbit frame in WebGL and verify the Studio Bus clock." },
        { name: "three-stage", desc: "Build a 2.75D volumetric stage with PMREM image-based lighting and GLSL silk refraction." },
        { name: "clay-bake", desc: "Render Three.js clay + depth, materialize textures, and project back onto orbiting 3D geometry." },
        { name: "deck", desc: "Compile Markdown outlines into zero-CDN 16:9 Optical-Cinema Keynote decks with speaker notes." }
      ]
    }
  };

  var cliTabs = Array.from(document.querySelectorAll(".cli-tab"));
  var cliCmdGrid = document.getElementById("cli-cmd-grid");
  var cliExampleCode = document.getElementById("cli-example-code");

  function renderCliGroup(groupKey) {
    var group = CLI_GROUPS[groupKey];
    if (!group || !cliCmdGrid || !cliExampleCode) return;
    cliTabs.forEach(function (t) {
      t.setAttribute("aria-selected", String(t.dataset.cliGroup === groupKey));
    });
    cliCmdGrid.innerHTML = "";
    group.commands.forEach(function (item) {
      var box = document.createElement("div");
      box.className = "cli-cmd-item";
      var codeEl = document.createElement("code");
      codeEl.textContent = item.name;
      var pEl = document.createElement("p");
      pEl.textContent = item.desc;
      box.appendChild(codeEl);
      box.appendChild(pEl);
      cliCmdGrid.appendChild(box);
    });
    cliExampleCode.textContent = group.example;
  }

  cliTabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      renderCliGroup(tab.dataset.cliGroup);
    });
  });
  renderCliGroup("direction");

  /* ------------------------------------------------------------------
   * 5. Install Tabs & Copy Buttons
   * ------------------------------------------------------------------ */
  var INSTALL_SNIPPETS = {
    antigravity: {
      title: "Install all 5 skills + JS layout/3D runtime for Antigravity App & CLI",
      code: [
        "git clone https://github.com/vamsiramakrishnan/dstack.git",
        "cd dstack",
        "./install.sh --with-runtime",
        "# Verify active install in ~/.gemini/config/skills/ and reload CLI skills via /skills reload"
      ].join("\n")
    },
    workspace: {
      title: "Install into a single project workspace (.agents/skills)",
      code: [
        "cd /path/to/your-project",
        "/path/to/dstack/install.sh --target workspace --only dstack",
        "# Automatically installs required sibling `visual-essay` into .agents/skills/"
      ].join("\n")
    },
    agents: {
      title: "Install for Codex, Claude Code, Cursor, or a custom directory",
      code: [
        "./install.sh --target codex",
        "./install.sh --target claude",
        "./install.sh --target cursor",
        "./install.sh --target /path/to/custom/skills"
      ].join("\n")
    },
    offline: {
      title: "Try the v7.5.0 CLI locally with zero API calls",
      code: [
        "python3 -m venv .venv && . .venv/bin/activate",
        "python -m pip install Pillow",
        "cli=skills/dstack/scripts/dstack_cli.py",
        "python \"$cli\" pitch-worlds \"Resolve an invoice price discrepancy\" --mode operate --count 2",
        "python \"$cli\" contrast \"#0E44B8\" \"#F4F0E8\""
      ].join("\n")
    }
  };

  var installTabs = Array.from(document.querySelectorAll("[data-install-tab]"));
  var installTitle = document.getElementById("install-panel-title");
  var installCode = document.getElementById("install-code");

  function renderInstallTab(key) {
    var data = INSTALL_SNIPPETS[key];
    if (!data || !installCode || !installTitle) return;
    installTabs.forEach(function (t) {
      t.setAttribute("aria-selected", String(t.dataset.installTab === key));
    });
    installTitle.textContent = data.title;
    installCode.textContent = data.code;
  }

  installTabs.forEach(function (t) {
    t.addEventListener("click", function () {
      renderInstallTab(t.dataset.installTab);
    });
  });
  renderInstallTab("antigravity");

  function wireCopyButton(btnId, getTextFn) {
    var btn = document.getElementById(btnId);
    if (!btn) return;
    btn.addEventListener("click", function () {
      var orig = btn.dataset.origLabel || btn.textContent;
      btn.dataset.origLabel = orig;
      var txt = getTextFn();
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(function () {
          btn.textContent = "Copied";
          setTimeout(function () { btn.textContent = orig; }, 1600);
        }).catch(function () {
          btn.textContent = "Ready";
        });
      } else {
        btn.textContent = "Copied";
        setTimeout(function () { btn.textContent = orig; }, 1600);
      }
    });
  }

  wireCopyButton("copy-hero-cmd", function () {
    var el = document.getElementById("hero-cmd-text");
    return el ? el.textContent.trim() : "./install.sh --with-runtime";
  });
  wireCopyButton("copy-install-code", function () {
    return installCode ? installCode.textContent : "";
  });
})();

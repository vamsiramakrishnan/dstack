(function () {
  "use strict";

  /* ------------------------------------------------------------------
   * 0. Compact Mobile Navigation (< 720px)
   * ------------------------------------------------------------------ */
  var masthead = document.getElementById("site-masthead");
  var navToggle = document.getElementById("nav-toggle");
  var navToggleLabel = navToggle ? navToggle.querySelector(".nav-toggle-label") : null;
  var primaryNav = document.getElementById("primary-nav");

  function closeMobileNav(restoreFocus) {
    if (!navToggle || !primaryNav || !primaryNav.classList.contains("is-open")) return;
    primaryNav.classList.remove("is-open");
    navToggle.setAttribute("aria-expanded", "false");
    if (navToggleLabel) navToggleLabel.textContent = "Menu";
    if (restoreFocus) navToggle.focus();
  }

  function openMobileNav() {
    if (!navToggle || !primaryNav) return;
    if (masthead) {
      var rect = masthead.getBoundingClientRect();
      primaryNav.style.setProperty("--mobile-nav-top", Math.round(rect.bottom) + "px");
    }
    primaryNav.classList.add("is-open");
    navToggle.setAttribute("aria-expanded", "true");
    if (navToggleLabel) navToggleLabel.textContent = "Close";
  }

  if (navToggle && primaryNav) {
    navToggle.addEventListener("click", function () {
      if (primaryNav.classList.contains("is-open")) {
        closeMobileNav(false);
      } else {
        openMobileNav();
      }
    });

    primaryNav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        closeMobileNav(false);
      });
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && primaryNav.classList.contains("is-open")) {
        e.preventDefault();
        closeMobileNav(true);
      }
    });

    document.addEventListener("pointerdown", function (e) {
      if (!primaryNav.classList.contains("is-open")) return;
      if (masthead && masthead.contains(e.target)) return;
      closeMobileNav(false);
    });

    if (typeof window.matchMedia === "function") {
      var wideMql = window.matchMedia("(min-width: 720px)");
      var onWideChange = function (ev) {
        if (ev.matches) closeMobileNav(false);
      };
      if (typeof wideMql.addEventListener === "function") {
        wideMql.addEventListener("change", onWideChange);
      } else if (typeof wideMql.addListener === "function") {
        wideMql.addListener(onWideChange);
      }
    }
  }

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
      lbDemo.removeAttribute("href");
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

    // Touch / pointer swipe navigation on lightbox plate frame
    var imgWrap = lightbox.querySelector(".lightbox-img-wrap");
    if (imgWrap) {
      var swipeStartX = null;
      var swipeStartY = null;
      var swipePointerId = null;

      imgWrap.addEventListener("pointerdown", function (e) {
        if (e.button && e.button !== 0) return;
        swipePointerId = e.pointerId;
        swipeStartX = e.clientX;
        swipeStartY = e.clientY;
      });

      imgWrap.addEventListener("pointerup", function (e) {
        if (swipePointerId !== e.pointerId || swipeStartX === null) return;
        var dx = e.clientX - swipeStartX;
        var dy = e.clientY - swipeStartY;
        swipePointerId = null;
        swipeStartX = null;
        swipeStartY = null;
        if (Math.abs(dx) >= 40 && Math.abs(dx) > Math.abs(dy) * 1.3) {
          if (dx < 0 && lbNext) lbNext.click();
          else if (dx > 0 && lbPrev) lbPrev.click();
        }
      });

      imgWrap.addEventListener("pointercancel", function () {
        swipePointerId = null;
        swipeStartX = null;
        swipeStartY = null;
      });
    }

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
   * 4. Interactive 5-Group CLI Explorer (v8.0.0 — 39 Lean Primitives)
   * ------------------------------------------------------------------ */
  var CLI_GROUPS = {
    darkroom: {
      example: "dna extract docs/assets/plates/10_master_cover_juice.jpg docs/assets/plates/11_master_cover_crush.jpg --out build/world-dna.json --backend local",
      commands: [
        { name: "dna", desc: "Distill repeatable World DNA & portable 6-slot Text-SREFs (--save-sref, dna srefs) from reference boards." },
        { name: "shoot", desc: "Run multi-reference, weighted --sref chord (--raw, --p, --optical-preset) Nano Banana 3 shoots." },
        { name: "refine", desc: "Iteratively edit Stage 1 in a stateful loop (--edit, --lock, --from-turn, --rollback-on-fail) with loop_sheet.jpg." },
        { name: "film-finish", desc: "Apply deterministic 35mm/medium-format photochemical finishing (optical softness, halation, S-curve, grain)." },
        { name: "finish-audit", desc: "Adversarial optical finish, lighting motivation, and surreal-integration critic returning PASS / REFINE_PATCH / RESHOOT_REQUIRED." },
        { name: "perceive", desc: "Extract pixel-aligned 3D normals, metric depth, or referring segmentation masks into regions.json." },
        { name: "decompose", desc: "Split flat editorial plates into de-occluded background + native RGBA foreground layers." },
        { name: "svg-layer", desc: "Generate editable multi-layer SVG compositions (--extrude-ready for Three.js SVGLoader + ExtrudeGeometry)." },
        { name: "rebake", desc: "Re-bake shadows, contact occlusion, and bounce reflections with protected region checks." },
        { name: "sandwich", desc: "Assemble a 5-plane Hybrid Z-Sandwich interactive parallax HTML viewer." },
        { name: "matte / relief", desc: "Key alpha cutouts and extract Sobel tangent-space normal, depth, and roughness maps locally." }
      ]
    },
    stage: {
      example: "bundle --addons svg,lines,rect-light,controls,env --out build/three-kit.js",
      commands: [
        { name: "omni", desc: "Full Gemini Omni 1.2 Flash video engine: 720p/1080p/4k, 16:9 & 9:16, --seamless-loop, R2V refs, extend up to 30s, --previous-interaction-id." },
        { name: "bundle", desc: "Bundle custom ES modules or zero-CDN Three.js 0.187.0 add-on kits (SVGLoader, Line2, RectAreaLight, Reflector, Water2, LUTPass, Post)." },
        { name: "world-media", desc: "Build materials, seamless 360 domes, Omni video shots/loops, and Lyria audio from a JSON spec." },
        { name: "portal-bundle", desc: "Bundle an HTML article and scroll-aligned Three.js PortalGL figures sharing one WebGL canvas." },
        { name: "cinema-scaffold", desc: "Scaffold an editable modular Three.js cinema project with shared model and shots." },
        { name: "cinema-bundle", desc: "Bundle cached Three.js, procedural foley audio, and all scenes into one zero-CDN HTML file." },
        { name: "cinema-qa", desc: "Capture every scene/beat and +32/+16 deg orbit frame in WebGL and verify the Studio Bus clock." },
        { name: "audio-flex", desc: "Bake causal band-limited Parseval envelopes and damped spring curves into 400Hz JSON for deterministic Three.js / renderAt(t) motion." }
      ]
    },
    checks: {
      example: "contrast \"#0E44B8\" \"#F4F0E8\"",
      commands: [
        { name: "dom-audit", desc: "Sweep 1440x900, 768x1024, and 390x844 in Playwright Chromium for 0 overflow, 0 rbush text overlaps, and a11y." },
        { name: "contrast", desc: "Measure exact WCAG 2.1 luminance ratio, CIE76 Lab Delta E, AA/AAA pass flags, and auto-suggested fg hex." },
        { name: "pixel-audit", desc: "Measure luma, grain, calm ground ratio, accent share, hue clusters, and entropy against domain presets." },
        { name: "pixel-diff", desc: "Compute pixel-level CIE76 Delta E heatmap and verify protected regions stayed unchanged." },
        { name: "safe-zone", desc: "Check aspect ratio tolerances and render deterministic safe-margin/masthead guides." },
        { name: "crop-cell", desc: "Extract a single verified cell or split all tiles from a generated MxN contact sheet." },
        { name: "video-qa", desc: "Verify MP4 container vs H.264 VUI Rec.709 colorimetry, grain-immune tempo (center vs periphery), flash/cadence, and audio cue sync." }
      ]
    },
    review: {
      example: "lint-critique --unslop --text \"Rim highlight shifts 18% warmer (#E4A862) while caption maintains 9.2:1 contrast.\"",
      commands: [
        { name: "comp-sheet", desc: "Compile a zero-CDN interactive Comp-Sheet Arena HTML pin-up (--manifest or --blind)." },
        { name: "blind-pack", desc: "Seal 2 to 6 candidate renders into leak-free anonymous CANDIDATE X..U sheets for fresh-context subagent judging." },
        { name: "grade-ab", desc: "Unseal blind verdicts against answer_key.json and emit deterministic KEEP / REVERT / TUNE." },
        { name: "lint-critique", desc: "Reject empty aesthetic adjectives and AI slop filler phrases (--unslop) in critique text." },
        { name: "diversity-check", desc: "Audit portfolio palette Delta E separation, value polarity spread, and operator entropy." },
        { name: "script-rehearse", desc: "Generate an offline words-only rehearsal room from .srt or edit.json (phone/stage toggle, WPM, audio sync) before rendering." },
        { name: "motion-pair", desc: "Generate a frame-aligned side-by-side video comparator with interactive ROI motion diff and optional --blind sealing." },
        { name: "listen-room", desc: "Generate a constant-gain LUFS-matched blind A/B audio room with small-speaker mono sim and isolated SFX solo." }
      ]
    },
    aesthetics: {
      example: "aesthetics-sources",
      commands: [
        { name: "aesthetics-search", desc: "Hybrid RRF style search (BM25 + text_vec/image_vec) with Lab harmony, competitive repulsion, Elo & anti-slop MMR." },
        { name: "aesthetics-compile", desc: "Compile blueprint + slots + weighted SREF chord + multimodal --attach-refs Nano Banana 3 JSON payload." },
        { name: "aesthetics-vote", desc: "Record blind A/B taste verdicts to update persistent Elo ratings in LanceDB." },
        { name: "aesthetics-verify", desc: "Render 2 unrelated 1K probe subjects via NB2-Lite and persist empirical style transfer_fidelity." },
        { name: "aesthetics-inbox", desc: "Ingest personal prompts, X bookmark JSON exports, and reference plates via Gemini 4 Helium + Decision 2." },
        { name: "aesthetics-harvest", desc: "Stream CC0/PD gap-fillers, bootstrap NB2-Lite render-proofs, Helium redistill, or auto-balance starved families." },
        { name: "aesthetics-atlas", desc: "Export a self-contained interactive 2D Visual Taste-Space Atlas HTML moodboard and live SREF chord builder." },
        { name: "aesthetics-sources", desc: "List commercially clean CC0/Public Domain visual archives with license provenance and optional DB stats." },
        { name: "aesthetics-sync", desc: "Export, pull, publish (GitHub open-data repo / Releases / Hugging Face), or remotely DuckDB-verify open Parquet/Lance bundles." }
      ]
    }
  };

  var cliTabs = Array.from(document.querySelectorAll("[data-cli-group]"));
  var cliCmdGrid = document.getElementById("cli-cmd-grid");
  var cliExampleCode = document.getElementById("cli-example-code");
  var cliGroupNote = document.getElementById("cli-group-note");

  function renderCliGroup(groupKey) {
    var group = CLI_GROUPS[groupKey];
    if (!group || !cliCmdGrid || !cliExampleCode) return;
    cliTabs.forEach(function (t) {
      t.setAttribute("aria-selected", String(t.dataset.cliGroup === groupKey));
    });
    if (cliGroupNote) {
      cliGroupNote.hidden = groupKey !== "aesthetics";
    }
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
    cliExampleCode.textContent = "python3 skills/dstack/scripts/dstack_cli.py " + group.example;
  }

  cliTabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      renderCliGroup(tab.dataset.cliGroup);
    });
  });
  renderCliGroup("darkroom");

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
    codex: {
      title: "Install for Codex from the repository root",
      code: "./install.sh --target codex"
    },
    claude: {
      title: "Install for Claude Code from the repository root",
      code: "./install.sh --target claude"
    },
    cursor: {
      title: "Install for Cursor from the repository root",
      code: "./install.sh --target cursor"
    },
    offline: {
      title: "Try the CLI from the repository root without model calls",
      code: [
        "python3 -m venv .venv && . .venv/bin/activate",
        "python -m pip install Pillow",
        "cli=skills/dstack/scripts/dstack_cli.py",
        "python \"$cli\" bundle --addons svg,lines,rect-light,controls,env --out build/three-kit.js",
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

  function wireCopyButton(btnId, codeId) {
    var btn = document.getElementById(btnId);
    var code = document.getElementById(codeId);
    var label = btn.textContent;
    var timer;
    btn.setAttribute("aria-live", "polite");
    btn.addEventListener("click", async function () {
      clearTimeout(timer);
      var text = code.textContent.trim();
      try {
        await navigator.clipboard.writeText(text);
        btn.textContent = "Copied";
      } catch {
        // Clipboard access can be unavailable in local previews or denied by the browser.
        window.getSelection().selectAllChildren(code);
        btn.textContent = "Copy manually";
      }
      timer = setTimeout(function () { btn.textContent = label; }, 2000);
    });
  }

  wireCopyButton("copy-hero-cmd", "hero-cmd-text");
  wireCopyButton("copy-cli-example", "cli-example-code");
  wireCopyButton("copy-install-code", "install-code");
})();

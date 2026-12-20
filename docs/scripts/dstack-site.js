(function () {
  "use strict";

  /* ------------------------------------------------------------------
   * 0. Tactile Motion Craft Helpers (from motion-craft-timing.js)
   * ------------------------------------------------------------------ */
  function clamp01(x) {
    return x < 0 ? 0 : x > 1 ? 1 : x;
  }

  function boilHash(step, seed) {
    var s = seed === undefined ? 1 : seed;
    var x = Math.sin(step * 127.1 + s * 311.7) * 43758.5453123;
    return x - Math.floor(x);
  }

  function boilJitter(t, seed, amp, fps) {
    var s = seed === undefined ? 1 : seed;
    var a = amp === undefined ? 1.2 : amp;
    var f = fps === undefined ? 12 : fps;
    var step = Math.floor(t * f);
    return {
      dx: (boilHash(step, s) - 0.5) * 2 * a,
      dy: (boilHash(step, s + 17) - 0.5) * 2 * a,
      rot: (boilHash(step, s + 31) - 0.5) * 0.008 * a
    };
  }

  function easeOutExpo(u) {
    var c = clamp01(u);
    return c === 1 ? 1 : 1 - Math.pow(2, -10 * c);
  }

  function drawGreasePencilRing(ctx, cx, cy, rx, ry, progress, t, opts) {
    var o = opts || {};
    var color = o.color || "#194A8D";
    var lineWidth = o.lineWidth || 3.2;
    var seed = o.seed || 7;
    var alpha = o.alpha === undefined ? 0.84 : o.alpha;
    var p = clamp01(progress);
    if (p <= 0.002) return;

    var step = Math.floor(t * 12);
    var totalAngle = Math.PI * 2.14 * p;
    var segments = Math.max(10, Math.floor(64 * p));

    ctx.save();
    ctx.globalCompositeOperation = "multiply";
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (var pass = 0; pass < 2; pass++) {
      ctx.beginPath();
      for (var i = 0; i <= segments; i++) {
        var f = i / segments;
        var ang = -Math.PI * 0.65 + totalAngle * f;
        var wob = (boilHash(step + i * 3 + pass * 19, seed) - 0.5) * 3.1;
        var rShift = 1 + 0.042 * Math.sin(ang * 2.3 + seed) + wob / Math.max(24, rx);
        var x = cx + Math.cos(ang) * rx * rShift + pass * 1.25;
        var y = cy + Math.sin(ang) * ry * rShift - pass * 0.85;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = color;
      ctx.globalAlpha = pass === 0 ? alpha : alpha * 0.4;
      ctx.lineWidth = pass === 0 ? lineWidth : lineWidth * 0.55;
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawHighlighterSwipe(ctx, x, y, w, h, progress, t, opts) {
    var o = opts || {};
    var color = o.color || "rgba(229, 185, 58, 0.42)";
    var seed = o.seed || 3;
    var p = easeOutExpo(progress);
    if (p <= 0.002) return;
    var j = boilJitter(t, seed, 0.85, 12);
    ctx.save();
    ctx.globalCompositeOperation = "multiply";
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(x + j.dx, y + 2 + j.dy);
    ctx.lineTo(x + w * p + j.dx, y - 1.5 + j.dy);
    ctx.lineTo(x + w * p - 5 + j.dx, y + h + 1.5 + j.dy);
    ctx.lineTo(x - 4 + j.dx, y + h - 1 + j.dy);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  function prefersReducedMotion() {
    return typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function withViewTransition(updateFn, opts) {
    var options = opts || {};
    if (prefersReducedMotion() || typeof document.startViewTransition !== "function") {
      updateFn();
      if (typeof options.cleanup === "function") options.cleanup();
      return null;
    }
    if (typeof options.beforeStart === "function") {
      options.beforeStart();
    }
    var vt;
    try {
      vt = document.startViewTransition(function () {
        updateFn();
      });
    } catch (_) {
      updateFn();
      if (typeof options.cleanup === "function") options.cleanup();
      return null;
    }
    if (vt && vt.finished && typeof vt.finished.catch === "function") {
      vt.finished.catch(function () {}).finally(function () {
        if (typeof options.cleanup === "function") options.cleanup();
      });
    } else if (typeof options.cleanup === "function") {
      options.cleanup();
    }
    return vt;
  }

  /* ------------------------------------------------------------------
   * 1. Masthead Scroll State, Progress Fallback & Mobile Drawer
   * ------------------------------------------------------------------ */
  var masthead = document.getElementById("site-masthead");
  var navToggle = document.getElementById("nav-toggle");
  var navToggleLabel = navToggle ? navToggle.querySelector(".nav-toggle-label") : null;
  var primaryNav = document.getElementById("primary-nav");
  var scrollProgress = masthead ? masthead.querySelector(".scroll-progress") : null;

  var nativeScrollTimeline = Boolean(
    window.CSS && typeof CSS.supports === "function" && CSS.supports("animation-timeline", "scroll()")
  );

  (function initScrollChrome() {
    var rafPending = false;
    var lastScrolled = null;

    function syncScrollChrome() {
      rafPending = false;
      var y = window.scrollY || window.pageYOffset || 0;
      if (masthead) {
        var scrolled = y > 24;
        if (scrolled !== lastScrolled) {
          masthead.classList.toggle("is-scrolled", scrolled);
          lastScrolled = scrolled;
        }
      }
      if (scrollProgress && !nativeScrollTimeline && !prefersReducedMotion()) {
        var maxScroll = document.documentElement.scrollHeight - window.innerHeight;
        var ratio = maxScroll > 0 ? Math.max(0, Math.min(1, y / maxScroll)) : 0;
        scrollProgress.style.transform = "scaleX(" + ratio.toFixed(4) + ")";
      }
    }

    window.addEventListener("scroll", function () {
      if (rafPending) return;
      rafPending = true;
      window.requestAnimationFrame(syncScrollChrome);
    }, { passive: true });
    syncScrollChrome();
  })();

  /* IntersectionObserver reveal fallback when CSS view() timeline is unsupported */
  (function initScrollRevealFallback() {
    if (prefersReducedMotion()) return;
    var hasNativeView = Boolean(
      window.CSS && typeof CSS.supports === "function" &&
      CSS.supports("(animation-timeline: view()) and (animation-range: entry)")
    );
    if (hasNativeView || typeof window.IntersectionObserver !== "function") return;

    var targets = Array.from(document.querySelectorAll(
      ".showcase-card, .skill-row, .manifesto-col"
    ));
    if (!targets.length) return;

    document.documentElement.classList.add("has-io-reveal");
    var thresholdY = window.innerHeight * 0.96;
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.remove("io-reveal-pending");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.05, rootMargin: "0px 0px -24px 0px" });

    targets.forEach(function (el) {
      var rect = el.getBoundingClientRect();
      if (rect.top > thresholdY) {
        el.classList.add("io-reveal-pending", "io-reveal-ready");
        observer.observe(el);
      }
    });
  })();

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
      if (primaryNav.classList.contains("is-open")) closeMobileNav(false);
      else openMobileNav();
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
   * 2. ACT I (Left): 12fps Tactile Grease-Pencil Ring & Ochre Highlighter
   * ------------------------------------------------------------------ */
  var heroMarkCanvas = document.getElementById("hero-mark-canvas");
  var hlPhrase = document.querySelector(".hl-phrase");
  var ringPhrase = document.querySelector(".ring-phrase");
  var boilToggle = document.getElementById("boil-toggle");

  var boilPaused = prefersReducedMotion();
  var heroVisible = true;
  var introProgress = prefersReducedMotion() ? 1 : 0;
  var introStart = null;
  var boilRafId = null;
  var lastBoilStep = -1;

  function sizeCanvasDpr(canvas) {
    if (!canvas) return null;
    var rect = canvas.getBoundingClientRect();
    var w = Math.max(1, Math.round(rect.width));
    var h = Math.max(1, Math.round(rect.height));
    var dpr = Math.min(2, window.devicePixelRatio || 1);
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    var ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx: ctx, w: w, h: h, rect: rect };
  }

  function drawHeroMarks(t) {
    if (!heroMarkCanvas || !hlPhrase) return;
    var info = sizeCanvasDpr(heroMarkCanvas);
    if (!info) return;
    var ctx = info.ctx;
    var base = info.rect;
    ctx.clearRect(0, 0, info.w, info.h);

    var p = prefersReducedMotion() ? 1 : introProgress;

    /* Ochre multiply highlighter swipe behind "parts that work." */
    var hlRects = hlPhrase.getClientRects();
    for (var i = 0; i < hlRects.length; i++) {
      var r = hlRects[i];
      if (r.width < 4 || r.height < 4) continue;
      var rx = r.left - base.left - 3;
      var ry = r.top - base.top + r.height * 0.44;
      var rw = r.width + 8;
      var rh = r.height * 0.50;
      drawHighlighterSwipe(ctx, rx, ry, rw, rh, clamp01(p * 1.15 - i * 0.12), t, {
        color: "rgba(229, 185, 58, 0.42)",
        seed: 3 + i * 7
      });
    }

    /* Hand-drawn Prussian blue grease-pencil ring around "Keep" */
    if (ringPhrase) {
      var rr = ringPhrase.getBoundingClientRect();
      if (rr.width > 6 && rr.height > 6) {
        var cx = rr.left - base.left + rr.width * 0.50;
        var cy = rr.top - base.top + rr.height * 0.53;
        var radX = rr.width * 0.54 + 3;
        var radY = rr.height * 0.47 + 3;
        drawGreasePencilRing(ctx, cx, cy, radX, radY, clamp01((p - 0.15) / 0.85), t, {
          color: "#194A8D",
          lineWidth: 2.4,
          seed: 19,
          alpha: 0.72
        });
      }
    }
  }

  function currentBoilTime() {
    if (prefersReducedMotion() || boilPaused) return 0;
    return performance.now() / 1000;
  }

  function updateBoilToggleLabel() {
    if (!boilToggle) return;
    if (prefersReducedMotion()) {
      boilToggle.hidden = true;
      return;
    }
    boilToggle.textContent = boilPaused ? "Play motion" : "Pause motion";
  }

  function boilTick(now) {
    boilRafId = null;
    if (prefersReducedMotion() || boilPaused || !heroVisible) return;

    if (introStart === null) introStart = now;
    var elapsed = (now - introStart) / 1000;
    var prevIntro = introProgress;
    introProgress = clamp01(elapsed / 0.85);

    var step = Math.floor(elapsed * 12);
    if (step !== lastBoilStep || prevIntro < 1) {
      lastBoilStep = step;
      drawHeroMarks(elapsed);
    }

    boilRafId = window.requestAnimationFrame(boilTick);
  }

  function startBoilLoop() {
    if (prefersReducedMotion() || boilPaused || !heroVisible || boilRafId !== null) return;
    boilRafId = window.requestAnimationFrame(boilTick);
  }

  if (boilToggle) {
    boilToggle.addEventListener("click", function () {
      boilPaused = !boilPaused;
      updateBoilToggleLabel();
      if (!boilPaused) {
        startBoilLoop();
      } else {
        if (boilRafId !== null) {
          window.cancelAnimationFrame(boilRafId);
          boilRafId = null;
        }
        drawHeroMarks(0);
      }
    });
  }

  updateBoilToggleLabel();

  if (prefersReducedMotion()) {
    drawHeroMarks(0);
  } else {
    window.requestAnimationFrame(function () {
      drawHeroMarks(0);
      startBoilLoop();
    });
  }

  var resizeTimer;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      drawHeroMarks(currentBoilTime());
    }, 60);
  }, { passive: true });

  var coverSection = document.querySelector(".cover-act");
  if (coverSection && typeof window.IntersectionObserver === "function") {
    var heroObs = new IntersectionObserver(function (entries) {
      heroVisible = entries[0] ? entries[0].isIntersecting : true;
      if (heroVisible && !boilPaused && !prefersReducedMotion()) {
        startBoilLoop();
      }
    }, { threshold: 0.02 });
    heroObs.observe(coverSection);
  }

  /* ------------------------------------------------------------------
   * 3. GRAFT #1 — Interactive Optical Split-Wipe Comparator & 2x Loupe
   * ------------------------------------------------------------------ */
  var SURFACE_PAIRS = {
    experience: {
      imgA: "assets/plates/13_atelier_beaded_rangefinder.jpg",
      imgB: "assets/plates/15_nb3_perceive_3d_normals.jpg",
      width: 787,
      height: 1400,
      fit: "cover",
      posX: 0.5,
      posY: 0.56,
      altA: "Machined brass rangefinder with Huichol glass beadwork on travertine stone in raking studio light.",
      altB: "Pixel-aligned tangent-space 3D surface normals of the brass rangefinder camera inferred via dstack perceive.",
      labelA: "A \u00b7 ALBEDO STILL (2K)",
      labelB: "B \u00b7 PERCEIVED 3D NORMALS",
      title: "Experience \u00b7 Albedo vs. Perceived 3D Normals & Playable Atlas",
      cmd: "perceive --mode normals \u00b7 world-media \u2192 cinema-bundle \u2192 cinema-qa",
      receipt: "Pixel-aligned 1530\u00d72720 normals \u00b7 Orbit +32 deg / +16 deg verified \u00b7 0.4x to 2.35x dolly",
      href: "agents-cinema.html",
      cta: "Open 3D Cinema Atlas"
    },
    persuade: {
      imgA: "assets/plates/10_master_cover_juice.jpg",
      imgB: "assets/plates/11_master_cover_crush.jpg",
      width: 1045,
      height: 1400,
      fit: "cover",
      posX: 0.5,
      posY: 0.34,
      altA: "JUICE editorial cover proof with cobalt backdrop and blood-orange caustics.",
      altB: "CRUSH editorial cover proof with amber backdrop and pomegranate specular drip.",
      labelA: "A \u00b7 JUICE MASTER",
      labelB: "B \u00b7 CRUSH MASTER",
      title: "Persuade \u00b7 Chromatic Cover Dyads & Spec Review Loop (v7.4.0)",
      cmd: "pixel-audit --preset chromatic-poster \u00b7 spec validate \u2192 review pack",
      receipt: "Two-hue separation Delta E >= 40 \u00b7 5 fresh reviewers \u00b7 2 clean rounds \u2192 CONVERGED",
      href: "demos/spec-review-loop.html",
      cta: "Open Spec & Review Loop"
    },
    operate: {
      imgA: "assets/plates/18_operate_invoice_discrepancy.jpg",
      imgB: "assets/plates/19_spec_review_loop.jpg",
      width: 1400,
      height: 815,
      fit: "contain",
      posX: 0.5,
      posY: 0.5,
      altA: "Operate Mode invoice price discrepancy workbench showing Treatment A, Treatment B, and mobile view.",
      altB: "Project Spec and Fresh-Reviewer Loop showing 8x8 A1:H8 findings and converged blind gate.",
      labelA: "A \u00b7 SPLIT LEDGER",
      labelB: "B \u00b7 MEASURED GATE",
      title: "Operate \u00b7 Invoice Discrepancy Workbench vs. Measured Spec Gate",
      cmd: "pitch-worlds --mode operate \u2192 dom-audit --responsive --a11y",
      receipt: "2 treatments over identical PO-88210 facts \u00b7 HTTP 503 retry \u00b7 0 overflows at 390px",
      href: "demos/invoice-discrepancy-operate.html",
      cta: "Open Operate Workbench"
    },
    read: {
      imgA: "assets/plates/20_scoped_editorial_series.jpg",
      imgB: "assets/plates/17_image_first_web_transmutation.jpg",
      width: 1400,
      height: 815,
      fit: "contain",
      posX: 0.5,
      posY: 0.5,
      altA: "Read Mode Scoped Editorial Series Studio showing Estuary and Channel editions and region locks.",
      altB: "Saturday Morning Run Watercolor Field Atlas transmuted into live responsive SVG DOM.",
      labelA: "A \u00b7 SCOPED SERIES",
      labelB: "B \u00b7 TRANSMUTED DOM",
      title: "Read \u00b7 Scoped Editorial Series vs. Image-First Transmutation",
      cmd: "revise --asset cover \u2192 pixel-diff \u00b7 dream-web \u2192 transmute-web",
      receipt: "65ch reading measure \u00b7 15.42:1 WCAG AA tokens \u00b7 0.00% drift outside locked box",
      href: "demos/scoped-editorial-series.html",
      cta: "Open Scoped Series Studio"
    }
  };

  var shutterStage = document.getElementById("shutter-stage");
  var vernierRuler = document.getElementById("vernier-ruler");
  var shutterImgA = document.getElementById("shutter-img-a");
  var shutterImgB = document.getElementById("shutter-img-b");
  var shutterLabelA = document.getElementById("shutter-label-a");
  var shutterLabelB = document.getElementById("shutter-label-b");
  var shutterBlade = document.getElementById("shutter-blade");
  var shutterReadout = document.getElementById("shutter-readout");
  var loupeToggle = document.getElementById("loupe-toggle");
  var shutterLoupe = document.getElementById("shutter-loupe");
  var loupeViewA = document.getElementById("loupe-view-a");
  var loupeViewB = document.getElementById("loupe-view-b");
  var loupeCut = document.getElementById("loupe-cut");

  var heroTitle = document.getElementById("hero-specimen-title");
  var heroCmd = document.getElementById("hero-specimen-cmd");
  var heroReceipt = document.getElementById("hero-specimen-receipt");
  var heroLaunch = document.getElementById("hero-specimen-launch");
  var heroLaunchLabel = heroLaunch ? heroLaunch.querySelector(".btn-label") : null;
  var surfaceTabs = Array.from(document.querySelectorAll(".surface-tab"));

  var activeSurfaceKey = "experience";
  var splitPercent = 52;
  var loupeEnabled = false;
  var LOUPE_SIZE = 176;
  var LOUPE_ZOOM = 2;

  function setSplitPercent(pct) {
    var clamped = Math.max(6, Math.min(94, pct));
    splitPercent = clamped;
    var pctStr = clamped.toFixed(2) + "%";
    if (shutterStage) {
      shutterStage.style.setProperty("--split", pctStr);
    }
    if (vernierRuler) {
      vernierRuler.style.setProperty("--split", pctStr);
    }
    if (shutterBlade) {
      shutterBlade.setAttribute("aria-valuenow", String(Math.round(clamped)));
    }
    if (shutterReadout) {
      shutterReadout.textContent = Math.round(clamped) + "%";
    }
  }

  function syncLoupeImages() {
    var spec = SURFACE_PAIRS[activeSurfaceKey];
    if (!spec || !loupeViewA || !loupeViewB) return;
    loupeViewA.style.backgroundImage = "url('" + spec.imgA + "')";
    loupeViewB.style.backgroundImage = "url('" + spec.imgB + "')";
  }

  function updateLoupeAt(clientX, clientY) {
    if (!loupeEnabled || !shutterStage || !shutterLoupe) return;
    var spec = SURFACE_PAIRS[activeSurfaceKey];
    if (!spec) return;
    var rect = shutterStage.getBoundingClientRect();
    var px = clientX - rect.left;
    var py = clientY - rect.top;
    if (px < 0 || py < 0 || px > rect.width || py > rect.height) {
      shutterLoupe.classList.remove("is-visible");
      return;
    }

    var nw = (shutterImgA && shutterImgA.naturalWidth) || spec.width;
    var nh = (shutterImgA && shutterImgA.naturalHeight) || spec.height;
    var scale = spec.fit === "contain"
      ? Math.min(rect.width / nw, rect.height / nh)
      : Math.max(rect.width / nw, rect.height / nh);
    var rw = nw * scale;
    var rh = nh * scale;
    var ox = (rect.width - rw) * spec.posX;
    var oy = (rect.height - rh) * spec.posY;
    var ix = px - ox;
    var iy = py - oy;

    var bgW = rw * LOUPE_ZOOM;
    var bgH = rh * LOUPE_ZOOM;
    var bgX = (LOUPE_SIZE / 2) - (ix * LOUPE_ZOOM);
    var bgY = (LOUPE_SIZE / 2) - (iy * LOUPE_ZOOM);
    var bgSize = bgW.toFixed(1) + "px " + bgH.toFixed(1) + "px";
    var bgPos = bgX.toFixed(1) + "px " + bgY.toFixed(1) + "px";

    loupeViewA.style.backgroundSize = bgSize;
    loupeViewA.style.backgroundPosition = bgPos;
    loupeViewB.style.backgroundSize = bgSize;
    loupeViewB.style.backgroundPosition = bgPos;

    var bladeX = (splitPercent / 100) * rect.width;
    var localBladeX = bladeX - (px - LOUPE_SIZE / 2);
    var clampedCut = Math.max(0, Math.min(LOUPE_SIZE, localBladeX));
    loupeViewA.style.clipPath = "inset(0 " + (LOUPE_SIZE - clampedCut).toFixed(1) + "px 0 0)";

    if (loupeCut) {
      if (localBladeX > 2 && localBladeX < LOUPE_SIZE - 2) {
        loupeCut.style.display = "block";
        loupeCut.style.left = localBladeX.toFixed(1) + "px";
      } else {
        loupeCut.style.display = "none";
      }
    }

    shutterLoupe.style.transform =
      "translate3d(" + (px - LOUPE_SIZE / 2).toFixed(1) + "px, " + (py - LOUPE_SIZE / 2).toFixed(1) + "px, 0)";
    shutterLoupe.classList.add("is-visible");
  }

  function applySurfacePair(key, animate) {
    var spec = SURFACE_PAIRS[key];
    if (!spec || !shutterStage) return;
    activeSurfaceKey = key;

    surfaceTabs.forEach(function (t) {
      t.setAttribute("aria-selected", String(t.dataset.surface === key));
    });

    var apply = function () {
      shutterStage.dataset.fit = spec.fit;
      shutterStage.style.setProperty("--img-pos-x", Math.round(spec.posX * 100) + "%");
      shutterStage.style.setProperty("--img-pos-y", Math.round(spec.posY * 100) + "%");

      shutterImgA.src = spec.imgA;
      shutterImgA.width = spec.width;
      shutterImgA.height = spec.height;
      shutterImgA.alt = spec.altA;

      shutterImgB.src = spec.imgB;
      shutterImgB.width = spec.width;
      shutterImgB.height = spec.height;
      shutterImgB.alt = spec.altB;

      if (shutterLabelA) shutterLabelA.textContent = spec.labelA;
      if (shutterLabelB) shutterLabelB.textContent = spec.labelB;
      if (heroTitle) heroTitle.textContent = spec.title;
      if (heroCmd) heroCmd.textContent = spec.cmd;
      if (heroReceipt) heroReceipt.textContent = spec.receipt;
      if (heroLaunch) heroLaunch.href = spec.href;
      if (heroLaunchLabel) {
        heroLaunchLabel.textContent = spec.cta;
      } else if (heroLaunch) {
        heroLaunch.textContent = spec.cta + " \u2192";
      }
      syncLoupeImages();
    };

    if (!animate) {
      apply();
      return;
    }

    withViewTransition(apply, {
      beforeStart: function () {
        shutterStage.style.viewTransitionName = "shutter-stage";
      },
      cleanup: function () {
        shutterStage.style.viewTransitionName = "";
      }
    });
  }

  surfaceTabs.forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (btn.getAttribute("aria-selected") === "true") return;
      applySurfacePair(btn.dataset.surface, true);
    });
  });

  if (loupeToggle && shutterStage && shutterLoupe) {
    loupeToggle.addEventListener("click", function () {
      loupeEnabled = !loupeEnabled;
      loupeToggle.setAttribute("aria-pressed", String(loupeEnabled));
      shutterStage.classList.toggle("loupe-active", loupeEnabled);
      if (!loupeEnabled) {
        shutterLoupe.classList.remove("is-visible");
      } else {
        syncLoupeImages();
        var rect = shutterStage.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          updateLoupeAt(rect.left + rect.width * (splitPercent / 100), rect.top + rect.height * 0.48);
        }
      }
    });
  }

  if (shutterStage && shutterBlade) {
    var draggingShutter = false;
    var activePointerId = null;

    function updateSplitFromClientX(clientX) {
      var rect = shutterStage.getBoundingClientRect();
      if (!rect.width) return;
      var pct = ((clientX - rect.left) / rect.width) * 100;
      setSplitPercent(pct);
    }

    shutterStage.addEventListener("pointerdown", function (e) {
      if (e.button && e.button !== 0) return;
      draggingShutter = true;
      activePointerId = e.pointerId;
      shutterStage.classList.add("is-dragging");
      if (typeof shutterStage.setPointerCapture === "function") {
        try { shutterStage.setPointerCapture(e.pointerId); } catch (_) {}
      }
      updateSplitFromClientX(e.clientX);
      if (loupeEnabled) updateLoupeAt(e.clientX, e.clientY);
    });

    shutterStage.addEventListener("pointermove", function (e) {
      if (draggingShutter && e.pointerId === activePointerId) {
        updateSplitFromClientX(e.clientX);
      }
      if (loupeEnabled && (e.pointerType !== "touch" || draggingShutter)) {
        updateLoupeAt(e.clientX, e.clientY);
      }
    });

    function endShutterDrag(e) {
      if (!draggingShutter || (activePointerId !== null && e.pointerId !== activePointerId)) return;
      draggingShutter = false;
      activePointerId = null;
      shutterStage.classList.remove("is-dragging");
      if (typeof shutterStage.releasePointerCapture === "function") {
        try { shutterStage.releasePointerCapture(e.pointerId); } catch (_) {}
      }
    }

    shutterStage.addEventListener("pointerup", endShutterDrag);
    shutterStage.addEventListener("pointercancel", endShutterDrag);
    shutterStage.addEventListener("pointerleave", function () {
      if (shutterLoupe && !draggingShutter) shutterLoupe.classList.remove("is-visible");
    });

    shutterBlade.addEventListener("keydown", function (e) {
      var step = e.shiftKey ? 10 : 3;
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        setSplitPercent(splitPercent - step);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        setSplitPercent(splitPercent + step);
      } else if (e.key === "Home") {
        e.preventDefault();
        setSplitPercent(6);
      } else if (e.key === "End") {
        e.preventDefault();
        setSplitPercent(94);
      }
    });
  }

  applySurfacePair("experience", false);
  setSplitPercent(52);

  /* 8-Exemplar Turn-1 Calibration Ribbon Live Readout */
  var exemplarSlices = Array.from(document.querySelectorAll(".exemplar-slice"));
  var exemplarStatusLive = document.getElementById("exemplar-status-live");
  exemplarSlices.forEach(function (slice) {
    var updateExemplar = function () {
      exemplarSlices.forEach(function (el) {
        el.classList.toggle("is-active", el === slice);
      });
      if (!exemplarStatusLive) return;
      exemplarStatusLive.textContent =
        slice.dataset.exCode + " \u00b7 " + slice.dataset.exName + " \u00b7 " + slice.dataset.exBlock;
    };
    slice.addEventListener("mouseenter", updateExemplar);
    slice.addEventListener("focus", updateExemplar);
    slice.addEventListener("click", updateExemplar);
  });

  /* ------------------------------------------------------------------
   * 4. ACT II: Scroll-Pinned Monograph Chapter Synchronizer
   * ------------------------------------------------------------------ */
  var WORKFLOW_PLATES = {
    "01": {
      img: "assets/plates/07_muse_8plate_editorial_series.jpg",
      w: 1400,
      h: 958,
      alt: "MUSE eight-plate editorial series spanning light and dark polarities",
      code: "FIG. 01 \u00b7 PROPOSE",
      cmd: "pitch-worlds \u00b7 dream-web \u00b7 genome",
      title: "Coordinated structural alternatives across opposing light and dark polarities",
      desc: "Render structurally different directions over identical data before committing tokens or layout geometry.",
      marker: "8 DIRECTIONAL POLARITIES",
      ring: { cx: 292, cy: 195, rx: 116, ry: 78 },
      tether: { x1: 392, y1: 145, x2: 520, y2: 74 }
    },
    "02": {
      img: "assets/plates/06_visual_genome_blind_pinup.jpg",
      w: 1400,
      h: 655,
      alt: "Sealed blind pin-up comparing Candidate X, Candidate Y, and Candidate Z",
      code: "FIG. 02 \u00b7 CHOOSE",
      cmd: "comp-sheet --blind \u00b7 read-proof",
      title: "Anonymous X, Y, Z blind pin-up with sealed answer key",
      desc: "Judge candidates cold without label bias and record the designer's exact reasoning verbatim.",
      marker: "SEALED X / Y / Z VOTE",
      ring: { cx: 298, cy: 198, rx: 94, ry: 88 },
      tether: { x1: 378, y1: 145, x2: 518, y2: 78 }
    },
    "03": {
      img: "assets/plates/17_image_first_web_transmutation.jpg",
      w: 1400,
      h: 815,
      alt: "Dream to Decompose to Live Responsive DOM transmutation proof sheet",
      code: "FIG. 03 \u00b7 GROUND (v7.4)",
      cmd: "spec draft \u2192 spec validate",
      title: "Measured image studies distilled into aesthetics.md, design.md, and taste.md",
      desc: "Lock contrast bounds, typography measures, and user-owned intent rows before building the delivery surface.",
      marker: "0 SPEC ERRORS \u00b7 15.42:1",
      ring: { cx: 430, cy: 215, rx: 122, ry: 95 },
      tether: { x1: 495, y1: 132, x2: 535, y2: 74 }
    },
    "04": {
      img: "assets/plates/19_spec_review_loop.jpg",
      w: 1400,
      h: 815,
      alt: "Project Spec and Fresh-Reviewer Review Loop proof sheet",
      code: "FIG. 04 \u00b7 BUILD & REVIEW (v7.4)",
      cmd: "jury --spec \u00b7 review pack/merge",
      title: "Five isolated fresh reviewers on an 8\u00d78 A1:H8 coordinate grid",
      desc: "Two consecutive clean rounds on the same render and spec close the review with deterministic receipts.",
      marker: "8x8 A1:H8 GRID GATE",
      ring: { cx: 222, cy: 205, rx: 112, ry: 92 },
      tether: { x1: 320, y1: 148, x2: 516, y2: 78 }
    },
    "05": {
      img: "assets/plates/20_scoped_editorial_series.jpg",
      w: 1400,
      h: 815,
      alt: "Read Mode Scoped Editorial Series Studio composite proof sheet",
      code: "FIG. 05 \u00b7 REVISE",
      cmd: "review challenge \u00b7 pixel-diff \u00b7 accept",
      title: "Opposite-order blind challenge & 0.00% drift outside locked regions",
      desc: "Keep the original on a split verdict and promote a design lesson only after explicit approval.",
      marker: "0.00% PROTECTED DRIFT",
      ring: { cx: 365, cy: 196, rx: 118, ry: 88 },
      tether: { x1: 455, y1: 130, x2: 528, y2: 74 }
    }
  };

  var workflowSteps = Array.from(document.querySelectorAll("#workflow-chapters .loop-step"));
  var stepJumpBtns = Array.from(document.querySelectorAll("[data-step-jump]"));
  var wfImg = document.getElementById("workflow-figure-img");
  var wfCode = document.getElementById("workflow-fig-code");
  var wfCmd = document.getElementById("workflow-fig-cmd");
  var wfTitle = document.getElementById("workflow-fig-title");
  var wfDesc = document.getElementById("workflow-fig-desc");
  var wfMarker = document.getElementById("workflow-marker-note");
  var wfRing = document.getElementById("wf-ring");
  var wfTether = document.getElementById("wf-tether");
  var wfDot = document.getElementById("wf-dot");
  var activeWorkflowStep = "01";

  function setWorkflowStep(stepKey) {
    var data = WORKFLOW_PLATES[stepKey];
    if (!data || stepKey === activeWorkflowStep) return;
    activeWorkflowStep = stepKey;

    workflowSteps.forEach(function (el) {
      el.classList.toggle("is-active", el.dataset.step === stepKey);
    });
    stepJumpBtns.forEach(function (btn) {
      btn.setAttribute("aria-pressed", String(btn.dataset.stepJump === stepKey));
    });

    if (wfImg) {
      wfImg.src = data.img;
      wfImg.width = data.w;
      wfImg.height = data.h;
      wfImg.alt = data.alt;
    }
    if (wfCode) wfCode.textContent = data.code;
    if (wfCmd) wfCmd.textContent = data.cmd;
    if (wfTitle) wfTitle.textContent = data.title;
    if (wfDesc) wfDesc.textContent = data.desc;
    if (wfMarker) wfMarker.textContent = data.marker;
    if (wfRing) {
      wfRing.setAttribute("cx", String(data.ring.cx));
      wfRing.setAttribute("cy", String(data.ring.cy));
      wfRing.setAttribute("rx", String(data.ring.rx));
      wfRing.setAttribute("ry", String(data.ring.ry));
    }
    if (wfTether) {
      wfTether.setAttribute("x1", String(data.tether.x1));
      wfTether.setAttribute("y1", String(data.tether.y1));
      wfTether.setAttribute("x2", String(data.tether.x2));
      wfTether.setAttribute("y2", String(data.tether.y2));
    }
    if (wfDot) {
      wfDot.setAttribute("cx", String(data.tether.x2));
      wfDot.setAttribute("cy", String(data.tether.y2));
    }
  }

  workflowSteps.forEach(function (stepEl) {
    stepEl.addEventListener("click", function () {
      setWorkflowStep(stepEl.dataset.step);
    });
    stepEl.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        setWorkflowStep(stepEl.dataset.step);
      }
    });
  });

  stepJumpBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      setWorkflowStep(btn.dataset.stepJump);
    });
  });

  if (workflowSteps.length && typeof window.IntersectionObserver === "function") {
    var stepObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          setWorkflowStep(entry.target.dataset.step);
        }
      });
    }, { rootMargin: "-30% 0px -48% 0px", threshold: 0.1 });

    workflowSteps.forEach(function (el) {
      stepObs.observe(el);
    });
  }

  /* ------------------------------------------------------------------
   * 5. ACT III: Showcases Filter
   * ------------------------------------------------------------------ */
  var showcaseFilters = Array.from(document.querySelectorAll("[data-showcase-filter]"));
  var showcaseCards = Array.from(document.querySelectorAll(".showcase-card"));
  var showcaseGrid = document.getElementById("showcase-grid");
  var showcaseStatus = document.getElementById("showcase-filter-status");

  showcaseFilters.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var filter = btn.dataset.showcaseFilter;
      if (btn.getAttribute("aria-pressed") === "true") return;

      showcaseFilters.forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === btn));
      });

      withViewTransition(function () {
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
      }, {
        beforeStart: function () {
          showcaseCards.forEach(function (card, idx) {
            card.style.viewTransitionName = "sc-" + idx;
            card.style.viewTransitionClass = "filter-card";
          });
        },
        cleanup: function () {
          showcaseCards.forEach(function (card) {
            card.style.viewTransitionName = "";
            card.style.viewTransitionClass = "";
          });
        }
      });
    });
  });

  /* ------------------------------------------------------------------
   * 6. GRAFT #2 — ACT IV: 35mm Contact-Sheet Filmstrip & Museum Lightbox
   * ------------------------------------------------------------------ */
  var plateFilters = Array.from(document.querySelectorAll("[data-plate-filter]"));
  var plateCards = Array.from(document.querySelectorAll(".plate-card"));
  var platesStrip = document.getElementById("plates-grid");
  var plateStatus = document.getElementById("plate-filter-status");
  var stripPrev = document.getElementById("strip-prev");
  var stripNext = document.getElementById("strip-next");

  var stripDragged = false;

  if (platesStrip) {
    var isDown = false;
    var startX = 0;
    var startScroll = 0;

    platesStrip.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "touch" || (e.button && e.button !== 0)) return;
      isDown = true;
      stripDragged = false;
      startX = e.clientX;
      startScroll = platesStrip.scrollLeft;
    });

    window.addEventListener("pointermove", function (e) {
      if (!isDown) return;
      var dx = e.clientX - startX;
      if (Math.abs(dx) > 6) {
        stripDragged = true;
        platesStrip.classList.add("is-grabbing");
        platesStrip.scrollLeft = startScroll - dx;
      }
    });

    window.addEventListener("pointerup", function () {
      if (!isDown) return;
      isDown = false;
      platesStrip.classList.remove("is-grabbing");
      setTimeout(function () { stripDragged = false; }, 0);
    });

    if (stripPrev) {
      stripPrev.addEventListener("click", function () {
        var step = Math.max(300, Math.round(platesStrip.clientWidth * 0.65));
        platesStrip.scrollBy({ left: -step, behavior: prefersReducedMotion() ? "auto" : "smooth" });
      });
    }

    if (stripNext) {
      stripNext.addEventListener("click", function () {
        var step = Math.max(300, Math.round(platesStrip.clientWidth * 0.65));
        platesStrip.scrollBy({ left: step, behavior: prefersReducedMotion() ? "auto" : "smooth" });
      });
    }
  }

  plateFilters.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var filter = btn.dataset.plateFilter;
      if (btn.getAttribute("aria-pressed") === "true") return;

      plateFilters.forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === btn));
      });

      withViewTransition(function () {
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
        if (platesStrip) {
          platesStrip.scrollLeft = 0;
        }
      });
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

  var cachedDisplayTransitionSupport;
  function canTransitionDisplay() {
    if (cachedDisplayTransitionSupport !== undefined) return cachedDisplayTransitionSupport;
    if (!(window.CSS && CSS.supports("transition-behavior", "allow-discrete")) || !document.body) {
      return false;
    }
    var probe = document.createElement("div");
    probe.style.cssText = "transition: display 1s allow-discrete !important; display: block;";
    document.body.appendChild(probe);
    window.getComputedStyle(probe).display;
    probe.style.display = "none";
    cachedDisplayTransitionSupport = window.getComputedStyle(probe).display === "block";
    probe.remove();
    return cachedDisplayTransitionSupport;
  }

  function supportsTopLayerExit() {
    return Boolean(window.CSS && CSS.supports("overlay", "auto") && canTransitionDisplay());
  }

  function closeLightboxAnimated() {
    if (!lightbox || !lightbox.open) return;
    if (prefersReducedMotion() || supportsTopLayerExit()) {
      lightbox.close();
      return;
    }
    lightbox.setAttribute("data-closing", "");
    var anims = typeof lightbox.getAnimations === "function"
      ? lightbox.getAnimations({ subtree: true })
      : [];
    if (!anims.length) {
      lightbox.removeAttribute("data-closing");
      lightbox.close();
      return;
    }
    Promise.race([
      Promise.allSettled(anims.map(function (a) { return a.finished; })),
      new Promise(function (resolve) { setTimeout(resolve, 450); })
    ]).then(function () {
      if (!lightbox.hasAttribute("data-closing")) return;
      lightbox.removeAttribute("data-closing");
      if (lightbox.open) lightbox.close();
    });
  }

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

  function openLightboxFromCard(card) {
    if (!lightbox || typeof lightbox.showModal !== "function") return;
    var thumbImg = card.querySelector("img");
    if (prefersReducedMotion() || typeof document.startViewTransition !== "function" || !thumbImg) {
      renderLightboxAt(card);
      lightbox.showModal();
      return;
    }
    thumbImg.style.viewTransitionName = "active-plate";
    lightbox.setAttribute("data-vt-morph", "");
    var vt;
    try {
      vt = document.startViewTransition(function () {
        thumbImg.style.viewTransitionName = "";
        lbImg.style.viewTransitionName = "active-plate";
        renderLightboxAt(card);
        lightbox.showModal();
      });
    } catch (_) {
      thumbImg.style.viewTransitionName = "";
      lbImg.style.viewTransitionName = "";
      lightbox.removeAttribute("data-vt-morph");
      renderLightboxAt(card);
      lightbox.showModal();
      return;
    }
    if (vt && vt.finished && typeof vt.finished.catch === "function") {
      vt.finished.catch(function () {}).finally(function () {
        thumbImg.style.viewTransitionName = "";
        lbImg.style.viewTransitionName = "";
        lightbox.removeAttribute("data-vt-morph");
      });
    }
  }

  function stepLightbox(delta) {
    var list = visiblePlateCards();
    if (!list.length) return;
    var nextPos = (activePlateIdx + delta + list.length) % list.length;
    var nextCard = list[nextPos];
    withViewTransition(function () {
      renderLightboxAt(nextCard);
    }, {
      beforeStart: function () {
        lbImg.style.viewTransitionName = "active-plate";
      },
      cleanup: function () {
        lbImg.style.viewTransitionName = "";
      }
    });
  }

  plateCards.forEach(function (card) {
    var btn = card.querySelector(".plate-trigger");
    if (!btn) return;
    btn.addEventListener("click", function () {
      if (stripDragged) return;
      openLightboxFromCard(card);
    });
  });

  if (lbPrev) lbPrev.addEventListener("click", function () { stepLightbox(-1); });
  if (lbNext) lbNext.addEventListener("click", function () { stepLightbox(1); });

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

    lightbox.addEventListener("cancel", function (e) {
      if (prefersReducedMotion() || supportsTopLayerExit()) return;
      e.preventDefault();
      closeLightboxAnimated();
    });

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
        if (pressedOutside && outside(e, lightbox)) closeLightboxAnimated();
      });
    }
  }

  /* ------------------------------------------------------------------
   * 7. ACT V: Interactive 5-Group CLI Dictionary (v8.2.0 — 46 Lean Primitives)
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
        { name: "audio-flex", desc: "Bake causal band-limited Parseval envelopes and damped spring curves into 400Hz JSON for deterministic Three.js / renderAt(t) motion." },
        { name: "solve", desc: "Deterministic 2-bone/FABRIK IK, 15-axis SAT OBB clearance, COM stability, 6-viewpoint scorer & 2D light/shadow/part-ID/SVG guide emitter." },
        { name: "dag", desc: "Hermetic multi-backend (python/node/dstack/command) topological DAG runner with SHA-256 content-addressed cache & RERUN.md bundle export." },
        { name: "workbench", desc: "Live Director's Workbench (loopback server + standalone HTML) with JSON-Pointer params, WCAG badges, spatial pin snapshots & split-wipe diff." }
      ]
    },
    checks: {
      example: "contrast \"#0E44B8\" \"#F4F0E8\"",
      commands: [
        { name: "dom-audit", desc: "Sweep 1440x900, 768x1024, and 390x844 in Playwright Chromium for 0 overflow, 0 rbush text overlaps, a11y, and --craft sensibilities." },
        { name: "contrast", desc: "Measure exact WCAG 2.1 luminance ratio, CIE76 Lab Delta E, AA/AAA pass flags, and auto-suggested fg hex." },
        { name: "pixel-audit", desc: "Measure luma, grain, calm ground ratio, accent share, hue clusters, and entropy (incl. swiss-grid, product-ui, dense-instrument)." },
        { name: "pixel-diff", desc: "Compute pixel-level CIE76 Delta E heatmap and verify protected regions stayed unchanged." },
        { name: "safe-zone", desc: "Check aspect ratio tolerances and render deterministic safe-margin/masthead guides." },
        { name: "crop-cell", desc: "Extract a single verified cell or split all tiles from a generated MxN contact sheet." },
        { name: "video-qa", desc: "Verify MP4 container vs H.264 VUI Rec.709 colorimetry, grain-immune tempo (center vs periphery), flash/cadence, and audio cue sync." },
        { name: "edit-audit", desc: "Audit .srt scripts, edit.json beat maps, or rough-cut MP4s against a compiled editing playbook for pauses, flat cadence, and cut-seam pulls." },
        { name: "font-audit", desc: "Verify zero-dep SFNT TTF/OTF/TTC glyph coverage (cmap/fvar), live HTML @font-face fallback in Chromium, and 8-language open-font pairings." }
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
        { name: "listen-room", desc: "Generate a constant-gain LUFS-matched blind A/B audio room with small-speaker mono sim and isolated SFX solo." },
        { name: "edit-study", desc: "Watch reference videos/links with sound on, flag broken links, compare both sides of each cut, and compile a reusable editing skill + study room." },
        { name: "review-sheet", desc: "Assemble 1:1 lossless ICC-checked region-by-version crop sheets with Workbench pin slicing, blind shuffle, Delta-E strip & view_code." },
        { name: "review-ledger", desc: "Enforce Required-vs-Refinement caps, Whole-Image Structural Redesign gate, and blind-linted Fresh Acceptance Packets." }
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

  function renderCliGroup(groupKey, animate) {
    var group = CLI_GROUPS[groupKey];
    if (!group || !cliCmdGrid || !cliExampleCode) return;

    cliTabs.forEach(function (t) {
      t.setAttribute("aria-selected", String(t.dataset.cliGroup === groupKey));
    });

    var apply = function () {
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
    };

    if (!animate) {
      apply();
      return;
    }

    withViewTransition(apply, {
      beforeStart: function () {
        cliCmdGrid.style.viewTransitionName = "cli-panel-content";
      },
      cleanup: function () {
        cliCmdGrid.style.viewTransitionName = "";
      }
    });
  }

  cliTabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      if (tab.getAttribute("aria-selected") === "true") return;
      renderCliGroup(tab.dataset.cliGroup, true);
    });
  });
  renderCliGroup("darkroom", false);

  /* ------------------------------------------------------------------
   * 8. Install Tabs & Copy Buttons (Exact "Copy manually" fallback)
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

  function renderInstallTab(key, animate) {
    var data = INSTALL_SNIPPETS[key];
    if (!data || !installCode || !installTitle) return;

    installTabs.forEach(function (t) {
      t.setAttribute("aria-selected", String(t.dataset.installTab === key));
    });

    var apply = function () {
      installTitle.textContent = data.title;
      installCode.textContent = data.code;
    };

    if (!animate) {
      apply();
      return;
    }

    withViewTransition(apply, {
      beforeStart: function () {
        installCode.style.viewTransitionName = "install-panel-content";
      },
      cleanup: function () {
        installCode.style.viewTransitionName = "";
      }
    });
  }

  installTabs.forEach(function (t) {
    t.addEventListener("click", function () {
      if (t.getAttribute("aria-selected") === "true") return;
      renderInstallTab(t.dataset.installTab, true);
    });
  });
  renderInstallTab("antigravity", false);

  function wireCopyButton(btnId, codeId) {
    var btn = document.getElementById(btnId);
    var code = document.getElementById(codeId);
    if (!btn || !code) return;
    var label = btn.textContent;
    var timer;
    btn.setAttribute("aria-live", "polite");
    btn.addEventListener("click", async function () {
      clearTimeout(timer);
      btn.classList.remove("is-copied", "is-manual");
      var text = code.textContent.trim();
      try {
        await navigator.clipboard.writeText(text);
        btn.textContent = "Copied";
        btn.classList.add("is-copied");
      } catch (_) {
        window.getSelection().selectAllChildren(code);
        btn.textContent = "Copy manually";
        btn.classList.add("is-manual");
      }
      timer = setTimeout(function () {
        btn.textContent = label;
        btn.classList.remove("is-copied", "is-manual");
      }, 2000);
    });
  }

  wireCopyButton("copy-hero-cmd", "hero-cmd-text");
  wireCopyButton("copy-cli-example", "cli-example-code");
  wireCopyButton("copy-install-code", "install-code");
})();

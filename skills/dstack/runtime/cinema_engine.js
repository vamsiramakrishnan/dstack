/* dstack v6.0 Zero-Chrome Multi-Beat 3D Cinema Engine
 * One full-window WebGL picture. The only chrome is what the presenter asks for.
 * Features:
 *   - Dual-FBO WebGLRenderTarget transitions: tear, fold, slam, portal-in, portal-out, wash, line, fade
 *   - Multi-beat state machine: beats: [{dur, hold, note, sfx}], state.at(b), state.sceneT
 *   - Scene parking (only active & transition partner render on GPU)
 *   - HiDPI in-world CanvasTexture typography + PowerPoint selection bounding box helper
 *   - Hidden presenter HUD: [N] Notes, [O]/[G] Overview Grid, [?] Help, [M] Mute, [B] Blackout
 *   - Deterministic Playwright QA hook: window.deck.seek(sceneIdx, beatIdx, beatT)
 */
(function (global) {
  'use strict';

  const TRANSITION_FRAG = `
    precision highp float;
    uniform sampler2D uFrom;
    uniform sampler2D uTo;
    uniform float uProgress;
    uniform int uKind;
    uniform vec2 uRes;
    varying vec2 vUv;

    float hash(vec2 p) {
      return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
    }
    float noise(vec2 p) {
      vec2 i = floor(p), f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      return mix(
        mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
        mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
        f.y
      );
    }

    void main() {
      float p = clamp(uProgress, 0.0, 1.0);
      vec2 uv = vUv;
      vec4 col = vec4(0.0);

      if (uKind == 1) {
        // TEAR: diagonal jagged rip splitting From in two halves revealing To behind
        float jag = (noise(vec2(uv.y * 18.0, 3.1)) - 0.5) * 0.055;
        float diag = (uv.x - 0.5) + (uv.y - 0.5) * 0.28 + jag;
        float gap = p * p * 0.92;
        if (abs(diag) < gap) {
          float zoom = mix(1.07, 1.0, p);
          vec2 toUv = (uv - 0.5) * zoom + 0.5;
          col = texture2D(uTo, toUv);
        } else {
          float s = sign(diag);
          vec2 shift = vec2(-s * gap * 0.95, -p * p * 0.14);
          vec2 fUv = uv + shift;
          float edgeGlow = smoothstep(0.025, 0.0, abs(abs(diag) - gap));
          vec4 fromCol = (fUv.x >= 0.0 && fUv.x <= 1.0 && fUv.y >= 0.0 && fUv.y <= 1.0)
            ? texture2D(uFrom, fUv)
            : texture2D(uTo, uv);
          col = mix(fromCol, vec4(0.95, 0.94, 0.91, 1.0), edgeGlow * 0.45);
        }
      } else if (uKind == 2) {
        // PORTAL-IN: zoom into center vortex opening To inside a radial aperture
        vec2 d = uv - 0.5;
        float r = length(d * vec2(uRes.x / max(1.0, uRes.y), 1.0));
        float rad = smoothstep(0.0, 1.0, p) * 1.45;
        float mask = smoothstep(rad + 0.04, rad - 0.04, r);
        vec2 fUv = 0.5 + d * mix(1.0, 0.45, p);
        vec2 tUv = 0.5 + d * mix(1.35, 1.0, p);
        vec4 cFrom = texture2D(uFrom, clamp(fUv, 0.0, 1.0));
        vec4 cTo = texture2D(uTo, clamp(tUv, 0.0, 1.0));
        float ring = smoothstep(0.06, 0.0, abs(r - rad)) * sin(p * 3.14159);
        col = mix(cFrom, cTo, mask) + vec4(0.30, 0.58, 1.0, 0.0) * ring * 0.55;
      } else if (uKind == 3) {
        // PORTAL-OUT: reverse optical iris pullback
        vec2 d = uv - 0.5;
        vec2 fUv = 0.5 + d * mix(1.0, 1.55, p);
        vec2 tUv = 0.5 + d * mix(0.84, 1.0, p);
        col = mix(texture2D(uFrom, clamp(fUv, 0.0, 1.0)), texture2D(uTo, clamp(tUv, 0.0, 1.0)), smoothstep(0.15, 0.85, p));
      } else if (uKind == 4) {
        // FOLD: architectural vertical perspective fold
        float split = p;
        if (uv.x < split) {
          float nx = uv.x / max(0.001, split);
          float shade = mix(0.62, 1.0, split);
          col = texture2D(uTo, vec2(nx * split, uv.y)) * vec4(vec3(shade), 1.0);
        } else {
          float nx = (uv.x - split) / max(0.001, 1.0 - split);
          float shade = mix(1.0, 0.45, p);
          col = texture2D(uFrom, vec2(nx, uv.y)) * vec4(vec3(shade), 1.0);
        }
        float crease = smoothstep(0.012, 0.0, abs(uv.x - split));
        col += vec4(0.95, 0.72, 0.35, 0.0) * crease * 0.35;
      } else if (uKind == 5) {
        // LINE: razor horizontal scanline sweep with electric leading edge
        float edge = p;
        float mask = smoothstep(edge + 0.015, edge - 0.015, uv.x);
        float beam = smoothstep(0.025, 0.0, abs(uv.x - edge)) * sin(p * 3.14159);
        col = mix(texture2D(uFrom, uv), texture2D(uTo, uv), mask) + vec4(0.28, 0.62, 1.0, 0.0) * beam * 0.75;
      } else if (uKind == 6) {
        // WASH: organic cloudy atmospheric dissolve
        float n = noise(uv * 5.0 + vec2(p * 1.4, 0.0)) * 0.65 + noise(uv * 11.0) * 0.35;
        float m = smoothstep(p * 1.35 - 0.35, p * 1.35, n);
        col = mix(texture2D(uTo, uv), texture2D(uFrom, uv), m);
      } else if (uKind == 7) {
        // SLAM: kinetic vertical camera drop with subtle squash
        float e = p * p * (3.0 - 2.0 * p);
        float yFrom = uv.y - e;
        float yTo = uv.y + (1.0 - e);
        if (uv.y > e) col = texture2D(uFrom, vec2(uv.x, yFrom));
        else col = texture2D(uTo, vec2(uv.x, yTo));
      } else {
        // FADE
        col = mix(texture2D(uFrom, uv), texture2D(uTo, uv), smoothstep(0.0, 1.0, p));
      }

      gl_FragColor = col;
    }
  `;

  const KIND_MAP = {
    'fade': 0,
    'tear': 1,
    'portal-in': 2,
    'portal-out': 3,
    'fold': 4,
    'line': 5,
    'wash': 6,
    'slam': 7,
  };

  /* -------------------------------------------------------------------------
   * HiDPI In-World Typography Plane Helper (renders text directly into 3D!)
   * Supports serif/sans/mono styling, italic highlights, and optional live
   * PowerPoint blue selection bounding box with 8 corner handles.
   * ------------------------------------------------------------------------- */
  function createTextPlane(THREE, opts) {
    const {
      lines = [''],
      sub = '',
      kicker = '',
      width = 1024,
      height = 512,
      worldWidth = 6.0,
      color = '#F5F2EA',
      accent = '#F5A623',
      subColor = 'rgba(245,242,234,0.74)',
      align = 'left',
      fontSize = 86,
      subSize = 32,
      kickerSize = 22,
      fontFamily = 'Georgia, "Iowan Old Style", serif',
      selectionBox = false,
      selectionColor = '#2B5CFF',
      bg = null,
    } = opts || {};

    const cvs = document.createElement('canvas');
    cvs.width = width;
    cvs.height = height;
    const ctx = cvs.getContext('2d');

    function redraw(overrideOpts) {
      const o = Object.assign({}, opts, overrideOpts || {});
      const curLines = o.lines || lines;
      const curSub = o.sub !== undefined ? o.sub : sub;
      const curKicker = o.kicker !== undefined ? o.kicker : kicker;
      const curSel = o.selectionBox !== undefined ? o.selectionBox : selectionBox;
      const curCursor = o.cursorVisible;

      ctx.clearRect(0, 0, width, height);
      if (o.bg || bg) {
        ctx.fillStyle = o.bg || bg;
        ctx.fillRect(0, 0, width, height);
      }

      const padX = align === 'center' ? width * 0.5 : 44;
      ctx.textAlign = align;
      ctx.textBaseline = 'top';

      let y = 36;
      if (curKicker) {
        ctx.font = `600 ${kickerSize}px "SF Mono", ui-monospace, monospace`;
        ctx.fillStyle = o.accent || accent;
        ctx.fillText(curKicker.toUpperCase(), padX, y);
        y += kickerSize + 22;
      }

      const titleStartY = y;
      let maxW = 0;
      const lh = fontSize * 1.08;
      for (const raw of curLines) {
        const isEm = typeof raw === 'object' && raw.em;
        const text = typeof raw === 'object' ? raw.text : String(raw);
        ctx.font = `${isEm ? 'italic ' : ''}${o.fontWeight || 500} ${fontSize}px ${fontFamily}`;
        ctx.fillStyle = isEm ? (o.accent || accent) : (o.color || color);
        ctx.fillText(text, padX, y);
        maxW = Math.max(maxW, ctx.measureText(text).width);
        if (curCursor && raw === curLines[curLines.length - 1]) {
          const cx = align === 'center' ? padX + ctx.measureText(text).width * 0.5 + 8 : padX + ctx.measureText(text).width + 8;
          ctx.fillStyle = selectionColor;
          ctx.fillRect(cx, y + 6, 4, fontSize * 0.88);
        }
        y += lh;
      }
      const titleEndY = y;

      if (curSel && maxW > 0) {
        const bx = align === 'center' ? padX - maxW * 0.5 - 22 : padX - 18;
        const by = titleStartY - 12;
        const bw = maxW + 44;
        const bh = (titleEndY - titleStartY) + 14;
        ctx.save();
        ctx.strokeStyle = selectionColor;
        ctx.lineWidth = 3;
        ctx.strokeRect(bx, by, bw, bh);
        const hs = 11;
        const pts = [
          [bx, by], [bx + bw / 2, by], [bx + bw, by],
          [bx, by + bh / 2], [bx + bw, by + bh / 2],
          [bx, by + bh], [bx + bw / 2, by + bh], [bx + bw, by + bh],
        ];
        ctx.fillStyle = '#FFFFFF';
        for (const [hx, hy] of pts) {
          ctx.fillRect(hx - hs / 2, hy - hs / 2, hs, hs);
          ctx.strokeRect(hx - hs / 2, hy - hs / 2, hs, hs);
        }
        ctx.restore();
      }

      if (curSub) {
        y += 22;
        ctx.font = `400 ${subSize}px -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif`;
        ctx.fillStyle = o.subColor || subColor;
        const words = String(curSub).split(' ');
        const maxLineW = width - 88;
        let line = '';
        for (const w of words) {
          const test = line ? line + ' ' + w : w;
          if (ctx.measureText(test).width > maxLineW && line) {
            ctx.fillText(line, padX, y);
            y += subSize * 1.42;
            line = w;
          } else {
            line = test;
          }
        }
        if (line) ctx.fillText(line, padX, y);
      }

      tex.needsUpdate = true;
    }

    const tex = new THREE.CanvasTexture(cvs);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    redraw();

    const worldHeight = worldWidth * (height / width);
    const geo = new THREE.PlaneGeometry(worldWidth, worldHeight);
    const mat = new THREE.MeshBasicMaterial({
      map: tex,
      transparent: true,
      depthWrite: false,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.userData.redraw = redraw;
    mesh.userData.texture = tex;
    return mesh;
  }

  /* -------------------------------------------------------------------------
   * Main Zero-Chrome Cinema Deck Runtime
   * ------------------------------------------------------------------------- */
  function bootCinemaDeck(THREE, sceneDefs, options) {
    const canvas = document.getElementById('stage');
    const uiRoot = document.getElementById('ui');
    const foley = global.createCinemaFoley ? global.createCinemaFoley() : {
      unlock() {}, beat() {}, transition() {}, setMuted() {}, isMuted() { return false; }
    };

    const renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
      preserveDrawingBuffer: true,
    });
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.06;
    renderer.outputColorSpace = THREE.SRGBColorSpace;

    let W = window.innerWidth;
    let H = window.innerHeight;
    let DPR = Math.min(2, window.devicePixelRatio || 1);

    function makeRT() {
      return new THREE.WebGLRenderTarget(Math.max(2, Math.floor(W * DPR)), Math.max(2, Math.floor(H * DPR)), {
        minFilter: THREE.LinearFilter,
        magFilter: THREE.LinearFilter,
        type: THREE.UnsignedByteType,
      });
    }
    let rtA = makeRT();
    let rtB = makeRT();

    // Full-screen transition quad scene
    const postScene = new THREE.Scene();
    const postCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const postMat = new THREE.ShaderMaterial({
      uniforms: {
        uFrom: { value: rtA.texture },
        uTo: { value: rtB.texture },
        uProgress: { value: 0 },
        uKind: { value: 0 },
        uRes: { value: new THREE.Vector2(W, H) },
      },
      vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
      fragmentShader: TRANSITION_FRAG,
      depthTest: false,
      depthWrite: false,
    });
    postScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), postMat));

    const helpers = {
      THREE,
      foley,
      createTextPlane: (o) => createTextPlane(THREE, o),
      easeOutCubic: (t) => 1 - Math.pow(1 - Math.max(0, Math.min(1, t)), 3),
      easeInOutCubic: (t) => {
        const x = Math.max(0, Math.min(1, t));
        return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
      },
      clamp: (x, a, b) => Math.max(a, Math.min(b, x)),
      lerp: (a, b, t) => a + (b - a) * t,
    };

    // Wrap each scene definition with lifecycle, beat state, and GPU parking
    const entries = sceneDefs.map((def, idx) => {
      const beats = def.beats && def.beats.length ? def.beats : [{ dur: 1.0, note: '' }];
      const state = {
        index: idx,
        beat: 0,
        beatT: 0,
        sceneT: 0,
        pointer: { x: 0, y: 0 },
        beats,
        at(b) {
          if (state.beat > b) return 1;
          if (state.beat < b) return 0;
          return helpers.easeOutCubic(state.beatT);
        },
        rawAt(b) {
          if (state.beat > b) return 1;
          if (state.beat < b) return 0;
          return state.beatT;
        },
      };
      return {
        def,
        idx,
        state,
        inst: null,
        thumbUrl: def.thumb || '',
        ensureInit() {
          if (!this.inst) {
            this.inst = def.create(helpers);
            if (this.inst.resize) this.inst.resize(W, H);
          }
          return this.inst;
        },
        park() {
          // Keep inst lightweight; optional scene-specific pause hook
          if (this.inst && this.inst.park) this.inst.park();
        },
      };
    });

    let curIdx = 0;
    let trans = null; // { fromIdx, toIdx, progress, dur, kind }
    let blackout = false;
    let overlay = null; // null | 'notes' | 'overview' | 'help'
    let idleTimer = null;
    const pointerTarget = { x: 0, y: 0 };
    const pointerSmooth = { x: 0, y: 0 };
    const startWall = performance.now();

    // Portrait-safe responsive FOV: preserve horizontal framing on narrow mobile screens
    if (!THREE.PerspectiveCamera.prototype.__dstackPortraitFov) {
      const origUpdateProj = THREE.PerspectiveCamera.prototype.updateProjectionMatrix;
      THREE.PerspectiveCamera.prototype.updateProjectionMatrix = function () {
        if (this.__baseFov === undefined) this.__baseFov = this.fov;
        const refAspect = 1.45;
        if (this.aspect > 0 && this.aspect < refAspect) {
          const baseRad = (this.__baseFov * Math.PI) / 180;
          const targetFov = (2 * Math.atan(Math.tan(baseRad * 0.5) * (refAspect / this.aspect)) * 180) / Math.PI;
          this.fov = Math.min(82, Math.max(this.__baseFov, targetFov));
        } else {
          this.fov = this.__baseFov;
        }
        return origUpdateProj.call(this);
      };
      THREE.PerspectiveCamera.prototype.__dstackPortraitFov = true;
    }

    function handleResize() {
      const vv = window.visualViewport;
      W = Math.round((vv && vv.width) || window.innerWidth);
      H = Math.round((vv && vv.height) || window.innerHeight);
      DPR = Math.min(2, window.devicePixelRatio || 1);
      renderer.setPixelRatio(DPR);
      renderer.setSize(W, H, false);
      rtA.setSize(Math.max(2, Math.floor(W * DPR)), Math.max(2, Math.floor(H * DPR)));
      rtB.setSize(Math.max(2, Math.floor(W * DPR)), Math.max(2, Math.floor(H * DPR)));
      postMat.uniforms.uRes.value.set(W, H);
      for (const e of entries) {
        if (e.inst && e.inst.resize) e.inst.resize(W, H);
      }
    }
    window.addEventListener('resize', handleResize);
    window.addEventListener('orientationchange', () => setTimeout(handleResize, 120));
    if (window.visualViewport) window.visualViewport.addEventListener('resize', handleResize);
    handleResize();

    function syncHash() {
      const e = entries[curIdx];
      try {
        history.replaceState(null, '', `#${e.def.id}-${e.state.beat}`);
      } catch (_) {}
      if (overlay === 'notes') renderUI();
    }

    function captureThumbIfNeeded(entry) {
      if (entry.thumbUrl) return;
      try {
        entry.ensureInit();
        renderer.setRenderTarget(null);
        entry.inst.render(renderer, entry.state, 0.016);
        entry.thumbUrl = canvas.toDataURL('image/jpeg', 0.68);
      } catch (_) {}
    }

    function startTransition(toIdx, beatIndex = 0) {
      const clamped = Math.max(0, Math.min(entries.length - 1, toIdx));
      if (clamped === curIdx && !trans) return;
      const fromEntry = entries[curIdx];
      const toEntry = entries[clamped];
      fromEntry.ensureInit();
      toEntry.ensureInit();
      toEntry.state.beat = Math.max(0, Math.min(toEntry.state.beats.length - 1, beatIndex));
      toEntry.state.beatT = 0;
      toEntry.state.sceneT = 0;

      const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      const kindName = reduced ? 'fade' : (toEntry.def.enterWith || 'fade');
      const dur = reduced ? 0.28 : (toEntry.def.transitionDur || 0.92);
      foley.transition(kindName);

      trans = {
        fromIdx: curIdx,
        toIdx: clamped,
        progress: 0,
        dur,
        kind: KIND_MAP[kindName] !== undefined ? KIND_MAP[kindName] : 0,
      };
      curIdx = clamped;
      syncHash();
    }

    function advance() {
      foley.unlock();
      if (overlay) { overlay = null; renderUI(); return; }
      if (trans) {
        trans.progress = 1;
        trans = null;
        return;
      }
      const cur = entries[curIdx];
      if (cur.state.beat < cur.state.beats.length - 1) {
        cur.state.beat += 1;
        cur.state.beatT = 0;
        const bDef = cur.state.beats[cur.state.beat];
        foley.beat((bDef && bDef.sfx) || 'click');
        syncHash();
      } else if (curIdx < entries.length - 1) {
        startTransition(curIdx + 1, 0);
      }
    }

    function retreat() {
      foley.unlock();
      if (overlay) { overlay = null; renderUI(); return; }
      if (trans) { trans = null; }
      const cur = entries[curIdx];
      if (cur.state.beat > 0) {
        cur.state.beat -= 1;
        cur.state.beatT = 1;
        foley.beat('click');
        syncHash();
      } else if (curIdx > 0) {
        const prev = entries[curIdx - 1];
        startTransition(curIdx - 1, prev.state.beats.length - 1);
      }
    }

    /* Hidden Presenter Chrome (#ui stays empty unless summoned via N / O / ?) */
    function renderUI() {
      uiRoot.innerHTML = '';
      if (!overlay) return;
      const cur = entries[curIdx];
      if (overlay === 'notes') {
        const bDef = cur.state.beats[cur.state.beat] || {};
        const elapsedS = Math.floor((performance.now() - startWall) / 1000);
        const mm = String(Math.floor(elapsedS / 60)).padStart(2, '0');
        const ss = String(elapsedS % 60).padStart(2, '0');
        const el = document.createElement('div');
        el.className = 'notes';
        el.innerHTML = `<p>${bDef.note || cur.def.title}</p>
          <div class="meta">${cur.def.title} &middot; Beat ${cur.state.beat + 1}/${cur.state.beats.length}<br>Scene ${curIdx + 1}/${entries.length} &middot; ${mm}:${ss}</div>`;
        uiRoot.appendChild(el);
      } else if (overlay === 'overview') {
        const grid = document.createElement('div');
        grid.className = 'over';
        entries.forEach((e, i) => {
          captureThumbIfNeeded(e);
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.setAttribute('aria-current', String(i === curIdx));
          btn.innerHTML = `<div class="th" style="background-image:url('${e.thumbUrl}')"></div>
            <span>${String(i + 1).padStart(2, '0')} &middot; ${e.def.title} (${e.state.beats.length} beats)</span>`;
          btn.addEventListener('click', () => {
            overlay = null;
            renderUI();
            startTransition(i, 0);
          });
          grid.appendChild(btn);
        });
        uiRoot.appendChild(grid);
      } else if (overlay === 'help') {
        const box = document.createElement('div');
        box.className = 'help';
        box.innerHTML = `
          <b>&rarr; / Space / Click</b><span>Next beat or scene</span>
          <b>&larr;</b><span>Previous beat or scene</span>
          <b>1&ndash;9</b><span>Jump directly to scene</span>
          <b>N</b><span>Toggle presenter notes</span>
          <b>O / G</b><span>Toggle visual overview grid</span>
          <b>M</b><span>Mute / unmute procedural audio</span>
          <b>B</b><span>Toggle blackout</span>
          <b>Esc / ?</b><span>Close / toggle help</span>
        `;
        uiRoot.appendChild(box);
      }
    }

    function resetIdle() {
      document.body.classList.remove('idle');
      clearTimeout(idleTimer);
      idleTimer = setTimeout(() => {
        if (!overlay) document.body.classList.add('idle');
      }, 2400);
    }

    let lastTouchNav = 0;
    canvas.addEventListener('pointermove', (e) => {
      if (e.pointerType === 'touch') return;
      pointerTarget.x = (e.clientX / Math.max(1, W) - 0.5) * 2;
      pointerTarget.y = (e.clientY / Math.max(1, H) - 0.5) * 2;
      resetIdle();
    });
    canvas.addEventListener('click', (e) => {
      if (performance.now() - lastTouchNav < 450) return;
      resetIdle();
      if (e.clientX < W * 0.22) retreat();
      else advance();
    });

    let wheelLock = 0;
    window.addEventListener('wheel', (e) => {
      if (overlay) return;
      const now = performance.now();
      if (now < wheelLock || Math.abs(e.deltaY) < 32) return;
      wheelLock = now + 520;
      if (e.deltaY > 0) advance();
      else retreat();
    }, { passive: true });

    window.addEventListener('keydown', (e) => {
      resetIdle();
      if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown' || e.key === 'Enter') {
        e.preventDefault();
        advance();
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp' || e.key === 'Backspace') {
        e.preventDefault();
        retreat();
      } else if (e.key === 'n' || e.key === 'N') {
        overlay = overlay === 'notes' ? null : 'notes';
        renderUI();
      } else if (e.key === 'o' || e.key === 'O' || e.key === 'g' || e.key === 'G') {
        overlay = overlay === 'overview' ? null : 'overview';
        renderUI();
      } else if (e.key === '?' || e.key === 'h' || e.key === 'H') {
        overlay = overlay === 'help' ? null : 'help';
        renderUI();
      } else if (e.key === 'm' || e.key === 'M') {
        foley.setMuted(!foley.isMuted());
      } else if (e.key === 'b' || e.key === 'B') {
        blackout = !blackout;
      } else if (e.key === 'Escape') {
        overlay = null;
        blackout = false;
        renderUI();
      } else if (/^[1-9]$/.test(e.key)) {
        const idx = Number(e.key) - 1;
        if (idx < entries.length) {
          overlay = null;
          renderUI();
          startTransition(idx, 0);
        }
      }
    });

    // Mobile touch navigation: swipe L/R, tap right 75% (next) / left 25% (back), 2-finger tap (overview)
    let touchX = null;
    let touchY = null;
    let touchCount = 0;
    canvas.addEventListener('touchstart', (e) => {
      foley.unlock();
      touchCount = e.touches.length;
      if (touchCount === 1) {
        touchX = e.touches[0].clientX;
        touchY = e.touches[0].clientY;
      }
    }, { passive: true });
    canvas.addEventListener('touchend', (e) => {
      if (touchCount >= 2 && e.touches.length === 0) {
        lastTouchNav = performance.now();
        overlay = overlay === 'overview' ? null : 'overview';
        renderUI();
        touchCount = 0;
        touchX = null;
        return;
      }
      if (touchX === null || e.changedTouches.length === 0) return;
      const ex = e.changedTouches[0].clientX;
      const ey = e.changedTouches[0].clientY;
      const dx = ex - touchX;
      const dy = ey - touchY;
      lastTouchNav = performance.now();
      if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) {
        if (dx < 0) advance();
        else retreat();
      } else if (Math.abs(dx) < 18 && Math.abs(dy) < 18) {
        if (ex < W * 0.25) retreat();
        else advance();
      }
      touchX = null;
      touchY = null;
    }, { passive: true });

    // Initialize first scene (or URL hash scene)
    const hashMatch = (location.hash || '').match(/^#([a-z0-9_-]+)-(\d+)$/i);
    if (hashMatch) {
      const fi = entries.findIndex((e) => e.def.id === hashMatch[1]);
      if (fi >= 0) {
        curIdx = fi;
        entries[curIdx].state.beat = Math.min(entries[curIdx].state.beats.length - 1, Number(hashMatch[2]));
        entries[curIdx].state.beatT = 1;
      }
    }
    entries[curIdx].ensureInit();

    let qaHold = false;
    function renderFrame(dt) {
      if (qaHold) return;
      if (blackout) {
        renderer.setRenderTarget(null);
        renderer.setClearColor(0x000000, 1);
        renderer.clear();
        return;
      }

      pointerSmooth.x += (pointerTarget.x - pointerSmooth.x) * Math.min(1, dt * 6);
      pointerSmooth.y += (pointerTarget.y - pointerSmooth.y) * Math.min(1, dt * 6);

      if (trans) {
        trans.progress = Math.min(1, trans.progress + dt / Math.max(0.1, trans.dur));
        const fromE = entries[trans.fromIdx];
        const toE = entries[trans.toIdx];
        fromE.state.sceneT += dt;
        toE.state.sceneT += dt;
        toE.state.pointer.x = pointerSmooth.x;
        toE.state.pointer.y = pointerSmooth.y;

        renderer.setRenderTarget(rtA);
        fromE.inst.render(renderer, fromE.state, dt);
        renderer.setRenderTarget(rtB);
        toE.inst.render(renderer, toE.state, dt);

        renderer.setRenderTarget(null);
        postMat.uniforms.uProgress.value = helpers.easeInOutCubic(trans.progress);
        postMat.uniforms.uKind.value = trans.kind;
        renderer.render(postScene, postCam);

        if (trans.progress >= 1) {
          trans = null;
          // Park distant scenes
          entries.forEach((e, i) => { if (Math.abs(i - curIdx) > 1) e.park(); });
        }
        return;
      }

      const cur = entries[curIdx];
      cur.ensureInit();
      const bDef = cur.state.beats[cur.state.beat] || { dur: 1.0 };
      const dur = Math.max(0.15, bDef.dur || 1.0);
      cur.state.beatT = Math.min(1, cur.state.beatT + dt / dur);
      cur.state.sceneT += dt;
      cur.state.pointer.x = pointerSmooth.x;
      cur.state.pointer.y = pointerSmooth.y;

      renderer.setRenderTarget(null);
      cur.inst.render(renderer, cur.state, dt);
    }

    let last = performance.now();
    function loop(now) {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      renderFrame(dt);
      requestAnimationFrame(loop);
    }
    requestAnimationFrame(loop);

    // Public deterministic QA & presenter control API
    const api = {
      advance,
      retreat,
      manifest() {
        return entries.map((e) => ({
          id: e.def.id,
          index: e.idx,
          title: e.def.title,
          enterWith: e.def.enterWith || 'fade',
          beats: e.state.beats.length,
        }));
      },
      info() {
        const cur = entries[curIdx];
        return {
          scene: cur.def.id,
          index: curIdx,
          beat: cur.state.beat,
          beats: cur.state.beats.length,
          title: cur.def.title,
        };
      },
      seek(sceneIdx, beatIdx = 0, beatT = 1.0, sceneT = 2.4) {
        qaHold = false;
        overlay = null;
        blackout = false;
        renderUI();
        trans = null;
        curIdx = Math.max(0, Math.min(entries.length - 1, Number(sceneIdx) || 0));
        const cur = entries[curIdx];
        cur.ensureInit();
        cur.state.beat = Math.max(0, Math.min(cur.state.beats.length - 1, Number(beatIdx) || 0));
        cur.state.beatT = Math.max(0, Math.min(1, Number(beatT)));
        cur.state.sceneT = Number(sceneT);
        cur.state.pointer.x = 0;
        cur.state.pointer.y = 0;
        renderer.setRenderTarget(null);
        cur.inst.render(renderer, cur.state, 0.016);
        return api.info();
      },
      transitionAt(fromIdx, toIdx, progress = 0.5) {
        qaHold = true;
        overlay = null;
        blackout = false;
        renderUI();
        const fi = Math.max(0, Math.min(entries.length - 1, Number(fromIdx) || 0));
        const ti = Math.max(0, Math.min(entries.length - 1, Number(toIdx) || 0));
        const fromE = entries[fi];
        const toE = entries[ti];
        fromE.ensureInit();
        toE.ensureInit();
        fromE.state.beat = fromE.state.beats.length - 1;
        fromE.state.beatT = 1;
        fromE.state.sceneT = 2.2;
        toE.state.beat = 0;
        toE.state.beatT = 0.6;
        toE.state.sceneT = 0.8;
        const kindName = toE.def.enterWith || 'fade';
        renderer.setRenderTarget(rtA);
        fromE.inst.render(renderer, fromE.state, 0.016);
        renderer.setRenderTarget(rtB);
        toE.inst.render(renderer, toE.state, 0.016);
        renderer.setRenderTarget(null);
        postMat.uniforms.uProgress.value = Number(progress);
        postMat.uniforms.uKind.value = KIND_MAP[kindName] !== undefined ? KIND_MAP[kindName] : 0;
        renderer.render(postScene, postCam);
        trans = null;
        curIdx = ti;
        return { from: fi, to: ti, kind: kindName, progress };
      },
    };
    global.deck = api;
    global.__DSTACK_READY__ = true;
    return api;
  }

  global.bootCinemaDeck = bootCinemaDeck;
})(window);

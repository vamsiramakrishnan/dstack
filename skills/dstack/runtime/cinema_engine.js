/* dstack v7.0 Playable 3D World & 1P Generative Media Engine
 * Upgrades Zero-Chrome 3D Cinema into gesture-explorable, playable 3D diorama worlds:
 *   - 1P Google Generative Media (`window.__DSTACK_MEDIA__`):
 *       * Nano Banana 3 seamless PBR maps (`SRGBColorSpace` albedo + `NoColorSpace` Sobel normal & roughness)
 *         via `visual_essay_sdk.materials`, plus automatic scene material PBR relief enrichment
 *       * Nano Banana 3 360° panoramic cyclorama world enclosures (`atelier` & `stratosphere`)
 *       * Gemini Omni 1.2 Flash seamless `THREE.VideoTexture` optical/dream portals
 *       * Lyria 3.5 / Lyria 3 Clip dual-deck seamless ambient soundscapes (via `cinema_foley.js` v7.0)
 *   - Conflict-Free 3D Gesture Multiplexer:
 *       * Inside World: 1-finger / left-drag (interior 9%..91%) = 360° spherical orbit;
 *         wheel / pinch = 0.40x..2.35x macro-to-wide dolly zoom; right-drag / Shift+drag / 2-finger pan = 3D pan;
 *         tap / click = 3D Raycaster play on mechanism hotspots, counterfactuals & 3D Causal Exit Portal;
 *         double-click / double-tap / [R] = smooth spring reset to hero framing.
 *       * Between Worlds: Left/right 9% bezel edge-swipe, 2-finger horizontal trackpad flick,
 *         clicking the in-world 3D `NEXT ->` Causal Bridge Portal, bottom World Dock, or keyboard arrows / [ / ].
 *   - Dynamic Spatial Pop-Up Typography (`#spatial-pins`):
 *       * Replaces static top-left slide walls in playable worlds with live 3D-projected hotspot beacons
 *         and spring-animated callout cards tethered by 1px 45° SVG `<polyline>` leader lines directly
 *         to the active 3D mechanism coordinates `(x, y, z)`.
 *   - Unified Cross-Skill Studio Clock: `window.deck` + `window.renderAt(t)` + `window.__essay`
 *     (`?p=0..1`, `?t=sec`, `?freeze=1`, `?orbit=yaw,pitch`).
 */
(function (global) {
  'use strict';

  const GROTESK_STACK = '-apple-system, BlinkMacSystemFont, "Inter", "Geist", "Segoe UI", "Helvetica Neue", Arial, sans-serif';
  const MONO_STACK = 'ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace';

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
        // TEAR: crisp paper rip splitting From in two halves revealing To behind
        float jag = (noise(vec2(uv.y * 20.0, 3.1)) - 0.5) * 0.042;
        float diag = (uv.x - 0.5) + (uv.y - 0.5) * 0.24 + jag;
        float gap = p * p * 0.94;
        if (abs(diag) < gap) {
          float zoom = mix(1.04, 1.0, p);
          vec2 toUv = (uv - 0.5) * zoom + 0.5;
          col = texture2D(uTo, clamp(toUv, 0.0, 1.0));
        } else {
          float s = sign(diag);
          vec2 shift = vec2(-s * gap * 0.96, -p * p * 0.10);
          vec2 fUv = uv + shift;
          float paperFiber = smoothstep(0.018, 0.0, abs(abs(diag) - gap));
          float dropShadow = smoothstep(0.055, 0.0, abs(abs(diag) - gap));
          vec4 fromCol = (fUv.x >= 0.0 && fUv.x <= 1.0 && fUv.y >= 0.0 && fUv.y <= 1.0)
            ? texture2D(uFrom, fUv)
            : texture2D(uTo, uv);
          col = mix(fromCol * (1.0 - dropShadow * 0.12), vec4(0.97, 0.96, 0.94, 1.0), paperFiber * 0.65);
        }
      } else if (uKind == 2) {
        // PORTAL-IN: optical dolly-flight zoom aperture into next 3D world
        vec2 d = uv - 0.5;
        float r = length(d * vec2(uRes.x / max(1.0, uRes.y), 1.0));
        float rad = smoothstep(0.0, 1.0, p) * 1.45;
        float mask = smoothstep(rad + 0.035, rad - 0.035, r);
        vec2 fUv = 0.5 + d * mix(1.0, 0.52, p);
        vec2 tUv = 0.5 + d * mix(1.26, 1.0, p);
        vec4 cFrom = texture2D(uFrom, clamp(fUv, 0.0, 1.0));
        vec4 cTo = texture2D(uTo, clamp(tUv, 0.0, 1.0));
        col = mix(cFrom, cTo, mask);
      } else if (uKind == 3) {
        // PORTAL-OUT: reverse optical pullback
        vec2 d = uv - 0.5;
        vec2 fUv = 0.5 + d * mix(1.0, 1.45, p);
        vec2 tUv = 0.5 + d * mix(0.88, 1.0, p);
        col = mix(texture2D(uFrom, clamp(fUv, 0.0, 1.0)), texture2D(uTo, clamp(tUv, 0.0, 1.0)), smoothstep(0.12, 0.88, p));
      } else if (uKind == 4) {
        // FOLD: physical paper crease fold with realistic contact shading
        float split = p;
        if (uv.x < split) {
          float nx = uv.x / max(0.001, split);
          float shade = mix(0.76, 1.0, split);
          col = texture2D(uTo, vec2(nx * split, uv.y)) * vec4(vec3(shade), 1.0);
        } else {
          float nx = (uv.x - split) / max(0.001, 1.0 - split);
          float shade = mix(1.0, 0.62, p);
          col = texture2D(uFrom, vec2(nx, uv.y)) * vec4(vec3(shade), 1.0);
        }
        float crease = smoothstep(0.008, 0.0, abs(uv.x - split));
        col = mix(col, vec4(0.96, 0.95, 0.93, 1.0), crease * 0.28);
      } else if (uKind == 5) {
        // LINE: clean architectural wipe rule
        float edge = p;
        float mask = smoothstep(edge + 0.008, edge - 0.008, uv.x);
        float rule = smoothstep(0.0035, 0.0, abs(uv.x - edge)) * sin(p * 3.14159);
        col = mix(texture2D(uFrom, uv), texture2D(uTo, uv), mask);
        col = mix(col, vec4(0.17, 0.36, 1.0, 1.0), rule * 0.55);
      } else if (uKind == 6) {
        // WASH: soft daylight cloud dissolve
        float n = noise(uv * 4.5 + vec2(p * 1.1, 0.0)) * 0.65 + noise(uv * 10.0) * 0.35;
        float m = smoothstep(p * 1.32 - 0.32, p * 1.32, n);
        col = mix(texture2D(uTo, uv), texture2D(uFrom, uv), m);
      } else if (uKind == 7) {
        // SLAM: kinetic vertical sheet drop
        float e = p * p * (3.0 - 2.0 * p);
        float yFrom = uv.y - e;
        float yTo = uv.y + (1.0 - e);
        if (uv.y > e) col = texture2D(uFrom, vec2(uv.x, yFrom));
        else col = texture2D(uTo, vec2(uv.x, yTo));
      } else {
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
   * Procedural Studio / Daylight HDR Environment Map (THREE.PMREMGenerator)
   * ------------------------------------------------------------------------- */
  function buildProceduralEnvMap(THREE, renderer, preset = 'daylight') {
    const pmrem = new THREE.PMREMGenerator(renderer);
    pmrem.compileEquirectangularShader();

    const envScene = new THREE.Scene();
    const presets = {
      daylight: {
        zenith: [0.82, 0.88, 0.96],
        horizon: [0.98, 0.96, 0.92],
        ground: [0.68, 0.64, 0.58],
        sunCol: [1.85, 1.76, 0.62 + 1.0],
        sunDir: [0.48, 0.72, 0.50],
      },
      gallery: {
        zenith: [0.95, 0.94, 0.92],
        horizon: [0.92, 0.90, 0.87],
        ground: [0.62, 0.60, 0.57],
        sunCol: [1.65, 1.62, 1.56],
        sunDir: [-0.35, 0.82, 0.45],
      },
      optical: {
        zenith: [0.26, 0.28, 0.33],
        horizon: [0.46, 0.44, 0.41],
        ground: [0.18, 0.17, 0.16],
        sunCol: [1.70, 1.55, 1.35],
        sunDir: [-0.55, 0.62, 0.56],
      },
      sky: {
        zenith: [0.46, 0.64, 0.84],
        horizon: [0.96, 0.95, 0.92],
        ground: [0.78, 0.80, 0.84],
        sunCol: [1.95, 1.88, 1.74],
        sunDir: [0.35, 0.58, -0.73],
      },
    };
    const cfg = presets[preset] || presets.daylight;

    const domeMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        uZenith: { value: new THREE.Vector3().fromArray(cfg.zenith) },
        uHorizon: { value: new THREE.Vector3().fromArray(cfg.horizon) },
        uGround: { value: new THREE.Vector3().fromArray(cfg.ground) },
        uSunCol: { value: new THREE.Vector3().fromArray(cfg.sunCol) },
        uSunDir: { value: new THREE.Vector3().fromArray(cfg.sunDir).normalize() },
      },
      vertexShader: `
        varying vec3 vDir;
        void main() {
          vDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uZenith;
        uniform vec3 uHorizon;
        uniform vec3 uGround;
        uniform vec3 uSunCol;
        uniform vec3 uSunDir;
        varying vec3 vDir;
        void main() {
          vec3 d = normalize(vDir);
          vec3 sky = mix(uHorizon, uZenith, smoothstep(0.0, 0.85, max(0.0, d.y)));
          vec3 col = d.y >= 0.0 ? sky : mix(uHorizon, uGround, smoothstep(0.0, -0.65, d.y));
          float sun = max(0.0, dot(d, uSunDir));
          col += uSunCol * (pow(sun, 18.0) * 0.65 + pow(sun, 4.0) * 0.18);
          float fillWin = max(0.0, dot(d, normalize(vec3(-uSunDir.x, 0.45, -uSunDir.z))));
          col += uZenith * pow(fillWin, 6.0) * 0.35;
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    envScene.add(new THREE.Mesh(new THREE.SphereGeometry(20, 32, 24), domeMat));

    const rt = pmrem.fromScene(envScene, 0.03);
    domeMat.dispose();
    pmrem.dispose();
    return rt.texture;
  }

  /* -------------------------------------------------------------------------
   * Pixel-Locked Aspect-Adaptive FBO Screen Overlay (createOverlay)
   * In Playable 3D World mode (`whisperMode()`), renders only the whisper-quiet
   * top-left layer kicker & bottom-right page counter unless rendering a
   * full-bleed deadpan white presentation slide (`state.bg` or `selectionBox`)!
   * Full headline/sub/bridge live dynamically on 3D-projected Spatial Pop-Up Pins!
   * ------------------------------------------------------------------------- */
  function createOverlay(THREE, getViewport, initialOpts = {}, isWhisperModeFn = null) {
    const cvs = document.createElement('canvas');
    const ctx = cvs.getContext('2d');
    const tex = new THREE.CanvasTexture(cvs);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.minFilter = THREE.LinearFilter;
    tex.magFilter = THREE.LinearFilter;

    const ovScene = new THREE.Scene();
    ovScene.__isOverlayScene = true;
    const ovCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const ovMat = new THREE.MeshBasicMaterial({
      map: tex,
      transparent: true,
      depthTest: false,
      depthWrite: false,
      toneMapped: false,
      fog: false,
    });
    const ovQuadGeo = new THREE.PlaneGeometry(2, 2);
    ovScene.add(new THREE.Mesh(ovQuadGeo, ovMat));

    let state = Object.assign({
      kicker: '',
      text: '',
      sub: '',
      bridge: '',
      page: '',
      color: '#14161C',
      kickerColor: '',
      subColor: '',
      bridgeColor: '',
      pageColor: '',
      align: 'left',
      valign: 'top',
      sizeScale: 1.0,
      fontWeight: 500,
      opacity: 1.0,
      selectionBox: false,
      selectionColor: '#2B5CFF',
      cursorVisible: false,
      bg: null,
      maxWidthRatio: null,
    }, initialOpts);

    let lastKey = '';

    function wrapTextLines(textStr, maxW) {
      const paragraphs = String(textStr).split('\n');
      const out = [];
      for (const para of paragraphs) {
        const words = para.split(' ').filter((w) => w.length > 0);
        if (!words.length) {
          out.push('');
          continue;
        }
        let cur = '';
        for (const w of words) {
          const test = cur ? cur + ' ' + w : w;
          if (ctx.measureText(test).width > maxW && cur) {
            out.push(cur);
            cur = w;
          } else {
            cur = test;
          }
        }
        if (cur) out.push(cur);
      }
      if (out.length >= 2) {
        const lastWords = out[out.length - 1].split(' ').filter(Boolean);
        const prevWords = out[out.length - 2].split(' ').filter(Boolean);
        if (lastWords.length === 1 && prevWords.length >= 4) {
          const moved = prevWords.pop();
          const candidateLast = moved + ' ' + out[out.length - 1];
          if (ctx.measureText(candidateLast).width <= maxW) {
            out[out.length - 2] = prevWords.join(' ');
            out[out.length - 1] = candidateLast;
          }
        }
      }
      return out;
    }

    function isLightHexOrRgb(col) {
      const c = String(col || '').trim().toLowerCase();
      if (c.startsWith('#') && (c.length === 7 || c.length === 4)) {
        const r = c.length === 7 ? parseInt(c.slice(1, 3), 16) : parseInt(c[1] + c[1], 16);
        const g = c.length === 7 ? parseInt(c.slice(3, 5), 16) : parseInt(c[2] + c[2], 16);
        const b = c.length === 7 ? parseInt(c.slice(5, 7), 16) : parseInt(c[3] + c[3], 16);
        return (0.299 * r + 0.587 * g + 0.114 * b) > 155;
      }
      return c.includes('255') || c.includes('245') || c.includes('248');
    }

    function isFullSlide() {
      return Boolean((state.bg && state.opacity > 0.05) || state.selectionBox);
    }

    function syncAndDraw(force = false) {
      const vp = getViewport();
      const vw = Math.max(320, vp.w || 1280);
      const vh = Math.max(240, vp.h || 720);
      const scale = Math.min(2, Math.max(1.25, vp.dpr || 1.5));
      const targetW = Math.min(2560, Math.round(vw * scale));
      const targetH = Math.min(2560, Math.round(vh * scale));

      const whisper = Boolean(isWhisperModeFn && isWhisperModeFn() && !isFullSlide());

      const key = [
        targetW, targetH, whisper ? 'W1' : 'W0',
        state.kicker, state.text, state.sub, state.bridge, state.page,
        state.color, state.kickerColor, state.subColor, state.bridgeColor, state.pageColor,
        state.align, state.valign,
        Math.round((state.sizeScale || 1) * 100), state.fontWeight,
        Math.round(Math.max(0, Math.min(1, state.opacity)) * 100),
        state.selectionBox ? 1 : 0, state.cursorVisible ? 1 : 0, state.bg || '',
        state.maxWidthRatio || '',
      ].join('|');

      if (!force && key === lastKey) return;
      lastKey = key;

      if (cvs.width !== targetW || cvs.height !== targetH) {
        cvs.width = targetW;
        cvs.height = targetH;
        tex.dispose();
      }

      ctx.clearRect(0, 0, targetW, targetH);

      if (state.bg) {
        ctx.fillStyle = state.bg;
        ctx.fillRect(0, 0, targetW, targetH);
      }

      const s = targetW / vw;
      const padX = Math.round(Math.max(20, Math.min(64, vw * 0.042)) * s);
      const padY = Math.round(Math.max(18, Math.min(44, vh * 0.042)) * s);
      const fullSafeW = Math.max(160 * s, targetW - padX * 2);
      const isLightText = isLightHexOrRgb(state.color);

      if (whisper) {
        // Playable 3D World Whisper Header: compact top-left layer tag, keeping 94% of the 3D viewport open!
        if ((state.kicker || state.text) && state.opacity > 0.005) {
          ctx.save();
          ctx.globalAlpha = Math.max(0, Math.min(1, state.opacity));
          const kPx = Math.round(Math.max(10.5, Math.min(13, vw * 0.0105)) * s);
          ctx.font = `600 ${kPx}px ${MONO_STACK}`;
          if ('letterSpacing' in ctx) ctx.letterSpacing = `${(0.035 * kPx).toFixed(2)}px`;
          ctx.textAlign = 'left';
          ctx.textBaseline = 'top';
          const rawLabel = String(state.kicker || state.text).toUpperCase();
          let labelStr = rawLabel.slice(0, 88);
          if (vw < 580) {
            const head = rawLabel.split(/\s+[-—]\s+/)[0];
            labelStr = head.length <= 36 ? head : head.split(/\s+·\s+/).slice(0, 2).join(' · ').slice(0, 36);
          }
          ctx.fillStyle = state.kickerColor || (isLightText ? 'rgba(235, 242, 252, 0.84)' : 'rgba(20, 22, 28, 0.70)');
          ctx.fillText(labelStr, padX, padY);
          ctx.restore();
        }
        if (state.page !== undefined && state.page !== null && String(state.page) !== '') {
          ctx.save();
          const pagePx = Math.round(Math.max(11.5, Math.min(14, vw * 0.0105)) * s);
          ctx.font = `500 ${pagePx}px ${MONO_STACK}`;
          ctx.fillStyle = state.pageColor || (isLightText ? 'rgba(228, 236, 248, 0.56)' : 'rgba(20, 22, 28, 0.46)');
          ctx.textAlign = 'right';
          ctx.textBaseline = 'top';
          ctx.fillText(String(state.page), targetW - padX, padY);
          ctx.restore();
        }
        tex.needsUpdate = true;
        return;
      }

      const isWideLandscape = vw > vh * 1.18;
      const defaultColRatio = state.align === 'center' ? 0.88 : (isWideLandscape ? 0.75 : 1.0);
      const colRatio = typeof state.maxWidthRatio === 'number' ? state.maxWidthRatio : defaultColRatio;
      const maxTextW = Math.max(160 * s, Math.round(fullSafeW * colRatio));
      const subRatio = typeof state.maxWidthRatio === 'number'
        ? state.maxWidthRatio
        : (state.align === 'center' ? 0.88 : (isWideLandscape ? 0.84 : 1.0));
      const maxSubW = Math.max(160 * s, Math.round(fullSafeW * subRatio));

      const baseCssPx = Math.max(22, Math.min(46, Math.min(vw * 0.036, vh * 0.059)));
      const fontSize = Math.round(baseCssPx * (state.sizeScale || 1.0) * s);
      const lineHeight = Math.round(fontSize * 1.15);

      if (state.text && state.opacity > 0.005) {
        ctx.save();
        ctx.globalAlpha = Math.max(0, Math.min(1, state.opacity));
        ctx.textAlign = state.align === 'center' ? 'center' : 'left';
        ctx.textBaseline = 'top';

        const kickerPx = Math.round(Math.max(11, Math.min(13.5, baseCssPx * 0.29)) * s);
        const kickerLineH = Math.round(kickerPx * 1.38);
        let kickerWrapped = [];
        if (state.kicker) {
          ctx.save();
          ctx.font = `600 ${kickerPx}px ${MONO_STACK}`;
          if ('letterSpacing' in ctx) ctx.letterSpacing = `${(0.035 * kickerPx).toFixed(2)}px`;
          kickerWrapped = wrapTextLines(String(state.kicker).toUpperCase(), maxSubW);
          ctx.restore();
        }
        const kickerGap = kickerWrapped.length ? Math.round(fontSize * 0.26) : 0;

        ctx.font = `${state.fontWeight || 500} ${fontSize}px ${GROTESK_STACK}`;
        if ('letterSpacing' in ctx) ctx.letterSpacing = `${(-0.024 * fontSize).toFixed(2)}px`;
        const wrapped = wrapTextLines(state.text, maxTextW);
        const blockH = wrapped.length * lineHeight;

        const subFontPx = Math.round(Math.max(13.5, Math.min(19.5, baseCssPx * 0.42)) * s);
        const subLineH = Math.round(subFontPx * 1.38);
        let subWrapped = [];
        if (state.sub) {
          ctx.save();
          if ('letterSpacing' in ctx) ctx.letterSpacing = '0px';
          ctx.font = `400 ${subFontPx}px ${GROTESK_STACK}`;
          subWrapped = wrapTextLines(state.sub, maxSubW);
          ctx.restore();
        }
        const subGap = subWrapped.length ? Math.round(fontSize * 0.30) : 0;
        const kickerH = kickerWrapped.length ? (kickerWrapped.length * kickerLineH + kickerGap) : 0;
        const totalH = kickerH + blockH + (subWrapped.length ? subGap + subWrapped.length * subLineH : 0);

        let startY = padY;
        if (state.valign === 'middle') startY = Math.round((targetH - totalH) * 0.47);
        else if (state.valign === 'bottom') startY = Math.max(padY, targetH - padY - totalH);

        const anchorX = state.align === 'center' ? Math.round(targetW * 0.5) : padX;
        let y = startY;

        if (kickerWrapped.length) {
          ctx.save();
          ctx.font = `600 ${kickerPx}px ${MONO_STACK}`;
          if ('letterSpacing' in ctx) ctx.letterSpacing = `${(0.035 * kickerPx).toFixed(2)}px`;
          ctx.fillStyle = state.kickerColor || (isLightText ? 'rgba(226, 235, 248, 0.72)' : 'rgba(20, 22, 28, 0.58)');
          for (const kLn of kickerWrapped) {
            ctx.fillText(kLn, anchorX, y);
            y += kickerLineH;
          }
          ctx.restore();
          y += kickerGap;
        }

        const headlineStartY = y;
        ctx.font = `${state.fontWeight || 500} ${fontSize}px ${GROTESK_STACK}`;
        if ('letterSpacing' in ctx) ctx.letterSpacing = `${(-0.024 * fontSize).toFixed(2)}px`;
        ctx.fillStyle = state.color || '#14161C';
        let maxMeasuredW = 0;
        for (let i = 0; i < wrapped.length; i++) {
          const ln = wrapped[i];
          ctx.fillText(ln, anchorX, y);
          const lw = ctx.measureText(ln).width;
          maxMeasuredW = Math.max(maxMeasuredW, lw);
          if (state.cursorVisible && i === wrapped.length - 1) {
            const cx = state.align === 'center'
              ? anchorX + lw * 0.5 + Math.max(4, fontSize * 0.08)
              : anchorX + lw + Math.max(4, fontSize * 0.08);
            ctx.fillStyle = state.selectionColor || '#2B5CFF';
            ctx.fillRect(cx, y + fontSize * 0.08, Math.max(2.5, 3 * s), fontSize * 0.92);
            ctx.fillStyle = state.color || '#14161C';
          }
          y += lineHeight;
        }

        if (state.selectionBox) {
          const padBoxX = Math.round(22 * s);
          const padBoxY = Math.round(14 * s);
          const bw = Math.max(Math.round(220 * s), Math.round(maxMeasuredW + padBoxX * 2));
          const bh = Math.round(blockH + padBoxY * 1.5);
          const bx = state.align === 'center' ? Math.round(anchorX - bw * 0.5) : Math.round(anchorX - padBoxX);
          const by = Math.round(headlineStartY - padBoxY * 0.75);
          const selCol = state.selectionColor || '#2B5CFF';

          ctx.save();
          if ('letterSpacing' in ctx) ctx.letterSpacing = '0px';
          ctx.strokeStyle = selCol;
          ctx.lineWidth = Math.max(1.5, 2 * s);
          ctx.strokeRect(bx, by, bw, bh);

          const stemLen = Math.round(24 * s);
          ctx.beginPath();
          ctx.moveTo(bx + bw * 0.5, by);
          ctx.lineTo(bx + bw * 0.5, by - stemLen);
          ctx.stroke();
          ctx.beginPath();
          ctx.arc(bx + bw * 0.5, by - stemLen - Math.round(5 * s), Math.round(5 * s), 0, Math.PI * 2);
          ctx.fillStyle = '#FFFFFF';
          ctx.fill();
          ctx.stroke();

          const hs = Math.round(8.5 * s);
          const pts = [
            [bx, by], [bx + bw * 0.5, by], [bx + bw, by],
            [bx, by + bh * 0.5], [bx + bw, by + bh * 0.5],
            [bx, by + bh], [bx + bw * 0.5, by + bh], [bx + bw, by + bh],
          ];
          for (const [hx, hy] of pts) {
            ctx.fillRect(hx - hs * 0.5, hy - hs * 0.5, hs, hs);
            ctx.strokeRect(hx - hs * 0.5, hy - hs * 0.5, hs, hs);
          }
          ctx.restore();
        }

        if (subWrapped.length) {
          y += subGap;
          if ('letterSpacing' in ctx) ctx.letterSpacing = '0px';
          ctx.font = `400 ${subFontPx}px ${GROTESK_STACK}`;
          const autoSub = isLightText ? 'rgba(244, 247, 252, 0.84)' : 'rgba(20, 22, 28, 0.74)';
          ctx.fillStyle = state.subColor || autoSub;
          for (const sLn of subWrapped) {
            ctx.fillText(sLn, anchorX, y);
            y += subLineH;
          }
        }
        ctx.restore();
      }

      if (state.bridge && state.opacity > 0.005) {
        ctx.save();
        ctx.globalAlpha = Math.max(0, Math.min(1, state.opacity));
        if ('letterSpacing' in ctx) ctx.letterSpacing = '0px';
        const bridgePx = Math.round(Math.max(11.5, Math.min(14, vw * 0.0112)) * s);
        const bridgeLineH = Math.round(bridgePx * 1.35);
        ctx.font = `500 ${bridgePx}px ${MONO_STACK}`;
        ctx.fillStyle = state.bridgeColor || (isLightText ? 'rgba(228, 236, 248, 0.76)' : 'rgba(20, 22, 28, 0.62)');
        ctx.textAlign = 'left';
        ctx.textBaseline = 'bottom';
        const maxBridgeW = Math.max(140 * s, targetW - padX - Math.round(96 * s));
        const bLines = wrapTextLines(String(state.bridge), maxBridgeW);
        const baseBottomY = targetH - Math.round(20 * s);
        for (let i = 0; i < bLines.length; i++) {
          const rev = bLines.length - 1 - i;
          ctx.fillText(bLines[i], padX, baseBottomY - rev * bridgeLineH);
        }
        ctx.restore();
      }

      if (state.page !== undefined && state.page !== null && String(state.page) !== '') {
        ctx.save();
        if ('letterSpacing' in ctx) ctx.letterSpacing = '0px';
        const pagePx = Math.round(Math.max(12, Math.min(15, vw * 0.011)) * s);
        ctx.font = `500 ${pagePx}px ${MONO_STACK}`;
        ctx.fillStyle = state.pageColor || (isLightText ? 'rgba(228, 236, 248, 0.56)' : 'rgba(20, 22, 28, 0.48)');
        ctx.textAlign = 'right';
        ctx.textBaseline = 'bottom';
        ctx.fillText(String(state.page), targetW - Math.round(26 * s), targetH - Math.round(20 * s));
        ctx.restore();
      }

      tex.needsUpdate = true;
    }

    return {
      set(patch) {
        Object.assign(state, patch || {});
      },
      getState() {
        return Object.assign({}, state);
      },
      isFullSlide,
      resize() {
        syncAndDraw(true);
      },
      dispose() {
        tex.dispose();
        ovMat.dispose();
        ovQuadGeo.dispose();
        cvs.width = 1;
        cvs.height = 1;
      },
      render(renderer) {
        syncAndDraw(false);
        const prevAuto = renderer.autoClear;
        renderer.autoClear = false;
        renderer.clearDepth();
        renderer.render(ovScene, ovCam);
        renderer.autoClear = prevAuto;
      },
    };
  }

  /* -------------------------------------------------------------------------
   * In-World Printed-on-Surface Ink Plane Helper (createTextPlane)
   * ------------------------------------------------------------------------- */
  function createTextPlane(THREE, opts) {
    const {
      lines = [''],
      sub = '',
      kicker = '',
      width = 1024,
      height = 512,
      worldWidth = 6.0,
      color = '#181A1F',
      accent = null,
      subColor = 'rgba(24,26,31,0.62)',
      align = 'left',
      fontSize = 78,
      subSize = 30,
      kickerSize = 20,
      fontFamily = GROTESK_STACK,
      selectionBox = false,
      selectionColor = '#2B5CFF',
      bg = null,
    } = opts || {};

    const resolvedAccent = accent || color;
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
      const curAccent = o.accent || resolvedAccent;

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
        ctx.font = `500 ${kickerSize}px ${MONO_STACK}`;
        ctx.fillStyle = curAccent;
        ctx.fillText(curKicker.toUpperCase(), padX, y);
        y += kickerSize + 20;
      }

      const titleStartY = y;
      let maxW = 0;
      const lh = fontSize * 1.1;
      for (const raw of curLines) {
        const isEm = typeof raw === 'object' && raw.em;
        const text = typeof raw === 'object' ? raw.text : String(raw);
        ctx.font = `${isEm ? 'italic ' : ''}${o.fontWeight || 500} ${fontSize}px ${o.fontFamily || fontFamily}`;
        ctx.fillStyle = isEm ? curAccent : (o.color || color);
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
        y += 20;
        ctx.font = `400 ${subSize}px ${GROTESK_STACK}`;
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
   * Main Playable 3D World Runtime (v7.0)
   * ------------------------------------------------------------------------- */
  function bootCinemaDeck(THREE, sceneDefs, options) {
    const canvas = document.getElementById('stage');
    const uiRoot = document.getElementById('ui');
    let pinsRoot = document.getElementById('spatial-pins');
    if (!pinsRoot) {
      pinsRoot = document.createElement('div');
      pinsRoot.id = 'spatial-pins';
      document.body.insertBefore(pinsRoot, uiRoot);
    }
    let dockRoot = document.getElementById('world-dock');
    if (!dockRoot) {
      dockRoot = document.createElement('nav');
      dockRoot.id = 'world-dock';
      dockRoot.setAttribute('aria-label', '3D World Controls');
      document.body.insertBefore(dockRoot, uiRoot);
    }

    const foley = global.createCinemaFoley ? global.createCinemaFoley() : {
      unlock() {}, beat() {}, transition() {}, setMuted() {}, isMuted() { return false; },
      setAmbientStem() {}, setExplorationMix() {}, audioStatus() { return { hasLyriaStems: false, stemNames: [] }; }
    };

    const params = typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();
    const reducedMotion = Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    const staticOverlayOnly = params.get('static_overlay') === '1';
    const hideChromeForCapture = params.get('hud') === '0';
    const oParts = (params.get('orbit') || '').split(',').map(Number);
    const qaOrbitState = {
      yaw: Number.isFinite(oParts[0]) ? oParts[0] : 0,
      pitch: Number.isFinite(oParts[1]) ? oParts[1] : 0,
      active: params.has('orbit') && oParts.length >= 2 && oParts.every(Number.isFinite),
    };
    // Expose zeroed legacy `state.orbit` to scene scripts so scenes never double-rotate when our universal 3D orbit rig runs!
    const sceneLegacyOrbitView = { yaw: 0, pitch: 0, active: false };

    function readWorldTokens() {
      const cs = typeof getComputedStyle === 'function' ? getComputedStyle(document.documentElement) : null;
      const num = (prop, fallback, lo, hi) => {
        if (!cs) return fallback;
        const v = parseFloat(cs.getPropertyValue(prop));
        return Number.isFinite(v) ? Math.max(lo, Math.min(hi, v)) : fallback;
      };
      return {
        fovScale: num('--world-fov-scale', 1.0, 0.5, 1.8),
        zoomDefault: num('--world-zoom-default', 1.0, 0.40, 2.35),
        exposure: num('--world-exposure', 1.02, 0.35, 2.5),
        sunIntensity: num('--world-sun-intensity', 1.0, 0.15, 3.0),
        envIntensity: num('--world-env-intensity', 1.0, 0.1, 3.0),
        cycloramaOpacity: num('--world-cyclorama-opacity', 0.24, 0.0, 1.0),
        pbrNormalScale: num('--world-pbr-normal-scale', 1.0, 0.0, 3.0),
      };
    }
    let worldTokens = readWorldTokens();

    const renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
      preserveDrawingBuffer: true,
    });
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = worldTokens.exposure;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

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

    /* -----------------------------------------------------------------------
     * 1P Google Generative Media Registry (`window.__DSTACK_MEDIA__`)
     * Nano Banana 3 PBR Triplets + 360° Cyclorama Domes + Gemini Omni 1.2 Flash Videos
     * ----------------------------------------------------------------------- */
    const mediaBundle = global.__DSTACK_MEDIA__ || { pbr: {}, domes: {}, videos: {}, audio: {} };
    const sharedTexSet = new Set();
    const pbrBaseCache = {};
    const pbrClonePool = [];
    const domeTexCache = {};
    const omniVideoCache = {};
    const pendingImageLoads = [];
    let pbrBoundCount = 0;
    let omniActiveCount = 0;

    function trackImageLoad(img, tex) {
      const p = new Promise((resolve) => {
        const done = () => {
          tex.needsUpdate = true;
          resolve();
        };
        if (img.complete && img.naturalWidth > 0) {
          done();
        } else {
          img.addEventListener('load', done, { once: true });
          img.addEventListener('error', () => resolve(), { once: true });
        }
      });
      pendingImageLoads.push(p);
    }

    function loadDataUriTexture(uri, isSrgb = true, repeatX = 1, repeatY = 1) {
      if (!uri) return null;
      const img = new Image();
      const tex = new THREE.Texture(img);
      tex.colorSpace = isSrgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(repeatX, repeatY);
      tex.anisotropy = 8;
      img.src = uri;
      trackImageLoad(img, tex);
      sharedTexSet.add(tex);
      return tex;
    }

    function getBasePBR(name) {
      if (!name || !mediaBundle.pbr || !mediaBundle.pbr[name]) return null;
      if (!pbrBaseCache[name]) {
        const entry = mediaBundle.pbr[name];
        pbrBaseCache[name] = {
          albedo: loadDataUriTexture(entry.albedo, true, 2, 2),
          normal: loadDataUriTexture(entry.normal, false, 2, 2),
          roughness: loadDataUriTexture(entry.roughness, false, 2, 2),
        };
      }
      return pbrBaseCache[name];
    }

    function getPBR(name, repeatX = 2.0, repeatY = 2.0) {
      const base = getBasePBR(name);
      if (!base) return null;
      if (Math.abs(repeatX - 2.0) < 0.01 && Math.abs(repeatY - 2.0) < 0.01) {
        return base;
      }
      const cloneTex = (src, srgb) => {
        const t = src.clone();
        t.image = src.image;
        t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
        t.wrapS = THREE.RepeatWrapping;
        t.wrapT = THREE.RepeatWrapping;
        t.repeat.set(repeatX, repeatY);
        if (src.image && src.image.complete && src.image.naturalWidth > 0) t.needsUpdate = true;
        else {
          src.image.addEventListener('load', () => { t.needsUpdate = true; }, { once: true });
        }
        sharedTexSet.add(t);
        pbrClonePool.push(t);
        return t;
      };
      return {
        albedo: cloneTex(base.albedo, true),
        normal: cloneTex(base.normal, false),
        roughness: cloneTex(base.roughness, false),
      };
    }

    function applyPBR(material, name, opts = {}) {
      if (!material) return material;
      const rx = Number(opts.repeatX || opts.repeat || 2.5);
      const ry = Number(opts.repeatY || opts.repeat || 2.5);
      const maps = getPBR(name, rx, ry);
      if (!maps) return material;
      const rawScale = opts.normalScale !== undefined ? Number(opts.normalScale) : 0.48;
      const nScale = rawScale * worldTokens.pbrNormalScale;
      if (opts.useAlbedo && !material.map) {
        material.map = maps.albedo;
      }
      material.normalMap = maps.normal;
      material.normalScale = new THREE.Vector2(nScale, nScale);
      if (!material.roughnessMap && opts.useRoughness !== false) {
        material.roughnessMap = maps.roughness;
      }
      material.userData = Object.assign({}, material.userData, { pbrMaterial: name, baseNormalScale: rawScale });
      material.needsUpdate = true;
      pbrBoundCount += 1;
      return material;
    }

    function ensurePlanarOrBoxUVs(geo) {
      if (!geo || !geo.attributes || !geo.attributes.position || geo.attributes.uv) return;
      const pos = geo.attributes.position;
      const norm = geo.attributes.normal;
      const uvs = new Float32Array(pos.count * 2);
      for (let i = 0; i < pos.count; i++) {
        const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
        const nx = norm ? Math.abs(norm.getX(i)) : 0;
        const ny = norm ? Math.abs(norm.getY(i)) : 1;
        const nz = norm ? Math.abs(norm.getZ(i)) : 0;
        if (ny >= nx && ny >= nz) {
          uvs[i * 2] = x * 0.5;
          uvs[i * 2 + 1] = z * 0.5;
        } else if (nx >= nz) {
          uvs[i * 2] = z * 0.5;
          uvs[i * 2 + 1] = y * 0.5;
        } else {
          uvs[i * 2] = x * 0.5;
          uvs[i * 2 + 1] = y * 0.5;
        }
      }
      geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    }

    // Automatically clothe untextured physical meshes in matching Nano Banana 3 Sobel PBR micro-relief
    function enrichSceneWithPBR(scene) {
      if (!scene || !mediaBundle.pbr || !Object.keys(mediaBundle.pbr).length) return;
      const seenMats = new Set();
      scene.traverse((obj) => {
        if (!obj.isMesh || obj.userData.__isCyclorama || obj.userData.__isHotspotCollider) return;
        ensurePlanarOrBoxUVs(obj.geometry);
        const mats = Array.isArray(obj.material) ? obj.material : (obj.material ? [obj.material] : []);
        for (const m of mats) {
          if (!m || seenMats.has(m)) continue;
          seenMats.add(m);
          if (!m.isMeshStandardMaterial && !m.isMeshPhysicalMaterial) continue;
          if (m.normalMap || (m.transmission && m.transmission > 0.25) || (m.transparent && m.opacity < 0.7)) continue;

          const c = m.color || { r: 0.8, g: 0.8, b: 0.8 };
          const luma = 0.299 * c.r + 0.587 * c.g + 0.114 * c.b;
          const warmth = (c.r - c.b);
          const metal = Number(m.metalness || 0);

          let chosen = 'limestone';
          let nScale = 0.34;
          let rep = 3.0;
          if (metal >= 0.45) {
            if (warmth > 0.08 && luma > 0.25) {
              chosen = 'brass';
              nScale = 0.38;
              rep = 4.0;
            } else {
              chosen = 'graphite';
              nScale = 0.32;
              rep = 4.0;
            }
          } else if (luma > 0.87 && Math.abs(warmth) < 0.12) {
            chosen = 'cotton_paper';
            nScale = 0.28;
            rep = 3.5;
          } else if (warmth > 0.11 && luma > 0.20 && luma < 0.76) {
            chosen = 'beechwood';
            nScale = 0.42;
            rep = 2.6;
          } else if (luma < 0.26) {
            chosen = 'graphite';
            nScale = 0.30;
            rep = 3.5;
          } else {
            chosen = warmth > 0.055 ? 'travertine' : 'limestone';
            nScale = 0.34;
            rep = 2.8;
          }
          if (mediaBundle.pbr[chosen]) {
            applyPBR(m, chosen, { repeat: rep, normalScale: nScale, useAlbedo: false, useRoughness: false });
          }
        }
      });
    }

    function getDomeTexture(name) {
      if (!name || !mediaBundle.domes || !mediaBundle.domes[name]) return null;
      if (!domeTexCache[name]) {
        const img = new Image();
        const tex = new THREE.Texture(img);
        tex.colorSpace = THREE.SRGBColorSpace;
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.ClampToEdgeWrapping;
        tex.minFilter = THREE.LinearFilter;
        tex.magFilter = THREE.LinearFilter;
        img.src = mediaBundle.domes[name];
        trackImageLoad(img, tex);
        sharedTexSet.add(tex);
        domeTexCache[name] = tex;
      }
      return domeTexCache[name];
    }

    function createOmniVideoTexture(name = 'optical_caustics') {
      const uri = mediaBundle.videos && (mediaBundle.videos[name] || Object.values(mediaBundle.videos)[0]);
      if (!uri) return null;
      if (!omniVideoCache[name]) {
        const vid = document.createElement('video');
        vid.src = uri;
        vid.muted = true;
        vid.loop = true;
        vid.playsInline = true;
        vid.autoplay = !(paused || reducedMotion);
        vid.crossOrigin = 'anonymous';
        vid.setAttribute('muted', '');
        vid.setAttribute('playsinline', '');
        vid.setAttribute('loop', '');
        if (!(paused || reducedMotion)) {
          vid.play().catch(() => {});
        }
        const vtex = new THREE.VideoTexture(vid);
        vtex.colorSpace = THREE.SRGBColorSpace;
        vtex.minFilter = THREE.LinearFilter;
        vtex.magFilter = THREE.LinearFilter;
        sharedTexSet.add(vtex);
        omniVideoCache[name] = { video: vid, texture: vtex };
        omniActiveCount += 1;
      } else if (!(paused || reducedMotion)) {
        omniVideoCache[name].video.play().catch(() => {});
      }
      return omniVideoCache[name].texture;
    }

    // Mounts a physical brushed-brass & optical-glass Gemini Omni 1.2 Flash portal / lens plate inside any 3D world
    function createOmniPortal(opts = {}) {
      const {
        video = 'optical_caustics',
        width = 1.65,
        height = 0.96,
        position = [0, 0.72, 0],
        rotation = [0, 0, 0],
        opacity = 0.88,
        frame = true,
      } = opts;
      const group = new THREE.Group();
      group.position.set(position[0], position[1], position[2]);
      group.rotation.set(rotation[0], rotation[1], rotation[2]);

      let radialMaskTex = null;
      if (!frame) {
        if (!omniVideoCache.__radialMask) {
          const mc = document.createElement('canvas');
          mc.width = 128;
          mc.height = 128;
          const mctx = mc.getContext('2d');
          const g = mctx.createRadialGradient(64, 64, 14, 64, 64, 62);
          g.addColorStop(0.0, '#ffffff');
          g.addColorStop(0.58, '#d8d8d8');
          g.addColorStop(0.86, '#484848');
          g.addColorStop(1.0, '#000000');
          mctx.fillStyle = '#000000';
          mctx.fillRect(0, 0, 128, 128);
          mctx.fillStyle = g;
          mctx.fillRect(0, 0, 128, 128);
          const mt = new THREE.CanvasTexture(mc);
          sharedTexSet.add(mt);
          omniVideoCache.__radialMask = mt;
        }
        radialMaskTex = omniVideoCache.__radialMask;
      }

      const vtex = createOmniVideoTexture(video);
      const screenMat = new THREE.MeshBasicMaterial({
        map: vtex || null,
        alphaMap: radialMaskTex,
        color: vtex ? 0xffffff : 0xdbe7f6,
        transparent: opacity < 0.999 || Boolean(radialMaskTex),
        opacity,
        depthWrite: Boolean(frame && opacity >= 0.999),
        side: THREE.DoubleSide,
        toneMapped: false,
      });
      const screenMesh = new THREE.Mesh(new THREE.PlaneGeometry(width, height), screenMat);
      screenMesh.userData.isOmniPortal = true;
      group.add(screenMesh);

      if (frame) {
        const bezelMat = new THREE.MeshPhysicalMaterial({
          color: 0xc29b4d,
          metalness: 0.84,
          roughness: 0.28,
        });
        applyPBR(bezelMat, 'brass', { repeat: 3, normalScale: 0.36 });
        const t = 0.036;
        const d = 0.042;
        const topB = new THREE.Mesh(new THREE.BoxGeometry(width + t * 2, t, d), bezelMat);
        topB.position.y = height * 0.5 + t * 0.5;
        const botB = topB.clone();
        botB.position.y = -height * 0.5 - t * 0.5;
        const leftB = new THREE.Mesh(new THREE.BoxGeometry(t, height, d), bezelMat);
        leftB.position.x = -width * 0.5 - t * 0.5;
        const rightB = leftB.clone();
        rightB.position.x = width * 0.5 + t * 0.5;
        for (const b of [topB, botB, leftB, rightB]) {
          b.castShadow = true;
          b.receiveShadow = true;
          group.add(b);
        }
      }
      return group;
    }

    // Cached Procedural Studio/Daylight HDR Environment Maps
    const envCache = {};
    let creatingEntry = null;
    function getEnvMap(preset = 'daylight') {
      if (!envCache[preset]) {
        envCache[preset] = buildProceduralEnvMap(THREE, renderer, preset);
        sharedTexSet.add(envCache[preset]);
      }
      return envCache[preset];
    }

    function setupPhysicalWorld(scene, opts = {}) {
      if (creatingEntry && scene) {
        creatingEntry._scenes.add(scene);
        creatingEntry._preset = opts.preset || 'daylight';
      }
      const {
        preset = 'daylight',
        bg = 0xf2efe9,
        fogColor = null,
        fogDensity = 0.0,
        envIntensity = 0.92,
        cyclorama = true,
      } = opts;
      if (bg !== null && bg !== undefined) {
        scene.background = new THREE.Color(bg);
      }
      scene.environment = getEnvMap(preset);
      if ('environmentIntensity' in scene) {
        scene.environmentIntensity = envIntensity * worldTokens.envIntensity;
      }
      if (fogDensity > 0) {
        scene.fog = new THREE.FogExp2(fogColor !== null ? fogColor : bg, fogDensity);
      }

      // Attach Nano Banana 3 360° panoramic cyclorama world enclosure so 360° orbit & wide zoom are deeply spatial
      const domeKey = preset === 'sky' ? 'stratosphere' : 'atelier';
      const domeTex = cyclorama !== false ? getDomeTexture(domeKey) : null;
      if (domeTex && preset !== 'sky') {
        const domeGeo = new THREE.SphereGeometry(42, 48, 32);
        const domeMat = new THREE.MeshBasicMaterial({
          map: domeTex,
          side: THREE.BackSide,
          transparent: true,
          opacity: worldTokens.cycloramaOpacity,
          depthWrite: false,
          fog: false,
          toneMapped: false,
        });
        const domeMesh = new THREE.Mesh(domeGeo, domeMat);
        domeMesh.position.y = 3.2;
        domeMesh.rotation.y = -Math.PI * 0.5;
        domeMesh.renderOrder = -10;
        domeMesh.frustumCulled = false;
        domeMesh.userData.__isCyclorama = true;
        scene.add(domeMesh);
        if (creatingEntry) creatingEntry._cycloramas.add(domeMesh);
      }
      return scene.environment;
    }

    function createSunLight(opts = {}) {
      const {
        color = 0xfff8ed,
        intensity = 2.35,
        position = [7, 12, 7],
        target = [0, 0, 0],
        mapSize = 2048,
        bounds = 11,
        near = 0.5,
        far = 48,
        bias = -0.00035,
        normalBias = 0.018,
      } = opts;
      const sun = new THREE.DirectionalLight(color, intensity * worldTokens.sunIntensity);
      sun.position.set(position[0], position[1], position[2]);
      sun.target.position.set(target[0], target[1], target[2]);
      sun.castShadow = true;
      sun.shadow.mapSize.set(mapSize, mapSize);
      sun.shadow.camera.left = -bounds;
      sun.shadow.camera.right = bounds;
      sun.shadow.camera.top = bounds;
      sun.shadow.camera.bottom = -bounds;
      sun.shadow.camera.near = near;
      sun.shadow.camera.far = far;
      sun.shadow.bias = bias;
      sun.shadow.normalBias = normalBias;
      sun.shadow.radius = 2.5;
      if (creatingEntry) creatingEntry._lights.add(sun);
      return sun;
    }

    // Full-screen transition quad scene
    const postScene = new THREE.Scene();
    postScene.__isPostScene = true;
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

    /* -----------------------------------------------------------------------
     * Universal 3D Exploration Rig (Orbit + Dolly Zoom + Pan + Focus-Dolly)
     * ----------------------------------------------------------------------- */
    const exploreTarget = {
      yaw: 0,         // degrees (-170 .. +170)
      pitch: 0,       // degrees (-24 .. +52)
      zoom: worldTokens.zoomDefault, // radius multiplier (0.40 .. 2.35)
      panX: 0,
      panY: 0,
      panZ: 0,
      focusPos: null, // [x, y, z] when inspecting an active 3D hotspot
      focusBlend: 0,
    };
    const exploreSmooth = {
      yaw: 0,
      pitch: 0,
      zoom: worldTokens.zoomDefault,
      panX: 0,
      panY: 0,
      panZ: 0,
      focusX: 0,
      focusY: 0,
      focusZ: 0,
      focusBlend: 0,
    };

    function resetExploration(immediate = false) {
      exploreTarget.yaw = 0;
      exploreTarget.pitch = 0;
      exploreTarget.zoom = worldTokens.zoomDefault;
      exploreTarget.panX = 0;
      exploreTarget.panY = 0;
      exploreTarget.panZ = 0;
      exploreTarget.focusPos = null;
      exploreTarget.focusBlend = 0;
      if (immediate) {
        exploreSmooth.yaw = 0;
        exploreSmooth.pitch = 0;
        exploreSmooth.zoom = worldTokens.zoomDefault;
        exploreSmooth.panX = 0;
        exploreSmooth.panY = 0;
        exploreSmooth.panZ = 0;
        exploreSmooth.focusBlend = 0;
      }
    }

    function isUserExploring() {
      return (
        qaOrbitState.active ||
        Math.abs(exploreSmooth.yaw) > 1.2 ||
        Math.abs(exploreSmooth.pitch) > 1.2 ||
        Math.abs(exploreSmooth.zoom - worldTokens.zoomDefault) > 0.035 ||
        Math.hypot(exploreSmooth.panX, exploreSmooth.panY, exploreSmooth.panZ) > 0.05
      );
    }

    // Track `camera.lookAt(x,y,z)` across all PerspectiveCameras so our universal 3D exploration rig knows the exact hero pivot!
    if (!THREE.PerspectiveCamera.prototype.__dstackLookHooked) {
      const origLookAt = THREE.PerspectiveCamera.prototype.lookAt;
      THREE.PerspectiveCamera.prototype.lookAt = function (x, y, z) {
        if (!this.__dstackHeroTarget) this.__dstackHeroTarget = new THREE.Vector3(0, 0.5, 0);
        if (x && x.isVector3) {
          this.__dstackHeroTarget.copy(x);
        } else {
          this.__dstackHeroTarget.set(Number(x) || 0, Number(y) || 0, Number(z) || 0);
        }
        return origLookAt.call(this, x, y, z);
      };
      THREE.PerspectiveCamera.prototype.__dstackLookHooked = true;
    }

    // Portrait-safe responsive FOV + live `--world-fov-scale` CSS token binding
    global.__DSTACK_WORLD_FOV_SCALE__ = worldTokens.fovScale;
    if (!THREE.PerspectiveCamera.prototype.__dstackPortraitFov) {
      const origUpdateProj = THREE.PerspectiveCamera.prototype.updateProjectionMatrix;
      THREE.PerspectiveCamera.prototype.updateProjectionMatrix = function () {
        if (this.__baseFov === undefined) this.__baseFov = this.fov;
        const fovMul = Number(global.__DSTACK_WORLD_FOV_SCALE__) || 1.0;
        const scaledBase = Math.max(12, Math.min(95, this.__baseFov * fovMul));
        const refAspect = 1.45;
        if (this.aspect > 0 && this.aspect < refAspect) {
          const baseRad = (scaledBase * Math.PI) / 180;
          const targetFov = (2 * Math.atan(Math.tan(baseRad * 0.5) * (refAspect / this.aspect)) * 180) / Math.PI;
          this.fov = Math.min(86, Math.max(scaledBase, targetFov));
        } else {
          this.fov = scaledBase;
        }
        return origUpdateProj.call(this);
      };
      THREE.PerspectiveCamera.prototype.__dstackPortraitFov = true;
    }

    let curIdx = 0;
    let trans = null;
    let blackout = false;
    let overlay = null;
    let paused = params.get('freeze') === '1' || params.get('freeze') === 'true';
    let qaHold = false;
    let globalT = 0;
    let frameCount = 0;
    let idleTimer = null;
    let activeWorldCamera = null;
    let activeWorldScene = null;
    let activePinId = null;
    let pinDismissedManually = false;

    const activeOverlays = [];

    function isWhisperOverlayActive() {
      if (staticOverlayOnly) return false;
      const e = entries && entries[curIdx];
      if (!e) return false;
      return e.getHotspots().length > 0;
    }

    const helpers = {
      THREE,
      foley,
      GROTESK_STACK,
      MONO_STACK,
      getEnvMap,
      getPBR,
      applyPBR,
      createOmniVideoTexture,
      createOmniPortal,
      setupPhysicalWorld,
      createSunLight,
      createOverlay: (o) => {
        const ov = createOverlay(THREE, () => ({ w: W, h: H, dpr: DPR }), o, isWhisperOverlayActive);
        activeOverlays.push(ov);
        if (creatingEntry) creatingEntry._overlays.add(ov);
        return ov;
      },
      createTextPlane: (o) => createTextPlane(THREE, o),
      easeOutCubic: (t) => 1 - Math.pow(1 - Math.max(0, Math.min(1, t)), 3),
      easeInOutCubic: (t) => {
        const x = Math.max(0, Math.min(1, t));
        return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
      },
      clamp: (x, a, b) => Math.max(a, Math.min(b, x)),
      lerp: (a, b, t) => a + (b - a) * t,
    };

    // Intercept `renderer.render(scene, camera)` for active 3D world cameras so user orbit/zoom/pan/focus works uniformly
    const origRendererRender = renderer.render.bind(renderer);
    const tmpHeroPos = new THREE.Vector3();
    const tmpTarget = new THREE.Vector3();
    renderer.render = function (scene, camera) {
      if (
        scene &&
        camera &&
        camera.isPerspectiveCamera &&
        !scene.__isOverlayScene &&
        !scene.__isPostScene
      ) {
        const ownerEntry = entries.find((e) => e._scenes.has(scene));
        const isCurrentPrimary = ownerEntry && ownerEntry.idx === curIdx && !trans;
        if (isCurrentPrimary) {
          activeWorldCamera = camera;
          activeWorldScene = scene;
        }

        // Modulate cyclorama visibility smoothly when orbiting or zooming wide
        if (ownerEntry && ownerEntry._cycloramas.size) {
          const exploreAmt = Math.min(
            1,
            Math.abs(exploreSmooth.yaw) / 42 +
            Math.max(0, exploreSmooth.zoom - worldTokens.zoomDefault) * 0.85 +
            (qaOrbitState.active ? 0.85 : 0)
          );
          for (const cyc of ownerEntry._cycloramas) {
            cyc.material.opacity = Math.min(0.95, worldTokens.cycloramaOpacity + exploreAmt * 0.44);
          }
        }

        // Only apply user interactive exploration to the active scene (or QA orbit to any rendered scene)
        const applyUser = Boolean(ownerEntry && ownerEntry.idx === curIdx);
        const effYawDeg = (applyUser ? exploreSmooth.yaw : 0) + (qaOrbitState.active ? qaOrbitState.yaw : 0);
        const effPitchDeg = (applyUser ? exploreSmooth.pitch : 0) + (qaOrbitState.active ? qaOrbitState.pitch : 0);
        const effZoom = applyUser ? exploreSmooth.zoom : 1.0;
        const effFocus = applyUser ? exploreSmooth.focusBlend : 0;
        const hasDelta =
          Math.abs(effYawDeg) > 0.001 ||
          Math.abs(effPitchDeg) > 0.001 ||
          Math.abs(effZoom - 1.0) > 0.001 ||
          effFocus > 0.001 ||
          (applyUser && (Math.abs(exploreSmooth.panX) + Math.abs(exploreSmooth.panY) + Math.abs(exploreSmooth.panZ) > 0.001));

        if (hasDelta) {
          tmpHeroPos.copy(camera.position);
          const heroT = camera.__dstackHeroTarget || new THREE.Vector3(0, 0.4, 0);
          tmpTarget.copy(heroT);
          if (applyUser) {
            tmpTarget.x += exploreSmooth.panX;
            tmpTarget.y += exploreSmooth.panY;
            tmpTarget.z += exploreSmooth.panZ;
            if (effFocus > 0.001) {
              tmpTarget.x = helpers.lerp(tmpTarget.x, exploreSmooth.focusX, effFocus * 0.58);
              tmpTarget.y = helpers.lerp(tmpTarget.y, exploreSmooth.focusY, effFocus * 0.58);
              tmpTarget.z = helpers.lerp(tmpTarget.z, exploreSmooth.focusZ, effFocus * 0.58);
            }
          }

          const dx = tmpHeroPos.x - heroT.x;
          const dy = tmpHeroPos.y - heroT.y;
          const dz = tmpHeroPos.z - heroT.z;
          const baseRadius = Math.max(0.45, Math.hypot(dx, dy, dz));
          const baseYaw = Math.atan2(dx, dz);
          const basePitch = Math.asin(helpers.clamp(dy / baseRadius, -0.99, 0.99));

          const yaw = baseYaw + (effYawDeg * Math.PI) / 180;
          const minPitch = ownerEntry && ownerEntry._preset === 'sky' ? -0.34 : 0.05;
          const pitch = helpers.clamp(basePitch + (effPitchDeg * Math.PI) / 180, minPitch, 1.44);
          const focusZoomMul = 1.0 - effFocus * 0.16;
          const radius = helpers.clamp(baseRadius * effZoom * focusZoomMul, 0.85, 42.0);

          const cx = tmpTarget.x + radius * Math.cos(pitch) * Math.sin(yaw);
          const minY = ownerEntry && ownerEntry._preset === 'sky' ? -12.0 : 0.14;
          const cy = Math.max(minY, tmpTarget.y + radius * Math.sin(pitch));
          const cz = tmpTarget.z + radius * Math.cos(pitch) * Math.cos(yaw);

          camera.position.set(cx, cy, cz);
          const origLook = THREE.PerspectiveCamera.prototype.lookAt;
          // Call Object3D.lookAt directly without overwriting __dstackHeroTarget
          THREE.Object3D.prototype.lookAt.call(camera, tmpTarget.x, tmpTarget.y, tmpTarget.z);
          camera.updateMatrixWorld();

          origRendererRender(scene, camera);

          // Restore scene's own camera coordinates after render so incremental cameras never drift
          camera.position.copy(tmpHeroPos);
          THREE.Object3D.prototype.lookAt.call(camera, heroT.x, heroT.y, heroT.z);
          return;
        }
      }
      return origRendererRender(scene, camera);
    };

    function disposeSceneGraph(sc) {
      if (!sc || !sc.traverse) return;
      sc.traverse((obj) => {
        if (obj.geometry && obj.geometry.dispose) obj.geometry.dispose();
        const mats = Array.isArray(obj.material) ? obj.material : (obj.material ? [obj.material] : []);
        for (const m of mats) {
          for (const k of Object.keys(m)) {
            const v = m[k];
            if (v && v.isTexture && !sharedTexSet.has(v) && v.dispose) v.dispose();
          }
          if (m.dispose) m.dispose();
        }
        if (obj.shadow && obj.shadow.map && obj.shadow.map.dispose) {
          obj.shadow.map.dispose();
          obj.shadow.map = null;
        }
      });
    }

    // Synthesize rich default 3D Spatial Action Hotspots if a scene hasn't provided explicit `def.hotspots`,
    // or enrich explicit `def.hotspots` with beat/causal metadata!
    function resolveEntryHotspots(entry) {
      const def = entry.def;
      if (Array.isArray(def.hotspots) && def.hotspots.length > 0) {
        return def.hotspots.map((h, i) => ({
          id: h.id || `hs-${i}`,
          pos: Array.isArray(h.pos) ? h.pos : [0, 0.8, 0],
          beat: h.beat !== undefined ? Number(h.beat) : Math.min(i, entry.state.beats.length - 1),
          badge: h.badge || (i === 0 ? 'PROBLEM' : (i === def.hotspots.length - 1 ? 'UNBLOCKS → NEXT' : '3D MECHANISM')),
          label: h.label || `Step ${i + 1}`,
          title: h.title || def.title,
          body: h.body || (entry.state.beats[Math.min(i, entry.state.beats.length - 1)] || {}).note || '',
          bridge: h.bridge || (def.unblocks ? `UNBLOCKS: ${def.unblocks}` : ''),
          actionLabel: h.actionLabel || (h.playKey ? `⚡ Toggle ${h.label || 'Test'}` : '▶ Actuate Mechanism'),
          playKey: h.playKey || null,
          radius: Number(h.radius || 0.65),
        }));
      }

      // Automatic fallback from beats + solves/unblocks so every scene has playable spatial pop-up callouts
      const spots = [];
      const nB = entry.state.beats.length;
      const anchorPresets = [
        [-1.45, 0.92, 0.35],
        [0.15, 1.08, 0.15],
        [1.55, 0.95, -0.15],
        [0.45, 1.35, 0.55],
      ];
      for (let bi = 0; bi < nB; bi++) {
        const b = entry.state.beats[bi] || {};
        spots.push({
          id: `beat-${bi}`,
          pos: anchorPresets[bi % anchorPresets.length],
          beat: bi,
          badge: bi === 0 ? (def.solves ? `SOLVES · ${def.solves}` : 'ESTABLISH WORLD') : (bi === nB - 1 ? 'CAUSAL UNLOCK' : `MECHANISM · BEAT ${bi + 1}`),
          label: `Beat ${bi + 1}`,
          title: def.title,
          body: b.note || def.solves || def.title,
          bridge: bi === nB - 1 && def.unblocks ? `UNBLOCKS: ${def.unblocks}` : '',
          actionLabel: bi < nB - 1 ? `▶ Actuate Beat ${bi + 2}` : '⚡ Replay Mechanism',
          playKey: null,
          radius: 0.72,
        });
      }
      return spots;
    }

    // Build clickable 3D Hotspot Colliders + Physical 3D Brushed-Brass Causal Exit Portal (`NEXT ->`) inside the 3D scene
    function attachWorldInteractables(entry) {
      const firstScene = entry._scenes.values().next().value;
      if (!firstScene) return;
      const hotspots = entry.getHotspots();
      const colliderMat = new THREE.MeshBasicMaterial({
        transparent: true,
        opacity: 0.0,
        depthWrite: false,
      });

      for (const h of hotspots) {
        const hit = new THREE.Mesh(new THREE.SphereGeometry(h.radius || 0.65, 12, 10), colliderMat);
        hit.position.set(h.pos[0], h.pos[1], h.pos[2]);
        hit.userData.__isHotspotCollider = true;
        hit.userData.hotspotId = h.id;
        firstScene.add(hit);
        entry._pickables.push(hit);
      }

      // Add a subtle, tactile physical 3D Causal Exit Portal plinth on scenes 0..N-2 so users can click in 3D to fly to the next world!
      if (entry.idx < sceneDefs.length - 1 && entry.def.portal !== false) {
        const pPos = Array.isArray(entry.def.portalPos)
          ? entry.def.portalPos
          : (entry._preset === 'sky' ? [3.2, 0.15, -1.6] : [3.45, 0.08, 1.85]);
        const portalGroup = new THREE.Group();
        portalGroup.position.set(pPos[0], pPos[1], pPos[2]);

        const baseMat = new THREE.MeshPhysicalMaterial({
          color: 0xc8a252,
          metalness: 0.86,
          roughness: 0.26,
        });
        applyPBR(baseMat, 'brass', { repeat: 2, normalScale: 0.36 });
        const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.30, 0.045, 28), baseMat);
        ring.castShadow = true;
        ring.receiveShadow = true;
        ring.userData.isNextWorldPortal = true;
        portalGroup.add(ring);

        const coreMat = new THREE.MeshPhysicalMaterial({
          color: 0xf7f4ec,
          roughness: 0.32,
          metalness: 0.05,
          clearcoat: 0.3,
        });
        const arrowBlock = new THREE.Mesh(new THREE.ConeGeometry(0.11, 0.22, 4), coreMat);
        arrowBlock.rotation.z = -Math.PI * 0.5;
        arrowBlock.position.y = 0.09;
        arrowBlock.castShadow = true;
        arrowBlock.userData.isNextWorldPortal = true;
        portalGroup.add(arrowBlock);

        const portalHit = new THREE.Mesh(new THREE.SphereGeometry(0.55, 10, 8), colliderMat);
        portalHit.userData.__isHotspotCollider = true;
        portalHit.userData.isNextWorldPortal = true;
        portalGroup.add(portalHit);

        firstScene.add(portalGroup);
        entry._portalMesh = portalGroup;
        entry._pickables.push(ring, arrowBlock, portalHit);
      }
    }

    const entries = sceneDefs.map((def, idx) => {
      const beats = def.beats && def.beats.length ? def.beats : [{ dur: 3.5, note: '' }];
      const playState = Object.assign({ counterfactual: false, pulse: 0 }, def.initialPlay || {});
      const state = {
        index: idx,
        intervention: Boolean(def.intervention?.initial),
        beat: 0,
        beatT: 0,
        sceneT: 0,
        pointer: { x: 0, y: 0 },
        orbit: sceneLegacyOrbitView,
        get isExploring() { return isUserExploring(); },
        play: playState,
        reducedMotion,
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
      let cachedHotspots = null;
      return {
        def,
        idx,
        state,
        inst: null,
        thumbUrl: def.thumb || '',
        _preset: 'daylight',
        _scenes: new Set(),
        _lights: new Set(),
        _overlays: new Set(),
        _cycloramas: new Set(),
        _pickables: [],
        _portalMesh: null,
        getHotspots() {
          if (!cachedHotspots) cachedHotspots = resolveEntryHotspots(this);
          return cachedHotspots;
        },
        ensureInit() {
          if (!this.inst) {
            const prevCreating = creatingEntry;
            creatingEntry = this;
            try {
              this.inst = def.create(helpers);
            } finally {
              creatingEntry = prevCreating;
            }
            for (const sc of this._scenes) enrichSceneWithPBR(sc);
            attachWorldInteractables(this);
            if (this.inst && this.inst.resize) this.inst.resize(W, H);
          }
          return this.inst;
        },
        park() {
          if (!this.inst) return;
          if (this.inst.park) this.inst.park();
          for (const l of this._lights) {
            if (l.shadow && l.shadow.map && l.shadow.map.dispose) {
              l.shadow.map.dispose();
              l.shadow.map = null;
            }
          }
          for (const sc of this._scenes) disposeSceneGraph(sc);
          for (const ov of this._overlays) {
            if (ov.dispose) ov.dispose();
            const ix = activeOverlays.indexOf(ov);
            if (ix >= 0) activeOverlays.splice(ix, 1);
          }
          this._lights.clear();
          this._scenes.clear();
          this._overlays.clear();
          this._cycloramas.clear();
          this._pickables = [];
          this._portalMesh = null;
          this.inst = null;
        },
      };
    });

    function parkFarScenes(anchorIdx) {
      entries.forEach((e, i) => {
        if (Math.abs(i - anchorIdx) > 2) e.park();
      });
    }

    function syncAmbientStemForEntry(entry) {
      if (!entry) return;
      const stem = entry.def.audioStem || (entry._preset === 'sky' ? 'stratosphere_loop' : 'atelier_loop');
      foley.setAmbientStem(stem);
    }

    // Build deterministic global timeline segments for window.renderAt(t) & window.__essay
    const timelineSegments = [];
    let totalDurationSec = 0;
    for (let si = 0; si < entries.length; si++) {
      const e = entries[si];
      let sceneElapsed = 0;
      for (let bi = 0; bi < e.state.beats.length; bi++) {
        const bDef = e.state.beats[bi];
        const bDur = Math.max(0.25, Number(bDef.dur) || 3.2);
        const bHold = Math.max(0.15, Number(bDef.hold !== undefined ? bDef.hold : 0.7));
        const segDur = bDur + bHold;
        timelineSegments.push({
          kind: 'beat',
          start: totalDurationSec,
          end: totalDurationSec + segDur,
          sceneIdx: si,
          beatIdx: bi,
          bDur,
          sceneBaseT: sceneElapsed,
        });
        totalDurationSec += segDur;
        sceneElapsed += segDur;
      }
      if (si < entries.length - 1) {
        const nextDef = entries[si + 1].def;
        const tDur = Math.max(0.25, Number(nextDef.transitionDur) || 0.92);
        timelineSegments.push({
          kind: 'trans',
          start: totalDurationSec,
          end: totalDurationSec + tDur,
          fromIdx: si,
          toIdx: si + 1,
          tDur,
          fromEndT: sceneElapsed,
        });
        totalDurationSec += tDur;
      }
    }
    totalDurationSec = Math.max(1.0, totalDurationSec);

    const pointerTarget = { x: 0, y: 0 };
    const pointerSmooth = { x: 0, y: 0 };
    const startWall = performance.now();

    /* -----------------------------------------------------------------------
     * Dynamic Spatial Pop-Up Typography (`#spatial-pins`) + Tactile World Dock
     * Projects 3D mechanism coordinates `(x, y, z)` to 2D viewport with 1px
     * 45° elbow SVG `<polyline>` leader lines and interactive action triggers!
     * ----------------------------------------------------------------------- */
    const projVec = new THREE.Vector3();
    let pinDomSignature = '';
    let pinRefs = null; // { svg, line, ring, beacons: Map, card, cardTitle, cardBadge, cardBody, cardBridge, actBtn, portalTag }

    function selectHotspot(entry, hotspot, userTriggered = false) {
      if (!entry || !hotspot) return;
      activePinId = hotspot.id;
      pinDismissedManually = false;

      if (userTriggered) {
        foley.unlock();
        const pan = hotspot.pos ? helpers.clamp(hotspot.pos[0] / 3.5, -0.8, 0.8) : 0;
        foley.beat('hotspot', pan);

        // Focus-dolly camera gently toward the clicked 3D mechanism!
        exploreTarget.focusPos = hotspot.pos.slice();
        exploreTarget.focusBlend = 1.0;

        if (hotspot.playKey) {
          entry.state.play[hotspot.playKey] = !entry.state.play[hotspot.playKey];
          entry.state.play.pulse = 1.0;
        }
        if (typeof hotspot.beat === 'number' && hotspot.beat >= 0 && hotspot.beat < entry.state.beats.length) {
          if (entry.state.beat !== hotspot.beat || entry.state.beatT >= 0.98) {
            entry.state.beat = hotspot.beat;
            entry.state.beatT = 0.0;
            paused = false;
            qaHold = false;
          }
        }
        if (typeof entry.def.onHotspot === 'function') {
          entry.def.onHotspot(hotspot, entry.state, helpers);
        }
      }
      renderDock();
      rebuildSpatialPinsDOM();
    }

    function syncDefaultPinForBeat(entry) {
      if (!entry || pinDismissedManually) return;
      if (W <= 480 && H <= 360 && entry.def.intervention) {
        activePinId = null;
        rebuildSpatialPinsDOM();
        return;
      }
      const spots = entry.getHotspots();
      if (!spots.length) { activePinId = null; return; }
      const match = spots.find((s) => s.beat === entry.state.beat) || spots[Math.min(entry.state.beat, spots.length - 1)];
      if (match && activePinId !== match.id) {
        activePinId = match.id;
        rebuildSpatialPinsDOM();
      }
    }

    function isAnyOverlayFullSlide(entry) {
      if (!entry) return false;
      for (const ov of entry._overlays) {
        if (ov.isFullSlide && ov.isFullSlide()) return true;
      }
      return false;
    }

    function rebuildSpatialPinsDOM() {
      const cur = entries[curIdx];
      const spots = cur ? cur.getHotspots() : [];
      const sig = `${curIdx}|${activePinId || 'none'}|${pinDismissedManually ? 1 : 0}|${spots.map((s) => s.id).join(',')}`;
      if (sig === pinDomSignature && pinRefs) return;
      pinDomSignature = sig;

      pinsRoot.innerHTML = '';
      if (!cur || !spots.length || staticOverlayOnly || hideChromeForCapture) {
        pinRefs = null;
        return;
      }

      const ns = 'http://www.w3.org/2000/svg';
      const svg = document.createElementNS(ns, 'svg');
      svg.setAttribute('class', 'pin-svg');
      const poly = document.createElementNS(ns, 'polyline');
      poly.setAttribute('class', 'pin-leader');
      const dot = document.createElementNS(ns, 'circle');
      dot.setAttribute('class', 'pin-anchor-dot');
      dot.setAttribute('r', '4');
      svg.appendChild(poly);
      svg.appendChild(dot);
      pinsRoot.appendChild(svg);

      const beacons = new Map();
      spots.forEach((sp, idx) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'pin-beacon' + (sp.id === activePinId && !pinDismissedManually ? ' is-active' : '');
        btn.setAttribute('aria-label', `${sp.label}: ${sp.title}`);
        const glyph = sp.playKey ? '⚡' : String(idx + 1);
        btn.innerHTML = `<span class="pin-num">${glyph}</span><span class="pin-chip">${sp.label}</span>`;
        btn.addEventListener('click', (ev) => {
          ev.stopPropagation();
          if (activePinId === sp.id && !pinDismissedManually) {
            // Re-clicking active pin actuates its mechanism or toggles counterfactual!
            selectHotspot(cur, sp, true);
          } else {
            selectHotspot(cur, sp, true);
          }
        });
        pinsRoot.appendChild(btn);
        beacons.set(sp.id, btn);
      });

      // Floating 3D-projected Portal Pill (`Next Layer ->`)
      let portalBtn = null;
      if (cur._portalMesh && cur.idx < entries.length - 1) {
        portalBtn = document.createElement('button');
        portalBtn.type = 'button';
        portalBtn.className = 'pin-portal';
        const nextTitle = entries[cur.idx + 1].def.title.replace(/^\d+\s*·\s*/, '');
        portalBtn.innerHTML = `<span>Next: ${nextTitle}</span><b>&rarr;</b>`;
        portalBtn.addEventListener('click', (ev) => {
          ev.stopPropagation();
          foley.unlock();
          foley.beat('portal', 0.4);
          resetExploration(false);
          startTransition(cur.idx + 1, 0);
        });
        pinsRoot.appendChild(portalBtn);
      }

      let card = null;
      const activeSpot = !pinDismissedManually ? spots.find((s) => s.id === activePinId) : null;
      if (activeSpot) {
        card = document.createElement('aside');
        card.className = 'pin-card' + (cur._preset === 'sky' ? ' is-sky' : '');
        card.setAttribute('role', 'region');
        card.setAttribute('aria-label', activeSpot.title);

        const liveOv = cur._overlays.size ? cur._overlays.values().next().value.getState() : {};
        const bridgeText = activeSpot.bridge || liveOv.bridge || (cur.def.unblocks ? `UNBLOCKS: ${cur.def.unblocks}` : '');

        card.innerHTML = `
          <div class="pin-card-head">
            <span class="pin-badge">${activeSpot.badge}</span>
            <button type="button" class="pin-close" aria-label="Minimize callout">&times;</button>
          </div>
          <h2 class="pin-title">${activeSpot.title}</h2>
          <p class="pin-body">${activeSpot.body}</p>
          ${bridgeText ? `<div class="pin-bridge">${bridgeText}</div>` : ''}
          <div class="pin-actions">
            <button type="button" class="pin-act-btn">${activeSpot.actionLabel}</button>
          </div>
        `;
        card.querySelector('.pin-close').addEventListener('click', (ev) => {
          ev.stopPropagation();
          pinDismissedManually = true;
          exploreTarget.focusBlend = 0;
          rebuildSpatialPinsDOM();
        });
        card.querySelector('.pin-act-btn').addEventListener('click', (ev) => {
          ev.stopPropagation();
          if (activeSpot.playKey) {
            selectHotspot(cur, activeSpot, true);
          } else {
            // Advance to next hotspot/beat in this 3D world so user plays through the causal sequence!
            const curSpotIdx = spots.findIndex((s) => s.id === activeSpot.id);
            const nextSpot = spots[(curSpotIdx + 1) % spots.length];
            selectHotspot(cur, nextSpot, true);
          }
        });
        pinsRoot.appendChild(card);
      }

      pinRefs = { svg, poly, dot, beacons, card, activeSpot, portalBtn };
    }

    function updateSpatialPinsProjection() {
      const cur = entries[curIdx];
      if (!cur || !activeWorldCamera || trans || overlay || blackout || hideChromeForCapture || isAnyOverlayFullSlide(cur)) {
        pinsRoot.style.opacity = '0';
        pinsRoot.style.pointerEvents = 'none';
        return;
      }
      if (!pinRefs) rebuildSpatialPinsDOM();
      if (!pinRefs) return;

      pinsRoot.style.opacity = '1';
      pinsRoot.style.pointerEvents = 'none';
      pinRefs.svg.setAttribute('viewBox', `0 0 ${W} ${H}`);

      const spots = cur.getHotspots();
      let activeScreen = null;

      for (const sp of spots) {
        const btn = pinRefs.beacons.get(sp.id);
        if (!btn) continue;
        projVec.set(sp.pos[0], sp.pos[1], sp.pos[2]);
        projVec.project(activeWorldCamera);
        const behind = projVec.z > 1.0;
        const sx = (projVec.x * 0.5 + 0.5) * W;
        const sy = (-projVec.y * 0.5 + 0.5) * H;
        const inBounds = !behind && sx >= 18 && sx <= W - 18 && sy >= 24 && sy <= H - 56;
        btn.style.opacity = inBounds ? '1' : '0';
        btn.style.pointerEvents = inBounds ? 'auto' : 'none';
        btn.style.transform = `translate3d(${Math.round(sx)}px, ${Math.round(sy)}px, 0) translate(-50%, -50%)`;
        if (pinRefs.activeSpot && sp.id === pinRefs.activeSpot.id && !behind) {
          activeScreen = { x: helpers.clamp(sx, 28, W - 28), y: helpers.clamp(sy, 38, H - 72) };
        }
      }

      if (pinRefs.portalBtn && cur._portalMesh) {
        projVec.copy(cur._portalMesh.position);
        projVec.y += 0.34;
        projVec.project(activeWorldCamera);
        const behind = projVec.z > 1.0;
        const halfPW = Math.min(W * 0.48, Math.max(74, ((pinRefs.portalBtn.offsetWidth || 180) * 0.5) + 14));
        const px = helpers.clamp((projVec.x * 0.5 + 0.5) * W, halfPW, Math.max(halfPW, W - halfPW));
        const maxPy = (cur.def.intervention && px > W - 360) ? (H - 144) : (H - 82);
        const py = helpers.clamp((-projVec.y * 0.5 + 0.5) * H, 48, Math.max(52, maxPy));
        pinRefs.portalBtn.style.opacity = behind ? '0' : '1';
        pinRefs.portalBtn.style.pointerEvents = behind ? 'none' : 'auto';
        pinRefs.portalBtn.style.transform = `translate3d(${Math.round(px)}px, ${Math.round(py)}px, 0) translate(-50%, -100%)`;
      }

      if (pinRefs.card && activeScreen) {
        const isMobileNarrow = W < 640;
        const cardW = Math.min(isMobileNarrow ? W - 28 : 352, W - 28);
        const cardH = pinRefs.card.offsetHeight || 176;

        let cardX, cardY, placedAbove;
        if (isMobileNarrow) {
          cardX = Math.round((W - cardW) * 0.5);
          placedAbove = activeScreen.y >= H * 0.48;
          cardY = placedAbove
            ? Math.max(44, Math.round(activeScreen.y - cardH - 44))
            : Math.min(H - cardH - 76, Math.round(activeScreen.y + 44));
        } else if (activeScreen.y > cardH + 66) {
          // Prefer open upper daylight/sky architectural band above the 3D workbench so zero 3D parts are occluded!
          placedAbove = true;
          const shiftX = activeScreen.x < W * 0.5 ? 28 : -(cardW + 28);
          const candidateX = activeScreen.x < W * 0.35
            ? activeScreen.x - 24
            : (activeScreen.x > W * 0.65 ? activeScreen.x - cardW + 24 : activeScreen.x + shiftX * 0.35 - cardW * 0.32);
          cardX = Math.round(helpers.clamp(candidateX, 24, W - cardW - 24));
          cardY = Math.round(helpers.clamp(activeScreen.y - cardH - 56, 46, H - cardH - 82));
        } else {
          // Mechanism sits higher in frame: place card horizontally beside it in the open upper plaster/sky band
          placedAbove = false;
          const placeRight = activeScreen.x < W * 0.52;
          const rawX = placeRight ? activeScreen.x + 64 : activeScreen.x - cardW - 64;
          cardX = Math.round(helpers.clamp(rawX, 24, W - cardW - 24));
          cardY = Math.round(helpers.clamp(activeScreen.y - cardH * 0.65, 52, H - cardH - 86));
        }

        pinRefs.card.style.width = `${cardW}px`;
        pinRefs.card.style.transform = `translate3d(${cardX}px, ${cardY}px, 0)`;
        pinRefs.card.style.opacity = '1';
        pinRefs.card.style.pointerEvents = 'auto';

        // Crisp 45-degree architectural elbow SVG leader polyline from 3D mechanism (ax, ay) to card edge (tx, ty)
        const ax = Math.round(activeScreen.x);
        const ay = Math.round(activeScreen.y);
        let tx, ty, ex, ey;
        if (placedAbove && ay >= cardY + cardH + 10) {
          tx = Math.round(helpers.clamp(ax + (cardX + cardW * 0.5 - ax) * 0.35, cardX + 24, cardX + cardW - 24));
          ty = cardY + cardH;
          const dx = tx - ax;
          const dy = ty - ay; // negative
          const diag = Math.min(Math.abs(dx), Math.abs(dy) * 0.58);
          ex = Math.round(ax + Math.sign(dx || 1) * diag);
          ey = Math.round(ay - diag);
        } else if (!placedAbove && cardY >= ay + 10) {
          tx = Math.round(helpers.clamp(ax + (cardX + cardW * 0.5 - ax) * 0.35, cardX + 24, cardX + cardW - 24));
          ty = cardY;
          const dx = tx - ax;
          const dy = ty - ay;
          const diag = Math.min(Math.abs(dx), Math.abs(dy) * 0.58);
          ex = Math.round(ax + Math.sign(dx || 1) * diag);
          ey = Math.round(ay + diag);
        } else {
          const cardCenterX = cardX + cardW * 0.5;
          tx = cardCenterX >= ax ? cardX : (cardX + cardW);
          ty = Math.round(helpers.clamp(ay, cardY + 22, cardY + cardH - 22));
          const dx = tx - ax;
          const dy = ty - ay;
          const diag = Math.min(Math.abs(dx) * 0.55, Math.abs(dy));
          ex = Math.round(ax + Math.sign(dx || 1) * diag);
          ey = Math.round(ay + Math.sign(dy || 1) * diag);
        }

        pinRefs.poly.setAttribute('points', `${ax},${ay} ${ex},${ey} ${tx},${ty}`);
        pinRefs.poly.style.opacity = '1';
        pinRefs.dot.setAttribute('cx', String(ax));
        pinRefs.dot.setAttribute('cy', String(ay));
        pinRefs.dot.style.opacity = '1';
      } else {
        pinRefs.poly.style.opacity = '0';
        pinRefs.dot.style.opacity = '0';
        if (pinRefs.card) {
          pinRefs.card.style.opacity = '0';
          pinRefs.card.style.pointerEvents = 'none';
        }
      }
    }

    /* -----------------------------------------------------------------------
     * Tactile Bottom World Dock (`#world-dock`)
     * Supports 1-tap Prev/Next World, Hotspot Play Chips, View Reset, Lyria Sound, & 14-Layer Ladder
     * ----------------------------------------------------------------------- */
    function renderDock() {
      if (hideChromeForCapture) {
        dockRoot.innerHTML = '';
        dockRoot.style.display = 'none';
        return;
      }
      const cur = entries[curIdx];
      if (!cur) return;
      dockRoot.style.display = 'flex';
      const spots = cur.getHotspots();
      const aud = foley.audioStatus();
      const soundOn = aud.unlocked && !aud.muted;

      const spotButtons = spots.map((sp, i) => {
        const active = !pinDismissedManually && sp.id === activePinId;
        const glyph = sp.playKey ? '⚡' : String(i + 1);
        return `<button type="button" class="dock-spot${active ? ' is-active' : ''}" data-spot="${sp.id}" title="${sp.label}: ${sp.title}">${glyph}</button>`;
      }).join('');

      dockRoot.innerHTML = `
        <button type="button" class="dock-btn" data-act="prev" ${curIdx === 0 ? 'disabled' : ''} aria-label="Previous 3D world">&larr;</button>
        <button type="button" class="dock-btn dock-layer" data-act="ladder" title="Open 14-Layer Causal Ladder [L]">
          <span>${String(curIdx).padStart(2, '0')}/${String(entries.length - 1).padStart(2, '0')}</span>
        </button>
        <div class="dock-spots" role="group" aria-label="Scene Mechanisms">${spotButtons}</div>
        <button type="button" class="dock-btn" data-act="reset" title="Reset 3D camera orbit & zoom [R]" aria-label="Reset camera">&#8634;</button>
        <button type="button" class="dock-btn${soundOn ? ' is-on' : ''}" data-act="sound" title="Toggle Lyria ambient loop & foley [M]" aria-label="Toggle sound">${soundOn ? '&#9835;' : '&#9834;'}</button>
        <button type="button" class="dock-btn" data-act="next" ${curIdx >= entries.length - 1 ? 'disabled' : ''} aria-label="Next 3D world">&rarr;</button>
      `;

      dockRoot.querySelectorAll('[data-spot]').forEach((b) => {
        b.addEventListener('click', (ev) => {
          ev.stopPropagation();
          const sp = spots.find((s) => s.id === b.dataset.spot);
          if (sp) selectHotspot(cur, sp, true);
        });
      });

      dockRoot.querySelectorAll('[data-act]').forEach((b) => {
        b.addEventListener('click', (ev) => {
          ev.stopPropagation();
          const act = b.dataset.act;
          if (act === 'prev' && curIdx > 0) {
            foley.unlock();
            resetExploration(false);
            startTransition(curIdx - 1, 0);
          } else if (act === 'next' && curIdx < entries.length - 1) {
            foley.unlock();
            resetExploration(false);
            startTransition(curIdx + 1, 0);
          } else if (act === 'reset') {
            foley.unlock();
            foley.beat('click');
            resetExploration(false);
          } else if (act === 'sound') {
            if (!aud.unlocked) {
              foley.setMuted(false);
              foley.unlock();
              syncAmbientStemForEntry(cur);
              foley.beat('chime');
            } else {
              foley.setMuted(!foley.isMuted());
            }
            setTimeout(renderDock, 60);
          } else if (act === 'ladder') {
            overlay = overlay === 'ladder' ? null : 'ladder';
            renderUI();
          }
        });
      });
    }

    function handleResize() {
      const vv = window.visualViewport;
      W = Math.max(2, Math.round((vv && vv.width) || window.innerWidth));
      H = Math.max(2, Math.round((vv && vv.height) || window.innerHeight));
      DPR = Math.min(2, window.devicePixelRatio || 1);
      renderer.setPixelRatio(DPR);
      renderer.setSize(W, H, false);
      rtA.setSize(Math.max(2, Math.floor(W * DPR)), Math.max(2, Math.floor(H * DPR)));
      rtB.setSize(Math.max(2, Math.floor(W * DPR)), Math.max(2, Math.floor(H * DPR)));
      postMat.uniforms.uRes.value.set(W, H);
      for (const ov of activeOverlays) ov.resize();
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
      renderUI();
      renderDock();
    }

    function captureThumbIfNeeded(entry) {
      if (entry.thumbUrl) return;
      try {
        const wasNull = !entry.inst;
        entry.ensureInit();
        renderer.setRenderTarget(null);
        entry.inst.render(renderer, entry.state, 0.016);
        entry.thumbUrl = canvas.toDataURL('image/jpeg', 0.68);
        if (wasNull && Math.abs(entry.idx - curIdx) > 2) entry.park();
      } catch (_) {}
    }

    function startTransition(toIdx, beatIndex = 0) {
      qaHold = false;
      const clamped = Math.max(0, Math.min(entries.length - 1, toIdx));
      if (clamped === curIdx && !trans) return;
      const fromEntry = entries[curIdx];
      const toEntry = entries[clamped];
      fromEntry.ensureInit();
      toEntry.ensureInit();
      toEntry.state.beat = Math.max(0, Math.min(toEntry.state.beats.length - 1, beatIndex));
      toEntry.state.beatT = 0;
      toEntry.state.sceneT = 0;

      resetExploration(false);
      pinDismissedManually = false;
      activePinId = null;

      const kindName = reducedMotion ? 'fade' : (toEntry.def.enterWith || 'fade');
      const dur = reducedMotion ? 0.28 : (toEntry.def.transitionDur || 0.92);
      foley.transition(kindName);
      syncAmbientStemForEntry(toEntry);

      trans = {
        fromIdx: curIdx,
        toIdx: clamped,
        progress: 0,
        dur,
        kind: KIND_MAP[kindName] !== undefined ? KIND_MAP[kindName] : 0,
      };
      curIdx = clamped;
      syncDefaultPinForBeat(toEntry);
      syncHash();
    }

    function advance() {
      qaHold = false;
      paused = false;
      foley.unlock();
      syncAmbientStemForEntry(entries[curIdx]);
      if (overlay) { overlay = null; renderUI(); return; }
      if (trans) {
        trans.progress = 1;
        trans = null;
        parkFarScenes(curIdx);
        renderUI();
        return;
      }
      const cur = entries[curIdx];
      if (cur.state.beat < cur.state.beats.length - 1) {
        cur.state.beat += 1;
        cur.state.beatT = 0;
        pinDismissedManually = false;
        syncDefaultPinForBeat(cur);
        const bDef = cur.state.beats[cur.state.beat];
        foley.beat((bDef && bDef.sfx) || 'click');
        syncHash();
      } else if (curIdx < entries.length - 1) {
        startTransition(curIdx + 1, 0);
      }
    }

    function retreat() {
      qaHold = false;
      paused = false;
      foley.unlock();
      syncAmbientStemForEntry(entries[curIdx]);
      if (overlay) { overlay = null; renderUI(); return; }
      if (trans) { trans = null; }
      const cur = entries[curIdx];
      if (cur.state.beat > 0) {
        cur.state.beat -= 1;
        cur.state.beatT = 1;
        pinDismissedManually = false;
        syncDefaultPinForBeat(cur);
        foley.beat('click');
        syncHash();
      } else if (curIdx > 0) {
        const prev = entries[curIdx - 1];
        startTransition(curIdx - 1, prev.state.beats.length - 1);
      }
    }

    /* Presenter overlays and the current scene’s optional intervention. */
    function renderUI() {
      uiRoot.innerHTML = '';
      foley.setExplorationMix(exploreSmooth.zoom, Boolean(overlay));
      const cur = entries[curIdx];
      const control = cur && cur.def.intervention;
      if (!overlay && control && !trans && !blackout && !hideChromeForCapture) {
        const panel = document.createElement('div');
        panel.className = 'scene-intervention';
        const label = document.createElement('label');
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.checked = cur.state.intervention;
        label.append(input, document.createTextNode(control.label));
        const status = document.createElement('output');
        status.textContent = control.describe(input.checked, cur.state);
        input.addEventListener('change', () => {
          cur.state.intervention = input.checked;
          cur.ensureInit();
          renderer.setRenderTarget(null);
          cur.inst.render(renderer, cur.state, 0);
          status.textContent = control.describe(input.checked, cur.state);
        });
        panel.append(label, status);
        uiRoot.append(panel);
      }
      if (!overlay) return;
      if (overlay === 'notes') {
        const bDef = cur.state.beats[cur.state.beat] || {};
        const elapsedS = Math.floor((performance.now() - startWall) / 1000);
        const mm = String(Math.floor(elapsedS / 60)).padStart(2, '0');
        const ss = String(elapsedS % 60).padStart(2, '0');
        const el = document.createElement('div');
        el.className = 'notes';
        const chainHint = cur.def.solves ? `\nSolves: ${cur.def.solves}${cur.def.unblocks ? '  →  Unblocks: ' + cur.def.unblocks : ''}` : '';
        el.innerHTML = `<p>${(bDef.note || cur.def.title) + chainHint}</p>
          <div class="meta">${cur.def.title} &middot; Beat ${cur.state.beat + 1}/${cur.state.beats.length}<br>World ${curIdx + 1}/${entries.length} &middot; ${mm}:${ss}</div>`;
        uiRoot.appendChild(el);
      } else if (overlay === 'overview') {
        const grid = document.createElement('div');
        grid.className = 'over';
        entries.forEach((e, i) => {
          captureThumbIfNeeded(e);
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.setAttribute('aria-current', String(i === curIdx));
          btn.setAttribute('aria-label', `World ${i + 1}: ${e.def.title}`);
          btn.innerHTML = `<div class="th" style="background-image:url('${e.thumbUrl}')"></div>
            <span>${String(i + 1).padStart(2, '0')} &middot; ${e.def.title} (${e.getHotspots().length} pins)</span>`;
          btn.addEventListener('click', () => {
            overlay = null;
            renderUI();
            startTransition(i, 0);
          });
          grid.appendChild(btn);
        });
        entries[curIdx].ensureInit();
        uiRoot.appendChild(grid);
      } else if (overlay === 'ladder') {
        const list = document.createElement('div');
        list.className = 'ladder';
        entries.forEach((e, i) => {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.setAttribute('aria-current', String(i === curIdx));
          const solves = e.def.solves ? `Solves: ${e.def.solves}` : '';
          const unblocks = e.def.unblocks ? `Unblocks: ${e.def.unblocks}` : '';
          const chain = [solves, unblocks].filter(Boolean).join('  →  ') || `${e.state.beats.length} beats`;
          btn.innerHTML = `<div class="lnum">${String(i).padStart(2, '0')}/${String(entries.length - 1).padStart(2, '0')}</div>
            <div class="lbody"><div class="ltitle">${e.def.title}</div><div class="lchain">${chain}</div></div>`;
          btn.addEventListener('click', () => {
            overlay = null;
            renderUI();
            startTransition(i, 0);
          });
          list.appendChild(btn);
        });
        uiRoot.appendChild(list);
      } else if (overlay === 'help') {
        const box = document.createElement('div');
        box.className = 'help';
        box.innerHTML = `
          <b>Drag / 1-Finger</b><span>360&deg; orbit inside 3D world</span>
          <b>Wheel / Pinch</b><span>Macro-to-wide 3D dolly zoom (0.4&times;..2.3&times;)</span>
          <b>Right-Drag / 2-Finger</b><span>Pan across 3D world</span>
          <b>Tap 3D Pin / Part</b><span>Actuate mechanism &amp; pop up spatial callout</span>
          <b>Edge-Swipe / 2F Flick</b><span>Fly to previous / next 3D world</span>
          <b>Double-Tap / R</b><span>Reset camera to hero framing</span>
          <b>&larr; / &rarr; / Space</b><span>Step beats &amp; causal worlds</span>
          <b>L / O</b><span>14-Layer causal ladder / visual grid</span>
          <b>M</b><span>Toggle looping Lyria soundscape &amp; foley</span>
          <b>Esc / ?</b><span>Close / toggle help</span>
        `;
        uiRoot.appendChild(box);
      }
    }

    function resetIdle() {
      document.body.classList.remove('idle');
      clearTimeout(idleTimer);
      idleTimer = setTimeout(() => {
        if (!overlay && pinDismissedManually) document.body.classList.add('idle');
      }, 3600);
    }

    /* -----------------------------------------------------------------------
     * Conflict-Free 3D Gesture Multiplexer (PointerEvents + Wheel + Pinch + Raycaster)
     * ----------------------------------------------------------------------- */
    const raycaster = new THREE.Raycaster();
    const rayNdc = new THREE.Vector2();
    const activePointers = new Map(); // pointerId -> { x, y, startX, startY, edgeZone }
    let gestureMode = 'none';         // 'orbit' | 'pan' | 'pinch' | 'edge-swipe'
    let dragDistPx = 0;
    let pinchPrevDist = 0;
    let pinchPrevMid = null;
    let lastTapTime = 0;

    function raycastPlayAt(clientX, clientY, checkOnly = false) {
      const cur = entries[curIdx];
      if (!cur || !activeWorldCamera || !cur._pickables.length || trans || overlay) return null;
      rayNdc.x = (clientX / Math.max(1, W)) * 2 - 1;
      rayNdc.y = -(clientY / Math.max(1, H)) * 2 + 1;
      raycaster.setFromCamera(rayNdc, activeWorldCamera);
      const hits = raycaster.intersectObjects(cur._pickables, true);
      if (!hits.length) return null;
      const hitObj = hits[0].object;
      if (checkOnly) return hitObj;

      if (hitObj.userData.isNextWorldPortal && curIdx < entries.length - 1) {
        foley.unlock();
        foley.beat('portal', 0.4);
        resetExploration(false);
        startTransition(curIdx + 1, 0);
        return hitObj;
      }
      if (hitObj.userData.hotspotId) {
        const sp = cur.getHotspots().find((s) => s.id === hitObj.userData.hotspotId);
        if (sp) {
          selectHotspot(cur, sp, true);
          return hitObj;
        }
      }
      return null;
    }

    canvas.addEventListener('contextmenu', (e) => e.preventDefault());

    canvas.addEventListener('pointerdown', (e) => {
      if (overlay) return;
      foley.unlock();
      syncAmbientStemForEntry(entries[curIdx]);
      resetIdle();
      try { canvas.setPointerCapture(e.pointerId); } catch (_) {}

      const edgeMargin = Math.max(28, W * 0.085);
      const edgeZone = e.clientX < edgeMargin ? 'left' : (e.clientX > W - edgeMargin ? 'right' : null);
      activePointers.set(e.pointerId, {
        x: e.clientX,
        y: e.clientY,
        startX: e.clientX,
        startY: e.clientY,
        edgeZone,
        button: e.button,
      });

      if (activePointers.size === 1) {
        dragDistPx = 0;
        if (e.pointerType === 'touch' && edgeZone) {
          gestureMode = 'edge-swipe';
        } else if (e.button === 2 || e.button === 1 || e.shiftKey) {
          gestureMode = 'pan';
        } else {
          gestureMode = 'orbit';
        }
      } else if (activePointers.size === 2) {
        gestureMode = 'pinch';
        const pts = Array.from(activePointers.values());
        pinchPrevDist = Math.max(10, Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y));
        pinchPrevMid = { x: (pts[0].x + pts[1].x) * 0.5, y: (pts[0].y + pts[1].y) * 0.5 };
      }
    });

    canvas.addEventListener('pointermove', (e) => {
      pointerTarget.x = (e.clientX / Math.max(1, W) - 0.5) * 2;
      pointerTarget.y = (e.clientY / Math.max(1, H) - 0.5) * 2;
      resetIdle();

      if (!activePointers.has(e.pointerId)) {
        if (e.pointerType === 'mouse' && !overlay && !trans) {
          const hovered = raycastPlayAt(e.clientX, e.clientY, true);
          canvas.style.cursor = hovered ? 'pointer' : 'grab';
        }
        return;
      }

      const rec = activePointers.get(e.pointerId);
      const dx = e.clientX - rec.x;
      const dy = e.clientY - rec.y;
      rec.x = e.clientX;
      rec.y = e.clientY;
      dragDistPx += Math.hypot(dx, dy);

      // If user drags on Scene 01 Beat 0 (the flat white PowerPoint slide), peel it immediately into 3D space!
      const cur = entries[curIdx];
      if (dragDistPx > 10 && cur && curIdx === 0 && cur.state.beat === 0) {
        cur.state.beat = 1;
        cur.state.beatT = Math.max(0.22, cur.state.beatT);
        paused = false;
        qaHold = false;
      }

      if (gestureMode === 'orbit' && activePointers.size === 1) {
        canvas.style.cursor = 'grabbing';
        const yawSpeed = 195 / Math.max(320, W);
        const pitchSpeed = 135 / Math.max(260, H);
        exploreTarget.yaw = helpers.clamp(exploreTarget.yaw - dx * yawSpeed, -168, 168);
        exploreTarget.pitch = helpers.clamp(exploreTarget.pitch + dy * pitchSpeed, -24, 52);
        qaHold = false;
      } else if (gestureMode === 'pan' && activePointers.size === 1) {
        canvas.style.cursor = 'move';
        const panScale = (0.0068 * exploreSmooth.zoom);
        const yawRad = (exploreSmooth.yaw * Math.PI) / 180;
        const rightX = Math.cos(yawRad);
        const rightZ = -Math.sin(yawRad);
        exploreTarget.panX = helpers.clamp(exploreTarget.panX - dx * panScale * rightX, -4.5, 4.5);
        exploreTarget.panZ = helpers.clamp(exploreTarget.panZ - dx * panScale * rightZ, -4.5, 4.5);
        exploreTarget.panY = helpers.clamp(exploreTarget.panY + dy * panScale, -2.2, 2.8);
        qaHold = false;
      } else if (gestureMode === 'pinch' && activePointers.size >= 2) {
        const pts = Array.from(activePointers.values());
        const dist = Math.max(10, Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y));
        const mid = { x: (pts[0].x + pts[1].x) * 0.5, y: (pts[0].y + pts[1].y) * 0.5 };
        if (pinchPrevDist > 0) {
          const ratio = pinchPrevDist / dist;
          exploreTarget.zoom = helpers.clamp(exploreTarget.zoom * ratio, 0.40, 2.35);
        }
        if (pinchPrevMid) {
          const mdx = mid.x - pinchPrevMid.x;
          const mdy = mid.y - pinchPrevMid.y;
          const panScale = 0.006 * exploreSmooth.zoom;
          exploreTarget.panX = helpers.clamp(exploreTarget.panX - mdx * panScale, -4.5, 4.5);
          exploreTarget.panY = helpers.clamp(exploreTarget.panY + mdy * panScale, -2.2, 2.8);
        }
        pinchPrevDist = dist;
        pinchPrevMid = mid;
        qaHold = false;
      }
    });

    function handlePointerEnd(e) {
      const rec = activePointers.get(e.pointerId);
      activePointers.delete(e.pointerId);
      try { canvas.releasePointerCapture(e.pointerId); } catch (_) {}
      canvas.style.cursor = 'grab';

      if (rec && activePointers.size === 0) {
        const totalDx = e.clientX - rec.startX;
        const totalDy = e.clientY - rec.startY;

        if (gestureMode === 'edge-swipe' && Math.abs(totalDx) > 46 && Math.abs(totalDx) > Math.abs(totalDy) * 1.25) {
          if (rec.edgeZone === 'right' && totalDx < -46 && curIdx < entries.length - 1) {
            startTransition(curIdx + 1, 0);
          } else if (rec.edgeZone === 'left' && totalDx > 46 && curIdx > 0) {
            startTransition(curIdx - 1, 0);
          }
        } else if (dragDistPx < 8) {
          const now = performance.now();
          if (now - lastTapTime < 290) {
            // Double-click / double-tap smoothly resets 3D exploration framing!
            foley.beat('click');
            resetExploration(false);
            lastTapTime = 0;
          } else {
            lastTapTime = now;
            const hit = raycastPlayAt(e.clientX, e.clientY, false);
            if (!hit) {
              const cur = entries[curIdx];
              // On deadpan full-slide beats (Scene 01 Beat 0), tapping peels into Beat 1!
              if (cur && isAnyOverlayFullSlide(cur) && cur.state.beat < cur.state.beats.length - 1) {
                advance();
              } else if (!pinDismissedManually && activePinId) {
                // Tapping empty 3D space unfocuses the callout so user can admire pure 3D world
                exploreTarget.focusBlend = 0;
              }
            }
          }
        }
        gestureMode = 'none';
      } else if (activePointers.size === 1) {
        gestureMode = 'orbit';
      }
    }

    canvas.addEventListener('pointerup', handlePointerEnd);
    canvas.addEventListener('pointercancel', handlePointerEnd);

    // Wheel & Trackpad Multiplexer:
    //   - Vertical wheel / trackpad pinch (`ctrlKey` or `|deltaY| >= |deltaX|`) -> Smooth 3D Dolly Zoom (0.40x..2.35x)
    //   - Horizontal 2-finger trackpad flick (`!ctrlKey && |deltaX| > max(44, |deltaY| * 2.2)`) -> Previous / Next 3D World!
    let horizFlickLock = 0;
    canvas.addEventListener('wheel', (e) => {
      if (overlay) return;
      e.preventDefault();
      foley.unlock();
      syncAmbientStemForEntry(entries[curIdx]);
      resetIdle();

      const now = performance.now();
      if (!e.ctrlKey && Math.abs(e.deltaX) > 44 && Math.abs(e.deltaX) > Math.abs(e.deltaY) * 2.2) {
        if (now > horizFlickLock) {
          horizFlickLock = now + 640;
          if (e.deltaX > 0 && curIdx < entries.length - 1) startTransition(curIdx + 1, 0);
          else if (e.deltaX < 0 && curIdx > 0) startTransition(curIdx - 1, 0);
        }
        return;
      }

      // Peel Scene 01 Beat 0 slide into 3D space if user zooms on the opening frame
      const cur = entries[curIdx];
      if (cur && curIdx === 0 && cur.state.beat === 0) {
        cur.state.beat = 1;
        cur.state.beatT = Math.max(0.25, cur.state.beatT);
        paused = false;
      }

      const speed = e.ctrlKey ? 0.0085 : 0.0014;
      const factor = Math.exp(helpers.clamp(e.deltaY * speed, -0.32, 0.32));
      exploreTarget.zoom = helpers.clamp(exploreTarget.zoom * factor, 0.40, 2.35);
      qaHold = false;
    }, { passive: false });

    window.addEventListener('keydown', (e) => {
      resetIdle();
      if (e.target.closest?.('.scene-intervention') && [' ', 'Enter'].includes(e.key)) return;
      if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown' || e.key === 'Enter') {
        if (document.activeElement && document.activeElement !== document.body && document.activeElement !== canvas && (e.key === 'Enter' || e.key === ' ')) {
          return;
        }
        e.preventDefault();
        advance();
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp' || e.key === 'Backspace') {
        e.preventDefault();
        retreat();
      } else if (e.key === ']') {
        if (curIdx < entries.length - 1) startTransition(curIdx + 1, 0);
      } else if (e.key === '[') {
        if (curIdx > 0) startTransition(curIdx - 1, 0);
      } else if (e.key === 'r' || e.key === 'R') {
        resetExploration(false);
        foley.beat('click');
      } else if (e.key === '+' || e.key === '=') {
        exploreTarget.zoom = helpers.clamp(exploreTarget.zoom * 0.84, 0.40, 2.35);
        qaHold = false;
      } else if (e.key === '-' || e.key === '_') {
        exploreTarget.zoom = helpers.clamp(exploreTarget.zoom * 1.18, 0.40, 2.35);
        qaHold = false;
      } else if (e.key === 'Home') {
        startTransition(0, 0);
      } else if (e.key === 'End') {
        startTransition(entries.length - 1, 0);
      } else if (e.key === 'n' || e.key === 'N') {
        overlay = overlay === 'notes' ? null : 'notes';
        renderUI();
      } else if (e.key === 'l' || e.key === 'L') {
        overlay = overlay === 'ladder' ? null : 'ladder';
        renderUI();
      } else if (e.key === 'o' || e.key === 'O' || e.key === 'g' || e.key === 'G') {
        overlay = overlay === 'overview' ? null : 'overview';
        renderUI();
      } else if (e.key === '?' || e.key === 'h' || e.key === 'H') {
        overlay = overlay === 'help' ? null : 'help';
        renderUI();
      } else if (e.key === 'p' || e.key === 'P') {
        paused = !paused;
        qaHold = false;
      } else if (e.key === 'm' || e.key === 'M') {
        foley.unlock();
        foley.setMuted(!foley.isMuted());
        renderDock();
      } else if (e.key === 'b' || e.key === 'B') {
        blackout = !blackout;
        renderUI();
      } else if (e.key === 'Escape') {
        if (overlay) {
          overlay = null;
          renderUI();
        } else {
          pinDismissedManually = true;
          exploreTarget.focusBlend = 0;
          rebuildSpatialPinsDOM();
        }
        blackout = false;
      } else if (/^[1-9]$/.test(e.key)) {
        const idx = Number(e.key) - 1;
        const cur = entries[curIdx];
        const spots = cur ? cur.getHotspots() : [];
        if (idx < spots.length) {
          selectHotspot(cur, spots[idx], true);
        }
      }
    });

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
    syncAmbientStemForEntry(entries[curIdx]);
    syncDefaultPinForBeat(entries[curIdx]);
    renderDock();

    function stepExplorationSprings(dt) {
      const k = Math.min(1, dt * 10.5);
      exploreSmooth.yaw += (exploreTarget.yaw - exploreSmooth.yaw) * k;
      exploreSmooth.pitch += (exploreTarget.pitch - exploreSmooth.pitch) * k;
      exploreSmooth.zoom += (exploreTarget.zoom - exploreSmooth.zoom) * k;
      exploreSmooth.panX += (exploreTarget.panX - exploreSmooth.panX) * k;
      exploreSmooth.panY += (exploreTarget.panY - exploreSmooth.panY) * k;
      exploreSmooth.panZ += (exploreTarget.panZ - exploreSmooth.panZ) * k;
      if (exploreTarget.focusPos) {
        exploreSmooth.focusX += (exploreTarget.focusPos[0] - exploreSmooth.focusX) * k;
        exploreSmooth.focusY += (exploreTarget.focusPos[1] - exploreSmooth.focusY) * k;
        exploreSmooth.focusZ += (exploreTarget.focusPos[2] - exploreSmooth.focusZ) * k;
      }
      exploreSmooth.focusBlend += (exploreTarget.focusBlend - exploreSmooth.focusBlend) * k;
      foley.setExplorationMix(exploreSmooth.zoom, Boolean(overlay));
    }

    function renderFrame(dt) {
      stepExplorationSprings(dt);
      if (qaHold) {
        updateSpatialPinsProjection();
        return;
      }
      if (blackout) {
        renderer.setRenderTarget(null);
        renderer.setClearColor(0x000000, 1);
        renderer.clear();
        pinsRoot.style.opacity = '0';
        return;
      }

      const stepDt = (paused || reducedMotion) ? 0 : dt;
      frameCount += 1;
      pointerSmooth.x += (pointerTarget.x - pointerSmooth.x) * Math.min(1, dt * 6);
      pointerSmooth.y += (pointerTarget.y - pointerSmooth.y) * Math.min(1, dt * 6);

      if (trans) {
        pinsRoot.style.opacity = '0';
        const tAdvance = paused ? 0 : dt / Math.max(0.1, trans.dur);
        trans.progress = Math.min(1, trans.progress + tAdvance);
        const fromE = entries[trans.fromIdx];
        const toE = entries[trans.toIdx];
        fromE.state.sceneT += stepDt;
        toE.state.sceneT += stepDt;
        toE.state.pointer.x = pointerSmooth.x;
        toE.state.pointer.y = pointerSmooth.y;

        renderer.setRenderTarget(rtA);
        fromE.inst.render(renderer, fromE.state, stepDt);
        renderer.setRenderTarget(rtB);
        toE.inst.render(renderer, toE.state, stepDt);

        renderer.setRenderTarget(null);
        postMat.uniforms.uProgress.value = helpers.easeInOutCubic(trans.progress);
        postMat.uniforms.uKind.value = trans.kind;
        renderer.render(postScene, postCam);

        if (trans.progress >= 1) {
          trans = null;
          renderUI();
          entries.forEach((e, i) => { if (Math.abs(i - curIdx) > 1) e.park(); });
          rebuildSpatialPinsDOM();
          renderDock();
        }
        return;
      }

      const cur = entries[curIdx];
      cur.ensureInit();
      if (cur.state.play && cur.state.play.pulse > 0) {
        cur.state.play.pulse = Math.max(0, cur.state.play.pulse - dt * 1.4);
      }
      if (cur._portalMesh) {
        cur._portalMesh.position.y = (Array.isArray(cur.def.portalPos) ? cur.def.portalPos[1] : (cur._preset === 'sky' ? 0.15 : 0.08)) + Math.sin(cur.state.sceneT * 2.2) * 0.018;
      }

      const bDef = cur.state.beats[cur.state.beat] || { dur: 3.2 };
      const dur = Math.max(0.15, bDef.dur || 3.2);
      const beatDt = paused ? 0 : (reducedMotion ? dur : dt);
      cur.state.beatT = Math.min(1, cur.state.beatT + beatDt / dur);
      cur.state.sceneT += stepDt;
      cur.state.pointer.x = pointerSmooth.x;
      cur.state.pointer.y = pointerSmooth.y;

      renderer.setRenderTarget(null);
      cur.inst.render(renderer, cur.state, stepDt);
      updateSpatialPinsProjection();
    }

    function renderAt(tSec) {
      qaHold = true;
      paused = true;
      overlay = null;
      blackout = false;
      globalT = helpers.clamp(Number(tSec) || 0, 0, totalDurationSec);
      let seg = timelineSegments[timelineSegments.length - 1];
      for (let i = 0; i < timelineSegments.length; i++) {
        if (globalT <= timelineSegments[i].end || i === timelineSegments.length - 1) {
          seg = timelineSegments[i];
          break;
        }
      }
      frameCount += 1;
      if (seg.kind === 'trans') {
        const p = helpers.clamp((globalT - seg.start) / Math.max(0.001, seg.tDur), 0, 1);
        api.transitionAt(seg.fromIdx, seg.toIdx, helpers.easeInOutCubic(p));
      } else {
        const local = Math.max(0, globalT - seg.start);
        const beatT = helpers.clamp(local / Math.max(0.001, seg.bDur), 0, 1);
        const sceneT = seg.sceneBaseT + local;
        api.seek(seg.sceneIdx, seg.beatIdx, beatT, sceneT, false);
        qaHold = true;
      }
      return { t: globalT, p: globalT / totalDurationSec };
    }

    const api = {
      advance,
      retreat,
      renderAt,
      durationSec: totalDurationSec,
      resetExploration: () => { resetExploration(true); const cur = entries[curIdx]; cur.ensureInit(); cur.inst.render(renderer, cur.state, 0); updateSpatialPinsProjection(); },
      setExploration(patch = {}) {
        if (patch.yaw !== undefined) exploreTarget.yaw = exploreSmooth.yaw = Number(patch.yaw) || 0;
        if (patch.pitch !== undefined) exploreTarget.pitch = exploreSmooth.pitch = Number(patch.pitch) || 0;
        if (patch.zoom !== undefined) exploreTarget.zoom = exploreSmooth.zoom = helpers.clamp(Number(patch.zoom) || 1, 0.40, 2.35);
        if (patch.panX !== undefined) exploreTarget.panX = exploreSmooth.panX = Number(patch.panX) || 0;
        if (patch.panY !== undefined) exploreTarget.panY = exploreSmooth.panY = Number(patch.panY) || 0;
        const cur = entries[curIdx];
        cur.ensureInit();
        renderer.setRenderTarget(null);
        cur.inst.render(renderer, cur.state, 0);
        updateSpatialPinsProjection();
        return Object.assign({}, exploreSmooth);
      },
      triggerHotspot(idOrIdx) {
        const wasQaHold = qaHold;
        const wasPaused = paused;
        const cur = entries[curIdx];
        cur.ensureInit();
        const spots = cur.getHotspots();
        const sp = typeof idOrIdx === 'number' ? spots[idOrIdx] : spots.find((s) => s.id === idOrIdx);
        if (!sp) return null;
        selectHotspot(cur, sp, true);
        if (wasQaHold) {
          cur.state.beatT = 1.0;
          paused = wasPaused;
          qaHold = true;
        }
        exploreSmooth.focusX = sp.pos[0];
        exploreSmooth.focusY = sp.pos[1];
        exploreSmooth.focusZ = sp.pos[2];
        exploreSmooth.focusBlend = 1.0;
        renderer.setRenderTarget(null);
        cur.inst.render(renderer, cur.state, 0.016);
        updateSpatialPinsProjection();
        return { id: sp.id, title: sp.title, activePinId };
      },
      refreshTokens() {
        worldTokens = readWorldTokens();
        global.__DSTACK_WORLD_FOV_SCALE__ = worldTokens.fovScale;
        renderer.toneMappingExposure = worldTokens.exposure;
        if (activeWorldCamera && activeWorldCamera.updateProjectionMatrix) {
          activeWorldCamera.updateProjectionMatrix();
        }
        const cur = entries[curIdx];
        if (cur && cur.inst) {
          renderer.setRenderTarget(null);
          cur.inst.render(renderer, cur.state, 0);
          updateSpatialPinsProjection();
        }
        return Object.assign({}, worldTokens);
      },
      worldCapabilities() {
        const cur = entries[curIdx];
        cur.ensureInit();
        return {
          engine: 'dstack-playable-world-v7.0',
          tokens: Object.assign({}, worldTokens),
          pbrMaterialsLoaded: Object.keys(mediaBundle.pbr || {}),
          pbrBoundMaterialCount: pbrBoundCount,
          cycloramaDomesLoaded: Object.keys(mediaBundle.domes || {}),
          omniVideosLoaded: Object.keys(mediaBundle.videos || {}),
          omniActivePortals: omniActiveCount,
          lyriaAudio: foley.audioStatus(),
          currentWorldHotspots: cur.getHotspots().length,
          totalHotspotsAcrossWorlds: entries.reduce((acc, e) => acc + e.getHotspots().length, 0),
          exploration: Object.assign({}, exploreSmooth),
          activePinId,
        };
      },
      setPaused(on) { paused = Boolean(on); if (!paused) qaHold = false; },
      manifest() {
        return entries.map((e) => ({
          id: e.def.id,
          index: e.idx,
          title: e.def.title,
          solves: e.def.solves || '',
          unblocks: e.def.unblocks || '',
          enterWith: e.def.enterWith || 'fade',
          beats: e.state.beats.length,
          hotspots: e.getHotspots().length,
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
          solves: cur.def.solves || '',
          unblocks: cur.def.unblocks || '',
          hotspots: cur.getHotspots().length,
          activePinId,
          exploration: Object.assign({}, exploreSmooth),
          paused,
        };
      },
      seek(sceneIdx, beatIdx = 0, beatT = 1.0, sceneT = 2.4, showControls = true) {
        overlay = null;
        blackout = false;
        trans = null;
        curIdx = Math.max(0, Math.min(entries.length - 1, Number(sceneIdx) || 0));
        const cur = entries[curIdx];
        cur.ensureInit();
        cur.state.beat = Math.max(0, Math.min(cur.state.beats.length - 1, Number(beatIdx) || 0));
        cur.state.beatT = Math.max(0, Math.min(1, Number(beatT)));
        cur.state.sceneT = Number(sceneT);
        cur.state.pointer.x = 0;
        cur.state.pointer.y = 0;
        pinDismissedManually = false;
        syncDefaultPinForBeat(cur);
        renderer.setRenderTarget(null);
        cur.inst.render(renderer, cur.state, 0);
        parkFarScenes(curIdx);
        if (showControls) {
          renderDock();
          updateSpatialPinsProjection();
          renderUI();
        } else {
          uiRoot.replaceChildren();
          pinsRoot.style.opacity = '0';
          pinsRoot.style.pointerEvents = 'none';
          dockRoot.style.display = 'none';
        }
        qaHold = true;
        return api.info();
      },
      transitionAt(fromIdx, toIdx, progress = 0.5) {
        qaHold = true;
        overlay = null;
        blackout = false;
        pinsRoot.style.opacity = '0';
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
        fromE.inst.render(renderer, fromE.state, 0);
        renderer.setRenderTarget(rtB);
        toE.inst.render(renderer, toE.state, 0);
        renderer.setRenderTarget(null);
        postMat.uniforms.uProgress.value = Number(progress);
        postMat.uniforms.uKind.value = KIND_MAP[kindName] !== undefined ? KIND_MAP[kindName] : 0;
        renderer.render(postScene, postCam);
        trans = null;
        curIdx = ti;
        uiRoot.replaceChildren();
        entries.forEach((e, i) => {
          if (i !== fi && i !== ti && Math.abs(i - ti) > 2) e.park();
        });
        return { from: fi, to: ti, kind: kindName, progress };
      },
    };

    // Unified Cross-Skill Studio Bus Contract (`visual-essay-studio` & `visual-essay`)
    const seekNorm = (p) => renderAt(helpers.clamp(Number(p) || 0, 0, 1) * totalDurationSec);
    const setOrbit = (yawDeg = 0, pitchDeg = 0) => {
      qaOrbitState.yaw = Number(yawDeg) || 0;
      qaOrbitState.pitch = Number(pitchDeg) || 0;
      qaOrbitState.active = (Math.abs(qaOrbitState.yaw) > 0.001 || Math.abs(qaOrbitState.pitch) > 0.001);
      const cur = entries[curIdx];
      cur.ensureInit();
      // If Scene 01 Beat 0 is being orbited in QA, preview Beat 1 so 3D drafting table parallax is proved!
      if (qaOrbitState.active && curIdx === 0 && cur.state.beat === 0) {
        cur.state.beat = 1;
        cur.state.beatT = 1.0;
      }
      renderer.setRenderTarget(null);
      cur.inst.render(renderer, cur.state, 0);
      updateSpatialPinsProjection();
      return Object.assign({}, qaOrbitState);
    };
    const setManualMode = (on) => {
      const flag = Boolean(on);
      for (const k of Object.keys(omniVideoCache)) {
        const rec = omniVideoCache[k];
        if (rec && rec.video) {
          if (flag) { try { rec.video.pause(); } catch (_) {} }
          else { rec.video.play().catch(() => {}); }
        }
      }
      if (flag) {
        if (trans) {
          trans = null;
        }
        exploreSmooth.yaw = exploreTarget.yaw;
        exploreSmooth.pitch = exploreTarget.pitch;
        exploreSmooth.zoom = exploreTarget.zoom;
        exploreSmooth.panX = exploreTarget.panX;
        exploreSmooth.panY = exploreTarget.panY;
        exploreSmooth.panZ = exploreTarget.panZ;
        if (exploreTarget.focusPos) {
          exploreSmooth.focusX = exploreTarget.focusPos[0];
          exploreSmooth.focusY = exploreTarget.focusPos[1];
          exploreSmooth.focusZ = exploreTarget.focusPos[2];
        }
        exploreSmooth.focusBlend = exploreTarget.focusBlend;
        const cur = entries[curIdx];
        if (cur) {
          cur.ensureInit();
          renderer.setRenderTarget(null);
          cur.inst.render(renderer, cur.state, 0);
          updateSpatialPinsProjection();
        }
      }
      paused = flag;
      qaHold = flag;
    };
    const stepClock = (dtSec = 1 / 24) => renderAt(globalT + (Number(dtSec) || 1 / 24));

    global.renderAt = renderAt;
    global.__essay = {
      durationSec: totalDurationSec,
      get progress() { return globalT / totalDurationSec; },
      seek: seekNorm,
      renderAt,
      setOrbit,
      setManualMode,
      step: stepClock,
      stats: () => ({
        t: globalT,
        p: globalT / totalDurationSec,
        durationSec: totalDurationSec,
        frozen: paused || qaHold,
        reducedMotion,
        orbit: Object.assign({}, qaOrbitState),
        exploration: Object.assign({}, exploreSmooth),
        frameCount,
      }),
    };
    global.__ESSAY__ = {
      setManualMode,
      step: stepClock,
      renderAt,
      snapScene: (v = 0.5) => (Number(v) >= 0 && Number(v) <= 1 ? seekNorm(v) : renderAt(v)),
      setCamOverride: (yaw, pitch) => (typeof yaw === 'object' && yaw ? setOrbit(yaw.yaw ?? yaw[0], yaw.pitch ?? yaw[1]) : setOrbit(yaw, pitch)),
      refreshShadows: () => renderAt(globalT),
    };

    if (params.has('t')) {
      renderAt(parseFloat(params.get('t')));
    } else if (params.has('p')) {
      seekNorm(parseFloat(params.get('p')));
    } else if (paused) {
      const targetBeat = (curIdx === 0 && qaOrbitState.active && entries[0].state.beat === 0)
        ? 1
        : entries[curIdx].state.beat;
      api.seek(curIdx, targetBeat, 1.0, 2.4);
    } else {
      renderUI();
    }

    let last = performance.now();
    function loop(now) {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      renderFrame(dt);
      requestAnimationFrame(loop);
    }
    requestAnimationFrame(loop);

    global.deck = api;
    const markReady = () => {
      if (paused || qaHold) {
        const cur = entries[curIdx];
        if (cur && cur.inst) {
          renderer.setRenderTarget(null);
          cur.inst.render(renderer, cur.state, 0);
        }
      }
      document.documentElement.dataset.essayReady = '1';
      global.__ready = true;
      global.__DSTACK_READY__ = true;
    };
    if (pendingImageLoads.length > 0) {
      Promise.all(pendingImageLoads).then(markReady, markReady);
    } else {
      markReady();
    }
    return api;
  }

  global.bootCinemaDeck = bootCinemaDeck;
})(window);

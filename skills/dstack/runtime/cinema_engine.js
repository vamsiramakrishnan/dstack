/* dstack v6.1 Zero-Chrome Physical Daylight & Cross-Skill 3D Cinema Engine
 * One full-window WebGL picture. The only chrome is what the presenter asks for.
 * Features:
 *   - Procedural Daylight / Gallery / Studio HDR IBL via THREE.PMREMGenerator (scene.environment)
 *   - Default 2048x2048 PCFSoftShadowMap + physical sun & contact-floor helpers
 *   - Pixel-locked aspect-adaptive FBO Typography Overlay (createOverlay) inside rtA/rtB
 *     (tears & folds physically during transitions, zero perspective blur, zero mobile portrait clipping)
 *   - Printed-on-surface in-world ink helper (createTextPlane — single-color grotesk defaults)
 *   - Dual-FBO WebGLRenderTarget transitions: tear, fold, slam, portal-in, portal-out, wash, line, fade
 *   - Multi-beat state machine: beats: [{dur, hold, page, note, sfx}], state.at(b), state.sceneT
 *   - Unified Cross-Skill Studio Clock: window.deck + window.renderAt(t) + window.__essay
 *     (?p=0..1, ?t=sec, ?freeze=1, ?orbit=yaw,pitch) compatible with visual-essay-studio & visual-essay
 *   - Hidden presenter HUD: [N] Notes, [O]/[G] Overview, [P] Pause, [M] Mute, [B] Blackout, [?] Help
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
        // PORTAL-IN: clean optical zoom aperture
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
   * Procedural Studio / Daylight HDR Environment Map (THREE.PMREMGenerator)
   * Gives matte paper, wood, ceramic, concrete, glass, and brushed aluminum
   * authentic soft daylight bounce and reflections (zero plastic CGI look).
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
        sunCol: [1.85, 1.76, 1.62],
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
          // Architectural north-window softbox bounce opposite the key sun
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
   * Renders deadpan single-color grotesk sentences, bottom-right tabular page
   * numbers, and optional #2B5CFF PowerPoint selection handles directly into
   * the active FBO (rtA / rtB / screen) — razor-sharp on desktop & portrait
   * mobile, yet physically torn and folded by Dual-FBO transitions!
   * ------------------------------------------------------------------------- */
  function createOverlay(THREE, getViewport, initialOpts = {}) {
    const cvs = document.createElement('canvas');
    const ctx = cvs.getContext('2d');
    const tex = new THREE.CanvasTexture(cvs);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.minFilter = THREE.LinearFilter;
    tex.magFilter = THREE.LinearFilter;

    const ovScene = new THREE.Scene();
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
      align: 'left',       // 'left' | 'center'
      valign: 'top',       // 'top' | 'middle' | 'bottom'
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
      // Prevent 1-word trailing orphans on wrapped paragraphs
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

    function syncAndDraw(force = false) {
      const vp = getViewport();
      const vw = Math.max(320, vp.w || 1280);
      const vh = Math.max(240, vp.h || 720);
      const scale = Math.min(2, Math.max(1.25, vp.dpr || 1.5));
      const targetW = Math.min(2560, Math.round(vw * scale));
      const targetH = Math.min(2560, Math.round(vh * scale));

      const key = [
        targetW, targetH, state.kicker, state.text, state.sub, state.bridge, state.page,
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
      }

      ctx.clearRect(0, 0, targetW, targetH);

      if (state.bg) {
        ctx.fillStyle = state.bg;
        ctx.fillRect(0, 0, targetW, targetH);
      }

      const s = targetW / vw; // CSS-px -> Canvas-px factor
      const padX = Math.round(Math.max(24, Math.min(84, vw * 0.056)) * s);
      const padY = Math.round(Math.max(22, Math.min(62, vh * 0.058)) * s);
      const fullSafeW = Math.max(160 * s, targetW - padX * 2);
      const isWideLandscape = vw > vh * 1.18;
      const defaultColRatio = state.align === 'center' ? 0.88 : (isWideLandscape ? 0.75 : 1.0);
      const colRatio = typeof state.maxWidthRatio === 'number' ? state.maxWidthRatio : defaultColRatio;
      const maxTextW = Math.max(160 * s, Math.round(fullSafeW * colRatio));
      const subRatio = typeof state.maxWidthRatio === 'number'
        ? state.maxWidthRatio
        : (state.align === 'center' ? 0.88 : (isWideLandscape ? 0.84 : 1.0));
      const maxSubW = Math.max(160 * s, Math.round(fullSafeW * subRatio));
      const isLightText = isLightHexOrRgb(state.color);

      // Responsive clean grotesk display size (never clips narrow mobile screens)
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

          // Classic top PowerPoint rotation stem + circle handle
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

          // 8 crisp white resize handles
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
          const autoSub = isLightText
            ? 'rgba(244, 247, 252, 0.84)'
            : 'rgba(20, 22, 28, 0.74)';
          ctx.fillStyle = state.subColor || autoSub;
          for (const sLn of subWrapped) {
            ctx.fillText(sLn, anchorX, y);
            y += subLineH;
          }
        }
        ctx.restore();
      }

      // Bottom-left Causal Bridge Line (UNBLOCKS -> NEXT PROBLEM)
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

      // Subtle bottom-right tabular page / layer counter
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
   * Defaults to clean single-color grotesk for ink printed directly on physical
   * paper, concrete, wood, or ceramic surfaces (never floating dark HUD pills!).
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
   * Main Zero-Chrome Cinema Deck Runtime
   * ------------------------------------------------------------------------- */
  function bootCinemaDeck(THREE, sceneDefs, options) {
    const canvas = document.getElementById('stage');
    const uiRoot = document.getElementById('ui');
    const foley = global.createCinemaFoley ? global.createCinemaFoley() : {
      unlock() {}, beat() {}, transition() {}, setMuted() {}, isMuted() { return false; }
    };

    const params = typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();
    const reducedMotion = Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    const oParts = (params.get('orbit') || '').split(',').map(Number);
    const orbitState = {
      yaw: Number.isFinite(oParts[0]) ? oParts[0] : 0,
      pitch: Number.isFinite(oParts[1]) ? oParts[1] : 0,
      active: params.has('orbit') && oParts.length >= 2 && oParts.every(Number.isFinite),
    };

    const renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
      preserveDrawingBuffer: true,
    });
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.02;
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

    // Cached Procedural Studio/Daylight HDR Environment Maps
    const envCache = {};
    const envTexSet = new Set();
    let creatingEntry = null;
    function getEnvMap(preset = 'daylight') {
      if (!envCache[preset]) {
        envCache[preset] = buildProceduralEnvMap(THREE, renderer, preset);
        envTexSet.add(envCache[preset]);
      }
      return envCache[preset];
    }

    function setupPhysicalWorld(scene, opts = {}) {
      if (creatingEntry && scene) creatingEntry._scenes.add(scene);
      const {
        preset = 'daylight',
        bg = 0xf2efe9,
        fogColor = null,
        fogDensity = 0.0,
        envIntensity = 0.92,
      } = opts;
      if (bg !== null && bg !== undefined) {
        scene.background = new THREE.Color(bg);
      }
      scene.environment = getEnvMap(preset);
      if ('environmentIntensity' in scene) {
        scene.environmentIntensity = envIntensity;
      }
      if (fogDensity > 0) {
        scene.fog = new THREE.FogExp2(fogColor !== null ? fogColor : bg, fogDensity);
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
      const sun = new THREE.DirectionalLight(color, intensity);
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

    const activeOverlays = [];
    const helpers = {
      THREE,
      foley,
      GROTESK_STACK,
      MONO_STACK,
      getEnvMap,
      setupPhysicalWorld,
      createSunLight,
      createOverlay: (o) => {
        const ov = createOverlay(THREE, () => ({ w: W, h: H, dpr: DPR }), o);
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

    function disposeSceneGraph(sc) {
      if (!sc || !sc.traverse) return;
      sc.traverse((obj) => {
        if (obj.geometry && obj.geometry.dispose) obj.geometry.dispose();
        const mats = Array.isArray(obj.material) ? obj.material : (obj.material ? [obj.material] : []);
        for (const m of mats) {
          for (const k of Object.keys(m)) {
            const v = m[k];
            if (v && v.isTexture && !envTexSet.has(v) && v.dispose) v.dispose();
          }
          if (m.dispose) m.dispose();
        }
        if (obj.shadow && obj.shadow.map && obj.shadow.map.dispose) {
          obj.shadow.map.dispose();
          obj.shadow.map = null;
        }
      });
    }

    // Wrap each scene definition with lifecycle, beat state, and automatic GPU parking
    const entries = sceneDefs.map((def, idx) => {
      const beats = def.beats && def.beats.length ? def.beats : [{ dur: 3.5, note: '' }];
      const state = {
        index: idx,
        intervention: Boolean(def.intervention?.initial),
        beat: 0,
        beatT: 0,
        sceneT: 0,
        pointer: { x: 0, y: 0 },
        orbit: orbitState,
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
      return {
        def,
        idx,
        state,
        inst: null,
        thumbUrl: def.thumb || '',
        _scenes: new Set(),
        _lights: new Set(),
        _overlays: new Set(),
        ensureInit() {
          if (!this.inst) {
            const prevCreating = creatingEntry;
            creatingEntry = this;
            try {
              this.inst = def.create(helpers);
            } finally {
              creatingEntry = prevCreating;
            }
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
          this.inst = null;
        },
      };
    });

    function parkFarScenes(anchorIdx) {
      entries.forEach((e, i) => {
        if (Math.abs(i - anchorIdx) > 2) e.park();
      });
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

    let curIdx = 0;
    let trans = null;
    let blackout = false;
    let overlay = null;
    let paused = params.get('freeze') === '1' || params.get('freeze') === 'true';
    let qaHold = false;
    let globalT = 0;
    let frameCount = 0;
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

      const kindName = reducedMotion ? 'fade' : (toEntry.def.enterWith || 'fade');
      const dur = reducedMotion ? 0.28 : (toEntry.def.transitionDur || 0.92);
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
      qaHold = false;
      foley.unlock();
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
        const bDef = cur.state.beats[cur.state.beat];
        foley.beat((bDef && bDef.sfx) || 'click');
        syncHash();
      } else if (curIdx < entries.length - 1) {
        startTransition(curIdx + 1, 0);
      }
    }

    function retreat() {
      qaHold = false;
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

    /* Presenter overlays and the current scene’s optional intervention. */
    function renderUI() {
      uiRoot.innerHTML = '';
      const cur = entries[curIdx];
      const control = cur.def.intervention;
      if (!overlay && control && !trans && !blackout) {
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
          btn.setAttribute('aria-label', `Scene ${i + 1}: ${e.def.title}`);
          btn.innerHTML = `<div class="th" style="background-image:url('${e.thumbUrl}')"></div>
            <span>${String(i + 1).padStart(2, '0')} &middot; ${e.def.title} (${e.state.beats.length} beats)</span>`;
          btn.addEventListener('click', () => {
            overlay = null;
            renderUI();
            startTransition(i, 0);
          });
          grid.appendChild(btn);
        });
        // Restore current scene after thumbnail sweep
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
          btn.innerHTML = `<div class="lnum">${String(i + 1).padStart(2, '0')}/${String(entries.length).padStart(2, '0')}</div>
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
          <b>&rarr; / Space / Click</b><span>Next beat or scene</span>
          <b>&larr;</b><span>Previous beat or scene</span>
          <b>[ / ]</b><span>Previous / next chapter</span>
          <b>L</b><span>Toggle causal evolution ladder</span>
          <b>O / G</b><span>Toggle visual overview grid</span>
          <b>N</b><span>Toggle presenter notes</span>
          <b>P</b><span>Pause / resume motion</span>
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
      if (e.target.closest?.('.scene-intervention') && [' ', 'Enter'].includes(e.key)) return;
      if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown' || e.key === 'Enter') {
        e.preventDefault();
        advance();
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp' || e.key === 'Backspace') {
        e.preventDefault();
        retreat();
      } else if (e.key === ']') {
        if (curIdx < entries.length - 1) startTransition(curIdx + 1, 0);
      } else if (e.key === '[') {
        if (curIdx > 0) startTransition(curIdx - 1, 0);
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
        foley.setMuted(!foley.isMuted());
      } else if (e.key === 'b' || e.key === 'B') {
        blackout = !blackout;
        renderUI();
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

    function renderFrame(dt) {
      if (qaHold) return;
      if (blackout) {
        renderer.setRenderTarget(null);
        renderer.setClearColor(0x000000, 1);
        renderer.clear();
        return;
      }

      const stepDt = (paused || reducedMotion) ? 0 : dt;
      frameCount += 1;
      pointerSmooth.x += (pointerTarget.x - pointerSmooth.x) * Math.min(1, dt * 6);
      pointerSmooth.y += (pointerTarget.y - pointerSmooth.y) * Math.min(1, dt * 6);

      if (trans) {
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
        }
        return;
      }

      const cur = entries[curIdx];
      cur.ensureInit();
      const bDef = cur.state.beats[cur.state.beat] || { dur: 3.2 };
      const dur = Math.max(0.15, bDef.dur || 3.2);
      // Beat choreography still completes cleanly when user clicks Next, while idle drift respects paused/reducedMotion
      const beatDt = paused ? 0 : (reducedMotion ? dur : dt);
      cur.state.beatT = Math.min(1, cur.state.beatT + beatDt / dur);
      cur.state.sceneT += stepDt;
      cur.state.pointer.x = pointerSmooth.x;
      cur.state.pointer.y = pointerSmooth.y;

      renderer.setRenderTarget(null);
      cur.inst.render(renderer, cur.state, stepDt);
    }

    // Deterministic global timeline seek for visual-essay-studio / visual-essay / MP4 export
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

    // Public deterministic QA & presenter control API
    const api = {
      advance,
      retreat,
      renderAt,
      durationSec: totalDurationSec,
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
        renderer.setRenderTarget(null);
        cur.inst.render(renderer, cur.state, 0.016);
        parkFarScenes(curIdx);
        if (showControls) renderUI();
        else uiRoot.replaceChildren();
        qaHold = true;
        return api.info();
      },
      transitionAt(fromIdx, toIdx, progress = 0.5) {
        qaHold = true;
        overlay = null;
        blackout = false;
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
        uiRoot.replaceChildren();
        entries.forEach((e, i) => {
          if (i !== fi && i !== ti && Math.abs(i - ti) > 2) e.park();
        });
        return { from: fi, to: ti, kind: kindName, progress };
      },
    };

    // Unified Cross-Skill Studio Bus Contract (visual-essay-studio & visual-essay)
    const seekNorm = (p) => renderAt(helpers.clamp(Number(p) || 0, 0, 1) * totalDurationSec);
    const setOrbit = (yawDeg = 0, pitchDeg = 0) => {
      orbitState.yaw = Number(yawDeg) || 0;
      orbitState.pitch = Number(pitchDeg) || 0;
      orbitState.active = true;
      const cur = entries[curIdx];
      cur.ensureInit();
      renderer.setRenderTarget(null);
      cur.inst.render(renderer, cur.state, 0);
      return Object.assign({}, orbitState);
    };
    const setManualMode = (on) => {
      paused = Boolean(on);
      qaHold = Boolean(on);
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
        orbit: Object.assign({}, orbitState),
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

    // Honor ?t=, ?p=, or ?freeze=1 query parameters deterministically on boot
    if (params.has('t')) {
      renderAt(parseFloat(params.get('t')));
    } else if (params.has('p')) {
      seekNorm(parseFloat(params.get('p')));
    } else if (paused) {
      api.seek(curIdx, entries[curIdx].state.beat, 1.0, 2.4);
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

    document.documentElement.dataset.essayReady = '1';
    global.__ready = true;
    global.deck = api;
    global.__DSTACK_READY__ = true;
    return api;
  }

  global.bootCinemaDeck = bootCinemaDeck;
})(window);

/* dstack v7.0 Lyria Ambient Loop & Spatial Micro-Foley Engine (Zero-CDN)
 * Combines:
 *   1. Dual-deck seamless equal-power crossfading `AudioBufferSourceNode` (`loop = true`)
 *      for 1P `Lyria 3.5` / `Lyria 3 Clip` ambient soundscapes packed in `window.__DSTACK_MEDIA__.audio`.
 *   2. Zoom- & Drawer-coupled `BiquadFilterNode` (`lowpass`) so zooming close into brass/glass
 *      mechanisms opens crystalline high harmonics while wide views & drawers breathe warmly.
 *   3. Tactile physical micro-foley (`click`, `snap`, `whoosh`, `chime`, `hotspot`, `portal`,
 *      `fault`, `verify`, `swell`) layered cleanly above the -20 LUFS ambient bed.
 */
(function (global) {
  'use strict';

  function decodeDataUriToArrayBuffer(uri) {
    if (!uri || typeof uri !== 'string') return null;
    const comma = uri.indexOf(',');
    const b64 = comma >= 0 ? uri.slice(comma + 1) : uri;
    try {
      const bin = global.atob(b64);
      const len = bin.length;
      const bytes = new Uint8Array(len);
      for (let i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
      return bytes.buffer;
    } catch (_) {
      return null;
    }
  }

  function createCinemaFoley() {
    let ctx = null;
    let master = null;
    let foleyBus = null;
    let ambientBus = null;
    let ambientFilter = null;
    let muted = false;
    let unlocked = false;
    let pinkBuf = null;
    let brownBuf = null;

    const mediaAudio = (global.__DSTACK_MEDIA__ && global.__DSTACK_MEDIA__.audio) || {};
    const stemNames = Object.keys(mediaAudio);
    const decodedStems = {};
    const decodingPromises = {};
    let desiredStem = stemNames.includes('atelier_loop') ? 'atelier_loop' : (stemNames[0] || null);
    let activeDeck = null; // { name, src, gain }

    const isHeadlessWebDriver = Boolean(
      global.navigator &&
      global.navigator.webdriver &&
      !(global.location && global.location.search && global.location.search.includes('test_audio=1'))
    );

    function ensure() {
      if (muted || isHeadlessWebDriver) return null;
      const AC = global.AudioContext || global.webkitAudioContext;
      if (!AC) return null;
      if (!ctx) {
        try {
          ctx = new AC();
          master = ctx.createGain();
          master.gain.value = 0.78;
          master.connect(ctx.destination);

          foleyBus = ctx.createGain();
          foleyBus.gain.value = 0.42;
          foleyBus.connect(master);

          ambientFilter = ctx.createBiquadFilter();
          ambientFilter.type = 'lowpass';
          ambientFilter.frequency.value = 7200;
          ambientFilter.Q.value = 0.55;

          ambientBus = ctx.createGain();
          ambientBus.gain.value = 0.46;
          ambientFilter.connect(ambientBus);
          ambientBus.connect(master);

          pinkBuf = makeNoise(ctx, 'pink', 2.0);
          brownBuf = makeNoise(ctx, 'brown', 2.0);
        } catch (_) {
          return null;
        }
      }
      if (ctx.state === 'suspended') {
        ctx.resume().then(() => {
          unlocked = true;
          if (desiredStem) startOrCrossfadeStem(desiredStem);
        }).catch(() => {});
      } else if (ctx.state === 'running') {
        unlocked = true;
      }
      return ctx;
    }

    function ensureDecoded(name) {
      if (!name || !mediaAudio[name]) return Promise.resolve(null);
      if (decodedStems[name]) return Promise.resolve(decodedStems[name]);
      if (decodingPromises[name]) return decodingPromises[name];
      const ac = ensure();
      if (!ac) return Promise.resolve(null);
      const ab = decodeDataUriToArrayBuffer(mediaAudio[name]);
      if (!ab) return Promise.resolve(null);

      decodingPromises[name] = new Promise((resolve) => {
        try {
          const p = ac.decodeAudioData(
            ab.slice(0),
            (buf) => {
              decodedStems[name] = buf;
              resolve(buf);
            },
            () => resolve(null)
          );
          if (p && typeof p.then === 'function') {
            p.then((buf) => {
              if (buf) decodedStems[name] = buf;
              resolve(buf);
            }).catch(() => resolve(null));
          }
        } catch (_) {
          resolve(null);
        }
      });
      return decodingPromises[name];
    }

    function startOrCrossfadeStem(name) {
      desiredStem = name || desiredStem;
      if (!desiredStem || muted || !mediaAudio[desiredStem]) return;
      const ac = ensure();
      if (!ac) return;
      if (activeDeck && activeDeck.name === desiredStem) return;

      ensureDecoded(desiredStem).then((buf) => {
        if (!buf || !ctx || muted || desiredStem !== name) return;
        if (activeDeck && activeDeck.name === name) return;

        const now = ctx.currentTime;
        const fadeDur = activeDeck ? 1.5 : 0.85;

        if (activeDeck) {
          const old = activeDeck;
          try {
            old.gain.gain.cancelScheduledValues(now);
            old.gain.gain.setValueAtTime(Math.max(0.0001, old.gain.gain.value), now);
            old.gain.gain.linearRampToValueAtTime(0.0001, now + fadeDur);
            old.src.stop(now + fadeDur + 0.08);
          } catch (_) {}
        }

        try {
          const src = ctx.createBufferSource();
          src.buffer = buf;
          src.loop = true;
          const g = ctx.createGain();
          g.gain.setValueAtTime(0.0001, now);
          g.gain.linearRampToValueAtTime(1.0, now + fadeDur);
          src.connect(g);
          g.connect(ambientFilter);
          src.start(now);
          activeDeck = { name, src, gain: g };
        } catch (_) {}
      });
    }

    function makeNoise(ac, kind, seconds) {
      const len = Math.floor(ac.sampleRate * seconds);
      const buf = ac.createBuffer(1, len, ac.sampleRate);
      const d = buf.getChannelData(0);
      if (kind === 'pink') {
        let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0;
        for (let i = 0; i < len; i++) {
          const w = Math.random() * 2 - 1;
          b0 = 0.99886 * b0 + w * 0.0555179;
          b1 = 0.99332 * b1 + w * 0.0750759;
          b2 = 0.96900 * b2 + w * 0.1538520;
          b3 = 0.86650 * b3 + w * 0.3104856;
          b4 = 0.55000 * b4 + w * 0.5329522;
          b5 = -0.7616 * b5 - w * 0.0168980;
          d[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362) * 0.09;
          b6 = w * 0.115926;
        }
      } else {
        let last = 0;
        for (let i = 0; i < len; i++) {
          const w = Math.random() * 2 - 1;
          last = (last + 0.02 * w) / 1.02;
          d[i] = last * 3.0;
        }
      }
      return buf;
    }

    function noiseSweep(kind, filterType, dur, freqStart, freqEnd, gainPeak, qVal = 1.0, pan = 0) {
      const ac = ensure();
      if (!ac || !foleyBus) return;
      const now = ac.currentTime;
      const src = ac.createBufferSource();
      src.buffer = kind === 'brown' ? brownBuf : pinkBuf;
      const flt = ac.createBiquadFilter();
      flt.type = filterType;
      flt.Q.value = qVal;
      flt.frequency.setValueAtTime(Math.max(40, freqStart), now);
      flt.frequency.exponentialRampToValueAtTime(Math.max(40, freqEnd), now + dur);

      const g = ac.createGain();
      g.gain.setValueAtTime(0.0001, now);
      g.gain.linearRampToValueAtTime(gainPeak, now + dur * 0.28);
      g.gain.exponentialRampToValueAtTime(0.0001, now + dur);

      if (ac.createStereoPanner) {
        const p = ac.createStereoPanner();
        p.pan.value = Math.max(-1, Math.min(1, pan));
        g.connect(p);
        p.connect(foleyBus);
      } else {
        g.connect(foleyBus);
      }
      src.connect(flt);
      flt.connect(g);
      src.start(now);
      src.stop(now + dur + 0.04);
    }

    function tone(freqStart, freqEnd, dur, type, gainPeak, delay = 0, pan = 0) {
      const ac = ensure();
      if (!ac || !foleyBus) return;
      const now = ac.currentTime + delay;
      const osc = ac.createOscillator();
      osc.type = type;
      osc.frequency.setValueAtTime(freqStart, now);
      if (freqEnd !== freqStart) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), now + dur);
      }
      const lp = ac.createBiquadFilter();
      lp.type = 'lowpass';
      lp.frequency.setValueAtTime(2600, now);

      const g = ac.createGain();
      g.gain.setValueAtTime(0.0001, now);
      g.gain.linearRampToValueAtTime(gainPeak, now + Math.min(0.04, dur * 0.2));
      g.gain.exponentialRampToValueAtTime(0.0001, now + dur);

      osc.connect(lp);
      lp.connect(g);
      if (ac.createStereoPanner && pan !== 0) {
        const p = ac.createStereoPanner();
        p.pan.value = Math.max(-1, Math.min(1, pan));
        g.connect(p);
        p.connect(foleyBus);
      } else {
        g.connect(foleyBus);
      }
      osc.start(now);
      osc.stop(now + dur + 0.04);
    }

    return {
      unlock() {
        const ac = ensure();
        if (ac && desiredStem && !activeDeck) {
          startOrCrossfadeStem(desiredStem);
        }
      },
      setMuted(v) {
        muted = !!v;
        if (master && ctx) {
          master.gain.setTargetAtTime(muted ? 0 : 0.78, ctx.currentTime, 0.03);
        }
        if (!muted && desiredStem && !activeDeck) {
          startOrCrossfadeStem(desiredStem);
        }
      },
      isMuted() { return muted; },
      setAmbientStem(name) {
        if (!name) return;
        desiredStem = name;
        if (ctx && !muted) startOrCrossfadeStem(name);
      },
      setExplorationMix(zoomRatio = 1.0, drawerOpen = false) {
        if (!ambientFilter || !ctx) return;
        // Closer zoom (< 1.0) opens high frequencies up to 13.5kHz; wide zoom or open drawer softens to 2.6kHz
        const z = Math.max(0.4, Math.min(2.4, Number(zoomRatio) || 1.0));
        const targetHz = drawerOpen ? 2400 : Math.round(13500 - ((z - 0.4) / 2.0) * 8600);
        ambientFilter.frequency.setTargetAtTime(Math.max(1800, targetHz), ctx.currentTime, 0.08);
      },
      audioStatus() {
        return {
          hasLyriaStems: stemNames.length > 0,
          stemNames: stemNames.slice(),
          desiredStem,
          activeStem: activeDeck ? activeDeck.name : null,
          unlocked: Boolean(unlocked || (ctx && ctx.state === 'running')),
          muted,
        };
      },
      beat(kind = 'click', pan = 0) {
        if (muted) return;
        if (kind === 'click') {
          tone(520, 210, 0.06, 'triangle', 0.14, 0, pan);
        } else if (kind === 'hotspot') {
          tone(587.33, 880, 0.09, 'sine', 0.14, 0, pan);
          noiseSweep('pink', 'bandpass', 0.07, 2600, 1100, 0.12, 1.8, pan);
        } else if (kind === 'portal') {
          tone(392.0, 587.33, 0.22, 'sine', 0.15, 0, pan);
          tone(587.33, 783.99, 0.26, 'triangle', 0.11, 0.05, pan);
        } else if (kind === 'snap') {
          noiseSweep('pink', 'bandpass', 0.12, 2200, 700, 0.24, 1.4, pan);
          tone(320, 640, 0.14, 'sine', 0.18, 0, pan);
        } else if (kind === 'whoosh') {
          noiseSweep('pink', 'bandpass', 0.34, 340, 1450, 0.18, 0.9, pan);
        } else if (kind === 'chime') {
          tone(523.25, 523.25, 0.36, 'sine', 0.12, 0.0, pan);
          tone(783.99, 783.99, 0.44, 'sine', 0.10, 0.06, pan);
        } else if (kind === 'fault') {
          tone(138, 72, 0.26, 'sawtooth', 0.18, 0, pan);
          noiseSweep('brown', 'bandpass', 0.22, 420, 140, 0.22, 1.2, pan);
        } else if (kind === 'verify') {
          tone(440, 440, 0.35, 'sine', 0.12, 0.0, pan);
          tone(659.25, 659.25, 0.42, 'sine', 0.12, 0.05, pan);
          tone(880, 880, 0.48, 'sine', 0.10, 0.10, pan);
        } else if (kind === 'swell') {
          noiseSweep('pink', 'lowpass', 0.9, 240, 1600, 0.16, 0.8, pan);
          tone(110, 110, 1.1, 'sine', 0.16, 0, pan);
          tone(164.8, 164.8, 1.1, 'triangle', 0.08, 0.06, pan);
        }
      },
      transition(kind = 'fade') {
        if (muted) return;
        switch (kind) {
          case 'tear':
            noiseSweep('pink', 'bandpass', 0.36, 3200, 520, 0.30, 1.1, -0.2);
            tone(92, 34, 0.42, 'sine', 0.32, 0.04);
            break;
          case 'slam':
            tone(110, 28, 0.45, 'sine', 0.38);
            noiseSweep('brown', 'lowpass', 0.28, 520, 90, 0.24, 0.7);
            break;
          case 'line':
            noiseSweep('pink', 'bandpass', 0.30, 600, 2800, 0.20, 1.6);
            tone(293.66, 587.33, 0.36, 'sine', 0.14);
            break;
          case 'portal-in':
            noiseSweep('pink', 'bandpass', 0.85, 220, 1900, 0.26, 1.0, 0.15);
            noiseSweep('brown', 'lowpass', 0.70, 90, 320, 0.22, 0.6);
            tone(146.83, 220, 0.95, 'sine', 0.15);
            tone(293.66, 329.63, 0.95, 'triangle', 0.08, 0.08);
            break;
          case 'portal-out':
            noiseSweep('pink', 'bandpass', 0.85, 1800, 320, 0.20, 1.0, -0.15);
            tone(220, 329.63, 1.1, 'sine', 0.13);
            tone(329.63, 440, 1.1, 'sine', 0.09, 0.08);
            break;
          case 'fold':
            noiseSweep('pink', 'bandpass', 0.42, 1400, 380, 0.20, 0.9);
            tone(180, 96, 0.32, 'triangle', 0.15);
            break;
          case 'wash':
            noiseSweep('brown', 'lowpass', 0.95, 160, 740, 0.26, 0.7);
            tone(130.81, 196.0, 0.9, 'sine', 0.13);
            break;
          default:
            noiseSweep('pink', 'lowpass', 0.45, 1200, 300, 0.13, 0.7);
            break;
        }
      },
    };
  }

  global.createCinemaFoley = createCinemaFoley;
})(window);

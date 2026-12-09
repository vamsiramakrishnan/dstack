/* dstack v6.0 Procedural Web Audio Foley Engine (Zero External Audio Files)
 * Synthesizes tactile clicks, sub thumps, filtered pink/brown noise sweeps, and
 * harmonic swells coupled directly to 3D cinema beats and FBO transitions.
 */
(function (global) {
  'use strict';

  function createCinemaFoley() {
    let ctx = null;
    let master = null;
    let muted = false;
    let pinkBuf = null;
    let brownBuf = null;

    function ensure() {
      if (muted) return null;
      const AC = global.AudioContext || global.webkitAudioContext;
      if (!AC) return null;
      if (!ctx) {
        try {
          ctx = new AC();
          master = ctx.createGain();
          master.gain.value = 0.34;
          master.connect(ctx.destination);
          pinkBuf = makeNoise(ctx, 'pink', 2.0);
          brownBuf = makeNoise(ctx, 'brown', 2.0);
        } catch (_) {
          return null;
        }
      }
      if (ctx.state === 'suspended') {
        ctx.resume().catch(() => {});
      }
      return ctx;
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
      if (!ac) return;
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

      let out = g;
      if (ac.createStereoPanner) {
        const p = ac.createStereoPanner();
        p.pan.value = pan;
        g.connect(p);
        p.connect(master);
      } else {
        g.connect(master);
      }
      src.connect(flt);
      flt.connect(g);
      src.start(now);
      src.stop(now + dur + 0.04);
    }

    function tone(freqStart, freqEnd, dur, type, gainPeak, delay = 0) {
      const ac = ensure();
      if (!ac) return;
      const now = ac.currentTime + delay;
      const osc = ac.createOscillator();
      osc.type = type;
      osc.frequency.setValueAtTime(freqStart, now);
      if (freqEnd !== freqStart) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), now + dur);
      }
      const lp = ac.createBiquadFilter();
      lp.type = 'lowpass';
      lp.frequency.setValueAtTime(2400, now);

      const g = ac.createGain();
      g.gain.setValueAtTime(0.0001, now);
      g.gain.linearRampToValueAtTime(gainPeak, now + Math.min(0.04, dur * 0.2));
      g.gain.exponentialRampToValueAtTime(0.0001, now + dur);

      osc.connect(lp);
      lp.connect(g);
      g.connect(master);
      osc.start(now);
      osc.stop(now + dur + 0.04);
    }

    return {
      unlock() { ensure(); },
      setMuted(v) {
        muted = !!v;
        if (master && ctx) master.gain.setTargetAtTime(muted ? 0 : 0.34, ctx.currentTime, 0.02);
      },
      isMuted() { return muted; },
      beat(kind = 'click') {
        if (muted) return;
        if (kind === 'click') {
          tone(520, 210, 0.06, 'triangle', 0.14);
        } else if (kind === 'snap') {
          noiseSweep('pink', 'bandpass', 0.12, 2200, 700, 0.24, 1.4);
          tone(320, 640, 0.14, 'sine', 0.18);
        } else if (kind === 'fault') {
          tone(138, 72, 0.26, 'sawtooth', 0.18);
          noiseSweep('brown', 'bandpass', 0.22, 420, 140, 0.22, 1.2);
        } else if (kind === 'verify') {
          tone(440, 440, 0.35, 'sine', 0.12, 0.0);
          tone(659.25, 659.25, 0.42, 'sine', 0.12, 0.05);
          tone(880, 880, 0.48, 'sine', 0.10, 0.10);
        } else if (kind === 'swell') {
          noiseSweep('pink', 'lowpass', 0.9, 240, 1600, 0.16, 0.8);
          tone(110, 110, 1.1, 'sine', 0.16);
          tone(164.8, 164.8, 1.1, 'triangle', 0.08, 0.06);
        }
      },
      transition(kind = 'fade') {
        if (muted) return;
        switch (kind) {
          case 'tear':
            noiseSweep('pink', 'bandpass', 0.36, 3200, 520, 0.32, 1.1, -0.2);
            tone(92, 34, 0.42, 'sine', 0.36, 0.04);
            break;
          case 'slam':
            tone(110, 28, 0.45, 'sine', 0.42);
            noiseSweep('brown', 'lowpass', 0.28, 520, 90, 0.26, 0.7);
            break;
          case 'line':
            noiseSweep('pink', 'bandpass', 0.30, 600, 2800, 0.22, 1.6);
            tone(293.66, 587.33, 0.36, 'sine', 0.15);
            break;
          case 'portal-in':
            noiseSweep('pink', 'bandpass', 0.85, 220, 1900, 0.28, 1.0, 0.15);
            noiseSweep('brown', 'lowpass', 0.70, 90, 320, 0.24, 0.6);
            tone(146.83, 220, 0.95, 'sine', 0.16);
            tone(293.66, 329.63, 0.95, 'triangle', 0.08, 0.08);
            break;
          case 'portal-out':
            noiseSweep('pink', 'bandpass', 0.85, 1800, 320, 0.22, 1.0, -0.15);
            tone(220, 329.63, 1.1, 'sine', 0.14);
            tone(329.63, 440, 1.1, 'sine', 0.10, 0.08);
            break;
          case 'fold':
            noiseSweep('pink', 'bandpass', 0.42, 1400, 380, 0.22, 0.9);
            tone(180, 96, 0.32, 'triangle', 0.16);
            break;
          case 'wash':
            noiseSweep('brown', 'lowpass', 0.95, 160, 740, 0.28, 0.7);
            tone(130.81, 196.0, 0.9, 'sine', 0.14);
            break;
          default:
            noiseSweep('pink', 'lowpass', 0.45, 1200, 300, 0.14, 0.7);
            break;
        }
      },
    };
  }

  global.createCinemaFoley = createCinemaFoley;
})(window);

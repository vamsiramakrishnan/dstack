#!/usr/bin/env node
/**
 * Visual Essay Studio — Zero-Dependency 48 kHz Stereo Cinema Soundtrack & Foley Engine
 *
 * Exports `synthesizeWav({ outWav, durSec = 50, sampleRate = 48000, dryRun = false })`
 * with zero import-time side effects, plus a safe CLI entrypoint supporting `--help` / `-h`
 * and `--dry-run`.
 */

import fs from 'fs';
import path from 'path';
import { pathToFileURL } from 'url';

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
const smoothstep = (e0, e1, x) => {
  const t = clamp((x - e0) / Math.max(1e-9, e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
};

export function synthesizeWav({ outWav = 'soundtrack.wav', durSec = 50, sampleRate = 48000, dryRun = false } = {}) {
  const SR = Number(sampleRate) || 48000;
  const DUR = Number(durSec) || 50;
  if (SR <= 0) throw new Error(`sampleRate must be > 0, got ${sampleRate}`);
  if (DUR <= 0) throw new Error(`durSec must be > 0, got ${durSec}`);

  const N = Math.ceil(SR * DUR);
  const absOut = path.resolve(String(outWav || 'soundtrack.wav'));

  if (dryRun) {
    return {
      ok: true,
      dry_run: true,
      out_wav: absOut,
      sample_rate: SR,
      channels: 2,
      bit_depth: 16,
      duration_sec: DUR,
      samples: N,
    };
  }

  const dryL = new Float32Array(N);
  const dryR = new Float32Array(N);
  const wetL = new Float32Array(N);
  const wetR = new Float32Array(N);

  let seed = 777333;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };

  function mixSample(i, s, pan = 0, wet = 0.5) {
    const pL = Math.cos((pan + 1) * Math.PI * 0.25);
    const pR = Math.sin((pan + 1) * Math.PI * 0.25);
    dryL[i] += s * pL * (1 - wet * 0.42);
    dryR[i] += s * pR * (1 - wet * 0.42);
    wetL[i] += s * pL * wet;
    wetR[i] += s * pR * wet;
  }

  // 1. Warm evolving harmonic pad
  function addPad(t0, dur, freq, amp, pan = 0, wet = 0.72) {
    const i0 = Math.max(0, Math.floor(t0 * SR));
    const i1 = Math.min(N, Math.floor((t0 + dur) * SR));
    const ph1 = rand() * Math.PI * 2;
    const ph2 = rand() * Math.PI * 2;
    for (let i = i0; i < i1; i++) {
      const lt = (i - i0) / SR;
      const env =
        smoothstep(0, Math.min(0.9, dur * 0.3), lt) *
        (1 - smoothstep(dur - Math.min(1.4, dur * 0.35), dur, lt));
      const s =
        (Math.sin(2 * Math.PI * freq * lt + ph1) + 0.42 * Math.sin(2 * Math.PI * freq * 1.003 * lt + ph2)) *
        amp *
        env;
      mixSample(i, s, pan, wet);
    }
  }

  // 2. Soft muted editorial sub-kick
  function addPulseKick(t0, amp = 0.16, fTop = 98, fBot = 46) {
    const i0 = Math.max(0, Math.floor(t0 * SR));
    const i1 = Math.min(N, i0 + Math.floor(0.26 * SR));
    let phase = 0;
    for (let i = i0; i < i1; i++) {
      const lt = (i - i0) / SR;
      const f = fBot + (fTop - fBot) * Math.exp(-lt * 28);
      phase += (2 * Math.PI * f) / SR;
      const s = Math.sin(phase) * smoothstep(0, 0.004, lt) * Math.exp(-lt * 13) * amp;
      mixSample(i, s, 0, 0.12);
    }
  }

  // 3. Crisp felt-piano / marimba pluck for card pops & equation terms
  function addPluck(t0, freq, amp = 0.14, pan = 0, decay = 4.2, wet = 0.45) {
    const i0 = Math.max(0, Math.floor(t0 * SR));
    const i1 = Math.min(N, i0 + Math.floor(1.4 * SR));
    for (let i = i0; i < i1; i++) {
      const lt = (i - i0) / SR;
      const env = smoothstep(0, 0.003, lt) * Math.exp(-lt * decay);
      const s =
        (Math.sin(2 * Math.PI * freq * lt) + 0.35 * Math.sin(4 * Math.PI * freq * lt) * Math.exp(-lt * 9)) *
        amp *
        env;
      mixSample(i, s, pan, wet);
    }
  }

  // 4. Airy band-passed cut whoosh
  function addWhoosh(t0, dur = 0.32, amp = 0.08, pan = 0) {
    const i0 = Math.max(0, Math.floor(t0 * SR));
    const i1 = Math.min(N, i0 + Math.floor(dur * SR));
    let lp = 0;
    for (let i = i0; i < i1; i++) {
      const u = (i - i0) / Math.max(1, i1 - i0);
      const env = Math.sin(u * Math.PI);
      lp += (rand() * 2 - 1 - lp) * (0.04 + 0.18 * env);
      mixSample(i, lp * amp * env, pan, 0.45);
    }
  }

  // 5. Seismic reveal impact + sub boom
  function addSeismicDrop(t0, amp = 0.3) {
    addPulseKick(t0, amp, 125, 36);
    addWhoosh(t0 - 0.14, 0.34, amp * 0.35, 0);
  }

  // Compose score scaled cleanly to DUR
  const act1Dur = Math.min(22.0, DUR * 0.44);
  addPad(0.0, act1Dur, 146.83, 0.065, -0.25);
  addPad(0.0, act1Dur, 220.0, 0.055, 0.25);
  for (let t = 0.5; t < Math.min(21.5, DUR - 0.5); t += 1.0) addPulseKick(t, 0.13);
  if (DUR > 3.8) addWhoosh(3.35, 0.3, 0.07);
  if (DUR > 10.5) {
    addSeismicDrop(10.0, 0.3);
    addPluck(10.0, 293.66, 0.16, -0.2);
    if (DUR > 11.5) addPluck(11.0, 369.99, 0.16, 0.0);
    if (DUR > 12.5) addPluck(12.0, 440.0, 0.18, 0.2);
  }
  if (DUR > 25.5) addPad(25.0, DUR - 25.2, 174.61, 0.06, -0.2);
  if (DUR > 38.5) addPad(38.0, DUR - 38.2, 293.66, 0.05, 0.25);

  // Algorithmic stereo Schroeder reverb + mastering
  const combDelaysL = [1557, 1617, 1491, 1422];
  const combDelaysR = [1580, 1640, 1514, 1445];
  const makeComb = (d) => ({ buf: new Float32Array(d), idx: 0, fb: 0.78 });
  const cL = combDelaysL.map(makeComb);
  const cR = combDelaysR.map(makeComb);

  const outL = new Float32Array(N);
  const outR = new Float32Array(N);
  let peak = 0;

  for (let i = 0; i < N; i++) {
    let rvL = 0;
    let rvR = 0;
    for (let k = 0; k < 4; k++) {
      const a = cL[k];
      const yL = a.buf[a.idx];
      a.buf[a.idx] = wetL[i] + yL * a.fb;
      a.idx = (a.idx + 1) % a.buf.length;
      rvL += yL;
      const b = cR[k];
      const yR = b.buf[b.idx];
      b.buf[b.idx] = wetR[i] + yR * b.fb;
      b.idx = (b.idx + 1) % b.buf.length;
      rvR += yR;
    }
    const fade = smoothstep(0, 0.25, i / SR) * (1 - smoothstep(Math.max(0.25, DUR - 1.1), DUR, i / SR));
    const L = (dryL[i] + rvL * 0.16) * fade;
    const R = (dryR[i] + rvR * 0.16) * fade;
    outL[i] = L;
    outR[i] = R;
    peak = Math.max(peak, Math.abs(L), Math.abs(R));
  }

  const targetPeakLin = Math.pow(10, -2.5 / 20);
  const norm = peak > 1e-5 ? Math.min(2.0, targetPeakLin / peak) : 1.0;
  const pcm = Buffer.alloc(44 + N * 4);
  pcm.write('RIFF', 0);
  pcm.writeUInt32LE(36 + N * 4, 4);
  pcm.write('WAVE', 8);
  pcm.write('fmt ', 12);
  pcm.writeUInt32LE(16, 16);
  pcm.writeUInt16LE(1, 20);
  pcm.writeUInt16LE(2, 22);
  pcm.writeUInt32LE(SR, 24);
  pcm.writeUInt32LE(SR * 4, 28);
  pcm.writeUInt16LE(4, 32);
  pcm.writeUInt16LE(16, 34);
  pcm.write('data', 36);
  pcm.writeUInt32LE(N * 4, 40);

  let sumSq = 0;
  let finalPeak = 0;
  const drive = norm / targetPeakLin;
  for (let i = 0; i < N; i++) {
    const sL = Math.tanh(outL[i] * drive) * targetPeakLin;
    const sR = Math.tanh(outR[i] * drive) * targetPeakLin;
    sumSq += sL * sL + sR * sR;
    finalPeak = Math.max(finalPeak, Math.abs(sL), Math.abs(sR));
    pcm.writeInt16LE(Math.round(clamp(sL, -1, 1) * 32767), 44 + i * 4);
    pcm.writeInt16LE(Math.round(clamp(sR, -1, 1) * 32767), 44 + i * 4 + 2);
  }

  const rmsDb = 20 * Math.log10(Math.sqrt(sumSq / (2 * N)) + 1e-9);
  const peakDb = 20 * Math.log10(finalPeak + 1e-9);
  fs.mkdirSync(path.dirname(absOut), { recursive: true });
  fs.writeFileSync(absOut, pcm);

  return {
    ok: true,
    dry_run: false,
    out_wav: absOut,
    sample_rate: SR,
    channels: 2,
    bit_depth: 16,
    duration_sec: DUR,
    samples: N,
    peak_dbfs: Number(peakDb.toFixed(2)),
    rms_dbfs: Number(rmsDb.toFixed(2)),
  };
}

const USAGE = `Usage: node pcm_soundtrack_template.mjs [out.wav] [--sec 50] [--rate 48000] [--dry-run] [--help]

Synthesizes a beat-locked 48 kHz 16-bit stereo PCM soundtrack WAV (zero import-time side effects).
`;

function runCli(argv) {
  if (argv.includes('--help') || argv.includes('-h')) {
    process.stdout.write(USAGE);
    process.exit(0);
  }
  let outWav = 'soundtrack.wav';
  let durSec = 50;
  let sampleRate = 48000;
  let dryRun = false;

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--sec' && i + 1 < argv.length) {
      durSec = Number(argv[++i]);
    } else if (a === '--rate' && i + 1 < argv.length) {
      sampleRate = Number(argv[++i]);
    } else if (a === '--dry-run') {
      dryRun = true;
    } else if (!a.startsWith('-')) {
      outWav = a;
    } else {
      process.stderr.write(`Unknown flag: ${a}\n${USAGE}`);
      process.exit(2);
    }
  }

  const res = synthesizeWav({ outWav, durSec, sampleRate, dryRun });
  process.stdout.write(`${JSON.stringify(res, null, 2)}\n`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  runCli(process.argv.slice(2));
}

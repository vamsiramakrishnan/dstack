// Recipe: diptych-overlay (Mode C living 50/50 photo-to-distillation layer factory)
// Deterministic fine-fiber cotton paper grain, >= 90% lower negative space, and cross-register anchor linking driven by frame.progress.

function hashUnit(index) {
  let x = (index + 1) >>> 0;
  x = Math.imul(x ^ (x >>> 16), 0x45d9f3b) >>> 0;
  x = Math.imul(x ^ (x >>> 16), 0x45d9f3b) >>> 0;
  x = (x ^ (x >>> 16)) >>> 0;
  return x / 4294967295;
}

function createCottonPaperGrainDataUrl(size = 96) {
  if (typeof document === 'undefined') return '';
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return '';
  const img = ctx.createImageData(size, size);
  for (let i = 0; i < size * size; i++) {
    const fiber = hashUnit(i);
    const fine = hashUnit(i * 7 + 13);
    const lum = Math.round(238 + (fiber - 0.5) * 14 + (fine - 0.5) * 6);
    const off = i * 4;
    img.data[off] = lum;
    img.data[off + 1] = Math.max(0, lum - 2);
    img.data[off + 2] = Math.max(0, lum - 6);
    img.data[off + 3] = 28;
  }
  ctx.putImageData(img, 0, 0);
  // Subtle deterministic cotton threads
  ctx.strokeStyle = 'rgba(32, 30, 31, 0.04)';
  ctx.lineWidth = 0.6;
  for (let f = 0; f < 18; f++) {
    const x0 = hashUnit(f * 5 + 1) * size;
    const y0 = hashUnit(f * 5 + 2) * size;
    const angle = hashUnit(f * 5 + 3) * Math.PI * 2;
    const len = 4 + hashUnit(f * 5 + 4) * 10;
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x0 + Math.cos(angle) * len, y0 + Math.sin(angle) * len);
    ctx.stroke();
  }
  return canvas.toDataURL('image/png');
}

export function diptychOverlay({
  photoUrl,
  echoUrl,
  caption = '',
  anchors = [],
  mount = null,
  lowerSpaceRatio = 0.9,
} = {}) {
  let root = mount;
  let svg = null;
  let activeLinks = [];
  let currentProgress = 0;

  function buildDom(container) {
    const host = container || (typeof document !== 'undefined' ? document.querySelector('#stage') || document.body : null);
    if (!host || typeof document === 'undefined') return null;

    const wrap = document.createElement('section');
    wrap.className = 'diptych-overlay';
    wrap.dataset.mode = 'C';
    wrap.style.position = 'relative';
    wrap.style.width = '100%';
    wrap.style.minHeight = '100vh';
    wrap.style.display = 'flex';
    wrap.style.flexDirection = 'column';
    wrap.style.color = 'var(--color-ink, currentColor)';
    wrap.style.backgroundColor = 'var(--color-paper, transparent)';

    const grainUrl = createCottonPaperGrainDataUrl();
    if (grainUrl) {
      const grain = document.createElement('div');
      grain.className = 'diptych-paper-grain';
      grain.style.position = 'absolute';
      grain.style.inset = '0';
      grain.style.pointerEvents = 'none';
      grain.style.backgroundImage = `url(${grainUrl})`;
      grain.style.backgroundRepeat = 'repeat';
      wrap.appendChild(grain);
    }

    const headerBand = document.createElement('div');
    headerBand.className = 'diptych-registers';
    headerBand.style.position = 'relative';
    headerBand.style.display = 'grid';
    headerBand.style.gridTemplateColumns = '1fr 1fr';
    headerBand.style.gap = 'var(--space-margin, 24px)';
    headerBand.style.alignItems = 'start';

    const leftPane = document.createElement('figure');
    leftPane.className = 'diptych-register diptych-register-photo';
    leftPane.style.margin = '0';
    const photoImg = document.createElement('img');
    photoImg.src = photoUrl || '';
    photoImg.alt = caption ? `${caption} (source plate)` : 'Source photograph';
    photoImg.style.width = '100%';
    photoImg.style.display = 'block';
    leftPane.appendChild(photoImg);

    const rightPane = document.createElement('figure');
    rightPane.className = 'diptych-register diptych-register-echo';
    rightPane.style.margin = '0';
    const echoImg = document.createElement('img');
    echoImg.src = echoUrl || '';
    echoImg.alt = caption ? `${caption} (distillation echo)` : 'Distillation echo';
    echoImg.style.width = '100%';
    echoImg.style.display = 'block';
    rightPane.appendChild(echoImg);

    headerBand.appendChild(leftPane);
    headerBand.appendChild(rightPane);

    svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 1000 400');
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.style.position = 'absolute';
    svg.style.inset = '0';
    svg.style.width = '100%';
    svg.style.height = '100%';
    svg.style.pointerEvents = 'none';

    activeLinks = anchors.map((anchor, idx) => {
      const [px = 0.5, py = 0.5] = anchor.photo || [];
      const [ex = 0.5, ey = 0.5] = anchor.echo || [];
      const x1 = Math.max(0, Math.min(1, px)) * 480;
      const y1 = Math.max(0, Math.min(1, py)) * 400;
      const x2 = 520 + Math.max(0, Math.min(1, ex)) * 480;
      const y2 = Math.max(0, Math.min(1, ey)) * 400;

      const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      line.setAttribute('x1', String(x1));
      line.setAttribute('y1', String(y1));
      line.setAttribute('x2', String(x2));
      line.setAttribute('y2', String(y2));
      line.setAttribute('stroke', 'var(--color-accent, currentColor)');
      line.setAttribute('stroke-width', '1.5');
      line.setAttribute('stroke-dasharray', '6 4');
      line.dataset.anchorId = anchor.id || `anchor-${idx}`;
      svg.appendChild(line);

      return { line, anchor, span: anchor.at || [0, 1] };
    });
    headerBand.appendChild(svg);
    wrap.appendChild(headerBand);

    if (caption) {
      const cap = document.createElement('figcaption');
      cap.className = 'diptych-caption';
      cap.textContent = caption;
      cap.style.marginTop = '8px';
      wrap.appendChild(cap);
    }

    const negativeSpace = document.createElement('div');
    negativeSpace.className = 'diptych-negative-space';
    const pct = Math.max(90, Math.round(lowerSpaceRatio * 100));
    negativeSpace.dataset.lowerSpacePct = String(pct);
    negativeSpace.style.flex = '1 0 auto';
    negativeSpace.style.minHeight = `${pct}vh`;
    wrap.appendChild(negativeSpace);

    host.appendChild(wrap);
    root = wrap;
    return wrap;
  }

  function updateAnchors(progress) {
    currentProgress = Math.max(0, Math.min(1, Number(progress) || 0));
    for (const item of activeLinks) {
      const [start, end] = item.span;
      const len = Math.max(1e-4, end - start);
      const local = Math.max(0, Math.min(1, (currentProgress - start) / len));
      item.line.style.opacity = String(0.15 + local * 0.85);
      item.line.setAttribute('stroke-dashoffset', String((1 - local) * 24));
    }
  }

  return {
    name: 'diptych',
    init() {
      buildDom(mount);
      updateAnchors(0);
    },
    resize() {},
    render(frame = {}) {
      const progress = frame.progress ?? frame.p ?? 0;
      updateAnchors(progress);
    },
    stats() {
      return { anchors: activeLinks.length, progress: currentProgress };
    },
    updateAnchors,
  };
}

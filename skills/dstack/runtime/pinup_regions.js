// Attach a reference crop to a ballot. Coordinates always use the reference image, at any zoom.
function setupPinupRegions() {
  const panel = document.getElementById('reference-detail');
  const property = document.getElementById('detail-property');
  const selects = {
    geometry: document.getElementById('sel-geom'),
    light: document.getElementById('sel-light'),
    typography: document.getElementById('sel-type')
  };
  const note = document.getElementById('detail-note');
  const status = document.getElementById('detail-status');
  const inputs = Array.from(document.querySelectorAll('[data-region-coordinate]'));
  const refs = {};
  const notes = {};
  let drawing = null;

  function update() {
    const key = property.value;
    const box = refs[key];
    const slot = selects[key].value;
    inputs.forEach((input, i) => { input.value = box ? Number((box[i] * 100).toFixed(3)) : ''; });
    note.value = notes[key] || '';
    document.querySelectorAll('.plate-card').forEach(card => {
      const outline = card.querySelector('.reference-box');
      outline.hidden = !panel.open || !box || card.dataset.slot !== slot;
      if (!outline.hidden) {
        const [x, y, w, h] = box;
        Object.assign(outline.style, {left: x*100+'%', top: y*100+'%', width: w*100+'%', height: h*100+'%'});
      }
    });
  }
  property.addEventListener('change', update);
  panel.addEventListener('toggle', () => {
    document.body.classList.toggle('mark-reference', panel.open);
    update();
  });
  for (const [key, select] of Object.entries(selects)) {
    select.addEventListener('change', () => { delete refs[key]; delete notes[key]; update(); });
  }
  note.addEventListener('input', () => { notes[property.value] = note.value.trim(); });

  function point(event, stage) {
    const rect = stage.querySelector('.plate-img').getBoundingClientRect();
    return [[event.clientX, rect.left, rect.width], [event.clientY, rect.top, rect.height]]
      .map(([pos, start, size]) => Math.round(Math.max(0, Math.min(1, (pos-start)/size)) * 100000));
  }
  document.getElementById('show-source').addEventListener('click', () => {
    const slot = selects[property.value].value;
    const cards = Array.from(document.querySelectorAll('.plate-card'));
    const target = cards.find(card => card.dataset.slot === slot) || cards[0];
    target.scrollIntoView({block: 'center'});
  });
  for (const stage of document.querySelectorAll('.plate-stage')) {
    stage.addEventListener('pointerdown', event => {
      if (!panel.open || !event.isPrimary || event.button !== 0) return;
      drawing = {stage, pointer: event.pointerId, start: point(event, stage)};
      stage.setPointerCapture(event.pointerId);
    });
    stage.addEventListener('pointermove', event => {
      if (!drawing || drawing.stage !== stage || drawing.pointer !== event.pointerId) return;
      const [a,b] = drawing.start;
      const [c,d] = point(event, stage);
      const outline = stage.querySelector('.reference-box');
      outline.hidden = false;
      Object.assign(outline.style, {left: Math.min(a,c)/1000+'%', top: Math.min(b,d)/1000+'%',
        width: Math.abs(c-a)/1000+'%', height: Math.abs(d-b)/1000+'%'});
    });
    stage.addEventListener('pointercancel', () => { drawing = null; update(); });
    stage.addEventListener('pointerup', event => {
      if (!drawing || drawing.stage !== stage || drawing.pointer !== event.pointerId) return;
      const [a,b] = drawing.start;
      const [c,d] = point(event, stage);
      drawing = null;
      if (a === c || b === d) { update(); return; }
      const key = property.value;
      const source = stage.closest('.plate-card').dataset.slot;
      if (selects[key].value !== source) delete notes[key];
      selects[key].value = source;
      refs[key] = [Math.min(a,c), Math.min(b,d), Math.abs(c-a), Math.abs(d-b)].map(n => n/100000);
      status.textContent = 'Reference crop saved.';
      update();
    });
  }
  document.getElementById('set-region').addEventListener('click', () => {
    const values = inputs.map(el => el.value === '' ? NaN : Number(el.value)/100);
    const [x,y,w,h] = values;
    if (!selects[property.value].value || !values.every(Number.isFinite) ||
        x < 0 || y < 0 || w <= 0 || h <= 0 || x+w > 1.000000001 || y+h > 1.000000001) {
      status.textContent = 'Choose the source for this attribute and enter a rectangle inside the image.';
      return;
    }
    refs[property.value] = values;
    status.textContent = 'Reference crop saved.';
    update();
  });
  document.getElementById('clear-region').addEventListener('click', () => {
    delete refs[property.value];
    status.textContent = 'Using the whole attribute.';
    update();
  });
  return function selection() {
    return {
      regions: {...refs},
      reference_notes: Object.fromEntries(Object.entries(notes).filter(([key, value]) => selects[key].value && value)),
      locks: Array.from(document.querySelectorAll('[name="lock-attribute"]:checked'), el => el.value),
      scope: document.getElementById('sel-scope').value
    };
  };
}

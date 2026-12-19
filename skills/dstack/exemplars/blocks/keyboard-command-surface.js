// Borrowable atomic block: keyboard-command-surface.js
// Sensibilities: Linear (⌘K / Ctrl+K command palette, instant zero-animation J/K keyboard nav,
// <kbd> signifiers), Apple 1987 HIG (direct manipulation, forgiveness & Undo stack, modelessness),
// Don Norman & Steve Krug (clear signifiers, zero cognitive friction), Bret Victor & Teenage
// Engineering (immediate live causal scrubbing with Shift fine-detent & 1:1 feedback).

// Crisp fuzzy subsequence scorer for instant <1ms command palette filtering.
export function filterCommands(commands, query) {
  const q = String(query || "").trim().toLowerCase();
  if (!q) return commands.slice();
  const scored = [];
  for (const cmd of commands) {
    const hay = `${cmd.label || ""} ${cmd.keywords || ""} ${cmd.shortcut || ""}`.toLowerCase();
    const directIdx = hay.indexOf(q);
    if (directIdx !== -1) {
      scored.push({ cmd, score: 1000 - directIdx });
      continue;
    }
    let qi = 0;
    let streak = 0;
    let score = 0;
    for (let i = 0; i < hay.length && qi < q.length; i++) {
      if (hay[i] === q[qi]) {
        qi++;
        streak++;
        score += 10 + streak * 4;
      } else {
        streak = 0;
      }
    }
    if (qi === q.length) scored.push({ cmd, score });
  }
  scored.sort((a, b) => b.score - a.score);
  return scored.map((item) => item.cmd);
}

// Apple 1987 HIG forgiveness: bounded non-destructive Undo / Redo history stack.
export function createUndoStack(initialState, { maxDepth = 100 } = {}) {
  const past = [];
  const future = [];
  let present = initialState;

  return {
    get state() { return present; },
    get canUndo() { return past.length > 0; },
    get canRedo() { return future.length > 0; },
    push(nextState) {
      if (Object.is(nextState, present)) return present;
      past.push(present);
      if (past.length > maxDepth) past.shift();
      future.length = 0;
      present = nextState;
      return present;
    },
    undo() {
      if (!past.length) return present;
      future.push(present);
      present = past.pop();
      return present;
    },
    redo() {
      if (!future.length) return present;
      past.push(present);
      present = future.pop();
      return present;
    },
  };
}

// Linear-grade Command Palette mounted on a native <dialog closedby="any"> element.
// Zero transition lag on keyboard selection (Emil Kowalski frequency rule).
// Includes graceful light-dismiss fallback when <dialog closedby> is unsupported.
export function mountCommandPalette({
  dialog,
  input,
  list,
  commands = [],
  onSelect = () => {},
} = {}) {
  if (!dialog || !input || !list) {
    throw new Error("mountCommandPalette requires { dialog, input, list } DOM elements.");
  }
  dialog.setAttribute("closedby", "any");
  let activeIndex = 0;
  let visible = commands.slice();

  function render() {
    list.innerHTML = "";
    visible.forEach((cmd, idx) => {
      const li = document.createElement("li");
      li.setAttribute("role", "option");
      li.setAttribute("aria-selected", String(idx === activeIndex));
      li.dataset.index = String(idx);
      const label = document.createElement("span");
      label.textContent = cmd.label;
      li.appendChild(label);
      if (cmd.shortcut) {
        const kbd = document.createElement("kbd");
        kbd.className = "keycap";
        kbd.textContent = cmd.shortcut;
        li.appendChild(kbd);
      }
      li.addEventListener("pointermove", () => {
        if (activeIndex !== idx) {
          activeIndex = idx;
          syncSelection();
        }
      });
      li.addEventListener("click", () => execute(idx));
      list.appendChild(li);
    });
  }

  function syncSelection() {
    const items = list.children;
    for (let i = 0; i < items.length; i++) {
      items[i].setAttribute("aria-selected", String(i === activeIndex));
    }
    const activeEl = items[activeIndex];
    if (activeEl && typeof activeEl.scrollIntoView === "function") {
      activeEl.scrollIntoView({ block: "nearest" });
    }
  }

  function open() {
    input.value = "";
    visible = commands.slice();
    activeIndex = 0;
    render();
    if (!dialog.open) dialog.showModal();
    input.focus();
  }

  function close() {
    if (dialog.open) dialog.close();
  }

  function execute(idx) {
    const chosen = visible[idx];
    if (!chosen) return;
    close();
    onSelect(chosen);
    if (typeof chosen.run === "function") chosen.run();
  }

  input.addEventListener("input", () => {
    visible = filterCommands(commands, input.value);
    activeIndex = 0;
    render();
  });

  dialog.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || (e.ctrlKey && e.key === "n")) {
      e.preventDefault();
      if (visible.length) {
        activeIndex = (activeIndex + 1) % visible.length;
        syncSelection();
      }
    } else if (e.key === "ArrowUp" || (e.ctrlKey && e.key === "p")) {
      e.preventDefault();
      if (visible.length) {
        activeIndex = (activeIndex - 1 + visible.length) % visible.length;
        syncSelection();
      }
    } else if (e.key === "Enter") {
      e.preventDefault();
      execute(activeIndex);
    }
  });

  // Progressive-enhancement light dismiss fallback when HTMLDialogElement.closedBy is absent.
  if (typeof HTMLDialogElement !== "undefined" && !("closedBy" in HTMLDialogElement.prototype)) {
    let downOutside = false;
    const isOutside = (e) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    dialog.addEventListener("pointerdown", (e) => { downOutside = isOutside(e); });
    dialog.addEventListener("pointerup", (e) => { if (downOutside && isOutside(e)) close(); });
  }

  const onGlobalKey = (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (dialog.open) close();
      else open();
    }
  };
  document.addEventListener("keydown", onGlobalKey);

  return {
    open,
    close,
    destroy: () => document.removeEventListener("keydown", onGlobalKey),
  };
}

// Bret Victor / Teenage Engineering direct-manipulation scrubbable number/parameter control.
// Drag horizontally or press ArrowLeft/ArrowRight (hold Shift for 10x fine detent).
export function bindScrubControl(el, {
  value = 0,
  min = 0,
  max = 100,
  step = 1,
  pixelsPerStep = 4,
  onChange = () => {},
} = {}) {
  let current = value;
  const clampSnap = (v) => {
    const clamped = Math.min(max, Math.max(min, v));
    const snapped = Math.round(clamped / step) * step;
    return Number(snapped.toFixed(6));
  };

  el.setAttribute("role", "slider");
  el.setAttribute("tabindex", "0");
  el.setAttribute("aria-valuemin", String(min));
  el.setAttribute("aria-valuemax", String(max));
  el.setAttribute("aria-valuenow", String(current));
  el.style.cursor = "ew-resize";

  function commit(next) {
    const clamped = clampSnap(next);
    if (clamped === current) return;
    current = clamped;
    el.setAttribute("aria-valuenow", String(current));
    onChange(current);
  }

  let startX = 0;
  let startVal = current;
  let dragging = false;

  el.addEventListener("pointerdown", (e) => {
    dragging = true;
    startX = e.clientX;
    startVal = current;
    if (typeof el.setPointerCapture === "function") el.setPointerCapture(e.pointerId);
  });

  el.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    const fine = e.shiftKey ? 0.1 : 1;
    const deltaSteps = ((e.clientX - startX) / pixelsPerStep) * fine;
    commit(startVal + deltaSteps * step);
  });

  const endDrag = () => { dragging = false; };
  el.addEventListener("pointerup", endDrag);
  el.addEventListener("pointercancel", endDrag);

  el.addEventListener("keydown", (e) => {
    const mult = e.shiftKey ? 10 : 1;
    if (e.key === "ArrowRight" || e.key === "ArrowUp") {
      e.preventDefault();
      commit(current + step * mult);
    } else if (e.key === "ArrowLeft" || e.key === "ArrowDown") {
      e.preventDefault();
      commit(current - step * mult);
    } else if (e.key === "Home") {
      e.preventDefault();
      commit(min);
    } else if (e.key === "End") {
      e.preventDefault();
      commit(max);
    }
  });

  return {
    getValue: () => current,
    setValue: (v) => commit(v),
  };
}

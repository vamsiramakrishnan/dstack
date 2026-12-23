"use strict";
{
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  // --- Install command for the chosen agent ---
  for (const input of $$('input[name="host"]')) {
    const choose = () => {
      for (const slot of $$("[data-host]")) slot.textContent = input.value;
      $("span[data-ask]").textContent = input.dataset.ask;
    };
    input.addEventListener("change", choose);
    if (input.checked) choose(); // a reload keeps the choice
  }

  // --- Copy ---
  document.addEventListener("click", async (event) => {
    const button = event.target.closest(".copy");
    if (!button) return;
    const source = $("code", button.parentElement);
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
      button.textContent = "Copied";
    } catch {
      getSelection().selectAllChildren(source);
      button.textContent = "Press Ctrl+C or ⌘C";
    }
    setTimeout(() => (button.textContent = "Copy"), 2500);
  });

  // --- Two drawings of one claim. Which one is X changes on every visit. ---
  const test = $("#test");
  if (test) {
    const halves = $$(".half", test);
    const slider = $("input", test);
    const kinds = Math.random() < 0.5 ? ["one", "two"] : ["two", "one"];
    halves.forEach((half, i) => (half.dataset.kind = kinds[i]));

    const show = (volume) => {
      slider.value = volume;
      slider.setAttribute("aria-valuetext", `${+volume.toFixed(2)} cubic kilometers`);
      test.style.setProperty("--grow", Math.cbrt(volume));
      test.style.setProperty("--second", Math.cbrt(volume - 1));
      test.style.setProperty("--apart", volume - 1);
    };

    // Double the cloud once, unless the reader prefers less motion or takes the slider first.
    let touched = false;
    slider.addEventListener("pointerdown", () => (touched = true));
    slider.addEventListener("input", () => {
      touched = true;
      show(+slider.value);
    });
    const play = (now, start = now) => {
      if (touched) return;
      const t = Math.min(1, (now - start) / 1800);
      show(1 + t * t * (3 - 2 * t));
      if (t < 1) requestAnimationFrame((next) => play(next, start));
    };
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      show(1);
      setTimeout(() => requestAnimationFrame((now) => play(now)), 700);
    }

    const picks = $$("[data-pick]", test);
    for (const pick of picks) {
      pick.addEventListener("click", () => {
        for (const other of picks) other.setAttribute("aria-pressed", other === pick);
        const right = kinds[pick.dataset.pick] === "one";
        $(".verdict", test).innerHTML =
          (right ? "That is the one we kept. " : "We dropped that one. ") +
          "Two clouds look like one that split, so nothing seems to have doubled. One cloud grows 26% wider, " +
          'which is what twice the volume looks like. <a href="demos/cloud-mass.html">See the finished page</a>';
      });
    }
  }

  // --- Find a command ---
  const find = $("#find");
  if (find) {
    const entries = $$(".ref");
    const filter = () => {
      const words = find.value.toLowerCase().split(/\s+/).filter(Boolean);
      let shown = 0;
      for (const entry of entries) {
        const text = entry.textContent.toLowerCase();
        entry.hidden = !words.every((word) => text.includes(word));
        shown += !entry.hidden;
      }
      for (const group of $$(".group")) group.hidden = !$(".ref:not([hidden])", group);
      $("#none").hidden = shown > 0;
      $("#found").textContent = words.length ? `${shown} ${shown === 1 ? "command matches" : "commands match"}` : "";
    };
    find.addEventListener("input", filter);
    // On a phone the results stand under the box, so it moves up to make room for them and the keyboard.
    find.addEventListener("focus", () => {
      if (matchMedia("(max-width: 860px)").matches) find.parentElement.scrollIntoView();
    });
    // A link to a command must reach it even while a search hides it.
    addEventListener("hashchange", () => {
      const target = location.hash && $(location.hash);
      if (find.value && target?.closest("[hidden]")) {
        find.value = "";
        filter();
        target.scrollIntoView();
      }
    });
    if (find.value) filter(); // a browser may restore the last search
  }
}

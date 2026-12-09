// The DOM layer: essay type sits above the canvas and follows the same timeline.
export function typeLayer(root) {
  return {
    name: 'dom',

    init({ tokens: T, timeline, unit }) {
      const title = root.querySelector('.title');
      // S2: the title leaves as the camera moves in.
      timeline.track(1, [{ at: unit + T.dur.base, duration: T.dur.base, ease: T.ease.exit, to: 0 }], (opacity) => { title.style.opacity = String(opacity); });
    },

    stats() {
      return { dom_nodes: root.querySelectorAll('*').length };
    },
  };
}

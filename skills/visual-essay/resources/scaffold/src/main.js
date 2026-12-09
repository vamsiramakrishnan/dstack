// Entry point. It names the layers; the runtime in essay.js drives them from one clock.
import { tokens, scenes } from './tokens.js';
import { variants } from './variants.js';
import { createEssay } from './essay.js';
import { stageLayer } from './layers/stage.js';
import { typeLayer } from './layers/type.js';

createEssay({
  tokens,
  scenes,
  variants,
  layers: [stageLayer(document.querySelector('#canvas')), typeLayer(document.querySelector('#stage'))],
});

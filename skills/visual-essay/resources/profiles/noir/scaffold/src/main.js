// Entry point. It names the layers; the runtime in essay.js drives them from one clock.
import { tokens, scenes } from './tokens.js';
import { variants } from './variants.js';
import { createEssay } from './essay.js';
import { sceneLayer } from './layers/scene.js';
import { typeLayer } from './layers/type.js';

createEssay({
  tokens,
  scenes,
  variants,
  layers: [sceneLayer(document.querySelector('#canvas')), typeLayer(document.querySelector('#stage'))],
});

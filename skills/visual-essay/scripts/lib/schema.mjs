// Ownership model for the four spec files. One namespace has one owner.
export const SPEC_FILES = { design: 'design.md', aesthetics: 'aesthetics.md', motion: 'motion.md', taste: 'taste.md' };

export const KINDS = {
  // structure: what is on screen, and where
  design: { prefix: 'D', owns: ['essay', 'viewport', 'layout', 'scene', 'object', 'build'], reads: ['aesthetics'] },
  // look: reusable across essays, reads nothing
  aesthetics: { prefix: 'A', owns: ['color', 'type', 'material', 'surface', 'shadow', 'light', 'space', 'radius'], reads: [] },
  // time: how the picture changes with scroll
  motion: { prefix: 'M', owns: ['scroll', 'ease', 'dur', 'stagger', 'overlap', 'hold', 'idle', 'sprite', 'cam', 'capture'], reads: ['design'] },
  // judgement: acceptance thresholds, review rules, rejection log
  taste: { prefix: 'T', owns: ['intent', 'threshold', 'rejection'], reads: ['design', 'aesthetics', 'motion'] },
};

export const OWNER = Object.fromEntries(
  Object.entries(KINDS).flatMap(([kind, k]) => k.owns.map((ns) => [ns, kind])),
);

// Rule ID number ranges encode the part, so the parser can cross-check both.
export const PARTS = { Do: [10, 39], "Don't": [40, 69], Constraints: [70, 99] };
export const REQUIRED_SECTIONS = ['Observations', 'Parameters', 'Do', "Don't", 'Constraints', 'Open questions'];
export const FREE_SECTIONS = ['Notes'];
export const CHECKS = ['spec', 'code', 'measure', 'eye'];
export const META_COLS = new Set(['src', 'note', 'use', 'role']);

// Rules must carry a number, a token or an identifier. These words carry none.
export const BANNED = [
  'clean', 'modern', 'bold', 'cinematic', 'premium', 'elegant', 'beautiful', 'sleek', 'stunning', 'nice',
  'minimal', 'minimalist', 'tasteful', 'polished', 'slick', 'vibrant', 'striking', 'sophisticated', 'refined',
  'delightful', 'immersive', 'gorgeous', 'crisp', 'professional',
];

// Expected value type by token name.
export const EXPECT = [
  [/^color\./, ['color']],
  [/^shadow\.tint$/, ['color']],
  [/^ease\./, ['bezier', 'ease']],
  [/^(dur|stagger)\./, ['number']],
  [/^viewport\./, ['size']],
  [/^threshold\./, ['interval', 'number']],
  [/^type\.[^.]+\.weight$/, ['number']],
  [/^type\.[^.]+\.size$/, ['number', 'length']],
  [/^type\.[^.]+\.family$/, ['string']],
];

// Namespaces kept out of the generated tokens.js and tokens.css (prose, not values).
export const NOT_EXPORTED = new Set(['essay', 'intent', 'rejection', 'scene']);

// Stages of an essay. Gates inform in the first two and block in the last two.
export const STAGES = {
  sketch: { gates: 'warn', goal: 'Choose the look and the key frames. Vary tokens, not code.' },
  block: { gates: 'warn', goal: 'Place grey boxes on the timeline. Judge timing only.' },
  refine: { gates: 'block', goal: 'Build one scene at a time. Measure, review, then keep or revert.' },
  polish: { gates: 'block', goal: 'Add assets and effects. Capture a production build.' },
};

export const DIAG = {
  F01: 'frontmatter is missing or has no known `spec`',
  F02: '`spec` does not match the file name',
  F03: '`status` must be draft or approved',
  S01: 'required section is missing',
  S02: 'line in a rule section is not a rule',
  S03: 'template instruction line (">") is still in the file',
  S04: 'table is not a token table or a namespace table',
  P01: 'token name is malformed',
  P02: 'token namespace belongs to another file',
  P03: 'token is defined twice',
  P04: 'value does not parse as the expected type',
  P05: 'value is outside its range',
  P06: 'range is malformed',
  P07: 'token is both a value and a group',
  P08: 'src tag is missing or unknown',
  P09: 'placeholder is not filled in',
  R01: 'rule ID is malformed, out of range for its part, or duplicated',
  R02: 'rule needs one check tag and one src tag',
  R03: 'rule text is over 20 words',
  R04: 'rule depends on an adjective; give a number, token or identifier',
  R05: "Don't rule names no replacement",
  R06: 'spec, code and measure rules need an assert; eye rules must have none',
  R07: 'assertion does not parse',
  R08: 'assertion uses a function outside its check kind',
  R09: 'assertion names an unknown token',
  R10: 'file may not read that token (read direction)',
  R11: 'scope names an unknown scene',
  O01: 'observation ID is duplicated',
  O02: 'observation is never cited',
  X01: 'two rules carry the same assertion',
  X02: 'two rules contradict each other',
  X03: 'two rules constrain the same quantity',
  X04: 'code rules both require and forbid the same name',
  X05: 'spec assertion fails',
  A01: 'approved file still has `agent` sources',
  A02: 'approved file still has open questions',
  A03: 'rows are unchanged from the template example',
  E01: 'more than half of the rules need a reviewer',
  G01: 'generated tokens are stale; run compile',
  V01: 'variant is malformed or overrides an unknown token',
  V02: 'variant value has the wrong type',
  V03: 'variant value is outside the range of its token',
};

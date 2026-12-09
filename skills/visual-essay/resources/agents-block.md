<!-- visual-essay:start -->
## Visual essay rules

- design.md, aesthetics.md, motion.md and taste.md are the specification. Their rules override your defaults.
- Run `node __ESSAY__ stage` at the start of a session. Work in the stage it names.
- Read the rules that apply before you change code. Name the rule ID that each change serves.
- Never edit `src/tokens.js`, `src/tokens.css` or `src/variants.js`. Change a spec file, then run `node __ESSAY__ compile`.
- Every renderer is a layer passed to `createEssay`. A layer draws from `frame.p` and never reads the scroll position. Leave `src/essay.js` and `src/timeline.js` as they are.
- Run `node __ESSAY__ gate` before you report a task as done. In the refine and polish stages, a failing gate means the task is not done.
- After each change, run `node __ESSAY__ log "<change>" --rule <ID> --kept`, or the same with `--reverted`.
- Only the user sets `status: approved`. Show the diff before you edit an approved spec file.
- Tag every value you propose with src `agent`. The user confirms it or removes it.
<!-- visual-essay:end -->

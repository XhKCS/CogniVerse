import test from 'node:test';
import assert from 'node:assert/strict';
import {katexVersion, katexOptions, renderFormula} from '../../app/frontend/src/math/renderer.mjs';

test('shares exact pinned options with the frontend', () => {
  assert.equal(katexVersion, '0.19.1');
  assert.equal(katexOptions.trust, false);
  assert.equal(katexOptions.strict, 'error');
});
test('renders ordinary formulas and matrices', () => {
  assert.equal(renderFormula(String.raw`\sin x + \frac{1}{2}`).ok, true);
  assert.equal(renderFormula(String.raw`\begin{matrix}a&b\\c&d\end{matrix}`).ok, true);
});
test('classifies forbidden commands, undefined macros, bad syntax and empty expressions', () => {
  assert.equal(renderFormula(String.raw`\gdef\x{1}\x`).code, 'UNSAFE_MACRO');
  assert.equal(renderFormula(String.raw`\href{https://example.com}{x}`).code, 'UNSAFE_MACRO');
  assert.equal(renderFormula(String.raw`\unknown{x}`).code, 'UNSUPPORTED_MACRO');
  assert.equal(renderFormula('x_{').code, 'RENDER_SYNTAX');
  assert.equal(renderFormula('').code, 'INVALID_INPUT');
});

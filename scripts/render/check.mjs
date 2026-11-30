import {createInterface} from 'node:readline';
import {katexVersion, katexOptions, renderFormula} from '../../app/frontend/src/math/renderer.mjs';

if (process.argv[2] === '--version') {
  console.log(JSON.stringify({node: process.version, katex: katexVersion, options: katexOptions}));
} else {
  const lines = createInterface({input: process.stdin, crlfDelay: Infinity});
  for await (const line of lines) {
    const {sample_id, latex} = JSON.parse(line);
    const result = renderFormula(latex);
    console.log(JSON.stringify({sample_id, ok: result.ok, code: result.code ?? null}));
  }
}

import katex from 'katex';

export const katexVersion = katex.version;
export const katexOptions = Object.freeze({
  displayMode: true,
  throwOnError: true,
  trust: false,
  strict: 'error',
  maxExpand: 1000,
  maxSize: 20,
});

const restricted = new Set([
  'def', 'gdef', 'edef', 'xdef', 'let', 'futurelet', 'global',
  'newcommand', 'renewcommand', 'providecommand', 'includegraphics',
  'href', 'url', 'htmlClass', 'htmlId', 'htmlStyle', 'htmlData',
  'input', 'include', 'write', 'openin', 'openout', 'read',
]);

export function renderFormula(latex) {
  if (typeof latex !== 'string' || !latex.trim() || latex.length > 8192) {
    return {ok: false, code: 'INVALID_INPUT'};
  }
  for (const [token] of latex.matchAll(/\\[a-zA-Z]+|\\[^]/g)) {
    if (restricted.has(token.slice(1))) {
      return {ok: false, code: 'UNSAFE_MACRO'};
    }
  }
  try {
    return {ok: true, html: katex.renderToString(latex, {...katexOptions})};
  } catch (error) {
    if (!(error instanceof katex.ParseError)) throw error;
    return {
      ok: false,
      code: error.message.includes('Undefined control sequence')
        ? 'UNSUPPORTED_MACRO' : 'RENDER_SYNTAX',
    };
  }
}

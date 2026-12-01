export const katexVersion: string;
export const katexOptions: Readonly<Record<string, unknown>>;
export function renderFormula(
  latex: string,
): {ok: true; html: string} | {ok: false; code: string};

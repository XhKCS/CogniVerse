import {renderFormula} from '../math/renderer.mjs';

export default function FormulaPreview({
  latex,
  small,
}: {
  latex: string;
  small?: boolean;
}) {
  if (!latex.trim()) return <div className="formula-empty">尚无 LaTeX</div>;
  const result = renderFormula(latex);
  if (!result.ok) {
    return <div className="formula-error">KaTeX：{result.code}</div>;
  }
  return (
    <div
      className={`formula-preview ${small ? 'small' : ''}`}
      // KaTeX runs with trust:false and the renderer rejects unsafe macros.
      dangerouslySetInnerHTML={{__html: result.html}}
    />
  );
}

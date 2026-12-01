import DOMPurify from 'dompurify';
import hljs from 'highlight.js/lib/core';
import bash from 'highlight.js/lib/languages/bash';
import c from 'highlight.js/lib/languages/c';
import cpp from 'highlight.js/lib/languages/cpp';
import java from 'highlight.js/lib/languages/java';
import javascript from 'highlight.js/lib/languages/javascript';
import json from 'highlight.js/lib/languages/json';
import python from 'highlight.js/lib/languages/python';
import typescript from 'highlight.js/lib/languages/typescript';
import katex from 'katex';
import {marked} from 'marked';

hljs.registerLanguage('bash', bash);
hljs.registerLanguage('c', c);
hljs.registerLanguage('cpp', cpp);
hljs.registerLanguage('java', java);
hljs.registerLanguage('javascript', javascript);
hljs.registerLanguage('json', json);
hljs.registerLanguage('python', python);
hljs.registerLanguage('typescript', typescript);

const LANGUAGE_ALIASES: Record<string, string> = {
  js: 'javascript',
  jsx: 'javascript',
  ts: 'typescript',
  tsx: 'typescript',
  sh: 'bash',
  shell: 'bash',
  zsh: 'bash',
  'c++': 'cpp',
  cplusplus: 'cpp',
  py: 'python',
};
const AUTO_LANGUAGES = [
  'java',
  'python',
  'c',
  'cpp',
  'javascript',
  'typescript',
  'json',
  'bash',
];

interface MathToken {
  token: string;
  tex: string;
  display: boolean;
}

const MATH_PATTERN =
  /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|(?<!\\)\$([^$\n]+?)\$(?!\$)|\\\(([\s\S]+?)\\\)/g;

function escapeHtml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function renderMath(tex: string, display: boolean): string {
  if (!tex.trim()) {
    return '<span class="md-math-placeholder">公式块（待输入 LaTeX）</span>';
  }
  try {
    return katex.renderToString(tex.trim(), {
      displayMode: display,
      throwOnError: true,
      trust: false,
      strict: 'ignore',
      maxExpand: 1000,
      maxSize: 20,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return `<span class="md-math-error">KaTeX：${escapeHtml(message)}</span>`;
  }
}

function highlightCodeBlocks(root: HTMLElement): void {
  root.querySelectorAll<HTMLElement>('pre code').forEach((element) => {
    const source = element.textContent ?? '';
    if (!source.trim()) return;
    const match = /language-([^\s]+)/.exec(element.className);
    const raw = (match?.[1] ?? '').toLowerCase();
    const language = LANGUAGE_ALIASES[raw] ?? raw;
    try {
      const output =
        language && hljs.getLanguage(language)
          ? hljs.highlight(source, {language, ignoreIllegals: true}).value
          : hljs.highlightAuto(source, AUTO_LANGUAGES).value;
      element.innerHTML = output;
      element.classList.add('hljs');
      if (language) element.classList.add(`language-${language}`);
    } catch {
      // Highlighting is best effort; marked already escaped the code text.
    }
  });
}

function filterNoteImages(root: HTMLElement): void {
  root.querySelectorAll<HTMLImageElement>('img').forEach((image) => {
    const source = image.getAttribute('src') ?? '';
    if (!source.startsWith('/api/v1/images/') && !source.startsWith('data:image/')) {
      image.remove();
      return;
    }
    image.setAttribute('loading', 'lazy');
    image.setAttribute('decoding', 'async');
    image.setAttribute('referrerpolicy', 'no-referrer');
  });
}

function uniquePrefix(source: string, base: string): string {
  let prefix = base;
  while (source.includes(prefix)) prefix += 'X';
  return prefix;
}

/**
 * Extract math outside fenced/inline code, render Markdown to sanitized HTML,
 * then restore math as KaTeX. Raw HTML is sanitized; KaTeX is added afterwards
 * with trust=false so it cannot execute links or macros.
 */
export function renderMarkdown(source: string): string {
  const codePrefix = uniquePrefix(source, 'CVMARKDOWNCODE');
  const mathPrefix = uniquePrefix(source, 'CVMARKDOWNMATH');
  const code: string[] = [];
  let text = source.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, (match) => {
    code.push(match);
    return `${codePrefix}${code.length - 1}TOKEN`;
  });
  text = text.replace(/`[^`\n]+`/g, (match) => {
    code.push(match);
    return `${codePrefix}${code.length - 1}TOKEN`;
  });

  const math: MathToken[] = [];
  text = text.replace(
    MATH_PATTERN,
    (whole: string, block?: string, bracket?: string, inline?: string, paren?: string) => {
      const tex = block ?? bracket ?? inline ?? paren;
      if (tex === undefined) return whole;
      const display = block !== undefined || bracket !== undefined;
      const token = `${mathPrefix}${math.length}TOKEN`;
      math.push({token, tex, display});
      return token;
    },
  );
  code.forEach((value, index) => {
    text = text.replace(`${codePrefix}${index}TOKEN`, value);
  });

  const rendered = marked.parse(text, {gfm: true, breaks: false}) as string;
  const sanitized = DOMPurify.sanitize(rendered, {
    FORBID_TAGS: ['script', 'style', 'iframe', 'object', 'embed', 'form', 'input', 'textarea', 'button'],
    FORBID_ATTR: ['style', 'onerror', 'onclick', 'onload'],
  });

  const doc = new DOMParser().parseFromString(
    `<div id="cogniverse-markdown-root">${sanitized}</div>`,
    'text/html',
  );
  const root = doc.getElementById('cogniverse-markdown-root');
  if (!root) return sanitized;
  filterNoteImages(root);
  const walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode(node: Node) {
      const parent = (node as Text).parentElement;
      if (parent?.closest('code,pre')) return NodeFilter.FILTER_REJECT;
      return (node.nodeValue ?? '').includes(mathPrefix)
        ? NodeFilter.FILTER_ACCEPT
        : NodeFilter.FILTER_REJECT;
    },
  });
  const nodes: Text[] = [];
  while (walker.nextNode()) nodes.push(walker.currentNode as Text);
  const tokenPattern = new RegExp(`${mathPrefix}(\\d+)TOKEN`, 'g');
  for (const node of nodes) {
    const value = node.nodeValue ?? '';
    const fragment = doc.createDocumentFragment();
    let cursor = 0;
    let match: RegExpExecArray | null;
    tokenPattern.lastIndex = 0;
    while ((match = tokenPattern.exec(value)) !== null) {
      if (match.index > cursor) {
        fragment.appendChild(doc.createTextNode(value.slice(cursor, match.index)));
      }
      const token = math[Number(match[1])];
      if (token) {
        const span = doc.createElement('span');
        span.className = token.display ? 'md-math-block' : 'md-math-inline';
        span.innerHTML = renderMath(token.tex, token.display);
        fragment.appendChild(span);
      }
      cursor = match.index + match[0].length;
    }
    if (cursor < value.length) {
      fragment.appendChild(doc.createTextNode(value.slice(cursor)));
    }
    node.parentNode?.replaceChild(fragment, node);
  }
  highlightCodeBlocks(root);
  return root.innerHTML;
}

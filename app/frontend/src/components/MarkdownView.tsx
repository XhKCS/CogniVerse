import {useMemo} from 'react';
import {renderMarkdown} from '../markdown';

export default function MarkdownView({
  content,
  empty = '笔记还是空的。',
}: {
  content: string;
  empty?: string;
}) {
  const html = useMemo(() => renderMarkdown(content), [content]);
  if (!content.trim()) return <div className="md-empty">{empty}</div>;
  return <div className="markdown-body" dangerouslySetInnerHTML={{__html: html}} />;
}

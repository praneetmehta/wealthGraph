import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface ChatMarkdownContentProps {
  content: string;
  variant?: 'assistant' | 'preview';
}

/**
 * Renders assistant chat text as Markdown (lists, bold, code, tables).
 */
const ChatMarkdownContent: React.FC<ChatMarkdownContentProps> = ({
  content,
  variant = 'assistant',
}) => {
  const isPreview = variant === 'preview';

  return (
    <div
      className={`chat-markdown text-sm leading-relaxed break-words ${
        isPreview ? 'text-neutral-300' : 'text-neutral-100'
      }`}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => (
            <p className="mb-2 last:mb-0">{children}</p>
          ),
          strong: ({ children }) => (
            <strong className="font-semibold text-white">{children}</strong>
          ),
          em: ({ children }) => (
            <em className="italic text-neutral-200">{children}</em>
          ),
          ul: ({ children }) => (
            <ul className="mb-2 last:mb-0 ml-4 list-disc space-y-1">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="mb-2 last:mb-0 ml-4 list-decimal space-y-1">{children}</ol>
          ),
          li: ({ children }) => (
            <li className="pl-0.5">{children}</li>
          ),
          h1: ({ children }) => (
            <h1 className="text-base font-semibold text-white mb-2 mt-1">{children}</h1>
          ),
          h2: ({ children }) => (
            <h2 className="text-sm font-semibold text-white mb-2 mt-1">{children}</h2>
          ),
          h3: ({ children }) => (
            <h3 className="text-sm font-medium text-white mb-1.5 mt-1">{children}</h3>
          ),
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-violet-500/50 pl-3 my-2 text-neutral-400 italic">
              {children}
            </blockquote>
          ),
          code: ({ className, children }) => {
            const isBlock = className?.includes('language-');
            if (isBlock) {
              return (
                <code className="block text-xs font-mono text-emerald-200/90 whitespace-pre-wrap">
                  {children}
                </code>
              );
            }
            return (
              <code className="rounded px-1 py-0.5 text-[0.8125rem] font-mono bg-black/30 text-emerald-200/90">
                {children}
              </code>
            );
          },
          pre: ({ children }) => (
            <pre className="my-2 rounded-lg bg-black/40 border border-white/[0.06] p-2.5 overflow-x-auto">
              {children}
            </pre>
          ),
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="text-violet-300 underline underline-offset-2 hover:text-violet-200"
            >
              {children}
            </a>
          ),
          table: ({ children }) => (
            <div className="my-2 overflow-x-auto rounded-lg border border-white/[0.08]">
              <table className="min-w-full text-xs">{children}</table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="bg-white/[0.04] text-neutral-300">{children}</thead>
          ),
          th: ({ children }) => (
            <th className="px-2 py-1.5 text-left font-medium border-b border-white/[0.08]">
              {children}
            </th>
          ),
          td: ({ children }) => (
            <td className="px-2 py-1.5 border-b border-white/[0.04] text-neutral-200">
              {children}
            </td>
          ),
          hr: () => <hr className="my-3 border-white/[0.08]" />,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
};

export default ChatMarkdownContent;

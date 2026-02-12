import { User, Bot, AlertCircle, CheckCircle, Info } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneLight } from 'react-syntax-highlighter/dist/esm/styles/prism';
import clsx from 'clsx';

export default function Message({ message }) {
  const isUser = message.role === 'user';
  const isLoading = message.isLoading;
  const isError = message.isError;

  const getConfidenceColor = (confidence) => {
    switch (confidence) {
      case 'high':
        return 'text-green-700 bg-green-50 border border-green-200';
      case 'medium':
        return 'text-amber-700 bg-amber-50 border border-amber-200';
      case 'low':
        return 'text-red-700 bg-red-50 border border-red-200';
      default:
        return 'text-surface-500 bg-surface-50 border border-surface-200';
    }
  };

  const getSourceIcon = (source) => {
    switch (source) {
      case 'text':
        return '📄';
      case 'structured':
        return '📊';
      case 'mixed':
        return '📑';
      default:
        return '💡';
    }
  };

  return (
    <div
      className={clsx(
        'flex gap-3',
        isUser ? 'flex-row-reverse' : 'flex-row'
      )}
    >
      {/* Avatar */}
      <div
        className={clsx(
          'w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0',
          isUser ? 'bg-primary-600' : 'bg-surface-200'
        )}
      >
        {isUser ? (
          <User className="w-3.5 h-3.5 text-white" />
        ) : (
          <Bot className="w-3.5 h-3.5 text-surface-600" />
        )}
      </div>

      {/* Message content */}
      <div
        className={clsx(
          'max-w-[80%] rounded-xl px-4 py-2.5 text-sm',
          isUser
            ? 'bg-primary-600 text-white'
            : isError
            ? 'bg-red-50 border border-red-200'
            : 'bg-white border border-surface-200 shadow-sm'
        )}
      >
        {isLoading ? (
          <div className="flex items-center gap-2 text-surface-400">
            <div className="flex gap-1">
              <span className="w-1.5 h-1.5 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <span className="w-1.5 h-1.5 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <span className="w-1.5 h-1.5 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
            <span className="text-xs">Thinking...</span>
          </div>
        ) : isError ? (
          <div className="flex items-start gap-2 text-red-600">
            <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
            <span className="text-sm">{message.content}</span>
          </div>
        ) : (
          <div className="space-y-2">
            {/* Main content */}
            <div className={clsx(
              'markdown-content prose max-w-none prose-sm',
              isUser ? 'prose-p:text-white prose-headings:text-white' : 'prose-p:text-surface-700 prose-headings:text-surface-800'
            )}>
              <ReactMarkdown
                components={{
                  code({ node, inline, className, children, ...props }) {
                    const match = /language-(\w+)/.exec(className || '');
                    return !inline && match ? (
                      <SyntaxHighlighter
                        style={oneLight}
                        language={match[1]}
                        PreTag="div"
                        {...props}
                      >
                        {String(children).replace(/\n$/, '')}
                      </SyntaxHighlighter>
                    ) : (
                      <code className={className} {...props}>
                        {children}
                      </code>
                    );
                  },
                }}
              >
                {message.content}
              </ReactMarkdown>
            </div>

            {/* Metadata for assistant messages */}
            {!isUser && message.confidence && (
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-surface-100">
                {/* Confidence badge */}
                <span
                  className={clsx(
                    'inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium',
                    getConfidenceColor(message.confidence)
                  )}
                >
                  {message.confidence === 'high' ? (
                    <CheckCircle className="w-3 h-3" />
                  ) : (
                    <Info className="w-3 h-3" />
                  )}
                  {message.confidence}
                </span>

                {/* Source badge */}
                {message.source && (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-surface-50 text-surface-600 border border-surface-200">
                    {getSourceIcon(message.source)} {message.source}
                  </span>
                )}
              </div>
            )}

            {/* Sources */}
            {!isUser && message.sources && message.sources.length > 0 && (
              <div className="pt-2 border-t border-surface-100">
                <p className="text-xs text-surface-400 mb-1.5">Sources:</p>
                <div className="flex flex-wrap gap-1.5">
                  {message.sources.slice(0, 3).map((source, index) => (
                    <span
                      key={index}
                      className="text-xs bg-surface-50 text-surface-600 px-2 py-0.5 rounded border border-surface-200"
                      title={source.content?.slice(0, 200)}
                    >
                      {source.document_name || `Source ${index + 1}`}
                      {source.page_number && ` (p.${source.page_number})`}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

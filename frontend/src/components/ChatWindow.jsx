import { useState, useRef, useEffect } from 'react';
import { Send, Trash2, MessageCircle } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import useChat from '../hooks/useChat';
import Message from './Message';
import useChatStore from '../store/chatStore';

export default function ChatWindow() {
  const [input, setInput] = useState('');
  const { messages, isLoading, sendMessage, clearChat, selectedDocuments } = useChat();
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const query = input;
    setInput('');
    await sendMessage(query);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const suggestedQuestions = [
    "What is the main topic of this document?",
    "Summarize the key points",
    "What are the total sales figures?",
    "List all the important dates mentioned",
  ];

  return (
    <div className="flex flex-col h-full bg-white rounded-lg border border-surface-200 shadow-sm overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-surface-200">
        <div className="flex items-center gap-2">
          <MessageCircle className="w-4 h-4 text-primary-600" />
          <h2 className="text-sm font-semibold text-surface-800">Chat</h2>
          {selectedDocuments.length > 0 && (
            <span className="text-xs bg-primary-50 text-primary-600 px-2 py-0.5 rounded-full font-medium">
              {selectedDocuments.length} doc{selectedDocuments.length > 1 ? 's' : ''}
            </span>
          )}
        </div>
        <button
          onClick={clearChat}
          className="p-1.5 text-surface-400 hover:text-surface-600 hover:bg-surface-100 rounded-md transition-colors"
          title="Clear chat"
        >
          <Trash2 className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-surface-50/50">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center p-6">
            <div className="w-12 h-12 rounded-full bg-surface-100 flex items-center justify-center mb-3">
              <MessageCircle className="w-6 h-6 text-surface-400" />
            </div>
            <h3 className="text-sm font-medium text-surface-700 mb-1">
              Ask anything about your documents
            </h3>
            <p className="text-xs text-surface-400 mb-5 max-w-sm">
              Upload documents first, then ask questions here.
            </p>

            <div className="flex flex-wrap justify-center gap-2">
              {suggestedQuestions.map((question, index) => (
                <button
                  key={index}
                  onClick={() => setInput(question)}
                  className="px-3 py-1.5 text-xs bg-white text-surface-600 rounded-md border border-surface-200 hover:border-primary-300 hover:text-primary-600 transition-colors"
                >
                  {question}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <AnimatePresence>
            {messages.map((message, index) => (
              <motion.div
                key={message.id || index}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.15 }}
              >
                <Message message={message} />
              </motion.div>
            ))}
          </AnimatePresence>
        )}
        <div ref={messagesEndRef} />
      </div>

      <form onSubmit={handleSubmit} className="p-3 border-t border-surface-200 bg-white">
        <div className="flex items-end gap-2">
          <div className="flex-1 relative">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask a question..."
              rows={1}
              className="w-full px-3 py-2.5 bg-surface-50 border border-surface-200 rounded-lg text-surface-800 placeholder-surface-400 resize-none focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent text-sm"
              style={{ minHeight: '42px', maxHeight: '120px' }}
              disabled={isLoading}
            />
          </div>
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className="p-2.5 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </form>
    </div>
  );
}

import React, { useState, useRef, useEffect } from 'react';
import { Send, Sparkles, Bot, User, AlertCircle, Loader2 } from 'lucide-react';
import type { Message } from '../../types';

interface ChatAreaProps {
  messages: Message[];
  onSendMessage: (text: string) => void;
  isStreaming: boolean;
  hasGeminiKey: boolean;
  onOpenSettings: () => void;
  modelName: string;
}

export const ChatArea: React.FC<ChatAreaProps> = ({
  messages,
  onSendMessage,
  isStreaming,
  hasGeminiKey,
  onOpenSettings,
  modelName,
}) => {
  const [inputText, setInputText] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || isStreaming) return;
    onSendMessage(inputText);
    setInputText('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputText(e.target.value);
    e.target.style.height = 'auto';
    e.target.style.height = `${Math.min(e.target.scrollHeight, 180)}px`;
  };

  return (
    <div className="flex-1 flex flex-col h-screen bg-[#09090b] text-zinc-100">
      {/* Top Header Bar */}
      <header className="h-12 border-b border-[#27272a] px-6 flex items-center justify-between bg-[#121215]/50 backdrop-blur">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-zinc-400">Model:</span>
          <span className="text-xs font-mono font-medium text-blue-400 bg-blue-500/10 px-2 py-0.5 rounded border border-blue-500/20">
            {modelName}
          </span>
        </div>
        {!hasGeminiKey && (
          <button
            onClick={onOpenSettings}
            className="flex items-center gap-1.5 text-xs text-amber-400 bg-amber-500/10 hover:bg-amber-500/20 px-2.5 py-1 rounded border border-amber-500/30 transition-colors cursor-pointer"
          >
            <AlertCircle className="w-3.5 h-3.5" />
            Set Gemini API Key
          </button>
        )}
      </header>

      {/* Messages Scroll Area */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto select-none">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center shadow-xl shadow-blue-500/20 mb-4">
              <Sparkles className="w-6 h-6 text-white" />
            </div>
            <h2 className="text-xl font-semibold text-white tracking-tight mb-2">
              AgentDesk MCP Agent
            </h2>
            <p className="text-xs text-zinc-400 leading-relaxed mb-6">
              Connect local and remote MCP tools, inspect capabilities, and collaborate with Google Gemini through an interactive agentic interface.
            </p>
            <div className="grid grid-cols-2 gap-2.5 w-full text-left">
              <button
                onClick={() => onSendMessage('Explain how Model Context Protocol (MCP) works.')}
                className="p-3 rounded-lg bg-[#18181b] hover:bg-[#202024] border border-[#27272a] text-xs text-zinc-300 transition-colors text-left cursor-pointer"
              >
                <div className="font-medium text-zinc-200 mb-1">What is MCP?</div>
                <div className="text-[11px] text-zinc-500">Learn protocol architecture and clients</div>
              </button>
              <button
                onClick={() => onSendMessage('What MCP servers can I connect to AgentDesk?')}
                className="p-3 rounded-lg bg-[#18181b] hover:bg-[#202024] border border-[#27272a] text-xs text-zinc-300 transition-colors text-left cursor-pointer"
              >
                <div className="font-medium text-zinc-200 mb-1">Explore Integrations</div>
                <div className="text-[11px] text-zinc-500">Local stdio, Streamable HTTP & Pipedream</div>
              </button>
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 max-w-3xl mx-auto ${
                msg.role === 'user' ? 'justify-end' : 'justify-start'
              }`}
            >
              {msg.role !== 'user' && (
                <div className="w-7 h-7 rounded bg-blue-600/20 border border-blue-500/30 flex items-center justify-center shrink-0 mt-0.5">
                  <Bot className="w-4 h-4 text-blue-400" />
                </div>
              )}
              <div
                className={`rounded-xl px-4 py-3 text-xs leading-relaxed max-w-[85%] ${
                  msg.role === 'user'
                    ? 'bg-blue-600 text-white shadow-md shadow-blue-600/20'
                    : 'bg-[#18181b] border border-[#27272a] text-zinc-200'
                }`}
              >
                <div className="whitespace-pre-wrap break-words font-sans">
                  {msg.content}
                </div>
                {msg.isStreaming && (
                  <span className="inline-block w-1.5 h-3.5 bg-blue-400 animate-pulse ml-1 align-middle" />
                )}
              </div>
              {msg.role === 'user' && (
                <div className="w-7 h-7 rounded bg-zinc-800 border border-zinc-700 flex items-center justify-center shrink-0 mt-0.5">
                  <User className="w-4 h-4 text-zinc-300" />
                </div>
              )}
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Composer */}
      <div className="p-4 border-t border-[#27272a] bg-[#121215]/40 backdrop-blur">
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto relative">
          <textarea
            ref={textareaRef}
            rows={1}
            value={inputText}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            placeholder={
              hasGeminiKey
                ? 'Ask Gemini or execute MCP tools... (Enter to send, Shift+Enter for new line)'
                : 'Configure Gemini API Key in Settings to chat...'
            }
            className="w-full bg-[#18181b] border border-[#27272a] focus:border-blue-500/60 focus:ring-1 focus:ring-blue-500/60 rounded-xl px-4 py-3 pr-12 text-xs text-zinc-100 placeholder-zinc-500 outline-none resize-none transition-all"
          />
          <button
            type="submit"
            disabled={!inputText.trim() || isStreaming}
            className="absolute right-2.5 top-2.5 p-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:bg-zinc-800 disabled:text-zinc-600 text-white transition-all cursor-pointer disabled:cursor-not-allowed shadow-md shadow-blue-600/20"
          >
            {isStreaming ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Send className="w-3.5 h-3.5" />
            )}
          </button>
        </form>
      </div>
    </div>
  );
};

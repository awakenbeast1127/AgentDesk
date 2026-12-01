import React, { useState, useRef, useEffect } from 'react';
import {
  Send, Sparkles, Bot, User, AlertCircle, Square,
  CheckCircle2, XCircle, Clock3, ChevronDown, ChevronUp,
} from 'lucide-react';
import type { AgentToolEvent, Message } from '../../types';
import type { AgentActivityEvent, RoutingEvent, TaskPlan } from '../../services/websocket';

interface ChatAreaProps {
  messages: Message[];
  onSendMessage: (text: string) => void;
  onCancelTurn?: () => void;
  isStreaming: boolean;
  hasGeminiKey: boolean;
  onOpenSettings: () => void;
  modelName: string;
  systemNotice?: string | null;
  taskPlan?: TaskPlan | null;
  routingInfo?: RoutingEvent | null;
  agentActivities?: AgentActivityEvent[];
}

const ToolEventCard: React.FC<{ event: AgentToolEvent }> = ({ event }) => {
  const [expanded, setExpanded] = useState(false);
  const isStart = event.type === 'tool_start';
  const succeeded = event.success === true;


  return (
    <div className="my-2 overflow-hidden rounded-lg border border-[#34343b] bg-[#101014] text-xs">
      <button
        type="button"
        onClick={() => setExpanded((value) => !value)}
        className="flex w-full items-center gap-2 px-3 py-2.5 text-left hover:bg-white/[0.03]"
      >
        {isStart ? <Clock3 className="h-4 w-4 shrink-0 text-amber-400" />
          : succeeded ? <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            : <XCircle className="h-4 w-4 shrink-0 text-red-400" />}
        <span className="font-medium text-zinc-200">{event.tool_name}</span>
        <span className="text-zinc-500">· {event.server_name || 'MCP server'}</span>
        {event.agent_name && (
          <span className="rounded bg-violet-500/10 px-1.5 py-0.5 text-[10px] text-violet-300">
            {event.agent_name}
          </span>
        )}
        <span className={`ml-auto rounded px-2 py-0.5 text-[10px] ${isStart ? 'bg-amber-500/10 text-amber-300' : succeeded ? 'bg-emerald-500/10 text-emerald-300' : 'bg-red-500/10 text-red-300'}`}>
          {isStart ? 'Requested' : succeeded ? 'Completed' : 'Failed / not executed'}
        </span>
        {expanded ? <ChevronUp className="h-3.5 w-3.5 text-zinc-500" /> : <ChevronDown className="h-3.5 w-3.5 text-zinc-500" />}
      </button>
      {expanded && (
        <div className="space-y-2 border-t border-[#27272a] px-3 py-3">
          {event.arguments && (
            <div>
              <div className="mb-1 text-[10px] uppercase tracking-wide text-zinc-500">Arguments</div>
              <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded bg-black/30 p-2 text-[11px] text-zinc-300">{JSON.stringify(event.arguments, null, 2)}</pre>
            </div>
          )}
          {event.content && (
            <div>
              <div className="mb-1 text-[10px] uppercase tracking-wide text-zinc-500">Tool response</div>
              <pre className="max-h-48 overflow-auto whitespace-pre-wrap break-words rounded bg-black/30 p-2 text-[11px] text-zinc-300">{event.content}</pre>
            </div>
          )}
          {event.execution_id && <div className="break-all text-[10px] text-zinc-600">Execution ID: {event.execution_id}</div>}
        </div>
      )}
    </div>
  );
};

export const ChatArea: React.FC<ChatAreaProps> = ({
  messages, onSendMessage, onCancelTurn, isStreaming, hasGeminiKey, onOpenSettings, modelName, systemNotice, taskPlan, routingInfo, agentActivities = [],
}) => {
  const [inputText, setInputText] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!inputText.trim() || isStreaming) return;
    onSendMessage(inputText.trim());
    setInputText('');
    if (textareaRef.current) textareaRef.current.style.height = 'auto';
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      handleSubmit(event);
    }
  };

  const handleInput = (event: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputText(event.target.value);
    event.target.style.height = 'auto';
    event.target.style.height = `${Math.min(event.target.scrollHeight, 180)}px`;
  };

  return (
    <div className="flex h-screen flex-1 flex-col bg-[#09090b] text-zinc-100">
      <header className="flex h-12 items-center justify-between border-b border-[#27272a] bg-[#121215]/50 px-6 backdrop-blur">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-zinc-400">Model:</span>
          <span className="rounded border border-blue-500/20 bg-blue-500/10 px-2 py-0.5 font-mono text-xs font-medium text-blue-400">{modelName}</span>
          {routingInfo && (
            <span
              title={routingInfo.reason}
              className={`rounded border px-2 py-0.5 text-[10px] font-medium ${routingInfo.mode === 'multi' ? 'border-violet-400/25 bg-violet-400/10 text-violet-300' : 'border-cyan-400/25 bg-cyan-400/10 text-cyan-300'}`}
            >
              {routingInfo.mode === 'multi' ? `Multi-agent (${routingInfo.specialists.join(' → ') || 'supervisor'})` : 'Direct agent'}
            </span>
          )}
        </div>
        {!hasGeminiKey && (
          <button onClick={onOpenSettings} className="flex cursor-pointer items-center gap-1.5 rounded border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs text-amber-400 hover:bg-amber-500/20">
            <AlertCircle className="h-3.5 w-3.5" /> Set Gemini API Key
          </button>
        )}
      </header>

      <div className="flex-1 space-y-6 overflow-y-auto p-6">
        {systemNotice && <div className="mx-auto max-w-3xl rounded-lg border border-amber-500/20 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">{systemNotice}</div>}
        {agentActivities.length > 0 && (
          <section className="mx-auto max-w-3xl rounded-xl border border-violet-400/20 bg-violet-400/[0.035] p-4">
            <div className="mb-3 flex items-center justify-between">
              <div className="text-[10px] font-semibold uppercase tracking-[.16em] text-violet-300">Multi-agent activity</div>
              <span className="text-[10px] text-zinc-500">{agentActivities.length} agent events</span>
            </div>
            <ol className="space-y-2">
              {agentActivities.map((activity) => (
                <li key={`${activity.task_id}-${activity.agent}`} className="flex items-start gap-2 text-xs">
                  <span className={`mt-0.5 h-2 w-2 shrink-0 rounded-full ${activity.status === 'completed' ? 'bg-emerald-400' : activity.status === 'failed' ? 'bg-red-400' : 'animate-pulse bg-violet-400'}`} />
                  <div className="min-w-0 flex-1">
                    <div className="text-zinc-200">{activity.agent_name}</div>
                    <div className="mt-0.5 text-[11px] text-zinc-500">{activity.message || activity.status || 'Working'}</div>
                  </div>
                  <span className="text-[10px] uppercase text-zinc-500">{activity.status || 'running'}</span>
                </li>
              ))}
            </ol>
          </section>
        )}
        {taskPlan && (
          <section className="mx-auto max-w-3xl rounded-xl border border-cyan-400/20 bg-cyan-400/[0.04] p-4">
            <div className="mb-3 flex items-center justify-between">
              <div><div className="text-[10px] font-semibold uppercase tracking-[.16em] text-cyan-300">Active task plan</div>
                <div className="mt-1 text-xs text-zinc-200">{taskPlan.goal}</div></div>
              <span className="rounded-full bg-white/[0.06] px-2 py-1 text-[10px] text-zinc-400">{taskPlan.status}</span>
            </div>
            <ol className="space-y-2">
              {taskPlan.steps.map(step => (
                <li key={step.id} className="flex items-start gap-2 text-xs">
                  <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] ${step.status === 'completed' ? 'bg-emerald-400/15 text-emerald-300' : step.status === 'failed' ? 'bg-red-400/15 text-red-300' : step.status === 'in_progress' ? 'bg-cyan-400/15 text-cyan-300' : 'bg-white/[0.06] text-zinc-500'}`}>{step.step_number}</span>
                  <div className="min-w-0 flex-1"><div className="text-zinc-200">{step.title}</div><div className="mt-0.5 text-[11px] text-zinc-500">{step.description}</div></div>
                  <span className="text-[10px] text-zinc-500">{step.status.replace('_', ' ')}</span>
                </li>
              ))}
            </ol>
          </section>
        )}
        {messages.length === 0 ? (
          <div className="mx-auto flex h-full max-w-lg select-none flex-col items-center justify-center text-center">
            <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-tr from-blue-600 to-indigo-500 shadow-xl shadow-blue-500/20"><Sparkles className="h-6 w-6 text-white" /></div>
            <h2 className="mb-2 text-xl font-semibold tracking-tight text-white">AgentDesk MCP Agent</h2>
            <p className="mb-6 text-xs leading-relaxed text-zinc-400">Connect MCP servers, inspect capabilities, and collaborate with Gemini through an interactive agentic interface.</p>
            <div className="grid w-full grid-cols-2 gap-2.5 text-left">
              <button onClick={() => onSendMessage('Explain how Model Context Protocol (MCP) works.')} className="cursor-pointer rounded-lg border border-[#27272a] bg-[#18181b] p-3 text-left text-xs text-zinc-300 transition-colors hover:bg-[#202024]"><div className="mb-1 font-medium text-zinc-200">What is MCP?</div><div className="text-[11px] text-zinc-500">Learn protocol architecture and clients</div></button>
              <button onClick={() => onSendMessage('What MCP servers can I connect to AgentDesk?')} className="cursor-pointer rounded-lg border border-[#27272a] bg-[#18181b] p-3 text-left text-xs text-zinc-300 transition-colors hover:bg-[#202024]"><div className="mb-1 font-medium text-zinc-200">Explore Integrations</div><div className="text-[11px] text-zinc-500">Local stdio and remote MCP connections</div></button>
            </div>
          </div>
        ) : messages.map((message) => (
          <div key={message.id} className={`mx-auto flex max-w-3xl gap-3 ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            {message.role !== 'user' && <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded border border-blue-500/30 bg-blue-600/20"><Bot className="h-4 w-4 text-blue-400" /></div>}
            <div className={`max-w-[88%] min-w-0 rounded-xl px-4 py-3 text-xs leading-relaxed ${message.role === 'user' ? 'bg-blue-600 text-white shadow-md shadow-blue-600/20' : 'border border-[#27272a] bg-[#18181b] text-zinc-200'}`}>
              {message.tool_events?.map((toolEvent, index) => <ToolEventCard key={`${toolEvent.execution_id || toolEvent.tool_name}-${toolEvent.type}-${index}`} event={toolEvent} />)}
              {message.content && <div className="whitespace-pre-wrap break-words font-sans">{message.content}</div>}
              {message.isStreaming && <span className="ml-1 inline-block h-3.5 w-1.5 animate-pulse align-middle bg-blue-400" />}
            </div>
            {message.role === 'user' && <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded border border-zinc-700 bg-zinc-800"><User className="h-4 w-4 text-zinc-300" /></div>}
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      <div className="border-t border-[#27272a] bg-[#121215]/40 p-4 backdrop-blur">
        <form onSubmit={handleSubmit} className="relative mx-auto max-w-3xl">
          <textarea ref={textareaRef} rows={1} value={inputText} onChange={handleInput} onKeyDown={handleKeyDown} placeholder={hasGeminiKey ? 'Ask Gemini or execute MCP tools... (Enter to send, Shift+Enter for new line)' : 'Configure Gemini API Key in Settings to chat...'} className="w-full resize-none rounded-xl border border-[#27272a] bg-[#18181b] px-4 py-3 pr-12 text-xs text-zinc-100 outline-none transition-all placeholder:text-zinc-500 focus:border-blue-500/60 focus:ring-1 focus:ring-blue-500/60" />
          {isStreaming && onCancelTurn ? (
            <button
              type="button"
              onClick={onCancelTurn}
              title="Stop response"
              className="absolute right-2.5 top-2.5 cursor-pointer rounded-lg bg-rose-600 p-2 text-white shadow-md shadow-rose-600/20 transition-all hover:bg-rose-500"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
            </button>
          ) : (
            <button type="submit" disabled={!inputText.trim() || isStreaming} className="absolute right-2.5 top-2.5 cursor-pointer rounded-lg bg-blue-600 p-2 text-white shadow-md shadow-blue-600/20 transition-all hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-600">
              <Send className="h-3.5 w-3.5" />
            </button>
          )}
        </form>
      </div>
    </div>
  );
};

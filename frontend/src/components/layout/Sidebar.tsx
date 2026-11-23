import React from 'react';
import { 
  MessageSquare, 
  Server, 
  Wrench, 
  Activity, 
  Settings as SettingsIcon, 
  Plus, 
  Trash2, 
  Sparkles,
  ChevronRight
} from 'lucide-react';
import type { Conversation } from '../../types';

interface SidebarProps {
  currentTab: 'chat' | 'servers' | 'tools' | 'activity';
  setCurrentTab: (tab: 'chat' | 'servers' | 'tools' | 'activity') => void;
  conversations: Conversation[];
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onDeleteConversation: (id: string, e: React.MouseEvent) => void;
  onOpenSettings: () => void;
  hasGeminiKey: boolean;
  geminiModel: string;
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  setCurrentTab,
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onDeleteConversation,
  onOpenSettings,
  hasGeminiKey,
  geminiModel,
}) => {
  return (
    <aside className="w-64 bg-[#121215] border-r border-[#27272a] flex flex-col h-screen select-none">
      {/* Brand Header */}
      <div className="p-4 border-b border-[#27272a] flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center shadow-lg shadow-blue-500/20">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div>
            <span className="font-semibold text-sm tracking-tight text-white block">AgentDesk</span>
            <span className="text-[10px] text-zinc-400 block font-mono">MCP HOST</span>
          </div>
        </div>
      </div>

      {/* Primary Actions */}
      <div className="p-3">
        <button
          onClick={onNewChat}
          className="w-full flex items-center justify-between px-3 py-2 rounded-md bg-blue-600/10 hover:bg-blue-600/20 text-blue-400 hover:text-blue-300 text-xs font-medium border border-blue-500/20 transition-all cursor-pointer"
        >
          <span className="flex items-center gap-2">
            <Plus className="w-3.5 h-3.5" />
            New Chat
          </span>
          <span className="text-[10px] bg-blue-500/10 px-1.5 py-0.5 rounded text-blue-400 font-mono">Ctrl+N</span>
        </button>
      </div>

      {/* Navigation tabs */}
      <div className="px-3 py-1 space-y-1">
        <button
          onClick={() => setCurrentTab('chat')}
          className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors cursor-pointer ${
            currentTab === 'chat'
              ? 'bg-[#1e1e24] text-white'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-[#18181b]'
          }`}
        >
          <MessageSquare className="w-4 h-4 text-blue-400" />
          Chat
        </button>
        <button
          onClick={() => setCurrentTab('servers')}
          className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors cursor-pointer ${
            currentTab === 'servers'
              ? 'bg-[#1e1e24] text-white'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-[#18181b]'
          }`}
        >
          <Server className="w-4 h-4 text-emerald-400" />
          MCP Servers
        </button>
        <button
          onClick={() => setCurrentTab('tools')}
          className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors cursor-pointer ${
            currentTab === 'tools'
              ? 'bg-[#1e1e24] text-white'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-[#18181b]'
          }`}
        >
          <Wrench className="w-4 h-4 text-amber-400" />
          Tools
        </button>
        <button
          onClick={() => setCurrentTab('activity')}
          className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors cursor-pointer ${
            currentTab === 'activity'
              ? 'bg-[#1e1e24] text-white'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-[#18181b]'
          }`}
        >
          <Activity className="w-4 h-4 text-purple-400" />
          Activity
        </button>
      </div>

      {/* Conversation History */}
      <div className="flex-1 overflow-y-auto px-3 py-3 border-t border-[#27272a] mt-2">
        <div className="text-[11px] font-semibold text-zinc-500 uppercase tracking-wider px-2 mb-2">
          Conversations
        </div>
        <div className="space-y-1">
          {conversations.length === 0 ? (
            <div className="text-zinc-500 text-xs px-2 py-3 text-center italic">
              No previous chats
            </div>
          ) : (
            conversations.map((conv) => {
              const isActive = conv.id === activeConversationId;
              return (
                <div
                  key={conv.id}
                  onClick={() => {
                    setCurrentTab('chat');
                    onSelectConversation(conv.id);
                  }}
                  className={`group flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs cursor-pointer transition-all ${
                    isActive
                      ? 'bg-[#27272a] text-white font-medium'
                      : 'text-zinc-400 hover:text-zinc-200 hover:bg-[#18181b]'
                  }`}
                >
                  <span className="truncate pr-2">{conv.title || 'Untitled Chat'}</span>
                  <button
                    onClick={(e) => onDeleteConversation(conv.id, e)}
                    className="opacity-0 group-hover:opacity-100 hover:text-red-400 text-zinc-500 p-1 rounded transition-opacity"
                    title="Delete chat"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Model & Settings Footer */}
      <div className="p-3 border-t border-[#27272a] bg-[#0c0c0e]">
        <div className="flex items-center justify-between mb-2 px-1">
          <div className="flex items-center gap-1.5">
            <span className={`w-2 h-2 rounded-full ${hasGeminiKey ? 'bg-emerald-500' : 'bg-amber-500 animate-pulse'}`} />
            <span className="text-[11px] font-mono text-zinc-400 truncate max-w-[120px]">{geminiModel}</span>
          </div>
          <span className="text-[10px] text-zinc-500 uppercase">
            {hasGeminiKey ? 'Ready' : 'No Key'}
          </span>
        </div>
        <button
          onClick={onOpenSettings}
          className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs text-zinc-400 hover:text-zinc-200 hover:bg-[#18181b] transition-colors cursor-pointer"
        >
          <span className="flex items-center gap-2">
            <SettingsIcon className="w-3.5 h-3.5" />
            Settings
          </span>
          <ChevronRight className="w-3 h-3 text-zinc-500" />
        </button>
      </div>
    </aside>
  );
};

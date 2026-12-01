import React from 'react';
import {
  Activity, Boxes, Brain, CheckCircle2, ChevronRight, Command,
  LayoutDashboard, MessageSquare, Plus, Settings as SettingsIcon,
  ShieldCheck, Trash2, Wrench,
} from 'lucide-react';
import type { Conversation } from '../../types';

export type AppTab =
  | 'overview' | 'chat' | 'servers' | 'tools'
  | 'approvals' | 'activity' | 'memory';

interface Props {
  currentTab: AppTab;
  setCurrentTab: (tab: AppTab) => void;
  conversations: Conversation[];
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onDeleteConversation: (id: string, e: React.MouseEvent) => void;
  onOpenSettings: () => void;
  hasGeminiKey: boolean;
  geminiModel: string;
  pendingApproval: boolean;
}

const items = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'chat', label: 'Agent workspace', icon: MessageSquare },
  { id: 'servers', label: 'MCP control center', icon: Boxes },
  { id: 'tools', label: 'Tool registry', icon: Wrench },
  { id: 'approvals', label: 'Approvals', icon: ShieldCheck },
  { id: 'activity', label: 'Activity & audit', icon: Activity },
  { id: 'memory', label: 'Persistent memory', icon: Brain },
] as const;

export const Sidebar: React.FC<Props> = (p) => (
  <aside className="agent-sidebar flex h-screen min-h-0 w-[258px] shrink-0 flex-col overflow-hidden border-r border-white/[0.07] bg-[#0d1119]">
    <div className="flex h-[76px] shrink-0 items-center gap-3 border-b border-white/[0.07] px-5">
      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-blue-600">
        <Command className="h-5 w-5 text-white" />
      </div>
      <div>
        <div className="text-[15px] font-bold text-white">AgentDesk</div>
        <div className="text-[9px] font-semibold tracking-[.2em] text-cyan-400">MCP AGENT PLATFORM</div>
      </div>
    </div>

    <div className="shrink-0 p-4">
      <button onClick={p.onNewChat} className="flex w-full items-center justify-center gap-2 rounded-xl border border-cyan-400/20 bg-cyan-400/[0.09] px-3 py-3 text-xs font-semibold text-cyan-200 transition-colors hover:bg-cyan-400/[0.15]">
        <Plus className="h-4 w-4" /> Start a new session
      </button>
    </div>

    <nav className="shrink-0 space-y-1 px-3">
      {items.map(({ id, label, icon: Icon }) => (
        <button key={id} onClick={() => p.setCurrentTab(id)} className={`group flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-[11px] font-medium transition-colors ${p.currentTab === id ? 'bg-cyan-400/[0.11] text-cyan-100 ring-1 ring-inset ring-cyan-300/15' : 'text-zinc-400 hover:bg-white/[0.04] hover:text-white'}`}>
          <Icon className="h-4 w-4 shrink-0" />
          <span className="flex-1">{label}</span>
          {id === 'approvals' && p.pendingApproval && <i className="h-2 w-2 rounded-full bg-amber-400" />}
          {p.currentTab === id && <ChevronRight className="h-3 w-3" />}
        </button>
      ))}
    </nav>

    <div className="mt-5 flex min-h-0 flex-1 flex-col overflow-hidden border-t border-white/[0.06] px-3 py-4">
      <div className="mb-3 shrink-0 px-2 text-[9px] font-bold uppercase tracking-[.18em] text-zinc-600">Recent sessions</div>
      <div className="min-h-0 flex-1 space-y-1 overflow-y-auto overscroll-contain pr-1">
        {p.conversations.slice(0, 30).map((c) => (
          <div key={c.id} onClick={() => { p.setCurrentTab('chat'); p.onSelectConversation(c.id); }} className={`group flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-2 text-[10px] transition-colors ${p.activeConversationId === c.id ? 'bg-white/[0.07] text-white' : 'text-zinc-500 hover:bg-white/[0.04]'}`}>
            <MessageSquare className="h-3 w-3 shrink-0" />
            <span className="min-w-0 flex-1 truncate">{c.title || 'Untitled session'}</span>
            <button onClick={(e) => { e.stopPropagation(); p.onDeleteConversation(c.id, e); }} className="shrink-0 opacity-0 transition-opacity hover:text-red-400 group-hover:opacity-100" title="Delete session">
              <Trash2 className="h-3 w-3" />
            </button>
          </div>
        ))}
        {p.conversations.length === 0 && <div className="px-2 py-3 text-[10px] text-zinc-600">No recent sessions</div>}
      </div>
    </div>

    <div className="shrink-0 border-t border-white/[0.07] bg-[#0d1119] p-4">
      <div className="mb-3 flex items-center gap-2 rounded-lg bg-white/[0.035] p-3">
        <span className={`h-2 w-2 shrink-0 rounded-full ${p.hasGeminiKey ? 'bg-emerald-400' : 'bg-amber-400'}`} />
        <div className="min-w-0 flex-1">
          <div className="text-[10px] text-zinc-300">{p.hasGeminiKey ? 'Model connected' : 'Model setup required'}</div>
          <div className="truncate text-[9px] text-zinc-600">{p.geminiModel}</div>
        </div>
        {p.hasGeminiKey && <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-500" />}
      </div>
      <button onClick={p.onOpenSettings} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[11px] text-zinc-400 transition-colors hover:bg-white/[0.05] hover:text-white">
        <SettingsIcon className="h-4 w-4" /> Settings
      </button>
    </div>
  </aside>
);

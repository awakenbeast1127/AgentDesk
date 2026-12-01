import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Sidebar, type AppTab } from './components/layout/Sidebar';
import { ChatArea } from './components/chat/ChatArea';
import { ServersView } from './components/servers/ServersView';
import { ToolsView } from './components/tools/ToolsView';
import { ActivityView } from './components/activity/ActivityView';
import { OverviewView } from './components/overview/OverviewView';
import { ApprovalCenter } from './components/approvals/ApprovalCenter';
import { SettingsModal } from './components/settings/SettingsModal';
import { MemoryView } from './components/memory/MemoryView';
import {
  fetchConversations, createConversation, fetchConversation, deleteConversation,
  fetchSettings, updateSettings,
} from './services/api';
import { ChatWebSocketClient, type ApprovalRequest, type TaskPlan, type AgentActivityEvent, type RoutingEvent } from './services/websocket';
import type { AgentToolEvent, Conversation, Message, SettingsData } from './types';


export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<AppTab>('overview');
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [currentPlan, setCurrentPlan] = useState<TaskPlan | null>(null);
  const [routingInfo, setRoutingInfo] = useState<RoutingEvent | null>(null);
  const [agentActivities, setAgentActivities] = useState<AgentActivityEvent[]>([]);
  const [pendingApproval, setPendingApproval] = useState<ApprovalRequest | null>(null);
  const [approvalBusy, setApprovalBusy] = useState(false);
  const [systemNotice, setSystemNotice] = useState<string | null>(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [settings, setSettings] = useState<SettingsData>({
    has_gemini_key: false, gemini_model: 'gemini-3.8-flash',
    has_pipedream_id: false, has_pipedream_secret: false,
    pipedream_project_id: '', pipedream_environment: 'development',
  });
  const wsClientRef = useRef<ChatWebSocketClient | null>(null);

  const selectConversation = useCallback(async (id: string) => {
    setActiveConversationId(id); setPendingApproval(null); setCurrentPlan(null); setRoutingInfo(null); setAgentActivities([]); setSystemNotice(null);
    try { const conversation = await fetchConversation(id); setMessages(conversation.messages || []); }
    catch (error) { console.error('Error fetching conversation:', error); }
  }, []);

  const refreshConversations = useCallback(async () => {
    try {
      const list = await fetchConversations();
      setConversations(list);
      return list;
    } catch (error) {
      console.error('Error loading conversations:', error);
      return [];
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchSettings()
      .then((data) => { if (active) setSettings(data); })
      .catch((error) => console.error('Error loading settings:', error));
    fetchConversations()
      .then((list) => {
        if (!active) return;
        setConversations(list);
        if (list.length > 0) void selectConversation(list[0].id);
      })
      .catch((error) => console.error('Error loading conversations:', error));
    return () => {
      active = false;
      wsClientRef.current?.destroy();
    };
  }, [selectConversation]);

  const appendToolEvent = useCallback((event: AgentToolEvent) => {
    if (!event.message_id) return;
    if (event.type === 'tool_result') setSystemNotice(null);
    setMessages((previous) => previous.map((message) => {
      if (message.id !== event.message_id) return message;
      const existing = message.tool_events || [];
      if (event.type === 'tool_result') {
        for (let index = existing.length - 1; index >= 0; index -= 1) {
          if (existing[index].type === 'tool_start' && existing[index].tool_name === event.tool_name) {
            const updated = [...existing]; updated[index] = { ...existing[index], ...event };
            return { ...message, tool_events: updated };
          }
        }
      }
      return { ...message, tool_events: [...existing, event] };
    }));
  }, []);

  useEffect(() => {
    if (!activeConversationId) {
      wsClientRef.current?.destroy(); wsClientRef.current = null; return;
    }
    wsClientRef.current?.destroy();
    wsClientRef.current = new ChatWebSocketClient(activeConversationId, {
      onStart: (data) => {
        setIsStreaming(true); setSystemNotice(null); setCurrentPlan(null); setRoutingInfo(null); setAgentActivities([]);
        setMessages((previous) => [...previous, {
          id: data.message_id, conversation_id: activeConversationId, role: 'assistant',
          content: '', created_at: new Date().toISOString(), isStreaming: true, tool_events: [],
        }]);
      },
      onRouting: (data) => setRoutingInfo(data),
      onChunk: (data) => setMessages((previous) => previous.map((message) =>
        message.id === data.message_id ? { ...message, content: message.content + data.content } : message)),
      onToolStart: appendToolEvent,
      onToolResult: appendToolEvent,
      onDone: (data) => {
        setIsStreaming(false);
        setMessages((previous) => previous.map((message) =>
          message.id === data.message_id ? { ...message, content: data.content, isStreaming: false } : message));
        void refreshConversations();
      },
      onError: (data) => {
        setIsStreaming(false);
        const message = data.retryable
          ? `Temporary Gemini service issue (${data.code || 'provider unavailable'}). ${data.error}`
          : data.error;
        setMessages((previous) => {
          if (data.message_id && previous.some((item) => item.id === data.message_id))
            return previous.map((item) => item.id === data.message_id
              ? { ...item, content: `⚠️ ${message}`, isStreaming: false } : item);
          return [...previous, { id: data.message_id || `err-${Date.now()}`,
            conversation_id: activeConversationId, role: 'assistant', content: `⚠️ ${message}`,
            created_at: new Date().toISOString(), isStreaming: false }];
        });
      },
      onTaskPlan: (plan) => setCurrentPlan(plan),
      onAgentEvent: (event) => setAgentActivities((previous) => [...previous.filter((item) => !(item.task_id === event.task_id && item.agent === event.agent)), event]),
      onApprovalRequired: (data) => {
        setSystemNotice(null); setPendingApproval(data); // Keep the user in Agent Workspace; approval is shown inline.
      },
      onApprovalExpired: (data) => {
        setPendingApproval((current) => current?.execution_id === data.execution_id ? null : current);
        setSystemNotice('The tool approval request expired. The tool was not executed.');
      },
      onNotice: (data) => setSystemNotice(data.message),
    });
    return () => wsClientRef.current?.destroy();
  }, [activeConversationId, appendToolEvent, refreshConversations]);

  const handleNewChat = async () => {
    try {
      const conversation = await createConversation('New Chat');
      setConversations((previous) => [conversation, ...previous]);
      setActiveConversationId(conversation.id); setMessages([]); setPendingApproval(null); setCurrentPlan(null); setRoutingInfo(null); setAgentActivities([]);
      setSystemNotice(null); setCurrentTab('chat');
    } catch (error) { console.error('Error creating conversation:', error); }
  };

  const handleDeleteConversation = async (id: string, event: React.MouseEvent) => {
    event.stopPropagation();
    try {
      await deleteConversation(id);
      const remaining = conversations.filter((item) => item.id !== id);
      setConversations(remaining);
      if (activeConversationId === id) {
        if (remaining.length) void selectConversation(remaining[0].id);
        else { setActiveConversationId(null); setMessages([]); }
      }
    } catch (error) { console.error('Error deleting conversation:', error); }
  };

  const handleSendMessage = async (text: string) => {
    let id = activeConversationId;
    if (!id) {
      try {
        const conversation = await createConversation('New Chat');
        id = conversation.id; setConversations((previous) => [conversation, ...previous]);
        setActiveConversationId(id); setMessages([]);
      } catch { setSystemNotice('Could not create a conversation. Please try again.'); return; }
    }
    setCurrentTab('chat');
    setMessages((previous) => [...previous, {
      id: `user-${Date.now()}`, conversation_id: id as string, role: 'user',
      content: text, created_at: new Date().toISOString(),
    }]);
    const sendWhenConnected = (attempt = 0) => {
      if (wsClientRef.current?.sendMessage(text)) return;
      if (attempt >= 15) { setSystemNotice('Chat connection is not ready. Please retry your message.'); return; }
      window.setTimeout(() => sendWhenConnected(attempt + 1), 200);
    };
    sendWhenConnected();
  };

  const handleApprovalDecision = (decision: 'approve' | 'reject') => {
    if (!pendingApproval) return;
    setApprovalBusy(true);
    const sent = wsClientRef.current?.respondToApproval(pendingApproval.execution_id, decision) ?? false;
    setApprovalBusy(false);
    if (!sent) { setSystemNotice('Could not send the decision. Reconnect to the conversation and try again.'); return; }
    setPendingApproval(null);
    setSystemNotice(decision === 'approve'
      ? 'Approval submitted. AgentDesk is executing the tool.'
      : 'Tool call rejected. It will not be executed.');
  };

  const handleCancelTurn = () => {
    wsClientRef.current?.cancelTurn();
  };

  const handleSaveSettings = async (data: any) => setSettings(await updateSettings(data));

  return (
    <div className="agent-shell flex h-screen w-screen overflow-hidden bg-[#090b10] text-zinc-100">
      <Sidebar currentTab={currentTab} setCurrentTab={setCurrentTab}
        conversations={conversations} activeConversationId={activeConversationId}
        onSelectConversation={selectConversation} onNewChat={handleNewChat}
        onDeleteConversation={handleDeleteConversation}
        onOpenSettings={() => setIsSettingsOpen(true)}
        hasGeminiKey={settings.has_gemini_key} geminiModel={settings.gemini_model}
        pendingApproval={!!pendingApproval} />
      <main className="min-w-0 flex-1 overflow-hidden">
        {currentTab === 'overview' && <OverviewView onNavigate={setCurrentTab}
          hasGeminiKey={settings.has_gemini_key} modelName={settings.gemini_model}
          onOpenSettings={() => setIsSettingsOpen(true)} />}
        {currentTab === 'chat' && <ChatArea messages={messages} onSendMessage={handleSendMessage}
          onCancelTurn={handleCancelTurn} isStreaming={isStreaming} hasGeminiKey={settings.has_gemini_key}
          onOpenSettings={() => setIsSettingsOpen(true)} modelName={settings.gemini_model}
          systemNotice={systemNotice} taskPlan={currentPlan} routingInfo={routingInfo} agentActivities={agentActivities} />}
        {currentTab === 'servers' && <ServersView onOpenSettings={() => setIsSettingsOpen(true)} />}
        {currentTab === 'tools' && <ToolsView />}
        {currentTab === 'approvals' && <ApprovalCenter request={pendingApproval}
          busy={approvalBusy} onDecision={handleApprovalDecision}
          onGoToChat={() => setCurrentTab('chat')} />}
        {currentTab === 'activity' && <ActivityView />}
        {currentTab === 'memory' && <MemoryView />}
      </main>
      {pendingApproval && (
        <div className="fixed bottom-5 right-5 z-[100] w-[min(440px,calc(100vw-2rem))] rounded-2xl border border-amber-300/25 bg-[#151923] shadow-2xl shadow-black/50">
          <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-4">
            <div>
              <p className="text-xs font-semibold text-amber-200">Approval required</p>
              <p className="mt-1 text-[10px] text-zinc-500">Review the exact server and tool before execution.</p>
            </div>
            <span className="rounded-full bg-amber-300/10 px-2 py-1 text-[9px] uppercase tracking-wider text-amber-200">Pending</span>
          </div>
          <div className="space-y-3 p-5">
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-black/20 p-3">
                <p className="text-[9px] uppercase text-zinc-600">Tool</p>
                <p className="mt-1 truncate text-xs font-semibold text-white">{pendingApproval.tool_name}</p>
              </div>
              <div className="rounded-lg bg-black/20 p-3">
                <p className="text-[9px] uppercase text-zinc-600">Selected server</p>
                <p className="mt-1 truncate text-xs font-semibold text-white">{pendingApproval.server_name}</p>
              </div>
            </div>
            <pre className="max-h-36 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-[#090c12] p-3 text-[10px] leading-5 text-cyan-100">{JSON.stringify(pendingApproval.arguments, null, 2)}</pre>
            <div className="flex justify-end gap-2">
              <button disabled={approvalBusy} onClick={() => handleApprovalDecision('reject')} className="rounded-lg border border-rose-300/20 px-4 py-2 text-[10px] text-rose-200 disabled:opacity-50">Reject</button>
              <button disabled={approvalBusy} onClick={() => handleApprovalDecision('approve')} className="rounded-lg bg-emerald-300 px-4 py-2 text-[10px] font-bold text-emerald-950 disabled:opacity-50">Approve & execute</button>
            </div>
          </div>
        </div>
      )}
      <SettingsModal isOpen={isSettingsOpen} onClose={() => setIsSettingsOpen(false)}
        settings={settings} onSave={handleSaveSettings} />
    </div>
  );
};
export default App;

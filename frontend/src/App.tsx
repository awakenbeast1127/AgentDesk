import React, { useState, useEffect, useRef } from 'react';
import { Sidebar } from './components/layout/Sidebar';
import { ChatArea } from './components/chat/ChatArea';
import { ServersView } from './components/servers/ServersView';
import { ToolsView } from './components/tools/ToolsView';
import { ActivityView } from './components/activity/ActivityView';
import { SettingsModal } from './components/settings/SettingsModal';
import {
  fetchConversations,
  createConversation,
  fetchConversation,
  deleteConversation,
  fetchSettings,
  updateSettings,
} from './services/api';
import { ChatWebSocketClient, type ApprovalRequest } from './services/websocket';
import type { AgentToolEvent, Conversation, Message, SettingsData } from './types';

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<'chat' | 'servers' | 'tools' | 'activity'>('chat');
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [pendingApproval, setPendingApproval] = useState<ApprovalRequest | null>(null);
  const [approvalBusy, setApprovalBusy] = useState(false);
  const [systemNotice, setSystemNotice] = useState<string | null>(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [settings, setSettings] = useState<SettingsData>({
    has_gemini_key: false,
    gemini_model: 'gemini-3.8-flash',
    has_pipedream_id: false,
    has_pipedream_secret: false,
    pipedream_project_id: '',
    pipedream_environment: 'development',
  });

  const wsClientRef = useRef<ChatWebSocketClient | null>(null);

  useEffect(() => {
    void loadSettings();
    void loadConversations();
    return () => wsClientRef.current?.destroy();
  }, []);

  const loadSettings = async () => {
    try {
      setSettings(await fetchSettings());
    } catch (error) {
      console.error('Error loading settings:', error);
    }
  };

  const loadConversations = async () => {
    try {
      const list = await fetchConversations();
      setConversations(list);
      if (list.length > 0 && !activeConversationId) void selectConversation(list[0].id);
    } catch (error) {
      console.error('Error loading conversations:', error);
    }
  };

  const appendToolEvent = (event: AgentToolEvent) => {
    if (!event.message_id) return;
    if (event.type === 'tool_result') setSystemNotice(null);
    setMessages((previous) => previous.map((message) => {
      if (message.id !== event.message_id) return message;
      const existing = message.tool_events || [];
      // A result replaces the corresponding start card, keeping one compact lifecycle card.
      if (event.type === 'tool_result') {
        let matchIndex = -1;
        for (let index = existing.length - 1; index >= 0; index -= 1) {
          if (existing[index].type === 'tool_start' && existing[index].tool_name === event.tool_name) {
            matchIndex = index;
            break;
          }
        }
        if (matchIndex >= 0) {
          const updated = [...existing];
          updated[matchIndex] = { ...existing[matchIndex], ...event };
          return { ...message, tool_events: updated };
        }
      }
      return { ...message, tool_events: [...existing, event] };
    }));
  };

  useEffect(() => {
    if (!activeConversationId) {
      wsClientRef.current?.destroy();
      wsClientRef.current = null;
      return;
    }

    wsClientRef.current?.destroy();
    wsClientRef.current = new ChatWebSocketClient(activeConversationId, {
      onStart: (data) => {
        setIsStreaming(true);
        setSystemNotice(null);
        setMessages((previous) => [
          ...previous,
          {
            id: data.message_id,
            conversation_id: activeConversationId,
            role: 'assistant',
            content: '',
            created_at: new Date().toISOString(),
            isStreaming: true,
            tool_events: [],
          },
        ]);
      },
      onChunk: (data) => {
        setMessages((previous) => previous.map((message) =>
          message.id === data.message_id
            ? { ...message, content: message.content + data.content }
            : message,
        ));
      },
      onToolStart: appendToolEvent,
      onToolResult: appendToolEvent,
      onDone: (data) => {
        setIsStreaming(false);
        setMessages((previous) => previous.map((message) =>
          message.id === data.message_id
            ? { ...message, content: data.content, isStreaming: false }
            : message,
        ));
        void loadConversations();
      },
      onError: (data) => {
        setIsStreaming(false);
        const friendlyMessage = data.retryable
          ? `Temporary Gemini service issue (${data.code || 'provider unavailable'}). ${data.error}`
          : data.error;
        setMessages((previous) => {
          const exists = data.message_id && previous.some((message) => message.id === data.message_id);
          if (exists) {
            return previous.map((message) => message.id === data.message_id
              ? { ...message, content: `⚠️ ${friendlyMessage}`, isStreaming: false }
              : message,
            );
          }
          return [...previous, {
            id: data.message_id || `err-${Date.now()}`,
            conversation_id: activeConversationId,
            role: 'assistant',
            content: `⚠️ ${friendlyMessage}`,
            created_at: new Date().toISOString(),
            isStreaming: false,
          }];
        });
      },
      onApprovalRequired: (data) => {
        setSystemNotice(null);
        setPendingApproval(data);
        setCurrentTab('chat');
      },
      onApprovalExpired: (data) => {
        setPendingApproval((current) => current?.execution_id === data.execution_id ? null : current);
        setSystemNotice('The tool approval request expired. The tool was not executed.');
      },
      onNotice: (data) => setSystemNotice(data.message),
    });

    return () => wsClientRef.current?.destroy();
  }, [activeConversationId]);

  const selectConversation = async (id: string) => {
    setActiveConversationId(id);
    setPendingApproval(null);
    setSystemNotice(null);
    try {
      const conversation = await fetchConversation(id);
      setMessages(conversation.messages || []);
    } catch (error) {
      console.error('Error fetching conversation:', error);
    }
  };

  const handleNewChat = async () => {
    try {
      const newConversation = await createConversation('New Chat');
      setConversations((previous) => [newConversation, ...previous]);
      setActiveConversationId(newConversation.id);
      setMessages([]);
      setPendingApproval(null);
      setSystemNotice(null);
      setCurrentTab('chat');
    } catch (error) {
      console.error('Error creating conversation:', error);
    }
  };

  const handleDeleteConversation = async (id: string, event: React.MouseEvent) => {
    event.stopPropagation();
    try {
      await deleteConversation(id);
      const remaining = conversations.filter((conversation) => conversation.id !== id);
      setConversations(remaining);
      if (activeConversationId === id) {
        if (remaining.length > 0) void selectConversation(remaining[0].id);
        else {
          setActiveConversationId(null);
          setMessages([]);
        }
      }
    } catch (error) {
      console.error('Error deleting conversation:', error);
    }
  };

  const handleSendMessage = async (text: string) => {
    let conversationId = activeConversationId;
    if (!conversationId) {
      try {
        const newConversation = await createConversation('New Chat');
        conversationId = newConversation.id;
        setConversations((previous) => [newConversation, ...previous]);
        setActiveConversationId(conversationId);
        setMessages([]);
      } catch (error) {
        console.error('Could not create a conversation:', error);
        setSystemNotice('Could not create a conversation. Please try again.');
        return;
      }
    }

    setCurrentTab('chat');
    setMessages((previous) => [...previous, {
      id: `user-${Date.now()}`,
      conversation_id: conversationId as string,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    }]);

    // A newly selected conversation needs a moment for its WebSocket effect to connect.
    const sendWhenConnected = (attempt = 0) => {
      const client = wsClientRef.current;
      if (client?.sendMessage(text)) return;
      if (attempt >= 10) {
        setSystemNotice('The chat connection is not ready. Please retry your message.');
        setIsStreaming(false);
        return;
      }
      window.setTimeout(() => sendWhenConnected(attempt + 1), 200);
    };
    sendWhenConnected();
  };

  const handleApprovalDecision = (decision: 'approve' | 'reject') => {
    if (!pendingApproval) return;
    setApprovalBusy(true);
    const sent = wsClientRef.current?.respondToApproval(pendingApproval.execution_id, decision) ?? false;
    setApprovalBusy(false);
    if (!sent) {
      setSystemNotice('Could not send the approval decision because the chat connection is unavailable. Reconnect and try again.');
      return;
    }
    setPendingApproval(null);
    setSystemNotice(decision === 'approve' ? 'Approval submitted. AgentDesk is executing the tool.' : 'Tool call rejected. It will not be executed.');
  };

  const handleSaveSettings = async (data: any) => {
    const updated = await updateSettings(data);
    setSettings(updated);
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#09090b] font-sans">
      <Sidebar
        currentTab={currentTab}
        setCurrentTab={setCurrentTab}
        conversations={conversations}
        activeConversationId={activeConversationId}
        onSelectConversation={selectConversation}
        onNewChat={handleNewChat}
        onDeleteConversation={handleDeleteConversation}
        onOpenSettings={() => setIsSettingsOpen(true)}
        hasGeminiKey={settings.has_gemini_key}
        geminiModel={settings.gemini_model}
      />

      <main className="flex h-screen flex-1 flex-col overflow-hidden">
        {currentTab === 'chat' && (
          <ChatArea
            messages={messages}
            onSendMessage={handleSendMessage}
            isStreaming={isStreaming}
            hasGeminiKey={settings.has_gemini_key}
            onOpenSettings={() => setIsSettingsOpen(true)}
            modelName={settings.gemini_model}
            systemNotice={systemNotice}
          />
        )}
        {currentTab === 'servers' && <ServersView onOpenSettings={() => setIsSettingsOpen(true)} />}
        {currentTab === 'tools' && <ToolsView />}
        {currentTab === 'activity' && <ActivityView />}
      </main>

      {pendingApproval && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-xl space-y-4 rounded-2xl border border-amber-400/30 bg-[#151518] p-6 shadow-2xl">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-amber-400/10 p-2 text-amber-300">⚠</div>
              <div>
                <h2 className="text-base font-semibold text-white">Tool execution approval</h2>
                <p className="text-xs text-zinc-400">AgentDesk will not execute this tool until you approve it.</p>
              </div>
            </div>
            <div className="rounded-lg bg-black/30 p-3">
              <div className="text-sm font-semibold text-white">{pendingApproval.tool_name}</div>
              <div className="text-xs text-zinc-400">MCP server: {pendingApproval.server_name}</div>
            </div>
            <div>
              <div className="mb-2 text-xs text-zinc-400">Arguments to be sent</div>
              <pre className="max-h-56 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-black/40 p-3 text-xs text-zinc-300">{JSON.stringify(pendingApproval.arguments, null, 2)}</pre>
            </div>
            <div className="flex justify-end gap-3">
              <button disabled={approvalBusy} onClick={() => handleApprovalDecision('reject')} className="rounded-lg border border-zinc-700 px-4 py-2 text-sm text-zinc-200 hover:bg-zinc-800 disabled:opacity-50">Reject</button>
              <button disabled={approvalBusy} onClick={() => handleApprovalDecision('approve')} className="rounded-lg bg-amber-400 px-4 py-2 text-sm font-semibold text-black hover:bg-amber-300 disabled:opacity-50">Approve &amp; execute</button>
            </div>
          </div>
        </div>
      )}

      <SettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        settings={settings}
        onSave={handleSaveSettings}
      />
    </div>
  );
};

export default App;

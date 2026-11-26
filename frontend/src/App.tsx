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
  updateSettings 
} from './services/api';
import { ChatWebSocketClient } from './services/websocket';
import type { Conversation, Message, SettingsData } from './types';

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<'chat' | 'servers' | 'tools' | 'activity'>('chat');
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [pendingApproval, setPendingApproval] = useState<{ execution_id: string; server_id: string; server_name: string; tool_name: string; arguments: Record<string, unknown> } | null>(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [settings, setSettings] = useState<SettingsData>({
    has_gemini_key: false,
    gemini_model: 'gemini-3.8-flash',
    has_pipedream_id: false,
    has_pipedream_secret: false,
    pipedream_project_id: '',
    pipedream_environment: 'development'
  });

  const wsClientRef = useRef<ChatWebSocketClient | null>(null);

  useEffect(() => {
    loadSettings();
    loadConversations();
  }, []);

  const loadSettings = async () => {
    try {
      const data = await fetchSettings();
      setSettings(data);
    } catch (err) {
      console.error('Error loading settings:', err);
    }
  };

  const loadConversations = async () => {
    try {
      const list = await fetchConversations();
      setConversations(list);
      if (list.length > 0 && !activeConversationId) {
        selectConversation(list[0].id);
      }
    } catch (err) {
      console.error('Error loading conversations:', err);
    }
  };

  useEffect(() => {
    if (!activeConversationId) return;

    if (wsClientRef.current) {
      wsClientRef.current.destroy();
    }

    wsClientRef.current = new ChatWebSocketClient(activeConversationId, {
      onStart: (data) => {
        setIsStreaming(true);
        setMessages((prev) => [
          ...prev,
          {
            id: data.message_id,
            conversation_id: activeConversationId,
            role: 'assistant',
            content: '',
            created_at: new Date().toISOString(),
            isStreaming: true,
          },
        ]);
      },
      onChunk: (data) => {
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === data.message_id
              ? { ...msg, content: msg.content + data.content }
              : msg
          )
        );
      },
      onDone: (data) => {
        setIsStreaming(false);
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === data.message_id
              ? { ...msg, content: data.content, isStreaming: false }
              : msg
          )
        );
        loadConversations();
      },
      onError: (data) => {
        setIsStreaming(false);
        setMessages((prev) => [
          ...prev,
          {
            id: data.message_id || `err-${Date.now()}`,
            conversation_id: activeConversationId,
            role: 'assistant',
            content: `⚠️ Error: ${data.error}`,
            created_at: new Date().toISOString(),
            isStreaming: false,
          },
        ]);
      },
      onApprovalRequired: (data) => setPendingApproval(data),
      onApprovalExpired: (data) => setPendingApproval((current) => current?.execution_id === data.execution_id ? null : current),
    });

    return () => {
      if (wsClientRef.current) {
        wsClientRef.current.destroy();
      }
    };
  }, [activeConversationId]);

  const selectConversation = async (id: string) => {
    setActiveConversationId(id);
    try {
      const conv = await fetchConversation(id);
      setMessages(conv.messages || []);
    } catch (err) {
      console.error('Error fetching conversation:', err);
    }
  };

  const handleNewChat = async () => {
    try {
      const newConv = await createConversation('New Chat');
      setConversations((prev) => [newConv, ...prev]);
      setActiveConversationId(newConv.id);
      setMessages([]);
      setCurrentTab('chat');
    } catch (err) {
      console.error('Error creating conversation:', err);
    }
  };

  const handleDeleteConversation = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeConversationId === id) {
        const remaining = conversations.filter((c) => c.id !== id);
        if (remaining.length > 0) {
          selectConversation(remaining[0].id);
        } else {
          setActiveConversationId(null);
          setMessages([]);
        }
      }
    } catch (err) {
      console.error('Error deleting conversation:', err);
    }
  };

  const handleSendMessage = (text: string) => {
    if (!activeConversationId) {
      handleNewChat().then(() => {
        setTimeout(() => {
          wsClientRef.current?.sendMessage(text);
          setMessages([
            {
              id: `user-${Date.now()}`,
              conversation_id: activeConversationId || '',
              role: 'user',
              content: text,
              created_at: new Date().toISOString(),
            },
          ]);
        }, 300);
      });
      return;
    }

    setMessages((prev) => [
      ...prev,
      {
        id: `user-${Date.now()}`,
        conversation_id: activeConversationId,
        role: 'user',
        content: text,
        created_at: new Date().toISOString(),
      },
    ]);

    wsClientRef.current?.sendMessage(text);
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

      <main className="flex-1 flex flex-col h-screen overflow-hidden">
        {currentTab === 'chat' && (
          <ChatArea
            messages={messages}
            onSendMessage={handleSendMessage}
            isStreaming={isStreaming}
            hasGeminiKey={settings.has_gemini_key}
            onOpenSettings={() => setIsSettingsOpen(true)}
            modelName={settings.gemini_model}
          />
        )}
        {currentTab === 'servers' && (
          <ServersView onOpenSettings={() => setIsSettingsOpen(true)} />
        )}
        {currentTab === 'tools' && <ToolsView />}
        {currentTab === 'activity' && <ActivityView />}
      </main>

      {pendingApproval && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-xl rounded-2xl border border-amber-400/30 bg-[#151518] shadow-2xl p-6 space-y-4">
            <div className="flex items-center gap-3"><div className="rounded-xl bg-amber-400/10 p-2 text-amber-300">⚠</div><div><h2 className="text-base font-semibold text-white">Tool execution approval</h2><p className="text-xs text-zinc-400">AgentDesk will not execute this tool until you approve it.</p></div></div>
            <div className="rounded-lg bg-black/30 p-3"><div className="text-sm font-semibold text-white">{pendingApproval.tool_name}</div><div className="text-xs text-zinc-400">MCP server: {pendingApproval.server_name}</div></div>
            <div><div className="text-xs text-zinc-400 mb-2">Arguments to be sent</div><pre className="max-h-56 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-black/40 p-3 text-xs text-zinc-300">{JSON.stringify(pendingApproval.arguments, null, 2)}</pre></div>
            <div className="flex justify-end gap-3"><button onClick={() => { wsClientRef.current?.respondToApproval(pendingApproval.execution_id, 'reject'); setPendingApproval(null); }} className="rounded-lg border border-zinc-700 px-4 py-2 text-sm text-zinc-200 hover:bg-zinc-800">Reject</button><button onClick={() => { wsClientRef.current?.respondToApproval(pendingApproval.execution_id, 'approve'); setPendingApproval(null); }} className="rounded-lg bg-amber-400 px-4 py-2 text-sm font-semibold text-black hover:bg-amber-300">Approve & execute</button></div>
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

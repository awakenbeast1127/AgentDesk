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

import type { Conversation, SettingsData, MCPServer, ToolInfo } from '../types';

const API_BASE = '/api';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  });

  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      message = body.detail || body.error || message;
    } catch {
      // Keep the HTTP status message when the response is not JSON.
    }
    throw new Error(message);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

// Conversations
export const fetchConversations = () => request<Conversation[]>('/conversations');
export const createConversation = (title = 'New Chat') =>
  request<Conversation>('/conversations', { method: 'POST', body: JSON.stringify({ title }) });
export const fetchConversation = (id: string) => request<Conversation>(`/conversations/${encodeURIComponent(id)}`);
export const deleteConversation = (id: string) =>
  request<void>(`/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' });

// Settings
export const fetchSettings = () => request<SettingsData>('/settings');
export function updateSettings(
  data: Partial<SettingsData & { gemini_api_key?: string; pipedream_client_secret?: string; pipedream_client_id?: string }>,
) {
  return request<SettingsData>('/settings', { method: 'POST', body: JSON.stringify(data) });
}

// MCP server management
export interface CreateServerPayload {
  name: string;
  transport_type: 'stdio' | 'streamable_http';
  command?: string;
  args?: string[];
  url?: string;
  env?: Record<string, string>;
  headers?: Record<string, string>;
  is_sensitive?: boolean;
}

export const fetchServers = () => request<MCPServer[]>('/servers');
export const createServer = (payload: CreateServerPayload) =>
  request<MCPServer>('/servers', { method: 'POST', body: JSON.stringify(payload) });
export const connectServer = (id: string) =>
  request<{ status: string; server_id: string; tool_count: number; tools: ToolInfo[] }>(`/servers/${encodeURIComponent(id)}/connect`, { method: 'POST' });
export const disconnectServer = (id: string) =>
  request<{ status: string; server_id: string }>(`/servers/${encodeURIComponent(id)}/disconnect`, { method: 'POST' });
export const deleteServer = (id: string) =>
  request<{ status: string; server_id: string }>(`/servers/${encodeURIComponent(id)}`, { method: 'DELETE' });

// Dynamically discovered MCP tools
export const fetchTools = (query?: string) => {
  const suffix = query?.trim() ? `?q=${encodeURIComponent(query.trim())}` : '';
  return request<ToolInfo[]>(`/tools${suffix}`);
};


// Agent runtime: persistent plans and explicit long-term memory
export interface AgentMemory {
  id: string;
  content: string;
  category: string;
  source: string;
  created_at: string;
}
export const fetchAgentMemories = () => request<AgentMemory[]>('/agent/memories');
export const createAgentMemory = (content: string, category = 'general') =>
  request<AgentMemory>('/agent/memories', { method: 'POST', body: JSON.stringify({ content, category }) });
export const deleteAgentMemory = (id: string) =>
  request<{ deleted: boolean; id: string }>(`/agent/memories/${encodeURIComponent(id)}`, { method: 'DELETE' });

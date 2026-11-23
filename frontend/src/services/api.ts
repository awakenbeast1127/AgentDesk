import type { Conversation, SettingsData, MCPServer, ToolInfo } from '../types';

const API_BASE = '/api';

// Conversations API
export async function fetchConversations(): Promise<Conversation[]> {
  const res = await fetch(`${API_BASE}/conversations`);
  if (!res.ok) throw new Error('Failed to fetch conversations');
  return res.json();
}

export async function createConversation(title?: string): Promise<Conversation> {
  const res = await fetch(`${API_BASE}/conversations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: title || 'New Chat' }),
  });
  if (!res.ok) throw new Error('Failed to create conversation');
  return res.json();
}

export async function fetchConversation(id: string): Promise<Conversation> {
  const res = await fetch(`${API_BASE}/conversations/${id}`);
  if (!res.ok) throw new Error('Failed to fetch conversation details');
  return res.json();
}

export async function deleteConversation(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/conversations/${id}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to delete conversation');
}

// Settings API
export async function fetchSettings(): Promise<SettingsData> {
  const res = await fetch(`${API_BASE}/settings`);
  if (!res.ok) throw new Error('Failed to fetch settings');
  return res.json();
}

export async function updateSettings(
  data: Partial<SettingsData & { gemini_api_key?: string; pipedream_client_secret?: string; pipedream_client_id?: string }>
): Promise<SettingsData> {
  const res = await fetch(`${API_BASE}/settings`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to update settings');
  return res.json();
}

// MCP Servers API
export async function fetchServers(): Promise<MCPServer[]> {
  const res = await fetch(`${API_BASE}/servers`);
  if (!res.ok) throw new Error('Failed to fetch MCP servers');
  return res.json();
}

export async function createServer(serverData: {
  name: string;
  transport_type: 'stdio' | 'streamable_http';
  command?: string;
  args?: string[];
  url?: string;
  env?: Record<string, string>;
  headers?: Record<string, string>;
  is_sensitive?: boolean;
}): Promise<MCPServer> {
  const res = await fetch(`${API_BASE}/servers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(serverData),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to create server' }));
    throw new Error(err.detail || 'Failed to create server');
  }
  return res.json();
}

export async function connectServer(serverId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/servers/${serverId}/connect`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to connect server' }));
    throw new Error(err.detail || 'Failed to connect server');
  }
  return res.json();
}

export async function disconnectServer(serverId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/servers/${serverId}/disconnect`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to disconnect server');
  return res.json();
}

export async function deleteServer(serverId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/servers/${serverId}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to delete server');
}

// MCP Tools API
export async function fetchTools(query?: string): Promise<ToolInfo[]> {
  const url = query ? `${API_BASE}/tools?q=${encodeURIComponent(query)}` : `${API_BASE}/tools`;
  const res = await fetch(url);
  if (!res.ok) throw new Error('Failed to fetch discovered tools');
  return res.json();
}

export async function executeTool(
  serverTarget: string,
  toolName: string,
  args: Record<string, any>
): Promise<any> {
  const res = await fetch(`${API_BASE}/tools/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      server_id: serverTarget,
      tool_name: toolName,
      arguments: args,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to execute tool' }));
    throw new Error(err.detail || 'Failed to execute tool');
  }
  return res.json();
}

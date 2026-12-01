export interface AgentToolEvent {
  type: 'tool_start' | 'tool_result';
  message_id?: string;
  tool_name: string;
  server_id?: string;
  server_name?: string;
  agent?: string;
  agent_name?: string;
  arguments?: Record<string, unknown>;
  success?: boolean;
  execution_id?: string;
  content?: string;
  created_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'tool' | 'system';
  content: string;
  tool_calls_json?: string | null;
  tool_call_id?: string | null;
  created_at: string;
  isStreaming?: boolean;
  /** Runtime tool events associated with this assistant response. */
  tool_events?: AgentToolEvent[];
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages?: Message[];
}

export interface SettingsData {
  has_gemini_key: boolean;
  gemini_model: string;
  has_pipedream_id: boolean;
  has_pipedream_secret: boolean;
  pipedream_project_id: string;
  pipedream_environment: string;
}

export interface ToolInfo {
  name: string;
  description: string;
  server_name: string;
  server_id: string;
  input_schema: Record<string, unknown>;
  is_sensitive?: boolean;
}

export type MCPTransport = 'stdio' | 'streamable_http';
export type MCPServerStatus = 'connected' | 'disconnected' | 'connecting' | 'error';

export interface MCPServer {
  id: string;
  name: string;
  transport_type: MCPTransport;
  command?: string | null;
  args?: string[] | null;
  url?: string | null;
  env?: Record<string, string>;
  headers?: Record<string, string>;
  is_enabled: boolean;
  is_sensitive: boolean;
  status: MCPServerStatus;
  error_message?: string | null;
  created_at?: string;
  tool_count: number;
  tools?: ToolInfo[] | null;
}

export interface ToolExecution {
  id: string;
  conversation_id?: string;
  server_id?: string;
  server_name: string;
  tool_name: string;
  arguments_json?: string;
  result_json?: string;
  status: 'pending_approval' | 'approved' | 'rejected' | 'running' | 'success' | 'error' | 'timed_out';
  approval_decision?: string;
  error_message?: string;
  duration_ms?: number;
  created_at: string;
  completed_at?: string;
}

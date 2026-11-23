export interface Message {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'tool' | 'system';
  content: string;
  tool_calls_json?: string | null;
  tool_call_id?: string | null;
  created_at: string;
  isStreaming?: boolean;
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
  input_schema: Record<string, any>;
  is_sensitive?: boolean;
}

export interface MCPServer {
  id: string;
  name: string;
  transport_type: 'stdio' | 'streamable_http';
  command?: string;
  args?: string[];
  url?: string;
  env?: Record<string, string>;
  headers?: Record<string, string>;
  is_enabled: boolean;
  is_sensitive: boolean;
  status: 'connected' | 'disconnected' | 'connecting' | 'error';
  error_message?: string | null;
  created_at?: string;
  tool_count: number;
  tools?: ToolInfo[];
}

export interface ToolExecution {
  id: string;
  conversation_id?: string;
  server_name: string;
  tool_name: string;
  arguments_json?: string;
  result_json?: string;
  status: 'pending_approval' | 'approved' | 'rejected' | 'running' | 'success' | 'error';
  error_message?: string;
  duration_ms?: number;
  created_at: string;
}

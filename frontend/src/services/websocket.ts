
import type { AgentToolEvent } from '../types';

export interface TaskPlanStep {
  id: string;
  step_number: number;
  title: string;
  description: string;
  status: 'pending' | 'in_progress' | 'completed' | 'failed' | 'skipped';
  result?: string | null;
  error?: string | null;
}
export interface TaskPlan {
  id: string;
  conversation_id: string;
  goal: string;
  status: string;
  steps: TaskPlanStep[];
}

export interface ApprovalRequest {
  execution_id: string;
  server_id: string;
  server_name: string;
  tool_name: string;
  arguments: Record<string, unknown>;
}

export interface WebSocketError {
  message_id?: string;
  error: string;
  code?: string;
  retryable?: boolean;
}

export interface WebSocketCallbacks {
  onStart?: (data: {
    message_id: string;
    user_message_id: string;
  }) => void;
  onChunk?: (data: {
    message_id: string;
    content: string;
  }) => void;
  onDone?: (data: {
    message_id: string;
    content: string;
  }) => void;
  onError?: (data: WebSocketError) => void;
  onToolStart?: (data: AgentToolEvent) => void;
  onToolResult?: (data: AgentToolEvent) => void;
  onApprovalRequired?: (data: ApprovalRequest) => void;
  onTaskPlan?: (plan: TaskPlan) => void;
  onApprovalExpired?: (data: { execution_id: string }) => void;
  onNotice?: (data: { message: string }) => void;
  onOpen?: () => void;
  onClose?: () => void;
}

type EventPayload = Record<string, unknown>;

function isRecord(value: unknown): value is EventPayload {
  return (
    typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value)
  );
}

function getString(
  payload: EventPayload,
  key: string
): string | undefined {
  const value = payload[key];
  return typeof value === 'string' ? value : undefined;
}

export class ChatWebSocketClient {
  private ws: WebSocket | null = null;
  private readonly conversationId: string;
  private readonly callbacks: WebSocketCallbacks;
  private reconnectTimeout: ReturnType<typeof setTimeout> | null = null;
  private isDestroyed = false;
  private reconnectAttempts = 0;

  constructor(
    conversationId: string,
    callbacks: WebSocketCallbacks
  ) {
    this.conversationId = conversationId;
    this.callbacks = callbacks;
    this.connect();
  }

  private connect() {
    if (this.isDestroyed) return;

    const protocol =
      window.location.protocol === 'https:' ? 'wss:' : 'ws:';

    const url = `${protocol}//${window.location.host}/ws/chat/${this.conversationId}`;

    this.ws = new WebSocket(url);

    this.ws.onopen = () => {
      this.reconnectAttempts = 0;
      this.callbacks.onOpen?.();
    };

    this.ws.onmessage = (event) => {
      try {
        const parsed: unknown = JSON.parse(event.data);

        if (!isRecord(parsed)) {
          console.warn('Invalid AgentDesk WebSocket payload:', parsed);
          return;
        }

        const payload = parsed;

        switch (payload.type) {
          case 'start': {
            const message_id = getString(payload, 'message_id');
            const user_message_id = getString(payload, 'user_message_id');

            if (message_id && user_message_id) {
              this.callbacks.onStart?.({
                message_id,
                user_message_id,
              });
            }
            break;
          }

          case 'chunk': {
            const message_id = getString(payload, 'message_id');
            const content = getString(payload, 'content');

            if (message_id && content !== undefined) {
              this.callbacks.onChunk?.({ message_id, content });
            }
            break;
          }

          case 'done': {
            const message_id = getString(payload, 'message_id');
            const content = getString(payload, 'content');

            if (message_id && content !== undefined) {
              this.callbacks.onDone?.({ message_id, content });
            }
            break;
          }

          case 'error': {
            const error = getString(payload, 'error');

            if (error) {
              this.callbacks.onError?.({
                error,
                message_id: getString(payload, 'message_id'),
                code: getString(payload, 'code'),
                retryable:
                  typeof payload.retryable === 'boolean'
                    ? payload.retryable
                    : undefined,
              });
            }
            break;
          }

          case 'tool_start': {
            this.callbacks.onToolStart?.({
              ...payload,
              type: 'tool_start',
              created_at: new Date().toISOString(),
            } as AgentToolEvent);
            break;
          }

          case 'tool_result': {
            this.callbacks.onToolResult?.({
              ...payload,
              type: 'tool_result',
              created_at: new Date().toISOString(),
            } as AgentToolEvent);
            break;
          }

          case 'task_plan': {
            if (isRecord(payload.plan) && typeof payload.plan.id === 'string'
              && Array.isArray(payload.plan.steps)) {
              this.callbacks.onTaskPlan?.(payload.plan as unknown as TaskPlan);
            }
            break;
          }

          case 'approval_required': {
            const execution_id = getString(payload, 'execution_id');
            const server_id = getString(payload, 'server_id');
            const server_name = getString(payload, 'server_name');
            const tool_name = getString(payload, 'tool_name');

            if (
              execution_id &&
              server_id &&
              server_name &&
              tool_name
            ) {
              this.callbacks.onApprovalRequired?.({
                execution_id,
                server_id,
                server_name,
                tool_name,
                arguments: isRecord(payload.arguments)
                  ? payload.arguments
                  : {},
              });
            }
            break;
          }

          case 'approval_expired': {
            const execution_id = getString(payload, 'execution_id');

            if (execution_id) {
              this.callbacks.onApprovalExpired?.({ execution_id });
            }
            break;
          }

          case 'notice': {
            const message = getString(payload, 'message');

            if (message) {
              this.callbacks.onNotice?.({ message });
            }
            break;
          }

          default:
            console.debug(
              'AgentDesk received an unhandled WebSocket event:',
              payload.type
            );
        }
      } catch (error) {
        console.error(
          'Could not process AgentDesk WebSocket event:',
          error
        );
      }
    };

    this.ws.onerror = () => {
      console.error('AgentDesk WebSocket error');

      this.callbacks.onError?.({
        error:
          'WebSocket connection error. Check that the backend is running.',
      });
    };

    this.ws.onclose = () => {
      this.callbacks.onClose?.();

      if (this.isDestroyed) return;

      const delay = Math.min(
        1000 * 2 ** this.reconnectAttempts,
        10000
      );

      this.reconnectAttempts += 1;

      this.reconnectTimeout = setTimeout(
        () => this.connect(),
        delay
      );
    };
  }

  public sendMessage(content: string): boolean {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return false;
    }

    this.ws.send(JSON.stringify({
      type: 'user_message',
      content,
    }));

    return true;
  }

  public respondToApproval(
    executionId: string,
    decision: 'approve' | 'reject'
  ): boolean {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return false;
    }

    this.ws.send(JSON.stringify({
      type: 'approval_response',
      execution_id: executionId,
      decision,
    }));

    return true;
  }

  public isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }

  public destroy() {
    this.isDestroyed = true;

    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout);
    }

    this.reconnectTimeout = null;

    if (this.ws) {
      this.ws.onclose = null;
      this.ws.close();
      this.ws = null;
    }
  }
}

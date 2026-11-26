export interface WebSocketCallbacks {
  onStart?: (data: { message_id: string; user_message_id: string }) => void;
  onChunk?: (data: { message_id: string; content: string }) => void;
  onDone?: (data: { message_id: string; content: string }) => void;
  onError?: (data: { message_id?: string; error: string }) => void;
  onApprovalRequired?: (data: { execution_id: string; server_id: string; server_name: string; tool_name: string; arguments: Record<string, unknown> }) => void;
  onApprovalExpired?: (data: { execution_id: string }) => void;
  onOpen?: () => void;
  onClose?: () => void;
}

export class ChatWebSocketClient {
  private ws: WebSocket | null = null;
  private conversationId: string;
  private callbacks: WebSocketCallbacks;
  private reconnectTimeout: any = null;
  private isDestroyed: boolean = false;

  constructor(conversationId: string, callbacks: WebSocketCallbacks) {
    this.conversationId = conversationId;
    this.callbacks = callbacks;
    this.connect();
  }

  private connect() {
    if (this.isDestroyed) return;

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const url = `${protocol}//${host}/ws/chat/${this.conversationId}`;

    this.ws = new WebSocket(url);

    this.ws.onopen = () => {
      this.callbacks.onOpen?.();
    };

    this.ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        if (payload.type === 'start') {
          this.callbacks.onStart?.(payload);
        } else if (payload.type === 'chunk') {
          this.callbacks.onChunk?.(payload);
        } else if (payload.type === 'done') {
          this.callbacks.onDone?.(payload);
        } else if (payload.type === 'error') {
          this.callbacks.onError?.(payload);
        } else if (payload.type === 'approval_required') {
          this.callbacks.onApprovalRequired?.(payload);
        } else if (payload.type === 'approval_expired') {
          this.callbacks.onApprovalExpired?.(payload);
        }
      } catch (err) {
        console.error('Error parsing websocket message:', err);
      }
    };

    this.ws.onerror = (err) => {
      console.error('WebSocket error:', err);
      this.callbacks.onError?.({ error: 'Connection error' });
    };

    this.ws.onclose = () => {
      this.callbacks.onClose?.();
      if (!this.isDestroyed) {
        // Attempt reconnect after 2 seconds
        this.reconnectTimeout = setTimeout(() => this.connect(), 2000);
      }
    };
  }

  public sendMessage(content: string) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'user_message', content }));
    } else {
      console.warn('WebSocket not ready, queuing message');
      // Wait briefly for connection
      setTimeout(() => {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
          this.ws.send(JSON.stringify({ type: 'user_message', content }));
        }
      }, 500);
    }
  }

  public respondToApproval(executionId: string, decision: 'approve' | 'reject') {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'approval_response', execution_id: executionId, decision }));
    }
  }

  public destroy() {
    this.isDestroyed = true;
    if (this.reconnectTimeout) clearTimeout(this.reconnectTimeout);
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}

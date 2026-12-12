import type {
  ActionResultMessage,
  ActionTrigger,
  AppDescriptor,
  ClientMessage,
  DeckConfig,
  PairingPayload,
  PlatformName,
  ServerMessage,
  StateUpdateMessage,
} from '../../../shared/protocol';

export type ConnectionStatus =
  | 'disconnected'
  | 'connecting'
  | 'authenticating'
  | 'connected'
  | 'auth_error';

interface PendingAction {
  resolve: (result: ActionResultMessage) => void;
  reject: (err: Error) => void;
  timer: ReturnType<typeof setTimeout>;
}

export interface DeckSocketCallbacks {
  onStatusChange: (status: ConnectionStatus, detail?: string) => void;
  onHello?: (platform: PlatformName, serverName: string) => void;
  onConfig: (
    config: DeckConfig,
    appIcons?: Record<string, string>,
    runningAppIds?: string[]
  ) => void;
  onStateUpdate: (buttonId: string, state: StateUpdateMessage['state']) => void;
  onForegroundApp: (appId: string, title: string) => void;
  onServerError: (message: string) => void;
}

const HEARTBEAT_INTERVAL_MS = 15_000;
const ACTION_TIMEOUT_MS = 8_000;
const MAX_BACKOFF_MS = 30_000;

export class DeckSocketClient {
  private ws: WebSocket | null = null;
  private pairing: PairingPayload | null = null;
  private deviceId = '';
  private deviceName = 'Mobile Stream Deck';
  private callbacks: DeckSocketCallbacks;
  private intentionalClose = false;
  private reconnectAttempt = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private heartbeatTimer: ReturnType<typeof setInterval> | null = null;
  private pendingActions = new Map<string, PendingAction>();
  private pendingApps = new Map<
    string,
    { resolve: (apps: AppDescriptor[]) => void; reject: (err: Error) => void; timer: ReturnType<typeof setTimeout> }
  >();
  private seq = 0;

  constructor(callbacks: DeckSocketCallbacks) {
    this.callbacks = callbacks;
  }

  connect(pairing: PairingPayload, deviceId: string, deviceName?: string): void {
    this.disconnect(false);
    this.pairing = pairing;
    this.deviceId = deviceId;
    if (deviceName) {
      this.deviceName = deviceName;
    }
    this.intentionalClose = false;
    this.reconnectAttempt = 0;
    this.openSocket();
  }

  disconnect(intentional = true): void {
    this.intentionalClose = intentional;
    this.clearTimers();
    this.rejectAllPending('Connection closed');
    if (this.ws) {
      try {
        this.ws.close(1000, 'Client disconnect');
      } catch {
        // Ignore close errors on already-closed sockets
      }
      this.ws = null;
    }
    if (intentional) {
      this.callbacks.onStatusChange('disconnected');
    }
  }

  requestConfig(): void {
    this.send({ type: 'get_config', id: this.nextId('cfg') });
  }

  updateConfig(config: DeckConfig): void {
    this.send({ type: 'update_config', id: this.nextId('ucfg'), config });
  }

  listApps(): Promise<AppDescriptor[]> {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return Promise.reject(new Error('Not connected to companion'));
    }
    const id = this.nextId('apps');
    return new Promise<AppDescriptor[]>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pendingApps.delete(id);
        reject(new Error('Timed out listing apps'));
      }, ACTION_TIMEOUT_MS);
      this.pendingApps.set(id, { resolve, reject, timer });
      try {
        this.send({ type: 'list_apps', id });
      } catch (err) {
        clearTimeout(timer);
        this.pendingApps.delete(id);
        reject(err instanceof Error ? err : new Error(String(err)));
      }
    });
  }

  runAction(
    buttonId: string,
    trigger: ActionTrigger = 'tap',
    paramsOverride?: Record<string, unknown>
  ): Promise<ActionResultMessage> {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return Promise.reject(new Error('Not connected to companion'));
    }

    const id = this.nextId('act');
    return new Promise<ActionResultMessage>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pendingActions.delete(id);
        reject(new Error('Action timed out waiting for companion'));
      }, ACTION_TIMEOUT_MS);

      this.pendingActions.set(id, { resolve, reject, timer });
      try {
        this.send({ type: 'run_action', id, buttonId, trigger, paramsOverride });
      } catch (err) {
        clearTimeout(timer);
        this.pendingActions.delete(id);
        reject(err instanceof Error ? err : new Error(String(err)));
      }
    });
  }

  private openSocket(): void {
    if (!this.pairing) return;

    const scheme = this.pairing.tls ? 'wss' : 'ws';
    const url = `${scheme}://${this.pairing.host}:${this.pairing.port}/ws`;
    this.callbacks.onStatusChange('connecting', url);

    const ws = new WebSocket(url);
    this.ws = ws;

    ws.onopen = () => {
      this.callbacks.onStatusChange('authenticating');
    };

    ws.onmessage = (event) => {
      this.handleRawMessage(String(event.data));
    };

    ws.onerror = () => {
      // Final state handling occurs in onclose
    };

    ws.onclose = (event) => {
      this.clearHeartbeat();
      this.ws = null;
      this.rejectAllPending('Disconnected from companion');

      if (this.intentionalClose || event.code === 4001) {
        if (event.code === 4001) {
          this.callbacks.onStatusChange(
            'auth_error',
            event.reason || 'Authentication failed or device revoked'
          );
        } else {
          this.callbacks.onStatusChange('disconnected');
        }
        return;
      }

      this.scheduleReconnect();
    };
  }

  private handleRawMessage(raw: string): void {
    let msg: ServerMessage;
    try {
      msg = JSON.parse(raw) as ServerMessage;
    } catch {
      this.callbacks.onServerError('Received invalid JSON from companion');
      return;
    }

    switch (msg.type) {
      case 'hello': {
        this.callbacks.onHello?.(msg.platform, msg.serverName);
        if (!this.pairing) return;
        this.send({
          type: 'auth',
          id: this.nextId('auth'),
          token: this.pairing.token,
          deviceId: this.deviceId,
          deviceName: this.deviceName,
        });
        break;
      }
      case 'auth_ok': {
        this.reconnectAttempt = 0;
        this.callbacks.onStatusChange('connected', this.pairing?.serverName);
        this.startHeartbeat();
        this.requestConfig();
        break;
      }
      case 'auth_fail': {
        this.intentionalClose = true;
        this.callbacks.onStatusChange('auth_error', msg.reason);
        break;
      }
      case 'config': {
        this.callbacks.onConfig(msg.config, msg.appIcons, msg.runningAppIds);
        break;
      }
      case 'action_result': {
        if (msg.id && this.pendingActions.has(msg.id)) {
          const pending = this.pendingActions.get(msg.id)!;
          clearTimeout(pending.timer);
          this.pendingActions.delete(msg.id);
          pending.resolve(msg);
        }
        break;
      }
      case 'apps': {
        if (msg.id && this.pendingApps.has(msg.id)) {
          const pending = this.pendingApps.get(msg.id)!;
          clearTimeout(pending.timer);
          this.pendingApps.delete(msg.id);
          pending.resolve(msg.apps);
        }
        break;
      }
      case 'state_update': {
        this.callbacks.onStateUpdate(msg.buttonId, msg.state);
        break;
      }
      case 'foreground_app': {
        this.callbacks.onForegroundApp(msg.appId, msg.title);
        break;
      }
      case 'error': {
        this.callbacks.onServerError(msg.message);
        break;
      }
      case 'pong':
      default:
        break;
    }
  }

  private scheduleReconnect(): void {
    const attempt = this.reconnectAttempt;
    this.reconnectAttempt += 1;
    const baseDelay = Math.min(1000 * Math.pow(2, attempt), MAX_BACKOFF_MS);
    const jitter = Math.floor(Math.random() * 400);
    const delayMs = baseDelay + jitter;

    this.callbacks.onStatusChange(
      'disconnected',
      `Reconnecting in ${Math.round(delayMs / 1000)}s...`
    );
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      if (!this.intentionalClose) {
        this.openSocket();
      }
    }, delayMs);
  }

  private startHeartbeat(): void {
    this.clearHeartbeat();
    this.heartbeatTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.send({ type: 'ping', id: this.nextId('hb'), clientTime: Date.now() });
      }
    }, HEARTBEAT_INTERVAL_MS);
  }

  private clearHeartbeat(): void {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }

  private clearTimers(): void {
    this.clearHeartbeat();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  private rejectAllPending(reason: string): void {
    for (const [id, pending] of this.pendingActions.entries()) {
      clearTimeout(pending.timer);
      pending.reject(new Error(reason));
      this.pendingActions.delete(id);
    }
    for (const [id, pending] of this.pendingApps.entries()) {
      clearTimeout(pending.timer);
      pending.reject(new Error(reason));
      this.pendingApps.delete(id);
    }
  }

  private send(msg: ClientMessage): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      throw new Error('WebSocket is not open');
    }
    this.ws.send(JSON.stringify(msg));
  }

  private nextId(prefix: string): string {
    this.seq += 1;
    return `${prefix}-${Date.now()}-${this.seq}`;
  }
}

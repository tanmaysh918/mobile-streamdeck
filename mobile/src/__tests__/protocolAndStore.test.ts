import { describe, expect, it, jest } from '@jest/globals';

jest.mock('expo-secure-store', () => ({
  getItemAsync: jest.fn(async () => null),
  setItemAsync: jest.fn(async () => undefined),
  deleteItemAsync: jest.fn(async () => undefined),
}));

jest.mock('expo-haptics', () => ({
  impactAsync: jest.fn(async () => undefined),
  notificationAsync: jest.fn(async () => undefined),
  ImpactFeedbackStyle: { Medium: 'medium' },
  NotificationFeedbackType: { Error: 'error' },
}));

jest.mock('react-native', () => ({
  Platform: { OS: 'ios' },
}));

import type { DeckConfig } from '../../../shared/protocol';
import { DeckSocketClient } from '../protocol/client';
import { parsePairingQr, resolveCurrentSurface } from '../store/useDeckStore';

describe('parsePairingQr', () => {
  it('parses valid QR pairing payload including optional TLS fields', () => {
    const parsed = parsePairingQr(
      JSON.stringify({
        host: '192.168.1.34',
        port: 8475,
        token: 'secret-token',
        serverName: 'Studio Mac',
        tls: true,
        certFingerprint: 'abc123',
      })
    );
    expect(parsed).toEqual({
      host: '192.168.1.34',
      port: 8475,
      token: 'secret-token',
      serverName: 'Studio Mac',
      tls: true,
      certFingerprint: 'abc123',
    });
  });

  it('parses relay-only QR payloads and normalizes https to wss', () => {
    const parsed = parsePairingQr(
      JSON.stringify({
        relayUrl: 'https://mobile-deck.example.workers.dev/ws?room=r1&role=mobile',
        token: 'secret-token',
      })
    );
    expect(parsed.host).toBe('');
    expect(parsed.port).toBe(8475);
    expect(parsed.relayUrl).toBe('wss://mobile-deck.example.workers.dev/ws?room=r1&role=mobile');
    expect(parsed.token).toBe('secret-token');
  });

  it('rejects missing token or out-of-range port', () => {
    expect(() => parsePairingQr(JSON.stringify({ host: '1.2.3.4', port: 80, token: 't' }))).toThrow(
      'invalid port'
    );
    expect(() => parsePairingQr(JSON.stringify({ host: '1.2.3.4', port: 8475 }))).toThrow(
      'missing pairing token'
    );
  });
});

describe('resolveCurrentSurface', () => {
  const sampleConfig: DeckConfig = {
    schemaVersion: 4,
    server: { host: '0.0.0.0', port: 8475, serverName: 'Mac', autostart: false, tlsEnabled: false },
    security: { pairedDevices: [], scriptsEnabled: false, maxActionsPerWindow: 25, rateWindowSeconds: 5 },
    activeProfileId: 'default',
    profiles: [
      {
        id: 'default',
        name: 'Starter',
        linkedAppIds: [],
        pages: [
          {
            id: 'p1',
            name: 'Main',
            rows: 3,
            cols: 5,
            buttons: [
              {
                id: 'folder-1',
                position: { row: 0, col: 0, rowSpan: 1, colSpan: 1 },
                label: 'Links',
                icon: { kind: 'material', value: 'folder' },
                colors: { background: '#0369A1', text: '#FFFFFF' },
                action: {
                  type: 'folder',
                  params: {
                    title: 'Quick Links',
                    rows: 4,
                    cols: 6,
                    buttons: [
                      {
                        id: 'nested-btn',
                        position: { row: 0, col: 0, rowSpan: 1, colSpan: 1 },
                        label: 'GitHub',
                        icon: { kind: 'material', value: 'open_in_new' },
                        colors: { background: '#1E293B', text: '#FFFFFF' },
                        action: { type: 'open_target', params: { target: 'https://github.com' } },
                      },
                    ],
                  },
                },
              },
            ],
          },
        ],
      },
    ],
  };

  it('resolves root page and nested folder sub-grids', () => {
    const root = resolveCurrentSurface(sampleConfig, 'default', 0, []);
    expect(root.folderTitle).toBeNull();
    expect(root.surfacePage.rows).toBe(3);
    expect(root.surfacePage.buttons[0].id).toBe('folder-1');

    const nested = resolveCurrentSurface(sampleConfig, 'default', 0, ['folder-1']);
    expect(nested.folderTitle).toBe('Quick Links');
    expect(nested.surfacePage.rows).toBe(4);
    expect(nested.surfacePage.cols).toBe(6);
    expect(nested.surfacePage.buttons[0].id).toBe('nested-btn');
  });
});

describe('DeckSocketClient', () => {
  it('completes hello -> auth -> auth_ok -> run_action round-trip', async () => {
    const sent: string[] = [];
    let mockSocket: {
      readyState: number;
      onopen: (() => void) | null;
      onmessage: ((e: { data: string }) => void) | null;
      onerror: (() => void) | null;
      onclose: ((e: { code: number; reason?: string }) => void) | null;
      send: (d: string) => void;
      close: () => void;
    } | null = null;

    class MockWebSocket {
      static OPEN = 1;
      readyState = 1;
      onopen: (() => void) | null = null;
      onmessage: ((e: { data: string }) => void) | null = null;
      onerror: (() => void) | null = null;
      onclose: ((e: { code: number; reason?: string }) => void) | null = null;
      constructor(public url: string) {
        mockSocket = this;
      }
      send(data: string) {
        sent.push(data);
      }
      close() {
        this.readyState = 3;
      }
    }

    (globalThis as unknown as { WebSocket: unknown }).WebSocket = MockWebSocket;

    const statuses: string[] = [];
    const client = new DeckSocketClient({
      onStatusChange: (s) => statuses.push(s),
      onConfig: jest.fn(),
      onStateUpdate: jest.fn(),
      onForegroundApp: jest.fn(),
      onServerError: jest.fn(),
    });

    client.connect(
      { host: '192.168.1.34', port: 8475, token: 'tok', tls: true },
      'dev-1',
      'Jest Phone'
    );
    expect((mockSocket as unknown as { url: string }).url).toBe('wss://192.168.1.34:8475/ws');

    mockSocket!.onopen?.();
    mockSocket!.onmessage?.({
      data: JSON.stringify({
        type: 'hello',
        protocolVersion: '1.0',
        serverName: 'Mac',
        platform: 'macos',
        requiresAuth: true,
      }),
    });

    const authSent = JSON.parse(sent[0]);
    expect(authSent.type).toBe('auth');
    expect(authSent.token).toBe('tok');

    mockSocket!.onmessage?.({
      data: JSON.stringify({ type: 'auth_ok', id: authSent.id, deviceId: 'dev-1', serverVersion: '0.1.0' }),
    });
    expect(statuses).toContain('connected');

    const actionPromise = client.runAction('btn-copy', 'tap');
    const runSent = JSON.parse(sent[2]);
    expect(runSent.type).toBe('run_action');
    mockSocket!.onmessage?.({
      data: JSON.stringify({
        type: 'action_result',
        id: runSent.id,
        buttonId: 'btn-copy',
        ok: true,
        error: null,
      }),
    });

    const res = await actionPromise;
    expect(res.ok).toBe(true);
    client.disconnect(true);
  });

  it('fails over from unreachable LAN to Cloudflare relayUrl', async () => {
    jest.useFakeTimers();
    const openedUrls: string[] = [];
    const sockets: Array<{
      readyState: number;
      onopen: (() => void) | null;
      onmessage: ((e: { data: string }) => void) | null;
      onerror: (() => void) | null;
      onclose: ((e: { code: number; reason?: string }) => void) | null;
      send: (d: string) => void;
      close: () => void;
    }> = [];

    class MockWebSocket {
      static CONNECTING = 0;
      static OPEN = 1;
      readyState = 0;
      onopen: (() => void) | null = null;
      onmessage: ((e: { data: string }) => void) | null = null;
      onerror: (() => void) | null = null;
      onclose: ((e: { code: number; reason?: string }) => void) | null = null;
      constructor(public url: string) {
        openedUrls.push(url);
        sockets.push(this);
      }
      send() {}
      close() {
        this.readyState = 3;
      }
    }

    (globalThis as unknown as { WebSocket: unknown }).WebSocket = MockWebSocket;

    const client = new DeckSocketClient({
      onStatusChange: jest.fn(),
      onConfig: jest.fn(),
      onStateUpdate: jest.fn(),
      onForegroundApp: jest.fn(),
      onServerError: jest.fn(),
    });

    client.connect(
      {
        host: '192.168.1.34',
        port: 8475,
        token: 'tok',
        relayUrl: 'wss://relay.example.workers.dev/ws?room=r1&role=mobile',
      },
      'dev-relay'
    );

    expect(openedUrls[0]).toBe('ws://192.168.1.34:8475/ws');
    // Simulate unreachable LAN closing cleanly
    sockets[0].onclose?.({ code: 1006, reason: 'LAN unreachable' });
    jest.advanceTimersByTime(200);

    expect(openedUrls[1]).toBe('wss://relay.example.workers.dev/ws?room=r1&role=mobile');
    client.disconnect(true);
    jest.useRealTimers();
  });
});

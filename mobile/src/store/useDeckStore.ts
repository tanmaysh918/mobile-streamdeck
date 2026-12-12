import * as Haptics from 'expo-haptics';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import { create } from 'zustand';

import type {
  ActionTrigger,
  ButtonConfig,
  DeckConfig,
  PageConfig,
  PairingPayload,
  ProfileConfig,
  StateUpdateMessage,
} from '../../../shared/protocol';
import { DeckSocketClient, type ConnectionStatus } from '../protocol/client';

const PAIRING_KEY = 'mobiledeck.pairing.v1';
const DEVICE_ID_KEY = 'mobiledeck.device_id.v1';

const memoryFallback = new Map<string, string>();

async function secureGet(key: string): Promise<string | null> {
  try {
    return await SecureStore.getItemAsync(key);
  } catch {
    return memoryFallback.get(key) ?? null;
  }
}

async function secureSet(key: string, value: string): Promise<void> {
  try {
    await SecureStore.setItemAsync(key, value);
  } catch {
    memoryFallback.set(key, value);
  }
}

async function secureDelete(key: string): Promise<void> {
  try {
    await SecureStore.deleteItemAsync(key);
  } catch {
    memoryFallback.delete(key);
  }
}

function generateDeviceId(): string {
  const rand = Math.random().toString(36).slice(2, 10);
  return `${Platform.OS}-${Date.now().toString(36)}-${rand}`;
}

export function parsePairingQr(raw: string): PairingPayload {
  const parsed = JSON.parse(raw) as Partial<PairingPayload>;
  const rawRelay = typeof parsed.relayUrl === 'string' ? parsed.relayUrl.trim() : '';
  const relayUrl = rawRelay
    ? rawRelay.replace(/^https:\/\//i, 'wss://').replace(/^http:\/\//i, 'ws://')
    : undefined;

  if (relayUrl && !/^wss?:\/\//i.test(relayUrl)) {
    throw new Error('QR payload has an invalid relayUrl');
  }

  const host = typeof parsed.host === 'string' ? parsed.host.trim() : '';
  if (!host && !relayUrl) {
    throw new Error('QR payload is missing host');
  }

  let port = 8475;
  if (host) {
    port = Number(parsed.port);
    if (!Number.isInteger(port) || port < 1024 || port > 65535) {
      throw new Error('QR payload has an invalid port');
    }
  } else if (parsed.port !== undefined) {
    const maybePort = Number(parsed.port);
    if (Number.isInteger(maybePort) && maybePort >= 1024 && maybePort <= 65535) {
      port = maybePort;
    }
  }

  if (!parsed.token || typeof parsed.token !== 'string') {
    throw new Error('QR payload is missing pairing token');
  }

  const payload: PairingPayload = {
    host,
    port,
    token: parsed.token.trim(),
    serverName: typeof parsed.serverName === 'string' ? parsed.serverName : 'Companion',
    tls: typeof parsed.tls === 'boolean' ? parsed.tls : undefined,
    certFingerprint:
      typeof parsed.certFingerprint === 'string' ? parsed.certFingerprint : undefined,
  };
  if (relayUrl) {
    payload.relayUrl = relayUrl;
  }
  return payload;
}

export function resolveCurrentSurface(
  config: DeckConfig | null,
  activeProfileId: string,
  activePageIndex: number,
  folderStack: string[]
): {
  profile: ProfileConfig | null;
  page: PageConfig | null;
  folderTitle: string | null;
  surfacePage: PageConfig;
} {
  const fallback: PageConfig = {
    id: 'fallback-page',
    name: 'Main',
    rows: 3,
    cols: 6,
    buttons: [],
  };
  if (!config || config.profiles.length === 0) {
    return { profile: null, page: null, folderTitle: null, surfacePage: fallback };
  }
  const profile =
    config.profiles.find((p) => p.id === activeProfileId) ?? config.profiles[0];
  const safePageIdx = Math.max(0, Math.min(activePageIndex, profile.pages.length - 1));
  const page = profile.pages[safePageIdx] ?? fallback;

  let currentButtons = page.buttons;
  let rows = page.rows;
  let cols = page.cols;
  let folderTitle: string | null = null;

  for (const folderId of folderStack) {
    const folderBtn = currentButtons.find(
      (b) => b.id === folderId && b.action.type === 'folder'
    );
    if (!folderBtn) break;
    folderTitle =
      typeof folderBtn.action.params.title === 'string' && folderBtn.action.params.title
        ? folderBtn.action.params.title
        : folderBtn.label;
    rows =
      typeof folderBtn.action.params.rows === 'number'
        ? folderBtn.action.params.rows
        : page.rows;
    cols =
      typeof folderBtn.action.params.cols === 'number'
        ? folderBtn.action.params.cols
        : page.cols;
    currentButtons = Array.isArray(folderBtn.action.params.buttons)
      ? (folderBtn.action.params.buttons as ButtonConfig[])
      : [];
  }

  return {
    profile,
    page,
    folderTitle,
    surfacePage: {
      id: folderStack.length > 0 ? `folder-${folderStack[folderStack.length - 1]}` : page.id,
      name: folderTitle ?? page.name,
      rows,
      cols,
      buttons: currentButtons,
    },
  };
}

interface DeckState {
  hydrated: boolean;
  pairing: PairingPayload | null;
  deviceId: string | null;
  status: ConnectionStatus;
  statusDetail: string | null;
  config: DeckConfig | null;
  appIcons: Record<string, string>;
  runningAppIds: Record<string, boolean>;
  hasRunningAppSync: boolean;
  activeProfileId: string;
  activePageIndex: number;
  folderStack: string[];
  autoSwitchEnabled: boolean;
  foregroundApp: { appId: string; title: string } | null;
  buttonStates: Record<string, StateUpdateMessage['state']>;
  toastMessage: string | null;
  flashingErrorButtonId: string | null;
  flashingSuccessButtonId: string | null;

  hydrate: () => Promise<void>;
  pairAndConnect: (payload: PairingPayload) => Promise<void>;
  reconnect: () => void;
  syncOnForeground: () => void;
  unpair: () => Promise<void>;
  triggerButton: (
    buttonId: string,
    trigger?: ActionTrigger,
    paramsOverride?: Record<string, unknown>
  ) => Promise<void>;
  dismissToast: () => void;

  setActiveProfile: (profileId: string) => void;
  setActivePageIndex: (index: number) => void;
  openFolder: (buttonId: string) => void;
  popFolder: () => void;
  setAutoSwitchEnabled: (enabled: boolean) => void;
}

let socketClient: DeckSocketClient | null = null;
let flashTimer: ReturnType<typeof setTimeout> | null = null;
let successFlashTimer: ReturnType<typeof setTimeout> | null = null;
let toastTimer: ReturnType<typeof setTimeout> | null = null;

function ensureClient(
  set: (partial: Partial<DeckState> | ((state: DeckState) => Partial<DeckState>)) => void,
  get: () => DeckState
): DeckSocketClient {
  if (socketClient) return socketClient;

  socketClient = new DeckSocketClient({
    onStatusChange: (status, detail) => {
      set({ status, statusDetail: detail ?? null });
    },
    onConfig: (config, incomingIcons, incomingRunning) => {
      set((prev) => {
        const hasCurrent = config.profiles.some((p) => p.id === prev.activeProfileId);
        const nextProfileId = hasCurrent
          ? prev.activeProfileId
          : config.activeProfileId || config.profiles[0]?.id || 'default';
        const nextRunning: Record<string, boolean> = {};
        const hasSync = Array.isArray(incomingRunning);
        if (hasSync) {
          for (const id of incomingRunning) {
            nextRunning[String(id).toLowerCase()] = true;
          }
        }
        return {
          config,
          appIcons: incomingIcons ? { ...prev.appIcons, ...incomingIcons } : prev.appIcons,
          runningAppIds: hasSync ? nextRunning : prev.runningAppIds,
          hasRunningAppSync: hasSync || prev.hasRunningAppSync,
          activeProfileId: nextProfileId,
        };
      });
    },
    onStateUpdate: (buttonId, state) => {
      const receivedAt = Date.now();
      set((prev) => {
        const nextStates = {
          ...prev.buttonStates,
          [buttonId]: { ...prev.buttonStates[buttonId], ...state, _receivedAt: receivedAt },
        };
        if (typeof state.running !== 'boolean' || !prev.config) {
          return { buttonStates: nextStates };
        }
        const nextRunning = { ...prev.runningAppIds };
        for (const p of prev.config.profiles) {
          for (const pg of p.pages) {
            for (const b of pg.buttons) {
              if (b.id === buttonId && b.action.type === 'switch_app') {
                const aid = String(b.action.params.appId ?? '').trim().toLowerCase();
                const aname = String(b.action.params.name ?? '').trim().toLowerCase();
                if (aid) nextRunning[aid] = state.running;
                if (aname) nextRunning[aname] = state.running;
              }
            }
          }
        }
        return {
          buttonStates: nextStates,
          runningAppIds: nextRunning,
          hasRunningAppSync: true,
        };
      });
    },
    onForegroundApp: (appId, title) => {
      const state = get();
      set({ foregroundApp: { appId, title } });
      if (!state.autoSwitchEnabled || !state.config) {
        return;
      }
      const norm = appId.toLowerCase();
      const matched = state.config.profiles.find((p) =>
        p.linkedAppIds.some((id) => id.toLowerCase() === norm)
      );
      if (matched && matched.id !== state.activeProfileId) {
        set({
          activeProfileId: matched.id,
          activePageIndex: 0,
          folderStack: [],
        });
      }
    },
    onServerError: (message) => {
      showErrorToast(set, message);
    },
  });
  return socketClient;
}

function showErrorToast(
  set: (partial: Partial<DeckState>) => void,
  message: string
): void {
  if (toastTimer) clearTimeout(toastTimer);
  set({ toastMessage: message });
  toastTimer = setTimeout(() => {
    set({ toastMessage: null });
  }, 3200);
}

function flashButtonError(
  set: (partial: Partial<DeckState>) => void,
  buttonId: string
): void {
  if (flashTimer) clearTimeout(flashTimer);
  set({ flashingErrorButtonId: buttonId });
  flashTimer = setTimeout(() => {
    set({ flashingErrorButtonId: null });
  }, 550);
}

function flashButtonSuccess(
  set: (partial: Partial<DeckState>) => void,
  buttonId: string
): void {
  if (successFlashTimer) clearTimeout(successFlashTimer);
  set({ flashingSuccessButtonId: buttonId });
  successFlashTimer = setTimeout(() => {
    set({ flashingSuccessButtonId: null });
  }, 320);
}

export const useDeckStore = create<DeckState>((set, get) => ({
  hydrated: false,
  pairing: null,
  deviceId: null,
  status: 'disconnected',
  statusDetail: null,
  config: null,
  appIcons: {},
  runningAppIds: {},
  hasRunningAppSync: false,
  activeProfileId: 'default',
  activePageIndex: 0,
  folderStack: [],
  autoSwitchEnabled: true,
  foregroundApp: null,
  buttonStates: {},
  toastMessage: null,
  flashingErrorButtonId: null,
  flashingSuccessButtonId: null,

  hydrate: async () => {
    if (get().hydrated) return;

    let deviceId = await secureGet(DEVICE_ID_KEY);
    if (!deviceId) {
      deviceId = generateDeviceId();
      await secureSet(DEVICE_ID_KEY, deviceId);
    }

    const rawPairing = await secureGet(PAIRING_KEY);
    let pairing: PairingPayload | null = null;
    if (rawPairing) {
      try {
        pairing = parsePairingQr(rawPairing);
      } catch {
        await secureDelete(PAIRING_KEY);
      }
    }

    set({ hydrated: true, deviceId, pairing });
    if (pairing) {
      const client = ensureClient(set, get);
      client.connect(pairing, deviceId, `Mobile (${Platform.OS})`);
    }
  },

  pairAndConnect: async (payload) => {
    let deviceId = get().deviceId;
    if (!deviceId) {
      deviceId = generateDeviceId();
      await secureSet(DEVICE_ID_KEY, deviceId);
    }
    await secureSet(PAIRING_KEY, JSON.stringify(payload));
    set({ pairing: payload, deviceId, config: null, toastMessage: null });

    const client = ensureClient(set, get);
    client.connect(payload, deviceId, `Mobile (${Platform.OS})`);
  },

  reconnect: () => {
    const { pairing, deviceId } = get();
    if (!pairing || !deviceId) return;
    const client = ensureClient(set, get);
    client.connect(pairing, deviceId, `Mobile (${Platform.OS})`);
  },

  syncOnForeground: () => {
    const { pairing, deviceId } = get();
    if (!pairing || !deviceId) return;
    const client = ensureClient(set, get);
    client.syncOnForeground();
  },

  unpair: async () => {
    socketClient?.disconnect(true);
    await secureDelete(PAIRING_KEY);
    set({
      pairing: null,
      config: null,
      appIcons: {},
      buttonStates: {},
      folderStack: [],
      status: 'disconnected',
      statusDetail: null,
      toastMessage: null,
    });
  },

  triggerButton: async (buttonId, trigger = 'tap', paramsOverride) => {
    try {
      await Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
    } catch {
      // Haptics unavailable on simulator/web
    }

    const client = ensureClient(set, get);
    try {
      const result = await client.runAction(buttonId, trigger, paramsOverride);
      if (result.ok) {
        flashButtonSuccess(set, buttonId);
      } else {
        flashButtonError(set, buttonId);
        showErrorToast(set, result.error ?? 'Action failed on companion');
        try {
          await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
        } catch {
          // Ignore haptics errors
        }
      }
    } catch (err) {
      flashButtonError(set, buttonId);
      showErrorToast(set, err instanceof Error ? err.message : 'Failed to run action');
      try {
        await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      } catch {
        // Ignore haptics errors
      }
    }
  },

  dismissToast: () => set({ toastMessage: null }),

  setActiveProfile: (profileId) =>
    set({ activeProfileId: profileId, activePageIndex: 0, folderStack: [] }),

  setActivePageIndex: (index) => set({ activePageIndex: index, folderStack: [] }),

  openFolder: (buttonId) =>
    set((prev) => ({ folderStack: [...prev.folderStack, buttonId] })),

  popFolder: () =>
    set((prev) => ({ folderStack: prev.folderStack.slice(0, -1) })),

  setAutoSwitchEnabled: (enabled) => set({ autoSwitchEnabled: enabled }),
}));

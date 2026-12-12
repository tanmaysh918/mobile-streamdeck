/**
 * Shared TypeScript protocol & config types synchronized with companion/mobile_deck/{protocol,config}.py
 */

export const PROTOCOL_VERSION = '1.0';
export const CURRENT_SCHEMA_VERSION = 1;

export type PlatformName = 'macos' | 'windows' | 'linux';
export type ActionTrigger = 'tap' | 'long_press';
export type ToggleStateSource = 'local' | 'mic_mute' | 'speaker_mute' | 'dnd' | 'dark_mode';

export interface GridPosition {
  row: number;
  col: number;
  rowSpan: number;
  colSpan: number;
}

export interface ButtonIcon {
  kind: 'material' | 'emoji' | 'image';
  value: string;
}

export interface ButtonColors {
  background: string;
  text: string;
}

export interface ActionSpec {
  type: string;
  params: Record<string, unknown>;
}

export interface ToggleStateSpec {
  label: string;
  icon: ButtonIcon;
  colors: ButtonColors;
  action: ActionSpec;
}

export interface ToggleSpec {
  onState: ToggleStateSpec;
  offState: ToggleStateSpec;
  stateSource: ToggleStateSource;
}

export interface ButtonConfig {
  id: string;
  position: GridPosition;
  label: string;
  icon: ButtonIcon;
  colors: ButtonColors;
  action: ActionSpec;
  longPressAction?: ActionSpec | null;
  toggle?: ToggleSpec | null;
}

export interface PageConfig {
  id: string;
  name: string;
  rows: number;
  cols: number;
  buttons: ButtonConfig[];
}

export interface ProfileConfig {
  id: string;
  name: string;
  linkedAppIds: string[];
  pages: PageConfig[];
}

export interface PairedDevice {
  deviceId: string;
  deviceName?: string | null;
  pairedAt: string;
  revoked: boolean;
}

export interface SecurityClientConfig {
  pairedDevices: PairedDevice[];
  scriptsEnabled: boolean;
  maxActionsPerWindow: number;
  rateWindowSeconds: number;
}

export interface ServerSettings {
  host: string;
  port: number;
  serverName: string;
  autostart: boolean;
  tlsEnabled: boolean;
  relayEnabled?: boolean;
  relayUrl?: string;
  relayRoomId?: string;
}

export interface DeckConfig {
  schemaVersion: number;
  server: ServerSettings;
  security: SecurityClientConfig;
  activeProfileId: string;
  profiles: ProfileConfig[];
}

export interface PairingPayload {
  host: string;
  port: number;
  token: string;
  serverName?: string;
  tls?: boolean;
  certFingerprint?: string;
  relayUrl?: string;
}

// --- WebSocket Messages ---

export interface HelloMessage {
  type: 'hello';
  id?: string | null;
  protocolVersion: string;
  serverName: string;
  platform: PlatformName;
  requiresAuth: boolean;
}

export interface AuthMessage {
  type: 'auth';
  id?: string | null;
  token: string;
  deviceId: string;
  deviceName?: string | null;
}

export interface AuthOkMessage {
  type: 'auth_ok';
  id?: string | null;
  deviceId: string;
  serverVersion: string;
}

export interface AuthFailMessage {
  type: 'auth_fail';
  id?: string | null;
  reason: string;
}

export interface PingMessage {
  type: 'ping';
  id?: string | null;
  clientTime?: number | null;
}

export interface PongMessage {
  type: 'pong';
  id?: string | null;
  clientTime?: number | null;
  serverTime: number;
}

export interface GetConfigMessage {
  type: 'get_config';
  id?: string | null;
}

export interface ConfigMessage {
  type: 'config';
  id?: string | null;
  config: DeckConfig;
  appIcons?: Record<string, string>;
  runningAppIds?: string[];
}

export interface UpdateConfigMessage {
  type: 'update_config';
  id?: string | null;
  config: DeckConfig;
}

export interface RunActionMessage {
  type: 'run_action';
  id?: string | null;
  buttonId: string;
  trigger: ActionTrigger;
  paramsOverride?: Record<string, unknown> | null;
}

export interface ActionResultMessage {
  type: 'action_result';
  id?: string | null;
  buttonId: string;
  ok: boolean;
  error?: string | null;
}

export interface StateUpdateMessage {
  type: 'state_update';
  id?: string | null;
  buttonId: string;
  state: {
    active?: boolean;
    label?: string;
    value?: string | number | null;
    [key: string]: unknown;
  };
}

export interface ForegroundAppMessage {
  type: 'foreground_app';
  id?: string | null;
  appId: string;
  title: string;
}

export interface ListAppsMessage {
  type: 'list_apps';
  id?: string | null;
}

export interface AppDescriptor {
  appId: string;
  name: string;
  running: boolean;
  iconDataUri?: string | null;
}

export interface AppsMessage {
  type: 'apps';
  id?: string | null;
  apps: AppDescriptor[];
}

export interface ErrorMessage {
  type: 'error';
  id?: string | null;
  code: string;
  message: string;
}

export type ClientMessage =
  | AuthMessage
  | PingMessage
  | GetConfigMessage
  | UpdateConfigMessage
  | RunActionMessage
  | ListAppsMessage;

export type ServerMessage =
  | HelloMessage
  | AuthOkMessage
  | AuthFailMessage
  | PongMessage
  | ConfigMessage
  | ActionResultMessage
  | StateUpdateMessage
  | ForegroundAppMessage
  | AppsMessage
  | ErrorMessage;

# Mobile Stream Deck — WebSocket Protocol

Version: `1.0`  
Transport: JSON text frames over WebSocket (`ws://<lan-ip>:<port>/ws` or `wss://` when TLS is enabled).

All messages use a common envelope with a `type` discriminator, an optional `id` for request/response correlation, and a `timestamp` (UTC ISO-8601 or Unix epoch milliseconds).

```json
{
  "type": "message_type",
  "id": "optional-correlation-uuid",
  "timestamp": 1733856000000
}
```

## Connection & Authentication Lifecycle

1. **Client connects** to `/ws`.
2. **Server sends `hello`** (or client sends `hello` first; server immediately advertises its capabilities and protocol version):
   ```json
   {
     "type": "hello",
     "protocolVersion": "1.0",
     "serverName": "My MacBook",
     "platform": "macos",
     "requiresAuth": true
   }
   ```
3. **Client sends `auth`** within the auth timeout (10 seconds):
   ```json
   {
     "type": "auth",
     "id": "1",
     "token": "<pairing-token>",
     "deviceId": "ios-uuid-or-install-id",
     "deviceName": "iPhone 15 Pro"
   }
   ```
4. **Server responds** with `auth_ok` or `auth_fail`:
   - `auth_ok`:
     ```json
     {
       "type": "auth_ok",
       "id": "1",
       "deviceId": "ios-uuid-or-install-id",
       "serverVersion": "0.1.0"
     }
     ```
   - `auth_fail` (server closes the socket with code `4001`):
     ```json
     {
       "type": "auth_fail",
       "id": "1",
       "reason": "Invalid or revoked pairing token"
     }
     ```

Any non-`auth` message received before authentication succeeds results in `auth_fail` and connection termination (`4001`).

## Core Messages

### `ping` / `pong` (Heartbeat)
- Client -> Server:
  ```json
  { "type": "ping", "id": "hb-1", "clientTime": 1733856000000 }
  ```
- Server -> Client:
  ```json
  { "type": "pong", "id": "hb-1", "clientTime": 1733856000000, "serverTime": 1733856000005 }
  ```

### `get_config` / `config` / `update_config`
- Client -> Server (`get_config`):
  ```json
  { "type": "get_config", "id": "cfg-1" }
  ```
- Server -> Client (`config`):
  ```json
  { "type": "config", "id": "cfg-1", "config": { "schemaVersion": 1, "profiles": [] } }
  ```
- Client -> Server (`update_config`, Milestone 5+):
  ```json
  { "type": "update_config", "id": "cfg-2", "config": { "schemaVersion": 1, "profiles": [] } }
  ```

### `run_action` / `action_result`
- Client -> Server (`run_action`):
  ```json
  {
    "type": "run_action",
    "id": "act-1",
    "buttonId": "btn-copy",
    "trigger": "tap",
    "paramsOverride": { "level": 60 }
  }
  ```
  `trigger` may be `"tap"` (default) or `"long_press"`. `paramsOverride` is optional and only applied by actions that explicitly accept runtime values (such as `media` `set_volume`).
- Server -> Client (`action_result`):
  ```json
  {
    "type": "action_result",
    "id": "act-1",
    "buttonId": "btn-copy",
    "ok": true,
    "error": null
  }
  ```
  On rate limit or failure, `ok` is `false` and `error` contains a human-readable message.

### `state_update` (Milestone 4+, Server -> Client)
Pushed by the companion for synced toggles and live-info buttons:
```json
{
  "type": "state_update",
  "buttonId": "btn-mic-mute",
  "state": { "active": true, "label": "Muted", "value": null }
}
```

### `foreground_app` (Milestone 5+, Server -> Client)
Pushed when the OS foreground application changes, enabling auto profile switching:
```json
{
  "type": "foreground_app",
  "appId": "com.microsoft.VSCode",
  "title": "server.py — streamdeck"
}
```

### `list_apps` / `apps` (Milestone 3+)
- Client -> Server (`list_apps`):
  ```json
  { "type": "list_apps", "id": "apps-1" }
  ```
- Server -> Client (`apps`):
  ```json
  {
    "type": "apps",
    "id": "apps-1",
    "apps": [
      { "appId": "com.google.Chrome", "name": "Google Chrome", "running": true }
    ]
  }
  ```

### `error`
Sent on malformed JSON, validation failures, or unexpected protocol errors:
```json
{
  "type": "error",
  "id": "optional",
  "code": "validation_error",
  "message": "Invalid message payload"
}
```

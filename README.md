# Mobile Stream Deck

Turn your iOS or Android phone into a customizable Stream Deck over your local Wi-Fi network.

## Architecture

- `/companion` — Python 3.11+ FastAPI + WebSocket companion server, `pystray` system tray, mDNS (`_mobiledeck._tcp`), web config UI (`/config`), pairing QR page (`/qr`), OS platform adapters (`macos`, `windows`, `linux`), and auto-discovered action registry.
- `/mobile` — Expo (React Native + TypeScript + Zustand) mobile app with QR/manual pairing, `SecureStore` token persistence, portrait/landscape responsive grids, haptic feedback, keep-awake, drag-to-reorder edit mode, folders, profiles/pages, and live-info tiles.
- `/shared` — Synchronized WebSocket protocol schema (`protocol.schema.json`) and TypeScript types (`protocol.ts`).
- `PROTOCOL.md` — Typed WebSocket protocol specification.

## Quick Start

### 1. Desktop Companion

**macOS (via Homebrew Python 3.11+):**
```zsh
cd companion
/opt/homebrew/bin/python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,metrics]"
mobile-deck
```

**Windows 11 (PowerShell):**
```powershell
cd companion
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev,metrics]" pywin32 pycaw psutil
mobile-deck
```

**Linux (X11 recommended):**
```bash
sudo apt install xdotool wmctrl pulseaudio-utils xclip
cd companion
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,metrics]"
mobile-deck
```

Useful companion flags:
- `mobile-deck --no-tray` — Run headless without a menu bar/system tray icon.
- `mobile-deck --tls` — Enable self-signed TLS (`wss://` / `https://`) with SHA-256 fingerprint included in the pairing QR payload.
- `mobile-deck --show-token` — Print the pairing payload & QR code and exit.

### 2. Mobile App (Expo)

```zsh
cd mobile
npm install
npm run typecheck
npx expo start
```

Open Expo Go (or an EAS dev build) on your phone on the **same Wi-Fi network** and scan the QR code printed in the terminal or at `http://127.0.0.1:8475/qr`.

### 3. Web Config UI (Big Screen Editing)

Open `http://127.0.0.1:8475/config` on your desktop (accessible from localhost only). Edits, JSON imports, and grid changes sync live to all connected phones.

## OS Permissions & Limitations

### macOS
- **Accessibility:** Required for `hotkey`, `type_text`, and media keys. Enable your terminal (or packaged `MobileDeckCompanion.app`) under **System Settings → Privacy & Security → Accessibility**.
- **Automation (`System Events`):** Prompted on first AppleScript call (`list_apps`, volume, `lock_screen`, `dark_mode`). Allow under **System Settings → Privacy & Security → Automation**.
- **Do Not Disturb / Focus:** macOS reads Focus status from `~/Library/DoNotDisturb/DB/Assertions.json`. To toggle Focus from macOS, create Shortcuts named `"Turn On Do Not Disturb"` / `"Turn Off Do Not Disturb"` (or `"Toggle Do Not Disturb"`) in Apple Shortcuts; otherwise the button tracks state locally.

### Windows 11
- **UAC / UIPI:** Windows blocks synthetic keystrokes (`SendInput`) sent from a standard-privilege companion into an elevated (Administrator) window.
- **Audio & Window Enumeration:** Install `pywin32`, `pycaw`, and `psutil` for full app switching and per-level volume control.

### Linux
- **X11 vs Wayland:** X11 supports `xdotool`, `wmctrl`, and `xclip` fully. On Wayland, global key injection and cross-app window focusing/reading are restricted by the compositor—the Linux adapter detects Wayland (`XDG_SESSION_TYPE=wayland` / `WAYLAND_DISPLAY`) and degrades gracefully with explicit errors while keeping `pactl`, `playerctl`, and `xdg-open` working.

### Mobile (iOS / Android)
- **Backgrounding:** iOS suspends WebSocket sockets quickly when backgrounded; `expo-keep-awake` keeps the deck active while open, and exponential-backoff reconnect re-establishes the session on foreground return.
- **mDNS Discovery:** Custom Expo Dev Builds include `NSLocalNetworkUsageDescription` and `_mobiledeck._tcp` Bonjour entries in `app.json`. QR code pairing works in both Expo Go and custom dev builds.

## Security Model

- **LAN-Only:** WebSocket connections reject non-private/non-loopback IPs (`4003`); `/config` and `/api/*` admin routes accept loopback (`127.0.0.1` / `::1`) only.
- **Pairing & Revocation:** Companion generates a random URL-safe `pairingToken`. The mobile app stores it in `expo-secure-store`. Paired devices can be revoked anytime via `/config` or `POST /api/devices/<id>/revoke`.
- **Rate Limiting & Audit Log:** Actions are sliding-window rate-limited per device and logged as JSON lines to `audit.log` in the OS app-data folder (`~/Library/Application Support/MobileDeck` on macOS).
- **No Arbitrary RCE (`run_script`):** Disabled by default (`security.scriptsEnabled: false`). To allow specific scripts, edit `config.json` on the desktop to set `"scriptsEnabled": true` and add named argument arrays under `"allowedScripts": { "build": ["/path/to/script.sh"] }`.

## Running Tests

**Companion (Pytest):**
```zsh
cd companion
source .venv/bin/activate
pytest -v
```

**Mobile (TypeScript + Jest):**
```zsh
cd mobile
npm run typecheck
npm test
```

## Packaging

### Companion Desktop Binary (PyInstaller)
```zsh
cd companion
source .venv/bin/activate
pip install -e ".[build,metrics]"
python scripts/build_pyinstaller.py
```
Outputs `companion/dist/MobileDeckCompanion` (or `.app` on macOS / `.exe` on Windows).

### Mobile App (EAS Build)
Install EAS CLI (`npm i -g eas-cli && eas login`), then from `/mobile`:
- **Android APK (sideloadable):** `eas build -p android --profile preview`
- **iOS Development Build:** `eas build -p ios --profile development`
- **iOS TestFlight / Store:** `eas build -p ios --profile production` and `eas submit -p ios --profile production`

## Troubleshooting

- **Phone cannot connect after scanning QR:** Ensure both devices are on the same Wi-Fi (not Guest isolation) and macOS Firewall allows incoming Python/uvicorn connections on port `8475`.
- **`macOS Accessibility permission is required`:** Run `open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"`, enable your terminal/Python app, and restart `mobile-deck`.
- **Resetting starter config:** Delete `~/Library/Application Support/MobileDeck/config.json` (macOS), `%APPDATA%\MobileDeck\config.json` (Windows), or `~/.config/mobile-deck/config.json` (Linux) and restart `mobile-deck`.

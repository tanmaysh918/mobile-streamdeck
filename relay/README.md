# Mobile Stream Deck — Cloudflare Workers Relay

Deploy a personal, free-tier Cloudflare Worker + Durable Object WebSocket relay so your phone can control your Mac or Windows PC from anywhere (4G/5G or remote Wi-Fi) without opening home router ports.

## 1. Deploy to Cloudflare

Requires Node.js 18+ and a free Cloudflare account:

```bash
cd relay
npm install
npx wrangler login
npm run deploy
```

Wrangler prints your worker URL, e.g.:

```
https://mobile-deck-relay.<your-subdomain>.workers.dev
```

## 2. Enable in Desktop Companion

1. Open **Mobile Stream Deck Studio** on your computer → **Settings** (gear icon).
2. Under **Cloudflare Workers Relay (Remote Access)**, paste your `https://...workers.dev` URL and click **Enable & Connect**.
3. Wait a second until it shows **Connected to Cloudflare Worker**.
4. Open **Show Pairing QR** and re-scan the QR code on your phone (or enter the `wss://.../ws?room=...&role=mobile` Relay URL in Manual pairing).

## How Security Works

- **Room Secret**: Your Desktop Companion generates a high-entropy `relayRoomId` and `relaySecret`. Only a desktop presenting the matching `relaySecret` (stored hashed inside the Durable Object) can claim `role=desktop` for your room.
- **End-to-End Companion Auth**: Your Mobile app still performs the `hello → auth (pairingToken) → auth_ok` handshake and device revocation checks directly with your Desktop Companion through the relay.
- **Automatic LAN-First Failover**: When both LAN IP and Cloudflare Relay URL are stored on your phone, the phone tries fast LAN first (~3s timeout) and seamlessly fails over to the Cloudflare Relay when you're off Wi-Fi.

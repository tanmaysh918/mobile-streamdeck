# TapDeck — Cloudflare Workers Relay (`tapdeck.dpdns.org`)

Deploy a personal Cloudflare Worker + Durable Object WebSocket relay so your phone can control your Mac or Windows PC from anywhere (4G/5G or remote Wi-Fi) without opening home router ports.

## 1. Deploy to Cloudflare

Requires Node.js 18+ and a free Cloudflare account:

```bash
cd relay
npm install
npx wrangler login
npm run deploy
```

## 2. Attach Your Custom Domain (`tapdeck.dpdns.org`)

1. Add `tapdeck.dpdns.org` in your Cloudflare Dashboard (point nameservers / DNS at DigitalPlat `dpdns.org` as instructed by Cloudflare).
2. In **Workers & Pages** → **`tapdeck`** → **Settings** → **Domains & Routes** → **+ Add** → **Custom Domain**: enter `tapdeck.dpdns.org`.
3. Cloudflare automatically provisions TLS and routes `https://tapdeck.dpdns.org` (`wss://tapdeck.dpdns.org`) to this Worker.

## 3. Enable in TapDeck Desktop

1. Open **TapDeck Studio** on your computer → **Settings**.
2. Under **Cloudflare Workers Relay (Remote Access)**, enter `https://tapdeck.dpdns.org` and click **Enable & Connect**.
3. Wait until it shows **Connected to Cloudflare Worker**.
4. Click **Show Pairing QR** and re-scan the QR code on your phone (your phone will automatically use fast LAN Wi-Fi at home and fail over to `wss://tapdeck.dpdns.org` away from home).

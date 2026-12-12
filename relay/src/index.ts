import { DurableObject } from "cloudflare:workers";

export interface Env {
  DECK_ROOMS: DurableObjectNamespace<DeckRoom>;
}

interface SocketAttachment {
  role: "desktop" | "mobile";
  connId?: string;
}

interface DesktopRelayPacket {
  _relay: "send" | "close_client" | "ping";
  connId?: string;
  data?: string;
  code?: number;
  reason?: string;
}

const SECRET_HASH_KEY = "desktopSecretHash";

async function sha256Hex(value: string): Promise<string> {
  const bytes = new TextEncoder().encode(value);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function normalizeMessageData(message: string | ArrayBuffer): string {
  if (typeof message === "string") {
    return message;
  }
  return new TextDecoder().decode(message);
}

/**
 * Durable Object coordinating one desktop companion and its paired mobile clients.
 * Uses Cloudflare WebSocket Hibernation API so idle connections incur minimal usage.
 */
export class DeckRoom extends DurableObject<Env> {
  async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);
    const upgrade = request.headers.get("Upgrade");
    if (!upgrade || upgrade.toLowerCase() !== "websocket") {
      return new Response("Expected WebSocket upgrade", { status: 426 });
    }

    const role = url.searchParams.get("role");
    if (role === "desktop") {
      return this.handleDesktopJoin(url);
    }
    if (role === "mobile") {
      return this.handleMobileJoin();
    }
    return new Response("Query param role must be 'desktop' or 'mobile'", { status: 400 });
  }

  private async handleDesktopJoin(url: URL): Promise<Response> {
    const secret = (url.searchParams.get("secret") ?? "").trim();
    if (secret.length < 12) {
      return new Response("Missing or short room secret", { status: 403 });
    }

    const incomingHash = await sha256Hex(secret);
    const storedHash = await this.ctx.storage.get<string>(SECRET_HASH_KEY);
    if (storedHash && storedHash !== incomingHash) {
      return new Response("Invalid relay room secret", { status: 403 });
    }
    if (!storedHash) {
      await this.ctx.storage.put(SECRET_HASH_KEY, incomingHash);
    }

    // Close any stale desktop socket cleanly before accepting the replacement.
    for (const prevDesktop of this.ctx.getWebSockets("desktop")) {
      try {
        prevDesktop.close(1000, "Replaced by new desktop connection");
      } catch {
        // Ignore already-closing socket
      }
    }
    // Force any existing mobile clients to re-handshake with the new desktop session.
    for (const prevMob of this.ctx.getWebSockets("mobile")) {
      try {
        prevMob.close(4004, "Desktop companion restarted");
      } catch {
        // Ignore already-closing socket
      }
    }

    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server, ["desktop"]);
    server.serializeAttachment({ role: "desktop" } satisfies SocketAttachment);

    return new Response(null, { status: 101, webSocket: client });
  }

  private handleMobileJoin(): Response {
    const desktops = this.ctx.getWebSockets("desktop");
    const activeDesktop = desktops[0];
    if (!activeDesktop) {
      return new Response("Desktop companion is offline", { status: 503 });
    }

    const connId = crypto.randomUUID();
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server, ["mobile", `m:${connId}`]);
    server.serializeAttachment({ role: "mobile", connId } satisfies SocketAttachment);

    try {
      activeDesktop.send(JSON.stringify({ _relay: "client_open", connId }));
    } catch {
      try {
        server.close(1011, "Desktop companion unavailable");
      } catch {
        // Ignore
      }
    }

    return new Response(null, { status: 101, webSocket: client });
  }

  async webSocketMessage(ws: WebSocket, message: string | ArrayBuffer): Promise<void> {
    const meta = ws.deserializeAttachment() as SocketAttachment | null;
    if (!meta) return;

    const text = normalizeMessageData(message);
    if (meta.role === "desktop") {
      let pkt: DesktopRelayPacket;
      try {
        pkt = JSON.parse(text) as DesktopRelayPacket;
      } catch {
        return;
      }

      if (pkt._relay === "ping") {
        ws.send(JSON.stringify({ _relay: "pong" }));
        return;
      }

      if (!pkt.connId) return;
      const targets = this.ctx.getWebSockets(`m:${pkt.connId}`);
      const target = targets[0];
      if (!target) return;

      if (pkt._relay === "send" && typeof pkt.data === "string") {
        try {
          target.send(pkt.data);
        } catch {
          // Mobile socket will emit close
        }
      } else if (pkt._relay === "close_client") {
        try {
          target.close(pkt.code ?? 1000, pkt.reason ?? "Closed by companion");
        } catch {
          // Ignore
        }
      }
      return;
    }

    if (meta.role === "mobile" && meta.connId) {
      const desktop = this.ctx.getWebSockets("desktop")[0];
      if (!desktop) {
        try {
          ws.close(4004, "Desktop companion disconnected");
        } catch {
          // Ignore
        }
        return;
      }
      try {
        desktop.send(
          JSON.stringify({
            _relay: "client_msg",
            connId: meta.connId,
            data: text,
          })
        );
      } catch {
        try {
          ws.close(4004, "Desktop companion unavailable");
        } catch {
          // Ignore
        }
      }
    }
  }

  async webSocketClose(ws: WebSocket, _code: number, _reason: string, _wasClean: boolean): Promise<void> {
    this.cleanupSocket(ws);
  }

  async webSocketError(ws: WebSocket, _error: unknown): Promise<void> {
    this.cleanupSocket(ws);
  }

  private cleanupSocket(ws: WebSocket): void {
    const meta = ws.deserializeAttachment() as SocketAttachment | null;
    if (!meta) return;

    if (meta.role === "desktop") {
      // Only notify/disconnect mobile clients if no other active desktop socket took over.
      const remainingDesktops = this.ctx.getWebSockets("desktop").filter((s) => s !== ws);
      if (remainingDesktops.length === 0) {
        for (const mob of this.ctx.getWebSockets("mobile")) {
          try {
            mob.close(4004, "Desktop companion disconnected");
          } catch {
            // Ignore
          }
        }
      }
      return;
    }

    if (meta.role === "mobile" && meta.connId) {
      const desktop = this.ctx.getWebSockets("desktop")[0];
      if (desktop) {
        try {
          desktop.send(JSON.stringify({ _relay: "client_close", connId: meta.connId }));
        } catch {
          // Ignore
        }
      }
    }
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (url.pathname === "/health") {
      return Response.json({ ok: true, service: "mobile-deck-relay" });
    }

    if (url.pathname === "/ws") {
      const room = (url.searchParams.get("room") ?? "").trim();
      if (!/^[A-Za-z0-9_-]{8,96}$/.test(room)) {
        return new Response("Invalid or missing room ID", { status: 400 });
      }
      const id = env.DECK_ROOMS.idFromName(room);
      const stub = env.DECK_ROOMS.get(id);
      return stub.fetch(request);
    }

    return new Response("Mobile Stream Deck Cloudflare Relay. Connect via /ws.", {
      status: 200,
      headers: { "content-type": "text/plain; charset=utf-8" },
    });
  },
};

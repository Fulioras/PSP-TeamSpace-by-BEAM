import { AppState, type AppStateStatus } from "react-native";
import { refreshAccessToken, session, tokenExpiresWithin } from "../api/client";
import { WEBSOCKET_URL } from "../config";

export type ServerEvent = { event: string; occurredAt: string; data: Record<string, any> };
type Handler = (event: ServerEvent) => void;
type Timer = ReturnType<typeof setTimeout>;

const BACKOFF = [1000, 2000, 5000, 10000, 30000];
/** Spec 7.1 Heartbeat: a connection silent for 30 s is lost. */
const SILENCE_LIMIT = 30_000;

/** React Native's WebSocket takes headers as a third argument; the DOM typings do not know it. */
type NativeWebSocket = new (url: string, protocols: string[] | null, options: { headers: Record<string, string> }) => WebSocket;

/**
 * The app's single WebSocket (spec 7.1). Native clients send the JWT in the Authorization header, so the token
 * never appears in a URL. The connection is closed while the app is in the background (the user is then reached
 * by push notifications) and opened again, with a reload of the current state, when it returns (spec 2.7.2).
 */
export class RealtimeConnection {
  private socket: WebSocket | null = null;
  private attempt = 0;
  private wanted = false;
  private foreground = AppState.currentState === "active";
  private retryTimer: Timer | undefined;
  private silenceTimer: Timer | undefined;
  private handlers = new Set<Handler>();
  private appState = AppState.addEventListener("change", (state) => this.onAppState(state));

  start() {
    if (this.wanted) return;
    this.wanted = true;
    this.open();
  }

  stop() {
    this.wanted = false;
    this.close();
  }

  subscribe(handler: Handler) {
    this.handlers.add(handler);
    return () => {
      this.handlers.delete(handler);
    };
  }

  send(action: string, data: Record<string, unknown>) {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify({ action, data }));
  }

  private onAppState(state: AppStateStatus) {
    const foreground = state === "active";
    if (foreground === this.foreground) return;
    this.foreground = foreground;
    if (!foreground) this.close();
    else if (this.wanted) {
      this.attempt = 0;
      this.open();
    }
  }

  private close() {
    clearTimeout(this.retryTimer);
    clearTimeout(this.silenceTimer);
    const socket = this.socket;
    this.socket = null;
    if (socket) {
      socket.onclose = null;
      socket.onmessage = null;
      socket.close(1000);
    }
  }

  private open() {
    const token = session.token;
    if (!token || !this.wanted || !this.foreground || this.socket) return;
    const Socket = WebSocket as unknown as NativeWebSocket;
    const socket = new Socket(WEBSOCKET_URL, null, { headers: { Authorization: `Bearer ${token}` } });
    this.socket = socket;
    this.watchSilence(socket);
    socket.onmessage = (message) => {
      this.watchSilence(socket);
      let event: ServerEvent;
      try {
        event = JSON.parse(String(message.data)) as ServerEvent;
      } catch {
        return;
      }
      if (event.event === "connection.ready") this.attempt = 0;
      this.handlers.forEach((handler) => handler(event));
    };
    socket.onclose = async (close) => {
      if (this.socket !== socket) return;
      this.socket = null;
      clearTimeout(this.silenceTimer);
      if (!this.wanted || close.code === 1000) return;
      // A handshake rejected with HTTP 401 (expired token) surfaces as 1006, so refresh then only if the token is stale.
      const expired = close.code === 1006 && !!session.token && tokenExpiresWithin(session.token, 30);
      if (close.code === 4401 || expired) await refreshAccessToken();
      this.scheduleReconnect();
    };
  }

  private watchSilence(socket: WebSocket) {
    clearTimeout(this.silenceTimer);
    this.silenceTimer = setTimeout(() => {
      if (this.socket !== socket) return;
      this.socket = null;
      socket.onclose = null;
      socket.onmessage = null;
      socket.close(4000, "No frames for 30 s");
      this.scheduleReconnect();
    }, SILENCE_LIMIT);
  }

  private scheduleReconnect() {
    if (!this.wanted || !this.foreground) return;
    const base = BACKOFF[Math.min(this.attempt, BACKOFF.length - 1)];
    this.attempt += 1;
    const jitter = base * 0.2 * Math.random();
    clearTimeout(this.retryTimer);
    this.retryTimer = setTimeout(() => this.open(), base + jitter);
  }
}

export const realtime = new RealtimeConnection();

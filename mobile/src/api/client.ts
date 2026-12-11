import * as SecureStore from "expo-secure-store";
import createClient, { type Middleware } from "openapi-fetch";
import { API_BASE } from "../config";
import type { components, paths } from "./schema";

type S = components["schemas"];
export type UserRef = S["UserRef"];
export type Me = S["Me"];
export type Role = S["Role"];
export type Team = S["Team"];
export type TeamListItem = S["TeamListItem"];
export type Member = S["Member"];
export type Task = S["Task"];
export type TaskStatus = S["TaskStatus"];
export type Channel = S["Channel"];
export type Message = S["Message"];
export type ReactionSummary = S["ReactionSummary"];
export type PinListItem = S["PinListItem"];
export type NotificationItem = S["NotificationItem"];
export type UnreadChannel = S["UnreadChannel"];
export type SearchResult = S["SearchResult"];
export type Availability = S["Availability"];
export type AuthTokens = S["AuthTokens"];

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public body: Record<string, unknown> = {},
    public retryAfter?: number,
  ) {
    super(message);
  }
}

const REFRESH_KEY = "teamspace.refreshToken";

type Listener = (token: string | null) => void;
let accessToken: string | null = null;
const listeners = new Set<Listener>();

/**
 * The access token lives only in memory; the refresh token (30 days) is kept in the device's secure storage
 * (Keychain / Keystore), so the app stays signed in after a restart.
 */
export const session = {
  get token() {
    return accessToken;
  },
  set(token: string | null) {
    accessToken = token;
    listeners.forEach((listener) => listener(token));
  },
  subscribe(listener: Listener) {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
  refreshToken: () => SecureStore.getItemAsync(REFRESH_KEY),
  async start(tokens: { accessToken?: string; refreshToken?: string }) {
    if (tokens.refreshToken) await SecureStore.setItemAsync(REFRESH_KEY, tokens.refreshToken);
    session.set(tokens.accessToken ?? null);
  },
  async end() {
    await SecureStore.deleteItemAsync(REFRESH_KEY);
    session.set(null);
  },
};

export function tokenExpiresWithin(token: string, seconds: number): boolean {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const { exp } = JSON.parse(atob(payload)) as { exp?: number };
    return typeof exp === "number" && exp * 1000 - Date.now() < seconds * 1000;
  } catch {
    return true;
  }
}

let refreshing: Promise<string | null> | null = null;

async function refreshOnce(): Promise<string | null> {
  const refreshToken = await session.refreshToken();
  if (!refreshToken) {
    session.set(null);
    return null;
  }
  const response = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refreshToken }),
  });
  if (response.ok) {
    const tokens = (await response.json()) as AuthTokens;
    await session.start(tokens);
    return tokens.accessToken ?? null;
  }
  // Rejected: the session is over. Other failures (server down) keep the refresh token for the next try.
  if ([400, 401, 403].includes(response.status)) await session.end();
  return null;
}

/** One refresh at a time: the refresh token rotates, so two parallel refreshes would race. */
export function refreshAccessToken(): Promise<string | null> {
  if (!refreshing) {
    refreshing = refreshOnce()
      .catch(() => null)
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

const pending = new Map<string, Request>();

const authMiddleware: Middleware = {
  async onRequest({ request, id }) {
    let token = accessToken;
    if (token && tokenExpiresWithin(token, 20)) token = (await refreshAccessToken()) ?? token;
    if (token) request.headers.set("Authorization", `Bearer ${token}`);
    pending.set(id, request.clone());
    return request;
  },
  async onResponse({ response, id }) {
    const original = pending.get(id);
    pending.delete(id);
    if (response.status !== 401 || !original || original.url.includes("/auth/")) return response;
    const body = await response.clone().json().catch(() => ({}));
    if (body?.error?.code !== "TOKEN_EXPIRED") return response;
    const token = await refreshAccessToken();
    if (!token) return response;
    original.headers.set("Authorization", `Bearer ${token}`);
    return fetch(original);
  },
};

export const api = createClient<paths>({ baseUrl: API_BASE });
api.use(authMiddleware);

type Result<T> = { data?: T; error?: unknown; response: Response };

export async function unwrap<T>(promise: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await promise;
  if (error !== undefined || !response.ok) {
    const body = (error as { error?: { code?: string; message?: string } & Record<string, unknown> })?.error ?? {};
    throw new ApiError(
      response.status,
      body.code ?? "INTERNAL_ERROR",
      body.message ?? (response.statusText || "Request failed"),
      body,
      Number(response.headers.get("Retry-After")) || undefined,
    );
  }
  return data as T;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const details = (error.body.details as { field: string; issue: string }[] | null) ?? [];
    return details.length ? details.map((d) => `${d.field}: ${d.issue}`).join(", ") : error.message;
  }
  if (error instanceof TypeError) return "Cannot reach the server. Check your connection.";
  return "Something went wrong.";
}

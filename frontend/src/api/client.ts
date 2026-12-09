import createClient, { type Middleware } from "openapi-fetch";
import type { components, paths } from "./schema";

type S = components["schemas"];
export type UserRef = S["UserRef"];
export type Me = S["Me"];
export type Role = S["Role"];
export type Team = S["Team"];
export type TeamListItem = S["TeamListItem"];
export type Member = S["Member"];
export type Invite = S["Invite"];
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
  constructor(public status: number, public code: string, message: string, public body: Record<string, unknown> = {}) {
    super(message);
  }
}

type Listener = (token: string | null) => void;
let accessToken: string | null = null;
const listeners = new Set<Listener>();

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
};

let refreshing: Promise<string | null> | null = null;

export function refreshAccessToken(): Promise<string | null> {
  refreshing ??= fetch("/api/v1/auth/refresh", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
    credentials: "same-origin",
  })
    .then(async (response) => (response.ok ? ((await response.json()) as AuthTokens).accessToken ?? null : null))
    .catch(() => null)
    .then((token) => {
      session.set(token);
      return token;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

const pending = new Map<string, Request>();

const authMiddleware: Middleware = {
  onRequest({ request, id }) {
    if (accessToken) request.headers.set("Authorization", `Bearer ${accessToken}`);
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

export const api = createClient<paths>({ baseUrl: "/api/v1", credentials: "same-origin" });
api.use(authMiddleware);

type Result<T> = { data?: T; error?: unknown; response: Response };

export async function unwrap<T>(promise: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await promise;
  if (error !== undefined || !response.ok) {
    const body = (error as { error?: { code?: string; message?: string } & Record<string, unknown> })?.error ?? {};
    throw new ApiError(response.status, body.code ?? "INTERNAL_ERROR", body.message ?? response.statusText, body);
  }
  return data as T;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const details = (error.body.details as { field: string; issue: string }[] | null) ?? [];
    return details.length ? details.map((d) => `${d.field}: ${d.issue}`).join(", ") : error.message;
  }
  return "Something went wrong.";
}

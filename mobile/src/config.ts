import Constants from "expo-constants";

type Extra = { apiUrl?: string; eas?: { projectId?: string } };
const extra = (Constants.expoConfig?.extra ?? {}) as Extra;

/**
 * Where the API lives, e.g. "https://teamspace.example.com/api/v1". Set EXPO_PUBLIC_API_URL when starting Expo
 * (a phone cannot reach "localhost" of the computer: use the computer's LAN address), or "extra.apiUrl" in app.json.
 */
export const API_BASE = (process.env.EXPO_PUBLIC_API_URL || extra.apiUrl || "http://localhost:8000/api/v1").replace(/\/+$/, "");

/** WebSocket URL of the same API (spec 7.1: {API_BASE}/ws). */
export const WEBSOCKET_URL = `${API_BASE.replace(/^http/, "ws")}/ws`;

/** EAS project id, needed for Expo push tokens (EXPO_PUBLIC_EAS_PROJECT_ID or extra.eas.projectId). */
export const EAS_PROJECT_ID = process.env.EXPO_PUBLIC_EAS_PROJECT_ID || extra.eas?.projectId || Constants.easConfig?.projectId;

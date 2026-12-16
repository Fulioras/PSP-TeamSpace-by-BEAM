import { useSyncExternalStore } from "react";

type Typist = { id: number; displayName: string; until: number };
const TYPING_TTL = 5000;
let state: Record<number, Typist[]> = {};
const listeners = new Set<() => void>();

function emit(next: Record<number, Typist[]>) {
  state = next;
  listeners.forEach((listener) => listener());
}

export const typingStore = {
  start(channelId: number, user: { id: number; displayName: string }) {
    const others = (state[channelId] ?? []).filter((t) => t.id !== user.id);
    emit({ ...state, [channelId]: [...others, { ...user, until: Date.now() + TYPING_TTL }] });
    window.setTimeout(() => typingStore.prune(), TYPING_TTL + 50);
  },
  stop(channelId: number, userId: number) {
    emit({ ...state, [channelId]: (state[channelId] ?? []).filter((t) => t.id !== userId) });
  },
  prune() {
    const now = Date.now();
    emit(Object.fromEntries(Object.entries(state).map(([id, list]) => [id, list.filter((t) => t.until > now)])));
  },
};

export function useTyping(channelId: number): Typist[] {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => state[channelId] ?? EMPTY,
  );
}

const EMPTY: Typist[] = [];

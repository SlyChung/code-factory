// Reconnect delay (ms) after `attempt` consecutive failures (0-based): 1s, 2s, 4s ... capped at 30s.
export const BACKOFF_BASE_MS = 1000;
export const BACKOFF_MAX_MS = 30000;
export function backoffMs(attempt) {
  const n = Math.max(0, Math.floor(attempt) || 0);
  return Math.min(BACKOFF_MAX_MS, BACKOFF_BASE_MS * 2 ** Math.min(n, 16));
}

/**
 * Which test profile the UI acts for. There is no login: the choice is kept in localStorage and sent to
 * the backend with every request as the X-User-Id header, which scopes orders, cart, tickets and
 * attachments to that customer.
 */
export const DEFAULT_USER_ID = "u01";
const KEY = "nova:user";

export function getUserId(): string {
  if (typeof window === "undefined") return DEFAULT_USER_ID;
  try {
    return window.localStorage.getItem(KEY) || DEFAULT_USER_ID;
  } catch {
    return DEFAULT_USER_ID;
  }
}

const EVENT = "nova:user-changed";

export function setUserId(id: string): void {
  try {
    window.localStorage.setItem(KEY, id);
  } catch {}
  window.dispatchEvent(new Event(EVENT));
}

/** For useSyncExternalStore: re-read the profile when it changes here or in another tab. */
export function subscribeUser(onChange: () => void): () => void {
  window.addEventListener(EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

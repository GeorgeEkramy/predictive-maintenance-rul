/** Storage can throw (private windows, blocked cookies, full disk): a preference is not worth a crash. */
export function remember(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // the choice then lasts until the tab closes
  }
}

export function recall(key: string) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

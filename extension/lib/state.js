// The worker can stop at any moment, so everything it must remember is in chrome.storage.
import { cleanSettings } from "./rules.js";

// Not state: this only puts reads and writes in order, so two events never overwrite each other.
let tail = Promise.resolve();
function inOrder(job) {
  const run = tail.then(job);
  tail = run.catch(() => {});
  return run;
}

/** Changes one session value. `change` returns the new value, or undefined to leave it. */
export function update(key, fallback, change) {
  return inOrder(async () => {
    const old = (await chrome.storage.session.get(key))[key] ?? fallback;
    const value = change(old);
    if (value !== undefined) await chrome.storage.session.set({ [key]: value });
  });
}

export function read(key, fallback) {
  return inOrder(async () => (await chrome.storage.session.get(key))[key] ?? fallback);
}

export function forget(keys) {
  return inOrder(() => chrome.storage.session.remove(keys));
}

export async function getSettings() {
  return cleanSettings((await chrome.storage.local.get("settings")).settings);
}

export function changeSettings(change) {
  return inOrder(async () => {
    const settings = await getSettings();
    change(settings);
    await chrome.storage.local.set({ settings: cleanSettings(settings) });
  });
}

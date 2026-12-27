// A small stand-in for the chrome.* API. Only what the extension uses.
export const EXT_ID = "lcdnlmfpgpjejofjobifjiecjiagopkd";

class Event {
  listeners = [];
  addListener(fn, ...rest) { this.listeners.push({ fn, rest }); }
  /** Calls every listener and waits for the promises they return. */
  async fire(...args) { return Promise.all(this.listeners.map(({ fn }) => fn(...args))); }
}

class Area {
  data = {};
  failWrites = false;
  async get(keys) {
    await null;
    if (keys == null) return structuredClone(this.data);
    const names = typeof keys === "string" ? [keys] : Array.isArray(keys) ? keys : Object.keys(keys);
    const out = {};
    for (const name of names) {
      if (name in this.data) out[name] = structuredClone(this.data[name]);
      else if (typeof keys === "object" && !Array.isArray(keys)) out[name] = keys[name];
    }
    return out;
  }
  async set(values) {
    await null;
    if (this.failWrites) throw new Error("QUOTA_BYTES quota exceeded");
    Object.assign(this.data, structuredClone(values));
  }
  async remove(keys) { for (const k of [keys].flat()) delete this.data[k]; }
  async setAccessLevel(level) { this.level = level; }
}

/** app(message) returns `data`, or throws {code}, or returns a promise that never ends. */
export function installChrome({ app = () => ({}), hostMissing = false } = {}) {
  const calls = [];
  const log = (name, result) => async (...args) => {
    calls.push([name, ...args]);
    return typeof result === "function" ? result(...args) : result;
  };
  const items = new Map();
  const mock = {
    calls,
    sent: [], // messages to the native host
    items,
    app,
    hostMissing,
    named: (name) => calls.filter((c) => c[0] === name),
    sentTypes: () => mock.sent.map((m) => m.type),
    cookieList: [],
    stores: [{ id: "0", tabIds: [1] }],
    tabList: [{ id: 1, incognito: false, url: "https://site.example/page", title: "A page" }],
    scriptResult: [],
  };
  const chrome = {
    runtime: {
      id: EXT_ID,
      getURL: (path = "") => `chrome-extension://${EXT_ID}/${path}`,
      getManifest: () => ({ version: "0.1.0" }),
      onInstalled: new Event(), onStartup: new Event(), onMessage: new Event(),
      async sendNativeMessage(host, message) {
        mock.sent.push(JSON.parse(JSON.stringify(message))); // Chrome sends JSON
        if (mock.hostMissing) throw new Error("Specified native messaging host not found.");
        try {
          const data = await mock.app(message, host);
          return { v: 1, id: message.id, ok: true, data };
        } catch (error) {
          if (!error.code) throw error;
          return { v: 1, id: message.id, ok: false, error: { code: error.code, message: error.message ?? "" } };
        }
      },
    },
    storage: { session: new Area(), local: new Area(), onChanged: new Event() },
    downloads: {
      onCreated: new Event(), onDeterminingFilename: new Event(),
      pause: log("pause", (id) => {
        const item = items.get(id);
        if (!item || item.state !== "in_progress") throw new Error("Download must be in progress");
        item.paused = true;
      }),
      resume: log("resume", (id) => { if (items.get(id)) items.get(id).paused = false; }),
      cancel: log("cancel", (id) => {
        const item = items.get(id);
        if (item?.state === "in_progress") item.state = "interrupted";
      }),
      erase: log("erase", ({ id }) => { items.delete(id); return [id]; }),
      search: log("search", ({ id }) => (items.has(id) ? [{ ...items.get(id) }] : [])),
      download: log("download", 99),
    },
    cookies: {
      getAll: log("cookies.getAll", () => structuredClone(mock.cookieList)),
      getAllCookieStores: async () => mock.stores,
    },
    tabs: {
      query: async () => mock.tabList,
      get: async (id) => mock.tabList.find((t) => t.id === id),
      create: log("tabs.create", {}),
      sendMessage: log("tabs.sendMessage", {}),
      onRemoved: new Event(),
    },
    scripting: { executeScript: log("executeScript", () => mock.scriptResult) },
    contextMenus: { onClicked: new Event(), removeAll: log("menus.removeAll"), create: (m) => calls.push(["menus.create", m]) },
    webRequest: { onBeforeRequest: new Event(), onHeadersReceived: new Event() },
    alarms: { onAlarm: new Event(), create: log("alarms.create"), clear: log("alarms.clear") },
    action: { setBadgeText: log("badge"), setBadgeBackgroundColor: log("badgeColor"), setTitle: log("title") },
  };
  globalThis.chrome = chrome;
  mock.chrome = chrome;
  return mock;
}

export const never = () => new Promise(() => {});
export const fail = (code) => Object.assign(new Error(code), { code });

let nextId = 100;
export function addItem(mock, fields = {}) {
  const item = {
    id: nextId++, url: "https://files.example/a.zip", finalUrl: "https://files.example/a.zip",
    referrer: "https://site.example/page", filename: "", mime: "application/zip", totalBytes: 5_000_000,
    state: "in_progress", paused: false, incognito: false, ...fields,
  };
  mock.items.set(item.id, item);
  return { ...item };
}

let run = 0;
/** Starts the service worker again, as Chrome does after it was idle. */
export async function startWorker() {
  await import(`../../extension/background.js?run=${run++}`);
  await new Promise((r) => setTimeout(r, 5));
}

/** Sends a runtime message the way Chrome does and returns the reply. */
export async function send(message, sender) {
  const full = { id: EXT_ID, ...sender };
  const { fn } = globalThis.chrome.runtime.onMessage.listeners.at(-1);
  return new Promise((resolve) => {
    if (fn(message, full, resolve) !== true) resolve(undefined);
  });
}
export const fromPage = (tab = {}, extra = {}) => ({
  tab: { id: 1, incognito: false, url: "https://site.example/page", title: "A page", ...tab },
  frameId: 0, url: "https://site.example/page", ...extra,
});
export const fromExtension = { url: `chrome-extension://${EXT_ID}/popup.html` };

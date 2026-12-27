// Talking to the TezLoad app through the native host. Message rules: docs/PROTOCOL.md.

const HOST = "com.tezload.host"; // must match HOST_NAME in tezload/branding.py

export const LIMITS = {
  reply: 5000, // no answer by then: the browser keeps its download
  name: 500, // how long to wait for the browser's file name
};

const MESSAGES = {
  no_host: "TezLoad is not installed for this browser, or its setup is not finished.",
  app_not_running: "TezLoad is not running. Start the app and try again.",
  timeout: "TezLoad did not answer in time.",
  protected: "This video is protected and can't be downloaded.",
  unsupported_url: "TezLoad can't use this link.",
  unsupported_version: "The app and the extension have different versions. Update both.",
  too_large: "This is too much to send at once.",
};

export function errorText(error) {
  return MESSAGES[error?.code] ?? (String(error?.message ?? "").slice(0, 300) || "Something went wrong in TezLoad.");
}

/** Rejects when the promise takes longer than `ms`. */
export function within(promise, ms) {
  let timer;
  const limit = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error("timeout")), ms);
  });
  return Promise.race([promise, limit]).finally(() => clearTimeout(timer));
}

/** Always resolves: {ok: true, data} or {ok: false, error: {code, message}}. */
export async function askApp(type, fields = {}) {
  const id = crypto.randomUUID();
  let reply;
  try {
    reply = await within(chrome.runtime.sendNativeMessage(HOST, { v: 1, type, id, ...fields }), LIMITS.reply);
  } catch (error) {
    return { ok: false, error: { code: error?.message === "timeout" ? "timeout" : "no_host", message: "" } };
  }
  if (reply?.v !== 1 || reply.id !== id) return { ok: false, error: { code: "internal", message: "" } };
  if (reply.ok === true) return { ok: true, data: reply.data ?? {} };
  return { ok: false, error: { code: String(reply.error?.code ?? "internal"), message: String(reply.error?.message ?? "") } };
}

function browserName() {
  const brands = (navigator.userAgentData?.brands ?? []).map((b) => b.brand);
  return ["Brave", "Microsoft Edge", "Google Chrome", "Chromium"].find((name) => brands.includes(name)) ?? "Unknown";
}

/** Says hello and returns what the popup shows about the app. */
export async function connect() {
  const [hello, settings] = await Promise.all([
    askApp("hello", { extVersion: chrome.runtime.getManifest().version, browser: browserName() }),
    askApp("get_settings"),
  ]);
  if (!hello.ok) return { connected: false, message: errorText(hello.error) };
  return {
    connected: true,
    appVersion: String(hello.data.appVersion ?? ""),
    captureEnabled: settings.ok && settings.data.captureEnabled === true,
  };
}

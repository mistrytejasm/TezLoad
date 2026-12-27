// The quality list: ask the app about the page first, and about detected media only if that fails.
import { askApp, errorText } from "./app.js";
import { cookiesFor } from "./cookies.js";
import { checkChoice, groupFormats } from "./formats.js";
import { isGoodUrl, referrerFor } from "./rules.js";
import { getSettings, read, update } from "./state.js";

const MAX_PROBES = 20;
const MAX_PAGES = 50;
const STOP = new Set(["no_host", "app_not_running", "timeout", "unsupported_version", "protected"]);
const LOST = { code: "not_found", message: "This list is too old. Open it again." };

const failed = (error) => ({ state: "failed", message: errorText(error) });

function candidates(tab, frameUrl, media, mediaId) {
  const rank = (m) => (m.id === mediaId ? 0 : m.kind === "file" ? 2 : 1);
  const best = [...media].sort((a, b) => rank(a) - rank(b)).slice(0, 3);
  const pages = [tab.url, frameUrl].filter((url) => /^https?:/i.test(url ?? ""));
  return [...new Set([...pages, ...best.map((m) => m.url)])].filter(isGoodUrl);
}

/** Tries the next address. Returns {probeId} or {error}. */
async function probeNext(probe) {
  const settings = await getSettings();
  while (probe.queue.length) {
    const url = probe.queue.shift();
    const { tabId, incognito, page } = probe;
    const reply = await askApp("probe_media", {
      url,
      title: probe.title,
      referrer: url === page ? undefined : referrerFor(url, page),
      userAgent: navigator.userAgent,
      cookies: settings.videoSignIn ? await cookiesFor({ url, page, tabId, incognito }) : undefined,
      private: incognito === true,
    });
    if (reply.ok && typeof reply.data.probeId === "string") {
      probe.probeId = reply.data.probeId;
      return true;
    }
    probe.error ??= reply.error ?? { code: "internal" };
    if (STOP.has(reply.error?.code)) {
      probe.error = reply.error;
      return false;
    }
  }
  return false;
}

const save = (token, probe) => update("probes", {}, (all) => {
  all[token] = probe;
  return Object.fromEntries(Object.entries(all).sort((a, b) => b[1].time - a[1].time).slice(0, MAX_PROBES));
});

async function owned(tabId, token) {
  const all = await read("probes", {});
  const probe = typeof token === "string" && Object.hasOwn(all, token) ? all[token] : null;
  return probe?.tabId === tabId ? probe : null;
}

export async function startProbe(tab, frameUrl, mediaId) {
  const media = await read(`media:${tab.id}`, []);
  const probe = {
    tabId: tab.id, incognito: tab.incognito, page: tab.url, title: tab.title?.slice(0, 300) || undefined,
    queue: candidates(tab, frameUrl, media, mediaId), time: Date.now(),
  };
  if (!(await probeNext(probe))) return failed(probe.error ?? { code: "unsupported_url" });
  const token = crypto.randomUUID();
  await save(token, probe);
  return { state: "working", token };
}

export async function getFormats(tabId, token) {
  const probe = await owned(tabId, token);
  if (!probe) return failed(LOST);
  const first = await askApp("media_formats", { probeId: probe.probeId, page: 0 });
  if (!first.ok && first.error.code === "timeout") return { state: "working" }; // asked again in a second
  if (!first.ok && STOP.has(first.error.code)) return failed(first.error);
  if (first.ok && first.data.state === "working") return { state: "working" };
  if (first.ok && first.data.state === "ready") return ready(probe, first.data);

  const error = first.ok ? { code: first.data.code, message: first.data.message } : first.error;
  if (error.code === "protected") return failed(error); // no second try for protected videos
  probe.error ??= error; // the page's own error explains the most
  const again = await probeNext(probe);
  await save(token, probe);
  return again ? { state: "working" } : failed(probe.error);
}

async function ready(probe, data) {
  const formats = [...(data.formats ?? [])];
  for (let page = 1; page < Math.min(data.pages ?? 1, MAX_PAGES); page++) {
    const more = await askApp("media_formats", { probeId: probe.probeId, page });
    if (!more.ok) return failed(more.error); // half a list would hide qualities
    formats.push(...(more.data.formats ?? []));
  }
  const groups = groupFormats(formats);
  if (!groups.length) return failed({ message: "No video or audio was found on this page." });
  return { state: "ready", title: String(data.title ?? "").slice(0, 300), groups };
}

/** The user closed the list, so the app can stop looking. */
export async function cancelProbe(tabId, token) {
  const probe = await owned(tabId, token);
  if (probe) await askApp("cancel_probe", { probeId: probe.probeId });
}

export async function addMedia(tabId, token, choice) {
  const probe = await owned(tabId, token);
  const fields = checkChoice(choice);
  if (!probe || !fields) return { ok: false, message: errorText(LOST) };
  const reply = await askApp("add_media", { probeId: probe.probeId, ...fields });
  return reply.ok && reply.data.accepted === true ? { ok: true } : { ok: false, message: errorText(reply.error) };
}

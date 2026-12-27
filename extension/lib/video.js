// The quality list: ask the app about the page first, and about detected media only if that fails.
import { askApp, errorText } from "./app.js";
import { cookiesFor } from "./cookies.js";
import { checkChoice, groupFormats } from "./formats.js";
import { isGoodUrl, referrerFor } from "./rules.js";
import { getSettings, read, update } from "./state.js";

const MAX_PROBES = 20;
const MAX_PAGES = 50;
const MAX_TRIES = 5;
const KEEP = 25 * 60_000; // the app forgets a look-up after 30 minutes
export const PATIENCE = {
  second: 4000, // the page is slow: also ask about a stream that the browser saw
  page: 15_000, // from now on the answer for that stream is good enough
};
const STOP = new Set(["no_host", "app_not_running", "timeout", "unsupported_version", "protected"]);
const LOST = { code: "not_found", message: "This list is too old. Open it again." };

const failed = (error) => ({ state: "failed", message: errorText(error) });

async function candidates(probe) {
  const media = await read(`media:${probe.tabId}`, []); // read again each time, because players load late
  const rank = (m) => (m.id === probe.mediaId ? 0 : m.kind === "file" ? 2 : 1);
  const best = [...media].sort((a, b) => rank(a) - rank(b)).slice(0, 3);
  const pages = [probe.page, probe.frame].filter((url) => /^https?:/i.test(url ?? ""));
  const all = [...new Set([...pages, ...best.map((m) => m.url)])].filter(isGoodUrl);
  return probe.tried.length < MAX_TRIES ? all.filter((url) => !probe.tried.includes(url)) : [];
}

/** Asks the app about the next address. Returns its probeId, or null when nothing is left. */
async function probeNext(probe) {
  const settings = await getSettings();
  for (let url; (url = (await candidates(probe))[0]);) {
    probe.tried.push(url);
    const { tabId, incognito, page } = probe;
    const reply = await askApp("probe_media", {
      url,
      title: probe.title,
      referrer: url === page ? undefined : referrerFor(url, page),
      userAgent: navigator.userAgent,
      cookies: settings.videoSignIn ? await cookiesFor({ url, page, tabId, incognito }) : undefined,
      private: incognito === true,
    });
    if (reply.ok && typeof reply.data.probeId === "string") return reply.data.probeId;
    probe.error ??= reply.error ?? { code: "internal" };
    if (STOP.has(reply.error?.code)) {
      probe.error = reply.error;
      return null;
    }
  }
  return null;
}

/** `add` is false for a look-up that may be gone: a closed tab must not come back. */
const save = (token, probe, add = false) => update("probes", {}, (all) => {
  if (!add && !Object.hasOwn(all, token)) return undefined;
  all[token] = probe;
  return Object.fromEntries(Object.entries(all).sort((a, b) => b[1].time - a[1].time).slice(0, MAX_PROBES));
});

const drop = (token) => update("probes", {}, (all) => {
  delete all[token];
  return all;
});

async function stop(probe) {
  for (const probeId of [probe.probeId, probe.second]) if (probeId) await askApp("cancel_probe", { probeId });
}

async function owned(tabId, token) {
  const all = await read("probes", {});
  const probe = typeof token === "string" && Object.hasOwn(all, token) ? all[token] : null;
  return probe?.tabId === tabId ? probe : null;
}

/**
 * Starts a look-up, or gives back the one that this page already has.
 * `ahead`: nobody has asked yet, the video has only appeared. `fresh`: do not use an old answer.
 */
export async function startProbe(tab, frame, { mediaId, ahead, fresh } = {}) {
  const settings = await getSettings();
  // Private pages and sign-in cookies are used only after a click.
  if (ahead && (!settings.videoAhead || settings.videoSignIn || tab.incognito)) return { state: "idle" };
  const key = [settings.videoSignIn, mediaId ?? "", tab.url, frame ?? ""].join("\n");
  const mine = Object.entries(await read("probes", {})).filter(([, p]) => p.tabId === tab.id);
  const same = mine.find(([, p]) => p.key === key && Date.now() - p.time < KEEP);
  if (same && !fresh) return { state: "working", token: same[0], ...same[1].answer };
  for (const [token, old] of mine) {
    if (old.answer || (old.page === tab.url && old.key !== key)) continue;
    await drop(token); // the tab shows another page now
    await stop(old);
  }
  if (same) await drop(same[0]);
  const probe = {
    key, tabId: tab.id, incognito: tab.incognito, page: tab.url, frame, mediaId, tried: [],
    title: tab.title?.slice(0, 300) || undefined, time: Date.now(),
  };
  probe.probeId = await probeNext(probe);
  if (!probe.probeId) return failed(probe.error ?? { code: "unsupported_url" });
  const token = crypto.randomUUID();
  await save(token, probe, true);
  return { state: "working", token };
}

/** One question to the app: {state: "working"}, {state: "ready", ...} or {state: "failed", error}. */
async function ask(probeId) {
  const first = await askApp("media_formats", { probeId, page: 0 });
  if (!first.ok) return first.error.code === "timeout" ? { state: "working" } : { state: "failed", error: first.error };
  if (first.data.state === "working") return { state: "working" };
  if (first.data.state === "ready") return ready(probeId, first.data);
  return { state: "failed", error: { code: first.data.code, message: first.data.message } };
}

export async function getFormats(tabId, token) {
  const probe = await owned(tabId, token);
  if (!probe) return failed(LOST);
  if (probe.answer) return probe.answer;
  const end = async (error) => {
    await drop(token);
    return failed(error);
  };
  const finish = async (answer) => {
    await save(token, { ...probe, second: null, answer });
    return answer;
  };

  const page = await ask(probe.probeId);
  if (page.state === "ready") {
    if (probe.second) await askApp("cancel_probe", { probeId: probe.second });
    return finish(page);
  }
  if (page.state === "failed") {
    if (STOP.has(page.error.code)) { // no second try for protected videos
      if (probe.second) await askApp("cancel_probe", { probeId: probe.second });
      return end(page.error);
    }
    probe.error ??= page.error; // the page's own error explains the most
    probe.probeId = probe.second ?? await probeNext(probe);
    probe.second = null;
    if (!probe.probeId) return end(probe.error);
    await save(token, probe);
    return { state: "working" };
  }

  const waited = Date.now() - probe.time;
  if (probe.second) {
    const other = await ask(probe.second);
    if (other.state === "failed") {
      if (STOP.has(other.error.code)) {
        await askApp("cancel_probe", { probeId: probe.probeId });
        return end(other.error);
      }
      probe.second = null;
      await save(token, probe);
    } else if (other.state === "ready" && waited >= PATIENCE.page) {
      await askApp("cancel_probe", { probeId: probe.probeId });
      probe.probeId = probe.second;
      return finish(other);
    }
  } else if (waited >= PATIENCE.second && (await candidates(probe)).length) {
    const { error } = probe;
    probe.second = await probeNext(probe);
    probe.error = error; // only the page's own error counts
    await save(token, probe);
  }
  return { state: "working" };
}

async function ready(probeId, data) {
  const formats = [...(data.formats ?? [])];
  for (let page = 1; page < Math.min(data.pages ?? 1, MAX_PAGES); page++) {
    const more = await askApp("media_formats", { probeId, page });
    if (!more.ok) return { state: "failed", error: more.error }; // half a list would hide qualities
    formats.push(...(more.data.formats ?? []));
  }
  const groups = groupFormats(formats);
  if (!groups.length) return { state: "failed", error: { code: "not_found", message: "No video or audio was found on this page." } };
  return { state: "ready", title: String(data.title ?? "").slice(0, 300), groups };
}

export async function addMedia(tabId, token, choice) {
  const probe = await owned(tabId, token);
  const fields = checkChoice(choice);
  if (!probe || !fields) return { ok: false, message: errorText(LOST) };
  const reply = await askApp("add_media", { probeId: probe.probeId, ...fields });
  if (reply.ok && reply.data.accepted === true) return { ok: true, asking: reply.data.asking === true };
  if (reply.error?.code === "not_found") await drop(token); // the app was started again
  return { ok: false, message: errorText(reply.error) };
}

// Catching browser downloads. The one rule: unless the app says "accepted", the browser keeps the file.
import { askApp, LIMITS, within } from "./app.js";
import { cookiesFor } from "./cookies.js";
import { isBlocked, isGoodUrl, rulesAllow, withoutHash } from "./rules.js";
import { getSettings, read, update } from "./state.js";

const POST_LIFE = 10 * 60_000;
const CLICK_LIFE = 10_000; // Alt+click on something without a link
const LINK_LIFE = 2 * 60_000; // Alt+click on exactly this link
const DONE_LIFE = 60_000;

// Running work only. A stopped worker loses it, and recover() then resumes the browser's download.
const jobs = new Map();

function jobFor(item) {
  let job = jobs.get(item.id);
  if (!job) {
    job = {};
    const name = new Promise((resolve) => { job.gotName = resolve; });
    job.done = handle(item, name).catch(() => {});
    jobs.set(item.id, job);
    job.done.then(() => setTimeout(() => jobs.delete(item.id), DONE_LIFE).unref?.());
  }
  return job;
}

export function onCreated(item) {
  return jobFor(item).done;
}

/** Fires before a "Save As" window opens. That window waits until suggest() is called. */
export function onDeterminingFilename(item, suggest) {
  const job = jobFor(item);
  job.gotName(item);
  job.done.then(() => suggest());
  return true;
}

function canTake(item) {
  const url = item.finalUrl || item.url;
  return item.state === "in_progress" && !item.byExtensionId && /^https?:/i.test(item.url) && /^https?:/i.test(url) && isGoodUrl(url);
}

async function handle(item, name) {
  if (!canTake(item)) return;
  const settings = await getSettings();
  if (isBlocked({ url: item.finalUrl || item.url, referrer: item.referrer }, settings)) return;
  if (await cameFromPost(item)) return;

  await update("paused", {}, (all) => ({ ...all, [item.id]: Date.now() })); // before pausing, see recover()
  await chrome.alarms.create("recover", { delayInMinutes: 0.5 }).catch(() => {});
  try {
    await chrome.downloads.pause(item.id);
  } catch {
    await notPaused(item.id); // already finished
    return;
  }
  const clock = { over: false, began: Date.now() }; // the browser continues 5 seconds after this
  let accepted = false;
  try {
    accepted = await within(offer(item, name, settings, clock), LIMITS.reply);
  } catch {
    // Too slow or broken: the browser continues below.
  }
  clock.over = true;
  if (!(accepted === true && (await removeFromBrowser(item.id)))) await giveBack(item.id);
  await notPaused(item.id);
}

async function offer(item, name, settings, clock) {
  const [app, named] = await Promise.all([askApp("get_settings"), within(name, LIMITS.name).catch(() => item)]);
  if (!app.ok || app.data.captureEnabled !== true) return false;
  const url = named.finalUrl || named.url || item.url;
  if (!isGoodUrl(url)) return false;
  const file = {
    url,
    referrer: named.referrer || item.referrer || undefined,
    fileName: (named.filename || item.filename || "").split(/[\\/]/).pop() || undefined,
    mime: named.mime || item.mime || undefined,
    size: named.totalBytes > 0 ? named.totalBytes : undefined,
  };
  if (!rulesAllow(file, settings) || (await useBypass(item))) return false;
  const cookies = await cookiesFor({ url, page: file.referrer, incognito: item.incognito });
  // A small file can still finish right after the pause. Then the browser has it, and the app must not get it too.
  const [now] = await chrome.downloads.search({ id: item.id });
  if (now?.state !== "in_progress") return false;
  if (clock.over) return false; // the browser already continued, so the app must not start too
  const reply = await askApp("add_download", {
    ...file, userAgent: navigator.userAgent, cookies, private: item.incognito === true, sentAt: clock.began,
  });
  return reply.ok && reply.data.accepted === true;
}

async function removeFromBrowser(id) {
  try {
    await chrome.downloads.cancel(id);
  } catch {
    return false;
  }
  const [item] = await chrome.downloads.search({ id }).catch(() => []);
  if (item?.state === "interrupted") await chrome.downloads.erase({ id }).catch(() => {});
  return true;
}

async function giveBack(id) {
  await chrome.downloads.resume(id).catch(() => {}); // fails only if it ended or the user cancelled it
}

function notPaused(id) {
  return update("paused", {}, (all) => {
    delete all[id];
    return all;
  }).catch(() => {});
}

/** Resumes downloads that a stopped worker left paused. */
export async function recover(minAge) {
  let left = [];
  await update("paused", {}, (all) => {
    left = Object.keys(all).filter((id) => Date.now() - all[id] >= minAge);
    if (!left.length) return undefined;
    return Object.fromEntries(Object.entries(all).filter(([id]) => !left.includes(id)));
  });
  await Promise.all(left.map((id) => giveBack(Number(id))));
}

// Form posts: repeating the request could repeat an order or a payment.

export function watchRequest({ requestId, method, url, type }) {
  if (type !== "main_frame" && type !== "sub_frame") return undefined;
  const address = withoutHash(url);
  return update("posts", {}, (posts) => {
    if (method !== "GET" || posts[requestId]) { // a redirect keeps its request ID
      posts[requestId] = { urls: [...(posts[requestId]?.urls ?? []), address].slice(-20), time: Date.now() };
      const newest = Object.entries(posts).sort((a, b) => b[1].time - a[1].time).slice(0, 50);
      return Object.fromEntries(newest);
    }
    const kept = Object.entries(posts).filter(([, post]) => !post.urls.includes(address));
    return kept.length === Object.keys(posts).length ? undefined : Object.fromEntries(kept);
  }).catch(() => {});
}

async function cameFromPost(item) {
  const urls = [item.url, item.finalUrl].map(withoutHash);
  const posts = Object.values(await read("posts", {}));
  return posts.some((post) => Date.now() - post.time < POST_LIFE && post.urls.some((url) => urls.includes(url)));
}

// Alt+click: "let the browser do this one".

export function rememberBypass(url) {
  const link = isGoodUrl(url) ? withoutHash(url) : "";
  return update("bypass", [], (clicks) => [...clicks, { url: link, time: Date.now() }].slice(-20));
}

async function useBypass(item) {
  let found = false;
  await update("bypass", [], (clicks) => {
    const urls = [item.url, item.finalUrl].map(withoutHash);
    found = clicks.some(({ url, time }) => Date.now() - time < (urls.includes(url) ? LINK_LIFE : CLICK_LIFE));
    return found ? [] : undefined; // one Alt+click is for one download
  });
  return found;
}

// The service worker: connects browser events to the modules in lib/.
import { askApp, connect, errorText } from "./lib/app.js";
import * as capture from "./lib/capture.js";
import { cookiesFor, cookiesForAll } from "./lib/cookies.js";
import { collectLinks, linkKind, mergeLinks } from "./lib/links.js";
import { addMedia as addToList, classifyMedia, startsNewPage } from "./lib/media.js";
import { hostOf, isGoodUrl, referrerFor } from "./lib/rules.js";
import { changeSettings, forget, getSettings, read, update } from "./lib/state.js";
import { addMedia, cancelProbe, getFormats, startProbe } from "./lib/video.js";

const WEB = { urls: ["http://*/*", "https://*/*"] };
const quiet = () => {}; // errors may contain addresses, so they are never logged

capture.recover(0).catch(quiet); // first, before any new download is handled
chrome.storage.session.setAccessLevel({ accessLevel: "TRUSTED_CONTEXTS" }).catch(quiet);
chrome.storage.local.setAccessLevel({ accessLevel: "TRUSTED_CONTEXTS" }).catch(quiet);

// Downloads

chrome.downloads.onCreated.addListener(capture.onCreated);
chrome.downloads.onDeterminingFilename.addListener(capture.onDeterminingFilename);
chrome.webRequest.onBeforeRequest.addListener(capture.watchRequest, { ...WEB, types: ["main_frame", "sub_frame"] });
chrome.alarms.onAlarm.addListener(() => capture.recover(10_000).catch(quiet));

// Media in each tab

chrome.webRequest.onHeadersReceived.addListener(
  (details) => {
    if (details.tabId < 0) return undefined;
    const media = classifyMedia(details);
    const fresh = startsNewPage(details);
    if (!media && !fresh) return undefined;
    return update(`media:${details.tabId}`, [], (list) => {
      const old = fresh ? [] : list;
      return media ? addToList(old, { ...media, id: crypto.randomUUID() }) : old;
    }).catch(quiet);
  },
  { ...WEB, types: ["main_frame", "sub_frame", "media", "xmlhttprequest", "object", "other"] },
  ["responseHeaders"],
);

chrome.tabs.onRemoved.addListener(async (tabId) => {
  const lists = await read("linkLists", []);
  const closed = lists.filter((l) => l.tabId === tabId).map((l) => `links:${l.key}`);
  await forget([`media:${tabId}`, ...closed]).catch(quiet);
  await update("probes", {}, (all) => Object.fromEntries(Object.entries(all).filter(([, p]) => p.tabId !== tabId))).catch(quiet);
});

// Install, startup and menus

const MENUS = [
  ["link", "Download link with TezLoad", ["link"]],
  ["image", "Download image with TezLoad", ["image"]],
  ["video", "Download video with TezLoad", ["video"]],
  ["audio", "Download audio with TezLoad", ["audio"]],
  ["page-links", "Download all links with TezLoad", ["page"]],
  ["selected-links", "Download selected links with TezLoad", ["selection"]],
];

chrome.runtime.onInstalled.addListener(async () => {
  await chrome.contextMenus.removeAll();
  for (const [id, title, contexts] of MENUS) {
    chrome.contextMenus.create({ id, title, contexts, documentUrlPatterns: WEB.urls });
  }
  await connect();
});
chrome.runtime.onStartup.addListener(connect);

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (!tab) return;
  if (info.menuItemId === "page-links" || info.menuItemId === "selected-links") {
    await showLinks(tab, info.menuItemId === "selected-links").catch(() => notice(tab.id, "This page does not allow extensions."));
    return;
  }
  const url = info.menuItemId === "link" ? info.linkUrl : info.srcUrl;
  if (/^blob:/i.test(url ?? "") && info.menuItemId !== "image") {
    await openPanel(tab.id);
    return;
  }
  await sendFile({ url, page: info.frameUrl || info.pageUrl }, tab);
});

// Actions

/** A short message on the icon and in the popup. */
async function notice(tabId, text) {
  await update("notice", null, () => ({ text, time: Date.now() })).catch(quiet);
  await chrome.action.setBadgeBackgroundColor({ color: "#b3261e" }).catch(quiet);
  await chrome.action.setBadgeText({ tabId, text: "!" }).catch(quiet);
}

/** Sends one address the user chose. If the app can't take it, the browser downloads it. */
async function sendFile({ url, page, mime, size }, tab) {
  if (!isGoodUrl(url)) {
    await notice(tab.id, errorText({ code: "unsupported_url" }));
    return { ok: false, message: errorText({ code: "unsupported_url" }) };
  }
  const reply = await askApp("add_download", {
    url,
    referrer: referrerFor(url, page),
    mime,
    size,
    userAgent: navigator.userAgent,
    cookies: await cookiesFor({ url, page: tab.url, tabId: tab.id, incognito: tab.incognito }),
    private: tab.incognito === true,
    sentAt: Date.now(),
  });
  if (reply.ok && reply.data.accepted === true) return { ok: true };
  let message = errorText(reply.error);
  // The browser would put this download in the normal history, so never do it for a private window.
  if (!tab.incognito && /^https?:/i.test(url)) {
    const started = await chrome.downloads.download({ url }).then(() => true, () => false);
    if (started) message += " The browser is downloading the file instead.";
  }
  await notice(tab.id, message);
  return { ok: false, message };
}

async function showLinks(tab, onlySelected) {
  const frames = await chrome.scripting.executeScript({
    target: { tabId: tab.id, allFrames: true }, func: collectLinks, args: [onlySelected],
  });
  const { links, cut } = mergeLinks(frames.map((f) => f.result), tab.url);
  const key = crypto.randomUUID();
  let old = [];
  await update("linkLists", [], (lists) => {
    old = lists.slice(0, -2);
    return [...lists.slice(-2), { key, tabId: tab.id }];
  });
  await forget(old.map((l) => `links:${l.key}`));
  await update(`links:${key}`, null, () => ({ links, cut, page: tab.url, tabId: tab.id, incognito: tab.incognito }));
  await chrome.tabs.create({ url: chrome.runtime.getURL(`links.html?list=${key}`) });
}

async function sendLinks(key, picked) {
  const list = await read(`links:${key}`, null);
  const links = [...new Set(Array.isArray(picked) ? picked : [])].map((i) => (Number.isInteger(i) ? list?.links[i] : null)).filter(Boolean);
  if (!links.length) return { ok: false, message: "Choose at least one link." };
  const referrers = new Set(links.map((l) => referrerFor(l.url, list.page)));
  let referrer = [...referrers][0];
  if (referrers.size > 1) referrer = referrers.has(undefined) ? undefined : `${new URL(list.page).origin}/`;
  const cookies = await cookiesForAll(links.map((l) => l.url), list);
  const reply = await askApp("add_links", {
    links, referrer, userAgent: navigator.userAgent, cookies, private: list.incognito === true, chosen: true,
  });
  return reply.ok ? { ok: true, count: Number(reply.data.count) || 0 } : { ok: false, message: errorText(reply.error) };
}

async function openPanel(tabId, mediaId) {
  const message = { type: "open_panel", mediaId };
  try {
    await chrome.tabs.sendMessage(tabId, message, { frameId: 0 });
  } catch {
    // The page was open before the extension was installed.
    try {
      await chrome.scripting.executeScript({ target: { tabId }, files: ["content.js"] });
      await chrome.tabs.sendMessage(tabId, message, { frameId: 0 });
    } catch {
      return { ok: false, message: "This page does not allow extensions. Reload it or try another page." };
    }
  }
  return { ok: true };
}

// Sites without the video button. Private windows are remembered only until the browser closes.

async function buttonState(tab) {
  const settings = await getSettings();
  const site = hostOf(tab.url);
  const hidden = settings.hiddenSites.includes(site) || (tab.incognito && (await read("privateHidden", [])).includes(site));
  return { show: settings.videoButton && !hidden, hidden, site };
}

async function hideButton(tab, hide) {
  const site = hostOf(tab.url);
  if (!site) return;
  const change = (sites) => [...sites.filter((s) => s !== site), ...(hide ? [site] : [])];
  if (tab.incognito) await update("privateHidden", [], change);
  else await changeSettings((s) => { s.hiddenSites = change(s.hiddenSites); });
  await chrome.tabs.sendMessage(tab.id, { type: "video_state", ...(await buttonState(tab)) }).catch(quiet);
}

// Messages. Web pages can't be trusted, so a content script may ask only for the first list.

const FROM_CONTENT = {
  bypass: ({ url }) => capture.rememberBypass(url),
  page_restored: (_, { tab, frameId }) => (frameId === 0 ? forget(`media:${tab.id}`) : undefined),
  video_state: (_, { tab }) => buttonState(tab),
  hide_site: (_, { tab }) => hideButton(tab, true),
  probe: ({ mediaId }, { tab, url }) => startProbe(tab, url, mediaId),
  formats: ({ token }, { tab }) => getFormats(tab.id, token),
  add_media: ({ token, choice }, { tab }) => addMedia(tab.id, token, choice),
  cancel_probe: ({ token }, { tab }) => cancelProbe(tab.id, token),
};

const FROM_EXTENSION = {
  connect: () => connect(),
  async popup_state({ tabId }) {
    const [tab, settings, media, last] = await Promise.all([
      chrome.tabs.get(tabId), getSettings(), read(`media:${tabId}`, []), read("notice", null),
    ]);
    await forget("notice");
    await chrome.action.setBadgeText({ tabId, text: "" }).catch(quiet);
    const recent = last && Date.now() - last.time < 10 * 60_000 ? last.text : "";
    return { enabled: settings.enabled, videoButton: settings.videoButton, media, notice: recent, ...(await buttonState(tab)) };
  },
  set_enabled: ({ enabled }) => changeSettings((s) => { s.enabled = enabled === true; }),
  hide_button: async ({ tabId, hide }) => hideButton(await chrome.tabs.get(tabId), hide === true),
  open_panel: ({ tabId, mediaId }) => openPanel(tabId, mediaId),
  async media_download({ tabId, mediaId }) {
    const item = (await read(`media:${tabId}`, [])).find((m) => m.id === mediaId);
    if (!item) return { ok: false, message: "This file is no longer in the list." };
    const tab = await chrome.tabs.get(tabId);
    return sendFile({ url: item.url, page: tab.url, size: item.size ?? undefined }, tab);
  },
  async collect_links({ tabId, selected }) {
    try {
      await showLinks(await chrome.tabs.get(tabId), selected === true);
      return { ok: true };
    } catch {
      return { ok: false, message: "This page does not allow extensions." };
    }
  },
  async get_links({ key }) {
    const list = await read(`links:${key}`, null);
    return list && { cut: list.cut, site: hostOf(list.page), links: list.links.map((l) => ({ ...l, kind: linkKind(l.url) })) };
  },
  send_links: ({ key, picked }) => sendLinks(key, picked),
};

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.id !== chrome.runtime.id) return false;
  const own = sender.url?.startsWith(chrome.runtime.getURL(""));
  const allowed = own ? FROM_EXTENSION : sender.tab ? FROM_CONTENT : {};
  if (typeof message?.type !== "string" || !Object.hasOwn(allowed, message.type)) return false;
  Promise.resolve()
    .then(() => allowed[message.type](message, sender))
    .then((result) => reply(result ?? { ok: true }), () => reply({ ok: false, state: "failed", message: errorText() }));
  return true;
});

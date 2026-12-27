import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";
import { installChrome, startWorker, addItem, never, fail, send, fromPage, fromExtension } from "./chrome-mock.mjs";
import { LIMITS } from "../../extension/lib/app.js";
import { PATIENCE } from "../../extension/lib/video.js";

LIMITS.reply = 80;
LIMITS.name = 15;

const okApp = (message) => ({
  get_settings: { captureEnabled: true }, hello: { appVersion: "0.1.0", protocol: 1 },
  add_download: { accepted: true }, add_links: { count: message.links?.length },
  add_media: { accepted: true }, probe_media: { probeId: "p1" },
})[message.type] ?? {};

let mock;
beforeEach(async () => {
  mock = installChrome({ app: okApp });
  await startWorker();
});
const created = (item) => mock.chrome.downloads.onCreated.fire(item);
const kept = (item) => {
  assert.equal(mock.named("cancel").length, 0, "the browser copy must not be cancelled");
  const now = mock.items.get(item.id);
  assert.equal(now.state, "in_progress");
  assert.equal(now.paused, false, "the browser copy must be running");
};

test("C1: paused, sent, then cancelled only after accepted", async () => {
  const order = [];
  mock.app = (m) => { order.push([m.type, mock.named("pause").length, mock.named("cancel").length]); return okApp(m); };
  mock.cookieList = [{ name: "s", value: "1", domain: "files.example", path: "/", secure: true, httpOnly: true, session: true, storeId: "0" }];
  const item = addItem(mock);
  await created(item);
  assert.deepEqual(order.at(-1), ["add_download", 1, 0]);
  const message = mock.sent.at(-1);
  assert.equal(message.v, 1);
  assert.equal(message.url, item.url);
  assert.equal(message.referrer, item.referrer);
  assert.equal(message.size, 5_000_000);
  assert.deepEqual(message.cookies, [{ name: "s", value: "1", domain: "files.example", path: "/", secure: true, httpOnly: true }]);
  assert.equal(mock.items.has(item.id), false);
  assert.deepEqual(mock.chrome.storage.session.data.paused, {});
});

const failures = {
  "the host is missing": () => { mock.hostMissing = true; },
  "the app is closed": () => { mock.app = () => { throw fail("app_not_running"); }; },
  "the app refuses": () => { mock.app = (m) => { if (m.type === "add_download") throw fail("internal"); return okApp(m); }; },
  "ok without accepted": () => { mock.app = (m) => (m.type === "add_download" ? {} : okApp(m)); },
  "accepted is not true": () => { mock.app = (m) => (m.type === "add_download" ? { accepted: "yes" } : okApp(m)); },
  "no reply in time": () => { mock.app = (m) => (m.type === "add_download" ? never() : okApp(m)); },
  "a reply for another request": () => {
    mock.chrome.runtime.sendNativeMessage = async () => ({ v: 1, id: "other", ok: true, data: { accepted: true, captureEnabled: true } });
  },
  "an empty reply": () => { mock.chrome.runtime.sendNativeMessage = async () => undefined; },
  "cookies cannot be read": () => { mock.chrome.cookies.getAll = async () => { throw new Error("no"); }; mock.app = () => { throw fail("internal"); }; },
  "catching is off in the app": () => { mock.app = (m) => (m.type === "get_settings" ? { captureEnabled: false } : okApp(m)); },
};
for (const [name, arrange] of Object.entries(failures)) {
  test(`C1: the browser keeps the file when ${name}`, async () => {
    arrange();
    const item = addItem(mock);
    await created(item);
    kept(item);
  });
}

test("C1: after the time limit nothing is sent to the app any more", async () => {
  let answer;
  mock.app = (m) => (m.type === "get_settings" ? new Promise((r) => { answer = r; }) : okApp(m));
  const item = addItem(mock);
  await created(item);
  answer({ captureEnabled: true });
  await new Promise((r) => setTimeout(r, 30));
  assert.deepEqual(mock.sentTypes().filter((t) => t === "add_download"), []);
  kept(item);
});

test("C1: storage errors leave the download alone", async () => {
  mock.chrome.storage.session.failWrites = true;
  const item = addItem(mock);
  await created(item);
  kept(item);
});

test("C1: a download that is already finished stays", async () => {
  const item = addItem(mock);
  mock.items.get(item.id).state = "complete";
  await created(item);
  assert.equal(mock.named("cancel").length, 0);
  assert.equal(mock.named("erase").length, 0);
  assert.ok(!mock.sentTypes().includes("add_download"));
});

test("C1: a file that finished while waiting is not erased from the list", async () => {
  const item = addItem(mock);
  mock.app = (m) => { if (m.type === "add_download") mock.items.get(item.id).state = "complete"; return okApp(m); };
  await created(item);
  assert.equal(mock.named("erase").length, 0);
});

test("C1: a small file that finished right after the pause is not downloaded twice", async () => {
  const item = addItem(mock);
  mock.app = (m) => { if (m.type === "get_settings") mock.items.get(item.id).state = "complete"; return okApp(m); };
  await created(item);
  assert.ok(!mock.sentTypes().includes("add_download"));
  assert.equal(mock.items.get(item.id).state, "complete");
  assert.equal(mock.named("cancel").length, 0);
});

for (const [name, fields] of Object.entries({
  "blob:": { url: "blob:https://a.b/1", finalUrl: "blob:https://a.b/1" },
  "data:": { url: "data:text/plain,x", finalUrl: "data:text/plain,x" },
  "extension-started": { byExtensionId: "abc" },
  "old finished": { state: "complete" },
})) {
  test(`C1: ${name} downloads are never touched`, async () => {
    await created(addItem(mock, fields));
    assert.equal(mock.named("pause").length, 0);
    assert.equal(mock.sent.length, 0);
  });
}

const request = (fields) => mock.chrome.webRequest.onBeforeRequest.fire({ type: "main_frame", tabId: 1, method: "GET", ...fields });

test("C1: downloads from a form POST stay in the browser, also after a redirect", async () => {
  request({ requestId: "7", method: "POST", url: "https://files.example/export" });
  request({ requestId: "7", url: "https://files.example/a.zip" });
  await created(addItem(mock));
  assert.equal(mock.named("pause").length, 0);
  await created(addItem(mock, { url: "https://files.example/export", finalUrl: "https://files.example/export" }));
  assert.equal(mock.named("pause").length, 0);
});

test("C1: a later normal click on the same link is taken again", async () => {
  request({ requestId: "7", method: "POST", url: "https://files.example/a.zip" });
  request({ requestId: "8", url: "https://files.example/a.zip" });
  const item = addItem(mock);
  await created(item);
  assert.equal(mock.items.has(item.id), false);
});

test("C1: the file name question waits for the app, and is asked once", async () => {
  const item = addItem(mock);
  let suggested = 0;
  let app;
  mock.app = (m) => (m.type === "add_download" ? new Promise((r) => { app = () => r({ accepted: true }); }) : okApp(m));
  const done = created(item);
  const [held] = mock.chrome.downloads.onDeterminingFilename.listeners.map(({ fn }) => fn({ ...item, filename: "real name.zip" }, () => suggested++));
  assert.equal(held, true);
  await new Promise((r) => setTimeout(r, 40));
  assert.equal(suggested, 0, "the Save As window must wait");
  app();
  await done;
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(suggested, 1);
  assert.equal(mock.sentTypes().filter((t) => t === "add_download").length, 1);
  assert.equal(mock.sent.at(-1).fileName, "real name.zip");
});

test("C1: the Save As window still opens when the app fails", async () => {
  mock.hostMissing = true;
  const item = addItem(mock);
  let suggested = 0;
  mock.chrome.downloads.onDeterminingFilename.listeners[0].fn(item, () => suggested++);
  await created(item);
  await new Promise((r) => setTimeout(r, 30));
  assert.equal(suggested, 1);
  kept(item);
});

test("C1: a new worker resumes what a stopped worker left paused", async () => {
  const item = addItem(mock);
  mock.items.get(item.id).paused = true;
  mock.chrome.storage.session.data.paused = { [item.id]: Date.now() };
  await startWorker();
  await new Promise((r) => setTimeout(r, 10));
  kept(item);
  assert.deepEqual(mock.chrome.storage.session.data.paused, {});
});

test("C7: rules from the options page are used", async () => {
  mock.chrome.storage.local.data.settings = { blockSites: ["site.example"] };
  await created(addItem(mock));
  assert.equal(mock.sent.length, 0);
  mock.chrome.storage.local.data.settings = { fileTypes: ["mp4"] };
  const item = addItem(mock);
  await created(item);
  kept(item);
  assert.ok(!mock.sentTypes().includes("add_download"));
});

test("C8: Alt+click keeps the download in the browser, once", async () => {
  await send({ type: "bypass", url: "https://files.example/a.zip" }, fromPage());
  const item = addItem(mock);
  await created(item);
  kept(item);
  const second = addItem(mock);
  await created(second);
  assert.equal(mock.items.has(second.id), false);
});

test("C8: the Alt message may arrive just after the download started", async () => {
  const item = addItem(mock);
  const done = created(item);
  await send({ type: "bypass" }, fromPage());
  await done;
  kept(item);
});

test("C8: an old Alt+click does not count", async () => {
  mock.chrome.storage.session.data.bypass = [{ time: Date.now() - 60_000 }];
  const item = addItem(mock);
  await created(item);
  assert.equal(mock.items.has(item.id), false);
});

test("C9: private downloads use the private cookie store, or no cookies", async () => {
  mock.stores = [{ id: "0", tabIds: [1] }, { id: "1", tabIds: [2] }];
  mock.tabList.push({ id: 2, incognito: true });
  await created(addItem(mock, { incognito: true }));
  assert.equal(mock.named("cookies.getAll")[0][1].storeId, "1");
  mock.calls.length = 0;
  mock.stores = [{ id: "0", tabIds: [1] }];
  mock.cookieList = [{ name: "a", value: "b", domain: "x", path: "/" }];
  await created(addItem(mock, { incognito: true }));
  assert.equal(mock.named("cookies.getAll").length, 0);
  assert.equal(mock.sent.at(-1).cookies, undefined);
  assert.equal(mock.sent.at(-1).private, true);
  await created(addItem(mock));
  assert.equal(mock.sent.at(-1).private, false);
  assert.ok(Math.abs(Date.now() - mock.sent.at(-1).sentAt) < 5000);
});

test("the app learns when the 5 seconds of the browser began", async () => {
  let asked;
  mock.app = async (message) => {
    if (message.type === "get_settings") {
      asked = Date.now();
      await new Promise((resolve) => setTimeout(resolve, 30));
      return { captureEnabled: true };
    }
    return { accepted: true };
  };
  await created(addItem(mock));
  assert.equal(mock.sent.at(-1).type, "add_download");
  assert.ok(mock.sent.at(-1).sentAt <= asked);
});

test("partitioned cookies of other sites are not sent", async () => {
  const c = (name, site) => ({ name, value: "1", domain: "files.example", path: "/", ...(site && { partitionKey: { topLevelSite: site } }) });
  mock.cookieList = [c("plain"), c("own", "https://files.example"), c("page", "https://site.example"), c("other", "https://other.example")];
  await created(addItem(mock));
  assert.deepEqual(mock.sent.at(-1).cookies.map((x) => x.name), ["plain", "own", "page"]);
});

// Menus and links

const menu = (menuItemId, info = {}, tab = mock.tabList[0]) =>
  mock.chrome.contextMenus.onClicked.fire({ menuItemId, pageUrl: "https://site.example/page", ...info }, tab);

test("C2: links, images, video and audio are sent to the app", async () => {
  await menu("link", { linkUrl: "https://files.example/1.zip" });
  await menu("image", { srcUrl: "https://files.example/2.png" });
  await menu("video", { srcUrl: "https://files.example/3.mp4" });
  await menu("audio", { srcUrl: "https://files.example/4.mp3" });
  assert.deepEqual(mock.sent.map((m) => m.url.at(-5)), ["1", "2", "3", "4"]);
  assert.equal(mock.sent[0].referrer, "https://site.example/");
});

test("C2: if the app fails the browser downloads, but never from a private window", async () => {
  mock.hostMissing = true;
  await menu("link", { linkUrl: "https://files.example/1.zip" });
  assert.equal(mock.named("download").length, 1);
  await menu("link", { linkUrl: "https://files.example/1.zip" }, { id: 2, incognito: true, url: "https://site.example/page" });
  assert.equal(mock.named("download").length, 1);
  await menu("link", { linkUrl: "javascript:alert(1)" });
  assert.equal(mock.named("download").length, 1);
});

test("C2: a blob video opens the quality list", async () => {
  await menu("video", { srcUrl: "blob:https://site.example/1" });
  assert.equal(mock.named("tabs.sendMessage").at(-1)[2].type, "open_panel");
  assert.equal(mock.sent.length, 0);
});

test("C3, C4: collected links are listed, chosen and sent", async () => {
  mock.scriptResult = [{ frameId: 0, result: [{ url: "https://a.b/1", text: "one" }, { url: "https://a.b/2" }, { url: "https://a.b/1" }] }];
  await menu("page-links");
  const address = new URL(mock.named("tabs.create")[0][1].url);
  assert.equal(address.pathname, "/links.html");
  const key = address.searchParams.get("list");
  assert.equal(mock.named("executeScript")[0][1].args[0], false);
  const list = await send({ type: "get_links", key }, fromExtension);
  assert.equal(list.links.length, 2);
  assert.deepEqual(await send({ type: "send_links", key, picked: [1, 99, "x"] }, fromExtension), { ok: true, count: 1 });
  assert.deepEqual(mock.sent.at(-1).links, [{ url: "https://a.b/2", text: "" }]);
  assert.equal(mock.sent.at(-1).chosen, true);
  assert.equal(mock.sent.at(-1).private, false);
  assert.equal(mock.named("cookies.getAll").at(-1)[1].url, "https://a.b/");
  await menu("selected-links");
  assert.equal(mock.named("executeScript")[1][1].args[0], true);
});

// Media

const seen = (url, type, tabId = 1) => mock.chrome.webRequest.onHeadersReceived.fire({
  url, tabId, frameId: 0, method: "GET", statusCode: 200, type: "xmlhttprequest", responseHeaders: [{ name: "content-type", value: type }],
});
const local = () => send({ type: "popup_state", tabId: 1 }, fromExtension);

test("C6: media is kept per tab and forgotten with the tab", async () => {
  await seen("https://a.b/x.m3u8", "application/x-mpegurl");
  await seen("https://a.b/x.mpd", "application/dash+xml", 5);
  assert.deepEqual((await local()).media.map((m) => m.kind), ["hls"]);
  await mock.chrome.tabs.onRemoved.fire(1);
  assert.deepEqual((await local()).media, []);
});

const formats = [{ id: "18", group: "both", ext: "mp4", height: 360 }];

test("C5: the page address is always tried first", async () => {
  await seen("https://a.b/x.m3u8", "application/x-mpegurl");
  mock.app = (m) => (m.type === "media_formats" ? { state: "ready", title: "T", formats, page: 0, pages: 1 } : okApp(m));
  const { token } = await send({ type: "probe" }, fromPage());
  assert.equal(mock.sent.at(-1).url, "https://site.example/page");
  const reply = await send({ type: "formats", token }, fromPage());
  assert.equal(reply.state, "ready");
  assert.equal(reply.groups[0].options[0].label, "360p");
  assert.deepEqual(await send({ type: "add_media", token, choice: { ids: ["18"] } }, fromPage()), { ok: true, asking: false });
  assert.deepEqual(mock.sent.at(-1).formatIds, ["18"]);
});

test("C5: a detected stream is used only when the page fails", async () => {
  await seen("https://a.b/x.m3u8", "application/x-mpegurl");
  const urls = {};
  mock.app = (m) => {
    if (m.type === "probe_media") { const probeId = `p${Object.keys(urls).length}`; urls[probeId] = m.url; return { probeId }; }
    if (m.type === "media_formats") return urls[m.probeId].endsWith("m3u8") ? { state: "ready", formats, page: 0, pages: 1 } : { state: "failed", code: "not_found", message: "Nothing here" };
    return okApp(m);
  };
  const { token } = await send({ type: "probe" }, fromPage());
  assert.equal((await send({ type: "formats", token }, fromPage())).state, "working");
  assert.equal((await send({ type: "formats", token }, fromPage())).state, "ready");
  assert.deepEqual(Object.values(urls), ["https://site.example/page", "https://a.b/x.m3u8"]);
});

test("D8: a protected video stops at once, with no other attempt", async () => {
  await seen("https://a.b/x.m3u8", "application/x-mpegurl");
  mock.app = (m) => (m.type === "media_formats" ? { state: "failed", code: "protected", message: "x" } : okApp(m));
  const { token } = await send({ type: "probe" }, fromPage());
  const reply = await send({ type: "formats", token }, fromPage());
  assert.equal(reply.state, "failed");
  assert.match(reply.message, /protected/);
  assert.equal(mock.sentTypes().filter((t) => t === "probe_media").length, 1);
});

test("all pages of a long format list are joined", async () => {
  mock.app = (m) => (m.type === "media_formats"
    ? { state: "ready", title: "T", page: m.page, pages: 3, formats: [{ id: String(m.page), group: "audio", ext: "m4a", bitrate: m.page + 1 }] } : okApp(m));
  const { token } = await send({ type: "probe" }, fromPage());
  const reply = await send({ type: "formats", token }, fromPage());
  assert.equal(reply.groups[0].options.length, 3);
});

test("cookies go into probe_media only after the user allowed it", async () => {
  mock.cookieList = [{ name: "a", value: "b", domain: "site.example", path: "/" }];
  await send({ type: "probe" }, fromPage());
  assert.equal(mock.sent.at(-1).cookies, undefined);
  assert.equal(mock.named("cookies.getAll").length, 0);
  mock.chrome.storage.local.data.settings = { videoSignIn: true };
  await send({ type: "probe" }, fromPage());
  assert.equal(mock.sent.at(-1).cookies.length, 1);
});

// Quick lists

const probes = () => mock.sent.filter((m) => m.type === "probe_media");
/** The app answers for each address with what `states` says now. */
function answersFor(states) {
  const urls = {};
  mock.app = (m) => {
    if (m.type === "probe_media") { const probeId = `p${Object.keys(urls).length}`; urls[probeId] = m.url; return { probeId }; }
    if (m.type !== "media_formats") return okApp(m);
    const state = states[urls[m.probeId]] ?? "working";
    if (state === "ready") return { state, title: urls[m.probeId], formats, page: 0, pages: 1 };
    return state === "working" ? { state } : { state: "failed", code: state, message: "x" };
  };
}
const page = "https://site.example/page";
const stream = "https://a.b/x.m3u8";

test("a list that is known opens at once, without asking the app again", async () => {
  answersFor({ [page]: "ready" });
  const { token } = await send({ type: "probe", ahead: true }, fromPage());
  await send({ type: "formats", token }, fromPage());
  const asked = mock.sent.length;
  const again = await send({ type: "probe" }, fromPage());
  assert.equal(again.state, "ready");
  assert.equal(again.token, token);
  assert.equal(again.groups[0].options[0].label, "360p");
  assert.equal(mock.sent.length, asked);
  const fresh = await send({ type: "probe", fresh: true }, fromPage());
  assert.equal(fresh.state, "working");
  assert.equal(probes().length, 2);
});

test("a click joins the look-up that is already going on", async () => {
  answersFor({});
  const first = await send({ type: "probe", ahead: true }, fromPage());
  assert.deepEqual(await send({ type: "probe" }, fromPage()), { state: "working", token: first.token });
  assert.equal(probes().length, 1);
});

test("a failed look-up is not remembered", async () => {
  answersFor({ [page]: "internal" });
  const { token } = await send({ type: "probe" }, fromPage());
  assert.equal((await send({ type: "formats", token }, fromPage())).state, "failed");
  assert.equal((await send({ type: "probe" }, fromPage())).state, "working");
  assert.equal(probes().length, 2);
});

test("a new page in the same tab ends the old look-up", async () => {
  answersFor({});
  await send({ type: "probe" }, fromPage());
  await send({ type: "probe" }, fromPage({ url: "https://site.example/next" }));
  assert.deepEqual(mock.sent.filter((m) => m.type === "cancel_probe").map((m) => m.probeId), ["p0"]);
  assert.equal(probes().at(-1).url, "https://site.example/next");
});

test("nothing is looked up before a click when it is off, private, or would need cookies", async () => {
  const early = (tab) => send({ type: "probe", ahead: true }, fromPage(tab));
  assert.equal((await early({ incognito: true })).state, "idle");
  for (const settings of [{ videoAhead: false }, { videoSignIn: true }]) {
    mock.chrome.storage.local.data.settings = settings;
    assert.equal((await early()).state, "idle");
  }
  assert.equal(mock.sent.length, 0);
  assert.equal((await send({ type: "probe" }, fromPage())).state, "working");
});

test("a slow page: the stream that the browser saw is used after a while", async (t) => {
  const old = { ...PATIENCE };
  t.after(() => Object.assign(PATIENCE, old));
  await seen(stream, "application/x-mpegurl");
  answersFor({ [stream]: "ready" });
  const { token } = await send({ type: "probe" }, fromPage());
  const next = () => send({ type: "formats", token }, fromPage());
  assert.equal((await next()).state, "working");
  assert.equal(probes().length, 1, "the page gets some seconds first");
  PATIENCE.second = 0;
  await next();
  assert.equal(probes().at(-1).url, stream);
  assert.equal((await next()).state, "working", "the page may still answer");
  PATIENCE.page = 0;
  const reply = await next();
  assert.deepEqual([reply.state, reply.title], ["ready", stream]);
  assert.equal(mock.sent.at(-1).type, "cancel_probe");
  await send({ type: "add_media", token, choice: { ids: ["18"] } }, fromPage());
  assert.equal(mock.sent.at(-1).probeId, "p1");
});

test("D8: also with two look-ups, a protected video stops both", async (t) => {
  const old = { ...PATIENCE };
  t.after(() => Object.assign(PATIENCE, old));
  PATIENCE.second = 0;
  for (const bad of [page, stream]) {
    await seen(stream, "application/x-mpegurl");
    const states = {};
    answersFor(states);
    const { token } = await send({ type: "probe" }, fromPage());
    await send({ type: "formats", token }, fromPage());
    states[bad] = "protected";
    const reply = await send({ type: "formats", token }, fromPage());
    assert.match(reply.message, /protected/);
    assert.equal(mock.sent.at(-1).type, "cancel_probe");
  }
});

test("a page without a list of qualities falls back to the stream", async () => {
  await seen(stream, "application/x-mpegurl");
  answersFor({ [stream]: "ready" });
  const real = mock.app;
  mock.app = (m) => (m.type === "media_formats" && m.probeId === "p0" ? { state: "ready", formats: [], page: 0, pages: 1 } : real(m));
  const { token } = await send({ type: "probe" }, fromPage());
  await send({ type: "formats", token }, fromPage());
  assert.equal((await send({ type: "formats", token }, fromPage())).title, stream);
});

test("after a restart of the app the old list is dropped", async () => {
  answersFor({ [page]: "ready" });
  const { token } = await send({ type: "probe" }, fromPage());
  await send({ type: "formats", token }, fromPage());
  const real = mock.app;
  mock.app = (m) => { if (m.type === "add_media") throw fail("not_found"); return real(m); };
  assert.equal((await send({ type: "add_media", token, choice: { ids: ["18"] } }, fromPage())).ok, false);
  assert.equal((await send({ type: "probe" }, fromPage())).state, "working");
});

// Who may ask for what

test("strangers and pages cannot use what is not theirs", async () => {
  assert.equal(await send({ type: "probe" }, { ...fromPage(), id: "another-extension" }), undefined);
  for (const type of ["popup_state", "set_enabled", "get_links", "send_links", "media_download", "connect", "add_download", "toString", undefined]) {
    assert.equal(await send({ type, tabId: 1, key: "x" }, fromPage()), undefined, String(type));
  }
  assert.equal(mock.sent.length, 0);
  const { token } = await send({ type: "probe" }, fromPage());
  assert.equal((await send({ type: "formats", token }, fromPage({ id: 2 }))).state, "failed", "another tab's list");
  assert.equal((await send({ type: "add_media", token, choice: { ids: ["1"] } }, fromPage({ id: 2 }))).ok, false);
});

test("hide on this site is saved, but not for private windows", async () => {
  await send({ type: "hide_site" }, fromPage());
  assert.deepEqual(mock.chrome.storage.local.data.settings.hiddenSites, ["site.example"]);
  assert.equal((await send({ type: "video_state" }, fromPage())).show, false);
  const secret = fromPage({ id: 2, incognito: true, url: "https://secret.example/" });
  await send({ type: "hide_site" }, secret);
  assert.equal((await send({ type: "video_state" }, secret)).show, false);
  assert.ok(!JSON.stringify(mock.chrome.storage.local.data).includes("secret"));
});

test("hello is sent on install, on startup and when the popup opens", async () => {
  await mock.chrome.runtime.onInstalled.fire({ reason: "install" });
  await mock.chrome.runtime.onStartup.fire();
  const state = await send({ type: "connect" }, fromExtension);
  assert.equal(mock.sentTypes().filter((t) => t === "hello").length, 3);
  assert.deepEqual(state, { connected: true, appVersion: "0.1.0", captureEnabled: true });
  assert.equal(mock.named("menus.create").length, 6);
  mock.hostMissing = true;
  assert.equal((await send({ type: "connect" }, fromExtension)).connected, false);
});

test("nothing is written to the console", async () => {
  const names = ["log", "info", "warn", "error", "debug"];
  const before = names.map((n) => console[n]);
  let lines = 0;
  for (const n of names) console[n] = () => lines++;
  try {
    mock.hostMissing = true;
    await created(addItem(mock));
    await menu("link", { linkUrl: "https://files.example/1.zip?token=1" });
  } finally { names.forEach((n, i) => { console[n] = before[i]; }); }
  assert.equal(lines, 0);
});

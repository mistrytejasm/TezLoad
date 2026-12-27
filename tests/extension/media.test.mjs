import test from "node:test";
import assert from "node:assert/strict";
import { classifyMedia, addMedia, startsNewPage, MAX_PER_TAB } from "../../extension/lib/media.js";

const details = (url, contentType, more = {}) => ({
  url, method: "GET", statusCode: 200, type: "xmlhttprequest", tabId: 1, frameId: 0,
  responseHeaders: [{ name: "Content-Type", value: contentType }, ...(more.headers ?? [])], ...more,
});
const kind = (...args) => classifyMedia(details(...args))?.kind;

test("HLS, DASH and files are found by link and by content type", () => {
  assert.equal(kind("https://a.b/x.m3u8?t=1", "text/plain"), "hls");
  assert.equal(kind("https://a.b/play", "application/vnd.apple.mpegurl"), "hls");
  assert.equal(kind("https://a.b/play", "Application/X-MpegURL; charset=utf-8"), "hls");
  assert.equal(kind("https://a.b/x.mpd", ""), "dash");
  assert.equal(kind("https://a.b/play", "application/dash+xml"), "dash");
  assert.equal(kind("https://a.b/x.mp4", "application/octet-stream", { type: "media" }), "file");
  assert.equal(kind("https://a.b/play", "video/mp4", { type: "media" }), "file");
  assert.equal(kind("https://a.b/a.mp3", "audio/mpeg"), "file");
});

test("stream pieces, errors and other files are ignored", () => {
  assert.equal(kind("https://a.b/seg1.ts", "video/mp2t"), undefined);
  assert.equal(kind("https://a.b/1.m4s", "video/iso.segment"), undefined);
  assert.equal(kind("https://a.b/chunk-12.mp4", "video/mp4"), undefined);
  assert.equal(kind("https://a.b/x.js", "text/javascript"), undefined);
  assert.equal(kind("https://a.b/x.mp4", "text/html"), undefined, "an error page");
  assert.equal(kind("https://a.b/x.mp4", "video/mp4", { statusCode: 404 }), undefined);
  assert.equal(kind("https://a.b/x.m3u8", "text/plain", { method: "POST" }), undefined);
});

test("the full size is read from Content-Range", () => {
  const found = classifyMedia(details("https://a.b/x.mp4", "video/mp4", {
    type: "media", statusCode: 206,
    headers: [{ name: "content-range", value: "bytes 0-99/12345" }, { name: "content-length", value: "100" }],
  }));
  assert.deepEqual([found.size, found.ext, found.name], [12345, "mp4", "x.mp4"]);
});

test("lists are capped, have no duplicates, and drop stream pieces", () => {
  let list = [];
  for (let i = 0; i < MAX_PER_TAB + 20; i++) list = addMedia(list, { url: `https://a.b/${i}.mp4`, kind: "file", type: "media" });
  assert.equal(list.length, MAX_PER_TAB);
  assert.equal(addMedia([], { url: "u", kind: "hls" }).length, 1);
  assert.equal(addMedia([{ url: "u", kind: "hls" }], { url: "u", kind: "hls" }).length, 1);
  assert.equal(addMedia([{ url: "u", kind: "hls" }], { url: "v", kind: "file", type: "xmlhttprequest" }).length, 1);
  const full = addMedia(list, { url: "https://a.b/x.mpd", kind: "dash" });
  assert.equal(full.length, MAX_PER_TAB);
  assert.ok(full.some((m) => m.kind === "dash"), "a stream list is worth more than one more file");
});

test("a new page clears the list, but a download in the same tab does not", () => {
  const page = (type, headers, statusCode = 200) => startsNewPage(details("https://a.b/", type, { type: "main_frame", headers, statusCode }));
  assert.equal(page("text/html; charset=utf-8"), true);
  assert.equal(page("application/zip"), false);
  assert.equal(page("text/html", [{ name: "Content-Disposition", value: "attachment; filename=x" }]), false);
  assert.equal(page("text/html", [], 302), false);
  assert.equal(page("text/html", [], 204), false);
  assert.equal(startsNewPage(details("https://a.b/", "text/html", { type: "sub_frame" })), false);
});

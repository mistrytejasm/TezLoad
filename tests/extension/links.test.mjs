import test from "node:test";
import assert from "node:assert/strict";
import { collectLinks, mergeLinks, linkKind } from "../../extension/lib/links.js";

const link = (href, textContent = "") => ({ href, textContent, getAttribute: () => null });

function withPage(links, selection, run) {
  const before = [globalThis.document, globalThis.getSelection];
  globalThis.document = { querySelectorAll: () => links };
  globalThis.getSelection = () => selection;
  try { return run(); } finally { [globalThis.document, globalThis.getSelection] = before; }
}

test("500 links on a page are all found", () => {
  const links = Array.from({ length: 500 }, (_, i) => link(`https://a.b/${i}.zip`, ` File\n ${i} `));
  const { links: found } = mergeLinks([withPage(links, null, () => collectLinks(false))]);
  assert.equal(found.length, 500);
  assert.deepEqual(found[7], { url: "https://a.b/7.zip", text: "File 7" });
});

test("only links inside the selection are used", () => {
  const links = [link("https://a.b/1"), link("https://a.b/2"), link("https://a.b/3")];
  const selection = { rangeCount: 1, isCollapsed: false, getRangeAt: () => ({ intersectsNode: (n) => n === links[1] }) };
  assert.deepEqual(withPage(links, selection, () => collectLinks(true)).map((l) => l.url), ["https://a.b/2"]);
  assert.deepEqual(withPage(links, { rangeCount: 0 }, () => collectLinks(true)), []);
});

test("duplicates, page anchors and unsafe links are removed", () => {
  const { links, cut } = mergeLinks([
    [{ url: "https://a.b/f#one", text: "" }, { url: "https://a.b/f#two", text: "Name" }, { url: "javascript:void(0)" }],
    null,
    [{ url: "https://a.b/page#top" }, { url: "mailto:x@y.z" }, { url: { baseVal: "x" } }, { url: "ftp://a.b/f" }],
  ], "https://a.b/page");
  assert.deepEqual(links, [{ url: "https://a.b/f", text: "Name" }, { url: "ftp://a.b/f", text: "" }]);
  assert.equal(cut, false);
});

test("never more than 5000 links, and never too many bytes", () => {
  const many = Array.from({ length: 6000 }, (_, i) => ({ url: `https://a.b/${i}` }));
  const result = mergeLinks([many]);
  assert.equal(result.links.length, 5000);
  assert.equal(result.cut, true);
  const long = Array.from({ length: 1000 }, (_, i) => ({ url: `https://a.b/${i}/${"x".repeat(30_000)}` }));
  assert.ok(JSON.stringify(mergeLinks([long]).links).length < 4_000_000);
});

test("links are grouped for the filters", () => {
  assert.equal(linkKind("https://a.b/x.MP4?q"), "video");
  assert.equal(linkKind("https://a.b/x.flac"), "audio");
  assert.equal(linkKind("https://a.b/x.pdf"), "document");
  assert.equal(linkKind("https://a.b/x.7z"), "archive");
  assert.equal(linkKind("https://a.b/x.exe"), "program");
  assert.equal(linkKind("https://a.b/x.png"), "image");
  assert.equal(linkKind("https://a.b/x"), "other");
});

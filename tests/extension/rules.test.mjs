import test from "node:test";
import assert from "node:assert/strict";
import * as r from "../../extension/lib/rules.js";

test("only web and ftp links are allowed", () => {
  for (const good of ["http://a.b/c", "HTTPS://a.b", "ftp://a.b/f", "ftps://a.b/f"]) assert.equal(r.isGoodUrl(good), true, good);
  for (const bad of ["", null, 5, "blob:https://a.b/1", "data:text/plain,hi", "javascript:alert(1)", "file:///c:/x",
    "http://", "chrome://settings", "https://a.b/ x", "https://a.b/\nx", "https://a.b/" + "x".repeat(33_000)]) {
    assert.equal(r.isGoodUrl(bad), false, String(bad).slice(0, 40));
  }
});

test("site names are cleaned", () => {
  assert.equal(r.cleanSite(" https://Example.com/path?q=1 "), "example.com");
  assert.equal(r.cleanSite("*.example.com"), "example.com");
  assert.equal(r.cleanSite("localhost:8080"), "localhost");
  assert.equal(r.cleanSite("not a site"), null);
  assert.equal(r.cleanSite(""), null);
});

test("a site rule covers subdomains but not lookalikes", () => {
  assert.equal(r.onSite("https://cdn.example.com/x", ["example.com"]), true);
  assert.equal(r.onSite("https://example.com/x", ["example.com"]), true);
  assert.equal(r.onSite("https://badexample.com/x", ["example.com"]), false);
  assert.equal(r.onSite("garbage", ["example.com"]), false);
});

test("file types come from the name, then the link, then the content type", () => {
  assert.equal(r.fileType({ fileName: "C:\\Users\\x\\Photo.JPG", url: "https://a.b/c.php" }), "jpg");
  assert.equal(r.fileType({ url: "https://a.b/c.tar.gz?x=1.exe" }), "gz");
  assert.equal(r.fileType({ url: "https://a.b/get", mime: "application/pdf; charset=x" }), "pdf");
  assert.equal(r.fileType({ url: "https://a.b/get" }), "");
});

test("settings are repaired", () => {
  const s = r.cleanSettings({ enabled: "yes", blockSites: ["https://A.com/x", "bad site", "a.com"], fileTypes: [".ZIP", "zip", "p df"], minSizeKB: -5 });
  assert.equal(s.enabled, true);
  assert.deepEqual(s.blockSites, ["a.com"]);
  assert.deepEqual(s.fileTypes, ["zip"]);
  assert.equal(s.minSizeKB, 0);
  assert.equal(r.cleanSettings(undefined).videoSignIn, false);
  assert.equal(r.cleanSettings({ videoSignIn: "true" }).videoSignIn, false);
});

const file = { url: "https://files.example/a.zip", referrer: "https://site.example/p", fileName: "a.zip", size: 50_000 };
const allows = (settings, more = {}) => r.rulesAllow({ ...file, ...more }, r.cleanSettings(settings));

test("rules: block list, allow list, types and size", () => {
  assert.equal(allows({}), true);
  assert.equal(allows({ enabled: false }), false);
  assert.equal(allows({ blockSites: ["site.example"] }), false);
  assert.equal(allows({ blockSites: ["files.example"] }), false);
  assert.equal(allows({ fileTypes: ["mp4"] }), false);
  assert.equal(allows({ fileTypes: ["zip"] }), true);
  assert.equal(allows({ minSizeKB: 100 }), false);
  assert.equal(allows({ minSizeKB: 100 }, { size: -1 }), true, "unknown size is taken");
  assert.equal(allows({ allowSites: ["site.example"], fileTypes: ["mp4"], minSizeKB: 100 }), true, "allow list skips type and size");
  assert.equal(allows({ allowSites: ["site.example"], blockSites: ["site.example"] }), false, "block wins");
});

test("the referrer never gives a full page address to another site", () => {
  assert.equal(r.referrerFor("https://a.b/f", "https://a.b/p?token=1#x"), "https://a.b/p?token=1");
  assert.equal(r.referrerFor("https://c.d/f", "https://a.b/p?token=1"), "https://a.b/");
  assert.equal(r.referrerFor("http://c.d/f", "https://a.b/p"), undefined);
  assert.equal(r.referrerFor("https://c.d/f", "about:blank"), undefined);
});

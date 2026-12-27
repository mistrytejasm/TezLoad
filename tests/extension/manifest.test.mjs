import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { EXT_ID } from "./chrome-mock.mjs";

const root = new URL("../../extension/", import.meta.url);
const manifest = JSON.parse(readFileSync(new URL("manifest.json", root)));

test("the key gives the fixed extension ID", () => {
  const hash = createHash("sha256").update(Buffer.from(manifest.key, "base64")).digest("hex").slice(0, 32);
  assert.equal([...hash].map((c) => String.fromCharCode(97 + parseInt(c, 16))).join(""), EXT_ID);
});

test("the manifest opens nothing to web pages", () => {
  assert.equal(manifest.manifest_version, 3);
  assert.equal(manifest.web_accessible_resources, undefined);
  assert.equal(manifest.externally_connectable, undefined);
  assert.equal(manifest.incognito, "spanning");
});

test("every file in the manifest exists", () => {
  const files = [manifest.background.service_worker, manifest.action.default_popup, manifest.options_ui.page,
    ...Object.values(manifest.icons), ...manifest.content_scripts.flatMap((c) => c.js)];
  for (const file of files) assert.ok(existsSync(new URL(file, root)), file);
});

test("no unsafe HTML, logging or remote code", () => {
  const files = readdirSync(root, { recursive: true }).map(String).filter((f) => /\.(js|html)$/.test(f));
  assert.ok(files.length > 8);
  for (const file of files) {
    const text = readFileSync(new URL(file.replaceAll("\\", "/"), root), "utf8");
    assert.doesNotMatch(text, /innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function|console\.|src="http/, file);
  }
});

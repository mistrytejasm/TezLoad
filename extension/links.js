import { urlFileName } from "./lib/rules.js";

const $ = (id) => document.getElementById(id);
const NAMES = { video: "Video", audio: "Audio", image: "Images", document: "Documents", archive: "Archives", program: "Programs", other: "Other" };
const key = new URLSearchParams(location.search).get("list");
const ask = (message) => chrome.runtime.sendMessage(message).catch(() => ({ ok: false, message: "Something went wrong. Try again." }));

function status(text, name = "dim") {
  $("status").textContent = text;
  $("status").className = name;
}

function makeRow(link) {
  const row = document.createElement("li");
  const label = document.createElement("label");
  const box = document.createElement("input");
  const text = document.createElement("span");
  const name = document.createElement("span");
  const url = document.createElement("span");
  box.type = "checkbox";
  text.className = "grow";
  url.className = "dim";
  name.textContent = link.text || urlFileName(link.url) || link.url;
  url.textContent = url.title = link.url;
  text.append(name, url);
  label.append(box, text);
  row.append(label);
  return { row, box, kind: link.kind, words: `${link.text} ${link.url}`.toLowerCase() };
}

const data = await ask({ type: "get_links", key });
const rows = (data?.links ?? []).map(makeRow);

function count() {
  const picked = rows.filter((r) => r.box.checked).length;
  $("send").disabled = picked === 0;
  $("send").textContent = picked ? `Download ${picked} with TezLoad` : "Download";
}

function filter() {
  const words = $("search").value.toLowerCase().split(/\s+/).filter(Boolean);
  const kind = $("kind").value;
  let shown = 0;
  for (const r of rows) {
    r.row.hidden = (kind && r.kind !== kind) || !words.every((w) => r.words.includes(w));
    if (!r.row.hidden) shown++;
  }
  $("empty").hidden = shown > 0;
  status(`${shown} of ${rows.length} links shown`);
}

function pick(checked) {
  for (const r of rows) if (!r.row.hidden) r.box.checked = checked;
  count();
}

$("kind").append(new Option("All types", ""));
for (const [kind, name] of Object.entries(NAMES)) {
  const total = rows.filter((r) => r.kind === kind).length;
  if (total) $("kind").append(new Option(`${name} (${total})`, kind));
}
$("title").textContent = data?.site ? `Links on ${data.site}` : "Links";
$("cut").hidden = !data?.cut;
$("empty").textContent = !data?.links ? "This list is no longer available. Open it again from the page." : rows.length ? "No link matches the filter." : "No links were found.";
$("list").append(...rows.map((r) => r.row));
$("list").addEventListener("change", count);
$("search").addEventListener("input", filter);
$("kind").addEventListener("change", filter);
$("all").addEventListener("click", () => pick(true));
$("none").addEventListener("click", () => pick(false));
$("send").addEventListener("click", async () => {
  $("send").disabled = true;
  status("Sending...");
  const picked = rows.flatMap((r, i) => (r.box.checked ? [i] : []));
  const reply = await ask({ type: "send_links", key, picked });
  count();
  if (!reply?.ok) return status(reply?.message || "Something went wrong.", "bad");
  pick(false);
  for (const i of picked) rows[i].box.checked = false;
  count();
  return status(`${reply.count} links were sent to TezLoad.`, "good");
});
filter();
count();

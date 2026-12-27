import { sizeText } from "./lib/formats.js";
import { hostOf } from "./lib/rules.js";

const $ = (id) => document.getElementById(id);
const ask = (type, fields = {}) => chrome.runtime.sendMessage({ type, ...fields }).catch(() => ({ ok: false, message: "Something went wrong. Open this window again." }));
const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
const tabId = tab?.id;

function problem(text) {
  $("notice").textContent = text || "Something went wrong.";
  $("notice").hidden = false;
}

async function run(button, type, fields) {
  button.disabled = true;
  const reply = await ask(type, { tabId, ...fields });
  button.disabled = false;
  if (reply?.ok) close();
  else problem(reply?.message);
}

function mediaRow(item) {
  const row = document.createElement("li");
  const text = document.createElement("div");
  const name = document.createElement("b");
  const about = document.createElement("span");
  const button = document.createElement("button");
  text.className = "grow";
  about.className = "dim";
  name.textContent = name.title = item.name || hostOf(item.url);
  const stream = item.kind !== "file";
  about.textContent = [{ hls: "HLS stream", dash: "DASH stream" }[item.kind] ?? (item.ext.toUpperCase() || "Media file"), sizeText(item.size)].filter(Boolean).join(" · ");
  button.type = "button";
  button.textContent = stream ? "Qualities" : "Download";
  button.setAttribute("aria-label", `${button.textContent}: ${name.textContent}`);
  button.addEventListener("click", () => run(button, stream ? "open_panel" : "media_download", { mediaId: item.id }));
  text.append(name, about);
  row.append(text, button);
  return row;
}

let hidden = false;
function showSite(state) {
  hidden = state.hidden;
  $("site").textContent = hidden ? "Show video button on this site" : "Hide video button on this site";
  $("site").disabled = !state.site || !state.videoButton;
  if (!state.videoButton) $("site").textContent = "Video button is off in Options";
}

async function showPage() {
  const state = await ask("popup_state", { tabId });
  if (!Array.isArray(state?.media)) return problem(state?.message);
  $("enabled").checked = state.enabled;
  $("media").replaceChildren(...state.media.map(mediaRow));
  $("no-media").hidden = state.media.length > 0;
  for (const id of ["qualities", "links"]) $(id).disabled = !state.site;
  if (state.notice) problem(state.notice);
  showSite(state);
}

async function showConnection() {
  const app = await ask("connect");
  $("connection").className = app.connected ? "good" : "bad";
  $("connection").textContent = app.connected ? `Connected to TezLoad ${app.appVersion}` : app.message;
  if (app.connected && !app.captureEnabled) $("catch-note").textContent = "Catching is turned off in the TezLoad app.";
}

$("enabled").addEventListener("change", (event) => ask("set_enabled", { enabled: event.target.checked }));
$("qualities").addEventListener("click", (event) => run(event.target, "open_panel"));
$("links").addEventListener("click", (event) => run(event.target, "collect_links"));
$("options").addEventListener("click", () => { chrome.runtime.openOptionsPage(); close(); });
$("site").addEventListener("click", async () => {
  await ask("hide_button", { tabId, hide: !hidden });
  await showPage();
});
await Promise.all([showPage(), showConnection()]);

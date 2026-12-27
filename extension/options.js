import { cleanSettings } from "./lib/rules.js";

const $ = (id) => document.getElementById(id);
const CHECKS = ["enabled", "videoButton", "videoAhead", "videoSignIn"];
const LISTS = ["allowSites", "blockSites", "hiddenSites"];
const words = (text) => text.split(/[\s,;]+/).filter(Boolean);

function show(settings) {
  for (const id of CHECKS) $(id).checked = settings[id];
  for (const id of LISTS) $(id).value = settings[id].join("\n");
  $("fileTypes").value = settings.fileTypes.join(" ");
  $("minSizeKB").value = settings.minSizeKB;
}

function status(text, good) {
  $("status").textContent = text;
  $("status").className = good ? "good" : "bad";
}

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const typed = { minSizeKB: $("minSizeKB").value, fileTypes: words($("fileTypes").value) };
  for (const id of CHECKS) typed[id] = $(id).checked;
  for (const id of LISTS) typed[id] = words($(id).value);
  const settings = cleanSettings(typed);
  const dropped = [...LISTS, "fileTypes"].some((id) => new Set(typed[id]).size > settings[id].length);
  try {
    await chrome.storage.local.set({ settings });
    show(settings);
    status(dropped ? "Saved. Repeated or invalid entries were removed." : "Saved.", true);
  } catch {
    status("Could not save. Try again.", false);
  }
});
$("form").addEventListener("input", () => status("Not saved yet.", false));
$("manage").addEventListener("click", () => chrome.tabs.create({ url: `chrome://extensions/?id=${chrome.runtime.id}` }));

show(cleanSettings((await chrome.storage.local.get("settings")).settings));
const allowed = await chrome.extension.isAllowedIncognitoAccess();
$("private").textContent = allowed
  ? "TezLoad works in private windows, because you allowed it."
  : 'TezLoad does not work in private windows. To allow it, open the settings below and turn on "Allow in Incognito" (Chrome) or "Allow in Private" (Brave).';

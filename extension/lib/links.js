// Finding and cleaning the links of a page.
import { extensionOf, isGoodUrl, urlFileName, withoutHash } from "./rules.js";

export const MAX_LINKS = 5000;
const MAX_CHARS = 3_000_000; // storage.session holds 10 MB in total

/** Runs INSIDE the page (chrome.scripting), so it must not use anything from outside itself. */
export function collectLinks(onlySelected) {
  const ranges = [];
  if (onlySelected) {
    const selection = getSelection();
    if (!selection || selection.isCollapsed) return [];
    for (let i = 0; i < selection.rangeCount; i++) ranges.push(selection.getRangeAt(i));
    if (!ranges.length) return [];
  }
  const seen = new Set();
  const found = [];
  for (const node of document.querySelectorAll("a[href], area[href]")) {
    const url = node.href;
    if (typeof url !== "string" || seen.has(url)) continue; // links inside SVG are objects
    if (onlySelected && !ranges.some((range) => range.intersectsNode(node))) continue;
    seen.add(url);
    const text = node.textContent || node.getAttribute("title") || node.getAttribute("aria-label") || node.getAttribute("alt") || "";
    found.push({ url, text: text.slice(0, 1000).replace(/\s+/g, " ").trim().slice(0, 200) });
    if (found.length > 20_000) break;
  }
  return found;
}

/** Joins the lists of all frames: no duplicates, no page anchors, only safe links. */
export function mergeLinks(lists, pageUrl = "") {
  const page = withoutHash(pageUrl);
  const byUrl = new Map();
  let chars = 0;
  let cut = false;
  for (const link of lists.flatMap((l) => (Array.isArray(l) ? l : []))) {
    if (!isGoodUrl(link?.url)) continue;
    const url = withoutHash(link.url);
    if (url === page) continue;
    const text = typeof link.text === "string" ? link.text.slice(0, 200) : "";
    const known = byUrl.get(url);
    if (known) {
      known.text ||= text;
    } else if (byUrl.size >= MAX_LINKS || chars + url.length > MAX_CHARS) {
      cut = true;
    } else {
      byUrl.set(url, { url, text });
      chars += url.length + text.length;
    }
  }
  return { links: [...byUrl.values()], cut };
}

const KINDS = {
  video: "mp4 mkv webm mov avi wmv flv m4v mpg mpeg ts 3gp m3u8 mpd",
  audio: "mp3 m4a flac wav ogg opus aac wma weba",
  image: "jpg jpeg png gif webp svg bmp tif tiff avif ico",
  document: "pdf doc docx xls xlsx ppt pptx odt ods odp txt csv epub rtf md",
  archive: "zip rar 7z gz tar bz2 xz iso cab zst tgz",
  program: "exe msi msix apk dmg deb rpm jar bat appimage",
};
const KIND_OF = new Map(Object.entries(KINDS).flatMap(([kind, types]) => types.split(" ").map((t) => [t, kind])));

export function linkKind(url) {
  return KIND_OF.get(extensionOf(urlFileName(url))) ?? "other";
}

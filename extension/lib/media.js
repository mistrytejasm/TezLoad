// Decides which network answers are video or audio. No chrome.* calls here.
import { extensionOf, mimeOf, urlFileName } from "./rules.js";

export const MAX_PER_TAB = 50;
const MAX_MEDIA_URL = 8192;
const HLS = new Set(["application/vnd.apple.mpegurl", "application/x-mpegurl", "audio/mpegurl", "audio/x-mpegurl"]);
const FILES = new Set("mp4 m4v webm mkv mov avi flv wmv mpg mpeg 3gp mp3 m4a flac wav ogg oga opus aac weba".split(" "));
const PIECES = new Set("ts m4s m4f cmfv cmfa".split(" "));
const PIECE_TYPES = new Set(["video/mp2t", "video/iso.segment", "audio/iso.segment"]);
const PIECE_NAME = /(^|[^a-z])(seg|segment|chunk|frag|fragment|init)[-_.]?\d*/i;
const GENERIC = new Set(["", "application/octet-stream", "binary/octet-stream"]);

export function header(details, name) {
  return details.responseHeaders?.find((h) => h.name.toLowerCase() === name)?.value ?? "";
}

/** Returns {kind: "hls" | "dash" | "file", url, name, ext, size, type}, or null. */
export function classifyMedia(details) {
  const { url, type } = details;
  if (details.method !== "GET" || details.statusCode < 200 || details.statusCode > 299) return null;
  if (!/^https?:/i.test(url) || url.length > MAX_MEDIA_URL) return null;
  const mime = mimeOf(header(details, "content-type"));
  const name = urlFileName(url).slice(0, 200);
  const ext = extensionOf(name);
  if (mime === "text/html") return null; // an error or login page
  const found = (kind) => ({ kind, url, name, ext, type, size: kind === "file" ? fullSize(details) : null });
  if (HLS.has(mime) || ext === "m3u8") return found("hls");
  if (mime === "application/dash+xml" || ext === "mpd") return found("dash");
  if (PIECES.has(ext) || PIECE_TYPES.has(mime) || PIECE_NAME.test(name)) return null;
  const isMedia = /^(video|audio)\//.test(mime) || (GENERIC.has(mime) && FILES.has(ext));
  // Players fetch stream pieces with scripts, so those need a real media file name.
  return isMedia && (type === "media" || type === "main_frame" || FILES.has(ext)) ? found("file") : null;
}

function fullSize(details) {
  const total = /\/(\d+)\s*$/.exec(header(details, "content-range"))?.[1];
  const size = Number(total ?? (details.statusCode === 206 ? 0 : header(details, "content-length")));
  return Number.isSafeInteger(size) && size > 0 ? size : null;
}

const isStream = (item) => item.kind !== "file";

export function addMedia(list, item) {
  if (list.some((m) => m.url === item.url)) return list;
  // Once a stream list is known, files loaded by scripts are almost surely its pieces.
  if (!isStream(item) && item.type === "xmlhttprequest" && list.some(isStream)) return list;
  if (list.length < MAX_PER_TAB) return [...list, item];
  const last = isStream(item) ? list.findLastIndex((m) => !isStream(m)) : -1;
  return last < 0 ? list : [...list.toSpliced(last, 1), item];
}

/** True when this answer replaces the page in the tab (and is not just a download). */
export function startsNewPage(details) {
  if (details.type !== "main_frame" || details.statusCode === 204 || details.statusCode === 205) return false;
  if (details.statusCode >= 300 && details.statusCode < 400) return false;
  if (/^\s*attachment/i.test(header(details, "content-disposition"))) return false;
  const mime = mimeOf(header(details, "content-type"));
  return /^(text|image|video|audio)\//.test(mime) || /^application\/(xhtml\+xml|xml|json|pdf)$/.test(mime);
}

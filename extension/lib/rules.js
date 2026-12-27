// Link checks, site matching and the "should TezLoad take this?" rules. No chrome.* calls here.

export const MAX_URL = 32_768;
const SCHEMES = new Set(["http:", "https:", "ftp:", "ftps:"]);

export const DEFAULTS = Object.freeze({
  enabled: true, // catch downloads
  videoButton: true,
  videoAhead: true, // look for the qualities as soon as a video is there
  videoSignIn: false, // send the site's cookies when looking for video qualities
  allowSites: [], // always take, whatever the type or size
  blockSites: [], // never take
  fileTypes: [], // empty means every type
  minSizeKB: 0,
  hiddenSites: [], // no floating video button here
});

const MIME_TYPES = {
  "application/zip": "zip", "application/x-zip-compressed": "zip", "application/x-7z-compressed": "7z",
  "application/vnd.rar": "rar", "application/x-rar-compressed": "rar", "application/gzip": "gz",
  "application/pdf": "pdf", "application/x-msdownload": "exe", "application/x-msi": "msi",
  "application/vnd.microsoft.portable-executable": "exe", "audio/mpeg": "mp3", "audio/mp4": "m4a",
  "audio/flac": "flac", "audio/ogg": "ogg", "audio/wav": "wav", "audio/webm": "weba", "video/mp4": "mp4",
  "video/webm": "webm", "video/x-matroska": "mkv", "video/quicktime": "mov", "image/jpeg": "jpg",
  "image/png": "png", "image/gif": "gif", "image/webp": "webp", "text/plain": "txt", "text/csv": "csv",
};

export function isGoodUrl(value) {
  if (typeof value !== "string" || !value || value.length > MAX_URL || /[\x00-\x20\x7f]/.test(value)) return false;
  try {
    const url = new URL(value);
    return SCHEMES.has(url.protocol) && url.hostname !== "";
  } catch {
    return false;
  }
}

export function hostOf(value) {
  try {
    return new URL(value).hostname.toLowerCase();
  } catch {
    return "";
  }
}

export function withoutHash(value) {
  const at = String(value ?? "").indexOf("#");
  return at < 0 ? String(value ?? "") : value.slice(0, at);
}

/** Turns "https://Example.com/x" or "*.example.com" into "example.com"; null if it is not a site. */
export function cleanSite(text) {
  let value = String(text ?? "").trim().toLowerCase().replace(/^\*\./, "");
  if (!value || /\s/.test(value)) return null;
  if (!value.includes("://")) value = `http://${value}`;
  return hostOf(value) || null;
}

/** True when the address is on one of the sites or on a subdomain of one. */
export function onSite(url, sites) {
  const host = hostOf(url);
  return host !== "" && sites.some((site) => host === site || host.endsWith(`.${site}`));
}

/** The last extension in a name, such as "zip". */
export function extensionOf(name) {
  return /\.([a-z0-9]{1,8})$/i.exec(String(name ?? "").trim())?.[1].toLowerCase() ?? "";
}

export function urlFileName(url) {
  try {
    const last = new URL(url).pathname.split("/").pop();
    try {
      return decodeURIComponent(last);
    } catch {
      return last;
    }
  } catch {
    return "";
  }
}

export function mimeOf(value) {
  return String(value ?? "").split(";")[0].trim().toLowerCase();
}

export function fileType({ fileName, url, mime }) {
  return extensionOf(fileName) || extensionOf(urlFileName(url)) || MIME_TYPES[mimeOf(mime)] || "";
}

const list = (value, clean) => (Array.isArray(value) ? [...new Set(value.map(clean).filter(Boolean))].slice(0, 2000) : []);
const flag = (value, fallback) => (typeof value === "boolean" ? value : fallback);

/** Saved settings may be old or damaged. This always returns a complete, valid set. */
export function cleanSettings(saved) {
  const s = saved && typeof saved === "object" ? saved : {};
  const size = Math.floor(Number(s.minSizeKB));
  return {
    enabled: flag(s.enabled, DEFAULTS.enabled),
    videoButton: flag(s.videoButton, DEFAULTS.videoButton),
    videoAhead: flag(s.videoAhead, DEFAULTS.videoAhead),
    videoSignIn: flag(s.videoSignIn, DEFAULTS.videoSignIn),
    allowSites: list(s.allowSites, cleanSite),
    blockSites: list(s.blockSites, cleanSite),
    fileTypes: list(s.fileTypes, (t) => /^\.?([a-z0-9]{1,8})$/i.exec(String(t).trim())?.[1].toLowerCase()),
    minSizeKB: size > 0 && Number.isFinite(size) ? size : 0,
    hiddenSites: list(s.hiddenSites, cleanSite),
  };
}

export function isBlocked({ url, referrer }, settings) {
  return !settings.enabled || onSite(url, settings.blockSites) || onSite(referrer, settings.blockSites);
}

export function rulesAllow(file, settings) {
  if (isBlocked(file, settings)) return false;
  if (onSite(file.url, settings.allowSites) || onSite(file.referrer, settings.allowSites)) return true;
  if (settings.fileTypes.length && !settings.fileTypes.includes(fileType(file))) return false;
  return !(file.size >= 0 && file.size < settings.minSizeKB * 1024);
}

/** Like the browser's normal policy: other sites learn only the site name, not the page. */
export function referrerFor(target, page) {
  try {
    const from = new URL(page);
    const to = new URL(target);
    if (!/^https?:$/.test(from.protocol)) return undefined;
    if (from.protocol === "https:" && to.protocol !== "https:") return undefined;
    if (from.origin !== to.origin) return `${from.origin}/`;
    from.hash = from.username = from.password = "";
    return from.href;
  } catch {
    return undefined;
  }
}

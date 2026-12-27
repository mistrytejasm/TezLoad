// Reads the cookies one link needs, from the right cookie store.
import { hostOf } from "./rules.js";

/** Normal and private windows have separate stores. Returns null when the right one is unknown. */
async function storeFor({ tabId, incognito }) {
  const stores = await chrome.cookies.getAllCookieStores();
  if (tabId != null) {
    const store = stores.find((s) => s.tabIds.includes(tabId));
    if (store) return store.id;
  }
  if (!incognito) return undefined; // the default store of this worker
  const tabs = await chrome.tabs.query({});
  const secret = new Set(tabs.filter((t) => t.incognito).map((t) => t.id));
  return stores.find((s) => s.tabIds.some((id) => secret.has(id)))?.id ?? null;
}

/** A partitioned cookie belongs to one top-level site. Use it only for this link or its page. */
function belongs(cookie, url, page) {
  const site = cookie.partitionKey?.topLevelSite;
  if (!site) return true;
  const top = hostOf(site);
  return [hostOf(url), hostOf(page)].some((host) => host && (host === top || host.endsWith(`.${top}`)));
}

export async function cookiesFor({ url, page, tabId, incognito = false }) {
  if (!/^https?:/i.test(url)) return undefined;
  try {
    const storeId = await storeFor({ tabId, incognito });
    if (storeId === null) return undefined;
    const query = storeId === undefined ? { url } : { url, storeId };
    const all = await chrome.cookies.getAll({ ...query, partitionKey: {} }).catch(() => chrome.cookies.getAll(query));
    return all.filter((c) => belongs(c, url, page)).map((c) => {
      const { name, value, domain, path, secure, httpOnly, expirationDate } = c;
      return { name, value, domain, path, secure, httpOnly, ...(expirationDate && { expirationDate }) };
    });
  } catch {
    return undefined;
  }
}

/** For a list of links: the cookies of its first 30 sites, each cookie once. The app sends each only to its own site. */
export async function cookiesForAll(urls, { page, tabId, incognito }) {
  const sites = new Map();
  for (const url of urls) if (!sites.has(hostOf(url)) && sites.size < 30) sites.set(hostOf(url), url);
  const found = await Promise.all([...sites.values()].map((url) => cookiesFor({ url: new URL("/", url).href, page, tabId, incognito })));
  const once = new Map(found.flatMap((list) => list ?? []).map((c) => [JSON.stringify([c.name, c.domain, c.path]), c]));
  return once.size ? [...once.values()] : undefined;
}

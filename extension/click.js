// Runs before the page. Tells the worker about Alt+click ("let the browser do this one").
// pointerdown comes before click, so the message is on its way before a download can start.
(() => {
  const tell = (message) => {
    try {
      chrome.runtime.sendMessage(message).catch(() => {});
    } catch {
      // The extension was reloaded; this page keeps working without it.
    }
  };
  const onClick = (event) => {
    if (!event.isTrusted || !event.altKey) return;
    const link = event.composedPath().find((node) => typeof node.href === "string");
    tell({ type: "bypass", url: link?.href });
  };
  addEventListener("pointerdown", onClick, true);
  addEventListener("keydown", (event) => { if (event.key === "Enter") onClick(event); }, true);
  addEventListener("pageshow", (event) => { if (event.persisted) tell({ type: "page_restored" }); });
})();

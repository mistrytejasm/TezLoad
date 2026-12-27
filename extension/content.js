// The floating video button and its quality list. Everything is inside a closed shadow root, and
// all text is set with textContent, because the page and the video title can't be trusted.
(() => {
  if (globalThis.tezloadLoaded) return;
  globalThis.tezloadLoaded = true;

  const MIN_WIDTH = 200;
  const MIN_HEIGHT = 110;
  const MAX_BUTTONS = 12;
  const GIVE_UP = 180_000;
  const CSS = `
    :host { all: initial; }
    * { box-sizing: border-box; font-family: "Segoe UI", system-ui, sans-serif; }
    .button, .panel { position: fixed; z-index: 2147483647; }
    .button { display: flex; align-items: center; gap: 6px; height: 32px; padding: 0 12px 0 8px; border: 1px solid #ffffff40;
      border-radius: 16px; background: #0b5e57; color: #fff; font-size: 13px; font-weight: 600; cursor: pointer;
      opacity: .88; touch-action: none; user-select: none; box-shadow: 0 2px 8px #0006; }
    .button:hover, .button:focus-visible { opacity: 1; background: #0d7068; }
    svg { width: 16px; height: 16px; fill: #ffc83d; }
    :focus-visible { outline: 3px solid #ffc83d; outline-offset: 2px; }
    .panel { --bg: #fff; --text: #17211f; --dim: #56635f; --line: #d9e0de; --hover: #e6f3f1; --accent: #0b5e57; --bad: #a3221a;
      width: 340px; max-width: calc(100vw - 16px); max-height: min(460px, calc(100vh - 16px)); display: flex; flex-direction: column;
      background: var(--bg); color: var(--text); border: 1px solid var(--line); border-radius: 12px; box-shadow: 0 8px 32px #0007;
      font-size: 13px; line-height: 1.4; color-scheme: light; }
    header { display: flex; align-items: start; gap: 8px; padding: 12px 12px 8px 14px; }
    h2 { flex: 1; margin: 0; font-size: 14px; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2;
      -webkit-box-orient: vertical; overflow: hidden; }
    .body { overflow: auto; padding: 0 14px 8px; overscroll-behavior: contain; }
    h3 { margin: 10px 0 4px; font-size: 12px; color: var(--dim); }
    .panel button { font: inherit; color: inherit; background: none; border: 1px solid transparent; border-radius: 8px; cursor: pointer; }
    .option { display: flex; width: 100%; gap: 10px; padding: 7px 8px; text-align: left; align-items: baseline; }
    .option b { min-width: 74px; }
    .option span { color: var(--dim); font-size: 12px; }
    .option:hover { background: var(--hover); }
    button:disabled { opacity: .5; cursor: default; }
    .panel .close { width: 28px; height: 28px; font-size: 18px; line-height: 1; }
    .close:hover { background: var(--hover); }
    label { display: flex; align-items: center; gap: 8px; margin: 4px 0; }
    select { font: inherit; color: inherit; background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: 4px 6px; }
    .hint { color: var(--dim); font-size: 12px; margin: 4px 0; }
    .bad { color: var(--bad); }
    footer { border-top: 1px solid var(--line); padding: 8px 14px; display: flex; justify-content: space-between; gap: 8px; }
    .panel footer button { color: var(--accent); padding: 4px 6px; }
    footer button:hover { text-decoration: underline; }
    @media (prefers-color-scheme: dark) {
      .panel { --bg: #1a2321; --text: #e8efed; --dim: #a5b3af; --line: #35423f; --hover: #263431; --accent: #6fd3c7; --bad: #ff9d94; color-scheme: dark; }
    }`;

  const make = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };
  const icon = () => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 16 16");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", "M9 0 3 7h4l-1 5 6-7H8zM1 10h2v3h10v-3h2v5H1z");
    svg.append(path);
    return svg;
  };
  const ask = async (message) => {
    try {
      return await chrome.runtime.sendMessage(message);
    } catch {
      return { ok: false, state: "failed", message: "The TezLoad extension was updated. Reload this page." };
    }
  };

  let host;
  let root;
  let show = false;
  let timer;
  let panel; // {node, opener, closed}
  const looks = new Map(); // look-ups that are still going on
  let lookedAhead; // the address that was looked up before a click
  let calm; // the address at the last check
  const buttons = new Map(); // video -> {node, dx, dy}

  function prepare() {
    if (!root) {
      host = document.createElement("div");
      root = host.attachShadow({ mode: "closed" });
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(CSS);
      root.adoptedStyleSheets = [sheet];
      // Page shortcuts (space, k, f) must not react while someone uses our controls.
      for (const name of ["keydown", "keyup", "keypress", "click", "dblclick", "pointerdown", "pointerup", "mousedown", "mouseup"]) {
        host.addEventListener(name, (event) => event.stopPropagation());
      }
    }
    if (!host.isConnected) document.documentElement.append(host);
  }

  const clamp = (value, max) => Math.max(4, Math.min(value, Math.max(4, max - 4)));

  function place() {
    if (document.hidden) return;
    const videos = show && !document.fullscreenElement ? [...document.querySelectorAll("video")] : [];
    const visible = videos.map((video) => [video, video.getBoundingClientRect()]).filter(([video, box]) =>
      box.width >= MIN_WIDTH && box.height >= MIN_HEIGHT && box.bottom > 40 && box.right > 40 &&
      box.top < innerHeight - 20 && box.left < innerWidth - 20 && video.checkVisibility({ visibilityProperty: true })).slice(0, MAX_BUTTONS);
    const wanted = new Set(visible.map(([video]) => video));
    for (const [video, { node }] of buttons) {
      const busy = node === root.activeElement || panel?.opener === node;
      if (!wanted.has(video)) {
        node.hidden = true;
        node.style.display = "none";
        if (!video.isConnected && !busy) {
          node.remove();
          buttons.delete(video);
        }
      }
    }
    if (!visible.length) return;
    lookAhead(visible.map(([video]) => video));
    prepare();
    for (const [video, box] of visible) {
      const button = buttons.get(video) ?? addButton(video);
      button.node.hidden = false;
      button.node.style.display = "";
      const width = button.node.offsetWidth;
      button.node.style.left = `${clamp(Math.min(box.right, innerWidth) - width - 10 + button.dx, innerWidth - width)}px`;
      button.node.style.top = `${clamp(Math.max(box.top, 0) + 10 + button.dy, innerHeight - 32)}px`;
    }
  }

  /** Finds the qualities before the user asks. Short clips and loops are ads, previews or decoration. */
  function lookAhead(videos) {
    const steady = calm === location.href;
    calm = location.href;
    if (!steady || lookedAhead === calm || panel) return;
    if (!videos.some((video) => video.readyState > 0 && !video.loop && video.duration > 5)) return;
    lookedAhead = calm;
    look({ ahead: true });
  }

  /** One look-up for each address, shared by the early look and the list. Ends with the final answer. */
  function look({ mediaId, ahead, fresh }) {
    const key = `${location.href}\n${mediaId ?? ""}`;
    if (looks.has(key) && !fresh) return looks.get(key);
    const run = (async () => {
      const began = Date.now();
      let reply = await ask({ type: "probe", mediaId, ahead, fresh });
      const token = reply?.token;
      while (reply?.state === "working") {
        if (Date.now() - began > GIVE_UP) return { state: "failed", message: "This is taking too long. Try again later." };
        reply = await ask({ type: "formats", token });
        if (reply?.state === "working") await new Promise((resolve) => setTimeout(resolve, 1000));
      }
      return { ...reply, token };
    })().finally(() => { if (looks.get(key) === run) looks.delete(key); });
    looks.set(key, run);
    return run;
  }

  function addButton(video) {
    const node = make("button", { className: "button", type: "button", title: "Choose a quality. Drag, or use the arrow keys, to move this button." },
      icon(), make("span", { textContent: "Download" }));
    node.setAttribute("aria-label", "Download this video with TezLoad");
    const button = { node, dx: 0, dy: 0 };
    let start = null;
    let dragged = false;
    node.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      start = { x: event.clientX - button.dx, y: event.clientY - button.dy, fromX: event.clientX, fromY: event.clientY };
      dragged = false;
      node.setPointerCapture(event.pointerId);
    });
    node.addEventListener("pointermove", (event) => {
      if (!start) return;
      dragged ||= Math.hypot(event.clientX - start.fromX, event.clientY - start.fromY) > 5;
      if (!dragged) return;
      button.dx = event.clientX - start.x;
      button.dy = event.clientY - start.y;
      place();
    });
    for (const name of ["pointerup", "pointercancel"]) node.addEventListener(name, () => { start = null; });
    node.addEventListener("keydown", (event) => {
      const step = { ArrowLeft: [-16, 0], ArrowRight: [16, 0], ArrowUp: [0, -16], ArrowDown: [0, 16] }[event.key];
      if (!step) return;
      event.preventDefault();
      button.dx += step[0];
      button.dy += step[1];
      place();
    });
    node.addEventListener("click", (event) => {
      if (!event.isTrusted || dragged) {
        dragged = false;
        return;
      }
      openPanel(node);
    });
    buttons.set(video, button);
    root.append(node);
    return button;
  }

  // The quality list

  function closePanel() {
    if (!panel) return;
    panel.closed = true;
    panel.node.remove();
    const { opener } = panel;
    panel = null;
    if (opener?.isConnected) opener.focus();
  }

  function openPanel(opener, mediaId) {
    closePanel();
    prepare();
    const title = make("h2", { textContent: "Looking for qualities", id: "title" });
    const close = make("button", { className: "close", type: "button", textContent: "\u00d7", title: "Close" });
    close.setAttribute("aria-label", "Close");
    const body = make("div", { className: "body" });
    body.setAttribute("aria-live", "polite");
    const hide = make("button", { type: "button", textContent: "Hide button on this site" });
    const node = make("section", { className: "panel" }, make("header", {}, title, close), body, make("footer", {}, hide));
    node.setAttribute("role", "dialog");
    node.setAttribute("aria-labelledby", "title");
    const mine = { node, opener, title, body, closed: false };
    panel = mine;
    close.addEventListener("click", closePanel);
    hide.addEventListener("click", (event) => {
      if (!event.isTrusted) return;
      show = false;
      closePanel();
      place();
      ask({ type: "hide_site" });
    });
    node.addEventListener("keydown", (event) => { if (event.key === "Escape") closePanel(); });
    root.append(node);
    const box = opener?.getBoundingClientRect() ?? { right: innerWidth - 12, bottom: 4 };
    const roomBelow = innerHeight - box.bottom - 14;
    node.style.left = `${clamp(box.right - node.offsetWidth, innerWidth - node.offsetWidth)}px`;
    node.style.top = `${clamp(roomBelow < 260 ? innerHeight - 470 : box.bottom + 6, innerHeight - 120)}px`;
    node.style.maxHeight = `${Math.min(460, innerHeight - node.offsetTop - 8)}px`;
    close.focus();
    find(mine, mediaId);
  }

  async function find(mine, mediaId, fresh = false) {
    mine.title.textContent = "Looking for qualities";
    const seconds = make("p", { className: "hint" });
    seconds.setAttribute("aria-hidden", "true"); // a screen reader would read every second
    const began = Date.now();
    const count = setInterval(() => { seconds.textContent = `${Math.round((Date.now() - began) / 1000)} s`; }, 1000);
    const words = make("p", { textContent: "Most sites need 5 to 15 seconds. You can close this box: TezLoad keeps looking." });
    const slow = setTimeout(() => mine.body.replaceChildren(words, seconds), 300); // no flicker for a known list
    let reply = await look({ mediaId, fresh });
    if (reply.state === "idle") reply = await look({ mediaId }); // the early look was not allowed, a click is
    clearInterval(count);
    clearTimeout(slow);
    if (mine.closed) return;
    if (reply.state === "ready") list(mine, reply.token, reply, () => find(mine, mediaId, true));
    else problem(mine, reply.message, () => find(mine, mediaId));
  }

  function problem(mine, text, retry) {
    mine.title.textContent = "No download list";
    const again = make("button", { type: "button", className: "option", textContent: "Try again" });
    again.addEventListener("click", retry);
    mine.body.replaceChildren(make("p", { className: "bad", textContent: text || "Something went wrong." }), again);
  }

  function list(mine, token, { title, groups }, retry) {
    mine.title.textContent = title || document.title || "Video";
    const status = make("p", { className: "bad" });
    status.setAttribute("role", "status");
    const convert = make("select", {}, ...[["", "Original (best)"], ["mp3", "MP3"], ["m4a", "M4A"], ["flac", "FLAC"], ["wav", "WAV"]]
      .map(([value, text]) => make("option", { value, textContent: text })));
    const parts = groups.map((group) => {
      const audioOnly = group.id === "audio";
      const section = make("section", {}, make("h3", { textContent: group.title }));
      if (audioOnly) {
        section.append(make("label", {}, "Save as", convert),
          make("p", { className: "hint", textContent: "Converting does not improve the original sound." }));
      }
      for (const option of group.options) {
        const node = make("button", { type: "button", className: "option" },
          make("b", { textContent: option.label }), make("span", { textContent: option.detail }));
        node.addEventListener("click", async (event) => {
          if (!event.isTrusted) return;
          const all = mine.body.querySelectorAll("button");
          for (const b of all) b.disabled = true;
          status.textContent = "";
          const choice = { ids: option.ids, ...(audioOnly && { audioOnly, convert: convert.value }) };
          const reply = await ask({ type: "add_media", token, choice });
          if (mine.closed) return;
          if (reply?.ok) {
            const next = reply.asking ? " Look at the TezLoad window to start it." : "";
            mine.body.replaceChildren(make("p", { textContent: `Sent to TezLoad: ${option.label}.${next}` }));
            setTimeout(() => { if (panel === mine) closePanel(); }, 2500);
            return;
          }
          for (const b of all) b.disabled = false;
          status.textContent = reply?.message || "Something went wrong.";
          status.scrollIntoView({ block: "nearest" });
        });
        section.append(node);
      }
      return section;
    });
    const again = make("button", { type: "button", className: "option", textContent: "Look again" });
    again.addEventListener("click", retry);
    mine.body.replaceChildren(status, ...parts, again);
    if (root.activeElement?.className === "close") mine.body.querySelector(".option")?.focus();
  }

  function setShow(value) {
    show = value === true;
    clearInterval(timer);
    if (show) timer = setInterval(place, 700); // videos can appear, move and disappear at any time
    place();
  }

  chrome.runtime.onMessage.addListener((message, sender) => {
    if (sender.id !== chrome.runtime.id) return;
    if (message.type === "video_state") setShow(message.show);
    if (message.type === "open_panel") openPanel(null, message.mediaId);
  });
  addEventListener("scroll", place, { capture: true, passive: true });
  addEventListener("resize", place, { passive: true });
  document.addEventListener("fullscreenchange", place);
  document.addEventListener("visibilitychange", place);
  ask({ type: "video_state" }).then((state) => setShow(state?.show));
})();

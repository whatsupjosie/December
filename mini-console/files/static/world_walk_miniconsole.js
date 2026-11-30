/* The on-set mini console inside Pub World.
 *
 * Her words: "the mini console goes in pub world. So the director can operate from inside there if they need to." And why:
 * "you might need the video switcher and director's console inside of Pub World. So everybody's together, as opposed to
 * some people being in the control room and some people not."
 *
 * This file only puts the existing console page (/static/mini_console.html) in a panel over the walker. It does not
 * control a camera itself: the page in the panel talks to the switcher's own routes, which decide who may use them
 * (a moderator or the owner; anyone else is told so by the page).
 *
 *   window.PubCastMiniConsole.open()    show the panel (loads the console page)
 *   window.PubCastMiniConsole.close()   hide it and unload the page, so its polling and any held joystick stop
 *   window.PubCastMiniConsole.isOpen()
 *
 * The button is shown only to a signed-in moderator or owner. The walker stops taking walking keys and clicks while the
 * panel is open (world_walk.html inputLocked), so steering the joystick with the arrow keys does not also walk the avatar.
 * Esc closes it, from the walker or from inside the console page (the page tells this one by postMessage).
 */
(function (global) {
  "use strict";

  const PAGE = "/static/mini_console.html";
  const CLOSE_MESSAGE = "pubcast-mini-console-close";
  const ALLOWED_ROLES = new Set(["mod", "owner"]);   // the switcher routes ask for the "mod" rank or above
  const S = { open: false, root: null, frame: null, button: null, returnFocus: null };

  const el = (tag, props) => Object.assign(document.createElement(tag), props || {});

  function who() {
    try { return global.ReachAuth && global.ReachAuth.getUser ? global.ReachAuth.getUser() : null; } catch (e) { return null; }
  }
  const mayUse = () => { const u = who(); return !!(u && typeof u === "object" && ALLOWED_ROLES.has(String(u.role || "").toLowerCase())); };

  const CSS = "#miniConsolePanel{position:fixed;right:12px;bottom:12px;z-index:40;width:min(1040px,calc(100vw - 24px));height:min(86vh,1100px);display:flex;flex-direction:column;"
    + "background:#100f0d;color:#f6e5c5;border:1px solid #bd9459;border-radius:14px;box-shadow:0 12px 40px rgba(0,0,0,.6);overflow:hidden;font:14px/1.4 system-ui,-apple-system,'Segoe UI',sans-serif}"
    + "#miniConsolePanel[hidden]{display:none}"
    + "#miniConsolePanel .mc-head{display:flex;align-items:center;gap:10px;padding:6px 10px;background:#1b1712;border-bottom:1px solid #4a3b26}"
    + "#miniConsolePanel .mc-title{flex:1;font-weight:600}"
    + "#miniConsolePanel .mc-close{background:#2b2418;color:#f6e5c5;border:1px solid #bd9459;border-radius:8px;padding:6px 12px;min-height:32px;cursor:pointer;font:inherit}"
    + "#miniConsolePanel .mc-close:focus-visible{outline:3px solid #fff;outline-offset:2px}"
    + "#miniConsolePanel iframe{flex:1;width:100%;border:0;background:#100f0d}";

  function build() {
    if (S.root) return;
    document.head.appendChild(el("style", { id: "miniConsole-style", textContent: CSS }));
    const root = el("div", { id: "miniConsolePanel", hidden: true });
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-label", "On-set mini console");
    const head = el("div", { className: "mc-head" });
    const close = el("button", { type: "button", className: "mc-close", textContent: "Close console" });
    close.addEventListener("click", () => api.close());
    head.append(el("span", { className: "mc-title", textContent: "On-set mini console" }), close);
    root.append(head);
    document.body.appendChild(root);
    S.root = root;
    S.close = close;
  }

  function button() {
    if (S.button || !mayUse()) return;
    const banner = document.getElementById("banner");
    if (!banner) return;
    const b = el("button", { type: "button", id: "miniConsoleBtn", textContent: "Mini console" });
    b.setAttribute("aria-haspopup", "dialog");
    b.setAttribute("aria-expanded", "false");
    b.addEventListener("click", () => (S.open ? api.close() : api.open()));
    const anchor = document.getElementById("classicLink");
    banner.insertBefore(b, anchor || null);
    S.button = b;
  }

  const api = {
    open() {
      if (S.open || !mayUse()) return;
      build();
      S.returnFocus = document.activeElement;
      S.frame = el("iframe", { src: PAGE, title: "On-set mini console" });
      S.root.append(S.frame);
      S.root.hidden = false;
      S.open = true;
      if (S.button) S.button.setAttribute("aria-expanded", "true");
      S.close.focus();
    },
    close() {
      if (!S.open) return;
      S.open = false;
      S.root.hidden = true;
      if (S.frame) { S.frame.remove(); S.frame = null; }       // unloading the page stops its polling and releases a held joystick
      if (S.button) S.button.setAttribute("aria-expanded", "false");
      const back = S.returnFocus && document.contains(S.returnFocus) ? S.returnFocus : S.button;
      try { if (back && back.focus) back.focus(); } catch (e) { /* focus may be refused; nothing depends on it */ }
    },
    isOpen: () => S.open,
  };

  document.addEventListener("keydown", e => { if (S.open && e.key === "Escape") { e.preventDefault(); api.close(); } });
  global.addEventListener("message", e => {
    if (e.origin === global.location.origin && e.data && e.data.type === CLOSE_MESSAGE && S.open) api.close();
  });

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", button);
  else button();
  global.PubCastMiniConsole = api;
})(window);

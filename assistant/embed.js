/**
 * 小零 Live2D 悬浮助手 — 宿主嵌入脚本
 *
 * 用法（一行）：
 *   <script src="/assistant/embed.js" data-api="http://127.0.0.1:11040"></script>
 *
 * 可选属性：
 *   data-frame          自定义 frame.html 地址
 *   data-icon           小球图标
 *   data-panel-width    展开面板宽（默认 420）
 *   data-panel-height   展开面板高（默认 640）
 *   data-z              层级（默认 2147483000）
 *
 * 只创建一个小球 + 一个按需创建的 iframe，不改宿主 DOM/样式；收起后 iframe 移除。
 */
(function () {
  const script = document.currentScript;
  if (!script || window.__L2D_ASSISTANT__) return;
  window.__L2D_ASSISTANT__ = true;

  const base = new URL(".", script.src);
  const api = script.dataset.api || "";
  const frameUrl = script.dataset.frame
    ? new URL(script.dataset.frame, base).href
    : new URL("frame.html", base).href;
  const iconUrl = script.dataset.icon
    ? new URL(script.dataset.icon, base).href
    : new URL("assets/avatar.png", base).href;
  const panelW = Math.max(300, parseInt(script.dataset.panelWidth || "420", 10));
  const panelH = Math.max(420, parseInt(script.dataset.panelHeight || "640", 10));
  const z = parseInt(script.dataset.z || "2147483000", 10);
  const STORE = "l2d_assistant_pos";

  const style = document.createElement("style");
  style.textContent = `
    .l2d-ball{position:fixed;width:64px;height:64px;border-radius:50%;z-index:${z};
      background-image:url("${iconUrl}");background-size:cover;background-position:center;
      border:2px solid rgba(255,255,255,.85);box-shadow:0 8px 28px rgba(0,0,0,.45),0 0 0 6px rgba(91,140,255,.12);
      cursor:grab;touch-action:none;user-select:none;transition:transform .15s,box-shadow .15s;
      will-change:left,top}
    .l2d-ball:hover{transform:scale(1.06);box-shadow:0 10px 32px rgba(0,0,0,.5),0 0 0 8px rgba(91,140,255,.18)}
    .l2d-ball.l2d-dragging{cursor:grabbing;transform:scale(.96)}
    .l2d-ball::after{content:"";position:absolute;right:2px;bottom:2px;width:12px;height:12px;
      border-radius:50%;background:#38d996;border:2px solid #0b0d12}
    .l2d-frame{position:fixed;border:0;border-radius:18px;z-index:${z};
      box-shadow:0 24px 80px rgba(0,0,0,.55);background:transparent;opacity:0;
      transition:opacity .18s;color-scheme:dark}
    .l2d-frame.l2d-show{opacity:1}
    @media (max-width:600px){.l2d-ball{width:56px;height:56px}}
  `;
  document.head.appendChild(style);

  const saved = (() => {
    try { return JSON.parse(localStorage.getItem(STORE) || "null"); } catch (_) { return null; }
  })();
  let x = saved && Number.isFinite(saved.x) ? saved.x : window.innerWidth - 88;
  let y = saved && Number.isFinite(saved.y) ? saved.y : window.innerHeight - 88;
  let dragging = false, moved = false, sx = 0, sy = 0, ox = 0, oy = 0;

  const clamp = () => {
    const maxX = window.innerWidth - 72;
    const maxY = window.innerHeight - 72;
    x = Math.max(8, Math.min(maxX, x));
    y = Math.max(8, Math.min(maxY, y));
  };
  const place = () => { clamp(); ball.style.left = x + "px"; ball.style.top = y + "px"; };

  const ball = document.createElement("div");
  ball.className = "l2d-ball";
  ball.title = "点击和小零聊天 · 拖动可移动";
  ball.setAttribute("role", "button");
  ball.setAttribute("aria-label", "打开小零助手");
  document.body.appendChild(ball);
  place();

  ball.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    dragging = true; moved = false;
    sx = e.clientX; sy = e.clientY; ox = x; oy = y;
    ball.classList.add("l2d-dragging");
    try { ball.setPointerCapture(e.pointerId); } catch (_) {}
  });
  ball.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    const dx = e.clientX - sx, dy = e.clientY - sy;
    if (Math.abs(dx) + Math.abs(dy) > 4) moved = true;
    x = ox + dx; y = oy + dy;
    place();
  });
  const endDrag = (e) => {
    if (!dragging) return;
    dragging = false;
    ball.classList.remove("l2d-dragging");
    try { ball.releasePointerCapture(e.pointerId); } catch (_) {}
    clamp(); place();
    localStorage.setItem(STORE, JSON.stringify({ x, y }));
    if (!moved) openPanel();
  };
  ball.addEventListener("pointerup", endDrag);
  ball.addEventListener("pointercancel", (e) => {
    dragging = false; ball.classList.remove("l2d-dragging");
    try { ball.releasePointerCapture(e.pointerId); } catch (_) {}
  });

  let panel = null, open = false;

  function panelRect() {
    const vw = window.innerWidth, vh = window.innerHeight;
    if (vw < 600) return { left: 8, top: 8, width: vw - 16, height: vh - 16 };
    const pw = Math.min(panelW, vw - 16);
    const ph = Math.min(panelH, vh - 16);
    let left = x + 64 - pw;
    if (left < 8) left = x;
    if (left + pw > vw - 8) left = vw - pw - 8;
    let top = y + 64 - ph;
    if (top < 8) top = y;
    if (top + ph > vh - 8) top = vh - ph - 8;
    return { left, top, width: pw, height: ph };
  }

  function placePanel() {
    if (!panel) return;
    const r = panelRect();
    panel.style.left = r.left + "px";
    panel.style.top = r.top + "px";
    panel.style.width = r.width + "px";
    panel.style.height = r.height + "px";
  }

  function openPanel() {
    if (open) return;
    open = true;
    ball.style.display = "none";
    panel = document.createElement("iframe");
    panel.className = "l2d-frame";
    panel.title = "小零 Live2D 助手";
    panel.allow = "microphone; autoplay; clipboard-write";
    panel.src = frameUrl + (api ? "?api=" + encodeURIComponent(api) : "");
    document.body.appendChild(panel);
    placePanel();
    requestAnimationFrame(() => panel.classList.add("l2d-show"));
    panel.addEventListener("load", () => { try { panel.focus(); } catch (_) {} });
  }

  function closePanel() {
    if (!open) return;
    open = false;
    if (panel) {
      panel.classList.remove("l2d-show");
      const p = panel;
      panel = null;
      setTimeout(() => p.remove(), 180);
    }
    ball.style.display = "block";
    place();
  }

  window.addEventListener("message", (e) => {
    const d = e.data;
    if (!d || d.source !== "live2d-assistant") return;
    if (d.type === "collapse") closePanel();
  });
  window.addEventListener("keydown", (e) => { if (e.key === "Escape") closePanel(); });
  window.addEventListener("resize", () => { place(); placePanel(); });

  // 暴露一个最小 API，宿主可主动开/关（可选）
  window.Live2DAssistant = {
    open: openPanel,
    close: closePanel,
    isOpen: () => open,
  };
})();

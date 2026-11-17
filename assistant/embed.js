/**
 * 小零「单独的人」— Live2D 角色悬浮组件（宿主页面用）
 *
 * 用法：
 *   <script src="/assistant/embed.js" data-api=""></script>
 *
 * 行为：
 *   - 页面右下角出现可拖动的 Live2D 角色，聊天由宿主页面自己实现；
 *   - 右键角色 / Esc → 收起为悬浮球；点击小球 → 重新展开角色；
 *   - 位置记忆在 localStorage。
 *
 * 宿主可用 API：
 *   Live2DAssistant.open() / close() / toggle()
 *   Live2DAssistant.express({ sentiment, action, audio_url })
 *   Live2DAssistant.emotion("开心") / action("smile") / speak("/audio/x.wav")
 *
 * data-* 可选：data-frame / data-icon / data-w(300) / data-h(400) / data-z
 */
(function () {
  const script = document.currentScript;
  if (!script || window.__L2D_CHAR__) return;
  window.__L2D_CHAR__ = true;

  const base = new URL(".", script.src);
  const api = script.dataset.api || "";
  const frameUrl = script.dataset.frame
    ? new URL(script.dataset.frame, base).href
    : new URL("frame.html", base).href;
  const iconUrl = script.dataset.icon
    ? new URL(script.dataset.icon, base).href
    : new URL("assets/avatar.png", base).href;
  const CW = Math.max(200, parseInt(script.dataset.w || "300", 10));
  const CH = Math.max(260, parseInt(script.dataset.h || "400", 10));
  const Z = parseInt(script.dataset.z || "2147482000", 10);
  const STORE = "l2d_char_pos";

  const style = document.createElement("style");
  style.textContent = `
    .l2d-char{position:fixed;z-index:${Z};opacity:0;transition:opacity .16s;touch-action:none;
      filter:drop-shadow(0 18px 38px rgba(0,0,0,.42));}
    .l2d-char.l2d-show{opacity:1}
    .l2d-char iframe{width:100%;height:100%;border:0;background:transparent;display:block;pointer-events:none}
    .l2d-hit{position:absolute;inset:0;cursor:grab;border-radius:18px}
    .l2d-hit:active{cursor:grabbing}
    .l2d-ball{position:fixed;width:64px;height:64px;border-radius:50%;z-index:${Z};
      background-image:url("${iconUrl}");background-size:cover;background-position:center;
      border:2px solid rgba(255,255,255,.85);box-shadow:0 8px 28px rgba(0,0,0,.45),0 0 0 6px rgba(91,140,255,.12);
      cursor:grab;touch-action:none;user-select:none;transition:transform .15s,box-shadow .15s;
      will-change:left,top;display:none}
    .l2d-ball:hover{transform:scale(1.06)}
    .l2d-ball::after{content:"";position:absolute;right:2px;bottom:2px;width:12px;height:12px;
      border-radius:50%;background:#38d996;border:2px solid #0b0d12}
    .l2d-ball.l2d-show{display:block}
    @media (max-width:640px){ .l2d-ball{width:56px;height:56px} }
  `;
  document.head.appendChild(style);

  const saved = (() => {
    try { return JSON.parse(localStorage.getItem(STORE) || "null"); } catch (_) { return null; }
  })();

  let W = CW, H = CH;
  const shrink = () => {
    const small = window.innerWidth < 700;
    W = Math.min(CW, Math.max(180, window.innerWidth - 24));
    H = small ? Math.min(CH, Math.round(window.innerHeight * 0.55)) : CH;
  };
  shrink();

  const hasSaved = !!(saved && Number.isFinite(saved.x));
  const wide = window.innerWidth >= 1080;
  let x = hasSaved ? saved.x : (wide ? window.innerWidth - W - 24 : window.innerWidth - 88);
  let y = hasSaved ? saved.y : (wide ? window.innerHeight - H - 24 : window.innerHeight - 88);
  let opened = wide;
  let ready = false;
  let queue = [];

  const clamp = () => {
    x = Math.max(6, Math.min(window.innerWidth - W - 6, x));
    y = Math.max(6, Math.min(window.innerHeight - H - 6, y));
  };
  const place = () => {
    clamp();
    char.style.left = x + "px";
    char.style.top = y + "px";
  };
  const save = () => {
    try { localStorage.setItem(STORE, JSON.stringify({ x, y })); } catch (_) {}
  };

  const char = document.createElement("div");
  char.className = "l2d-char";
  char.style.width = W + "px";
  char.style.height = H + "px";
  char.title = "拖动移动 · 右键收起";

  const frame = document.createElement("iframe");
  frame.title = "小零 Live2D";
  frame.allow = "autoplay; microphone";
  const qs = [];
  if (api) qs.push("api=" + encodeURIComponent(api));
  qs.push("mode=char");
  frame.src = frameUrl + (qs.length ? "?" + qs.join("&") : "");

  const hit = document.createElement("div");
  hit.className = "l2d-hit";
  char.appendChild(frame);
  char.appendChild(hit);
  document.body.appendChild(char);

  const ball = document.createElement("div");
  ball.className = "l2d-ball";
  ball.title = "打开小零（可拖动）";
  ball.setAttribute("role", "button");
  ball.setAttribute("aria-label", "打开小零");
  document.body.appendChild(ball);

  function post(payload) {
    const msg = Object.assign({ source: "l2d-host" }, payload);
    if (ready && frame.contentWindow) {
      frame.contentWindow.postMessage(msg, "*");
    } else {
      queue.push(msg);
    }
  }

  function flush() {
    if (!ready) return;
    queue.forEach((m) => frame.contentWindow && frame.contentWindow.postMessage(m, "*"));
    queue = [];
  }

  function openChar() {
    if (opened) return;
    opened = true;
    ball.classList.remove("l2d-show");
    char.style.display = "block";
    requestAnimationFrame(() => char.classList.add("l2d-show"));
    place();
  }

  function placeBall(bx, by) {
    bx = Math.max(6, Math.min(window.innerWidth - 70, bx));
    by = Math.max(6, Math.min(window.innerHeight - 70, by));
    ball.style.left = bx + "px";
    ball.style.top = by + "px";
    return { bx, by };
  }

  function closeChar() {
    if (!opened) return;
    opened = false;
    char.classList.remove("l2d-show");
    setTimeout(() => { if (!opened) char.style.display = "none"; }, 160);
    placeBall(x, y);
    ball.classList.add("l2d-show");
  }

  /* ---- 拖动：角色 / 小球 ---- */
  function bindDrag(el, onTap, isBall) {
    let dragging = false, moved = false, sx = 0, sy = 0, ox = 0, oy = 0;
    el.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      dragging = true; moved = false;
      sx = e.clientX; sy = e.clientY;
      ox = isBall ? parseFloat(ball.style.left || "0") : x;
      oy = isBall ? parseFloat(ball.style.top || "0") : y;
      try { el.setPointerCapture(e.pointerId); } catch (_) {}
    });
    el.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - sx, dy = e.clientY - sy;
      if (Math.abs(dx) + Math.abs(dy) > 4) moved = true;
      if (isBall) {
        placeBall(ox + dx, oy + dy);
      } else {
        x = ox + dx; y = oy + dy;
        place();
      }
    });
    const end = (e) => {
      if (!dragging) return;
      dragging = false;
      try { el.releasePointerCapture(e.pointerId); } catch (_) {}
      if (isBall) {
        const p = placeBall(parseFloat(ball.style.left || "0"), parseFloat(ball.style.top || "0"));
        x = p.bx; y = p.by;
      } else {
        clamp(); place();
      }
      save();
      if (!moved && onTap) onTap();
    };
    el.addEventListener("pointerup", end);
    el.addEventListener("pointercancel", () => { dragging = false; });
  }

  bindDrag(hit, null, false);
  bindDrag(ball, () => { openChar(); }, true);

  hit.addEventListener("contextmenu", (e) => { e.preventDefault(); closeChar(); });

  window.addEventListener("message", (e) => {
    const d = e.data;
    if (!d || d.source !== "live2d-assistant") return;
    if (d.type === "ready") { ready = true; flush(); }
    if (d.type === "collapse") closeChar();
  });
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !e.defaultPrevented) closeChar();
  });
  window.addEventListener("resize", () => {
    shrink();
    char.style.width = W + "px";
    char.style.height = H + "px";
    place();
    if (!opened) {
      ball.style.left = Math.max(6, Math.min(window.innerWidth - 70, x)) + "px";
      ball.style.top = Math.max(6, Math.min(window.innerHeight - 70, y)) + "px";
    }
  });

  if (opened) {
    place();
    char.classList.add("l2d-show");
  } else {
    char.style.display = "none";
    const bx = hasSaved ? saved.x : window.innerWidth - 88;
    const by = hasSaved ? saved.y : window.innerHeight - 88;
    const p = placeBall(bx, by);
    x = p.bx; y = p.by;
    ball.classList.add("l2d-show");
  }

  window.Live2DAssistant = {
    open: openChar,
    close: closeChar,
    toggle: () => (opened ? closeChar() : openChar()),
    isOpen: () => opened,
    express: (d) => post({ type: "express", sentiment: d.sentiment, action: d.action, audio_url: d.audio_url }),
    emotion: (s) => post({ type: "emotion", sentiment: s }),
    action: (a) => post({ type: "action", action: a }),
    speak: (u) => post({ type: "speak", audio_url: u }),
  };
})();

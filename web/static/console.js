(() => {
  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => [...document.querySelectorAll(sel)];
  const state = { me: null, status: null, coach: null, sources: [], conversations: [], pet: null, assistant: null, ledger: [], ledgerKey: "" };
  const launch = "D:\\AI_Pri_Ass\\启动窗口助手.bat";

  const csrf = () => {
    const row = document.cookie.split("; ").find((x) => x.startsWith("zlr_csrf="));
    return row ? decodeURIComponent(row.split("=")[1] || "") : "";
  };

  const api = async (url, opts = {}) => {
    const r = await fetch(url, { cache: "no-store", ...opts });
    if (r.status === 401) { location.replace("/login"); throw new Error("unauthorized"); }
    if (!r.ok) throw new Error(`${r.status}`);
    return r.json();
  };

  const toast = (message) => {
    const el = $("#toast");
    el.textContent = message;
    el.classList.add("is-visible");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.remove("is-visible"), 2200);
  };

  const fmt = (iso) => {
    if (!iso) return "—";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "—";
    return new Intl.DateTimeFormat("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(d);
  };
  const voiceName = (id) => ({
    "zh-CN-YunxiNeural": "云希",
    "zh-CN-YunyangNeural": "云扬",
    "zh-CN-YunjianNeural": "云健",
    "zh-CN-XiaoxiaoNeural": "晓晓",
    "zh-CN-XiaoyiNeural": "晓伊",
  }[id] || (id || "云希").replace("Neural", ""));

  const health = (key) => {
    const s = state.status || {};
    const v = s[key] || {};
    return v.status === "ok";
  };

  const setLive = () => {
    const webLive = health("web");
    const desktopLive = Boolean(state.assistant && state.assistant.online);
    const pill = $("#livePill");
    pill.classList.toggle("is-live", webLive);
    pill.querySelector("span").textContent = webLive ? "Web 在线" : "Web 离线";
    $("#desktopState").textContent = desktopLive ? "已连接" : "未启动";
    $("#desktopState").classList.toggle("is-live", desktopLive);
    $("#desktopHint").textContent = desktopLive
      ? (state.assistant.info && state.assistant.info.state === "following"
        ? `正在跟随 · ${state.assistant.info.source || "窗口源已连接"}`
        : "桌面端在线，等待选择窗口源")
      : "请先启动窗口助手（登录后保持运行）";
    $("#sourceCount").textContent = state.sources.length ? `${state.sources.length} 个` : "—";
    const info = (state.assistant && state.assistant.info) || {};
    $("#hotkeyState").textContent = info.hotkey || "Ctrl+Alt+Enter";
    $("#hotkeyState").className = "ok";
    $("#voiceState").textContent = voiceName(info.voice);
    $("#desktopName").textContent = "窗口回复助手";
    $("#desktopHint").textContent = state.assistant && state.assistant.online
      ? (state.assistant.info.state === "following" ? "正在跟随窗口" : "桌面端在线，等待选择窗口源")
      : "请先启动窗口助手（登录后保持运行）";
    $("#desktopHint").style.color = "";
  };

  const renderRecent = () => {
    const el = $("#recentList");
    el.replaceChildren();
    const rows = (state.conversations || []).slice(0, 6);
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "empty-row";
      empty.textContent = "还没有对话。桌面端的回复记录会出现在这里。";
      el.append(empty);
      return;
    }
    rows.forEach((c) => {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "recent-row";
      const title = document.createElement("div");
      title.className = "recent-title";
      title.textContent = c.title || "未命名对话";
      const meta = document.createElement("div");
      meta.className = "recent-meta";
      meta.textContent = fmt(c.updated_at);
      const count = document.createElement("div");
      count.className = "recent-count";
      count.textContent = `${c.message_count || 0} 条`;
      row.append(title, meta, count);
      row.addEventListener("click", () => { location.href = "/chat"; });
      el.append(row);
    });
  };

  const renderHistory = () => {
    const el = $("#historyList");
    el.replaceChildren();
    if (state.ledger.length) {
      state.ledger.forEach((item) => {
        const row = document.createElement("article");
        row.className = "ledger-item";
        const quote = document.createElement("blockquote");
        quote.textContent = item.incoming || "（未记录对方原话）";
        const reply = document.createElement("p");
        reply.textContent = item.reply;
        const meta = document.createElement("div");
        meta.className = "ledger-meta";
        meta.textContent = `${fmt(item.time)} · ${item.title || "对话"} · 已生成`;
        row.append(quote, reply, meta);
        el.append(row);
      });
      return;
    }
    (state.conversations || []).forEach((c) => {
      const row = document.createElement("div");
      row.className = "history-item";
      const title = document.createElement("b");
      title.textContent = c.title || "未命名对话";
      const time = document.createElement("span");
      time.textContent = fmt(c.updated_at);
      const link = document.createElement("a");
      link.href = "/chat";
      link.textContent = "打开 ↗";
      row.append(title, time, link);
      el.append(row);
    });
    if (!el.children.length) {
      const empty = document.createElement("div");
      empty.className = "empty-row";
      empty.textContent = "暂无回复记录。";
      el.append(empty);
    }
  };

  const loadLedger = async () => {
    const rows = (state.conversations || []).slice(0, 12);
    const items = [];
    for (const c of rows) {
      try {
        const d = await api(`/api/conversations/${c.id}/messages`);
        const messages = d.messages || [];
        const lastAssistant = [...messages].reverse().find((m) => m.role === "assistant");
        if (!lastAssistant) continue;
        const idx = messages.indexOf(lastAssistant);
        let incoming = "";
        for (let i = idx - 1; i >= 0; i -= 1) {
          if (messages[i].role === "user") { incoming = messages[i].text || ""; break; }
        }
        items.push({ incoming, reply: lastAssistant.text || "", time: lastAssistant.created_at || c.updated_at, title: c.title });
      } catch (_) { /* one broken row should not hide the rest */ }
    }
    state.ledger = items;
    renderHistory();
  };

  const renderPersona = () => {
    const p = state.pet || {};
    $("#personaName").textContent = p.persona_name || "默认人格";
    $("#personaPrompt").textContent = p.persona_prompt || "温柔、直接、不说教。先回应对方这句话，不急着给建议。";
  };

  const renderHealth = () => {
    const s = state.status || {};
    const labels = { asr: "ASR", tts: "TTS", emotion: "情绪", web: "Web", cache: "缓存" };
    const row = $("#healthRow");
    row.replaceChildren();
    Object.entries(labels).forEach(([key, label]) => {
      const item = document.createElement("span");
      const ok = key === "cache" ? true : health(key);
      item.className = ok ? "ok" : "bad";
      item.textContent = `${label} ${ok ? "正常" : "离线"}`;
      row.append(item);
    });
  };

  const renderCurrent = () => {
    const a = state.assistant || {};
    const info = a.info || {};
    const online = Boolean(a.online);
    const incoming = (info.incoming || "").trim();
    const reply = (info.reply || "").trim();
    const action = (info.action || "").trim();
    const pill = $("#currentPill");
    if (!online) {
      pill.textContent = "桌面端未启动";
      pill.classList.remove("is-live");
      $("#currentSource").textContent = "启动桌面助手后，这里会显示捕获窗口";
    } else if (reply) {
      pill.textContent = action === "已发送" ? "已发送" : action === "已复制" ? "已复制 · 待确认" : "已生成 · 待确认";
      pill.classList.add("is-live");
      $("#currentSource").textContent = info.source ? `来源 · ${info.source}` : "来源 · 当前窗口";
    } else {
      pill.textContent = info.state === "following" ? "正在跟随" : "在线 · 待捕获";
      pill.classList.add("is-live");
      $("#currentSource").textContent = info.source ? `来源 · ${info.source}` : "已连接桌面助手";
    }
    $("#currentIncoming").textContent = incoming || "还没有新的对方消息。";
    $("#currentReply").textContent = reply || "启动桌面助手后，这里会出现一条可以直接发送的回复。";
    $("#currentAction").textContent = reply
      ? (action ? `${action} · 按 ${info.hotkey || "Ctrl+Alt+Enter"} 发送` : `建议已就绪 · 按 ${info.hotkey || "Ctrl+Alt+Enter"} 发送`)
      : "等待捕获";
  };

  const render = () => {
    if (state.me) {
      $("#who").textContent = state.me.display_name || state.me.username;
      $("#role").textContent = state.me.role === "admin" ? "ADMIN" : "PRIVATE BETA";
      $("#avatar").textContent = (state.me.display_name || state.me.username || "零").slice(0, 1);
      if (state.me.role !== "admin") $("#adminCard").hidden = true;
    }
    renderCurrent();
    setLive();
    renderRecent();
    renderHistory();
    renderPersona();
    renderHealth();
  };

  let loading = false;
  const load = async () => {
    if (loading) return;
    loading = true;
    const results = await Promise.allSettled([
      api("/api/auth/me"),
      api("/api/status"),
      api("/api/coach/status"),
      api("/api/coach/sources"),
      api("/api/conversations"),
      api("/api/pet/config"),
      api("/api/assistant/status"),
    ]);
    const [me, status, coach, sources, conversations, pet, assistant] = results;
    if (me.status === "fulfilled") state.me = me.value.user;
    if (status.status === "fulfilled") state.status = status.value;
    if (coach.status === "fulfilled") state.coach = coach.value;
    if (sources.status === "fulfilled") state.sources = sources.value.windows || [];
    if (conversations.status === "fulfilled") state.conversations = conversations.value.conversations || [];
    if (pet.status === "fulfilled") state.pet = pet.value;
    if (assistant.status === "fulfilled") state.assistant = assistant.value;
    render();
    const key = (state.conversations || []).map((c) => `${c.id}:${c.updated_at}`).join("|");
    if (key !== state.ledgerKey) {
      state.ledgerKey = key;
      loadLedger();
    }
    loading = false;
  };

  const switchView = (name) => {
    $$(".nav-item").forEach((b) => {
      const active = b.dataset.view === name;
      b.classList.toggle("is-active", active);
      if (active) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    $$(".view").forEach((p) => p.classList.toggle("is-visible", p.dataset.panel === name));
    const meta = {
      overview: ["OVERVIEW", "把下一句话，先准备好"],
      history: ["HISTORY", "回复记录"],
      persona: ["VOICE & PERSONA", "语气与人设"],
      settings: ["CONNECTION", "连接与声音"],
    }[name] || ["OVERVIEW", "回复台"];
    $("#kicker").textContent = meta[0];
    $("#pageTitle").textContent = meta[1];
    history.replaceState(null, "", name === "overview" ? "/console" : `/console#${name}`);
  };

  const copyLaunch = async () => {
    try {
      await navigator.clipboard.writeText(launch);
      toast("启动命令已复制");
    } catch (_) {
      toast("浏览器拒绝剪贴板，请手动复制底部命令");
    }
  };

  $$(".nav-item").forEach((b) => b.addEventListener("click", () => switchView(b.dataset.view)));
  $("#refresh").addEventListener("click", () => { load().then(() => toast("已刷新")); });
  $("#copyInline").addEventListener("click", copyLaunch);
  $("#copyReply").addEventListener("click", async () => {
    const text = ((state.assistant && state.assistant.info && state.assistant.info.reply) || "").trim();
    if (!text) { toast("还没有可复制的建议"); return; }
    try {
      await navigator.clipboard.writeText(text);
      toast("建议已复制");
    } catch (_) {
      toast("浏览器拒绝剪贴板，请直接选中文字复制");
    }
  });
  $("#logout").addEventListener("click", async () => {
    try {
      await fetch("/api/auth/logout", { method: "POST", headers: { "X-CSRF-Token": csrf() } });
    } finally {
      location.replace("/login");
    }
  });

  const hash = location.hash.replace("#", "");
  if (["history", "persona", "settings"].includes(hash)) switchView(hash);
  load();
  setInterval(() => load(), 8000);
})();

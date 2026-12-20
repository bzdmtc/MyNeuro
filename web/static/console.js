(() => {
  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => [...document.querySelectorAll(sel)];
  const applyTheme = (theme) => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("zlr-theme", theme);
    const button = $("#themeToggle");
    if (button) button.setAttribute("aria-label", theme === "dark" ? "切换日间模式" : "切换夜间模式");
  };
  applyTheme(document.documentElement.dataset.theme || "light");
  const state = { me: null, status: null, coach: null, sources: [], conversations: [], pet: null, assistant: null, healthServices: [], replyEvents: [], ledger: [], ledgerKey: "", feedback: [], importantEvents: [], importantFilter: "all", isAdmin: false, correctionTarget: null, hotkey: "Ctrl+Alt+Enter" };
  // 项目根目录下的启动脚本；不写死盘符，台式机/笔记本通用。
  const launch = "启动窗口助手.bat";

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
    const stackBtn = $("#startStackUser");
    if (stackBtn) {
      stackBtn.textContent = "启动小零";
      stackBtn.disabled = false;
    }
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
        reply.textContent = item.correction ? item.correction.corrected_reply : item.reply;
        const meta = document.createElement("div");
        meta.className = "ledger-meta";
        meta.textContent = `${fmt(item.time)} · ${item.title || "桌面窗口"} · ${item.actionLabel || "已生成"}`;
        row.append(quote, reply, meta);
        if (item.correction) {
          const corrected = document.createElement("div");
          corrected.className = "ledger-corrected";
          corrected.textContent = "已按你的修正进入记忆，后续建议会优先参考这段回复。";
          row.append(corrected);
        }
        const actions = document.createElement("div");
        actions.className = "ledger-actions";
        if (item.id) {
          const edit = document.createElement("button");
          edit.type = "button";
          edit.className = "small-action";
          edit.textContent = item.correction ? "再次修正" : "修正回复";
          edit.addEventListener("click", () => openCorrection(item));
          actions.append(edit);
        }
        if (actions.children.length) row.append(actions);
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

  const modeText = (mode) => ({ chat: "chat", decision: "decision", special: "special" }[mode] || "未分类");
  const renderImportant = () => {
    const rows = state.importantEvents || [];
    const active = state.importantFilter || "all";
    const counts = { all: rows.length, chat: 0, decision: 0, special: 0 };
    rows.forEach((e) => { if (counts[e.mode] !== undefined) counts[e.mode] += 1; });
    $$("#importantFilters .filter-chip").forEach((btn) => {
      const key = btn.dataset.importantFilter;
      btn.classList.toggle("is-active", key === active);
      const count = btn.querySelector("b");
      if (count) count.textContent = counts[key] ?? 0;
    });
    const filtered = active === "all" ? rows : rows.filter((e) => e.mode === active);
    const list = $("#importantList");
    list.replaceChildren();
    if (!filtered.length) {
      const empty = document.createElement("div");
      empty.className = "empty-row";
      empty.textContent = rows.length ? "这个类型下还没有重要消息。" : "还没有高重要度记录。高重要度不等于 special，chat 也可能被标为 high。";
      list.append(empty);
      return;
    }
    filtered.forEach((e) => {
      const mode = e.mode || "";
      const card = document.createElement("article");
      card.className = "important-card" + (e.favorite ? " is-favorite" : "");
      const head = document.createElement("div");
      head.className = "important-card-head";
      const badge = document.createElement("span");
      badge.className = "mode-badge " + (mode || "unknown");
      badge.textContent = modeText(mode);
      const meta = document.createElement("span");
      meta.className = "important-card-meta";
      meta.textContent = `${fmt(e.created_at)} · ${e.source || "桌面窗口"}`;
      head.append(badge, meta);

      const quote = document.createElement("blockquote");
      quote.textContent = e.incoming || "（没有记录原话）";
      const reply = document.createElement("p");
      reply.className = "important-reply";
      reply.textContent = e.reply ? `当时的建议：${e.reply}` : "这条需要你自己处理，系统没有自动回复。";
      card.append(head, quote, reply);

      if (e.note) {
        const note = document.createElement("p");
        note.className = "important-note";
        note.textContent = `备注：${e.note}`;
        card.append(note);
      }

      const actions = document.createElement("div");
      actions.className = "important-card-actions";
      const fav = document.createElement("button");
      fav.type = "button";
      fav.textContent = e.favorite ? "取消收藏" : "收藏";
      fav.addEventListener("click", async () => {
        try {
          await api(`/api/important-events/${e.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
            body: JSON.stringify({ favorite: !e.favorite }),
          });
          toast(e.favorite ? "已取消收藏" : "已收藏");
          await loadImportant();
        } catch (_) { toast("操作失败"); }
      });
      const noteBtn = document.createElement("button");
      noteBtn.type = "button";
      noteBtn.textContent = e.note ? "改备注" : "写备注";
      noteBtn.addEventListener("click", async () => {
        const value = prompt("给这条消息写一句备注：", e.note || "");
        if (value === null) return;
        try {
          await api(`/api/important-events/${e.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
            body: JSON.stringify({ note: value }),
          });
          toast("备注已保存");
          await loadImportant();
        } catch (_) { toast("备注保存失败"); }
      });
      const del = document.createElement("button");
      del.type = "button";
      del.className = "danger";
      del.textContent = "删除";
      del.addEventListener("click", async () => {
        if (!confirm("删除后不可恢复，确定删除这条记录？")) return;
        try {
          await api(`/api/important-events/${e.id}`, { method: "DELETE", headers: { "X-CSRF-Token": csrf() } });
          toast("已删除");
          await loadImportant();
        } catch (_) { toast("删除失败"); }
      });
      actions.append(fav, noteBtn, del);
      card.append(actions);
      list.append(card);
    });
  };

  const loadImportant = async () => {
    try {
      const d = await api("/api/important-events");
      state.importantEvents = d.events || [];
      renderImportant();
    } catch (_) {
      const list = $("#importantList");
      if (list) list.innerHTML = '<div class="empty-row">读取失败，请刷新或重新登录。</div>';
    }
  };

  const loadLedger = async () => {
    if ((state.replyEvents || []).length) {
      state.ledger = state.replyEvents.map((e) => ({
        id: e.id,
        incoming: e.incoming,
        reply: e.reply,
        correction: e.correction || null,
        time: e.created_at,
        title: e.source || "桌面窗口",
        actionLabel: ({ generated: "已生成", copied: "已复制", confirmed: "已确认", sent: "已发送", ignored: "已忽略" })[e.action] || "已生成",
      }));
      renderHistory();
      return;
    }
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
    const name = $("#personaNameInput");
    const prompt = $("#personaPromptInput");
    if (document.activeElement !== name) name.value = p.persona_name || "小零";
    if (document.activeElement !== prompt) prompt.value = p.persona_prompt || "";
  };

  const renderHealth = () => {
    const s = state.status || {};
    const row = $("#healthRow");
    row.replaceChildren();
    if ((state.healthServices || []).length) {
      state.healthServices.forEach((svc) => {
        const item = document.createElement("span");
        item.className = svc.ok ? "ok" : "bad";
        item.textContent = `${svc.label} ${svc.ok ? `${svc.latency_ms} ms` : (svc.optional ? "未启用" : "离线")}`;
        item.title = svc.hint || "";
        row.append(item);
      });
      return;
    }
    const labels = { asr: "ASR", tts: "TTS", emotion: "情绪", web: "Web", cache: "缓存" };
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
    const mode = (info.mode || "chat").trim();
    const pill = $("#currentPill");
    if (!online) {
      pill.textContent = "桌面端未启动";
      pill.classList.remove("is-live");
      $("#currentSource").textContent = "启动桌面助手后，这里会显示捕获窗口";
    } else if (mode === "decision" || mode === "special") {
      pill.textContent = mode === "decision" ? "需要你决定" : "特殊消息";
      pill.classList.add("is-live");
      $("#currentSource").textContent = info.source ? `来源 · ${info.source}` : "来源 · 当前窗口";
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
    if (mode === "decision" || mode === "special") {
      $("#currentReply").textContent = info.prompt || "这条消息需要你自己处理。";
      $("#currentAction").textContent = "未生成自动回复 · 去桌面窗口自己处理";
    } else {
      $("#currentReply").textContent = reply || "启动桌面助手后，这里会出现一条可以直接发送的回复。";
      $("#currentAction").textContent = reply
        ? (action ? `${action} · 按 ${info.hotkey || "Ctrl+Alt+Enter"} 发送` : `建议已就绪 · 按 ${info.hotkey || "Ctrl+Alt+Enter"} 发送`)
        : "等待捕获";
    }
  };

  const renderFeedback = () => {
    const list = $("#feedbackList");
    list.replaceChildren();
    const rows = state.feedback || [];
    $("#feedbackBadge").textContent = `${rows.filter((f) => f.status === "open").length} 条待处理`;
    $("#feedbackTitle").textContent = state.isAdmin ? "全部反馈" : "我的反馈";
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "empty-row";
      empty.textContent = state.isAdmin ? "暂无用户反馈。" : "还没有反馈，遇到问题可以直接写。";
      list.append(empty);
      return;
    }
    rows.forEach((f) => {
      const item = document.createElement("article");
      item.className = "feedback-item";
      const head = document.createElement("div");
      head.className = "feedback-item-head";
      const meta = document.createElement("span");
      meta.textContent = `${f.category} · ${f.username || ""} · ${fmt(f.created_at)}`;
      const badge = document.createElement("b");
      badge.textContent = f.status === "resolved" ? "已处理" : "待处理";
      badge.className = f.status === "resolved" ? "is-resolved" : "";
      head.append(meta, badge);
      const body = document.createElement("p");
      body.textContent = f.content;
      item.append(head, body);
      if (f.admin_reply) {
        const answer = document.createElement("small");
        answer.textContent = `管理员：${f.admin_reply}`;
        item.append(answer);
      }
      if (state.isAdmin && f.status !== "resolved") {
        const action = document.createElement("button");
        action.type = "button";
        action.className = "small-action";
        action.textContent = "标记已处理";
        action.addEventListener("click", async () => {
          try {
            await api(`/api/feedback/${f.id}`, {
              method: "PATCH",
              headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
              body: JSON.stringify({ status: "resolved" }),
            });
            toast("已标记为已处理");
            load();
          } catch (_) { toast("操作失败"); }
        });
        item.append(action);
      }
      list.append(item);
    });
  };

  const renderSettings = () => {
    const a = state.assistant || {};
    const info = a.info || {};
    $("#settingDesktop").textContent = a.online ? "已连接" : "未启动";
    $("#settingSource").textContent = info.source || "未选择";
    const preferred = readHotkey();
    $("#settingHotkey").textContent = preferred;
    const box = $("#hotkeyInput");
    if (box && document.activeElement !== box) box.value = preferred;
    $("#settingVoice").textContent = voiceName(info.voice);
  };

  /* Shortcut binding is stored on the Web backend; HUD polls it every 5s. */
  const DEFAULT_HOTKEY = "Alt+Ctrl+Enter";
  const readHotkey = () => {
    return state.hotkey || DEFAULT_HOTKEY;
  };
  const keyLabel = (e) => {
    const mods = [];
    if (e.altKey) mods.push("Alt");
    if (e.ctrlKey) mods.push("Ctrl");
    if (e.shiftKey) mods.push("Shift");
    if (e.metaKey) mods.push("Win");
    let key = e.key;
    if (["Control", "Alt", "Shift", "Meta"].includes(key)) return "";
    if (key === " ") key = "Space";
    if (key.length === 1) key = key.toUpperCase();
    return mods.concat([key]).join("+");
  };
  const setHotkeyMessage = (text) => {
    const el = $("#hotkeyMessage");
    if (el) el.textContent = text;
  };

  const render = () => {
    if (state.me) {
      $("#who").textContent = state.me.display_name || state.me.username;
      $("#role").textContent = state.me.role === "admin" ? "ADMIN" : "USER";
      $("#avatar").textContent = (state.me.display_name || state.me.username || "零").slice(0, 1);
    }
    renderCurrent();
    setLive();
    renderRecent();
    renderHistory();
    renderImportant();
    renderPersona();
    renderHealth();
    renderFeedback();
    renderSettings();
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
      api("/api/persona"),
      api("/api/assistant/status"),
      api("/api/feedback"),
      api("/api/health/services"),
      api("/api/reply-events"),
      api("/api/important-events"),
      api("/api/hotkey"),
    ]);
    const [me, status, coach, sources, conversations, pet, assistant, feedback, healthServices, replyEvents, importantEvents, hotkey] = results;
    if (me.status === "fulfilled") state.me = me.value.user;
    if (status.status === "fulfilled") state.status = status.value;
    if (coach.status === "fulfilled") state.coach = coach.value;
    if (sources.status === "fulfilled") state.sources = sources.value.windows || [];
    if (conversations.status === "fulfilled") state.conversations = conversations.value.conversations || [];
    if (pet.status === "fulfilled") state.pet = pet.value;
    if (assistant.status === "fulfilled") state.assistant = assistant.value;
    if (feedback.status === "fulfilled") {
      state.feedback = feedback.value.feedback || [];
      state.isAdmin = Boolean(feedback.value.is_admin);
    }
    if (healthServices.status === "fulfilled") state.healthServices = healthServices.value.services || [];
    if (replyEvents.status === "fulfilled") state.replyEvents = replyEvents.value.events || [];
    if (importantEvents.status === "fulfilled") state.importantEvents = importantEvents.value.events || [];
    if (hotkey.status === "fulfilled") state.hotkey = hotkey.value.confirm_hotkey || "Ctrl+Alt+Enter";
    render();
    const key = (state.conversations || []).map((c) => `${c.id}:${c.updated_at}`).join("|")
      + "|" + (state.replyEvents || []).map((e) => `${e.id}:${e.action}:${e.correction ? e.correction.id : 0}`).join("|");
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
      overview: ["OVERVIEW", "回复台"],
      history: ["HISTORY", "回复记录"],
      important: ["IMPORTANT", "重要消息"],
      persona: ["VOICE & PERSONA", "语气与人设"],
      feedback: ["FEEDBACK", "反馈"],
      settings: ["DESKTOP", "桌面连接"],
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
  $$("[data-view]:not(.nav-item)").forEach((b) => b.addEventListener("click", () => switchView(b.dataset.view)));
  $$("#importantFilters .filter-chip").forEach((b) => b.addEventListener("click", () => {
    state.importantFilter = b.dataset.importantFilter || "all";
    renderImportant();
  }));
  $("#themeToggle").addEventListener("click", () => {
    applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });
  $("#refresh").addEventListener("click", () => { load().then(() => toast("已刷新")); });
  $("#settingsRefresh").addEventListener("click", () => { load().then(() => toast("状态已刷新")); });
  $("#settingsCopyLaunch").addEventListener("click", copyLaunch);
  $("#openDesktop").addEventListener("click", async () => {
    const button = $("#openDesktop");
    button.disabled = true;
    button.textContent = "打开中…";
    try {
      const d = await api("/api/desktop/start", { method: "POST", headers: { "X-CSRF-Token": csrf() } });
      toast(d.message || "桌面窗口已启动");
    } catch (_) {
      toast("桌面窗口启动失败，请查看 course/logs/desktop-hud.log");
    } finally {
      button.disabled = false;
      button.textContent = "打开窗口";
    }
  });
  $("#startStackUser").addEventListener("click", async () => {
    const button = $("#startStackUser");
    button.disabled = true;
    button.textContent = "启动中…";
    try {
      const job = await api("/api/stack/start", { method: "POST", headers: { "X-CSRF-Token": csrf() } });
      toast(job.message || "启动任务已提交");
      const poll = async (attempt = 0) => {
        if (attempt > 60) {
          button.textContent = "启动小零";
          button.disabled = false;
          toast("启动超时，请查看本机日志");
          return;
        }
        const d = await api(`/api/stack/jobs/${job.id}`).catch(() => null);
        if (!d) {
          setTimeout(() => poll(attempt + 1), 2000);
          return;
        }
        button.textContent = d.status === "starting" ? "启动中…" : d.status === "ready" ? "服务已运行" : "启动失败";
        if (d.status === "ready") {
          toast("全部服务已就绪");
          await load();
          button.disabled = true;
          return;
        }
        if (d.status === "failed") {
          toast(d.message || "启动失败，请查看日志");
          button.textContent = "启动小零";
          button.disabled = false;
          return;
        }
        setTimeout(() => poll(attempt + 1), 2000);
      };
      poll();
    } catch (_) {
      toast("启动失败，请查看本机日志或使用启动脚本");
      button.textContent = "启动小零";
      button.disabled = false;
    }
  });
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

  $("#personaForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = $("#personaMessage");
    message.textContent = "保存中…";
    try {
      const data = await api("/api/persona", {
        method: "PUT",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({
          persona_name: $("#personaNameInput").value.trim() || "小零",
          persona_prompt: $("#personaPromptInput").value.trim(),
        }),
      });
      state.pet = data.settings || data;
      message.textContent = "已保存，下一条建议会使用新人格。";
      toast("人格已保存");
    } catch (_) {
      message.textContent = "保存失败，请检查权限或稍后重试。";
    }
  });

  $("#personaPreviewBtn").addEventListener("click", async () => {
    const text = $("#personaPreviewInput").value.trim() || "对方：今天好累";
    const out = $("#personaPreview");
    out.textContent = "生成中…";
    try {
      const data = await api("/api/assistant/suggest", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({
          text,
          incoming: text,
          contact: $("#personaNameInput").value.trim() || "对方",
          hotkey: "Ctrl+Alt+Enter",
          persona: $("#personaPromptInput").value.trim(),
        }),
      });
      out.textContent = data.reply || "没有生成结果。";
    } catch (_) {
      out.textContent = "生成失败：检查 API Key 或网络。";
    }
  });

  // Demo-only model routing panel. It deliberately does not store API keys or
  // call an external endpoint; it exists to show how a real deployment would
  // let users switch TTS / LLM providers without touching code.
  const modelDemoKey = "zlr-model-demo-config";
  const modelDemoFields = ["ttsProvider", "ttsEndpoint", "ttsModel",
                           "llmProvider", "llmEndpoint", "llmModel"];
  const modelDemoMessage = (text) => { $("#modelConfigMessage").textContent = text; };
  const loadModelDemo = () => {
    try {
      const saved = JSON.parse(localStorage.getItem(modelDemoKey) || "{}");
      modelDemoFields.forEach((id) => {
        if (saved[id] && $(`#${id}`)) $(`#${id}`).value = saved[id];
      });
    } catch (_) { /* storage disabled */ }
  };
  $("#modelConfigSave").addEventListener("click", () => {
    const saved = {};
    modelDemoFields.forEach((id) => { saved[id] = $(`#${id}`).value.trim(); });
    try { localStorage.setItem(modelDemoKey, JSON.stringify(saved)); } catch (_) {}
    modelDemoMessage("已保存演示配置。API Key 不会写入浏览器存储，也不会发出真实请求。");
    toast("模型配置已保存（演示）");
  });
  $("#modelConfigTest").addEventListener("click", () => {
    const provider = $("#llmProvider").value;
    const endpoint = $("#llmEndpoint").value.trim();
    const model = $("#llmModel").value.trim();
    if (!endpoint || !model) {
      modelDemoMessage("请先填写接口地址和模型名称；当前演示不会发起真实请求。");
      return;
    }
    modelDemoMessage(`演示模式：将使用 ${provider} / ${model}。正式版会调用 ${endpoint} 做连通性检查。`);
    toast("测试连接（演示，不发起请求）");
  });
  document.querySelectorAll(".secret-toggle").forEach((button) => {
    button.addEventListener("click", () => {
      const input = $(`#${button.dataset.secret}`);
      if (!input) return;
      input.type = input.type === "password" ? "text" : "password";
      button.textContent = input.type === "password" ? "显示" : "隐藏";
    });
  });
  loadModelDemo();

  const openCorrection = (item) => {
    if (!item || !item.id) return;
    state.correctionTarget = item;
    $("#correctionIncoming").textContent = item.incoming || "（未记录对方原话）";
    $("#correctionReply").value = item.correction ? item.correction.corrected_reply : (item.reply || "");
    $("#correctionMode").value = item.correction ? (item.correction.corrected_mode || "") : "";
    $("#correctionMessage").textContent = "";
    $("#correctionModal").hidden = false;
    setTimeout(() => $("#correctionReply").focus(), 50);
  };
  const closeCorrection = () => {
    $("#correctionModal").hidden = true;
    state.correctionTarget = null;
  };
  $("#correctionClose").addEventListener("click", closeCorrection);
  $("#correctionModal").addEventListener("click", (event) => {
    if (event.target === $("#correctionModal")) closeCorrection();
  });
  $("#correctionSave").addEventListener("click", async () => {
    const target = state.correctionTarget;
    const corrected = $("#correctionReply").value.trim();
    if (!target || !target.id) return;
    if (!corrected) {
      $("#correctionMessage").textContent = "请先写下你想让系统学会的说法。";
      $("#correctionReply").focus();
      return;
    }
    $("#correctionMessage").textContent = "正在写入记忆…";
    try {
      await api("/api/reply-corrections", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({
          reply_event_id: target.id,
          incoming: target.incoming || "",
          original_reply: target.correction ? target.correction.original_reply : (target.reply || ""),
          corrected_reply: corrected,
          corrected_mode: $("#correctionMode").value,
        }),
      });
      closeCorrection();
      state.ledgerKey = "";
      toast("已保存到回复记忆，下一条建议会优先参考");
      await load();
    } catch (_) {
      $("#correctionMessage").textContent = "保存失败，请检查登录状态或稍后重试。";
    }
  });

  const maybeStartDesktop = async () => {
    const requested = new URLSearchParams(location.search).get("desktop") === "1"
      || sessionStorage.getItem("zlr-start-desktop") === "1";
    if (!requested) return;
    sessionStorage.removeItem("zlr-start-desktop");
    const url = new URL(location.href);
    url.searchParams.delete("desktop");
    history.replaceState(null, "", url.pathname + (url.hash || ""));
    try {
      const d = await api("/api/desktop/start", { method: "POST", headers: { "X-CSRF-Token": csrf() } });
      toast(d.message || "已打开桌面窗口");
    } catch (_) {
      toast("桌面窗口启动失败，请从本机启动脚本重试");
    }
  };

  const feedbackInput = $("#feedbackContent");
  feedbackInput.addEventListener("input", () => {
    $("#feedbackCount").textContent = `${feedbackInput.value.length} / 2000`;
  });
  $("#feedbackForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const content = feedbackInput.value.trim();
    const message = $("#feedbackMessage");
    if (content.length < 4) { message.textContent = "至少写 4 个字，方便我们理解问题。"; return; }
    message.textContent = "提交中…";
    try {
      await api("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({ category: $("#feedbackCategory").value, content, page: "console" }),
      });
      feedbackInput.value = "";
      $("#feedbackCount").textContent = "0 / 2000";
      message.textContent = "已提交，管理员会看到这条反馈。";
      await load();
      toast("反馈已提交");
    } catch (_) {
      message.textContent = "提交失败，请稍后再试。";
    }
  });

  const hotkeyBox = $("#hotkeyInput");
  if (hotkeyBox) {
    hotkeyBox.addEventListener("keydown", (e) => {
      if (e.key === "Tab") return;
      e.preventDefault();
      if (e.key === "Escape") { hotkeyBox.blur(); return; }
      const value = keyLabel(e);
      if (!value) return;
      if (!/Alt|Ctrl|Shift|Win/.test(value)) {
        setHotkeyMessage("全局热键至少需要一个修饰键（Ctrl / Alt / Shift / Win）。");
        return;
      }
      hotkeyBox.value = value;
      setHotkeyMessage("已记录，点“保存偏好”后桌面端会在几秒内生效。");
    });
  }
  $("#hotkeySave")?.addEventListener("click", async () => {
    const value = $("#hotkeyInput").value || DEFAULT_HOTKEY;
    setHotkeyMessage("正在保存…");
    try {
      const d = await api("/api/hotkey", {
        method: "PUT",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({ confirm_hotkey: value }),
      });
      state.hotkey = d.confirm_hotkey || value;
      setHotkeyMessage("已保存到后端；桌面 HUD 会在几秒内切换全局热键。");
      toast("快捷键已保存");
      renderSettings();
    } catch (_) {
      setHotkeyMessage("保存失败：请确认桌面 HUD 在线并稍后重试。");
    }
  });
  $("#hotkeyReset")?.addEventListener("click", async () => {
    setHotkeyMessage("正在恢复默认…");
    try {
      const d = await api("/api/hotkey", {
        method: "PUT",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({ confirm_hotkey: DEFAULT_HOTKEY }),
      });
      state.hotkey = d.confirm_hotkey || DEFAULT_HOTKEY;
      $("#hotkeyInput").value = state.hotkey;
      setHotkeyMessage("已恢复默认 Alt+Ctrl+Enter；桌面 HUD 会在几秒内生效。");
      renderSettings();
    } catch (_) {
      setHotkeyMessage("恢复失败，请稍后重试。");
    }
  });

  const syncHash = () => {
    const h = location.hash.replace("#", "");
    if (["history", "important", "persona", "feedback", "settings"].includes(h)) switchView(h);
  };
  window.addEventListener("hashchange", syncHash);
  syncHash();
  load().then(maybeStartDesktop);
  setInterval(() => load(), 8000);
})();





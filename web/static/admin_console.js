(() => {
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => [...document.querySelectorAll(s)];
  const state = { me: null, monitor: null, users: [], feedback: [], audit: [] };
  let perms = new Set();

  const csrf = () => {
    const row = document.cookie.split("; ").find((x) => x.startsWith("zlr_csrf="));
    return row ? decodeURIComponent(row.split("=")[1] || "") : "";
  };
  const api = async (url, opts = {}) => {
    const r = await fetch(url, { cache: "no-store", ...opts });
    if (r.status === 401) { location.replace("/login"); throw new Error("unauthorized"); }
    if (r.status === 403) { location.replace("/console"); throw new Error("forbidden"); }
    if (!r.ok) throw new Error(String(r.status));
    return r.json();
  };
  const toast = (text) => {
    const el = $("#toast");
    el.textContent = text;
    el.classList.add("show");
    clearTimeout(toast.t);
    toast.t = setTimeout(() => el.classList.remove("show"), 2200);
  };
  const fmt = (iso) => {
    if (!iso) return "—";
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? "—" : new Intl.DateTimeFormat("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(d);
  };
  const applyTheme = (theme) => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("zlr-theme", theme);
    $("#themeToggle").textContent = theme === "dark" ? "日间模式" : "夜间模式";
  };
  applyTheme(document.documentElement.dataset.theme || "light");

  const switchView = (name) => {
    $$(".admin-nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
    $$(".admin-view").forEach((v) => v.classList.toggle("active", v.dataset.panel === name));
    $("#kicker").textContent = ({ overview: "OPERATIONS", users: "USERS", feedback: "FEEDBACK", monitor: "RUNTIME", audit: "AUDIT" }[name] || "OPERATIONS");
    $("#pageTitle").textContent = ({ overview: "运营总览", users: "用户管理", feedback: "反馈", monitor: "服务监控", audit: "审计日志" }[name] || "运营总览");
    history.replaceState(null, "", `/admin#${name}`);
  };

  const serviceCard = (s) => {
    const el = document.createElement("div");
    el.className = "service";
    const top = document.createElement("div");
    top.className = "service-top";
    const name = document.createElement("span");
    name.className = "service-name";
    name.textContent = s.label;
    const dot = document.createElement("span");
    dot.className = "dot" + (s.ok ? " ok" : "");
    top.append(name, dot);
    const meta = document.createElement("div");
    meta.className = "service-meta";
    if (s.ok) {
      meta.textContent = `${s.latency_ms} ms · :${s.port}`;
    } else if (s.optional) {
      meta.textContent = `未启用（轻量档）· ${s.hint || ""}`;
    } else {
      meta.textContent = `离线 · :${s.port} · ${s.hint || "检查进程和日志"}`;
    }
    el.title = s.hint || "";
    el.append(top, meta);
    return el;
  };

  const renderMonitor = () => {
    const m = state.monitor || {};
    const services = m.services || [];
    const ok = services.filter((s) => s.ok).length;
    $("#userCount").textContent = m.counts ? m.counts.users : "—";
    $("#feedbackCount").textContent = m.counts ? m.counts.feedback_open : "—";
    $("#conversationCount").textContent = m.counts ? m.counts.conversations : "—";
    $("#healthyCount").textContent = `${ok}/${services.length}`;
    $("#serviceGrid").replaceChildren(...services.map(serviceCard));
    $("#monitorGrid").replaceChildren(...services.map(serviceCard));
    const a = m.assistant || {};
    $("#desktopBadge").textContent = a.online ? "在线" : "未运行";
    $("#desktopBadge").classList.toggle("ok", Boolean(a.online));
    $("#desktopState").textContent = a.online ? "桌面助手已连接" : "桌面助手未运行";
    $("#desktopSeen").textContent = a.last_seen ? `上次心跳 ${fmt(new Date(a.last_seen * 1000).toISOString())}` : "还没有心跳";
    $("#desktopSource").textContent = (a.info && a.info.source) || "—";
    $("#desktopMode").textContent = (a.info && a.info.state) || "—";
    $("#desktopReply").textContent = (a.info && a.info.reply) || "—";
    const modelList = $("#modelList");
    if (modelList) {
      const models = (m.models || []).map((x) => `${x.name}: ${x.exists ? `${x.mb} MB` : "缺失"}`).join(" · ");
      modelList.textContent = `${models || "无模型信息"} · LLM ${m.llm?.has_key ? "Key 已配置" : "Key 缺失"} (${m.llm?.model || "—"})`;
    }
  };

  const loadMonitor = async () => {
    try {
      state.monitor = await api("/api/admin/monitor");
      renderMonitor();
    } catch (_) { /* keep previous data; error toast only on explicit action */ }
  };

  const renderFeedback = (target, rows) => {
    const el = $(target);
    el.replaceChildren();
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "muted";
      empty.textContent = "暂无反馈。";
      el.append(empty);
      return;
    }
    rows.slice(0, target === "#recentFeedback" ? 4 : 100).forEach((f) => {
      const item = document.createElement("article");
      item.className = "feedback-item";
      const head = document.createElement("div");
      head.className = "feedback-item-head";
      const meta = document.createElement("span");
      meta.textContent = `${f.category} · ${f.username} · ${fmt(f.created_at)}`;
      const status = document.createElement("b");
      status.textContent = f.status === "resolved" ? "已处理" : "待处理";
      status.style.color = f.status === "resolved" ? "var(--green)" : "var(--amber)";
      head.append(meta, status);
      const body = document.createElement("p");
      body.textContent = f.content;
      item.append(head, body);
      if (f.admin_reply) {
        const reply = document.createElement("small");
        reply.textContent = `回复：${f.admin_reply}`;
        item.append(reply);
      }
      if (f.status !== "resolved") {
        const btn = document.createElement("button");
        btn.className = "quiet";
        btn.textContent = "回复并处理";
        btn.addEventListener("click", async () => {
          const reply = prompt("给用户的回复（可留空）", f.admin_reply || "收到，我们会处理。");
          if (reply === null) return;
          try {
            await api(`/api/feedback/${f.id}`, {
              method: "PATCH",
              headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
              body: JSON.stringify({ status: "resolved", admin_reply: reply }),
            });
            toast("已回复并标记处理");
            await loadFeedback();
            await loadMonitor();
          } catch (_) { toast("操作失败"); }
        });
        item.append(btn);
      }
      el.append(item);
    });
  };

  const loadFeedback = async () => {
    const d = await api("/api/feedback");
    state.feedback = d.feedback || [];
    renderFeedback("#recentFeedback", state.feedback);
    renderFeedback("#allFeedback", state.feedback);
  };

  const renderUsers = () => {
    const tbody = $("#userTable");
    tbody.replaceChildren();
    state.users.forEach((u) => {
      const tr = document.createElement("tr");
      const name = document.createElement("td");
      name.textContent = u.display_name || u.username;
      const role = document.createElement("td");
      role.textContent = u.role;
      const status = document.createElement("td");
      status.textContent = u.status;
      const last = document.createElement("td");
      last.textContent = fmt(u.last_login_at);
      const actions = document.createElement("td");
      actions.className = "table-actions";
      const toggle = document.createElement("button");
      toggle.textContent = u.status === "active" ? "停用" : "启用";
      toggle.addEventListener("click", async () => {
        try {
          await api(`/api/admin/users/${u.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
            body: JSON.stringify({ status: u.status === "active" ? "disabled" : "active" }),
          });
          toast("用户状态已更新");
          await loadUsers();
        } catch (_) { toast("操作失败"); }
      });
      const reset = document.createElement("button");
      reset.textContent = "重置密码";
      reset.addEventListener("click", async () => {
        const password = prompt("新密码（至少 8 位）");
        if (!password) return;
        try {
          await api(`/api/admin/users/${u.id}/reset-password`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
            body: JSON.stringify({ password }),
          });
          toast("密码已重置，下次登录需修改");
        } catch (_) { toast("重置失败"); }
      });
      actions.append(toggle, reset);
      tr.append(name, role, status, last, actions);
      tbody.append(tr);
    });
  };

  const loadUsers = async () => {
    const d = await api("/api/admin/users?page=1&size=100");
    state.users = d.users || [];
    renderUsers();
  };

  const loadAudit = async () => {
    const d = await api("/api/admin/audit?limit=100");
    const rows = d.logs || [];
    const tbody = $("#auditTable");
    tbody.replaceChildren();
    rows.forEach((l) => {
      const tr = document.createElement("tr");
      [fmt(l.created_at), l.username || "—", l.action, l.target || "—", l.ip || "—"].forEach((v) => {
        const td = document.createElement("td");
        td.textContent = v;
        tr.append(td);
      });
      tbody.append(tr);
    });
  };

  const copyLaunch = async () => {
    const cmd = "D:\\AI_Pri_Ass\\启动窗口助手.bat";
    try { await navigator.clipboard.writeText(cmd); toast("启动命令已复制"); }
    catch (_) { toast("剪贴板不可用"); }
  };

  const renderStackJob = (job) => {
    $("#stackMessage").textContent = job.message || "";
    const wrap = $("#stackSteps");
    wrap.replaceChildren();
    (job.steps || []).forEach((step) => {
      const row = document.createElement("div");
      row.className = `stack-step ${step.status}`;
      const dot = document.createElement("i");
      const label = document.createElement("span");
      label.textContent = step.label;
      row.append(dot, label);
      wrap.append(row);
    });
  };

  const pollAdminJob = async (jobId, attempt = 0) => {
    if (attempt > 60) {
      $("#stackMessage").textContent = "启动超时，请查看 course/logs/stack-start.log";
      return;
    }
    try {
      const job = await api(`/api/admin/stack/jobs/${jobId}`);
      renderStackJob(job);
      if (job.status === "ready") {
        toast("全部服务已就绪");
        await loadMonitor();
        return;
      }
      if (job.status === "failed") {
        toast("启动失败，请查看日志");
        return;
      }
    } catch (_) { /* retry */ }
    setTimeout(() => pollAdminJob(jobId, attempt + 1), 2000);
  };

  $("#startStack").addEventListener("click", async () => {
    $("#stackMessage").textContent = "正在提交启动任务…";
    $("#stackSteps").replaceChildren();
    try {
      const job = await api("/api/admin/stack/start", { method: "POST", headers: { "X-CSRF-Token": csrf() } });
      renderStackJob(job);
      toast(job.message || "已提交");
      if (job.id) pollAdminJob(job.id);
      setTimeout(loadMonitor, 2000);
    } catch (_) {
      $("#stackMessage").textContent = "启动失败：请检查本机权限或手动运行 launch.ps1。";
    }
  });
  $("#copyLaunch").addEventListener("click", copyLaunch);
  $("#openDesktopAdmin").addEventListener("click", async () => {
    const button = $("#openDesktopAdmin");
    button.disabled = true;
    try {
      const d = await api("/api/admin/desktop/start", { method: "POST", headers: { "X-CSRF-Token": csrf() } });
      toast(d.message || "桌面窗口已启动");
      $("#stackMessage").textContent = d.message || "桌面窗口已启动";
    } catch (_) { toast("桌面窗口启动失败"); }
    finally { button.disabled = false; }
  });
  $("#refreshMonitor").addEventListener("click", () => loadMonitor().then(() => toast("已刷新")));
  $("#themeToggle").addEventListener("click", () => applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  $("#logout").addEventListener("click", async () => {
    try { await fetch("/api/auth/logout", { method: "POST", headers: { "X-CSRF-Token": csrf() } }); } finally { location.replace("/login"); }
  });
  $$(".admin-nav button").forEach((b) => b.addEventListener("click", () => switchView(b.dataset.view)));
  $$("[data-goto]").forEach((b) => b.addEventListener("click", () => { switchView(b.dataset.goto); loadFeedback(); }));

  $("#createUserForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/admin/users", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({
          username: $("#newUsername").value.trim(),
          display_name: $("#newDisplay").value.trim(),
          role: $("#newRole").value,
          password: $("#newPassword").value,
        }),
      });
      event.target.reset();
      toast("用户已创建");
      await loadUsers();
    } catch (e) { toast("创建失败：用户名重复或格式不合法"); }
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
      const d = await api("/api/admin/desktop/start", { method: "POST", headers: { "X-CSRF-Token": csrf() } });
      toast(d.message || "已打开桌面窗口");
    } catch (_) { toast("桌面窗口启动失败"); }
  };

  (async () => {
    try {
      const me = await api("/api/auth/me");
      const permissions = new Set(me.user && me.user.permissions || []);
      if (![...permissions].some((p) => p.startsWith("admin."))) { location.replace("/console"); return; }
      perms = permissions;
      state.me = me.user;
      $("#who").textContent = me.user.display_name || me.user.username;
      const roleLabel = document.querySelector(".role-pill");
      if (roleLabel) roleLabel.textContent = me.user.role === "admin" ? "ADMIN" : "OPERATOR";
      if (!perms.has("admin.users")) {
        document.querySelector('[data-view="users"]').hidden = true;
        $("#createUserForm").hidden = true;
      }
      if (!perms.has("admin.feedback")) document.querySelector('[data-view="feedback"]').hidden = true;
      if (!perms.has("admin.settings")) {
        document.querySelector('[data-view="monitor"]').hidden = true;
        $("#startStack").hidden = true;
      }
      if (!perms.has("admin.audit")) document.querySelector('[data-view="audit"]').hidden = true;
      await Promise.all([
        perms.has("admin.settings") ? loadMonitor() : Promise.resolve(),
        perms.has("admin.feedback") ? loadFeedback() : Promise.resolve(),
        perms.has("admin.users") ? loadUsers() : Promise.resolve(),
        perms.has("admin.audit") ? loadAudit() : Promise.resolve(),
      ]);
      const hash = location.hash.replace("#", "");
      if (["users", "feedback", "monitor", "audit"].includes(hash)) switchView(hash);
      await maybeStartDesktop();
      setInterval(loadMonitor, 5000);
    } catch (_) { location.replace("/login"); }
  })();
})();

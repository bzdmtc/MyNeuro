(function () {
  const $ = (id) => document.getElementById(id);
  let mustChange = false;
  let isAdmin = false;

  function csrf() {
    const row = document.cookie.split("; ").find((x) => x.startsWith("zlr_csrf="));
    return row ? decodeURIComponent(row.split("=").slice(1).join("=")) : "";
  }

  async function api(path, opts = {}) {
    const method = (opts.method || "GET").toUpperCase();
    const headers = Object.assign({}, opts.headers || {});
    if (method !== "GET") headers["X-CSRF-Token"] = csrf();
    if (opts.body && !(opts.body instanceof FormData)) headers["Content-Type"] = "application/json";
    const r = await fetch(path, Object.assign({}, opts, { headers, cache: "no-store" }));
    if (r.status === 401) { location.replace("/login"); throw new Error("unauthorized"); }
    return r;
  }

  function tag(text, cls) {
    const s = document.createElement("span");
    s.className = "tag " + (cls || "");
    s.textContent = text;
    return s;
  }

  async function loadMe() {
    const r = await api("/api/auth/me");
    if (!r.ok) return null;
    const d = await r.json();
    const u = d.user;
    $("username").value = u.username;
    $("displayName").value = u.display_name || "";
    $("who").textContent = `${u.display_name || u.username} · ${u.role}`;
    if (u.permissions.includes("admin.users")) $("adminLink").classList.remove("hidden");
    isAdmin = (u.permissions || []).some((p) => p.startsWith("admin."));
    mustChange = Boolean(u.must_change_password || new URLSearchParams(location.search).get("change") === "1");
    if (mustChange) {
      $("forceBox").style.display = "block";
    }
    return u;
  }

  async function loadSessions() {
    const r = await api("/api/auth/sessions");
    const d = await r.json();
    const tb = $("sessions");
    tb.innerHTML = "";
    (d.sessions || []).forEach((s) => {
      const tr = document.createElement("tr");
      const ua = (s.user_agent || "未知设备").slice(0, 48);
      [ua, s.ip || "-", s.created_at, s.expires_at, "", ""].forEach((value, idx) => {
        const td = document.createElement("td");
        if (idx === 0) td.title = s.user_agent || "";
        if (idx !== 4 && idx !== 5) td.textContent = value;
        tr.appendChild(td);
      });
      const state = tr.children[4];
      state.appendChild(tag(s.revoked ? "已失效" : (s.current ? "当前" : "有效"), s.revoked ? "off" : ""));
      const action = tr.children[5];
      if (!s.revoked && !s.current) {
        const b = document.createElement("button");
        b.className = "ghost small";
        b.textContent = "撤销";
        b.onclick = async () => {
          await api(`/api/auth/sessions/${s.id}`, { method: "DELETE" });
          loadSessions();
        };
        action.appendChild(b);
      }
      tb.appendChild(tr);
    });
  }

  $("saveProfile").onclick = async () => {
    $("profileErr").textContent = "";
    const r = await api("/api/auth/profile", {
      method: "PUT",
      body: JSON.stringify({ display_name: $("displayName").value }),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { $("profileErr").textContent = d.detail || "保存失败"; return; }
    $("profileErr").className = "ok";
    $("profileErr").textContent = "已保存";
    loadMe();
  };

  $("changePwd").onclick = async () => {
    const err = $("pwdErr");
    err.className = "error";
    err.textContent = "";
    const oldPwd = $("oldPassword").value;
    const newPwd = $("newPassword").value;
    if (newPwd.length < 8) { err.textContent = "新密码至少 8 位"; return; }
    if (newPwd !== $("newPassword2").value) { err.textContent = "两次输入不一致"; return; }
    const r = await api("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ old_password: oldPwd, new_password: newPwd }),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { err.textContent = d.detail || "修改失败"; return; }
    err.className = "ok";
    err.textContent = "密码已更新";
    $("oldPassword").value = $("newPassword").value = $("newPassword2").value = "";
    $("forceBox").style.display = "none";
    if (mustChange) {
      mustChange = false;
      setTimeout(() => location.replace(isAdmin ? "/admin" : "/console"), 900);
    }
  };

  $("logoutBtn").onclick = async () => {
    await api("/api/auth/logout", { method: "POST" });
    location.replace("/login");
  };

  $("logoutAll").onclick = async () => {
    if (!confirm("退出所有设备？当前页面也会失效。")) return;
    await api("/api/auth/logout-all", { method: "POST" });
    location.replace("/login");
  };

  loadMe().then((u) => { if (u) loadSessions(); });
})();

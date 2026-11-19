(function () {
  const $ = (id) => document.getElementById(id);
  let page = 1;

  function csrf() {
    const row = document.cookie.split("; ").find((x) => x.startsWith("zlr_csrf="));
    return row ? decodeURIComponent(row.split("=").slice(1).join("=")) : "";
  }

  async function api(path, opts = {}) {
    const method = (opts.method || "GET").toUpperCase();
    const headers = Object.assign({}, opts.headers || {});
    if (method !== "GET") headers["X-CSRF-Token"] = csrf();
    if (opts.body) headers["Content-Type"] = "application/json";
    const r = await fetch(path, Object.assign({}, opts, { headers, cache: "no-store" }));
    if (r.status === 401) { location.replace("/login"); throw new Error("unauthorized"); }
    if (r.status === 403) { location.replace("/account"); throw new Error("forbidden"); }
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
    const d = await r.json();
    $("who").textContent = d.user.display_name + " · " + d.user.role;
  }

  async function loadUsers() {
    const q = encodeURIComponent($("search").value.trim());
    const r = await api(`/api/admin/users?page=${page}&size=20&q=${q}`);
    const d = await r.json();
    const tb = $("users");
    tb.innerHTML = "";
    (d.users || []).forEach((u) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `<td>${u.id}</td><td>${u.username}</td><td>${u.display_name}</td><td></td><td></td><td>${u.last_login_at || "-"}</td><td></td>`;
      tr.children[3].appendChild(tag(u.role, u.role === "admin" ? "admin" : ""));
      tr.children[4].appendChild(tag(u.status === "active" ? "正常" : "禁用", u.status === "active" ? "" : "off"));

      const ops = tr.children[6];
      const toggle = document.createElement("button");
      toggle.className = "ghost small";
      toggle.textContent = u.status === "active" ? "禁用" : "启用";
      toggle.onclick = async () => {
        await api(`/api/admin/users/${u.id}`, {
          method: "PATCH",
          body: JSON.stringify({ status: u.status === "active" ? "disabled" : "active" }),
        });
        loadUsers();
      };
      const reset = document.createElement("button");
      reset.className = "ghost small";
      reset.textContent = "重置密码";
      reset.style.marginLeft = "6px";
      reset.onclick = async () => {
        const pwd = prompt("输入新密码（至少 8 位）");
        if (!pwd) return;
        const r = await api(`/api/admin/users/${u.id}/reset-password`, {
          method: "POST", body: JSON.stringify({ password: pwd }),
        });
        const d = await r.json().catch(() => ({}));
        alert(r.ok ? "已重置，用户下次登录需改密" : (d.detail || "失败"));
      };
      ops.appendChild(toggle);
      ops.appendChild(reset);
      tb.appendChild(tr);
    });
    $("pageInfo").textContent = `共 ${d.total} 个用户，第 ${d.page} 页`;
  }

  $("createBtn").onclick = async () => {
    const err = $("createErr");
    err.textContent = "";
    const r = await api("/api/admin/users", {
      method: "POST",
      body: JSON.stringify({
        username: $("newUsername").value.trim(),
        password: $("newPassword").value,
        display_name: $("newDisplay").value.trim(),
        role: $("newRole").value,
      }),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { err.textContent = d.detail || "创建失败"; return; }
    $("newUsername").value = $("newPassword").value = $("newDisplay").value = "";
    loadUsers();
  };

  $("searchBtn").onclick = () => { page = 1; loadUsers(); };
  $("search").addEventListener("keydown", (e) => { if (e.key === "Enter") { page = 1; loadUsers(); } });
  $("logoutBtn").onclick = async () => {
    await api("/api/auth/logout", { method: "POST" });
    location.replace("/login");
  };

  loadMe().then(loadUsers);
})();

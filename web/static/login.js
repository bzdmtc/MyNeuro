(function () {
  const form = document.getElementById("loginForm");
  const err = document.getElementById("err");
  const btn = document.getElementById("submit");
  const themeBtn = document.getElementById("themeToggle");
  const applyTheme = (theme) => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("zlr-theme", theme);
    if (themeBtn) themeBtn.textContent = theme === "dark" ? "日间模式" : "夜间模式";
  };
  applyTheme(document.documentElement.dataset.theme || "light");
  themeBtn?.addEventListener("click", () => {
    applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });

  // 已登录直接回对应入口
  fetch("/api/auth/me", { cache: "no-store" }).then(async (r) => {
    if (r.ok) {
      const d = await r.json().catch(() => ({}));
      const admin = d.user && (d.user.permissions || []).some((p) => p.startsWith("admin."));
      location.replace(admin ? "/admin" : "/console");
    }
  }).catch(() => {});

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    err.textContent = "";
    btn.disabled = true;
    try {
      const r = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: document.getElementById("username").value.trim(),
          password: document.getElementById("password").value,
        }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        err.textContent = data.detail || "登录失败";
        return;
      }
      if (data.user && data.user.must_change_password) {
        location.replace("/account?change=1");
      } else if (data.user && (data.user.permissions || []).some((p) => p.startsWith("admin."))) {
        location.replace("/admin");
      } else {
        location.replace("/console");
      }
    } catch (_) {
      err.textContent = "网络错误，请重试";
    } finally {
      btn.disabled = false;
    }
  });
})();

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

  const forgotModal = document.getElementById("forgotModal");
  const forgotBtn = document.getElementById("forgotBtn");
  const openForgot = () => {
    if (!forgotModal) return;
    forgotModal.hidden = false;
    document.getElementById("forgotAccount")?.focus();
  };
  const closeForgot = () => { if (forgotModal) forgotModal.hidden = true; };
  forgotBtn?.addEventListener("click", openForgot);
  document.getElementById("forgotClose")?.addEventListener("click", closeForgot);
  forgotModal?.addEventListener("click", (event) => { if (event.target === forgotModal) closeForgot(); });
  document.getElementById("forgotSubmit")?.addEventListener("click", () => {
    const account = document.getElementById("forgotAccount")?.value.trim() || "";
    document.getElementById("forgotErr").textContent = account
      ? "演示功能：验证码服务尚未接入，请联系管理员重置密码。"
      : "请先填写邮箱或手机号（演示用）。";
  });

  const desktopRequested = new URLSearchParams(location.search).get("desktop") === "1";
  if (desktopRequested) {
    sessionStorage.setItem("zlr-start-desktop", "1");
    const reg = document.getElementById("registerLink");
    if (reg) reg.href = "/register?desktop=1";
  }
  const targetFor = (user) => {
    let target = "/console";
    if (user?.must_change_password) target = "/account?change=1";
    else if (user && (user.permissions || []).some((p) => p.startsWith("admin."))) target = "/admin";
    if (desktopRequested) target += (target.includes("?") ? "&" : "?") + "desktop=1";
    return target;
  };

  // 已登录直接回对应入口
  fetch("/api/auth/me", { cache: "no-store" }).then(async (r) => {
    if (r.ok) {
      const d = await r.json().catch(() => ({}));
      location.replace(targetFor(d.user));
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
        location.replace("/account?change=1" + (desktopRequested ? "&desktop=1" : ""));
      } else if (data.user && (data.user.permissions || []).some((p) => p.startsWith("admin."))) {
        location.replace("/admin" + (desktopRequested ? "?desktop=1" : ""));
      } else {
        location.replace("/console" + (desktopRequested ? "?desktop=1" : ""));
      }
    } catch (_) {
      err.textContent = "网络错误，请重试";
    } finally {
      btn.disabled = false;
    }
  });
})();

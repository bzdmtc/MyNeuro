(function () {
  const $ = (id) => document.getElementById(id);
  const themeBtn = $("themeToggle");
  const applyTheme = (theme) => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("zlr-theme", theme);
    themeBtn.textContent = theme === "dark" ? "日间模式" : "夜间模式";
  };
  applyTheme(document.documentElement.dataset.theme || "light");
  themeBtn.addEventListener("click", () => {
    applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });

  const desktop = new URLSearchParams(location.search).get("desktop") === "1";
  if (desktop) {
    sessionStorage.setItem("zlr-start-desktop", "1");
    document.getElementById("loginLink").href = "/login?desktop=1";
  }
  const err = $("err");
  const btn = $("submit");
  $("registerForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    err.textContent = "";
    const password = $("password").value;
    if (password.length < 8) { err.textContent = "密码至少 8 位"; return; }
    if (password !== $("password2").value) { err.textContent = "两次密码不一致"; return; }
    btn.disabled = true;
    try {
      const r = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: $("username").value.trim(),
          display_name: $("displayName").value.trim(),
          password,
        }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        err.textContent = typeof data.detail === "string" ? data.detail : "注册失败：请检查用户名和密码";
        return;
      }
      const desktopPage = new URLSearchParams(location.search).get("desktop") === "1";
      if (desktopPage) sessionStorage.setItem("zlr-start-desktop", "1");
      location.replace("/console" + (desktopPage ? "?desktop=1" : ""));
    } catch (_) {
      err.textContent = "网络错误，请重试";
    } finally {
      btn.disabled = false;
    }
  });
})();

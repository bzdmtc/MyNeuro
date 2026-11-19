(function () {
  const form = document.getElementById("loginForm");
  const err = document.getElementById("err");
  const btn = document.getElementById("submit");

  // 已登录直接回首页
  fetch("/api/auth/me", { cache: "no-store" }).then((r) => {
    if (r.ok) location.replace("/");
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
      } else {
        location.replace("/");
      }
    } catch (_) {
      err.textContent = "网络错误，请重试";
    } finally {
      btn.disabled = false;
    }
  });
})();

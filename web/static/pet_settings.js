(function () {
  const $ = (id) => document.getElementById(id);
  let csrf = "";

  async function ensureCsrf() {
    const r = await fetch("/api/auth/csrf", { cache: "no-store" });
    const d = await r.json();
    csrf = d.csrf || "";
  }

  async function api(path, opts = {}) {
    const method = (opts.method || "GET").toUpperCase();
    const headers = Object.assign({}, opts.headers || {});
    if (method !== "GET") headers["X-CSRF-Token"] = csrf;
    if (opts.body) headers["Content-Type"] = "application/json";
    const r = await fetch(path, Object.assign({}, opts, { headers, cache: "no-store" }));
    return r;
  }

  function apply(cfg) {
    $("modelId").value = cfg.model_id || "hiyori";
    $("scale").value = cfg.scale || 1;
    $("scaleVal").textContent = Number(cfg.scale || 1).toFixed(2) + "×";
    $("eyeTracking").checked = cfg.eye_tracking !== false;
    $("eyeSensitivity").value = cfg.eye_sensitivity || 1;
    $("sensVal").textContent = Number(cfg.eye_sensitivity || 1).toFixed(2);
    $("personaName").value = cfg.persona_name || "小零";
    $("personaPrompt").value = cfg.persona_prompt || "";
  }

  async function loadApi() {
    const r = await api("/api/pet/api");
    if (!r.ok) return;
    const d = await r.json();
    $("apiBase").value = d.base_url || "";
    $("apiModel").value = d.model || "";
    $("keyHint").textContent = d.has_key ? ("已配置 " + d.key_hint) : "未配置 Key（将回退 .secrets/deepseek.key）";
  }

  async function load() {
    await ensureCsrf();
    const r = await api("/api/pet/settings");
    if (!r.ok) { $("err").textContent = "读取设置失败"; return; }
    apply(await r.json());
    await loadApi();
  }

  $("saveApiBtn").onclick = async () => {
    $("apiMsg").textContent = "保存中…";
    const key = $("apiKey").value.trim();
    const body = { base_url: $("apiBase").value.trim(), model: $("apiModel").value.trim() };
    if (key) body.api_key = key;
    const r = await api("/api/pet/api", { method: "PUT", body: JSON.stringify(body) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { $("apiMsg").textContent = d.detail || "保存失败"; return; }
    $("apiKey").value = "";
    $("keyHint").textContent = d.has_key ? ("已配置 " + d.key_hint) : "未配置 Key";
    $("apiMsg").textContent = "API 已保存，已热加载";
  };

  $("testApiBtn").onclick = async () => {
    $("apiMsg").textContent = "测试中…";
    const r = await api("/api/pet/api/test", { method: "POST" });
    const d = await r.json().catch(() => ({}));
    if (!r.ok || d.ok === false) { $("apiMsg").textContent = "测试失败：" + (d.detail || d.error || r.status); return; }
    $("apiMsg").textContent = `连通 · ${d.model} · ${d.latency_ms} ms`;
  };

  $("scale").addEventListener("input", () => {
    $("scaleVal").textContent = Number($("scale").value).toFixed(2) + "×";
  });
  $("eyeSensitivity").addEventListener("input", () => {
    $("sensVal").textContent = Number($("eyeSensitivity").value).toFixed(2);
  });

  document.querySelectorAll(".tab").forEach((t) => {
    t.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((x) => x.classList.remove("on"));
      document.querySelectorAll(".pane").forEach((x) => x.classList.remove("on"));
      t.classList.add("on");
      $("pane-" + t.dataset.tab).classList.add("on");
    });
  });

  $("saveBtn").onclick = async () => {
    $("err").textContent = ""; $("okMsg").textContent = "";
    const body = {
      model_id: $("modelId").value,
      scale: Number($("scale").value),
      eye_tracking: $("eyeTracking").checked,
      eye_sensitivity: Number($("eyeSensitivity").value),
      persona_name: $("personaName").value,
      persona_prompt: $("personaPrompt").value,
    };
    const r = await api("/api/pet/settings", { method: "PUT", body: JSON.stringify(body) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { $("err").textContent = d.detail || "保存失败"; return; }
    apply(d.settings);
    $("okMsg").textContent = "已保存，桌宠会在 5 秒内应用";
  };

  $("collapseBtn").onclick = async () => {
    const r = await api("/api/pet/command", { method: "POST", body: JSON.stringify({ action: "collapse" }) });
    if (!r.ok) { $("err").textContent = "收起失败"; return; }
    $("okMsg").textContent = "已发送收起指令";
  };

  load();
})();

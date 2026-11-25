/* 小零 Web 聊天（豆包式布局）+ 桌宠联动 */
const $ = (id) => document.getElementById(id);
const CFG = window.ZLR_CONFIG || {};
const API = CFG.api || {};
const STORAGE = CFG.storage || {};
const thread = $("thread"), msgsEl = $("msgs"), welcome = $("welcome");
const input = $("text"), sendBtn = $("send"), micBtn = $("micBtn");
const chatList = $("chatList"), chatTitle = $("chatTitle"), newChatBtn = $("newChat");
const sidebar = $("sidebar"), sideToggle = $("sideToggle");
const plusBtn = $("plusBtn"), plusMenu = $("plusMenu"), menuWar = $("menuWar"), menuAudio = $("menuAudio");
const fileInput = $("file"), hint = $("hint"), petBadge = $("petBadge");

// 所有同源 /api 写请求自动带 CSRF（登录页除外）
const _fetch = window.fetch.bind(window);
window.fetch = (url, opts) => {
  const o = Object.assign({}, opts || {});
  const method = (o.method || "GET").toUpperCase();
  if (method !== "GET" && typeof url === "string" && url.startsWith("/api/")) {
    const row = document.cookie.split("; ").find((x) => x.startsWith("zlr_csrf="));
    const token = row ? decodeURIComponent(row.split("=").slice(1).join("=")) : "";
    o.headers = Object.assign({}, o.headers || {}, { "X-CSRF-Token": token });
  }
  return _fetch(url, o);
};

const clientId = localStorage.getItem(STORAGE.client || "zlr_client") || (() => {
  const id = "c_" + Math.random().toString(36).slice(2, 10);
  localStorage.setItem(STORAGE.client || "zlr_client", id);
  return id;
})();

/* ---------------- 会话存储（服务端） ---------------- */
let chats = [];
let currentId = null;

async function fetchChats() {
  const r = await fetch("/api/conversations", { cache: "no-store" });
  if (r.status === 401) { location.replace("/login"); return; }
  if (!r.ok) return;
  const d = await r.json();
  chats = (d.conversations || []).map((c) => ({
    id: c.id, title: c.title, ts: Date.parse(c.updated_at) || Date.now(), messages: [],
  }));
}

async function createChat() {
  const r = await fetch("/api/conversations", { method: "POST" });
  if (r.status === 401) { location.replace("/login"); return null; }
  const d = await r.json();
  const c = { id: d.id, title: d.title, ts: Date.now(), messages: [] };
  chats.unshift(c);
  currentId = c.id;
  return c;
}

function current() {
  return chats.find((x) => x.id === currentId) || null;
}

function touch(chat) {
  chat.ts = Date.now();
  chats = [chat, ...chats.filter((x) => x.id !== chat.id)];
  renderList();
  chatTitle.textContent = chat.title;
}

/* ---------------- 渲染 ---------------- */
function fmtTime(ts) {
  const d = new Date(ts), now = new Date();
  const sameDay = d.toDateString() === now.toDateString();
  const p = (n) => String(n).padStart(2, "0");
  return sameDay ? `${p(d.getHours())}:${p(d.getMinutes())}` : `${d.getMonth() + 1}/${d.getDate()}`;
}

function renderList() {
  chatList.innerHTML = "";
  const sorted = [...chats].sort((a, b) => b.ts - a.ts);
  sorted.forEach((c) => {
    const row = document.createElement("button");
    row.className = "chat-item" + (c.id === currentId ? " active" : "");
    const label = document.createElement("span");
    label.textContent = c.title;
    const del = document.createElement("button");
    del.className = "del";
    del.textContent = "×";
    del.title = "删除";
    del.onclick = async (e) => {
      e.stopPropagation();
      const r = await fetch(`/api/conversations/${c.id}`, { method: "DELETE" });
      if (!r.ok && r.status !== 404) return;
      chats = chats.filter((x) => x.id !== c.id);
      if (currentId === c.id) currentId = chats[0] ? chats[0].id : null;
      await loadCurrent();
    };
    row.appendChild(label);
    row.appendChild(del);
    row.onclick = async () => {
      currentId = c.id;
      await loadCurrent();
      if (window.innerWidth <= 900) sidebar.classList.remove("open");
    };
    chatList.appendChild(row);
  });
  if (!sorted.length) {
    const empty = document.createElement("div");
    empty.className = "side-label";
    empty.textContent = "还没有对话";
    chatList.appendChild(empty);
  }
  const count = $("chatCount");
  if (count) count.textContent = String(sorted.length);
}

function bubbleNode(m) {
  const row = document.createElement("div");
  row.className = "msg " + (m.role === "user" ? "user" : "bot");
  const av = document.createElement("div");
  av.className = "avatar";
  av.textContent = m.role === "user" ? "我" : "零";
  const content = document.createElement("div");
  content.className = "content";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = m.text;
  content.appendChild(bubble);
  if (m.meta) {
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = m.meta;
    content.appendChild(meta);
  }
  row.appendChild(av);
  row.appendChild(content);
  return row;
}

function renderMessages(chat) {
  msgsEl.innerHTML = "";
  chat.messages.forEach((m) => msgsEl.appendChild(bubbleNode(m)));
  welcome.style.display = chat.messages.length ? "none" : "block";
  thread.scrollTop = thread.scrollHeight;
}

async function loadCurrent() {
  if (!chats.length) await createChat();
  let c = current();
  if (!c) { c = chats[0]; currentId = c ? c.id : null; }
  if (!c) return;
  chatTitle.textContent = c.title;
  renderList();
  const r = await fetch(`/api/conversations/${c.id}/messages`, { cache: "no-store" });
  if (r.status === 401) { location.replace("/login"); return; }
  if (!r.ok) { renderMessages(c); return; }
  const d = await r.json();
  c.title = d.conversation.title;
  c.messages = d.messages || [];
  chatTitle.textContent = c.title;
  renderMessages(c);
}

function addMessage(role, text, meta) {
  const c = current();
  if (!c) return null;
  const m = { role, text, meta: meta || "", ts: Date.now() };
  c.messages.push(m);
  touch(c);
  welcome.style.display = "none";
  msgsEl.appendChild(bubbleNode(m));
  thread.scrollTop = thread.scrollHeight;
  return m;
}

/* ---------------- 桌宠联动 ---------------- */
let petOnline = false;
const ACTIONS = CFG.actions || { 开心: "smile", 惊讶: "surprise", 生气: "serious", 难过: "sad", 平静: "nod" };

function tellPet(sentiment, action, audioUrl, text) {
  fetch(API.petSay || "/api/pet/say", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sentiment, action: action || ACTIONS[sentiment] || "nod", audio_url: audioUrl, text }),
  }).catch(() => {});
  if (!petOnline && audioUrl) {
    const a = new Audio(audioUrl);
    a.play().catch(() => {});
  }
}

/* ---------------- 聊天 ---------------- */
let busy = false;
function setBusy(v) { busy = v; sendBtn.disabled = v; }
function typing() {
  const row = document.createElement("div");
  row.className = "msg bot typing";
  row.innerHTML = '<div class="avatar">零</div><div class="content"><div class="bubble">小零在想</div></div>';
  msgsEl.appendChild(row);
  thread.scrollTop = thread.scrollHeight;
  return row;
}

async function sendText(textArg) {
  const text = (textArg !== undefined ? textArg : input.value).trim();
  if (!text || busy) return;
  if (textArg === undefined) input.value = "";
  autoGrow();
  addMessage("user", text);
  setBusy(true);
  const t = typing();
  try {
    const r = await fetch(API.chat || "/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, client_id: clientId, conversation_id: currentId }),
    });
    if (r.status === 401) { location.replace("/login"); return; }
    const d = await r.json();
    t.remove();
    if (!r.ok) throw new Error(d.detail || d.error || r.statusText);
    if (d.conversation_id) {
      currentId = d.conversation_id;
      const c = current();
      if (c) { c.title = d.title || c.title; touch(c); }
    }
    addMessage("bot", d.reply, `${d.assistant.sentiment} · ${d.latency_ms} ms`);
    tellPet(d.assistant.sentiment, ACTIONS[d.assistant.sentiment], d.audio_url, d.reply);
  } catch (e) {
    t.remove();
    addMessage("bot", "出错了：" + e.message);
  } finally {
    setBusy(false);
    input.focus();
  }
}

sendBtn.onclick = () => sendText();
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendText(); }
});
input.addEventListener("input", autoGrow);
function autoGrow() {
  input.style.height = "auto";
  input.style.height = Math.min(140, input.scrollHeight) + "px";
}

/* ---------------- 麦克风 ---------------- */
let recorder = null, chunks = [], pressed = false, stream = null;
function setHint(t) { hint.textContent = t; }

async function startTalk() {
  if (busy || pressed) return;
  if (!window.isSecureContext) { setHint("麦克风需要 HTTPS 或 localhost"); return; }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { setHint("当前浏览器不支持录音"); return; }
  pressed = true;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
    recorder = new MediaRecorder(stream, { mimeType: mime });
    chunks = [];
    recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = () => uploadVoice(new Blob(chunks, { type: "audio/webm" }), true);
    recorder.start();
    micBtn.classList.add("recording");
    setHint("正在听…松开结束");
  } catch (e) {
    pressed = false;
    setHint(e.name === "NotAllowedError" ? "麦克风被拒绝：点头地址栏图标允许" : "麦克风打不开：" + e.name);
  }
}
function stopTalk() {
  if (!pressed) return;
  pressed = false;
  micBtn.classList.remove("recording");
  setHint("识别中…");
  if (recorder && recorder.state !== "inactive") recorder.stop();
  if (stream) stream.getTracks().forEach((t) => t.stop());
}
micBtn.addEventListener("pointerdown", (e) => {
  e.preventDefault();
  try { micBtn.setPointerCapture(e.pointerId); } catch (_) {}
  startTalk();
});
micBtn.addEventListener("pointerup", (e) => { e.preventDefault(); stopTalk(); });
micBtn.addEventListener("pointercancel", stopTalk);

async function uploadVoice(blob, isSpeech) {
  if (!blob || blob.size < 1000) { setHint("太短了，再说一次？"); return; }
  setBusy(true);
  const t = typing();
  try {
    const fd = new FormData();
    fd.append("audio", blob, isSpeech ? "speech.webm" : "upload.webm");
    fd.append("client_id", clientId);
    if (currentId) fd.append("conversation_id", String(currentId));
    const r = await fetch(API.voice || "/api/voice_chat", { method: "POST", body: fd });
    const d = await r.json();
    t.remove();
    if (!r.ok) throw new Error(d.detail || d.error || r.statusText);
    if (d.conversation_id) {
      currentId = d.conversation_id;
      const c = current();
      if (c) { c.title = d.title || c.title; touch(c); }
    }
    addMessage("user", d.transcript, "语音");
    addMessage("bot", d.reply, `${d.assistant.sentiment} · ${d.latency_ms} ms`);
    tellPet(d.assistant.sentiment, ACTIONS[d.assistant.sentiment], d.audio_url, d.reply);
  } catch (e) {
    t.remove();
    addMessage("bot", "没听清：" + e.message);
  } finally {
    setBusy(false);
    setHint("Enter 发送 · Shift+Enter 换行 · 按住 🎙 说话");
  }
}

/* ---------------- 加号菜单 ---------------- */
plusBtn.onclick = (e) => { e.stopPropagation(); plusMenu.hidden = !plusMenu.hidden; };
document.addEventListener("click", (e) => {
  if (!plusMenu.hidden && !plusMenu.contains(e.target) && e.target !== plusBtn) plusMenu.hidden = true;
});
menuAudio.onclick = () => { plusMenu.hidden = true; fileInput.click(); };
fileInput.onchange = () => {
  const f = fileInput.files && fileInput.files[0];
  if (f) uploadVoice(f, false);
  fileInput.value = "";
};
menuWar.onclick = () => { plusMenu.hidden = true; openWar(); };

/* ---------------- 新对话 / 侧栏 ---------------- */
newChatBtn.onclick = async () => {
  const c = await createChat();
  if (!c) return;
  renderList();
  chatTitle.textContent = c.title;
  renderMessages(c);
  input.value = "";
  autoGrow();
  input.focus();
  if (window.innerWidth <= 900) sidebar.classList.remove("open");
};
sideToggle.onclick = () => sidebar.classList.toggle("open");

/* ---------------- 军师 ---------------- */
const warModal = $("warModal"), warClose = $("warClose");
const mediaInput = $("media"), thumb = $("thumb"), dropText = $("dropText"), drop = $("drop");
const doAnalyzeBtn = $("doAnalyze"), resultEl = $("result");
const ctxTime = $("ctxTime"), ctxRelation = $("ctxRelation"), ctxHistory = $("ctxHistory"), ctxNote = $("ctxNote");
const resEmo = $("resEmo"), resScene = $("resScene"), resAdvice = $("resAdvice"), resReply = $("resReply");
const resOcr = $("resOcr"), resMs = $("resMs"), copyReply = $("copyReply"), replayAdvice = $("replayAdvice");

let mediaFile = null, analyzing = false, lastAudio = null;
function localNow() {
  const d = new Date(), p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}
ctxTime.value = localNow();
(function initRelations() {
  const list = CFG.relations || ["暧昧对象", "恋人", "朋友", "同事", "家人", "陌生人"];
  ctxRelation.innerHTML = "";
  list.forEach((r) => {
    const o = document.createElement("option");
    o.value = r; o.textContent = r; ctxRelation.appendChild(o);
  });
  ctxRelation.value = CFG.defaultRelation || list[0];
})();

function openWar() { warModal.hidden = false; }
function closeWar() { warModal.hidden = true; }
$("warSide").onclick = openWar;
warClose.onclick = closeWar;
warModal.addEventListener("click", (e) => { if (e.target === warModal) closeWar(); });

mediaInput.onchange = () => {
  const f = mediaInput.files && mediaInput.files[0];
  if (!f) return;
  mediaFile = f;
  const isVideo = /^video\//.test(f.type) || /\.(mp4|mov|webm|mkv|avi|m4v)$/i.test(f.name);
  drop.classList.add("has-media");
  if (isVideo) {
    thumb.hidden = true;
    dropText.innerHTML = `已选择视频：${f.name}<br><i>将抽帧识别文字，约 10–20 秒</i>`;
  } else {
    thumb.src = URL.createObjectURL(f);
    thumb.hidden = false;
    dropText.innerHTML = `已选择图片：${f.name}<br><i>点击可重新选择</i>`;
  }
  resultEl.hidden = true;
};

function renderResult(d) {
  resEmo.textContent = `对方 · ${d.sentiment} ${Math.round((d.confidence || 0) * 100)}%`;
  resScene.textContent = d.scene || "";
  resAdvice.textContent = d.advice || "";
  resReply.textContent = d.reply || d.say || "";
  resOcr.textContent = d.ocr_text || d.ocr_error || "（未识别到文字）";
  resMs.textContent = `OCR ${d.ocr_ms} ms · DeepSeek ${d.llm_ms} ms · 共 ${d.latency_ms} ms`;
  resultEl.hidden = false;
}

async function runAnalyze() {
  if (analyzing) return;
  if (!mediaFile) { setHint("先选一张聊天截图或一段视频"); return; }
  analyzing = true;
  doAnalyzeBtn.disabled = true;
  doAnalyzeBtn.textContent = "分析中…（约 5–10 秒）";
  try {
    const fd = new FormData();
    fd.append("file", mediaFile, mediaFile.name);
    fd.append("time_text", ctxTime.value.trim());
    fd.append("relation", ctxRelation.value);
    fd.append("history", ctxHistory.value.trim());
    fd.append("note", ctxNote.value.trim());
    fd.append("client_id", clientId);
    const r = await fetch(API.analyze || "/api/analyze", { method: "POST", body: fd });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || r.statusText);
    renderResult(d);
    lastAudio = d.audio_url;
    addMessage("user", "【场景分析】" + (d.scene || mediaFile.name), "军师");
    addMessage("bot", d.say || d.reply || "（没有生成建议）", `对方 ${d.sentiment} · ${d.latency_ms} ms`);
    tellPet(d.sentiment, d.action, d.audio_url, d.say || d.reply);
    setTimeout(() => { if (!warModal.hidden) closeWar(); }, 1500);
  } catch (e) {
    setHint("分析失败：" + e.message);
  } finally {
    analyzing = false;
    doAnalyzeBtn.disabled = false;
    doAnalyzeBtn.textContent = "开始分析";
  }
}
doAnalyzeBtn.onclick = runAnalyze;

copyReply.onclick = async () => {
  try {
    await navigator.clipboard.writeText(resReply.textContent || "");
    copyReply.textContent = "已复制";
    setTimeout(() => (copyReply.textContent = "复制"), 1200);
  } catch (_) { copyReply.textContent = "复制失败"; }
};
replayAdvice.onclick = () => { if (lastAudio) tellPet(resEmo.dataset.sent || "平静", null, lastAudio, resReply.textContent); };

/* ---------------- 状态 ---------------- */
async function refreshStatus() {
  try {
    const r = await fetch(API.status || "/api/status", { cache: "no-store" });
    const d = await r.json();
    let up = 0;
    document.querySelectorAll(".dot").forEach((el) => {
      const k = el.dataset.k;
      const ok = d[k] && d[k].status === "ok";
      el.classList.toggle("ok", ok);
      el.classList.toggle("down", !ok);
      if (ok) up++;
    });
    $("statusText").textContent = up === 4 ? "服务正常" : `${up}/4 在线`;
    petOnline = !!(d.pet && d.pet.status === "ok");
    const petText = $("petBadgeText") || petBadge;
    petText.textContent = petOnline ? "桌宠在线" : "桌宠离线";
    petBadge.classList.toggle("on", petOnline);
  } catch (_) {
    $("statusText").textContent = "连接失败";
    const petText = $("petBadgeText") || petBadge;
    petText.textContent = "桌宠离线";
    petBadge.classList.remove("on");
  }
}
refreshStatus();
setInterval(refreshStatus, (CFG.polling && CFG.polling.status) || 8000);

/* ---------------- 启动 ---------------- */
function renderSuggestions() {
  const box = $("suggests");
  if (!box) return;
  box.innerHTML = "";
  (CFG.suggestions || []).forEach((item) => {
    const btn = document.createElement("button");
    btn.textContent = item.text;
    if (item.action) btn.dataset.act = item.action;
    else btn.dataset.s = item.text;
    btn.addEventListener("click", () => {
      if (btn.dataset.act === "war") openWar();
      else if (btn.dataset.s) sendText(btn.dataset.s);
    });
    box.appendChild(btn);
  });
}

async function bootAuth() {
  try {
    const r = await fetch("/api/auth/me", { cache: "no-store" });
    if (r.status === 401) { location.replace("/login"); return; }
    const d = await r.json();
    const nameEl = $("userName");
    if (nameEl) nameEl.textContent = d.user.display_name || d.user.username;
    const menuName = $("userMenuName");
    if (menuName) menuName.textContent = d.user.display_name || d.user.username;
    if (d.user.permissions && d.user.permissions.includes("admin.users")) {
      const al = $("adminLink");
      if (al) al.classList.remove("hidden");
    }
  } catch (_) {}
}

$("logoutBtn").addEventListener("click", async () => {
  try { await fetch("/api/auth/logout", { method: "POST", headers: { "X-CSRF-Token": (document.cookie.split("; ").find((x) => x.startsWith("zlr_csrf=")) || "").split("=")[1] || "" } }); } catch (_) {}
  location.replace("/login");
});
(async () => {
  await bootAuth();
  renderSuggestions();
  await fetchChats();
  await loadCurrent();
})();
input.focus();

/* ---------------- 实时截图教练 ---------------- */
const COACH = CFG.coach || {};
const coachPanel = $("coachPanel"), coachBtn = $("coachBtn"), coachClose = $("coachClose");
const coachState = $("coachState"), coachHint = $("coachHint"), coachTranscript = $("coachTranscript");
const coachAdvice = $("coachAdvice"), coachEmo = $("coachEmo"), coachSummary = $("coachSummary");
const coachText = $("coachText"), coachReply = $("coachReply"), coachMeta = $("coachMeta");
const coachShot = $("coachShot"), coachSpeak = $("coachSpeak"), coachClear = $("coachClear"), coachCopy = $("coachCopy");
const coachCapture = $("coachCapture"), coachPreview = $("coachPreview");
const coachPreviewTitle = $("coachPreviewTitle"), coachPreviewSize = $("coachPreviewSize");
const coachProgress = $("coachProgress"), coachProgressText = $("coachProgressText");
const coachAnalyze = $("coachAnalyze"), coachReselect = $("coachReselect"), coachCancel = $("coachCancel");
const coachPlay = $("coachPlay");
const coachSource = $("coachSource"), coachRefreshSources = $("coachRefreshSources");
const coachInterval = $("coachInterval"), coachWatchStart = $("coachWatchStart");
const coachWatchStop = $("coachWatchStop"), coachWatchState = $("coachWatchState");
const toastEl = $("toast");
let toastTimer = null;

function toast(message, kind = "") {
  if (!toastEl) return;
  toastEl.textContent = message;
  toastEl.className = "toast show " + kind;
  toastEl.hidden = false;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toastEl.classList.remove("show");
    setTimeout(() => { if (!toastEl.classList.contains("show")) toastEl.hidden = true; }, 220);
  }, 3200);
}

let coachAutoSpeak = true;
let coachOpen = false;
let coachWs = null;
let coachPending = null;
let coachAudio = null;
let coachProgressTimer1 = null;
let coachProgressTimer2 = null;
let coachWatchActive = false;

function startCoachProgress() {
  if (!coachProgress) return;
  coachProgress.hidden = false;
  coachProgressText.textContent = "正在识别屏幕文字…";
  clearTimeout(coachProgressTimer1);
  clearTimeout(coachProgressTimer2);
  coachProgressTimer1 = setTimeout(() => {
    if (!coachProgress.hidden) coachProgressText.textContent = "正在理解对话…";
  }, 2200);
  coachProgressTimer2 = setTimeout(() => {
    if (!coachProgress.hidden) coachProgressText.textContent = "正在合成语音…";
  }, 4500);
}

function stopCoachProgress() {
  if (coachProgress) coachProgress.hidden = true;
  clearTimeout(coachProgressTimer1);
  clearTimeout(coachProgressTimer2);
}

function openCoach() {
  coachPanel.hidden = false;
  requestAnimationFrame(() => coachPanel.classList.add("open"));
  coachBtn.classList.add("on");
  coachOpen = true;
  loadCoachSources();
}
function closeCoach() {
  coachPanel.classList.remove("open");
  coachBtn.classList.remove("on");
  coachOpen = false;
  setTimeout(() => { if (!coachOpen) coachPanel.hidden = true; }, 200);
}
coachBtn.onclick = () => (coachOpen ? closeCoach() : openCoach());
coachClose.onclick = closeCoach;

function coachStatus(st) {
  if (!st) return;
  if (st.hotkey) {
    coachHint.innerHTML = `按 <kbd>${st.hotkey.replace(/\+/g, "</kbd>+<kbd>")}</kbd> 框选聊天区域，确认后再点“开始分析”`;
  }
  if (typeof st.auto_speak === "boolean") {
    coachAutoSpeak = st.auto_speak;
    coachSpeak.textContent = "自动播报：" + (coachAutoSpeak ? "开" : "关");
  }
  coachState.textContent = st.hotkey_ok === false ? "热键被占用" : "已连接";
  if (st.watch) updateWatchControls(st.watch);
  if (st.pending) showCoachPreview(st.pending);
}

function showCoachPreview(p) {
  if (!p) return;
  coachPending = p;
  openCoach();
  coachPreview.src = p.url || "/api/coach/preview";
  coachPreviewTitle.textContent = p.title || "桌面区域";
  coachPreviewSize.textContent = `${p.width || 0} × ${p.height || 0}`;
  coachCapture.hidden = false;
  coachAdvice.hidden = true;
  stopCoachProgress();
  coachState.textContent = "已框选，等待确认";
  coachShot.disabled = false;
  coachShot.textContent = selectedCoachHwnd() ? "重新读取窗口" : "框选截图";
  coachAnalyze.disabled = false;
  coachAnalyze.textContent = "开始分析";
  toast("截图已就绪，确认区域后点击开始分析");
}

function clearCoachPreview() {
  coachPending = null;
  coachCapture.hidden = true;
  coachPreview.removeAttribute("src");
  coachAdvice.hidden = true;
  stopCoachProgress();
  coachAnalyze.disabled = false;
  coachAnalyze.textContent = "开始分析";
  coachShot.disabled = false;
  coachShot.textContent = selectedCoachHwnd() ? "重新读取窗口" : "框选截图";
}

function selectedCoachHwnd() {
  const v = Number(coachSource.value || 0);
  return Number.isFinite(v) && v > 0 ? v : 0;
}

function updateWatchControls(watch, force = false) {
  const active = !!(watch && watch.active);
  // A delayed initial coach_status can arrive after start; never let a stale
  // inactive snapshot turn the just-started monitor off in the UI.
  if (!force && coachWatchActive && !active) return;
  coachWatchActive = active;
  const hasWindow = !!selectedCoachHwnd();
  coachWatchStart.hidden = active;
  coachWatchStop.hidden = !active;
  coachWatchStart.disabled = !hasWindow || active;
  coachWatchStop.disabled = !active;
  coachWatchState.classList.toggle("on", active);
  if (active) {
    coachWatchState.textContent = `监视中 · 每 ${watch.interval || 3}s`;
    coachWatchStart.textContent = "开始监视";
  } else {
    coachWatchState.textContent = hasWindow ? "未监视" : "选择窗口后可监视";
  }
}

async function loadCoachSources() {
  if (!coachSource) return;
  const old = coachSource.value;
  try {
    const r = await fetch(COACH.sources || "/api/coach/sources", { cache: "no-store" });
    const d = await r.json();
    const list = d.windows || [];
    coachSource.innerHTML = '<option value="region">框选区域</option>';
    list.forEach((w) => {
      const o = document.createElement("option");
      o.value = String(w.id);
      o.textContent = `${w.title}${w.process ? " · " + w.process : ""}`;
      coachSource.appendChild(o);
    });
    if (old && [...coachSource.options].some((o) => o.value === old)) coachSource.value = old;
    if (!list.length) {
      const o = document.createElement("option");
      o.value = ""; o.textContent = "未发现可截图窗口"; o.disabled = true;
      coachSource.appendChild(o);
    }
    updateWatchControls(null);
  } catch (_) {
    coachSource.innerHTML = '<option value="region">框选区域</option>';
    updateWatchControls(null);
  }
}

async function startCoachWatch() {
  const hwnd = selectedCoachHwnd();
  if (!hwnd) {
    toast("先在来源里选择一个窗口，再开始监视", "error");
    return;
  }
  const interval = Number(coachInterval.value) || 3;
  try {
    const r = await fetch(COACH.watchStart || "/api/coach/watch/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ hwnd, interval }),
    });
    const d = await r.json();
    if (!r.ok || d.ok === false) throw new Error(d.error || d.detail || "启动失败");
    updateWatchControls(d.watch || { active: true, interval }, true);
    coachState.textContent = "监视中";
    toast(`已开始监视，每 ${interval} 秒检查一次`);
  } catch (e) {
    toast("无法开始监视：" + e.message, "error");
  }
}

async function stopCoachWatch() {
  try {
    await fetch(COACH.watchStop || "/api/coach/watch/stop", { method: "POST" });
  } catch (_) {}
  updateWatchControls(null, true);
  coachState.textContent = "已停止监视";
  toast("已停止窗口监视");
}

coachSource.addEventListener("change", () => {
  updateWatchControls(null);
  if (selectedCoachHwnd()) toast("已选择窗口，可点「框选截图」或开始监视");
});
coachRefreshSources.addEventListener("click", loadCoachSources);
coachWatchStart.addEventListener("click", startCoachWatch);
coachWatchStop.addEventListener("click", stopCoachWatch);

function coachRender(d) {
  if (Array.isArray(d.transcript) && d.transcript.length) {
    coachTranscript.textContent = d.transcript.join("\n");
    coachTranscript.scrollTop = coachTranscript.scrollHeight;
  }
  coachEmo.textContent = d.sentiment || "-";
  coachSummary.textContent = d.summary || "";
  coachText.textContent = d.advice || "";
  coachReply.textContent = d.reply || d.say || "";
  coachMeta.textContent = d.latency_ms ? `${d.latency_ms} ms` : "";
  coachAdvice.hidden = false;
  coachCapture.hidden = true;
  stopCoachProgress();
  coachShot.disabled = false;
  coachShot.textContent = "框选截图";
  const watching = coachWatchStop && !coachWatchStop.hidden;
  coachState.textContent = watching ? "监视中 · 有更新" : (d.audio_url ? "分析完成 · 语音已发送" : "分析完成");
  coachAudio = d.audio_url || null;
  if (coachAudio && !petOnline) {
    // If the desktop pet is unavailable, at least let the page speak.
    const a = new Audio(coachAudio);
    a.play().catch(() => {});
  }
  if (!coachOpen) coachBtn.classList.add("on");
  toast(d.audio_url ? "分析完成，语音已发送到桌宠" : "分析完成，可以复制建议了");
}

function connectCoach() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const path = COACH.ws || "/ws/coach";
  try { coachWs = new WebSocket(`${proto}://${location.host}${path}`); } catch (_) { return; }
  coachWs.onopen = () => { coachState.textContent = "已连接"; };
  coachWs.onmessage = (e) => {
    let d;
    try { d = JSON.parse(e.data); } catch (_) { return; }
    if (d.type === "coach_status") coachStatus(d.status);
    else if (d.type === "coach_result") coachRender(d);
    else if (d.type === "coach_selecting") {
      openCoach();
      clearCoachPreview();
      coachCapture.hidden = true;
      coachProgress.hidden = true;
      coachShot.disabled = true;
      if (d.state === "capturing") {
        coachShot.textContent = "正在读取窗口…";
        coachState.textContent = "正在读取窗口";
        toast("正在读取所选窗口…");
      } else {
        coachShot.textContent = "等待框选…";
        coachState.textContent = "请拖拽选择区域";
        toast("已打开框选层，拖拽选择要分析的聊天区域");
      }
    }
    else if (d.type === "coach_preview") showCoachPreview(d.preview || d);
    else if (d.type === "coach_progress") {
      openCoach();
      clearTimeout(coachProgressTimer1);
      clearTimeout(coachProgressTimer2);
      coachProgress.hidden = false;
      coachProgressText.textContent = d.message || "处理中…";
      coachState.textContent = d.stage === "tts" ? "正在合成语音" : "正在分析";
    }
    else if (d.type === "coach_watch") {
      updateWatchControls(d.watch || null, true);
    }
    else if (d.type === "coach_cancelled") {
      clearCoachPreview();
      stopCoachProgress();
      coachState.textContent = "已取消";
      toast(d.message || "已取消截图");
    }
    else if (d.type === "coach_error") {
      clearCoachPreview();
      stopCoachProgress();
      coachState.textContent = "截图失败";
      toast(d.message || "截图失败", "error");
    }
  };
  coachWs.onclose = () => {
    coachState.textContent = "重连中…";
    setTimeout(connectCoach, 2000);
  };
  coachWs.onerror = () => { try { coachWs.close(); } catch (_) {} };
}

coachShot.onclick = async () => {
  coachShot.disabled = true;
  coachShot.textContent = "打开框选…";
  coachState.textContent = "等待框选";
  const hwnd = selectedCoachHwnd();
  try {
    const url = hwnd ? (COACH.captureWindow || "/api/coach/capture-window") : (COACH.capture || "/api/coach/capture");
    const opts = { method: "POST" };
    if (hwnd) {
      opts.headers = { "Content-Type": "application/json" };
      opts.body = JSON.stringify({ hwnd });
      coachShot.textContent = "正在读取窗口…";
      coachState.textContent = "正在读取窗口";
    }
    const r = await fetch(url, opts);
    const d = await r.json().catch(() => ({}));
    if (!r.ok || d.ok === false) {
      const msg = d.message || d.skipped || d.detail || d.error || "截图启动失败";
      coachShot.disabled = false;
      coachShot.textContent = "框选截图";
      coachState.textContent = "截图未启动";
      toast(msg, "error");
      return;
    }
    coachCapture.hidden = true;
    if (!hwnd) {
      coachState.textContent = "请拖拽选择区域";
      toast("已打开框选层，拖拽选择聊天区域");
    }
    // 不在这里恢复按钮：等 coach_preview / coach_cancelled 事件。
  } catch (e) {
    coachShot.disabled = false;
    coachShot.textContent = "框选截图";
    coachState.textContent = "截图失败";
    toast("无法打开截图，请检查窗口是否仍存在", "error");
  }
};

coachReselect.onclick = () => { if (coachShot) coachShot.click(); };

coachAnalyze.onclick = async () => {
  if (coachAnalyze.disabled) return;
  coachAnalyze.disabled = true;
  coachAnalyze.textContent = "分析中…";
  startCoachProgress();
  coachState.textContent = "正在识别…";
  try {
    const r = await fetch(COACH.analyze || "/api/coach/analyze-pending", { method: "POST" });
    const d = await r.json().catch(() => ({}));
    if (!r.ok || d.ok === false) {
      coachAnalyze.disabled = false;
      coachAnalyze.textContent = "开始分析";
      stopCoachProgress();
      coachState.textContent = "分析失败";
      toast(d.error || d.detail || "分析失败", "error");
      return;
    }
    coachCapture.hidden = true;
    stopCoachProgress();
    coachRender(d);
  } catch (e) {
    coachAnalyze.disabled = false;
    coachAnalyze.textContent = "开始分析";
    stopCoachProgress();
    coachState.textContent = "分析失败";
    toast("分析请求失败", "error");
  }
};

coachCancel.onclick = async () => {
  clearCoachPreview();
  coachState.textContent = "已取消";
  toast("已取消本次截图");
  try { await fetch(COACH.cancel || "/api/coach/cancel-pending", { method: "POST" }); } catch (_) {}
};

coachSpeak.onclick = async () => {
  const next = !coachAutoSpeak;
  try {
    const r = await fetch(COACH.settings || "/api/coach/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ auto_speak: next }),
    });
    const d = await r.json();
    coachAutoSpeak = !!d.auto_speak;
    coachSpeak.textContent = "自动播报：" + (coachAutoSpeak ? "开" : "关");
  } catch (_) {}
};

coachClear.onclick = async () => {
  coachTranscript.textContent = "";
  coachAdvice.hidden = true;
  try { await fetch(COACH.clear || "/api/coach/clear", { method: "POST" }); } catch (_) {}
};

coachCopy.onclick = async () => {
  try {
    await navigator.clipboard.writeText(coachReply.textContent || "");
    coachCopy.textContent = "已复制";
    setTimeout(() => (coachCopy.textContent = "复制"), 1200);
  } catch (_) { coachCopy.textContent = "复制失败"; }
};

coachPlay.onclick = () => {
  if (!coachAudio) {
    toast("这条结果还没有语音，请先分析一次", "error");
    return;
  }
  const a = new Audio(coachAudio);
  a.play().catch(() => toast("浏览器阻止了音频播放", "error"));
};

fetch(COACH.status || "/api/coach/status")
  .then((r) => r.json())
  .then((st) => coachStatus(st))
  .catch(() => {});
connectCoach();

/* 对后续扩展暴露最小应用接口；换 UI 时可直接复用 */
window.ZLR = {
  config: CFG,
  sendText,
  openWar,
  closeWar,
  newChat: () => newChatBtn.click(),
  refreshStatus,
  tellPet,
  openCoach,
  closeCoach,
};

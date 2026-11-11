/* 小零 Live2D 悬浮助手 — iframe 内部逻辑（不依赖宿主页面） */
const $ = (id) => document.getElementById(id);
const chat = $("chat"), input = $("text"), sendBtn = $("send"), talkBtn = $("talk");
const fileInput = $("file"), hint = $("hint"), micHelp = $("micHelp"), player = $("player");
const dot = $("dot"), statusEl = $("status"), tip = $("tip");
const chipSent = $("chipSent"), chipIntent = $("chipIntent"), chipMs = $("chipMs");

const params = new URLSearchParams(location.search);
const displayMode = params.get("display") === "1";
const apiBase = (params.get("api") || "").replace(/\/$/, "");
const endpoint = (p) => `${apiBase}${p}`;
const assetUrl = (p) => new URL(p, location.href).href;

const clientId = localStorage.getItem("zlr_client") || (() => {
  const id = "c_" + Math.random().toString(36).slice(2, 10);
  localStorage.setItem("zlr_client", id);
  return id;
})();

let busy = false, recorder = null, chunks = [], pressed = false, stream = null;

/* ---------------- chat ---------------- */
function addMsg(role, text, meta) {
  const wrap = document.createElement("div");
  wrap.className = "msg " + role;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  wrap.appendChild(bubble);
  if (meta) {
    const m = document.createElement("div");
    m.className = "meta";
    m.textContent = meta;
    wrap.appendChild(m);
  }
  chat.appendChild(wrap);
  chat.scrollTop = chat.scrollHeight;
  return wrap;
}
function typing() {
  const w = addMsg("bot", "小零在想…");
  w.classList.add("typing");
  return w;
}
function setBusy(v) { busy = v; sendBtn.disabled = v; talkBtn.disabled = v; }
function help(t) { micHelp.textContent = t; micHelp.classList.add("show"); }
function hideHelp() { micHelp.classList.remove("show"); }

function updateEmotion(user, assistant) {
  if (!user) return;
  chipSent.textContent = "你 · " + user.sentiment;
  chipIntent.textContent = "意图 · " + user.intent;
  chipIntent.title = assistant ? "小零回复情绪：" + assistant.sentiment : "";
  applyEmotion(user.sentiment);
}

function resolveAudio(u) {
  if (!u) return null;
  if (/^https?:\/\//.test(u)) return u;
  return `${apiBase}${u}`;
}

function play(url) {
  if (!url) return;
  initAudioGraph();
  if (audioCtx && audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
  player.src = url;
  player.play().then(() => { speaking = true; }).catch(() => {
    const b = document.createElement("button");
    b.className = "replay";
    b.textContent = "▶ 播放语音";
    b.onclick = () => player.play().then(() => { speaking = true; }).catch(() => {});
    chat.appendChild(b);
    chat.scrollTop = chat.scrollHeight;
  });
}

async function sendText() {
  const text = input.value.trim();
  if (!text || busy) return;
  input.value = "";
  addMsg("user", text);
  initAudioGraph();
  if (audioCtx && audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
  setBusy(true);
  const t = typing();
  try {
    const r = await fetch(endpoint("/api/chat"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, client_id: clientId }),
    });
    const d = await r.json();
    t.remove();
    if (!r.ok) throw new Error(d.error || r.statusText);
    addMsg("bot", d.reply, `${d.assistant.sentiment} · ${d.latency_ms} ms`);
    updateEmotion(d.user, d.assistant);
    chipMs.textContent = d.latency_ms + " ms";
    play(resolveAudio(d.audio_url));
  } catch (e) {
    t.remove();
    addMsg("bot", "出错了：" + e.message);
  } finally {
    setBusy(false);
    input.focus();
  }
}

sendBtn.onclick = sendText;
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendText(); }
});

/* ---------------- mic ---------------- */
async function startTalk() {
  if (busy || pressed) return;
  if (!window.isSecureContext) {
    help("麦克风需要 HTTPS 或 localhost；当前页面不是安全上下文。");
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    help("当前浏览器不支持录音，请用 Edge/Chrome，或改用文字/音频上传。");
    return;
  }
  pressed = true;
  hideHelp();
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus" : "audio/webm";
    recorder = new MediaRecorder(stream, { mimeType: mime });
    chunks = [];
    recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = () => uploadVoice(new Blob(chunks, { type: "audio/webm" }));
    recorder.start();
    talkBtn.classList.add("recording");
    talkBtn.textContent = "🔴 正在听…松开结束";
    hint.textContent = "正在录音…";
    if (!pressed) stopTalk();
  } catch (e) {
    pressed = false;
    talkBtn.classList.remove("recording");
    talkBtn.textContent = "🎙 按住说话";
    if (e.name === "NotAllowedError" || e.name === "SecurityError") {
      help("麦克风被拒绝：点地址栏图标 → 麦克风 → 允许；不要在预览 iframe 里按；Windows 隐私里允许麦克风。也可用文字/音频上传。");
    } else if (e.name === "NotFoundError") {
      help("没有找到麦克风，插一个耳麦，或先用文字。");
    } else {
      help("麦克风打不开：" + e.name);
    }
  }
}
function stopTalk() {
  if (!pressed) return;
  pressed = false;
  talkBtn.classList.remove("recording");
  talkBtn.textContent = "🎙 按住说话";
  hint.textContent = "识别中…";
  if (recorder && recorder.state !== "inactive") recorder.stop();
  if (stream) stream.getTracks().forEach((t) => t.stop());
}

async function uploadVoice(blob) {
  if (!blob || blob.size < 1000) { hint.textContent = "太短了，再说一次？"; return; }
  initAudioGraph();
  if (audioCtx && audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
  setBusy(true);
  const t = typing();
  try {
    const fd = new FormData();
    fd.append("audio", blob, "speech.webm");
    fd.append("client_id", clientId);
    const r = await fetch(endpoint("/api/voice_chat"), { method: "POST", body: fd });
    const d = await r.json();
    t.remove();
    if (!r.ok) throw new Error(d.error || r.statusText);
    addMsg("user", d.transcript, "语音");
    addMsg("bot", d.reply, `${d.assistant.sentiment} · ${d.latency_ms} ms`);
    updateEmotion(d.user, d.assistant);
    chipMs.textContent = d.latency_ms + " ms";
    play(resolveAudio(d.audio_url));
  } catch (e) {
    t.remove();
    addMsg("bot", "没听清：" + e.message);
  } finally {
    setBusy(false);
    hint.textContent = "按住说话，松开后自动识别并回答";
  }
}

talkBtn.addEventListener("pointerdown", (e) => {
  e.preventDefault();
  try { talkBtn.setPointerCapture(e.pointerId); } catch (_) {}
  startTalk();
});
talkBtn.addEventListener("pointerup", (e) => { e.preventDefault(); stopTalk(); });
talkBtn.addEventListener("pointercancel", stopTalk);
fileInput.onchange = () => {
  const f = fileInput.files && fileInput.files[0];
  if (f) uploadVoice(f);
  fileInput.value = "";
};

/* ---------------- Live2D ---------------- */
let app = null, model = null, core = null, currentEmotion = "平静";
let emotionTarget = {}, mouth = 0, speaking = false;
let audioCtx = null, analyser = null, sourceNode = null, wave = null;

const EMO = {
  开心: { ParamEyeLSmile: 1, ParamEyeRSmile: 1, ParamEyeLOpen: .9, ParamEyeROpen: .9, ParamBrowLY: .35, ParamBrowRY: .35, ParamBrowLAngle: .15, ParamBrowRAngle: .15, ParamMouthForm: .9, ParamCheek: .7 },
  平静: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamEyeLOpen: 1, ParamEyeROpen: 1, ParamBrowLY: 0, ParamBrowRY: 0, ParamBrowLAngle: 0, ParamBrowRAngle: 0, ParamMouthForm: 0, ParamCheek: 0 },
  生气: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamEyeLOpen: .62, ParamEyeROpen: .62, ParamBrowLY: -.95, ParamBrowRY: -.95, ParamBrowLAngle: -.8, ParamBrowRAngle: -.8, ParamMouthForm: -1, ParamCheek: 0 },
  惊讶: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamEyeLOpen: 1.15, ParamEyeROpen: 1.15, ParamBrowLY: .75, ParamBrowRY: .75, ParamBrowLAngle: 0, ParamBrowRAngle: 0, ParamMouthForm: 0, ParamCheek: 0 },
  难过: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamEyeLOpen: .65, ParamEyeROpen: .65, ParamBrowLY: -.3, ParamBrowRY: -.3, ParamBrowLAngle: -.3, ParamBrowRAngle: -.3, ParamMouthForm: -.85, ParamCheek: 0 },
};

function applyEmotion(name) {
  currentEmotion = EMO[name] ? name : "平静";
  emotionTarget = EMO[currentEmotion];
  if (model) { try { model.motion("Idle"); } catch (_) {} }
}
function setParam(id, v) { try { core.setParameterValueById(id, v); } catch (_) {} }

function tickEmotion() {
  if (!core) return;
  for (const [k, v] of Object.entries(emotionTarget)) setParam(k, v);
  let target = 0;
  if (speaking && analyser && wave) {
    analyser.getByteTimeDomainData(wave);
    let sum = 0;
    for (let i = 0; i < wave.length; i++) { const x = (wave[i] - 128) / 128; sum += x * x; }
    target = Math.min(1, Math.sqrt(sum / wave.length) * 7.5);
  }
  mouth += (target - mouth) * (target > mouth ? .55 : .3);
  setParam("ParamMouthOpenY", mouth);
  setParam("ParamMouthForm", (emotionTarget.ParamMouthForm || 0) * (1 - mouth * .35));
}

async function initLive2D() {
  const stage = $("stage"), canvas = $("live2d");
  try {
    app = new PIXI.Application({
      view: canvas, resizeTo: stage, backgroundAlpha: 0, antialias: true,
      autoDensity: true, resolution: Math.min(window.devicePixelRatio || 1, 2),
    });
    model = await PIXI.live2d.Live2DModel.from(assetUrl("assets/live2d/Hiyori/Hiyori.model3.json"), { autoInteract: true });
    app.stage.addChild(model);
    core = model.internalModel.coreModel;
    const fit = () => {
      const w = app.screen.width, h = app.screen.height;
      model.anchor.set(.5, .5);
      const s = Math.min(w / model.width, h / model.height) * 1.0;
      model.scale.set(s);
      model.x = w / 2;
      model.y = h / 2 + h * .02;
    };
    fit();
    window.addEventListener("resize", () => setTimeout(fit, 80));
    app.ticker.add(tickEmotion, null, -25);
    applyEmotion("平静");
    tip.textContent = "右键模型收起 · 说话时口型同步";
  } catch (e) {
    console.error(e);
    tip.textContent = "模型加载失败：" + e.message;
  }
}

function initAudioGraph() {
  if (sourceNode) return;
  try {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    sourceNode = audioCtx.createMediaElementSource(player);
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 1024;
    wave = new Uint8Array(analyser.fftSize);
    sourceNode.connect(analyser);
    analyser.connect(audioCtx.destination);
  } catch (e) { console.warn(e); }
}
player.addEventListener("play", () => {
  speaking = true;
  if (audioCtx && audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
});
player.addEventListener("ended", () => { speaking = false; });
player.addEventListener("pause", () => { speaking = false; });

/* ---------------- collapse ---------------- */
function collapse() {
  parent.postMessage({ source: "live2d-assistant", type: "collapse" }, "*");
}
$("collapse").onclick = collapse;
const ctxMenu = $("ctxMenu");
$("stage").addEventListener("contextmenu", (e) => {
  e.preventDefault();
  const x = Math.min(e.clientX, window.innerWidth - 126);
  const y = Math.min(e.clientY, window.innerHeight - 48);
  ctxMenu.style.left = Math.max(6, x) + "px";
  ctxMenu.style.top = Math.max(6, y) + "px";
  ctxMenu.style.display = "block";
});
$("ctxCollapse").onclick = collapse;
document.addEventListener("pointerdown", (e) => {
  if (!ctxMenu.contains(e.target)) ctxMenu.style.display = "none";
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") collapse();
});

/* ---------------- QQ display mode ---------------- */
function connectDisplayWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws/display`);
  ws.onopen = () => {
    statusEl.textContent = "QQ 已连接";
    dot.classList.add("ok");
  };
  ws.onmessage = (e) => {
    let d;
    try { d = JSON.parse(e.data); } catch (_) { return; }
    if (d.type !== "qq_message") return;
    addMsg("user", d.text, `QQ · ${d.user || ""}`);
    addMsg("bot", d.reply, `${d.assistant?.sentiment || ""} · ${d.latency_ms} ms`);
    updateEmotion(d.user_emotion, d.assistant);
    chipMs.textContent = `${d.latency_ms} ms`;
    play(resolveAudio(d.audio_url));
  };
  ws.onclose = () => {
    statusEl.textContent = "QQ 重连中";
    dot.classList.remove("ok");
    setTimeout(connectDisplayWS, 2000);
  };
  ws.onerror = () => { try { ws.close(); } catch (_) {} };
}

/* ---------------- boot ---------------- */
initLive2D();
if (displayMode) {
  document.body.classList.add("display-mode");
  connectDisplayWS();
}
parent.postMessage({ source: "live2d-assistant", type: "ready" }, "*");
fetch(endpoint("/health")).then((r) => r.json()).then(() => {
  statusEl.textContent = "在线";
  dot.classList.add("ok");
}).catch(() => { statusEl.textContent = "离线"; });

if (window.self !== window.top) {
  // 宿主 iframe 必须带 allow="microphone"，否则浏览器会拒绝录音。
  // 具体错误在 getUserMedia 的 catch 里提示。
}

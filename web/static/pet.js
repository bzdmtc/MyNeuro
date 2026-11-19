/* 桌面桌宠：Live2D + 眼球/头部追踪 + 语音口型 + 事件轮询 */
const $ = (id) => document.getElementById(id);
const stage = $("stage"), canvas = $("live2d"), player = $("player");

const MODEL_URL = "/assistant/assets/live2d/Hiyori/Hiyori.model3.json";
const EMO = {
  开心: { ParamEyeLSmile: 1, ParamEyeRSmile: 1, ParamEyeLOpen: .9, ParamEyeROpen: .9, ParamBrowLY: .35, ParamBrowRY: .35, ParamBrowLAngle: .15, ParamBrowRAngle: .15, ParamMouthForm: .9, ParamCheek: .7 },
  平静: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamEyeLOpen: 1, ParamEyeROpen: 1, ParamBrowLY: 0, ParamBrowRY: 0, ParamBrowLAngle: 0, ParamBrowRAngle: 0, ParamMouthForm: 0, ParamCheek: 0 },
  生气: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamEyeLOpen: .62, ParamEyeROpen: .62, ParamBrowLY: -.95, ParamBrowRY: -.95, ParamBrowLAngle: -.8, ParamBrowRAngle: -.8, ParamMouthForm: -1, ParamCheek: 0 },
  惊讶: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamEyeLOpen: 1.15, ParamEyeROpen: 1.15, ParamBrowLY: .75, ParamBrowRY: .75, ParamBrowLAngle: 0, ParamBrowRAngle: 0, ParamMouthForm: 0, ParamCheek: 0 },
  难过: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamEyeLOpen: .65, ParamEyeROpen: .65, ParamBrowLY: -.3, ParamBrowRY: -.3, ParamBrowLAngle: -.3, ParamBrowRAngle: -.3, ParamMouthForm: -.85, ParamCheek: 0 },
};
const ACTION = {
  nod: ["TapBody", 0],
  smile: ["Idle", 1],
  surprise: ["TapBody", 0],
  serious: ["Idle", 6],
  sad: ["Idle", 4],
};

let app = null, model = null, core = null;
let emotionTarget = EMO["平静"];
let gaze = { x: 0, y: 0 };
let petCfg = { scale: 1, eye_tracking: true, eye_sensitivity: 1 };
let lastCommand = 0;
let fitFn = null;
let mouth = 0, speaking = false;
let hitBox = null;
let audioCtx = null, analyser = null, sourceNode = null, wave = null;

function setParam(id, v) {
  try { core.setParameterValueById(id, v); } catch (_) {}
}
function applyEmotion(name) {
  emotionTarget = EMO[name] || EMO["平静"];
}
function playAction(name) {
  if (!model) return;
  const [group, index] = ACTION[name] || ACTION.nod;
  try { model.motion(group, index); } catch (_) {}
}

function tick() {
  if (!core) return;
  for (const [k, v] of Object.entries(emotionTarget)) setParam(k, v);
  // 眼球/头部跟随鼠标
  setParam("ParamAngleX", gaze.x * 45);
  setParam("ParamAngleY", -gaze.y * 30);
  setParam("ParamBodyAngleX", gaze.x * 10);
  setParam("ParamEyeBallX", gaze.x);
  setParam("ParamEyeBallY", -gaze.y);

  let target = 0;
  if (speaking && analyser && wave) {
    analyser.getByteTimeDomainData(wave);
    let sum = 0;
    for (let i = 0; i < wave.length; i++) {
      const x = (wave[i] - 128) / 128;
      sum += x * x;
    }
    target = Math.min(1, Math.sqrt(sum / wave.length) * 7.5);
  }
  mouth += (target - mouth) * (target > mouth ? .55 : .3);
  setParam("ParamMouthOpenY", mouth);
  setParam("ParamMouthForm", (emotionTarget.ParamMouthForm || 0) * (1 - mouth * .35));
}

async function initLive2D() {
  try {
    app = new PIXI.Application({
      view: canvas,
      resizeTo: stage,
      backgroundAlpha: 0,
      antialias: true,
      autoDensity: true,
      resolution: Math.min(window.devicePixelRatio || 1, 2),
    });
    model = await PIXI.live2d.Live2DModel.from(MODEL_URL, { autoInteract: false });
    app.stage.addChild(model);
    core = model.internalModel.coreModel;
    const fit = () => {
      const w = app.screen.width, h = app.screen.height;
      model.anchor.set(0.5, 0.5);
      // model.width 会随 scale 变化，先换算回 1x 基准尺寸，避免重复 fit 时越缩越小/越放越大
      const baseW = model.width / Math.max(0.0001, model.scale.x);
      const baseH = model.height / Math.max(0.0001, model.scale.y);
      const s = Math.min(w / baseW, h / baseH) * 1.02 * (petCfg.scale || 1);
      model.scale.set(s);
      model.x = w / 2;
      model.y = h / 2 + h * 0.03;
    };
    fitFn = fit;
    fit();
    computeHitBox();
    window.addEventListener("resize", () => setTimeout(() => { fit(); computeHitBox(); }, 80));
    app.ticker.add(tick, null, -25);
    setHint("");
  } catch (e) {
    console.error(e);
    setHint("模型加载失败：" + e.message);
  }
}

function computeHitBox() {
  if (!model) return;
  // 人物大致居中：用模型包围盒的中间 62% 宽 / 96% 高作为可拖动区域
  const b = model.getBounds();
  const W = app.screen.width, H = app.screen.height;
  const w = Math.min(b.width * 0.40, W * 0.55);
  const h = Math.min(b.height * 0.90, H * 0.95);
  const x = Math.max(0, (W - w) / 2);
  const y = Math.max(0, (H - h) / 2);
  hitBox = { x, y, w, h };
  window.__hitBox = hitBox;
  if (window.petHost && window.petHost.setHitBox) window.petHost.setHitBox(hitBox);
  // 不裁剪窗口（避免 edge 被切）；只在拖动命中时用这个盒子
}

function insideHitBox(x, y) {
  if (!hitBox) return true;
  const pad = 6;
  return x >= hitBox.x - pad && x <= hitBox.x + hitBox.w + pad &&
         y >= hitBox.y - pad && y <= hitBox.y + hitBox.h + pad;
}

function setHint(t) {
  const el = $("hint");
  if (el) el.textContent = t || "右键收起 · 拖动移动";
}

/* ---------------- 音频 / 口型 ---------------- */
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
function playAudio(url) {
  if (!url) return;
  initAudioGraph();
  if (audioCtx && audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
  player.src = url;
  player.play().catch((e) => console.warn("audio blocked", e));
}
player.addEventListener("play", () => { speaking = true; });
player.addEventListener("ended", () => { speaking = false; });
player.addEventListener("pause", () => { speaking = false; });

/* ---------------- 拖动 / 收起 ---------------- */
let pressed = false, moved = false, pressAt = null;

stage.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  const rect = canvas.getBoundingClientRect();
  if (!insideHitBox(e.clientX - rect.left, e.clientY - rect.top)) return;
  pressed = true; moved = false;
  document.body.classList.add("dragging");
  pressAt = { x: e.screenX, y: e.screenY };
  if (window.petHost) window.petHost.dragStart();
  try { stage.setPointerCapture(e.pointerId); } catch (_) {}
});
stage.addEventListener("pointermove", (e) => {
  if (!pressed && hitBox) {
    const r = canvas.getBoundingClientRect();
    stage.style.cursor = insideHitBox(e.clientX - r.left, e.clientY - r.top) ? "grab" : "default";
  }
  if (!pressed) return;
  if (Math.abs(e.screenX - pressAt.x) + Math.abs(e.screenY - pressAt.y) > 5) moved = true;
  if (window.petHost) window.petHost.dragMove();
});
stage.addEventListener("pointerup", (e) => {
  if (!pressed) return;
  pressed = false;
  if (window.petHost) window.petHost.dragEnd();
  document.body.classList.remove("dragging");
  try { stage.releasePointerCapture(e.pointerId); } catch (_) {}
  if (!moved) {
    // 点一下：做个动作，并随机换个表情
    const names = Object.keys(EMO);
    const name = names[Math.floor(Math.random() * names.length)];
    applyEmotion(name);
    playAction(["nod", "smile", "surprise"][Math.floor(Math.random() * 3)]);
  }
});
stage.addEventListener("pointercancel", () => { pressed = false; document.body.classList.remove("dragging"); if (window.petHost) window.petHost.dragEnd(); });
document.addEventListener("pointerup", () => {
  if (!pressed) return;
  pressed = false;
  if (window.petHost) window.petHost.dragEnd();
});
window.addEventListener("blur", () => {
  if (!pressed) return;
  pressed = false;
  if (window.petHost) window.petHost.dragEnd();
});

document.addEventListener("contextmenu", (e) => {
  e.preventDefault();
  if (window.petHost && window.petHost.openSettings) window.petHost.openSettings();
  else window.open("/pet-settings", "zlr-pet-settings", "width=380,height=680");
});

async function pollPetConfig() {
  try {
    const r = await fetch("/api/pet/config", { cache: "no-store" });
    if (!r.ok) return;
    const c = await r.json();
    petCfg = Object.assign({}, petCfg, c);
    window.__petCfg = petCfg;
    if (c.command_seq && c.command_seq !== lastCommand) {
      lastCommand = c.command_seq;
      const action = c.command;
      if (action === "collapse" && window.petHost) window.petHost.collapse();
      fetch("/api/pet/command/ack", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ seq: c.command_seq }),
      }).catch(() => {});
      if (action === "reload") location.reload();
    }
    if (fitFn) { fitFn(); computeHitBox(); }
  } catch (_) {}
}

/* ---------------- 宿主消息 ---------------- */
if (window.petHost) {
  window.petHost.onCursor((p) => {
    const cx = p.left + p.width / 2;
    const cy = p.top + p.height / 2;
    gaze.x = Math.max(-1, Math.min(1, (p.x - cx) / (p.width / 2)));
    gaze.y = Math.max(-1, Math.min(1, (p.y - cy) / (p.height / 2)));
  });
}

/* ---------------- 事件轮询：浏览器说给桌宠听 ---------------- */
let lastId = 0;
let booted = false;

async function poll() {
  try {
    const r = await fetch(`/api/pet/events?after=${lastId}`, { cache: "no-store" });
    const d = await r.json();
    if (!booted) {
      lastId = d.last || 0;
      booted = true;
      return;
    }
    const events = d.events || [];
    for (const ev of events) {
      if (ev.sentiment) applyEmotion(ev.sentiment);
      if (ev.action) playAction(ev.action);
      if (ev.audio_url) playAudio(ev.audio_url);
      lastId = ev.id;
    }
    if (events.length) lastId = events[events.length - 1].id;
  } catch (_) {
    /* 后端未启动时静默重试 */
  }
}

window.__petVersion = 'v6';
initLive2D();
poll();
pollPetConfig();
setInterval(pollPetConfig, 5000);
setInterval(poll, 800);

// 调试用：查看当前凝视/口型/音频状态（不影响正常逻辑）
window.__petState = () => ({
  gaze: { ...gaze },
  angleX: core ? core.getParameterValueById("ParamAngleX") : null,
  mouth: core ? core.getParameterValueById("ParamMouthOpenY") : null,
  src: player.src,
  speaking,
});

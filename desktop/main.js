/**
 * MyNeuro 桌宠（Electron）
 * - 透明、无边框、置顶、不在任务栏
 * - 拖动移动；右键收起成小球；小球点击展开
 * - 主进程每 60ms 把全局鼠标位置发给渲染进程，用于眼球/头部追踪
 */
const { app, BrowserWindow, ipcMain, screen, Menu, Tray, nativeImage } = require("electron");

// 兼容模式：显卡驱动冲突/透明窗口异常时用软件渲染
if (process.env.PET_SAFE_GPU === "1") app.disableHardwareAcceleration();
const path = require("path");
const fs = require("fs");

const WEB = "http://127.0.0.1:11040";
const PET_W = 300;
const PET_H = 420;
const BALL = 76;
const OPAQUE = process.env.PET_OPAQUE === "1";

let petWin = null;
let ballWin = null;
let settingsWin = null;
let tray = null;
let dragOffset = null;
let ballDragOffset = null;
let pos = {};
let petHitBox = null;
let petMouseInside = true;
let petDragging = false;

const posFile = () => path.join(app.getPath("userData"), "pet-pos.json");
function loadPos() {
  try { return JSON.parse(fs.readFileSync(posFile(), "utf8")); } catch (_) { return {}; }
}
function savePos() {
  try { fs.writeFileSync(posFile(), JSON.stringify(pos)); } catch (_) {}
}

function clampToScreen(x, y, w, h) {
  const d = screen.getDisplayNearestPoint({ x, y });
  const wa = d.workArea;
  return {
    x: Math.max(wa.x, Math.min(wa.x + wa.width - w, Math.round(x))),
    y: Math.max(wa.y, Math.min(wa.y + wa.height - h, Math.round(y))),
  };
}

function hardenWindow(win) {
  // 禁止把窗口导航到 avatar.png 之类的资源页（图片原生拖拽/误点都会触发）
  win.webContents.on("will-navigate", (e, url) => {
    if (!url.startsWith(WEB)) e.preventDefault();
  });
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
}


function circleRects(size) {
  const rects = [];
  const r = size / 2;
  for (let y = 0; y < size; y++) {
    const dy = y + 0.5 - r;
    const half = Math.sqrt(Math.max(0, r * r - dy * dy));
    const x = Math.round(r - half);
    const w = Math.max(1, Math.round(half * 2));
    rects.push({ x, y, width: w, height: 1 });
  }
  return rects;
}

function applyBallShape() {
  if (!ballWin) return;
  try { ballWin.setShape(circleRects(BALL)); } catch (e) { console.warn("setShape ball failed", e); }
}

function loadWithRetry(win, url) {
  hardenWindow(win);
  win.loadURL(url).catch(() => {});
  win.webContents.on("did-fail-load", () => {
    setTimeout(() => { if (!win.isDestroyed()) win.loadURL(url).catch(() => {}); }, 2500);
  });
}

function createPet() {
  const b = pos.x != null ? clampToScreen(pos.x, pos.y, PET_W, PET_H)
    : (() => {
        const wa = screen.getPrimaryDisplay().workArea;
        return clampToScreen(wa.x + wa.width - PET_W - 40, wa.y + wa.height - PET_H - 40, PET_W, PET_H);
      })();
  petWin = new BrowserWindow({
    x: b.x, y: b.y, width: PET_W, height: PET_H,
    frame: false, transparent: !OPAQUE, resizable: false, maximizable: false,
    minimizable: false, fullscreenable: false, hasShadow: false,
    alwaysOnTop: true, skipTaskbar: true, show: false,
    backgroundColor: OPAQUE ? "#20242c" : "#00000000",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      backgroundThrottling: false,
      autoplayPolicy: "no-user-gesture-required",
    },
  });
  petWin.setAlwaysOnTop(true, "screen-saver");
  petWin.setIgnoreMouseEvents(false);
  loadWithRetry(petWin, WEB + "/static/pet.html?v=10");
  petWin.once("ready-to-show", () => { petWin.show(); petWin.focus(); });
  petWin.on("closed", () => { petWin = null; });
}

function createBall() {
  ballWin = new BrowserWindow({
    width: BALL, height: BALL, frame: false, transparent: true, resizable: false,
    hasShadow: false, alwaysOnTop: true, skipTaskbar: true, show: false,
    backgroundColor: OPAQUE ? "#20242c" : "#00000000",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      backgroundThrottling: false,
      autoplayPolicy: "no-user-gesture-required",
    },
  });
  ballWin.setAlwaysOnTop(true, "screen-saver");
  loadWithRetry(ballWin, WEB + "/static/ball.html?v=5");
  applyBallShape();
  ballWin.on("closed", () => { ballWin = null; });
}

function collapseToBall() {
  if (!petWin || !ballWin) return;
  const b = petWin.getBounds();
  pos = { x: b.x, y: b.y };
  savePos();
  const p = clampToScreen(b.x + b.width - BALL, b.y + b.height - BALL, BALL, BALL);
  ballWin.setBounds({ x: p.x, y: p.y, width: BALL, height: BALL });
  petWin.hide();
  ballWin.show();
  ballWin.setAlwaysOnTop(true, "screen-saver");
}

function expandPet() {
  if (!petWin || !ballWin) return;
  const b = ballWin.getBounds();
  const p = clampToScreen(b.x - PET_W + BALL, b.y - PET_H + BALL, PET_W, PET_H);
  petWin.setBounds({ x: p.x, y: p.y, width: PET_W, height: PET_H });
  pos = { x: p.x, y: p.y };
  savePos();
  ballWin.hide();
  petWin.show(); petWin.focus();
}

function bindIpc() {
  // 拖动由主进程跟随鼠标实现：窗口移动后渲染进程可能丢失 pointer capture，
  // 只靠 renderer 的 pointermove 会只动一下。
  let petTimer = null;
  let ballTimer = null;

  function startFollow(kind) {
    const win = kind === "pet" ? petWin : ballWin;
    if (!win) return;
    const w = kind === "pet" ? PET_W : BALL;
    const h = kind === "pet" ? PET_H : BALL;
    const c = screen.getCursorScreenPoint();
    const b = win.getBounds();
    const offset = { x: c.x - b.x, y: c.y - b.y };
    const move = () => {
      if (!win || win.isDestroyed()) return;
      const p = screen.getCursorScreenPoint();
      const target = clampToScreen(p.x - offset.x, p.y - offset.y, w, h);
      win.setBounds({ x: target.x, y: target.y, width: w, height: h });
      if (kind === "pet") pos = target;
    };
    const timer = setInterval(move, 16);
    if (kind === "pet") petTimer = timer; else ballTimer = timer;
  }

  function stopFollow(kind) {
    if (kind === "pet" && petTimer) { clearInterval(petTimer); petTimer = null; }
    if (kind === "ball" && ballTimer) { clearInterval(ballTimer); ballTimer = null; }
    if (kind === "pet" && pos) savePos();
  }

  ipcMain.on("pet:drag-start", () => { petDragging = true; try { petWin.setIgnoreMouseEvents(false); } catch (_) {} startFollow("pet"); });
  ipcMain.on("pet:drag-move", () => {});
  ipcMain.on("pet:drag-end", () => { petDragging = false; stopFollow("pet"); });
  ipcMain.on("pet:collapse", collapseToBall);
  ipcMain.on("pet:settings-open", () => {
    if (settingsWin && !settingsWin.isDestroyed()) {
      settingsWin.show();
      settingsWin.focus();
      return;
    }
    settingsWin = new BrowserWindow({
      width: 380, height: 680, minWidth: 340, minHeight: 520,
      title: "小零设置", alwaysOnTop: true, skipTaskbar: false,
      autoHideMenuBar: true,
      webPreferences: { contextIsolation: true, nodeIntegration: false },
    });
    settingsWin.setMenuBarVisibility(false);
    settingsWin.loadURL(WEB + "/pet-settings").catch(() => {});
    settingsWin.on("closed", () => { settingsWin = null; });
  });
  ipcMain.on("pet:hitbox", (_e, rect) => { petHitBox = rect; });
  ipcMain.on("pet:shape", (_e, rect) => {
    if (!petWin || !rect) return;
    try {
      petWin.setShape([{ x: Math.round(rect.x), y: Math.round(rect.y), width: Math.max(1, Math.round(rect.w)), height: Math.max(1, Math.round(rect.h)) }]);
    } catch (err) { console.warn("setShape pet failed", err); }
  });

  ipcMain.on("ball:drag-start", () => startFollow("ball"));
  ipcMain.on("ball:drag-move", () => {});
  ipcMain.on("ball:drag-end", () => stopFollow("ball"));
  ipcMain.on("ball:expand", expandPet);
  ipcMain.on("ball:menu", () => {
    Menu.buildFromTemplate([
      { label: "展开小零", click: expandPet },
      { type: "separator" },
      { label: "退出", click: () => app.quit() },
    ]).popup({ window: ballWin });
  });
  ipcMain.on("app:quit", () => app.quit());
}

function createTray() {
  try {
    const img = nativeImage.createFromPath(path.join(__dirname, "..", "assistant", "assets", "avatar.png")).resize({ width: 20, height: 20 });
    tray = new Tray(img);
    tray.setToolTip("小零桌宠");
    tray.setContextMenu(Menu.buildFromTemplate([
      { label: "显示小零", click: () => { if (petWin) { expandPet(); petWin.show(); petWin.focus(); } } },
      { label: "收起成小球", click: collapseToBall },
      { type: "separator" },
      { label: "退出", click: () => app.quit() },
    ]));
  } catch (_) {}
}

app.whenReady().then(() => {
  pos = loadPos();
  bindIpc();
  createPet();
  createBall();
  createTray();

  setInterval(() => {
    if (!petWin || petWin.isDestroyed() || !petWin.isVisible()) return;
    const c = screen.getCursorScreenPoint();
    const b = petWin.getBounds();
    petWin.webContents.send("cursor", { x: c.x, y: c.y, left: b.x, top: b.y, width: b.width, height: b.height });
    if (petHitBox && !petDragging) {
      const rx = c.x - b.x, ry = c.y - b.y;
      const inside = rx >= petHitBox.x && rx <= petHitBox.x + petHitBox.w &&
                     ry >= petHitBox.y && ry <= petHitBox.y + petHitBox.h;
      if (inside !== petMouseInside) {
        petMouseInside = inside;
        try { petWin.setIgnoreMouseEvents(!inside, { forward: true }); } catch (_) {}
      }
    }
  }, 60);
});

app.on("window-all-closed", (e) => {
  // 桌宠常驻：窗口隐藏不退出
});
app.on("before-quit", () => { if (petWin) savePos(); });

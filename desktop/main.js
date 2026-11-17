/**
 * MyNeuro 桌宠（Electron）
 * - 透明、无边框、置顶、不在任务栏
 * - 拖动移动；右键收起成小球；小球点击展开
 * - 主进程每 60ms 把全局鼠标位置发给渲染进程，用于眼球/头部追踪
 */
const { app, BrowserWindow, ipcMain, screen, Menu, Tray, nativeImage } = require("electron");
const path = require("path");
const fs = require("fs");

const WEB = "http://127.0.0.1:11040";
const PET_W = 300;
const PET_H = 420;
const BALL = 76;
const OPAQUE = process.env.PET_OPAQUE === "1";

let petWin = null;
let ballWin = null;
let tray = null;
let dragOffset = null;
let ballDragOffset = null;
let pos = {};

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

function loadWithRetry(win, url) {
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
  loadWithRetry(petWin, WEB + "/static/pet.html");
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
  loadWithRetry(ballWin, WEB + "/static/ball.html");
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
  ipcMain.on("pet:drag-start", () => {
    const c = screen.getCursorScreenPoint();
    const b = petWin.getBounds();
    dragOffset = { x: c.x - b.x, y: c.y - b.y };
  });
  ipcMain.on("pet:drag-move", () => {
    if (!dragOffset || !petWin) return;
    const c = screen.getCursorScreenPoint();
    const p = clampToScreen(c.x - dragOffset.x, c.y - dragOffset.y, PET_W, PET_H);
    petWin.setBounds({ x: p.x, y: p.y, width: PET_W, height: PET_H });
    pos = p;
  });
  ipcMain.on("pet:drag-end", () => {
    dragOffset = null;
    if (pos) savePos();
  });
  ipcMain.on("pet:collapse", collapseToBall);

  ipcMain.on("ball:drag-start", () => {
    const c = screen.getCursorScreenPoint();
    const b = ballWin.getBounds();
    ballDragOffset = { x: c.x - b.x, y: c.y - b.y };
  });
  ipcMain.on("ball:drag-move", () => {
    if (!ballDragOffset || !ballWin) return;
    const c = screen.getCursorScreenPoint();
    const p = clampToScreen(c.x - ballDragOffset.x, c.y - ballDragOffset.y, BALL, BALL);
    ballWin.setBounds({ x: p.x, y: p.y, width: BALL, height: BALL });
  });
  ipcMain.on("ball:drag-end", () => { ballDragOffset = null; });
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
  }, 60);
});

app.on("window-all-closed", (e) => {
  // 桌宠常驻：窗口隐藏不退出
});
app.on("before-quit", () => { if (petWin) savePos(); });

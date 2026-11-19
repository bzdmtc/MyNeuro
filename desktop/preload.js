const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("petHost", {
  dragStart: () => ipcRenderer.send("pet:drag-start"),
  dragMove: () => ipcRenderer.send("pet:drag-move"),
  dragEnd: () => ipcRenderer.send("pet:drag-end"),
  collapse: () => ipcRenderer.send("pet:collapse"),
  openSettings: () => ipcRenderer.send("pet:settings-open"),
  setShape: (rect) => ipcRenderer.send("pet:shape", rect),
  setHitBox: (rect) => ipcRenderer.send("pet:hitbox", rect),

  ballDragStart: () => ipcRenderer.send("ball:drag-start"),
  ballDragMove: () => ipcRenderer.send("ball:drag-move"),
  ballDragEnd: () => ipcRenderer.send("ball:drag-end"),
  ballExpand: () => ipcRenderer.send("ball:expand"),
  ballMenu: () => ipcRenderer.send("ball:menu"),

  onCursor: (cb) => ipcRenderer.on("cursor", (_e, p) => cb(p)),
  quit: () => ipcRenderer.send("app:quit"),
});

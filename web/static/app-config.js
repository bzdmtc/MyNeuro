/**
 * 前端配置（改 UI / 换接口优先改这里，不要把地址和文案写死在逻辑里）
 *
 * 约定：
 * - api.*      ：后端接口路径；换部署只改这里
 * - storage.*  ：localStorage 键名
 * - actions.*  ：情绪 → 桌宠动作
 * - suggestions/relations：欢迎页与军师表单的选项，改 UI 只动数组
 * - polling.*  ：轮询间隔
 * - features.* ：功能开关（关掉按钮/入口）
 */
window.ZLR_CONFIG = {
  api: {
    chat: "/api/chat",
    voice: "/api/voice_chat",
    analyze: "/api/analyze",
    status: "/api/status",
    petSay: "/api/pet/say",
  },
  coach: {
    capture: "/api/coach/capture",
    captureWindow: "/api/coach/capture-window",
    sources: "/api/coach/sources",
    watchStart: "/api/coach/watch/start",
    watchStop: "/api/coach/watch/stop",
    analyze: "/api/coach/analyze-pending",
    cancel: "/api/coach/cancel-pending",
    status: "/api/coach/status",
    settings: "/api/coach/settings",
    clear: "/api/coach/clear",
    ws: "/ws/coach",
  },
  storage: {
    chats: "zlr_chats_v2",
    current: "zlr_current_chat",
    client: "zlr_client",
  },
  actions: {
    开心: "smile",
    惊讶: "surprise",
    生气: "serious",
    难过: "sad",
    平静: "nod",
  },
  suggestions: [
    { text: "今天有点累，陪我聊聊" },
    { text: "夸夸我，给我点能量" },
    { text: "帮我想个直播开场白" },
  ],
  relations: ["暧昧对象", "恋人", "朋友", "同事", "家人", "陌生人"],
  defaultRelation: "暧昧对象",
  polling: {
    status: 8000,
  },
  features: {
    pet: true,
    war: true,
  },
};



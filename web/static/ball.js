/* 小球：拖动 / 点击展开 / 右键菜单 */
const ball = document.getElementById("ball");
let pressed = false, moved = false, at = null;

ball.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  pressed = true;
  moved = false;
  at = { x: e.screenX, y: e.screenY };
  if (window.petHost) window.petHost.ballDragStart();
  try { ball.setPointerCapture(e.pointerId); } catch (_) {}
});
ball.addEventListener("pointermove", (e) => {
  if (!pressed) return;
  if (Math.abs(e.screenX - at.x) + Math.abs(e.screenY - at.y) > 4) moved = true;
  if (window.petHost) window.petHost.ballDragMove();
});
ball.addEventListener("pointerup", (e) => {
  if (!pressed) return;
  pressed = false;
  if (window.petHost) window.petHost.ballDragEnd();
  try { ball.releasePointerCapture(e.pointerId); } catch (_) {}
  if (!moved && window.petHost) window.petHost.ballExpand();
});
ball.addEventListener("pointercancel", () => {
  pressed = false;
  if (window.petHost) window.petHost.ballDragEnd();
});
ball.addEventListener("contextmenu", (e) => {
  e.preventDefault();
  if (window.petHost) window.petHost.ballMenu();
});

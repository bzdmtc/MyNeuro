"""QQ official bot over WebSocket (no public callback/tunnel needed).

Listens for group @ messages, forwards text to the local Agent (web /qq/mock),
and replies in the group. Requires QQ_APP_ID / QQ_CLIENT_SECRET.

Run:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe course\\services\\qq_ws_service\\bot.py
"""
from __future__ import annotations

import os

import botpy
import requests
from botpy.message import C2CMessage, GroupMessage

WEB = os.environ.get("ZLR_WEB", "http://127.0.0.1:11040").rstrip("/")
APP_ID = os.environ.get("QQ_APP_ID", "").strip()
SECRET = os.environ.get("QQ_CLIENT_SECRET", "").strip()


class Client(botpy.Client):
    async def on_ready(self):
        print(f"qq ws ready: {self.robot.name}", flush=True)

    async def _handle(self, text: str, user: str) -> str:
        text = (text or "").strip()
        if not text:
            return ""
        try:
            r = requests.post(
                f"{WEB}/qq/mock",
                json={"text": text, "user": user or "群友"},
                timeout=120,
            )
            r.raise_for_status()
            return (r.json().get("reply") or "").strip()
        except Exception as exc:  # noqa: BLE001
            print(f"agent call failed: {str(exc)[:160]}", flush=True)
            return "我这会儿有点卡，稍后再和我说一次吧。"

    async def on_group_at_message_create(self, message: GroupMessage):
        author = getattr(message.author, "member_openid", "") or "群友"
        reply = await self._handle(message.content, author)
        if reply:
            await message.reply(content=reply[:1800])

    async def on_c2c_message_create(self, message: C2CMessage):
        author = getattr(message.author, "user_openid", "") or "QQ用户"
        reply = await self._handle(message.content, author)
        if reply:
            await message.reply(content=reply[:1800])


def main() -> None:
    if not APP_ID or not SECRET:
        raise SystemExit("QQ_APP_ID / QQ_CLIENT_SECRET not configured")
    intents = botpy.Intents(public_messages=True)
    client = Client(intents=intents)
    client.run(appid=APP_ID, secret=SECRET)


if __name__ == "__main__":
    main()

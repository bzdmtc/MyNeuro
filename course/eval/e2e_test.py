"""End-to-end smoke test: inject one wav as if the VAD fired.

Runs the real bot (ASR -> mock LLM -> TTS -> speaker/Live2D) for ~20 s.
Usage:
    python e2e_test.py [wav_path]
"""
from __future__ import annotations

import asyncio
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ZerolanLiveRobot"))

from bot import ZerolanLiveRobot  # noqa: E402
from common.io.file_type import AudioFileType  # noqa: E402
from event.event_data import DeviceMicrophoneVADEvent  # noqa: E402
from event.event_emitter import emitter  # noqa: E402

WAV = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "asr_clips" / "001.wav"


def inject() -> None:
    time.sleep(8)
    speech = WAV.read_bytes()
    print(f"[inject] {WAV} {len(speech)} bytes")
    emitter.emit(
        DeviceMicrophoneVADEvent(
            speech=speech,
            audio_type=AudioFileType.WAV,
            channels=1,
            sample_rate=16000,
        )
    )


async def main() -> None:
    robot = ZerolanLiveRobot()
    threading.Thread(target=inject, daemon=True).start()
    try:
        await asyncio.wait_for(robot.start(), timeout=22)
    except asyncio.TimeoutError:
        print("[e2e] timeout, stopping")
    finally:
        try:
            await robot.stop()
        except Exception as exc:  # noqa: BLE001
            print(f"[e2e] stop error: {exc}")
        print("[e2e] done")


if __name__ == "__main__":
    asyncio.run(main())

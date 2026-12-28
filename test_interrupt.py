"""Provider cancellation test. Never calls an outside API."""

import asyncio
from aiohttp.test_utils import TestClient, TestServer
from app import create


async def test():
    started = asyncio.Event()
    stopped = asyncio.Event()
    seen = []

    async def slow(turn, history):
        seen.append(turn)
        if turn == "first":
            started.set()
            try:
                await asyncio.sleep(10)
            finally:
                stopped.set()
        return turn

    async with TestClient(
        TestServer(create("https://example.invalid", lambda *_: True, slow))
    ) as c:
        async with c.ws_connect("/relay") as w:
            await w.send_json({"type": "setup"})
            await w.send_json({"type": "prompt", "voicePrompt": "Yes."})
            await w.receive_json(timeout=2)
            await w.send_json(
                {"type": "prompt", "voicePrompt": "partial", "last": False}
            )
            await w.send_json({"type": "prompt", "voicePrompt": "first", "last": True})
            await asyncio.wait_for(started.wait(), 2)
            await w.send_json({"type": "interrupt"})
            await asyncio.wait_for(stopped.wait(), 2)
            await w.send_json({"type": "prompt", "voicePrompt": "second", "last": True})
            assert (await w.receive_json(timeout=2))["token"] == "second"
            assert seen == ["first", "second"]
    print(
        "PASS — partial speech ignored, interrupted provider task cancelled, only replacement reply delivered."
    )


asyncio.run(test())

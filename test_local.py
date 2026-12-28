import asyncio
from aiohttp.test_utils import TestClient, TestServer
from app import create


async def test():
    calls = []

    async def stub(t, h):
        calls.append((t, len(h)))
        return "Note: " + t

    async with TestClient(
        TestServer(create("https://example.invalid", lambda u, p, s: s == "test", stub))
    ) as c:
        h = {"X-Twilio-Signature": "test"}
        assert (await c.post("/voice")).status == 403
        assert (await c.get("/relay")).status == 403
        assert (
            "wss://example.invalid/relay"
            in await (await c.post("/voice", headers=h)).text()
        )
        async with c.ws_connect("/relay", headers=h) as w:
            await w.send_json({"type": "setup"})
            for x in ["7 trees", "yes", "7 trees", "Actually 8", "bye"]:
                await w.send_json({"type": "prompt", "voicePrompt": x, "last": True})
                r = await w.receive_json(timeout=3)
                assert r["type"] == ("end" if x == "bye" else "text")
            assert calls == [("7 trees", 0), ("Actually 8", 2)]
    print(
        "Call Notes HTTP + WebSocket local pass. Stub validator and model. No real calls."
    )


asyncio.run(test())

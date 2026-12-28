import asyncio, secrets
from xml.etree import ElementTree
from aiohttp.test_utils import TestClient, TestServer
from twilio.request_validator import RequestValidator
from fieldnote import Note
from app import create

ORIGIN = "https://demo.example.invalid"


async def main():
    sdk = RequestValidator(secrets.token_hex(16))

    def sign(path, data):
        return {"X-Twilio-Signature": sdk.compute_signature(ORIGIN + path, data)}

    body = {"CallSid": "CA" + "a" * 32, "Direction": "inbound"}
    async with TestClient(TestServer(create(ORIGIN, sdk.validate))) as c:
        assert (await c.get("/health")).status == 200
        assert (await c.post("/voice", data=body)).status == 403
        assert (
            await c.post(
                "/voice", data={**body, "Extra": "x"}, headers=sign("/voice", body)
            )
        ).status == 403
        r = await c.post("/voice", data=body, headers=sign("/voice", body))
        assert r.status == 200
        relay = ElementTree.fromstring(await r.text()).find(
            "./Connect/ConversationRelay"
        )
        assert relay.get("url") == "wss://demo.example.invalid/relay"
        assert (await c.get("/relay", headers=sign("/voice", {}))).status == 403
        async with c.ws_connect("/relay", headers=sign("/relay", {})) as ws:
            await ws.send_json({"type": "setup"})

            async def prompt(s):
                await ws.send_json({"type": "prompt", "voicePrompt": s, "last": True})
                return await ws.receive_json(timeout=3)

            tests = [
                ("seven oak seedlings", "say yes"),
                ("yes", "observed"),
                ("seven oak seedlings near the west gate", "When was"),
                ("today", "7 oak"),
                ("no", "correction"),
                ("actually eight", "8 oak"),
                ("site north ridge", "north ridge"),
                ("undo", "west gate"),
                ("yes", "Confirmed"),
                ("repeat", "8 oak"),
                ("new note", "Cleared"),
                ("repeat", "No observation"),
            ]
            for utterance, expected in tests:
                answer = await prompt(utterance)
                assert expected in answer["token"], answer
            assert (await prompt("bye"))["type"] == "end"
        async with c.ws_connect("/relay", headers=sign("/relay", {})) as w:
            await w.send_json({"type": "setup"})
            await w.send_json({"type": "prompt", "voicePrompt": "no", "last": True})
            assert (await w.receive_json(timeout=3))["type"] == "end"
    n = Note()
    for s in [
        "three or four oaks",
        "three and four oaks",
        "-2.5 oaks",
        "demo@example.invalid",
        "2026-02-30",
    ]:
        n.answer(s)
        assert not n.fields, s
    print(
        "PASS — SDK signature, tamper rejection, TwiML, two local sessions, 12 conversation turns, consent, corrections, clearing and 5 edge cases. No PSTN call."
    )


if __name__ == "__main__":
    asyncio.run(main())

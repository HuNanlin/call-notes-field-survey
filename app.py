"""Call Notes. Inbound calls only. Serve behind a trusted HTTPS reverse proxy."""

import asyncio, json, os, re
from fieldnote import Note
from xml.sax.saxutils import quoteattr
from aiohttp import web, ClientSession, ClientTimeout, WSMsgType


def say(text):
    return {"type": "text", "token": text, "last": True}


async def respond(text, history):
    url = os.environ["CHAT_URL"]
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    policy = "You are Call Notes, a voice aide for field surveys. Extract site, date, observation, count and units from dictated notes. Read back only what was said. Ask one short question for the most relevant missing item. Accept corrections, never guess, and never claim to store or transmit a report. Respond in the caller’s language. Maximum 45 words. Plain spoken text."
    async with ClientSession(timeout=ClientTimeout(total=12)) as session:
        async with session.post(
            url,
            allow_redirects=False,
            headers={"Authorization": "Bearer " + os.environ["CHAT_KEY"]},
            json={
                "model": os.environ["CHAT_MODEL"],
                "messages": [{"role": "system", "content": policy}]
                + history[-12:]
                + [{"role": "user", "content": text}],
            },
        ) as res:
            res.raise_for_status()
            text = (await res.json())["choices"][0]["message"]["content"].strip()
            if not text:
                raise ValueError("empty reply")
            return text[:600]


def create(origin, validate, model=None):
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+", origin):
        raise ValueError("PUBLIC_URL must be an HTTPS origin")
    wss = "wss" + origin[5:] + "/relay"
    disclosure = (
        "Your words go to an external AI."
        if model
        else "This demo keeps one note only until hangup."
    )

    async def voice(req):
        if req.query_string or not validate(
            origin + "/voice",
            await req.post(),
            req.headers.get("X-Twilio-Signature", ""),
        ):
            raise web.HTTPForbidden()
        return web.Response(
            content_type="text/xml",
            text="<Response><Connect><ConversationRelay url="
            + quoteattr(wss)
            + ' welcomeGreeting="This is Call Notes. Speech is transcribed. '
            + disclosure
            + ' Avoid private data. Say yes to continue or hang up."/></Connect></Response>',
        )

    async def relay(req):
        if req.query_string or not validate(
            origin + "/relay", {}, req.headers.get("X-Twilio-Signature", "")
        ):
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(max_msg_size=65536, heartbeat=20)
        await ws.prepare(req)
        note = Note()
        history = []
        pending = None
        ok = False
        started = False

        async def reply(t):
            try:
                answer = await model(t, history) if model else note.answer(t)
                await ws.send_json(say(answer))
                if model:
                    history.extend(
                        [
                            dict(role="user", content=t),
                            dict(role="assistant", content=answer),
                        ]
                    )
                    del history[:-12]
            except Exception:
                if not ws.closed:
                    await ws.send_json(
                        say("I could not process this note. Please try again.")
                    )

        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    break
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    break
                if not isinstance(data, dict):
                    break
                kind = data.get("type")
                if kind == "setup":
                    if started:
                        break
                    started = True
                    continue
                if not started:
                    break
                if kind not in ("prompt", "interrupt"):
                    continue
                if kind == "prompt" and not data.get("last", True):
                    continue
                if pending:
                    pending.cancel()
                    await asyncio.gather(pending, return_exceptions=True)
                    pending = None
                if kind == "interrupt":
                    continue
                t = str(data.get("voicePrompt", "")).strip()[:1500]
                if t.lower().strip(" .!?") in ("bye", "goodbye", "stop", "hang up") or (
                    not ok and t.lower().strip(" .!?") == "no"
                ):
                    await ws.send_json({"type": "end"})
                    break
                if not ok:
                    ok = t.lower().strip(" .!?") in ("yes", "i agree", "yes please")
                    await ws.send_json(
                        say(
                            "Tell me what you observed and where."
                            if ok
                            else "Please say yes to continue, or no to finish."
                        )
                    )
                elif t:
                    if model:
                        pending = asyncio.create_task(reply(t))
                    else:
                        await reply(t)
                else:
                    await ws.send_json(say("Please repeat your note."))
        finally:
            if pending:
                pending.cancel()
                await asyncio.gather(pending, return_exceptions=True)
            history.clear()
            await ws.close()
        return ws

    async def health(req):
        return web.json_response({"ready": True})

    app = web.Application(client_max_size=65536)
    app.router.add_get("/health", health)
    app.router.add_post("/voice", voice)
    app.router.add_get("/relay", relay)
    return app


if __name__ == "__main__":
    from twilio.request_validator import RequestValidator

    use_ai = os.getenv("NOTES_MODE", "local") == "provider"
    for name in ["PUBLIC_URL", "TWILIO_AUTH_TOKEN"] + (
        ["CHAT_KEY", "CHAT_MODEL", "CHAT_URL"] if use_ai else []
    ):
        if not os.getenv(name):
            raise SystemExit("Missing " + name)
    web.run_app(
        create(
            os.environ["PUBLIC_URL"],
            RequestValidator(os.environ["TWILIO_AUTH_TOKEN"]).validate,
            respond if use_ai else None,
        ),
        host=os.getenv("BIND_HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "4176")),
        access_log=None,
    )

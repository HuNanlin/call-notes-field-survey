# Call Notes

Call Notes is a single-observation voice assistant for field teams. A caller can use one short sentence to describe a count and place, answer one follow-up, correct a number and ask for a readback. A temporary note remains in memory for that call. It is discarded when the call ends. Use fictional, non-sensitive data.

## Try it without a phone

Use Python 3.11 or newer. In an isolated virtual environment, install the dependencies and run the checks.

```sh
python -m pip install -r requirements.txt
python test_local.py
python test_signed.py
python test_interrupt.py
python rehearse.py
```

The rehearsal is text-only. It uses the same local field-note handler as the phone server. It cannot verify speech recognition, carrier routing, latency or whether a Twilio number is active. The SDK test uses a random local token and signed local requests. The separate provider test injects a test double. Neither test makes a call.

## Example call

| Caller | Expected behavior |
|---|---|
| Yes | After the disclosure, begin accepting observations. |
| Seven oak seedlings near the west gate | Ask for the missing date. |
| Today | Read back the four fields and ask for confirmation. |
| Actually eight | Replace the count and retain the other three fields. |
| Site north ridge | Change only the site. |
| Undo | Restore the previous site. |
| Yes | Confirm the current note for this call. |
| Repeat | Read it back. |
| New note | Discard it and begin again. |
| Goodbye | End the session. |

## How a call works

1. Twilio sends an inbound POST to /voice. The server validates the signature using the public URL and returns TwiML with a ConversationRelay connection.
2. ConversationRelay opens a secure WebSocket at /relay. The server validates the upgrade request. The greeting explains transcription before the caller is asked to consent to note processing.
3. Final speech prompts enter a per-call dialogue. Interruptions cancel an in-flight reply. In the default mode, a small English grammar tracks a single count, subject, site and date. The server sends text tokens to ConversationRelay for speech synthesis.
4. The assistant clears session state on disconnect. Twilio and any optional provider handle data under their own retention policies. The application does not record audio, store transcripts in a database or send outbound calls.

## Hosting

Deploy behind an HTTPS proxy with WebSocket support. Set PUBLIC_URL to the HTTPS origin, for example https://voice.example.org without a trailing slash. Put TWILIO_AUTH_TOKEN in the server's secret manager. Keep the exact hostname, paths, POST body and X-Twilio-Signature header intact. Never put credentials in a public repository or a client. Run python app.py. The default bind is 127.0.0.1 on port 4176. Set PORT if needed. Use BIND_HOST=0.0.0.0 only inside an isolated container behind an ingress. GET /health returns a minimal readiness response.

Configure an authorized voice number for incoming calls with HTTP POST to the public /voice endpoint. Enable ConversationRelay, verify the chosen speech settings and check current pricing, account limitations and caller eligibility. Configure call duration, concurrency, logs and billing safeguards with the host and provider before opening access. Verify the signatures with a genuine call and check cancellation and the no-consent branch. No deployment or phone number is bundled here.

## Two modes

The default local dialogue handles a small English vocabulary, including digits or spoken counts from zero through twenty, short site labels and common relative dates. It cannot handle arbitrary sentences, detailed taxonomy, coordinates or multiple observations at once. Review the readback and use "count", "site", "date" or "species" to correct one field. It preserves relative dates as spoken.

For an experimental conversational alternative set NOTES_MODE=provider, CHAT_URL to a complete HTTPS chat-completions endpoint, CHAT_MODEL and CHAT_KEY. This mode uses a language model instead of the deterministic fields. It sends consented text and the most recent six exchanges to that provider, which may charge fees. Check model responses separately. Undo, repeat and exact count preservation are only deterministic in local mode.

## Development

Written for the Twilio Voice AI Hackathon, Track 1. AI tools assisted in design, implementation, tests and documentation. Field observations are fictional. The code uses the Twilio Python SDK and aiohttp. Their licenses belong to their respective authors.

# CareCompanion

![tests](https://github.com/divya-run/compancare/actions/workflows/tests.yml/badge.svg)

**An AI agent that sees what a family caregiver sees and quietly coaches them in real time.** CareCompanion streams the caregiver's point of view from Ray-Ban Meta glasses, uses NVIDIA NIM vision to understand the scene, and has Nemotron-Ultra 253B turn that into calm, clinically grounded guidance, escalating when something looks wrong.

> Top 10, NVIDIA *Agents for Impact* hackathon.

## Why

Parents at a chemo infusion, adults caring for an elderly relative, families supporting a disabled child: most caregiving happens without a nurse in the room. Caregivers are expected to notice a swelling IV site or early confusion, and they carry the worry alone. CareCompanion keeps their hands free and gives them a second set of eyes.

## How it works

```
 Ray-Ban Meta glasses ──Bluetooth──▶ iOS app (SwiftUI + Meta Wearables DAT SDK)
                                       │ samples every 5th frame (~3 fps), JPEG
                                       ▼
                                 FastAPI backend
   1. See      NIM Vision (Llama 3.2 90B) → {description, concern_level 0–3, flags}
   2. Think    Nemotron-Ultra 253B agent loop with 3 tools:
                 lookup_care_protocol · check_escalation_criteria · get_caregiver_support_tip
   3. Guide    warm 1–2 sentence message + up to 3 action items + escalate flag
                                       │ WebSockets
                     ┌─────────────────┴─────────────────┐
                     ▼                                   ▼
         iOS app (guidance on the phone)     Live dashboard (observations,
                                              tool calls, escalations, Q&A)
```

- **Rate-limited reasoning.** Vision runs on every sampled frame, but Nemotron runs at most every 8 seconds unless the concern level jumps. That keeps latency and API cost bounded.
- **Grounded answers.** The agent is prompted to call its tools before replying, so its advice draws on a protocol knowledge base and a red-flag symptom list, not just the model's own knowledge.
- **Five care scenarios** set the vision and guidance prompts: `chemo`, `child`, `surgery`, `elderly`, `palliative`.
- **Two-way.** The caregiver can ask a question from the phone or the dashboard ("What should I watch for?") and get an answer that uses the recent context.

## Run it

**Backend + dashboard** (Python 3.10+, NVIDIA API key from [build.nvidia.com](https://build.nvidia.com)):

```bash
pip install -r backend/requirements.txt
export NVIDIA_API_KEY=nvapi-...
export SCENARIO=chemo
python backend/server.py
# dashboard: http://localhost:8000/dashboard
```

**iOS app** (Xcode 16+, iPhone, Ray-Ban Meta glasses in Developer Mode): open `ios/CareCompanion.xcodeproj`, set your signing team, and change `serverURL` in `GlassesViewModel.swift` to your Mac's local IP. Xcode fetches the Meta SDK through Swift Package Manager. Full steps, including registering with the Meta AI app, are in [docs/SETUP.md](docs/SETUP.md).

### Tests

The agent's tools and the server's endpoints have offline tests that need no API key:

```bash
pip install -r backend/requirements.txt pytest httpx
pytest -q
```

## Repo map

```
backend/server.py   FastAPI: frame intake, NIM vision, Nemotron tool loop, WebSockets
dashboard/          single-page live dashboard
ios/                SwiftUI app: glasses registration, camera stream, guidance UI
tests/              offline tests for tools and endpoints
docs/SETUP.md       end-to-end setup and demo script
```

## Limitations

- **Not a medical device.** The protocols are a small demo knowledge base, and guidance is supportive, not diagnostic.
- **Single session, in-memory state.** There's one caregiver per server and history resets on restart.
- **Local network only.** The phone and the backend must be on the same Wi-Fi, and frames travel over plain HTTP. A real deployment needs TLS and auth.
- **Tools run in-process** as function calls. Moving them behind an MCP server would let other agents reuse them.

## Tech

Swift · SwiftUI · Meta Wearables Device Access Toolkit · Python · FastAPI · WebSockets · NVIDIA NIM (Llama 3.2 90B Vision, Nemotron-Ultra 253B) · OpenAI-compatible function calling

## License

MIT, see [LICENSE](LICENSE).

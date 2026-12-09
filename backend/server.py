"""
CareCompanion Backend
=====================
Run: NVIDIA_API_KEY=nvapi-... python backend/server.py

Endpoints:
  POST /frame_b64          — receives JPEG frames from iOS app
  GET  /ws/glasses_app     — WebSocket, pushes guidance back to iOS app
  GET  /ws/dashboard       — WebSocket, pushes everything to browser dashboard
  POST /ask                — caregiver asks a question
  GET  /status             — health check
"""

import asyncio, base64, json, logging, os, random, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s")
log = logging.getLogger("care")

# ── NVIDIA NIM ─────────────────────────────────────────────────────────────
client = AsyncOpenAI(
    api_key=os.environ["NVIDIA_API_KEY"],
    base_url="https://integrate.api.nvidia.com/v1",
)

SCENARIO = os.environ.get("SCENARIO", "chemo")
SCENARIOS = {
    "chemo":     "Caregiver with chemo patient during infusion. Watch: IV line, nausea (pallor, swallowing), infusion site swelling, emotional state. Escalate: chest clutching, IV site swollen, unresponsive, severe vomiting.",
    "child":     "Caregiver with disabled child. Watch: engagement, positioning/pressure relief, safe environment, non-verbal pain cues, feeding safety. Be warm and empowering.",
    "surgery":   "Caregiver with post-surgical patient. Watch: wound site, pain (facial guarding), mobility safety. Escalate: fever signs, wound infection, confusion, labored breathing.",
    "elderly":   "Caregiver with elderly adult, possible dementia. Watch: fall risk, hydration, confusion, skin condition. Tone: patient and validating.",
    "palliative":"Palliative care. Focus on comfort, dignity, presence. Support caregiver emotionally.",
}
SCENARIO_CTX = SCENARIOS.get(SCENARIO, SCENARIOS["chemo"])

# ── Agent tools (function calling) ──────────────────────────────────────────────────────────────
TOOLS = [
    {"type":"function","function":{
        "name":"lookup_care_protocol",
        "description":"Look up clinical protocol for a care scenario and specific concern.",
        "parameters":{"type":"object","properties":{
            "scenario":{"type":"string"},
            "concern":{"type":"string"}
        },"required":["scenario","concern"]}
    }},
    {"type":"function","function":{
        "name":"check_escalation_criteria",
        "description":"Check if observed signs require immediate escalation.",
        "parameters":{"type":"object","properties":{
            "symptoms":{"type":"array","items":{"type":"string"}}
        },"required":["symptoms"]}
    }},
    {"type":"function","function":{
        "name":"get_caregiver_support_tip",
        "description":"Get an emotional support tip for the caregiver.",
        "parameters":{"type":"object","properties":{
            "situation":{"type":"string"}
        },"required":["situation"]}
    }},
]

PROTOCOLS = {
    "iv infiltration": "Stop infusion. Assess for swelling, coolness, blanching. Apply warm compress. Notify oncology nurse immediately.",
    "nausea":          "Semi-reclined position. Cool damp cloth to forehead. Small sips of cold clear fluid. Avoid strong smells. Notify nurse if vomiting persists.",
    "anxiety":         "Calm verbal reassurance. Distraction via music or conversation. Breathing exercises. Maintain steady eye contact.",
    "fall":            "Remove trip hazards. Non-slip footwear. Keep call device in reach. Assist all transfers. Night light on.",
    "wound":           "Do not remove dressings without guidance. Note soaking, expanding redness, odor. Keep dry and elevated.",
    "pain":            "Administer prescribed analgesics on schedule. Use 0-10 pain scale. Report scores above 6.",
    "breathing":       "Head of bed at 30-45°. Fan directed at face for breathlessness. Notify nurse if labored or irregular.",
    "confusion":       "Speak calmly and simply. Orient gently — do not argue. Reduce stimulation. Report sudden onset confusion.",
    "default":         "Monitor comfort, vital signs, and environment every 15 minutes.",
}
TIPS = [
    "Your presence is medicine. Human connection measurably reduces patient anxiety and pain — just being there matters enormously.",
    "You're doing something most people cannot do. The patience you show today has a real effect, even when it's hard to see.",
    "It's okay to feel uncertain. Every experienced caregiver does. Trust your instincts — you know this person.",
    "Take a slow breath with your patient. Your calm becomes their calm. This is one of your most powerful tools.",
    "You are not expected to know everything. Be present, stay observant, ask for help when needed. That is enough.",
]

def run_tool(name: str, args: dict) -> str:
    if name == "lookup_care_protocol":
        concern = args.get("concern", "").lower()
        for key, val in PROTOCOLS.items():
            if key in concern or any(w in concern for w in key.split()):
                return json.dumps({"protocol": val, "source": "CareCompanion KB v2"})
        return json.dumps({"protocol": PROTOCOLS["default"]})

    if name == "check_escalation_criteria":
        RED = ["unresponsive","chest pain","not breathing","blue lips","high fever",
               "sudden confusion","severe swelling","seizure","no pulse","severe bleeding"]
        matched = [s for s in args.get("symptoms", []) if any(r in s.lower() for r in RED)]
        return json.dumps({
            "escalate": bool(matched),
            "matched": matched,
            "recommendation": "ESCALATE NOW: " + ", ".join(matched) if matched else "No immediate escalation needed."
        })

    if name == "get_caregiver_support_tip":
        return json.dumps({"tip": random.choice(TIPS)})

    return json.dumps({"error": "unknown tool"})

# ── State ──────────────────────────────────────────────────────────────────
dashboard_ws_clients: set[WebSocket] = set()
glasses_ws_clients:   set[WebSocket] = set()
frame_count = 0
guidance_history: list[dict] = []
_last_guidance_t = 0.0
GUIDANCE_INTERVAL = 8.0   # seconds between Nemotron calls (unless concern spikes)

async def broadcast(clients: set[WebSocket], event: dict):
    dead = set()
    msg = json.dumps(event)
    for ws in clients:
        try:
            await ws.send_text(msg)
        except Exception:
            dead.add(ws)
    clients.difference_update(dead)

# ── Core pipeline ──────────────────────────────────────────────────────────
async def process_frame(jpeg_b64: str):
    global frame_count, _last_guidance_t

    frame_count += 1

    # Step 1 — NIM Vision: understand the scene
    try:
        vision = await client.chat.completions.create(
            model="nvidia/llama-3.2-90b-instruct",
            messages=[{"role":"user","content":[
                {"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{jpeg_b64}"}},
                {"type":"text","text":f"""You are a clinical observer embedded in caregiver support glasses.
Scenario: {SCENARIO_CTX}

Respond ONLY with valid JSON (no markdown):
{{"description":"1-2 factual sentences about what you observe","concern_level":0,"flags":["list","of","specific","observations"]}}

concern_level: 0=calm, 1=watch, 2=act now, 3=escalate immediately"""}
            ]}],
            max_tokens=250, temperature=0.1,
        )
        raw = vision.choices[0].message.content.strip().replace("```json","").replace("```","")
        obs = json.loads(raw)
    except Exception as e:
        log.warning(f"Vision error: {e}")
        obs = {"description": "Frame received.", "concern_level": 0, "flags": []}

    log.info(f"Frame {frame_count} | Level {obs['concern_level']} | {obs['description'][:80]}")

    # Push observation to all clients
    obs_event = {
        "type": "observation",
        "description": obs["description"],
        "concern_level": obs["concern_level"],
        "flags": obs.get("flags", []),
        "timestamp": time.time(),
        "frame_count": frame_count,
    }
    await broadcast(dashboard_ws_clients, obs_event)
    await broadcast(glasses_ws_clients, obs_event)

    # Step 2 — Nemotron: generate guidance (throttled)
    now = time.time()
    concern = obs["concern_level"]
    if concern < 2 and (now - _last_guidance_t) < GUIDANCE_INTERVAL:
        return
    _last_guidance_t = now

    system = """You are CareCompanion, an empathetic AI assistant embedded in a caregiver's smart glasses.
Your role: make the caregiver feel supported and not alone. Give clear, calm, actionable next steps.
Affirm their efforts. Flag safety concerns gently but clearly.
Use the tools to look up protocols and support tips before responding.
Never overwhelm — one or two key things at a time.
Speak in second person, warm and calm. Like a supportive senior nurse beside them.

Your final message MUST be JSON only (no markdown, no preamble):
{"message":"warm 1-2 sentence guidance","action_items":["up to 3 short steps"],"concern_level":0,"escalate":false}"""

    messages = [
        {"role": "system", "content": system},
        *guidance_history[-8:],
        {"role": "user", "content": f"Scenario: {SCENARIO}\nObservation: {obs['description']}\nFlags: {', '.join(obs.get('flags',[])) or 'none'}\nConcern level: {concern}\n\nProvide guidance using the available tools."}
    ]

    tool_calls_log = []
    guidance = None

    for _ in range(6):  # max tool-call rounds
        resp = await client.chat.completions.create(
            model="nvidia/nemotron-ultra-253b-v1",
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            max_tokens=1024,
            temperature=0.4,
        )
        choice = resp.choices[0]
        messages.append(choice.message)

        if choice.message.tool_calls:
            for tc in choice.message.tool_calls:
                args = json.loads(tc.function.arguments)
                result = run_tool(tc.function.name, args)
                result_obj = json.loads(result)
                tool_calls_log.append({"tool": tc.function.name, "args": args, "result": result_obj})
                log.info(f"  tool → {tc.function.name}({args})")
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": tc.function.name,
                    "content": result,
                })
            continue

        # Final response — parse JSON
        try:
            raw = choice.message.content.strip().replace("```json","").replace("```","")
            guidance = json.loads(raw)
        except Exception:
            guidance = {"message": choice.message.content, "action_items": [], "concern_level": 0, "escalate": False}
        break

    if not guidance:
        return

    guidance["concern_level"] = max(guidance.get("concern_level", 0), concern)
    log.info(f"Guidance [{guidance['concern_level']}]: {guidance['message'][:100]}")

    guidance_event = {
        "type": "guidance",
        "message": guidance["message"],
        "action_items": guidance.get("action_items", []),
        "concern_level": guidance["concern_level"],
        "escalate": guidance.get("escalate", False),
        "tool_calls": tool_calls_log,
        "timestamp": time.time(),
    }
    await broadcast(dashboard_ws_clients, guidance_event)
    await broadcast(glasses_ws_clients, guidance_event)

    if guidance.get("escalate"):
        esc = {"type": "escalation", "reason": guidance["message"], "timestamp": time.time()}
        await broadcast(dashboard_ws_clients, esc)
        await broadcast(glasses_ws_clients, esc)

    guidance_history.extend([
        {"role": "user", "content": obs["description"]},
        {"role": "assistant", "content": guidance["message"]},
    ])

# ── FastAPI ────────────────────────────────────────────────────────────────
app = FastAPI(title="CareCompanion")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Serve dashboard
DASHBOARD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dashboard")
app.mount("/dashboard", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")

@app.post("/frame_b64")
async def receive_frame(body: dict):
    """iOS app posts JPEG frames here."""
    b64 = body.get("jpeg_b64", "")
    if b64:
        asyncio.create_task(process_frame(b64))
    return {"ok": True, "frame_count": frame_count}

async def answer_question(question: str) -> str:
    """Answer a caregiver's free-form question using recent guidance as context."""
    resp = await client.chat.completions.create(
        model="nvidia/nemotron-ultra-253b-v1",
        messages=[
            {"role": "system", "content": "You are CareCompanion. Answer the caregiver's question warmly and practically in 2-3 sentences. Be direct and reassuring."},
            *guidance_history[-6:],
            {"role": "user", "content": question}
        ],
        max_tokens=300, temperature=0.4,
    )
    answer = resp.choices[0].message.content
    guidance_history.extend([{"role":"user","content":question},{"role":"assistant","content":answer}])
    return answer

@app.post("/ask")
async def ask(body: dict):
    """Caregiver asks a free-form question from the iOS app."""
    question = body.get("message", "")
    if not question:
        return {"message": "No question provided."}
    return {"message": await answer_question(question), "action_items": []}

@app.websocket("/ws/dashboard")
async def ws_dashboard(ws: WebSocket):
    await ws.accept()
    dashboard_ws_clients.add(ws)
    await ws.send_text(json.dumps({"type":"status","scenario":SCENARIO,"frames":frame_count}))
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except ValueError:
                continue  # keep-alive or junk
            if msg.get("type") == "query" and msg.get("text"):
                try:
                    answer = await answer_question(msg["text"])
                except Exception as e:
                    log.warning(f"query failed: {e}")
                    answer = "Sorry, I couldn't answer that just now. Please try again."
                await ws.send_text(json.dumps({"type": "query_response", "message": answer}))
    except WebSocketDisconnect:
        dashboard_ws_clients.discard(ws)

@app.websocket("/ws/glasses_app")
async def ws_glasses_app(ws: WebSocket):
    await ws.accept()
    glasses_ws_clients.add(ws)
    await ws.send_text(json.dumps({"type":"status","scenario":SCENARIO}))
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        glasses_ws_clients.discard(ws)

@app.get("/status")
async def status():
    return {"scenario": SCENARIO, "frames": frame_count,
            "dashboard_clients": len(dashboard_ws_clients),
            "glasses_clients": len(glasses_ws_clients)}

if __name__ == "__main__":
    import uvicorn
    print(f"\n🩺 CareCompanion server starting")
    print(f"   Scenario: {SCENARIO}")
    print(f"   Dashboard: http://localhost:8000/dashboard")
    print(f"   API: http://localhost:8000\n")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

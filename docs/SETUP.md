# CareCompanion — Setup Guide

## What you need (you have all of these)
- Ray-Ban Meta glasses with Developer Mode enabled
- iPhone with Meta AI app installed
- Mac with Xcode
- NVIDIA API key from build.nvidia.com
- Python 3.10+

---

## PART 1 — iOS App (10 min)

### 1. Open the project
Open `ios/CareCompanion.xcodeproj` in Xcode 16 or later. Xcode downloads the Meta Wearables DAT SDK
(`MWDATCore`, `MWDATCamera`) automatically through Swift Package Manager.

### 2. Set your Mac's IP address in GlassesViewModel.swift
Find this line:
```swift
private let serverURL = "http://192.168.1.XXX:8000"
```
Replace XXX with your Mac's actual local IP:
```bash
# Run this in Terminal on your Mac:
ifconfig | grep "inet 192"
# You'll see something like: inet 192.168.1.42
```

### 3. Set signing
- Click the CareCompanion project in Xcode navigator
- Select CareCompanion target → Signing & Capabilities
- Check "Automatically manage signing"
- Set Team to your Apple ID

### 4. Run on your iPhone
- Plug iPhone into Mac via USB
- Select your iPhone in the Xcode toolbar (top center)
- Press ▶ Run (Cmd+R)
- On iPhone: Settings → General → VPN & Device Management → Trust your developer certificate

### 5. Register with Meta AI
- In the CareCompanion app, tap **Register with Meta AI**
- It opens the Meta AI app — tap **Allow**
- Come back to CareCompanion
- Tap **Start Glasses Stream**

Your glasses camera is now streaming to the app.

---

## PART 2 — Python Backend (5 min)

### 1. Install dependencies
```bash
pip install -r backend/requirements.txt
```

### 2. Start the server
```bash
export NVIDIA_API_KEY=nvapi-your-key-here
export SCENARIO=chemo     # or: child, surgery, elderly, palliative
python backend/server.py
```

You'll see:
```
🩺 CareCompanion server starting
   Scenario: chemo
   Dashboard: http://localhost:8000/dashboard
   API: http://localhost:8000
```

### 3. Open the dashboard
Open in your browser:
```
http://localhost:8000/dashboard
```

---

## PART 3 — Verify everything is connected

1. Dashboard shows "Live" in the top right
2. iOS app shows "Server ✓" status chip
3. Tap Start Glasses Stream in the app
4. Within 10 seconds, observations appear on the dashboard
5. Within 15-20 seconds, first guidance message appears

---

## Troubleshooting

**"Server ✗" in the iOS app**
- Make sure the Python server is running
- Make sure your iPhone and Mac are on the same WiFi
- Double-check the IP address in GlassesViewModel.swift

**"Waiting for glasses…" stream state**
- Make sure your glasses are on and Bluetooth is on
- Make sure Developer Mode is enabled (Meta AI app → Settings → App Info → tap version 5x)
- Try unpairing and re-pairing in the Meta AI app

**Registration fails**
- Make sure Meta AI app is installed and you're logged in
- Make sure your glasses firmware is version 20.0+

**No frames arriving on dashboard**
- Check the iOS app shows "Streaming ✓"
- Check the Python terminal for incoming frame logs

---

## Demo script for judges (2 min)

1. Put on glasses, open CareCompanion on iPhone
2. Tap Start Stream — show glasses feed updating in app
3. Switch to dashboard on laptop — show live observations arriving
4. Point glasses at your demo scene (colleague as patient, IV bag, etc.)
5. Wait 8 seconds — Nemotron guidance appears with its tool calls visible
6. Type a question in the chat: "What should I watch for?"
7. Show the answer

**Your pitch:** "Caregivers — parents at chemo infusions, family members caring for disabled children — carry enormous weight alone. CareCompanion streams their point of view through Ray-Ban Meta glasses to NVIDIA Nemotron, which watches what they're watching and provides warm, grounded guidance so they never feel alone."

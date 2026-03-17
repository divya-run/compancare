# CareCompanion — Complete Setup Guide

## What you need (you have all of these)
- Ray-Ban Meta glasses with Developer Mode enabled
- iPhone with Meta AI app installed
- Mac with Xcode
- NVIDIA API key from build.nvidia.com
- Python 3.10+

---

## PART 1 — iOS App (20 min)

### 1. Clone the DAT SDK sample app
```bash
git clone https://github.com/facebook/meta-wearables-dat-ios
```

### 2. Create a new Xcode project
- Open Xcode → New Project → iOS → App
- Product Name: `CareCompanion`
- Bundle Identifier: `com.yourname.carecompanion`
- Language: Swift
- Interface: SwiftUI

### 3. Add the DAT SDK via Swift Package Manager
- In Xcode: File → Add Package Dependencies
- Search: `https://github.com/facebook/meta-wearables-dat-ios`
- Click Add Package
- Select both `MWDATCore` and `MWDATCamera`
- Click Add Package

### 4. Replace your project files with the provided Swift files
Copy these files into your Xcode project (drag into the project navigator):
- `CareCompanionApp.swift`    → replaces the default App file
- `GlassesViewModel.swift`   → add to project
- `ContentView.swift`         → replaces the default ContentView

### 5. Replace Info.plist
- In Xcode, click Info.plist in the navigator
- Right-click → Open As → Source Code
- Replace entire contents with the provided `Info.plist`

### 6. Set your Mac's IP address in GlassesViewModel.swift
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

### 7. Set signing
- Click the CareCompanion project in Xcode navigator
- Select CareCompanion target → Signing & Capabilities
- Check "Automatically manage signing"
- Set Team to your Apple ID

### 8. Run on your iPhone
- Plug iPhone into Mac via USB
- Select your iPhone in the Xcode toolbar (top center)
- Press ▶ Run (Cmd+R)
- On iPhone: Settings → General → VPN & Device Management → Trust your developer certificate

### 9. Register with Meta AI
- In the CareCompanion app, tap **Register with Meta AI**
- It opens the Meta AI app — tap **Allow**
- Come back to CareCompanion
- Tap **Start Glasses Stream**

Your glasses camera is now streaming to the app.

---

## PART 2 — Python Backend (5 min)

### 1. Install dependencies
```bash
cd carecompanion/backend
pip install -r requirements.txt
```

### 2. Start the server
```bash
export NVIDIA_API_KEY=nvapi-your-key-here
export SCENARIO=chemo     # or: child, surgery, elderly, palliative
python server.py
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
5. Wait 8 seconds — Nemotron guidance appears with MCP tool calls visible
6. Type a question in the chat: "What should I watch for?"
7. Show the answer

**Your pitch:** "Caregivers — parents at chemo infusions, family members caring for disabled children — carry enormous weight alone. CareCompanion streams their point of view through Ray-Ban Meta glasses to NVIDIA Nemotron, which watches what they're watching and provides warm, grounded guidance so they never feel alone."

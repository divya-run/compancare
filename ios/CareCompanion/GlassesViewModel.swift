import SwiftUI
import MWDATCore
import MWDATCamera
import Combine

@MainActor
class GlassesViewModel: ObservableObject {

    // MARK: - Published state
    @Published var registrationState: String = "Not registered"
    @Published var streamState: String = "Stopped"
    @Published var isStreaming: Bool = false
    @Published var currentFrame: UIImage? = nil
    @Published var frameCount: Int = 0
    @Published var lastGuidance: String = "Waiting for frames…"
    @Published var concernLevel: Int = 0
    @Published var actionItems: [String] = []
    @Published var errorMessage: String? = nil
    @Published var serverConnected: Bool = false

    // MARK: - Config
    // ⚠️  Change this to your Mac's local IP address
    // Find it by running: ifconfig | grep "inet 192"
    private let serverURL = "http://192.168.1.XXX:8000"
    private var streamSession: StreamSession?
    private var stateToken: Any?
    private var frameToken: Any?
    private var framesSentCount = 0
    private let frameSampleRate = 5   // send every 5th frame to backend (~3fps at 15fps stream)

    // MARK: - Registration

    func register() {
        Task { @MainActor in
            do {
                try await Wearables.shared.startRegistration()
            } catch {
                self.errorMessage = "Registration failed: \(error.localizedDescription)"
            }
        }

        Task { @MainActor in
            for await state in Wearables.shared.registrationStateStream() {
                switch state {
                case .registered:
                    self.registrationState = "Registered ✓"
                    self.requestCameraPermission()
                case .registering:
                    self.registrationState = "Registering…"
                default:
                    self.registrationState = "Not registered"
                }
            }
        }
    }
    // MARK: - Camera permission

    private func requestCameraPermission() {
        Task {
            do {
                let status = try await  Wearables.shared.requestPermission(.camera)
                await MainActor.run {
                    if status == .granted {
                        registrationState = "Registered ✓  Camera ✓"
                    } else {
                        errorMessage = "Camera permission denied. Open Meta AI app and grant camera access."
                    }
                }
            } catch {
                await MainActor.run {
                    errorMessage = "Permission error: \(error.localizedDescription)"
                }
            }
        }
    }

    // MARK: - Stream

    func startStream() {
        let config = StreamSessionConfig(
            videoCodec: .raw,
            resolution: .low,      // 360x640 — enough for AI, uses less Bluetooth bandwidth
            frameRate: 15
        )

        let deviceSelector = AutoDeviceSelector(wearables: Wearables.shared)
        let session = StreamSession(streamSessionConfig: config, deviceSelector: deviceSelector)
        self.streamSession = session

        // Observe stream state
        stateToken = session.statePublisher.listen { [weak self] state in
            Task { @MainActor [weak self] in
                guard let self else { return }
                switch state {
                case .streaming:
                    self.streamState = "Streaming ✓"
                    self.isStreaming = true
                case .waitingForDevice:
                    self.streamState = "Waiting for glasses…"
                case .starting:
                    self.streamState = "Starting…"
                case .stopped:
                    self.streamState = "Stopped"
                    self.isStreaming = false
                case .paused:
                    self.streamState = "Paused"
                default:
                    break
                }
            }
        }

        // Receive frames
        frameToken = session.videoFramePublisher.listen { [weak self] frame in
            guard let self, let image = frame.makeUIImage() else { return }
            Task { @MainActor [weak self] in
                guard let self else { return }
                self.currentFrame = image
                self.frameCount += 1
                self.framesSentCount += 1

                // Sample every Nth frame to keep API costs reasonable
                if self.framesSentCount % self.frameSampleRate == 0 {
                    self.sendFrameToBackend(image)
                }
            }
        }

        Task { await session.start() }
    }

    func stopStream() {
        Task { @MainActor in
            await self.streamSession?.stop()
            self.stateToken = nil
            self.frameToken = nil
            self.isStreaming = false
            self.streamState = "Stopped"
        }
    }

    // MARK: - Send frame to Python backend

    private func sendFrameToBackend(_ image: UIImage) {
        guard let jpegData = image.jpegData(compressionQuality: 0.7) else { return }
        let b64 = jpegData.base64EncodedString()

        guard let url = URL(string: "\(serverURL)/frame_b64") else { return }
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.timeoutInterval = 8

        let body: [String: Any] = ["jpeg_b64": b64]
        request.httpBody = try? JSONSerialization.data(withJSONObject: body)

        URLSession.shared.dataTask(with: request) { [weak self] data, response, error in
            Task { @MainActor [weak self] in
                if let error {
                    self?.serverConnected = false
                    print("Frame send error: \(error.localizedDescription)")
                    return
                }
                self?.serverConnected = true
            }
        }.resume()
    }

    // MARK: - WebSocket for guidance

    private var wsTask: URLSessionWebSocketTask?

    func connectWebSocket() {
        guard let url = URL(string: serverURL.replacingOccurrences(of: "http", with: "ws") + "/ws/glasses_app") else { return }
        wsTask = URLSession.shared.webSocketTask(with: url)
        wsTask?.resume()
        receiveGuidance()
    }

    private func receiveGuidance() {
        wsTask?.receive { [weak self] result in
            Task { @MainActor [weak self] in
                guard let self else { return }
                switch result {
                case .success(let msg):
                    if case .string(let text) = msg,
                       let data = text.data(using: .utf8),
                       let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {

                        if json["type"] as? String == "guidance" {
                            self.lastGuidance = json["message"] as? String ?? ""
                            self.concernLevel = json["concern_level"] as? Int ?? 0
                            self.actionItems = json["action_items"] as? [String] ?? []
                        }
                    }
                    self.receiveGuidance()  // keep listening
                case .failure(let error):
                    print("WebSocket error: \(error)")
                    // Reconnect after delay
                    try? await Task.sleep(nanoseconds: 3_000_000_000)
                    self.connectWebSocket()
                }
            }
        }
    }

    // MARK: - Ask a question

    func askQuestion(_ text: String) {
        guard serverConnected else { return }
        guard let url = URL(string: "\(serverURL)/ask") else { return }
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try? JSONSerialization.data(withJSONObject: ["message": text])

        URLSession.shared.dataTask(with: request) { [weak self] data, _, _ in
            guard let data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let message = json["message"] as? String else { return }
            Task { @MainActor [weak self] in
                self?.lastGuidance = message
                self?.actionItems = json["action_items"] as? [String] ?? []
            }
        }.resume()
    }
}

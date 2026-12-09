import SwiftUI
import MWDATCore

@main
struct CareCompanionApp: App {

    init() {
        do {
            try Wearables.configure()
            print("✅ Wearables configured")
        } catch {
            print("❌ Failed to configure: \(error)")
        }
    }
    var body: some Scene {
        WindowGroup {
            ContentView()
                .onOpenURL { url in
                    Task {
                        try? await Wearables.shared.handleUrl(url)
                    }
                }
        }
    }
}

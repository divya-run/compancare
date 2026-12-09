import SwiftUI

struct ContentView: View {
    @StateObject private var vm = GlassesViewModel()
    @State private var question = ""
    @State private var showingQuestion = false

    var concernColor: Color {
        switch vm.concernLevel {
        case 0: return .green
        case 1: return .orange
        case 2: return Color(red: 0.9, green: 0.4, blue: 0)
        default: return .red
        }
    }

    var concernLabel: String {
        switch vm.concernLevel {
        case 0: return "All calm"
        case 1: return "Watch closely"
        case 2: return "Act now"
        default: return "ESCALATE"
        }
    }

    var body: some View {
        NavigationView {
            ScrollView {
                VStack(spacing: 16) {

                    // ── Glasses live feed ──
                    ZStack {
                        Rectangle()
                            .fill(Color.black)
                            .aspectRatio(16/9, contentMode: .fit)
                            .cornerRadius(12)

                        if let frame = vm.currentFrame {
                            Image(uiImage: frame)
                                .resizable()
                                .aspectRatio(contentMode: .fill)
                                .cornerRadius(12)
                                .clipped()
                        } else {
                            VStack(spacing: 8) {
                                Text("👓")
                                    .font(.system(size: 40))
                                Text("Glasses feed")
                                    .foregroundColor(.gray)
                                    .font(.caption)
                                Text(vm.streamState)
                                    .foregroundColor(.gray)
                                    .font(.caption2)
                            }
                        }

                        // Live badge
                        if vm.isStreaming {
                            VStack {
                                HStack {
                                    Text("● LIVE")
                                        .font(.system(size: 11, weight: .bold))
                                        .foregroundColor(.white)
                                        .padding(.horizontal, 8)
                                        .padding(.vertical, 4)
                                        .background(Color.red)
                                        .cornerRadius(4)
                                    Spacer()
                                    Text("\(vm.frameCount) frames")
                                        .font(.system(size: 11, weight: .medium, design: .monospaced))
                                        .foregroundColor(.white.opacity(0.7))
                                        .padding(.horizontal, 8)
                                        .padding(.vertical, 4)
                                        .background(Color.black.opacity(0.5))
                                        .cornerRadius(4)
                                }
                                .padding(10)
                                Spacer()
                            }
                        }
                    }
                    .padding(.horizontal)

                    // ── Status row ──
                    HStack(spacing: 12) {
                        StatusChip(label: vm.registrationState, color: vm.registrationState.contains("✓") ? .green : .gray)
                        StatusChip(label: vm.streamState, color: vm.isStreaming ? .green : .gray)
                        StatusChip(label: vm.serverConnected ? "Server ✓" : "Server ✗", color: vm.serverConnected ? .green : .red)
                    }
                    .padding(.horizontal)

                    // ── Concern level ──
                    if vm.isStreaming || vm.lastGuidance != "Waiting for frames…" {
                        HStack(spacing: 8) {
                            Circle()
                                .fill(concernColor)
                                .frame(width: 10, height: 10)
                            Text(concernLabel)
                                .font(.system(size: 13, weight: .semibold))
                                .foregroundColor(concernColor)
                            Spacer()
                        }
                        .padding(.horizontal, 16)
                        .padding(.vertical, 10)
                        .background(concernColor.opacity(0.1))
                        .cornerRadius(8)
                        .padding(.horizontal)
                    }

                    // ── AI Guidance ──
                    VStack(alignment: .leading, spacing: 12) {
                        Text("AI Guidance")
                            .font(.system(size: 11, weight: .semibold))
                            .foregroundColor(.secondary)
                            .textCase(.uppercase)
                            .tracking(0.8)

                        Text(vm.lastGuidance)
                            .font(.system(size: 18, weight: .regular, design: .serif))
                            .foregroundColor(.primary)
                            .italic()
                            .lineSpacing(4)
                            .fixedSize(horizontal: false, vertical: true)

                        if !vm.actionItems.isEmpty {
                            VStack(alignment: .leading, spacing: 8) {
                                ForEach(Array(vm.actionItems.enumerated()), id: \.offset) { i, item in
                                    HStack(alignment: .top, spacing: 10) {
                                        Text("0\(i+1)")
                                            .font(.system(size: 11, weight: .medium, design: .monospaced))
                                            .foregroundColor(.teal)
                                            .frame(width: 20)
                                        Text(item)
                                            .font(.system(size: 14))
                                            .foregroundColor(.secondary)
                                            .fixedSize(horizontal: false, vertical: true)
                                    }
                                    .padding(10)
                                    .background(Color(.systemGray6))
                                    .cornerRadius(8)
                                }
                            }
                        }
                    }
                    .padding()
                    .background(Color(.systemBackground))
                    .cornerRadius(12)
                    .shadow(color: .black.opacity(0.05), radius: 8, y: 2)
                    .padding(.horizontal)

                    // ── Controls ──
                    VStack(spacing: 12) {
                        if !vm.isStreaming {
                            Button(action: { vm.register() }) {
                                Label("Register with Meta AI", systemImage: "link")
                                    .frame(maxWidth: .infinity)
                            }
                            .buttonStyle(.bordered)
                            .tint(.blue)

                            Button(action: {
                                vm.startStream()
                                vm.connectWebSocket()
                            }) {
                                Label("Start Glasses Stream", systemImage: "video.fill")
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 4)
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(.teal)
                        } else {
                            Button(action: { vm.stopStream() }) {
                                Label("Stop Stream", systemImage: "stop.fill")
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 4)
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(.red)
                        }

                        // Ask a question
                        Button(action: { showingQuestion = true }) {
                            Label("Ask CareCompanion", systemImage: "questionmark.bubble")
                                .frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.bordered)
                        .tint(.purple)
                    }
                    .padding(.horizontal)

                    // ── Error ──
                    if let error = vm.errorMessage {
                        Text(error)
                            .font(.caption)
                            .foregroundColor(.red)
                            .padding()
                            .background(Color.red.opacity(0.1))
                            .cornerRadius(8)
                            .padding(.horizontal)
                    }

                    Spacer(minLength: 40)
                }
                .padding(.top)
            }
            .navigationTitle("CareCompanion")
            .navigationBarTitleDisplayMode(.inline)
            .background(Color(.systemGroupedBackground))
        }
        .sheet(isPresented: $showingQuestion) {
            QuestionSheet(vm: vm, isPresented: $showingQuestion)
        }
    }
}

// MARK: - Sub-views

struct StatusChip: View {
    let label: String
    let color: Color
    var body: some View {
        Text(label)
            .font(.system(size: 11, weight: .medium))
            .foregroundColor(color)
            .padding(.horizontal, 8)
            .padding(.vertical, 4)
            .background(color.opacity(0.12))
            .overlay(RoundedRectangle(cornerRadius: 20).stroke(color.opacity(0.3), lineWidth: 1))
            .cornerRadius(20)
    }
}

struct QuestionSheet: View {
    @ObservedObject var vm: GlassesViewModel
    @Binding var isPresented: Bool
    @State private var text = ""

    var body: some View {
        NavigationView {
            VStack(spacing: 20) {
                Text("What do you want to ask?")
                    .font(.headline)
                TextEditor(text: $text)
                    .frame(height: 120)
                    .padding(8)
                    .background(Color(.systemGray6))
                    .cornerRadius(8)
                    .padding(.horizontal)

                Button("Ask") {
                    vm.askQuestion(text)
                    isPresented = false
                }
                .buttonStyle(.borderedProminent)
                .tint(.teal)
                .disabled(text.isEmpty)
            }
            .padding()
            .navigationTitle("Ask CareCompanion")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { isPresented = false }
                }
            }
        }
    }
}

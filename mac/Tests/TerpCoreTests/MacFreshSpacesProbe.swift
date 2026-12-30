import AppKit
import ApplicationServices
import Testing
@testable import TerpCore

@Suite struct MacFreshSpacesProbe {
    func report(_ name: String, _ desk: MacDesktop) {
        let start = Date()
        var result = "confirmed"
        do { try desk.switchSpace(NamedSpace(name: NamedSpace.normalized(name), other: false)) }
        catch { result = "\(type(of: error)) \(error)" }
        let ms = Int(Date().timeIntervalSince(start) * 1000)
        print("SPACE|\(name)|\(result)|\(ms)ms|front=\(NSWorkspace.shared.frontmostApplication?.localizedName ?? "none")")
    }
    func tiles(_ label: String) {
        func list(_ element: AXUIElement, _ depth: Int) {
            let id = AX.string(element, kAXIdentifierAttribute) ?? ""
            if id == "mc.spaces.list" {
                for tile in AX.elements(element, kAXChildrenAttribute) {
                    print("SPACE|\(label)|title=\(AX.string(tile, kAXTitleAttribute) ?? "-")|desc=\(AX.string(tile, kAXDescriptionAttribute) ?? "-")")
                }
            } else if depth == 0 || depth < 6 && id.hasPrefix("mc") {
                AX.elements(element, kAXChildrenAttribute).forEach { list($0, depth + 1) }
            }
        }
        for bundle in ["com.apple.WindowManager", "com.apple.dock"] {
            guard let app = NSRunningApplication.runningApplications(withBundleIdentifier: bundle).first else { continue }
            list(AXUIElementCreateApplication(app.processIdentifier), 0)
        }
    }
    @Test func titlesAndTranslatedDescriptions() throws {
        let request = try #require(NamedSpace.request("Go to the Brave Browser Space", running: { _ in true }))
        for description in ["Zum Vollbild Brave Browser wechseln", "Quitter vers Brave Browser en plein écran",
                            "Salir a pantalla completa Brave Browser", "Passa a Brave Browser a tutto schermo",
                            "全画面の Brave Browser に移動"] {
            let exact = MissionControl.label(title: "Brave Browser", description: description)
            #expect(request.index(in: ["Desktop", exact], current: 0) == 1)
            #expect(request.index(in: [exact, exact], current: nil) == nil)
            let translated = MissionControl.label(title: nil, description: description)
            #expect(request.index(in: ["Desktop", translated], current: 0) == nil)
        }
    }
    @Test func cannotUseAccessibilityFromAScopedDesktop() {
        #expect(throws: Trouble.self) {
            try MacDesktop(only: getpid()).switchSpace(NamedSpace(name: "brave browser", other: false))
        }
    }
    @Test func hosted() throws {
        let env = ProcessInfo.processInfo.environment
        guard env["RUNNER_ENVIRONMENT"] == "github-hosted", env["SPACE_TRIAL"] == "1", let temp = env["RUNNER_TEMP"] else { return }
        print("SPACE|trusted=\(AXIsProcessTrusted())")
        let desk = MacDesktop()
        report("Desktop", MacDesktop(only: getpid()))
        if !AXIsProcessTrusted() { report("Desktop", desk); return }
        let file = URL(fileURLWithPath: temp).appendingPathComponent("Orchard rehearsal.txt")
        try "Sample document".write(to: file, atomically: true, encoding: .utf8)
        let process = Process(); process.executableURL = URL(fileURLWithPath: "/usr/bin/open")
        process.arguments = ["-a", "TextEdit", file.path]
        try process.run()
        var target: AXUIElement?
        for _ in 0..<40 {
            Thread.sleep(forTimeInterval: 0.25)
            guard let app = NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.TextEdit").first else { continue }
            let root = AXUIElementCreateApplication(app.processIdentifier)
            target = AX.elements(root, kAXWindowsAttribute).first { AX.string($0, kAXTitleAttribute)?.contains("Orchard rehearsal") == true }
            if target != nil { break }
        }
        guard let window = target else { print("SPACE|no document"); return }
        print("SPACE|full requested=\(AX.set(window, "AXFullScreen", kCFBooleanTrue).rawValue)")
        Thread.sleep(forTimeInterval: 2)
        print("SPACE|full=\(AX.get(window, "AXFullScreen") as? Bool == true)|open=\(desk.isRunning("textedit"))")
        report("Absent rehearsal space", desk)
        tiles("full")
        report("Desktop", desk)
        Thread.sleep(forTimeInterval: 1)
        report("TextEdit", desk)
        Thread.sleep(forTimeInterval: 1)
        print("SPACE|after=\(AX.get(window, "AXFullScreen") as? Bool == true)|front=\(NSWorkspace.shared.frontmostApplication?.localizedName ?? "none")")
        AX.set(window, "AXFullScreen", kCFBooleanFalse)
    }
}

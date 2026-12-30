import AppKit
import EventKit
import Testing
@testable import TerpCore

/// Deliberately not part of `swift test` on someone's Mac. Only the disposable
/// GitHub user's empty stores and our own new documents are eligible.
@Suite(.serialized) struct MacNextRunner {
    private let env = ProcessInfo.processInfo.environment
    private var enabled: Bool {
        env["MACNEXT_PROBE"] == "yes" && env["GITHUB_ACTIONS"] == "true" && env["RUNNER_ENVIRONMENT"] == "github-hosted"
    }
    private func open(_ app: String, _ path: String? = nil) async throws -> Bool {
        let result = try HealthHere.start("/usr/bin/open", ["-a", app] + (path.map { [$0] } ?? []), seconds: 8, stopped: { false })
        guard result.code == 0 else { print("APP", app, "launch failed", result.text.cut(120)); return false }
        let end = Date().addingTimeInterval(4)
        while true {
            let running = await MainActor.run { NSWorkspace.shared.runningApplications.contains { $0.localizedName == app } }
            if running { break }
            if Date() > end { print("APP", app, "no matching running application"); return false }
            try await Task.sleep(for: .milliseconds(100))
        }
        print("APP", app, "running", "Accessibility", AXIsProcessTrusted())
        return true
    }
    @Test func finderFolder() async throws {
        guard enabled else { return }
        let files = FileManager.default, downloads = files.homeDirectoryForCurrentUser.appendingPathComponent("Downloads")
        try files.createDirectory(at: downloads, withIntermediateDirectories: true)
        _ = try await open("Finder", downloads.path)
        let name = "TerpProbe" + UUID().uuidString.prefix(8), dest = downloads.appendingPathComponent(name)
        let live = MacServices(store: temporary()), desktop = MacDesktop(), b = Script([])
        let p = Pilot(desktop: desktop, services: live, planner: { b }, thinker: { _ in b })
        live.keep = { [weak p] in p?.keep($0) }
        let create = await p.run("Make a folder in Downloads called \(name)", direct: true)
        print("APP Finder create", create?.say ?? "no answer")
        try #require(files.fileExists(atPath: dest.path))
        let undo = await p.run("undo that", direct: true)
        let gone = !files.fileExists(atPath: dest.path)
        print("APP Finder after undo absent", gone, undo?.say ?? "no answer")
        #expect(gone && b.asked.isEmpty)
    }
    @Test func newEntries() async throws {
        guard enabled else { return }
        let service = MacServices(store: temporary())
        var back: (() throws -> Void)?
        service.keep = { back = $0 }
        for app in ["Notes", "Reminders"] {
            guard try await open(app) else { continue }
            let name = "Probe" + UUID().uuidString.prefix(8)
            if app == "Reminders", !ApplesMac.mayRead {
                print("APP Reminders EventKit not authorized", EKEventStore.authorizationStatus(for: .reminder).rawValue); continue
            }
            func names() throws -> [String] {
                if app == "Notes" { return ApplesKnack.found(try ApplesMac.notes(["find", ""])).map(\.name) }
                return try ApplesMac.open("", { false }).map(\.title)
            }
            do {
                guard try names().isEmpty else { print("APP", app, "store not empty; no write"); continue }
                let text = app == "Notes" ? "Make a note in Apple Notes called \(name)" : "Add \(name) to my reminders"
                let step = try #require(Knacks.asked(text)); back = nil
                _ = try service.serve(Step(step), nil)
                let after = try names()
                try #require(after == [name])
                let undo = try #require(back)
                try undo()
                let absent = try names().isEmpty
                print("APP", app, "verified write, absent after undo", absent)
                #expect(absent)
            } catch { print("APP", app, "blocked:", error) }
        }
    }
    @Test func ownDocuments() async throws {
        guard enabled, let tmp = env["RUNNER_TEMP"] else { return }
        let dir = URL(fileURLWithPath: tmp).appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: false)
        let page = dir.appendingPathComponent("probe.html")
        try "<title>Terp local proof</title><button onclick=\"this.textContent=this.textContent=='Pause'?'Play':'Pause'\">Pause</button>".write(to: page, atomically: true, encoding: .utf8)
        let txt = dir.appendingPathComponent("probe.txt")
        try "Fern".write(to: txt, atomically: true, encoding: .utf8)
        for (app, path, command) in [
            ("TextEdit", txt.path, """
                tell application "TextEdit"
                    set d to first document whose name is "probe.txt"
                    if (text of d as text) is not "Fern" then error "unexpected document"
                    set text of d to "Palm"
                    save d
                    if (text of d as text) is not "Palm" then error "write failed"
                    set text of d to "Fern"
                    save d
                    return text of d as text
                end tell
                """),
            ("Terminal", dir.path, """
                tell application "Terminal"
                    set t to selected tab of front window
                    set priorTitle to custom title of t
                    set custom title of t to "TerpPilot proof"
                    set changedTitle to custom title of t
                    set custom title of t to priorTitle
                    if changedTitle is not "TerpPilot proof" or custom title of t is not priorTitle then error "title did not round trip"
                    return "title changed and restored"
                end tell
                """),
            ("Safari", page.path, """
                tell application "Safari"
                    if name of front document is not "Terp local proof" then error "not the fixture page"
                    set w to front window
                    set priorCount to count of tabs of w
                    set t to make new tab at end of tabs of w with properties {URL:"about:blank"}
                    if (count of tabs of w) is not priorCount + 1 then error "no new tab"
                    close t
                    if (count of tabs of w) is not priorCount then error "tab not closed"
                    return "extra tab opened and closed"
                end tell
                """)
        ] {
            guard try await open(app, path) else { continue }
            try await Task.sleep(for: .milliseconds(750))
            do {
                let r = try HealthHere.start("/usr/bin/osascript", ["-e", command], seconds: 7, stopped: { false })
                print("APP", app, "Automation", r.code, r.text.flat.cut(180))
                if r.code == 0 && app == "TextEdit" {
                    let saved = try String(contentsOf: txt, encoding: .utf8)
                    #expect(r.text.flat == "Fern" && saved.flat == "Fern")
                }
            } catch { print("APP", app, "Automation blocked:", error) }
            guard AXIsProcessTrusted(), let s = MacDesktop().current(), s.app == app else { continue }
            do {
                try s.readAll()
                print("APP", app, "AX rows", s.rows.count, "partial", s.partial)
                if app == "Safari", s.title.contains("Terp local proof") {
                    for action in ["Pause", "Play"] {
                        let opposite = action == "Pause" ? "Play" : "Pause"
                        guard let step = try FrontCommand.playback(action, opposite).target(s), let row = s.row(step.id) else { throw Trouble("page lacked its control") }
                        try s.press(row); try await Task.sleep(for: .milliseconds(250)); try s.readAll()
                        #expect(s.row(step.id)?.label == opposite)
                        print("APP Safari now", s.row(step.id)?.label ?? "missing")
                    }
                }
            } catch { print("APP", app, "AX blocked:", error) }
        }
    }
}

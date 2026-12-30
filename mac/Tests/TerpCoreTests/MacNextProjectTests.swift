import Foundation
import Testing
@testable import TerpCore

@Suite struct MacNextProjects {
    private func project() throws -> URL {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("Winter's project \(UUID())", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: false)
        try "{}".write(to: dir.appendingPathComponent("package.json"), atomically: true, encoding: .utf8)
        return dir
    }
    private func terminal(_ dir: URL) -> Fake {
        let s = Fake([]); s.bundle = "com.apple.Terminal"; s.app = "Terminal"; s.projectDirectory = dir
        return s
    }
    @Test func testsDoNotGuessAcrossToolsOrMixedInstructions() throws {
        let dir = try project(); defer { try? FileManager.default.removeItem(at: dir) }
        try "".write(to: dir.appendingPathComponent("Makefile"), atomically: true, encoding: .utf8)
        #expect(Project.runner(in: dir, named: nil) == nil)
        #expect(Project.runner(in: dir, named: .node) == .node)
        #expect(Project.runner(in: dir, named: .swift) == nil)
        guard case .tests(.node, false)? = Project.job("Please run npm test here") else { Issue.record("lost the named test command"); return }
        for text in ["Do not run the tests", "Run the tests unless it's Friday", "Run npm test and make test", "Run git status and email the output", "Run tests and push even if they fail", "Run the tests in the other window"] {
            #expect(Project.job(text) == nil)
        }
    }
    @Test func gitReadsTheApprovedFolderNotHome() async throws {
        let dir = try project(); defer { try? FileManager.default.removeItem(at: dir) }
        let git = try HealthHere.start("/usr/bin/git", ["init", "-q", dir.path], seconds: 10, stopped: { false })
        try #require(git.code == 0)
        let services = MacServices(store: temporary())
        defer { withExtendedLifetime(services) {} }
        let s = terminal(dir), (p, brain) = pilot(Desk(s), [], services)
        var prompts: [String] = []
        p.approve = { prompts.append($0); return true }
        let o = await p.run("Run git status in this window and tell me what it says", direct: true)
        guard case .read(.status)? = Project.job("What's the git status for the local directory my Terminal is currently in?"),
              case .tests(nil, false)? = Project.job("Please run the tests in the folder Terminal is currently in") else {
            Issue.record("Did not resolve the local Terminal folder"); return
        }
        #expect(prompts.count == 1 && prompts.first?.contains(dir.lastPathComponent) == true)
        #expect(o?.say.contains("package.json") == true && o?.status == .answer && brain.asked.isEmpty)
        #expect(s.did.isEmpty)
    }
    @Test func ambiguousProjectCannotFallBackToHome() async throws {
        let dir = try project(); defer { try? FileManager.default.removeItem(at: dir) }
        let s = terminal(dir), (p, brain) = pilot(Desk(s), [#"{"do":"run","command":"git status"}"#])
        var prompts = [String]()
        p.approve = { prompts.append($0); return true }
        let o = await p.run("Show git status for the other project directory", direct: true)
        #expect(!brain.asked.isEmpty && prompts.isEmpty && s.did.isEmpty)
        #expect(o?.status == .ask && o?.say.contains("home folder") == true)
    }
    @Test(arguments: ["no", "stop", "moved", "missing", "preview", "failed", "passed"])
    func testResultGatesIndependentPushApproval(_ mode: String) async throws {
        let dir = try project(); defer { try? FileManager.default.removeItem(at: dir) }
        let script = mode == "passed" ? "process.exit(0)" : "process.exit(7)"
        let config = #"{"scripts":{"test":"node -e '\#(script)'"}}"#
        try config.write(to: dir.appendingPathComponent("package.json"), atomically: true, encoding: .utf8)
        let services = MacServices(store: temporary())
        defer { withExtendedLifetime(services) {} }
        let s = terminal(dir), (p, brain) = pilot(Desk(s), [], services)
        if mode == "missing" { s.projectDirectory = nil }
        var prompts = [String]()
        p.approve = { q in
            prompts.append(q)
            if mode == "stop" { p.halt() }
            if mode == "moved" { s.projectDirectory = dir.deletingLastPathComponent() }
            return mode != "no" && !q.lowercased().contains("git push")
        }
        let o = await p.run("Run the tests and push if they pass", quick: mode == "preview", direct: true)
        #expect(s.did.isEmpty && brain.asked.isEmpty)
        if ["missing", "preview"].contains(mode) { #expect(prompts.isEmpty && (mode == "preview" ? o == nil : o?.status == .ask)); return }
        #expect(prompts.first?.contains("npm test") == true)
        if mode == "passed" {
            #expect(prompts.count == 2 && prompts.last?.contains("git push") == true && o?.status == .declined)
        } else {
            #expect(prompts.count == 1 && !prompts[0].contains("git push"))
            if mode == "failed" { #expect(o?.status == .fail && o?.say.contains("7") == true) }
            if mode == "no" { #expect(o?.status == .declined) }
            if mode == "stop" { #expect(o?.status == .stopped) }
            if mode == "moved" { #expect(o?.status == .fail) }
        }
    }
}

import AppKit
import Foundation

public enum DoctorMac {
    public static func selectedInput() -> Doctor.Input? { SpeakersMac.selectedInput() }

    /// Codex says how it is signed in, in words. It gives no key away. Nothing is asked of a model.
    public static func codex() async -> Doctor.Sign {
        guard let exe = Program.find("codex"), let p = try? Program(exe, ["login", "status"], drop: ["OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN"]) else { return .unknown }
        let late = Task { try await Task.sleep(for: .seconds(10)); p.kill() }
        defer { late.cancel() }
        var said = ""
        while let l = await p.line() { said += l + "\n" }
        for _ in 0..<50 where p.running { try? await Task.sleep(for: .milliseconds(20)) }
        try? await Task.sleep(for: .milliseconds(60))           // what it wrote as an error comes by another way
        let all = (said + p.said).lowercased()
        if all.contains("not logged in") { return .no }
        if all.contains("api key") { return .key }
        return all.contains("logged in") ? .yes : .unknown
    }
}

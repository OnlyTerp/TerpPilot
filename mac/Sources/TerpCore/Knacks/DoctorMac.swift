import AppKit
import Foundation

public enum DoctorMac {
    public static func selectedInput() -> Doctor.Input? { SpeakersMac.selectedInput() }

    /// Codex says how it is signed in, in words. It gives no key away. Nothing is asked of a model.
    public static func codex() async -> Doctor.Sign {
        guard let exe = Program.find("codex"), let p = try? Program(exe, ["login", "status"], drop: CodexBrain.keys) else { return .unknown }
        let late = Task { try await Task.sleep(for: .seconds(10)); p.kill() }
        defer { late.cancel() }
        var said = ""
        while let l = await p.line() { said += l + "\n" }
        for _ in 0..<50 where p.running { try? await Task.sleep(for: .milliseconds(20)) }
        try? await Task.sleep(for: .milliseconds(60))           // what it wrote as an error comes by another way
        return codexStatus(said + p.said)
    }
    static func codexStatus(_ text: String) -> Doctor.Sign {
        let all = text.lowercased()
        if all.contains("not logged in") { return .no }
        if all.contains("api key") { return .key }
        return Rule(#"^\s*logged in (?:using|with|via) chatgpt\b"#, .anchorsMatchLines).has(all) ? .yes : .unknown
    }

    /// The planner requires its own model even if the hard-question model is set.
    public static func claude(_ facts: inout Doctor.Facts, steps: String, questions: String,
                              status: () async -> Doctor.Sign = { await ClaudeBrain.login.status() }) async {
        let model = ClaudeBrain.Role.steps.model(steps: steps, questions: questions)
        guard !ClaudeBrain.modelName(model).isEmpty else {
            facts.trouble = "Model for steps is empty. Enter a Claude Code model in Settings under Brain."
            return
        }
        facts.untried = true
        facts.signed = await status()
    }
}

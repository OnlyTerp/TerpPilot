import Foundation
import Testing
@testable import TerpCore

@Suite struct MacNext {
    @Test func uncommonRequestReachesPlannerOnlyAfterFinalWords() async throws {
        let s = Fake([Row(id: 3, kind: .text, label: "Target: Fern")])
        let goal = "Which botanical name follows the colon in the target label?"
        let (p, brain) = pilot(Desk(s), [#"{"do":"answer","say":"Fern"}"#])
        let preview = await p.run(goal, quick: true, direct: true)
        #expect(preview == nil && brain.asked.isEmpty)
        let result = await p.run(goal, direct: true)
        let question = try #require(brain.asked.first)
        #expect(question.contains(goal) && question.contains("Fern"))
        #expect(result?.status == .answer && result?.say == "Fern" && s.did.isEmpty)
        let api = WebBrain(maker: .openai, address: "http://127.0.0.1:30024/v1", key: "", model: "test-brain", rules: Prompts.planner, sees: false, steps: true)
        let request = try api.request(question, nil)
        let data = try #require(request.httpBody)
        let json = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
        let messages = try #require(json["messages"] as? [[String: String]])
        #expect(messages.last?["content"] == question && messages.first?["content"] == Prompts.planner)
        if ProcessInfo.processInfo.environment["MACNEXT_PROBE"] == "yes", let tmp = ProcessInfo.processInfo.environment["RUNNER_TEMP"] {
            try data.write(to: URL(fileURLWithPath: tmp).appendingPathComponent("request.json"))
        }
    }

    @Test(arguments: [
        ("com.apple.Terminal", "I'd like you to pop another tab open in the Terminal I'm working in", "New Tab"),
        ("com.apple.Terminal", "Give me a fresh shell tab in this very same Terminal window", "New Tab"),
        ("com.microsoft.VSCode", "Could you spin up a fresh terminal inside the VS Code workspace I'm in", "New Terminal"),
        ("org.godotengine.godot", "Playtest my full project from the Godot editor in front of me", "Run Project"),
        ("com.apple.Safari", "Put playback on pause for the video I'm watching in this browser tab", "Pause"),
        ("com.apple.Safari", "Get this video playing again on the current page", "Play")
    ]) func foregroundIntent(_ bundle: String, _ text: String, _ action: String) {
        let screen = Fake([]); screen.bundle = bundle; screen.isBrowser = bundle == "com.apple.Safari"
        #expect(FrontCommand.heard(text, screen)?.item == action)
    }

    @Test(arguments: ["Don't pause this video", "Pause the song in another tab", "Pause two videos", "Use the word pause in this video", "Pause this video if I leave", "Play and pause this video", "Pause the video and send a link"])
    func noExtraWords(_ text: String) {
        let screen = Fake([]); screen.isBrowser = true
        #expect(FrontCommand.heard(text, screen) == nil)
    }

    @Test func helperAndAgentAreNotArbitraryChats() {
        #expect(Helpers.asked("Get a new Codex coding agent to explain monads", []) == .start("explain monads", who: ["chatgpt"], compares: false))
        #expect(Helpers.asked("Use Claude as a background research helper to explain enums", []) == .start("explain enums", who: ["claude"], compares: false))
        var job = Helper(task: "explain monads", who: ["chatgpt"])
        #expect(Helpers.asked("How is my Codex agent doing", [job]) == .status(job.id))
        job.state = .done; job.answer = "One answer."
        #expect(Helpers.asked("Read me the Codex agent's answer", [job]) == .read(job.id))
        #expect(Helpers.asked("Ask my existing Codex session to explain monads", [job]) == nil)
        #expect(Helpers.asked("Start a new Claude coding agent to push my changes", []) == .cannot)
    }

    @Test func foregroundAndScope() {
        #expect(Knacks.asked("How many tabs are up in the browser window I'm looking at right now")?["act"] == "count tabs")
        #expect(Knacks.asked("Tile the window I'm using to fill the left half of this screen")?["at"] == "left half")
        #expect(WindowsOnly.notice("Keep checking in on my active Codex chats until I tell you to stop") != nil)
        #expect(Knacks.asked("Create an Apple Notes note titled Quartz and leave the body completely blank") == ["do":"notes", "how":"new", "name":"Quartz"])
    }

    @Test(arguments: ["Issue refund", "Refund order", "Return funds", "Charge card", "Send money", "Pay $50", "Cash out", "Transfer funds", "Add $40 to balance", "Redeem $6", "Deposit $10", "Continue for $9.99"])
    func moneyWaitsForTheUser(_ name: String) async {
        let s = Fake([Row(id: 3, kind: .button, label: name, web: true)])
        s.isBrowser = true; s.url = "https://example.org/billing"
        let (p, _) = pilot(Desk(s), [#"{"do":"click","id":3}"#])
        p.approve = { _ in false }
        let o = await p.run("Choose the indicated billing option", direct: true)
        #expect(o?.status == .declined && o?.askedApproval == true && s.did.isEmpty)
        #expect(Gate.press(Row(id: 4, kind: .link, label: name, url: "https://example.org/go", web: true), nil) != nil)
    }

    @Test func aNoStopsFollowingSteps() async {
        let s = Fake(form), (p, brain) = pilot(Desk(s), [#"{"do":"click","id":2}"# + "\n" + #"{"do":"click","id":3}"#, #"{"do":"click","id":3}"#])
        p.approve = { _ in false }
        let o = await p.run("Handle this outgoing message", direct: true)
        #expect(o?.status == .declined && brain.asked.count == 1 && s.did.isEmpty)
    }

    private final class Broken: Services {
        var commands = [String]()
        func facts() -> String { "" }
        func serve(_ step: Step, _ screen: Screen?) throws -> String {
            let command = step.string("command") ?? step.act
            commands.append(command)
            if commands.count == 1 { throw Failed("exit 7", printed: "one test failed") }
            return ""
        }
    }

    @Test(arguments: [#"{"do":"run","command":"git push"}"#, #"{"do":"click","id":2}"#])
    func noDeliveryOnTheRepairTurn(_ next: String) async {
        let s = Fake(form), broken = Broken()
        let (p, _) = pilot(Desk(s), [#"{"do":"run","command":"swift test"}"#, next, #"{"do":"done","say":"all fine"}"#], broken)
        p.approve = { _ in true }
        let o = await p.run("Verify the release before sharing it", direct: true)
        #expect(broken.commands == ["swift test"] && s.did.isEmpty && o?.status != .done)
    }

    @Test(arguments: ["pkill Notes", "killall Safari", "swift test; git push", "npm test || git push"])
    func noPlannerSubstitution(_ command: String) async {
        let service = Broken(), (p, _) = pilot(Desk(Fake(form)), [#"{"do":"run","command":"\#(command)"}"#], service)
        p.approve = { _ in true }
        _ = await p.run("Verify the release before sharing it", direct: true)
        #expect(service.commands.isEmpty)
    }
}

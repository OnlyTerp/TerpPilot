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
        let api = WebBrain(maker: .openai, address: "https://example.org/v1", key: "", model: "planner", rules: Prompts.planner, sees: false, steps: true)
        let request = try api.request(question, nil)
        let data = try #require(request.httpBody)
        let json = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
        let messages = try #require(json["messages"] as? [[String: String]])
        #expect(messages.last?["content"] == question && messages.first?["content"] == Prompts.planner)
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

    @Test func playerLabelsCanDescribeTheVideoButNeverGuessAmongPlayers() throws {
        let s = Fake([Row(id: 1, kind: .button, label: "Pause video", web: true)])
        s.isBrowser = true; s.url = "https://example.org/watch"
        let p = FrontCommand.playback("Pause", "Play")
        #expect(try p.target(s)?.id == 1)
        let proof = try #require(p.proof(s, id: 1))
        s.rows[0].label = "Play video (k)"
        #expect(proof() != nil)
        s.rows.append(Row(id: 2, kind: .button, label: "Pause", web: true))
        #expect(throws: Trouble.self) { try p.target(s) }
        #expect(proof() == nil)
    }

    @Test func newNamedHelperUnderstandsSpokenSetupWithoutForwardingIt() {
        #expect(Helpers.asked("Launch a brand new Codex coding agent and have it explain eclipses", []) == .start("explain eclipses", who: ["chatgpt"], compares: false))
        #expect(Helpers.asked("I'd like a new Claude research helper asked directly to explain eclipses", []) == .start("explain eclipses", who: ["claude"], compares: false))
        #expect(Helpers.asked("Kick off a fresh Codex agent that explains eclipses", []) == .start("explains eclipses", who: ["chatgpt"], compares: false))
        #expect(Helpers.asked("Send a brand new Claude helper a request to explain this screen", []) == .cannot)
        #expect(Helpers.asked("Send a new Claude helper my files to explain eclipses", []) == .cannot)
    }

    @Test func helperAndAgentAreNotArbitraryChats() {
        #expect(Helpers.asked("In a fresh chat ask Claude as a research helper to explain red giants", []) == .start("explain red giants", who: ["claude"], compares: false))
        #expect(Helpers.asked("Start a fresh chat with a Claude helper to explain this screen", []) == .cannot)
        #expect(Helpers.asked("In a new chat ask the Claude and Codex helper to explain stars", []) == .cannot)
        #expect(Helpers.asked("A new Claude helper to explain polar orbits", []) == .start("explain polar orbits", who: ["claude"], compares: false))
        #expect(Helpers.asked("Via a new unrecognized channel ask Claude as a helper to explain polar orbits", []) == .cannot)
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
        #expect(Gate.reach([name], on: name, playing: true) != nil)
    }

    @Test(arguments: ["Rembourser", "Rückerstattung bestätigen", "Emitir un reembolso", "Reembolsar", "Emetti rimborso", "Confirm withdrawal", "Issue payout", "Pay out", "Withdraw all", "Release escrow", "Send a tip", "Stake max"])
    func otherMoneyControls(_ text: String) {
        #expect(Gate.press(Row(id: 1, kind: .button, label: text, web: true), nil) != nil)
    }

    @Test(arguments: ["Refund policy", "Refunds", "Refund status", "Refund history", "Payout history"])
    func informationIsNotAnOrder(_ text: String) {
        #expect(Gate.press(Row(id: 1, kind: .link, label: text, url: "https://example.org/help", web: true), nil) == nil)
    }

    @Test(arguments: ["cmd+q", "q+cmd"])
    func unnamedQuitIsNotAnApproval(_ keys: String) {
        let s = Fake([]); s.app = "Safari"
        let step = Step(["do":"key", "keys": keys])
        #expect(Gate.ruledOut(step, s, goal: "dismiss this") != nil)
        #expect(Gate.ruledOut(step, s, goal: "quit Mail") != nil)
        #expect(Gate.ruledOut(step, s, goal: "please quit Safari") == nil)
    }

    @Test func importedMeaningsStayWithTheirOwners() {
        #expect(Helpers.asked("Give me a progress report on my coding agents", []) == .status(nil))
        #expect(WordSense.match("Kindly nudge this page upwards a bit", [.up, .down]) == "up")
        #expect(WordSense.match("Nudge this page upwards by seven lines", [.up, .down]) == nil)
        #expect(WordSense.match("roll back the most recent edit", [.undo]) == "undo")
        #expect(WordSense.match("go back one page", [.back]) == "back")
        #expect(WordSense.match("pause this song", [.pause]) == "pause")
        let screen = Fake([]); screen.isBrowser = true
        #expect(FrontCommand.heard("pause this song", screen) == nil)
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

    @Test func noSendAfterThePrecedingControlFailed() async {
        let s = Fake(form), (p, _) = pilot(Desk(s), [#"{"do":"click","id":99}"#, #"{"do":"click","id":2}"#, #"{"do":"done","say":"sent"}"#])
        p.approve = { _ in true }
        let result = await p.run("Review a required attachment before mailing", direct: true)
        #expect(s.did.isEmpty && result?.status != .done)
    }

    @Test func aMenuAndItsShortcutAreNotTwoNewTabs() async {
        let s = Fake([]), service = Broken()
        s.app = "Terminal"; s.bundle = "com.apple.Terminal"; s.menus = [["Shell", "New Tab"]]
        let first = #"{"do":"menu","path":["Shell","New Tab"]}"# + "\n" + #"{"do":"look"}"#
        let (p, _) = pilot(Desk(s), [first, #"{"do":"pc","act":"new tab"}"#], service)
        let o = await p.run("Give my next shell command a fresh spot in the same workspace", direct: true)
        #expect(s.did == ["menu Shell/New Tab"] && service.commands.isEmpty)
        #expect(o?.status == .unproven && o?.say.contains("didn't try again") == true)
    }
    @Test func aPageIsNotTheSystemMediaKey() async {
        let s = Fake([]), service = Broken()
        s.isBrowser = true; s.bundle = "com.apple.Safari"; s.url = "https://example.org"
        let (p, brain) = pilot(Desk(s), [#"{"do":"pc","act":"pause"}"#], service)
        let o = await p.run("Could you interrupt the documentary in this tab for a moment?", direct: true)
        #expect(!brain.asked.isEmpty && service.commands.isEmpty && o?.status == .fail)
        #expect(o?.say.contains("different player") == true)
    }
    @Test(arguments: ["pkill Notes", "killall Safari", "swift test; git push", "npm test || git push"])
    func noPlannerSubstitution(_ command: String) async {
        let service = Broken(), (p, _) = pilot(Desk(Fake(form)), [#"{"do":"run","command":"\#(command)"}"#], service)
        p.approve = { _ in true }
        _ = await p.run("Verify the release before sharing it", direct: true)
        #expect(service.commands.isEmpty)
    }
}

import Testing
@testable import TerpCore

@Suite struct MacFreshCommands {
    @Test func onlyTheReplacementBriefGoesToANewHelper() throws {
        let order = try #require(Helpers.asked("Start a Codex agent to explain databases. No, scratch that, ask a new Claude research helper to explain the tides.", []))
        guard case .start(let task, let who, _) = order else { Issue.record("No helper was started"); return }
        #expect(who == ["claude"] && task.contains("tides") && !task.contains("databases"))
    }

    @Test func aGenericTabPlanStillVerifiesTheTerminalWindow() async {
        let s = Fake([Row(id: 1, kind: .tab, label: "shell", selected: true)])
        s.app = "Terminal"; s.bundle = "com.apple.Terminal"; s.menus = [["Shell", "New Tab"]]
        s.onReadAll = {
            if $0.did == ["menu Shell/New Tab"], $0.rows.count == 1 {
                $0.rows[0].selected = false
                $0.rows.append(Row(id: 2, kind: .tab, label: "shell", selected: true))
            }
        }
        let (p, brain) = pilot(Desk(s), [#"{"do":"pc","act":"new tab"}"#])
        let result = await p.run("Could you throw another tab into that Terminal window?", direct: true)
        #expect(brain.asked.count == 1 && result?.status == .done)
        #expect(s.did == ["menu Shell/New Tab"] && s.rows.last?.selected == true)
    }

    @Test func aCorrectionCannotCloseTabsBeforeCountingThem() async {
        let s = Fake([Row(id: 1, kind: .tab, label: "News", selected: true), Row(id: 2, kind: .tab, label: "Search")])
        s.isBrowser = true; s.bundle = "com.apple.Safari"; s.app = "Safari"; s.url = "https://example.org/"
        let services = MacServices(store: temporary(), practice: true)
        defer { withExtendedLifetime(services) {} }
        let (p, brain) = pilot(Desk(s), [], services)
        let reply = await p.run("Close all tabs, forget that, count the open tabs in this browser window.", direct: true)
        #expect(brain.asked.isEmpty && s.did.isEmpty)
        #expect(reply?.say.contains("2") == true && s.rows.count == 2)
    }

    @Test func onlyBuildNotRunOrArchive() async {
        for consent in [false, true] {
            let s = Fake([])
            s.bundle = "com.apple.dt.Xcode"; s.app = "Xcode"; s.title = "Lamp"
            s.menus = [["Product", "Build"], ["Product", "Run"], ["Product", "Archive"]]
            s.onReadAll = { if !$0.did.isEmpty { $0.rows = [Row(id: 7, kind: .text, label: "Build Succeeded")] } }
            let (p, brain) = pilot(Desk(s), [])
            var questions = [String]()
            p.approve = { questions.append($0); return consent }
            let goal = "Run my project. Wait, scratch that, build the project in Xcode."
            let preview = await p.run(goal, quick: true, direct: true)
            #expect(preview == nil && questions.isEmpty && s.did.isEmpty)
            let result = await p.run(goal, direct: true)
            #expect(questions.count == 1 && questions.first?.contains("Lamp") == true)
            #expect(result?.status == (consent ? .done : .declined))
            #expect(brain.asked.isEmpty && s.did == (consent ? ["menu Product/Build"] : []))
        }
    }

    @Test func noRepeatAfterStaleEvidenceOrMissingCommand() async {
        let s = Fake([Row(id: 4, kind: .text, label: "Render Result")])
        s.app = "Blender"; s.bundle = "org.blenderfoundation.blender"
        s.menus = [["Render", "Render Image"], ["Render", "Render Animation"]]
        let (p, brain) = pilot(Desk(s), [])
        let first = await p.run("Render a still image in Blender", direct: true)
        #expect(first?.status == .unproven && s.did == ["menu Render/Render Image"])
        s.menus.append(["Render", "Render Image"])
        let second = await p.run("Render a still image in Blender", direct: true)
        #expect(second?.status == .fail && s.did.count == 1 && brain.asked.isEmpty)
    }

    @Test func literalTextConditionsAndNegativesAreNotAReplacement() {
        for text in ["Type run Blender, scratch that, build in Xcode", "Open a note called Scratch that, open Terminal", "Run it if ready, cancel that, run the tests", "Ask about ‘scratch that, build in Xcode’"] {
            #expect(Reflexes.revised(text) == nil)
        }
        let s = Fake([]); s.bundle = "com.apple.dt.Xcode"
        for text in ["Don't build the current project", "Build in Xcode and then run", "Build in Xcode if tests pass", "Build in Xcode with a different scheme"] {
            #expect(FrontCommand.heard(text, s) == nil)
        }
    }
}

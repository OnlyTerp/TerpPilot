import Foundation
import Testing
@testable import TerpCore

@Suite struct MacParity {
    @Test(arguments: [
        "Watch my Codex sessions for project Atlas until I say stop", "Handle my sessions while I'm gone",
        "Tell Claude Code to fix the build", "Hey OMP, check the build", "Go to the login one in Tern",
        "Give Codex what Claude just said", "Catch me up on Codex", "What did you tell Codex?",
        "Send this to my phone: buy milk", "Watch me do this: send the weekly report", "Make a lesson out of that",
        "Cut the first ten seconds off my last recording and add subtitles", "Make three short vertical clips of the best parts",
        "Switch to the BRB scene in OBS", "Am I live in OBS?", "Tell me when they say my name", "Take notes on this call",
        "What did we decide on this call?", "Put captions on this video", "Translate this Spanish stream into English",
        "Follow this video with me", "Close the duplicate tabs", "Close everything except my mail and this one",
        "Count my hours", "Turn on the magnifier", "Click when I rest the mouse", "Show me what the agent changed",
        "Let me count into this table", "I'll do the first one, you do the rest", "What did I say yes to today?",
        "Be silent from now on", "Back up my documents every Sunday", "What have you noticed?",
        "How much of my plan have I used?", "Read my notifications", "Install the Obsidian add-on",
        "Connect Roblox Studio", "Show me before and after", "Tell me when I respawn", "Make a pie chart of this",
        "How many tabs do I have open across all windows?", "Make a skill out of what we just did"
    ]) func missingIntegrationIsNotAPlannerGuess(_ words: String) async {
        let s = Fake(form), d = Desk(s), (p, brain) = pilot(d, [#"{"do":"answer","say":"Done"}"#])
        let o = await p.run(words, direct: true)
        #expect(o?.status == .fail && o?.say.contains("Windows") == true && o?.aloud == true)
        #expect(brain.asked.isEmpty && s.did.isEmpty && d.did.isEmpty)
    }

    @Test func dataIsNotACommand() async {
        let (p, brain) = pilot(Desk(Fake(form)), [#"{"do":"answer","say":"A quotation."}"#])
        let o = await p.run("Explain the sentence ‘close the duplicate tabs’", direct: true)
        #expect(o?.status == .answer && !brain.asked.isEmpty)
        #expect(Helpers.asked("Type ask Claude as a helper to explain TCP", []) == nil)
        #expect(Helpers.asked("Ask Claude as a helper to run the build", []) == .cannot)
    }

    @Test func oneNamedHelperIsNotAnExistingSession() {
        #expect(Helpers.asked("Ask Claude as a helper to explain TCP", []) == .start("explain TCP", who: ["claude"], compares: false))
        #expect(Helpers.asked("Have Codex as a research helper compare Swift and Kotlin", []) == .start("compare Swift and Kotlin", who: ["chatgpt"], compares: false))
        #expect(Helpers.asked("Ask Codex to change my files", []) == nil)
    }

    @Test(arguments: [
        ("com.apple.Terminal", "Open a new terminal tab", "Shell", "New Tab"),
        ("com.apple.Terminal", "New terminal window", "Shell", "New Window"),
        ("com.microsoft.VSCode", "New terminal here", "Terminal", "New Terminal"),
        ("com.microsoft.VSCode", "Open the command palette", "View", "Command Palette…"),
        ("com.microsoft.VSCode", "Go to the definition", "Go", "Go to Definition"),
        ("org.godotengine.godot", "Run it", "Run", "Run Project"),
        ("org.godotengine.godot", "Play this scene", "Run", "Run Current Scene")
    ]) func useOnlyTheFrontAppsCommand(_ bundle: String, _ words: String, _ menu: String, _ item: String) async {
        let s = Fake(form); s.bundle = bundle; s.menus = [[menu, item], ["History", item]]
        let (p, brain) = pilot(Desk(s), [])
        p.approve = { _ in true }
        let o = await p.run(words, direct: true)
        #expect(s.did == ["menu \(menu)/\(item)"] && brain.asked.isEmpty)
        #expect(o?.say.contains(item) == true && o?.status != .done)
    }

    @Test(arguments: ["missing", "duplicate", "wrong app", "declined", "changed", "prefix"])
    func neverGuessOrRepeatARun(_ mode: String) async {
        let s = Fake(form); s.bundle = mode == "wrong app" ? "other.app" : "org.godotengine.godot"
        let command = ["Run", "Run Project"]
        s.menus = mode == "missing" ? [] : mode == "duplicate" ? [command, command] : [command]
        let (p, brain) = pilot(Desk(s), [])
        var asked = 0
        p.approve = { _ in asked += 1; if mode == "changed" { s.title = "Other project" }; return mode != "declined" }
        let o = await p.run("Run the project in Godot", quick: mode == "prefix", direct: true)
        #expect(s.did.isEmpty && brain.asked.isEmpty)
        if mode == "prefix" { #expect(o == nil) }
        else if mode == "declined" { #expect(asked == 1 && o?.status == .declined) }
        else { #expect(o?.status == .fail && o?.say.isEmpty == false) }
    }

    @Test func godotToolbarMustChange() async {
        let s = Fake([Row(id: 7, kind: .button, label: "Run Project")]); s.bundle = "org.godotengine.godot"
        let (p, brain) = pilot(Desk(s), []); var asked = 0
        p.approve = { _ in asked += 1; return true }
        let o = await p.run("Play the project", direct: true)
        #expect(asked == 1 && s.pressed == [7] && brain.asked.isEmpty)
        #expect(o?.status == .unproven && o?.say.contains("Run Project") == true)
    }

    @Test func unknownPlaybackNeverToggles() {
        for action in ["play", "pause"] { #expect(MacServices.leftAlone(action, nil) != nil) }
    }

    @Test(arguments: ["ok", "ignored", "ambiguous", "already", "partial"])
    func browserVideoIsNotAGlobalToggle(_ mode: String) async {
        let s = Fake([Row(id: 3, kind: .button, label: mode == "already" ? "Play" : "Pause", web: true)])
        s.isBrowser = true; s.bundle = "com.apple.Safari"; s.url = "https://example.org/video"
        if mode == "ambiguous" { s.rows.append(Row(id: 4, kind: .button, label: "Pause", web: true)) }
        s.partial = mode == "partial"
        if mode == "ok" { s.onPress = { page, _ in page.rows[0].label = "Play" } }
        let (p, brain) = pilot(Desk(s), [])
        let o = await p.run("Pause this video", direct: true)
        #expect(s.pressed == (["ok", "ignored"].contains(mode) ? [3] : []))
        #expect(brain.asked.isEmpty && o?.say.isEmpty == false)
        if mode == "ok" { #expect(o?.status == .done) }
        else if mode == "ignored" { #expect(o?.status == .unproven) }
        else { #expect(o?.status != .done) }
    }

    @Test func tabCountRequiresTheWholeStrip() throws {
        let s = Fake([Row(id: 1, kind: .tab, label: "Inbox", selected: true)])
        s.isBrowser = true; s.partial = true
        let step = Step(["do": "browse", "act": "count tabs"]), moment = Moment(screen: s, store: temporary())
        #expect(throws: Trouble.self) { try BrowsingKnack().serve(step, moment) }
        s.onNativeTabs = { $0.rows + [Row(id: 2, kind: .tab, label: "Work", selected: false)] }
        #expect(try BrowsingKnack().serve(step, moment).contains("2 tabs"))
        #expect(Knacks.asked("What's my tab count?")?["act"] == "count tabs")
    }

    @Test func windowAndNotesKeepTheirTarget() {
        #expect(Knacks.asked("Dock the current window to the left half") == ["do": "place", "at": "left half"])
        #expect(Knacks.asked("Snap the active window to the right half") == ["do": "place", "at": "right half"])
        #expect(Knacks.asked("Make an Apple note called Sprint") == ["do": "notes", "how": "new", "name": "Sprint"])
        #expect(Knacks.asked("In Apple Notes, create a note called Sprint that says ship Friday") == ["do": "notes", "how": "new", "name": "Sprint", "text": "Ship Friday"])
        #expect(Knacks.asked("Make an Apple note called Sprint and open Mail") == nil)
        #expect(Knacks.asked("Make an Obsidian note called Sprint") == nil)
    }
}

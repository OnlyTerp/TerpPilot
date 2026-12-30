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

    @Test(arguments: [
        "What's waiting?", "Do the last one first", "Give me more time to speak", "When Sam writes read it to me",
        "Do this for everybody in that sheet", "What did you learn from me?", "What did I miss in my notifications?",
        "Take a screenshot of this window", "Give this error to Claude and have it fix it", "Have Codex look at it",
        "Run git status in this window and tell me what it says", "Do I have anything not pushed?",
        "Which scenes use the coin?", "Add a dash button put it on shift", "Read the latest Unreal editor log",
        "Walk me through my changes", "Why is the build red?", "Start a new project in Roblox Studio",
        "Share this window", "Clip that", "Search my Work vault for Roadmap 42", "Turn off the office lights",
        "Close all the YouTube tabs", "Load the TerpPilot Windows shortcut book",
        "I spent 12.50 on lunch", "I lent Sam my drill until Friday", "Make a checklist called packing",
        "Eight rounds of forty seconds work and twenty rest", "Keep score for Sam and Alex",
        "Track running for me as a habit", "Keep track of when I water the plants", "Give Anna and Ben two minutes each",
        "How is the air quality in Lisbon?", "What have I copied today?", "Start a pomodoro",
        "Start the practice world with my Minecraft teammate", "Blender move this up two meters",
        "Where did I see that article about heat pumps?", "Go on with the lighthouse book where we stopped yesterday"
    ]) func missingServiceStopsBeforeItsFirstStep(_ words: String) async {
        let s = Fake(form), d = Desk(s), (p, brain) = pilot(d, [#"{"do":"answer","say":"Done"}"#])
        let o = await p.run(words, direct: true)
        #expect(o?.status == .fail && o?.say.contains("Windows") == true && o?.aloud == true)
        #expect(brain.asked.isEmpty && s.did.isEmpty && d.did.isEmpty)
    }

    @Test(arguments: [
        "Start a new note in Apple Notes, title it Atlas, no body text?",
        "Add a new Apple Notes note, the title should be exactly Atlas, and don't write anything in the body.",
        "Create a fresh note titled Atlas with nothing in it in Apple Notes",
        "In Apple Notes, add a note named Atlas and leave it blank",
        "Open Apple Notes and create a fresh note titled Atlas with nothing in it",
        "Make a note in Apple Notes with the exact title Atlas and no body",
        "New blank note in Apple Notes called Atlas"
    ]) func titleInstructionsAreNotBodyText(_ text: String) {
        #expect(Knacks.asked(text) == ["do": "notes", "how": "new", "name": "Atlas"])
        #expect(Reflexes.kept(text) == nil)
    }

    @Test(arguments: [
        "Start a note in Apple Notes title it",
        "Make a note in Apple Notes and send my files",
        "Create a note in Apple Notes named Atlas then publish it",
        "Make a note in Apple Notes called Atlas not Alpha",
        "Create a note in Apple Notes called Atlas and no body. Open Mail."
    ]) func noUncertainWrite(_ text: String) {
        #expect(Knacks.asked(text) == nil)
        #expect(Reflexes.kept(text) == nil)
    }

    @Test(arguments: [
        ("com.apple.Terminal", "With Apple Terminal focused, create a new terminal tab, not a window.", "Shell", "New Tab"),
        ("com.apple.Terminal", "Terminal's active, so make a new tab in there. Don't open a separate window.", "Shell", "New Tab"),
        ("com.microsoft.VSCode", "With VS Code focused, open a new integrated terminal in this editor.", "Terminal", "New Terminal"),
        ("com.microsoft.VSCode", "VS Code's up, so start a new integrated terminal in this editor window.", "Terminal", "New Terminal"),
        ("org.godotengine.godot", "With Godot focused, start running the entire game project, not just a scene.", "Run", "Run Project"),
        ("org.godotengine.godot", "Godot's in front, so run the whole project for me, not only the current scene.", "Run", "Run Project")
    ]) func spokenScopeIsNotANewAction(_ bundle: String, _ words: String, _ menu: String, _ item: String) async {
        let s = Fake(form); s.bundle = bundle; s.menus = [[menu, item]]
        let (p, brain) = pilot(Desk(s), [])
        p.approve = { _ in true }
        let o = await p.run(words, direct: true)
        #expect(s.did == ["menu \(menu)/\(item)"] && brain.asked.isEmpty)
        #expect(o?.status == .unproven)
        if menu == "Run" { #expect(o?.askedApproval == true) }
    }

    @Test(arguments: [
        ("Open a tab in the Apple Terminal window that's in front", "New Tab"),
        ("In the frontmost Terminal window, make me a new tab", "New Tab"),
        ("Open a new integrated terminal in the VS Code window that's already open", "New Terminal"),
        ("Play the active Godot project instead of just running the current scene", "Run Project"),
        ("Start the entire project in the active Godot editor. Not just this scene", "Run Project")
    ]) func scopeCanFollowTheCommand(_ text: String, _ item: String) {
        #expect(FrontCommand.heard(text, nil)?.item == item)
    }

    @Test(arguments: [
        "Don't open a new tab in Apple Terminal",
        "Open another window in Terminal, not a window",
        "Open a tab in Terminal if there isn't one",
        "In Godot, run the current scene instead of just the current scene",
        "Run the project in Godot and then play the scene",
        "Read me the words ‘Run the game in Godot’"
    ]) func qualificationsDoNotAuthorizeAnAction(_ text: String) {
        #expect(FrontCommand.heard(text, nil) == nil)
    }

    @Test func watchSessionsIsNotWatchingAnAppWindow() {
        #expect(WindowsOnly.notice("Until I say stop, watch all open Codex sessions")?.contains("Windows") == true)
        #expect(WindowsOnly.notice("Keep monitoring all the existing chats in Codex until I stop you")?.contains("Windows") == true)
        #expect(WindowsOnly.notice("Watch this window for the words build succeeded") == nil)
        #expect(WindowsOnly.notice("What is ChatGPT?") == nil)
    }

    @Test func helperMustBeNamedAndTextOnly() {
        #expect(Helpers.asked("Claude, my research helper, please explain macros", []) == .start("explain macros", who: ["claude"], compares: false))
        #expect(Helpers.asked("Hey Claude, as my research helper, run this project", []) == .cannot)
        #expect(Helpers.asked("Use Claude as my helper to explain this page", []) == .cannot)
    }

    @Test func frontTabVideoIsNotGlobalMedia() {
        let s = Fake(form); s.isBrowser = true
        #expect(FrontCommand.heard("Pause the web video playing in my foreground browser tab", s)?.item == "Pause")
        #expect(FrontCommand.heard("Pause playback of the video in the frontmost tab", s)?.item == "Pause")
        #expect(FrontCommand.heard("Pause the video in my other browser window", s) == nil)
    }

    @Test func otherNaturalCommands() {
        #expect(Helpers.asked("Hey Claude, as a research helper, can you explain recursion to me?", []) == .start("explain recursion to me?", who: ["claude"], compares: false))
        #expect(Helpers.asked("Ask Claude in its research helper role to explain recursion", []) == .start("explain recursion", who: ["claude"], compares: false))
        #expect(Helpers.asked("As a research helper, explain recursion", []) == nil)
        #expect(Knacks.asked("Count the open tabs of this browser window")?["act"] == "count tabs")
        #expect(Knacks.asked("Count how many tabs I've got open in this window")?["act"] == "count tabs")
    }

    private final class NotesRecorder: Services {
        var steps: [Step] = []
        func serve(_ step: Step, _ screen: Screen?) throws -> String { steps.append(step); return "" }
        func facts() -> String { "" }
    }

    @Test func blankNoteGoesToNotesOnceWithoutBody() async throws {
        let service = NotesRecorder(), s = Fake(form), d = Desk(s), (p, brain) = pilot(d, [], service)
        let outcome = await p.run("Hey, can you start a new note in Apple Notes, title it Atlas, no body text?", direct: true)
        let made = try #require(service.steps.first)
        #expect(made.act == "notes" && made.string("how") == "new")
        #expect(made.string("name") == "Atlas" && made.string("text") == nil && made.string("selection") == nil)
        #expect(service.steps.count == 1 && outcome?.status == .done && brain.asked.isEmpty && s.did.isEmpty && d.did.isEmpty)
    }

    @Test func instructionsAreNeverAppleEntryText() throws {
        let note = try #require(Knacks.asked("Create a note in Apple Notes, call it Travel, body book the train"))
        #expect(note == ["do": "notes", "how": "new", "name": "Travel", "text": "Book the train"])
        let ack = ApplesKnack().told(Step(note))
        #expect(ack.contains("Travel") && ack.contains("Book the train"))
    }

    @Test func remindersUseTheSpokenTitle() {
        let reminder = Knacks.asked("Add a reminder called Water plants with no body to Apple Reminders")
        #expect(reminder == ["do": "reminders", "how": "add", "text": "Water plants"])
        #expect(Knacks.asked("In Apple Reminders add a reminder title it Call Jo")?["text"] == "Call Jo")
    }

    @Test func calendarApprovalNamesTheActualEvent() throws {
        let event = try #require(Knacks.asked("Add an event called Design review with no body to my calendar tomorrow at noon"))
        #expect(event["do"] == "event" && event["title"] == "Design review")
        #expect(CalendarKnack().question(Step(event), spoken: "")?.contains("“Design review”") == true)
    }

    @Test(arguments: [
        "Make a note in Apple Notes called April in the folder Family",
        "In Apple Notes create a note called Plans that says Book flights and pin it",
        "Add a reminder called Water plants and pin it to Apple Reminders",
        "Add an event called Review in the folder Family to my calendar tomorrow at noon"
    ]) func noFallbackToTheWrongFolderOrPin(_ text: String) async {
        #expect(Knacks.asked(text) == nil)
        let service = NotesRecorder(), s = Fake(form), d = Desk(s), (p, brain) = pilot(d, [#"{"do":"answer","say":"Done"}"#], service)
        let o = await p.run(text, direct: true)
        #expect(o?.status == .fail && o?.say.isEmpty == false && o?.aloud == true)
        #expect(service.steps.isEmpty && brain.asked.isEmpty && s.did.isEmpty && d.did.isEmpty)
    }

    @Test func aMentionIsNotANoteReceipt() {
        #expect(!ApplesKnack.holds("Plan\nextra body", "Plan"))
        #expect(!ApplesKnack.holds("Planet", "Plan"))
        #expect(!ApplesKnack.holds("MyPlan", "Plan"))
        #expect(!ApplesKnack.holds("Plan\nCost $100", "Plan\nCost $10"))
        #expect(!ApplesKnack.holds("Plan\nReady?", "Plan\nReady!"))
        #expect(ApplesKnack.holds("Plan\nCost $10\n", "Plan\nCost $10"))
    }

    @Test(arguments: ["Make a note in Apple Notes titled Project or Product", "Make a note in Apple Notes entitled Atlas and change it to Beta", "Create a note in Apple Notes called Atlas but share it too"])
    func uncertainNameCannotReachThePlanner(_ text: String) async {
        let service = NotesRecorder(), s = Fake(form), d = Desk(s), (p, brain) = pilot(d, [#"{"do":"answer","say":"Done"}"#], service)
        let o = await p.run(text, direct: true)
        #expect(o?.status == .ask && o?.say.contains("Apple Notes") == true)
        #expect(service.steps.isEmpty && brain.asked.isEmpty && s.did.isEmpty && d.did.isEmpty)
    }

    @Test func aNoteTitleIsNotAnInstructionOrMemory() {
        let request = "Make a note in Apple Notes titled Launch with no body"
        #expect(Knacks.asked(request) == ["do": "notes", "how": "new", "name": "Launch"])
        #expect(Reflexes.kept("Make a note in Apple Notes about the current sprint") == nil)
        #expect(Reflexes.kept("Make a note called Launch in Apple Notes and post it") == nil)
        #expect(Knacks.asked("Make a note called Launch in Apple Notes and post it") == nil)
        #expect(Knacks.asked("Create an empty note titled Launch in Apple Notes") == ["do": "notes", "how": "new", "name": "Launch"])
    }

    @Test func terminalAndGameReportOnlyWhatAppeared() async {
        let s = Fake([Row(id: 10, kind: .tab, label: "Shell", selected: true)])
        s.bundle = "com.apple.Terminal"; s.menus = [["Shell", "New Tab"]]
        s.onReadAll = { window in
            if !window.did.isEmpty && window.rows.count == 1 {
                window.rows[0].selected = false
                window.rows.append(Row(id: 11, kind: .tab, label: "Shell", selected: true))
            }
        }
        let (p, brain) = pilot(Desk(s), [])
        let tab = await p.run("Open another tab in Terminal", direct: true)
        #expect(tab?.status == .done && s.did == ["menu Shell/New Tab"] && brain.asked.isEmpty)

        let game = Fake([]); game.bundle = "org.godotengine.godot"; game.menus = [["Run", "Run Project"]]
        game.onReadAll = { window in
            if !window.did.isEmpty { window.rows = [Row(id: 5, kind: .button, label: "Stop Running Project (F8)")] }
        }
        let (runner, planner) = pilot(Desk(game), [])
        runner.approve = { _ in true }
        let play = await runner.run("Run it again", direct: true)
        #expect(play?.status == .done && play?.askedApproval == true && game.did == ["menu Run/Run Project"] && planner.asked.isEmpty)
    }

    @Test func rejectAPageChangeAndAnAmbiguousProject() async {
        let s = Fake([Row(id: 8, kind: .button, label: "Pause", web: true)])
        s.isBrowser = true; s.url = "https://example.org/a"; s.livePage = "https://example.org/b"
        let (p, brain) = pilot(Desk(s), [])
        let o = await p.run("Pause the video on this page", direct: true)
        #expect(o?.status == .fail && s.did.isEmpty && brain.asked.isEmpty)
        s.isBrowser = false; s.bundle = "org.godotengine.godot"
        s.rows = [Row(id: 7, kind: .button, label: "Run Project"), Row(id: 9, kind: .button, label: "Run Project (F5)")]
        let run = await p.run("Run the game", direct: true)
        #expect(run?.status == .fail && s.did.isEmpty && brain.asked.isEmpty)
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

    @Test(arguments: ["Tile the currently active window on the left half of the display", "Move the window in focus to the left side of the screen", "Snap my frontmost window so it fills the left half of my monitor", "Tile the window I'm using over the left half of the screen"])
    func foregroundIsNotAnAppName(_ text: String) {
        #expect(Knacks.asked(text) == ["do": "place", "at": "left half"])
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

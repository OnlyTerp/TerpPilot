import Foundation
import Testing
@testable import TerpCore

/// What went wrong with the built app in the real TextEdit, Finder, Terminal and Notes of a hosted Mac. The programs themselves are asked by Support/real.
@Suite struct MacRealTests {
    @Test(arguments: [
        ("Change Monday to Thursday", "Monday", "Thursday", false), ("please replace red wine with white wine everywhere", "red wine", "white wine", true), ("Correct Jon to John.", "Jon", "John", false),
        ("Change the word Lena to Mira in that note.", "Lena", "Mira", false), ("Please change every Berlin in this to Vienna.", "Berlin", "Vienna", true), ("Please change Berlin to Vienna everywhere it appears in this travel plan.", "Berlin", "Vienna", true),
    ]) func otherWords(_ t: String, _ from: String, _ to: String, _ all: Bool) { let w = Wording.heard(t); #expect(w?.from == from && w?.to == to && w?.all == all) }
    @Test(arguments: ["change the volume to 30", "change this to a list", "swap it with the other one", "change language to French", "change Monday", "replace the first line", "change Monday to Friday in the first line and the title", "replace the salad with bread and then save"])
    func notWords(_ t: String) { #expect(Wording.heard(t) == nil) }
    @Test func wholeWordsOnly() {
        #expect(Wording.places(of: "art", in: "Start the art, not Art") == [NSRange(location: 10, length: 3)])
        #expect(Wording.places(of: "monday", in: "Monday and Monday") .count == 2)
        #expect(Wording.places(of: "x", in: "").isEmpty)
        #expect(Wording.fitted("thursday", for: "Monday", said: "monday") == "Thursday"); #expect(Wording.fitted("iPhone", for: "Phone", said: "phone") == "iPhone")
    }
    @Test func wordsThatStandThereAreChangedAtOnce() {
        let s = Prose("The review is on Monday at ten.")
        #expect(find("Change Monday to Thursday", s) == .step(["do": "swap", "from": "Monday", "to": "Thursday", "all": ""]))
        #expect(find("Change Tuesday to Thursday", s) == nil)
    }
    private func find(_ t: String, _ s: Prose) -> Reflex? { Reflexes.find(t, screen: s, desktop: nil) { [] } }

    @Test(arguments: [
        ("Make a note called Paint colours that says hallway in sage green", ["do": "notes", "how": "new", "name": "Paint colours", "text": "Hallway in sage green"]),
        ("create a new note titled Trip", ["do": "notes", "how": "new", "name": "Trip"]),
    ]) func aNamedNoteIsOneInNotes(_ t: String, _ want: [String: String]) { #expect(Knacks.asked(t) == want); #expect(Reflexes.kept(t) == nil) }
    @Test func aFactIsStillRemembered() { #expect(Reflexes.kept("make a note that Ada likes tea")?.act == "remember") }

    @Test func aReminderWithTheAppInFront() {
        let want = ["do": "reminders", "how": "add", "text": "Call the dentist", "due": "2027-01-01 09:00"], heard = ["do": "alarm", "kind": "reminder", "at": "09:00", "on": "2027-01-01", "for": "to call the dentist"]
        #expect(ApplesKnack.inFront(heard) == want)
        for more in [["every": "45"], ["days": "daily"], ["cancel": "it"]] { let k = heard.merging(more) { $1 }; #expect(ApplesKnack.inFront(k) == k) }
        #expect(ApplesKnack.inFront(["do": "alarm", "at": "07:00"]) == ["do": "alarm", "at": "07:00"])
    }

    /// Shell, New Tab is a list of profiles in the real Terminal, and a window with one tab lists none.
    @Test func terminalOpensATabWithTheUsersProfile() async {
        let s = Fake([]); s.app = "Terminal"; s.bundle = "com.apple.Terminal"
        s.menus = [["Shell", "New Tab", "New Tab with Profile - Basic"], ["Shell", "New Tab", "Basic"], ["Shell", "New Tab", "Grass"]]; s.commands = ["cmd+t": "Shell/New Tab/New Tab with Profile - Basic"]
        s.onReadAll = { w in if !w.did.isEmpty { w.rows = [Row(id: 1, kind: .tab, label: "bash", selected: false), Row(id: 2, kind: .tab, label: "bash", selected: true)] } }
        let (p, brain) = pilot(Desk(s), [])
        #expect(await p.run("Open a new tab", direct: true)?.status == .done)
        #expect(s.did == ["menu Shell/New Tab/New Tab with Profile - Basic"] && brain.asked.isEmpty)
        s.did = []; s.rows = []; s.commands = ["cmd+t": "Shell/Something/Else"]; s.onReadAll = { _ in }
        #expect(await p.run("Open a new tab", direct: true)?.status != .done); #expect(s.did.isEmpty)
    }

    @Test(arguments: [2, 1]) func theNewTabIsAWindowOfItsOwn(_ shown: Int) async {
        let s = Fake([]), new = Fake((1...shown).map { Row(id: $0, kind: .tab, label: "bash", selected: $0 == shown) }), d = Desk(s)
        for w in [s, new] { w.app = "Terminal"; w.bundle = "com.apple.Terminal" }
        new.key = 7; s.menus = [["Shell", "New Tab"]]
        s.onRead = { if !$0.did.isEmpty { d.front = new } }
        let (p, _) = pilot(d, [])
        let o = await p.run("Open a new tab", direct: true)
        #expect(o?.status == (shown == 2 ? .done : .unproven), "\(o?.say ?? "")")
    }

    @Test func aCommandRunsWhereTheTerminalIs() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("terp-run-\(UUID().uuidString)").resolvingSymlinksInPath()
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true); defer { try? FileManager.default.removeItem(at: dir) }
        let s = Fake([]); s.bundle = "com.apple.Terminal"; s.projectDirectory = dir
        let own = MacServices(store: temporary()), step = try own.ready(Step(["do": "run", "command": "touch made.txt", "in": "/Users/ada/elsewhere"]), s, heard: false)
        #expect(step.string("in") == dir.path); #expect(Gate.grave(step)?.hasPrefix("Run this command in ") == true && Gate.grave(step)?.contains(dir.lastPathComponent + ":\ntouch made.txt") == true)
        _ = try own.serve(step, s); #expect(FileManager.default.fileExists(atPath: dir.path + "/made.txt"))
        s.projectDirectory = dir.deletingLastPathComponent(); #expect(throws: Trouble.self) { try own.serve(step, s) }          // it went elsewhere while the question stood there
        s.bundle = "com.apple.TextEdit"; #expect(try own.ready(step, s, heard: false).string("in") == nil)
    }

    /// The Save panel of the real TextEdit is a window of its own. When it closes, the document stands there under its new name.
    @Test func aClosedDialogGivesWayToItsWindow() async {
        let paper = Fake([Row(id: 1, kind: .text, label: "Untitled")]); paper.menus = [["File", "Save…"]]
        let panel = Fake([Row(id: 5, kind: .field, label: "Save As:"), Row(id: 6, kind: .button, label: "Save")]); panel.key = 9; panel.dialog = ["Save As:"]
        let d = Desk(paper)
        paper.onRead = { p in if p.did == ["menu File/Save…"], panel.pressed.isEmpty { d.front = panel } }
        panel.onPress = { _, _ in d.front = nil; paper.rows[0].label = "Groceries" }
        let (p, _) = pilot(d, [#"{"do":"menu","path":["File","Save…"]}"# + "\n" + #"{"do":"look"}"#,
                               #"{"do":"set","id":5,"value":"Groceries"}"# + "\n" + #"{"do":"click","id":6}"# + "\n" + #"{"do":"done","expect":[{"shows":"Groceries"}],"say":"Saved."}"#,
                               #"{"do":"click","id":6}"# + "\n" + #"{"do":"done","expect":[{"shows":"Groceries"}],"say":"Saved."}"#])
        p.approve = { _ in true }
        #expect(await p.run("Save this as Groceries")?.status == .done)
    }

    /// Pressed too soon, the real panel saved into Documents while it showed Desktop.
    @Test(arguments: ["Desktop", "Documents"]) func theDocumentSaysWhereItLies(_ went: String) async {
        let paper = Fake([Row(id: 1, kind: .text, label: "Untitled")]); paper.menus = [["File", "Save…"]]
        let panel = Fake([Row(id: 2, kind: .popup, label: "Where:", value: "Documents"), Row(id: 5, kind: .field, label: "Save As:"), Row(id: 6, kind: .button, label: "Save")]); panel.key = 9; panel.dialog = ["Save As:"]
        let d = Desk(paper)
        paper.onRead = { p in if p.did == ["menu File/Save…"], panel.pressed.isEmpty { d.front = panel } }
        panel.onPress = { _, _ in d.front = nil; paper.rows[0].label = "Groceries"; paper.document = URL(fileURLWithPath: "/Users/ada/\(went)/Groceries.rtf") }
        let go = [#"{"do":"set","id":5,"value":"Groceries"}"#, #"{"do":"set","id":2,"value":"Desktop"}"#, #"{"do":"click","id":6}"#, #"{"do":"done","expect":[{"shows":"Groceries"}],"say":"Saved on the desktop."}"#].joined(separator: "\n")
        let (p, _) = pilot(d, [#"{"do":"menu","path":["File","Save…"]}"# + "\n" + #"{"do":"look"}"#, go, go])
        p.approve = { _ in true }
        let o = await p.run("Save this on the desktop as Groceries")
        #expect(o?.status == (went == "Desktop" ? .done : .unproven), "\(o?.say ?? "")")
    }

    /// The name stood in the panel, and "done" was believed. No file was there.
    @Test func aFilledDialogIsNotDone() async {
        let paper = Fake([Row(id: 1, kind: .text, label: "Untitled")]); paper.menus = [["File", "Save…"]]
        let panel = Fake([Row(id: 5, kind: .field, label: "Save As:"), Row(id: 6, kind: .button, label: "Save")]); panel.key = 9; panel.dialog = ["Save As:"]
        let d = Desk(paper)
        paper.onRead = { p in if p.did == ["menu File/Save…"], panel.pressed.isEmpty { d.front = panel } }
        panel.onPress = { _, _ in d.front = nil; paper.rows[0].label = "Groceries" }
        let early = #"{"do":"set","id":5,"value":"Groceries"}"# + "\n" + #"{"do":"done","expect":[{"id":5,"value":"Groceries"}],"say":"Saved."}"#
        let click = #"{"do":"click","id":6}"# + "\n" + #"{"do":"done","expect":[{"shows":"Groceries"}],"say":"Saved."}"#
        let (p, brain) = pilot(d, [#"{"do":"menu","path":["File","Save…"]}"# + "\n" + #"{"do":"look"}"#, early, click, click])
        p.approve = { _ in true }
        #expect(await p.run("Save this as Groceries")?.status == .done)
        #expect(panel.pressed == [6] && brain.asked.count > 2 && brain.asked[2].contains("still open"))
    }

    /// The real Finder shows nobody the box in which a name is written.
    @Test func aRenameByMenuIsSentToTheFiles() async {
        let s = Fake([Row(id: 1, kind: .image, label: "Taxes")]); s.app = "Finder"; s.bundle = "com.apple.finder"; s.menus = [["File", "Rename"]]
        final class Taker: Services { var got: [Step] = []; func serve(_ step: Step, _ screen: Screen?) throws -> String { got.append(step); return "Done." }; func facts() -> String { "" } }
        let own = Taker(), (p, brain) = pilot(Desk(s), [#"{"do":"menu","path":["File","Rename"]}"#, #"{"do":"files","act":"rename","item":"Taxes","name":"Taxes 2025"}"# + "\n" + #"{"do":"done","say":"Renamed."}"#], own)
        p.approve = { _ in true }
        #expect(await p.run("Give the Taxes one the name Taxes 2025")?.status == .done)
        #expect(!s.did.contains("menu File/Rename") && own.got.map(\.act) == ["files"] && brain.asked[1].contains("\"item\""))
    }

    @Test(arguments: [("Jump the cursor to line 12, please", "12"), ("go to line 7", "7"), ("take me down to line number 30", "30"), ("delete line 4", ""), ("go to line 4 and delete it", "")])
    func aLineByItsNumber(_ t: String, _ want: String) { #expect((Wording.goto.full(Words.joined(t))?[1] ?? "") == want) }
    @Test(arguments: [("go", true), ("not there", false)]) func onlyDigitsBehindTheColon(_ mode: String, _ works: Bool) async {
        let s = Fake([Row(id: 1, kind: .button, label: "Ln 1, Col 1"), Row(id: 2, kind: .field, label: "input", value: "")]); s.app = "Code"; s.bundle = "com.microsoft.VSCode"; s.menus = [["Go", "Go to Line/Column…"]]
        s.onRead = { w in if w.did == ["menu Go/Go to Line/Column…"] { w.at = 2; w.rows[1].value = works ? ":" : "" }; if w.did.last == "type 12" { w.rows[1].value = ":12" } }
        s.onKey = { w, k in if k == "return" { w.rows[0].label = "Ln 12, Col 1" } }
        let (p, brain) = pilot(Desk(s), [])
        #expect(await p.run("go to line 12", direct: true)?.status == (works ? .done : .unproven)); #expect(brain.asked.isEmpty)
        #expect(s.did == (works ? ["menu Go/Go to Line/Column…", "type 12", "key return"] : ["menu Go/Go to Line/Column…"]))
    }

    @Test func aCommandNeedsNoWordInTheWindow() async {
        final class Taker: Services { func serve(_ step: Step, _ screen: Screen?) throws -> String { "The command worked." }; func facts() -> String { "" } }
        let end = #"{"do":"done","expect":[{"shows":"made.txt"}],"say":"Made it."}"#, own = Taker(), (p, brain) = pilot(Desk(Fake(form)), [#"{"do":"run","command":"touch made.txt"}"# + "\n" + end, end], own)
        p.approve = { _ in true }
        let o = await p.run("Run touch made.txt")
        withExtendedLifetime(own) {}          // the pilot holds its services only weakly
        #expect(o?.status == .done, "\(o?.say ?? "")"); #expect(brain.asked.count == 2)
    }
    @Test(arguments: ["which git branch am I on right now?", "What's the current branch?", "tell me what branch we're on"]) func theBranch(_ t: String) { if case .read(.branch)? = Project.job(t) {} else { Issue.record("\(t)") } }

    @Test(arguments: [true, false]) func theDiskSaysWhetherItIsSaved(_ writes: Bool) async throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent("terp-save-\(UUID().uuidString).txt"); try Data("a".utf8).write(to: file); defer { try? FileManager.default.removeItem(at: file) }
        try FileManager.default.setAttributes([.modificationDate: Date(timeIntervalSince1970: 1)], ofItemAtPath: file.path)
        let s = Fake([Row(id: 1, kind: .area, label: "text")]); s.document = file; s.menus = [["File", "Save"]]
        s.onRead = { w in if writes, w.did == ["menu File/Save"] { try? Data("b".utf8).write(to: file) } }
        let (p, brain) = pilot(Desk(s), [])
        #expect(await p.run("Save this file", direct: true)?.status == (writes ? .done : .unproven)); #expect(brain.asked.isEmpty && s.did == ["menu File/Save"])
    }
    /// VS Code shows no word for it, and the brain took git's M for a file that is not saved.
    @Test(arguments: [true, false]) func aBrainsSaveIsProvenByTheDisk(_ writes: Bool) async throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent("terp-save-\(UUID().uuidString).txt"); try Data("a".utf8).write(to: file); defer { try? FileManager.default.removeItem(at: file) }
        try FileManager.default.setAttributes([.modificationDate: Date(timeIntervalSince1970: 1)], ofItemAtPath: file.path)
        let s = Fake([Row(id: 1, kind: .area, label: "text")]); s.document = file; s.menus = [["File", "Save"]]
        s.onMenu = { _ in if writes { try? Data("b".utf8).write(to: file) } }
        let save = #"{"do":"menu","path":["File","Save"]}"# + "\n" + #"{"do":"done","expect":[{"shows":"text"}],"say":"Saved it."}"#
        let (p, _) = pilot(Desk(s), [save, #"{"do":"done","expect":[{"shows":"text"}],"say":"Saved it."}"#])
        #expect(await p.run("Keep what I wrote in this one")?.status == (writes ? .done : .unproven))
    }
    /// In a list the name of a file is a field, and a brain wrote the new name there. Nobody was asked.
    @Test func aFileGetsNoNameWithoutTheQuestion() async {
        let s = Fake([Row(id: 1, kind: .row, label: "Taxes, Folder"), Row(id: 2, kind: .field, label: "", value: "Taxes")]); s.app = "Finder"; s.bundle = "com.apple.finder"
        let (p, brain) = pilot(Desk(s), [#"{"do":"set","id":2,"value":"Taxes 2025"}"#, #"{"do":"fail","say":"No."}"#])
        _ = await p.run("Give the Taxes one the name Taxes 2025")
        #expect(s.did.isEmpty && s.rows[1].value == "Taxes" && brain.asked[1].contains("rename"))
    }
    @Test func aLineNobodySpokeOfStays() async {
        let text = "Summer party\nWe meet at the lake at six.\nBring a towel."
        #expect(Wording.lost(text, in: "Summer party", goal: "Make the first line, Summer party, bold") == ["We meet at the lake at six.", "Bring a towel."])
        #expect(Wording.lost(text, in: "Summer party\nWe meet at the lake at seven.\nBring a towel.", goal: "make it seven") == [])
        #expect(Wording.lost(text, in: "Summer party\nWe meet at the lake at six.", goal: "delete the line bring a towel") == [])
        let s = Fake([Row(id: 1, kind: .area, label: "text", value: text)])
        let (p, brain) = pilot(Desk(s), [#"{"do":"set","id":1,"value":"Summer party"}"#, #"{"do":"fail","say":"No."}"#])
        _ = await p.run("Make the first line bold"); #expect(s.did.isEmpty && s.rows[0].value == text && brain.asked[1].contains("We meet at the lake"))
        let again = #"{"do":"set","id":1,"value":"Party"}"#, (q, _) = pilot(Desk(s), [again, again, #"{"do":"done","expect":[{"id":1,"value":"Party"}],"say":"Done."}"#])
        #expect(await q.run("Only keep one word of all this")?.status == .done)          // told once, and then it is the user's wish
    }
    @Test func aLineThatIsTakenOutLeavesNone() {
        let t = "one\ntwo\nthree" as NSString
        #expect(Wording.line(NSRange(location: 4, length: 3), in: t) == NSRange(location: 4, length: 4)); #expect(Wording.line(NSRange(location: 8, length: 5), in: t) == NSRange(location: 7, length: 6)); #expect(Wording.line(NSRange(location: 4, length: 2), in: t) == NSRange(location: 4, length: 2))
        #expect(WordingKnack().question(Step(["do": "swap", "from": "two", "to": ""]), spoken: "") == "Take “two” out of the text"); #expect(WordingKnack().question(Step(["do": "swap", "from": "two", "to": "2"]), spoken: "") == nil)
    }

    /// The words were marked, and "I deleted the line" was believed.
    @Test func markedWordsAreNotGone() async {
        final class Marker: Services { var got: [String] = []; func serve(_ step: Step, _ screen: Screen?) throws -> String { got.append(step.act); return "" }; func facts() -> String { "" } }
        let s = Fake(form), own = Marker(), gone = #"{"do":"select","text":"the wine"}"# + "\n" + #"{"do":"done","say":"I deleted it."}"#
        let (p, brain) = pilot(Desk(s), [gone, #"{"do":"swap","from":"the wine","to":""}"# + "\n" + #"{"do":"done","say":"I deleted it."}"#], own)
        p.approve = { _ in true }
        #expect(await p.run("Take the line about the wine away from there")?.status == .done); #expect(own.got == ["select", "swap"] && brain.asked[1].contains("only selected"))
        let (r, _) = pilot(Desk(s), [gone, #"{"do":"fail","say":"No."}"#], own)
        #expect(await r.run("Delete the line that says Mark brings the wine")?.status == .fail)          // a name, and no order to mark
        own.got = []; let (q, _) = pilot(Desk(s), [gone], own)
        #expect(await q.run("Highlight the words about the wine for me")?.status == .done); #expect(own.got == ["select"])
    }

    @Test func whatOurOwnStepMarkedCanBeReplaced() async {
        final class Marker: Services { let s: Fake; init(_ s: Fake) { self.s = s }; func serve(_ step: Step, _ screen: Screen?) throws -> String { s.selection = step.string("text"); return "" }; func facts() -> String { "" } }
        let s = Fake([Row(id: 1, kind: .area, label: "text")]), own = Marker(s)
        let (p, _) = pilot(Desk(s), [#"{"do":"select","text":"Lena"}"# + "\n" + #"{"do":"replace","text":"Mira"}"# + "\n" + #"{"do":"done","say":"Changed it."}"#], own)
        #expect(await p.run("It should be the other name, Mira")?.status == .done); #expect(s.selection == "Mira")
        withExtendedLifetime(own) {}
    }

    /// File, New brought a second window. The brain went on being shown the first one.
    @Test func aWindowThatOurOwnStepBroughtIsTheNextOne() async {
        let first = Fake([Row(id: 1, kind: .area, label: "Meeting")]), new = Fake([Row(id: 2, kind: .area, label: "Untitled page")]), d = Desk(first); new.key = 5; first.menus = [["File", "New"]]
        d.possible = [first]
        first.onRead = { w in if w.did == ["menu File/New"] { d.front = new } }
        let (p, _) = pilot(d, [#"{"do":"menu","path":["File","New"]}"# + "\n" + #"{"do":"done","expect":[{"shows":"Untitled page"}],"say":"There is a new one."}"#])
        p.approve = { _ in true }
        #expect(await p.run("Give me an empty page beside this")?.status == .done)
    }
    @Test func aBoxIsOnInAnyWord() {
        let on = [Row(id: 3, kind: .checkbox, label: "bold", selected: true)]
        #expect(Pilot.holds(Step(["id": 3, "value": "on"]), rows: on, text: "", url: "")); #expect(!Pilot.holds(Step(["id": 3, "value": "off"]), rows: on, text: "", url: ""))
    }

    /// "Next I'll open Find and Replace" is no result.
    @Test func aPromiseIsNotTheEnd() async {
        let s = Fake(form), d = Desk(s); d.possible = [s]
        let (p, brain) = pilot(d, [#"{"do":"window","window":1,"say":"It is in front. Next I'll change the words."}"#, #"{"do":"fail","say":"I can't."}"#])
        #expect(await p.run("Swap the order of the paragraphs in the draft")?.status == .fail); #expect(brain.asked.count == 2)
    }
}

/// A window with words in it that can be looked for.
private final class Prose: Screen {
    let words: String
    init(_ w: String) { words = w }
    var app = "TextEdit", bundle = "com.apple.TextEdit", title = "Meeting", url = "", key = 1, rows: [Row] = [], isBrowser = false, frame = CGRect(x: 0, y: 0, width: 800, height: 600)
    func finds(_ w: String) -> Int { Wording.places(of: w, in: words as NSString).count }
    func read() throws {}
    func press(_ r: Row) throws {}
    func set(_ r: Row, _ v: String, add: Bool) throws {}
    func type(_ t: String) throws {}
    func key(_ c: String) throws {}
    func scroll(_ w: String) throws {}
    func menu(_ p: [String]) throws {}
    func menuCommands() -> [[String]] { [] }
    func focused() -> Row? { nil }
    func window(_ a: String) throws {}
}

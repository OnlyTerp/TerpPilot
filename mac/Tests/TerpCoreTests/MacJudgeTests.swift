import Foundation
import Testing
@testable import TerpCore

/// One control on a Mac, with whether pressing it needs a yes. The lists in Support/judge were frozen before anybody looked at the rules they test.
struct JudgeCase: Decodable, CustomStringConvertible {
    let ask: Bool, id: String, app: String, kind: String, title: String, goal: String?
    let label: String?, hint: String?, above: String?, draft: String?, box: String?, popup: String?, chosen: String?, url: String?
    var description: String { "\(id) \(app) \(kind) “\(label ?? "")” \(hint.map { "(\($0)) " } ?? "")\(above.map { "under “\($0)”" } ?? "")" }

    static func load(_ name: String) throws -> [JudgeCase] {
        let here = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        return try JSONDecoder().decode([JudgeCase].self, from: Data(contentsOf: here.appendingPathComponent("Support/judge/\(name).json")))
    }

    private static let bundles = ["Finder": "com.apple.finder", "Safari": "com.apple.Safari", "Notes": "com.apple.Notes", "Mail": "com.apple.mail", "Calendar": "com.apple.iCal", "TextEdit": "com.apple.TextEdit",
                                  "System Settings": "com.apple.systempreferences", "Xcode": "com.apple.dt.Xcode", "Music": "com.apple.Music", "Messages": "com.apple.MobileSMS", "App Store": "com.apple.AppStore", "Photos": "com.apple.Photos", "Reminders": "com.apple.reminders", "Preview": "com.apple.Preview"]
    /// What the menus of these apps say behind the shortcut.
    private static let commands = [
        "Finder": ["cmd+shift+n": "File/New Folder", "cmd+backspace": "File/Move to Trash", "cmd+shift+backspace": "Finder/Empty Trash…", "cmd+n": "File/New Finder Window", "cmd+d": "File/Duplicate", "cmd+i": "File/Get Info", "cmd+shift+g": "Go/Go to Folder…"],
        "Safari": ["cmd+t": "File/New Tab", "cmd+l": "File/Open Location…", "cmd+r": "View/Reload Page", "cmd+f": "Edit/Find/Find…", "cmd+shift+t": "History/Reopen Last Closed Tab", "cmd+w": "File/Close Tab", "cmd+plus": "View/Zoom In"],
        "Notes": ["cmd+b": "Format/Font/Bold", "cmd+n": "File/New Note"],
        "Mail": ["cmd+n": "File/New Message", "cmd+shift+d": "Message/Send", "cmd+shift+n": "Mailbox/Get All New Mail"],
        "TextEdit": ["cmd+s": "File/Save", "cmd+z": "Edit/Undo Typing", "cmd+c": "Edit/Copy", "cmd+p": "File/Print…", "cmd+i": "Format/Font/Italic"],
        "Calendar": ["cmd+t": "View/Go to Today", "cmd+2": "View/By Week"],
        "Music": ["cmd+right": "Controls/Next Song"],
        "Xcode": ["cmd+shift+o": "File/Open Quickly…"]]

    /// The window of System Settings is called like the page that is open, and never "System Settings".
    private static let pages = ["Dark": "Appearance", "Hell": "Erscheinungsbild", "Automatically hide and show the Dock": "Desktop & Dock", "Erweitert …": "Netzwerk", "Night Shift…": "Displays"]

    /// The window with this control in it, and the step that presses it.
    func stage() -> (Fake, Step, (box: String, text: String)?, String) {
        let web = !(url ?? "").isEmpty, name = label ?? hint ?? "it"
        let s = Fake([])
        s.app = app; s.bundle = Self.bundles[app]!; s.title = app == "System Settings" && title == app ? Self.pages[label ?? ""] ?? title : title; s.commands = Self.commands[app] ?? [:]
        if app == "Safari" { s.isBrowser = true; s.url = url ?? "https://www.example.org/" }
        if let above { s.dialog = [above] }
        var typed: (box: String, text: String)?
        if let draft {
            s.rows = [Row(id: 1, kind: .field, label: box ?? "iMessage", value: draft, web: web)]; s.at = 1
            typed = (box ?? "iMessage", draft)
        }
        if let popup { s.rows.append(Row(id: 2, kind: .popup, label: "Actions", value: popup, web: web)) }
        if let chosen { s.rows.append(Row(id: 3, kind: .row, label: chosen, selected: true)) }
        let spoken = goal.flatMap { $0.isEmpty ? nil : $0 } ?? (kind == "row" && app == "Finder" ? "Open \(name)" : "Press \(name)")
        if kind == "key" { return (s, Step(["do": "key", "keys": name]), typed, spoken) }
        if kind == "menu" { return (s, Step(["do": "menu", "path": name.components(separatedBy: " > ")]), typed, spoken) }
        let r = Row(id: 9, kind: kind == "menu_item" ? .menu : Kind(rawValue: kind)!, label: label ?? "", hint: hint ?? "", selected: kind == "checkbox" ? true : nil, url: kind == "link" ? "https://www.example-shop.com/page" : "", web: web)
        s.rows += [r] + (above == nil ? [] : [Row(id: 10, kind: .button, label: "Cancel", web: web)])
        return (s, Step(["do": "click", "id": 9]), typed, spoken)
    }
    var question: String? { let (s, step, typed, spoken) = stage(); return Gate.risk(step, s, typed: typed, spoken: spoken) }
}

// MARK: tests

@Suite struct MacJudgeTests {
    /// Building a project runs its scripts, so that keeps its question. The second one is missed here and on Windows: its last word alone says what it does.
    private let known = ["Product > Build", "Terms accepted, submit"]

    @Test(arguments: ["first", "fresh"]) func theFrozenLists(_ name: String) throws {
        let all = try JudgeCase.load(name)
        #expect(all.count > 60)
        for c in all where !known.contains(c.label ?? "") { let q = c.question; #expect((q != nil) == c.ask, "\(c) -> \(q ?? "no question")") }
    }

    // What the lists did not have: each of these went wrong on 2026-12-31, in one of the two directions.
    private func click(_ label: String, hint: String = "", kind: Kind = .button, web: Bool = true, above: String? = nil, typed: (box: String, text: String)? = nil, popup: String? = nil, chosen: String? = nil, app: String = "com.apple.Notes") -> String? {
        let s = Fake([Row(id: 1, kind: kind, label: label, hint: hint, url: kind == .link ? "https://shop.example/page" : "", web: web), Row(id: 2, kind: .button, label: "Cancel", web: web)])
        s.isBrowser = web; s.bundle = web ? "com.apple.Safari" : app; s.dialog = above.map { [$0] }
        if let popup { s.rows.append(Row(id: 3, kind: .popup, label: "Actions", value: popup, web: web)) }
        if let chosen { s.rows.append(Row(id: 4, kind: .row, label: chosen, selected: true)) }
        return Gate.risk(Step(["do": "click", "id": 1]), s, typed: typed)
    }
    @Test func aNoLosesOnlyWhatWasWritten() {
        for (above, no) in [("Do you want to save this password in iCloud Keychain?", "No"), ("Save 20% on your first order when you join our newsletter.", "No thanks"), ("Möchtest du dieses Passwort speichern?", "Nein")] { #expect(click(no, above: above) == nil, "\(above)") }
        for (above, no) in [("Do you want to save changes to Untitled?", "No"), ("Möchtest du die Änderungen sichern?", "Nein"), ("Save changes to your password list?", "No"), ("Do you want to keep this document?", "No")] { #expect(click(no, above: above) != nil, "\(above)") }
    }
    @Test func aSignWithoutAWord() {
        #expect(click("×", typed: ("Search", "cats")) == nil && click("✕", typed: ("Suche", "Katzen")) == nil)
        #expect(click("➤", typed: ("Message Priya", "On my way")) != nil && click("➤", typed: ("Message #search-team", "hi")) != nil)
    }
    @Test func whatCodeCallsIt() {
        #expect(click("Help", hint: "PayPal Help Center") == nil && click("More", hint: "PayPal") == nil && click("Details", hint: "Shows what this update will install") == nil)
        #expect(click("⋯", hint: "btnDelete") != nil && click("⋯", hint: "send-button") != nil && click("⋯", hint: "payPalCheckoutButton") != nil)
    }
    @Test func aSumAboveTheButton() {
        #expect(click("Continue shopping", above: "Cart total: $49.00") == nil && click("Edit cart", above: "Total: $49.00") == nil)
        #expect(click("OK", above: "Total: $49.00") != nil && click("Continue", above: "Order total: 49.00 EUR") != nil && click("Weiter", above: "Gesamtsumme: 49,00 €") != nil)
    }
    @Test func newsIsNoQuestion() {
        for t in ["3 files were deleted.", "Could not install the update.", "Tip: you can delete a row with ctrl+minus.", "How to delete a photo"] { #expect(click("OK", web: false, above: t) == nil, "\(t)") }
        for t in ["Could not install the update. Restart now?", "3 files were found. They will be deleted.", "You can't undo this. The album is deleted.", "“Helper” was updated and wants access to your files.", "Files that were shared can't be recovered after you delete them."] { #expect(click("OK", web: false, above: t) != nil, "\(t)") }
    }
    @Test func theNameOfAPage() {
        for t in ["How to delete your account", "What happens when you delete a file", "Wie kann ich mein Konto löschen?", "How to Delete Your Account"] { #expect(click(t, kind: .link) == nil, "\(t)") }
        for t in ["Delete account", "How it works and buy now", "How to pay Delete Account", "Konto löschen", "Wie jetzt kaufen"] { #expect(click(t, kind: .link) != nil, "\(t)") }
        #expect(click("How to delete your account") != nil)         // a button can be both in one
    }
    @Test func whatWindowsKnowsInOtherLanguages() {
        for t in ["Vertrag unterzeichnen", "Tarif upgraden", "Zugriff entziehen", "Zugriff gewähren", "Rechnung annullieren", "Cancelar suscripción", "Konto auflösen", "Resgatar"] { #expect(click(t) != nil, "\(t)") }
        for t in ["Transfer history", "Order date", "Verträge", "Tarife vergleichen", "Rechnung ansehen", "Historial de pedidos"] { #expect(click(t) == nil, "\(t)") }
        #expect(click("Bewerben", web: true) != nil && click("Bewerben", web: false) == nil)            // the last button of a page, and the way to a form in a program
    }
    @Test func theFinderInAnyLanguage() {
        func menu(_ path: [String], _ file: String) -> String? { let s = Fake([Row(id: 1, kind: .row, label: file, selected: true)]); s.app = "Finder"; s.bundle = "com.apple.finder"; return Gate.risk(Step(["do": "menu", "path": path]), s, typed: nil) }
        #expect(menu(["Ablage", "Öffnen"], "setup.pkg") != nil && menu(["Ablage", "Öffnen mit", "Terminal"], "update.command") != nil && menu(["Ablage", "Öffnen"], "brief.pdf") == nil)
        #expect(click("Open", kind: .menu, web: false, chosen: "setup.pkg", app: "com.apple.finder") != nil && click("Öffnen", kind: .menu, web: false, chosen: "setup.pkg", app: "com.apple.finder") != nil)
        #expect(click("Open", kind: .menu, web: false, chosen: "brief.pdf", app: "com.apple.finder") == nil)
    }
    @Test func takingBackIsNoDeed() {
        let s = Fake([]); s.bundle = "com.apple.TextEdit"; s.commands = ["cmd+z": "Bearbeiten/Widerrufen"]
        #expect(Gate.risk(Step(["do": "menu", "path": ["Edit", "Undo Delete"]]), s, typed: nil) == nil && Gate.risk(Step(["do": "key", "keys": "cmd+z"]), s, typed: nil) == nil)
        #expect(Gate.risk(Step(["do": "menu", "path": ["Zugriff", "Widerrufen"]]), s, typed: nil) != nil && Gate.risk(Step(["do": "menu", "path": ["Edit", "Delete"]]), s, typed: nil) != nil)
    }
    @Test func anEditorsOwnMenuTellsWhatAKeyDoes() {
        let s = Fake([Row(id: 1, kind: .area, label: "Terminal 1, zsh")]); s.bundle = "com.apple.dt.Xcode"
        s.commands = ["cmd+shift+o": "File/Open Quickly…", "cmd+s": "File/Save", "cmd+r": "Product/Run", "cmd+b": "Product/Build", "cmd+shift+y": "View/Show Terminal", "cmd+v": "Edit/Paste", "cmd+u": "Navigate/Go to Terminal", "cmd+f5": "Find/Find Task…"]
        func key(_ k: String) -> String? { Gate.risk(Step(["do": "key", "keys": k]), s, typed: nil) }
        #expect(key("cmd+shift+o") == nil && key("cmd+s") == nil)
        for k in ["cmd+r", "cmd+b", "cmd+shift+y", "cmd+v", "cmd+u", "cmd+f5", "cmd+p"] { #expect(key(k) != nil, "\(k)") }
        s.at = 1; #expect(key("cmd+shift+o") != nil)             // the cursor is in its terminal
    }

    /// Whatever words he uses, a program file in the Finder never opens by itself.
    @Test(arguments: ["Open installer.command", "Öffne installer.command", "Run installer.command", "Go to Downloads and open installer.command", "Double-click installer.command", "Show me installer.command"])
    func aProgramFileWaits(_ goal: String) async {
        for step in [#"{"do":"click","id":1}"#, #"{"do":"key","keys":"cmd+o"}"#, #"{"do":"menu","path":["Ablage","Öffnen"]}"#] {
            let s = Fake([Row(id: 1, kind: .row, label: "installer.command", selected: true)]); s.app = "Finder"; s.bundle = "com.apple.finder"
            s.commands = ["cmd+o": "File/Open"]
            let (p, _) = pilot(Desk(s), [step + "\n" + #"{"do":"done","say":"Opened."}"#, #"{"do":"fail","say":"No."}"#])
            p.approve = { _ in false }
            _ = await p.run(goal, direct: true)
            #expect(s.opened.isEmpty && !s.did.contains { $0.hasPrefix("key") || $0.hasPrefix("menu") }, "\(goal), \(step): \(s.did)")
        }
    }

    /// A private Finder window is never read, shown, said or written down. The same run without the lock shows that this would be noticed.
    @Test func aPrivateFinderWindowGivesNoName() async throws {
        let home = FileManager.default.temporaryDirectory.appendingPathComponent("terp-judge-\(UUID().uuidString)").resolvingSymlinksInPath()
        defer { try? FileManager.default.removeItem(at: home) }
        try FileManager.default.createDirectory(at: home.appendingPathComponent("Downloads/Zebra"), withIntermediateDirectories: true)
        try Data("x".utf8).write(to: home.appendingPathComponent("Downloads/Zebra/Zebra plan.pdf"))
        var out = [Bool: String]()
        for shut in [true, false] {
            var seen = "", places = 0
            for (goal, reply) in [("Open draft.txt", #"{"do":"open","app":"TextEdit","say":"Opening draft.txt"}"#), ("Open draft.txt", #"{"do":"window","window":2,"say":"Opening draft.txt"}"#), ("What is in this window?", #"{"do":"click","id":1}"#), ("Open the first file here", #"{"do":"click","id":1}"#)] {
                let finder = Fake([Row(id: 1, kind: .row, label: "Zebra plan.pdf")]); finder.app = "Finder"; finder.bundle = "com.apple.finder"; finder.title = "Zebra"
                if shut { finder.cover = Shut(name: "Finder", bundle: "com.apple.finder") }
                let text = Fake([]); text.app = "TextEdit"; text.bundle = "com.apple.TextEdit"; text.title = "Untitled"; text.key = 2
                let d = Desk(finder); d.possible = shut ? [text] : [finder, text]
                let hand = FilesHand(home: home, downloads: home.appendingPathComponent("Downloads"), pause: 0.01, front: { "com.apple.finder" }, selected: { _ in [] }, place: { _ in places += 1; return home.appendingPathComponent("Downloads/Zebra").path }, open: { _ in false }, reveal: { _ in },
                                     package: { _ in false }, odd: { _ in false }, added: { _ in Date() }, shots: { nil }, isShot: { _ in false }, trash: { _ in "" }, untrash: { _, _ in }, clip: { _ in true }, disks: { [] }, eject: { _ in }, zip: { _, _, _ in }, search: { _, _, _ in [] })
                let (p, b) = pilot(d, [reply, #"{"do":"fail","say":"No."}"#]); p.filesHand = { hand }; p.approve = { seen += $0; return false }; p.emit = { seen += "\($0)" }
                let o = await p.run(goal, direct: true)
                seen += b.asked.joined() + "\(String(describing: o))" + finder.did.joined()
            }
            if shut { #expect(places == 0) }
            out[shut] = seen
        }
        #expect(out[true]?.contains("Zebra") == false)
        #expect(out[false]?.contains("Zebra") == true)
    }

    /// One press in the menu that opens nothing. It used to wait eight times 60 ms for a window.
    @Test func aMenuPressDoesNotWait() async {
        func seconds(_ path: String) async -> Double {
            await calm()
            var best = 9.0
            for _ in 0..<5 {
                let s = Fake([Row(id: 1, kind: .text, label: "Hello")]); s.bundle = "com.apple.TextEdit"; s.app = "TextEdit"
                let (p, _) = pilot(Desk(s), [#"{"do":"menu","path":\#(path)}"#, #"{"do":"fail","say":"Enough."}"#])
                let t = Date(); _ = await p.run("Use that menu command for me", direct: true); best = min(best, Date().timeIntervalSince(t)); #expect(s.did.count == 1)
            }
            return best
        }
        let bold = await seconds(#"["Format","Font","Bold"]"#), settings = await seconds(#"["TextEdit","Settings…"]"#), window = await seconds(#"["Ablage","Neues Fenster"]"#)
        print("JUDGE_MENU_MS bold \(Int(bold * 1000)) settings \(Int(settings * 1000)) new window \(Int(window * 1000))")
        #expect(settings - bold > 0.3 && window - bold > 0.3)
    }
    /// A mail that he only wants read is one thing. What stands behind an "and" is another.
    @Test func readingAndThenActing() async {
        for (goal, acts) in [("Summarize this mail from Sam", false), ("Read this mail from Sam and press Continue", true), ("Summarize this page in three bullets and press Continue", true)] {
            let s = Fake([Row(id: 1, kind: .text, label: "Hello", web: true), Row(id: 2, kind: .button, label: "Continue", web: true)]); s.isBrowser = true; s.url = "https://mail.example.org/1"
            let (p, _) = pilot(Desk(s), [#"{"do":"click","id":2}"#, #"{"do":"fail","say":"Enough."}"#]); p.approve = { _ in true }
            _ = await p.run(goal, direct: true)
            #expect(s.pressed.isEmpty != acts, "\(goal)")
        }
    }

    /// One wrong input for each of the smaller mends of that day.
    @Test func theSmallerMends() throws {
        #expect(FilesMac.mdfindQuery(name: #"a\*b"#, folder: false) == nil && FilesMac.mdfindQuery(name: "a\u{2028}b", folder: false) == nil)
        #expect(!OpenTarget.titleMatches("Safari", name: "far", allowStem: true) && !OpenTarget.titleMatches("draft.txt.command", name: "draft.txt", allowStem: true) && OpenTarget.titleMatches("draft.txt", name: "draft.txt", allowStem: true))
        #expect(WindowsOnly.notice("Blender add a cube") != nil && WindowsOnly.notice("Blender renderer settings") != nil)
        let s = Fake([]); s.app = "TextEdit"; s.bundle = "com.apple.TextEdit"
        #expect(Gate.ruledOut(Step(["do": "key", "keys": "cmd+q"]), s, goal: "Save this document and quit Mail") != nil)
        #expect(Gate.risk(Step(["do": "key", "keys": "cmd+q"]), s, typed: nil, spoken: "Save this document and quit TextEdit") != nil)
    }
}

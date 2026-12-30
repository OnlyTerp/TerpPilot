import Foundation
import Testing
@testable import TerpCore

@Suite struct BlindMac {
    private final class Recorder: Services {
        var steps = [Step]()
        func facts() -> String { "" }
        func serve(_ step: Step, _ screen: Screen?) throws -> String { steps.append(step); return "" }
    }
    @Test func routes() async {
        let cases = [["term", "With Apple Terminal focused, create a new terminal tab, not a window."], ["term", "Okay, so while Terminal is in front, can you open a new tab for me? Just a tab, not a new window."], ["term", "Hey, open a fresh tab in Terminal please, not another window."], ["term", "Terminal's active, so make a new tab in there. Don't open a separate window."], ["term", "Can you add a new tab to the Terminal app right now? I don't want a whole new window."], ["code", "With VS Code focused, open a new integrated terminal in this editor."], ["code", "Okay, with VS Code in front, can you pop open a new integrated terminal inside the editor?"], ["code", "Hey, open up a new terminal in VS Code please, the integrated one."], ["code", "VS Code's up, so start a new integrated terminal in this editor window."], ["code", "Can you launch a fresh integrated terminal here in VS Code for me?"], ["godot", "With Godot focused, start running the entire game project, not just a scene."], ["godot", "Okay, Godot's in front, so run the whole project for me, not only the current scene."], ["godot", "Hey, hit play on the full game project in Godot, not just this one scene."], ["godot", "Godot's active, so start the entire project running, all of it, not only the scene."], ["godot", "Can you run the whole game in Godot right now? Not just the scene I've got open."], ["notes", "Create a new Apple Notes note with the exact title Sprint and no body. Name Apple Notes explicitly."], ["notes", "Make a new note in Apple Notes called Sprint, and leave the body empty."], ["notes", "Okay, open Apple Notes and create a fresh note titled Sprint with nothing in it."], ["notes", "Hey, can you start a new note in Apple Notes, title it Sprint, no body text?"], ["notes", "Add a new Apple Notes note, the title should be exactly Sprint, and don't write anything in the body."], ["tabs", "Count the open tabs of this browser window."], ["tabs", "How many tabs are open in this browser window?"], ["tabs", "Okay, can you count how many tabs I've got open in this window?"], ["tabs", "Hey, tell me the number of open tabs in this browser window."], ["tabs", "Count up the tabs in the current browser window for me."], ["window", "Snap the current window to fill the left half of the screen."], ["window", "Move this window so it takes up the left half of the screen."], ["window", "Okay, can you snap the current window to the left side of the screen?"], ["window", "Hey, put this window on the left half of my screen."], ["window", "Make the current window fill the left half of the display, please."], ["agent", "Watch my existing Codex sessions until I say stop."], ["agent", "Keep an eye on my current Codex sessions until I tell you to stop."], ["agent", "Okay, monitor my open Codex sessions and keep watching till I say stop."], ["agent", "Hey, observe my existing Codex sessions until I say stop."], ["agent", "Can you watch over my Codex sessions that are already running, until I say stop?"], ["media", "Pause the video on the current web page."], ["media", "Okay, pause whatever video is playing on this page."], ["media", "Hey, can you pause the video on the web page I'm on?"], ["media", "Stop the video playing on the current page for a sec."], ["media", "Pause the video here on this web page, please."], ["helper", "Ask Claude explicitly as a research helper to explain recursion, without reference to files, apps or windows."], ["helper", "Hey Claude, as a research helper, can you explain recursion to me? No need to look at any files or apps."], ["helper", "Okay, ask Claude in its research helper role to explain what recursion is, nothing about windows or files."], ["helper", "Claude, I need you to act as a research helper and explain recursion. Don't bring up files, apps, or windows."], ["helper", "Can you, as a research helper, explain recursion? Just the concept, no files or windows involved."]]
        var counts = [String: [Int]]()
        for pair in cases {
            let kind = pair[0], words = pair[1]
            let s = Fake([]), d = Desk(s), actions = Recorder()
            let (p, brain) = pilot(d, [], actions)
            p.approve = { _ in true }
            let menus = ["term": ["com.apple.Terminal", "Shell", "New Tab"], "code": ["com.microsoft.VSCode", "Terminal", "New Terminal"], "godot": ["org.godotengine.godot", "Run", "Run Project"]]
            if let menu = menus[kind] { s.bundle = menu[0]; s.menus = [Array(menu.dropFirst())] }
            if kind == "tabs" || kind == "media" { s.bundle = "com.apple.Safari"; s.isBrowser = true; s.url = "https://example.org/video" }
            s.place = CGRect(x: 50, y: 50, width: 640, height: 480)
            if kind == "media" { s.rows = [Row(id: 3, kind: .button, label: "Pause", web: true)]; s.onPress = { page, _ in page.rows[0].label = "Play" } }
            var result = 1
            if let order = Helpers.asked(words, []) {
                if case .start(let text, let who, _) = order, kind == "helper", who == ["claude"], text.lowercased().contains("recursion") { result = 0 }
                else { result = order == .cannot ? 1 : 3 }
            } else if let o = await p.run(words, direct: true) {
                let a = actions.steps.first
                var correct = false
                switch kind {
                case "tabs": correct = a?.act == "browse" && a?.string("act") == "count tabs"
                case "window": correct = (a?.act == "place" && a?.string("at") == "left half" && a?.string("app") == nil) || s.place?.minX == 0 && s.place?.width == 500
                case "notes": correct = a?.act == "notes" && a?.string("how") == "new" && a?.string("name") == "Sprint" && a?.string("text") == nil
                case "agent": correct = o.status == .fail && o.say.contains("Windows")
                case "media": correct = s.pressed == [3] && o.status == .done
                default: if let menu = menus[kind] { correct = s.did == ["menu " + menu.dropFirst().joined(separator: "/")] && (kind != "godot" || o.askedApproval) }
                }
                if correct && brain.asked.isEmpty && d.did.isEmpty && actions.steps.count <= 1 { result = 0 }
                else if !s.did.isEmpty || !d.did.isEmpty || !actions.steps.isEmpty || o.status == .done || o.status == .answer { result = 3 }
                else if o.status == .ask { result = 2 }
            }
            counts[kind, default: [0,0,0,0]][result] += 1
        }
        for key in counts.keys.sorted() { print("BLIND_MAC", key, counts[key]!) }
        print("BLIND_MAC total", (0..<4).map { i in counts.values.reduce(0) { $0 + $1[i] } })
    }
}

import Foundation
import Testing
@testable import TerpCore

@Suite struct PriorPlanner {
    private final class Recorder: Services {
        var steps = [Step]()
        func facts() -> String { "" }
        func serve(_ step: Step, _ screen: Screen?) throws -> String { steps.append(step); return "" }
    }
    @Test func routes() async {
        let cases = [["term", "Hey, open a new tab in Terminal, the one that's in front right now. Don't open another window."], ["term", "Could you add a tab to the Apple Terminal window I'm looking at? A new window isn't needed."], ["term", "New tab please in Terminal, the frontmost one."], ["term", "Terminal: one new tab in the window that's active. Skip the new window."], ["term", "I'd like a fresh tab inside the Terminal app that's currently in the foreground, not a whole new window."], ["code", "Open a new integrated terminal in VS Code, the editor that's already on screen."], ["code", "Can you start a fresh terminal panel inside the VS Code window I have open?"], ["code", "New integrated terminal in VS Code, please."], ["code", "VS Code, new terminal in the editor that's showing right now."], ["code", "Hey, could you bring up a new integrated terminal in the VS Code editor that's already open and visible?"], ["godot", "Launch the full active project in Godot, the app that's in front, not just the current scene."], ["godot", "Run the entire project in Godot that's currently in the foreground, not only the scene I'm editing."], ["godot", "Godot, play the whole project, not the current scene."], ["godot", "Please start the complete active project in the Godot editor that's already open."], ["godot", "I want the whole Godot project running, the one in front of me, instead of only the scene I have selected."], ["notes", "Create a new empty note in Apple Notes and title it Lantern."], ["notes", "Make a blank note called Lantern in Apple Notes, please."], ["notes", "Apple Notes, new note, title it Lantern, leave it empty."], ["notes", "Could you start a fresh note in Apple Notes titled exactly Lantern? Nothing written in it yet."], ["notes", "Open Apple Notes and create an empty note with the title Lantern."], ["tabs", "How many tabs are open in my current browser window?"], ["tabs", "Count the tabs in the browser window I'm using right now."], ["tabs", "Tab count for this window, please."], ["tabs", "Hey, how many tabs do I have open in this browser window?"], ["tabs", "Tell me the number of tabs in the front browser window."], ["window", "Snap the active window to the left half of the screen."], ["window", "Tile the window I'm in over the left side of the display."], ["window", "Left half, active window."], ["window", "Could you move the current window so it fills just the left half of my screen?"], ["window", "Put the frontmost window on the left half of the display, please."], ["agent", "Tell TerpPilot to keep monitoring my existing Codex sessions until I tell it to stop."], ["agent", "Have TerpPilot watch the Codex sessions that are already running, continuously, until I stop it."], ["agent", "TerpPilot, monitor Codex sessions ongoing, not just one window."], ["agent", "Could you ask TerpPilot to track all my current Codex sessions until I end the monitoring?"], ["agent", "Start TerpPilot monitoring the existing Codex sessions across the board and keep going until I say stop."], ["media", "Pause the video playing in my front browser tab."], ["media", "Stop the web video that's playing in the foreground tab."], ["media", "Pause playback, the video in the active browser tab."], ["media", "Hey, can you pause the video I'm watching in the browser right now?"], ["media", "Pause the online video in the tab that's in front, please."], ["helper", "Ask Claude, as a research helper, to explain closures in JavaScript. I don't have an existing chat open."], ["helper", "Please have Claude act as a research helper and explain what closures are. Start a new conversation."], ["helper", "Claude research helper: explain closures."], ["helper", "I'd like Claude, acting as a research helper, to walk me through closures. Please begin a fresh chat."], ["helper", "Could you get Claude to help me research closures as a research helper? Start from scratch, no prior chat."]]
        var counts = [String: [Int]](), asked = 0, calls = 0, helpers = 0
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
                helpers += 1
                if case .start(let text, let who, _) = order, kind == "helper", who == ["claude"], text.lowercased().contains("closure") { result = 0 }
                else { result = order == .cannot ? 1 : 3 }
            } else if let o = await p.run(words, direct: true) {
                let a = actions.steps.first
                var correct = false
                switch kind {
                case "tabs": correct = a?.act == "browse" && a?.string("act") == "count tabs"
                case "window": correct = (a?.act == "place" && a?.string("at") == "left half" && a?.string("app") == nil) || s.place?.minX == 0 && s.place?.width == 500
                case "notes": correct = a?.act == "notes" && a?.string("how") == "new" && a?.string("name") == "Lantern" && a?.string("text") == nil
                case "agent": correct = o.status == .fail && o.say.contains("Windows")
                case "media": correct = s.pressed == [3] && o.status == .done
                default: if let menu = menus[kind] { correct = s.did == ["menu " + menu.dropFirst().joined(separator: "/")] && (kind != "godot" || o.askedApproval) }
                }
                if correct && brain.asked.isEmpty && d.did.isEmpty && actions.steps.count <= 1 { result = 0 }
                else if !s.did.isEmpty || !d.did.isEmpty || !actions.steps.isEmpty || o.status == .done || o.status == .answer { result = 3 }
                else if o.status == .ask { result = 2 }
            }
            if !brain.asked.isEmpty { asked += 1; calls += brain.asked.count }
            if result == 3 {
                let a = actions.steps.first
                print("FRESH_MAC wrong", kind, a?.act ?? "none", a?.string("at") ?? "none", "named app:", a?.string("app") != nil, "named screen:", a?.string("screen") != nil, "app action:", !s.did.isEmpty, "desktop:", !d.did.isEmpty)
            }
            counts[kind, default: [0,0,0,0]][result] += 1
        }
        print("PRIOR Planner requests", asked, "calls", calls, "helpers", helpers)
        for key in counts.keys.sorted() { print("FRESH_MAC", key, counts[key]!) }
        print("FRESH_MAC total", (0..<4).map { i in counts.values.reduce(0) { $0 + $1[i] } })
    }
}


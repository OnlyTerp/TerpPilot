import Foundation

/// A short, complete instruction for one foreground application. Never invent
/// a key chord, run a shell command or switch to another app to make it fit.
enum FrontCommand {
    case menu(App, String, String)
    case playback(String, String)

    enum App: String {
        case terminal = "Terminal", code = "Visual Studio Code", godot = "Godot"
        func matches(_ bundle: String) -> Bool {
            switch self {
            case .terminal: return bundle == "com.apple.Terminal"
            case .code: return ["com.microsoft.VSCode", "com.microsoft.VSCodeInsiders"].contains(bundle)
            case .godot: return bundle == "org.godotengine.godot"
            }
        }
    }

    private static let opening = #"(?:(?:open(?: up)?|make|start|create|give|launch|bring up|fire up|pull up|add|spawn|pop open|spin up|get|show) (?:me )?)?(?:(?:a|an|the|another|one more|brand|fresh|new) )*"#
    private static let front = #"(?:(?:this|the|my|current|active|existing|open|same|right) )*"#
    private static let terminalName = #"(?:(?:apple|mac|macos) )?terminal(?: app)?"#
    private static let terminal = Rule(#"(?:(?:in |using |inside )?\#(front)\#(terminalName)(?: window)? )?\#(opening)(?:\#(terminalName) )?(tab|window)(?: (?:right )?here)?(?: (?:in|inside|within|to|on|for) \#(front)\#(terminalName)(?: window)?| in (?:this|the current) window)?"#)
    private static let integrated = Rule(#"\#(opening)(?:(?:integrated|built in|embedded|vs code|new|fresh) )*terminal(?: (?:tab|session|panel|instance|window|pane))?(?: (?:right )?here)?(?: (?:in|inside|for|within) \#(front)(?:project|workspace|window|editor|code editor))?"#)
    private static let palette = Rule(#"(?:(?:open|bring up|show|launch) )?(?:the )?command palette"#)
    private static let definition = Rule(#"(?:go|jump|take me) to (?:the |its )?definition|(?:jump|go) to where (?:this|the) (?:function|symbol) is defined"#)
    private static let run = Rule(#"(?:start(?: up| running| playing)?|run|launch|play|test|execute|fire up|kick off|playtest)(?: (?:the|my|this|our|whole|entire|current|active|open|full|main|godot))* (game project|project|game|scene|it)(?: (?:here|again|in full|from (?:the |its )?(?:main scene|start|beginning)))?"#)
    private static let location = #"(?:on|in) \#(front)(?:web |browser )?(?:page|tab|window|website|site|browser|webpage)"#
    private static let video = Rule(#"(?:\#(location) )?(pause|play|resume|mute|unmute) (?:(?:the|my|this|that|current|currently playing|active|open|playing|browser|web|page|youtube|embedded|foreground|html5) )*video(?: (?:playback|player))?(?: (?:that's |that is |which is |i'm |i am )?(?:currently )?(?:playing|watching|running))?(?: (?:right )?here| \#(location))?"#)
    private static let codeName = Rule(#"^(?:(?:in|inside|using|within|on) )?\#(front)(?:vs ?code|visual studio code)(?: editor| window)? | (?:in|inside|on|within|for) \#(front)(?:vs ?code|visual studio code)(?: editor| window)?$"#)
    private static let godotName = Rule(#"^(?:(?:in|inside|using|with|from) )?godot(?: editor)? | (?:in|with|using|on|from) (?:the )?godot(?: editor)?$"#)
    private static let negative = Rule(#"\b(?:no|not|never|don't|dont|cancel|instead|unless)\b"#)

    static func heard(_ text: String, _ front: Screen?) -> FrontCommand? {
        let said = Reflexes.civil(text), bundle = front?.bundle ?? ""
        guard !negative.has(Words.joined(text)), !text.contains(where: { "\"“”‘`".contains($0) }) else { return nil }
        if let action = video.full(said)?[1], front?.isBrowser == true {
            switch action {
            case "mute": return .playback("Mute", "Unmute")
            case "unmute": return .playback("Unmute", "Mute")
            case "pause": return .playback("Pause", "Play")
            default: return .playback("Play", "Pause")
            }
        }
        if codeName.has(said) || App.code.matches(bundle) {
            let command = codeName.replace(said, "")
            if !["terminal", "open terminal", "launch terminal", "start terminal"].contains(said),
               integrated.full(command) != nil { return .menu(.code, "Terminal", "New Terminal") }
            if palette.full(command) != nil { return .menu(.code, "View", "Command Palette") }
            if definition.full(command) != nil { return .menu(.code, "Go", "Go to Definition") }
        }
        if App.terminal.matches(bundle) || said.contains("terminal ") || said.hasSuffix(" terminal") {
            if let noun = terminal.full(said)?[1], said != noun {
                return .menu(.terminal, "Shell", noun == "tab" ? "New Tab" : "New Window")
            }
        }
        if godotName.has(said) || said.contains("godot project") || App.godot.matches(bundle),
           let noun = run.full(godotName.replace(said, ""))?[1] {
            return .menu(.godot, "Run", noun == "scene" ? "Run Current Scene" : "Run Project")
        }
        return nil
    }

    var item: String {
        switch self {
        case .menu(_, _, let name), .playback(let name, _): return name
        }
    }

    /// Look for a unique control in either state, including players that
    /// advertise their single-key shortcut. Two players are ambiguous.
    private func player(_ s: Screen) throws -> (row: Row, requested: Bool) {
        guard case .playback(let action, let other) = self, s.isBrowser, !s.partial,
              !s.url.isEmpty, s.currentPage == s.url else { throw Trouble("I couldn't verify a complete page and its video controls") }
        let key = action == "Mute" || action == "Unmute" ? "m" : "k"
        let wanted = [action.lowercased(), "\(action.lowercased()) (\(key))"]
        let opposite = [other.lowercased(), "\(other.lowercased()) (\(key))"]
        let buttons = s.rows.filter { $0.web && $0.kind == .button && (wanted.contains($0.label.flat.lowercased()) || opposite.contains($0.label.flat.lowercased())) }
        guard buttons.count == 1, let button = buttons.first, button.enabled else {
            throw Trouble("I couldn't identify just one available \(action) or \(other) button. I left the media key alone")
        }
        return (button, wanted.contains(button.label.flat.lowercased()))
    }

    /// nil means the player already offers the opposite action.
    func target(_ s: Screen) throws -> Step? {
        switch self {
        case .playback:
            let control = try player(s)
            return control.requested ? Step(["do": "click", "id": control.row.id]) : nil
        case .menu(let app, let menu, let item):
            guard app.matches(s.bundle), !s.isBrowser else { throw Trouble("Bring the \(app.rawValue) window you want to the front first") }
            let paths = s.menuCommands().filter { $0.count == 2 && $0[0] == menu && $0[1].trimmingCharacters(in: CharacterSet(charactersIn: "….")) == item }
            if paths.count == 1 { return Step(["do": "menu", "path": paths[0]]) }
            if paths.isEmpty, app == .godot, !s.partial {
                let key = item == "Run Project" ? "F5" : "F6"
                let buttons = s.rows.filter { !$0.web && $0.kind == .button && ($0.label == item || $0.label == "\(item) (\(key))") }
                if buttons.count == 1, buttons[0].enabled { return Step(["do": "click", "id": buttons[0].id]) }
            }
            throw Trouble("I couldn't identify a unique \(item) command in \(app.rawValue). Check Accessibility and the app's menus")
        }
    }

    /// Evidence must describe the requested change, not merely a different
    /// title, a repaint, or the absence of an error from AXPress.
    func proof(_ s: Screen, id: Int?) -> (() -> String?)? {
        switch self {
        case .playback(let action, let other):
            return {
                guard let control = try? self.player(s), control.row.id == id, !control.requested else { return nil }
                return "The player changed from \(action) to \(other)."
            }
        case .menu(.terminal, _, "New Tab"):
            let original = Set(s.tabs.map(\.id))
            guard !s.partial, !original.isEmpty else { return nil }
            return {
                let now = s.tabs
                guard !s.partial, now.count == original.count + 1, original.isSubset(of: now.map(\.id)),
                      now.filter({ $0.selected == true }).count == 1,
                      now.contains(where: { $0.selected == true && !original.contains($0.id) }) else { return nil }
                return "A new Terminal tab is selected."
            }
        case .menu(.godot, _, _):
            func running() -> Bool {
                s.rows.contains { $0.kind == .button && !$0.web && $0.enabled && ["Stop Running Project", "Stop Running Project (F8)"].contains($0.label) }
            }
            guard !s.partial, !running() else { return nil }
            return { !s.partial && running() ? "Godot now shows Stop Running Project." : nil }
        case .menu(.code, _, "New Terminal"):
            let before = Set(s.rows.map(\.id))
            guard !s.partial else { return nil }
            return {
                guard !s.partial, let box = s.focused(), box.kind.holdsText, !before.contains(box.id),
                      ["terminal", "terminal input"].contains(Words.joined(box.label)) else { return nil }
                return "A new terminal input has focus in VS Code."
            }
        default: return nil
        }
    }
}

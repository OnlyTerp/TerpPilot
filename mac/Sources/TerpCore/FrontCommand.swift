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

    private static let terminal = Rule(#"(?:(?:open(?: up)?|make|start|create|give me|launch|bring up|add) )?(?:me )?(?:(?:a|another|one more|a fresh|a brand new) )?(?:new )?(?:(?:apple |mac )?terminal )?(tab|window)(?: (?:here|in (?:apple )?terminal|for me))?"#)
    private static let integrated = Rule(#"(?:(?:open(?: up)?|start|create|make|add|give me|launch|spawn|bring up|fire up|show) )?(?:me )?(?:(?:a|another|one more|the|a fresh|a brand new) )?(?:new )?(?:integrated |built in |embedded )?terminal(?: (?:tab|session|panel|instance))?(?: (?:here|for this project|in this window))?"#)
    private static let palette = Rule(#"(?:(?:open|bring up|show|launch) )?(?:the )?command palette"#)
    private static let definition = Rule(#"(?:go|jump|take me) to (?:the |its )?definition|(?:jump|go) to where (?:this|the) (?:function|symbol) is defined"#)
    private static let run = Rule(#"(?:start|run|launch|play|test)(?: up)?(?: (?:the|my|this|our))?(?: (?:whole|entire|current|active|open|full|main|godot))* (project|game|scene|it)(?: (?:here|from the start|from the beginning))?"#)
    private static let video = Rule(#"(pause|play|resume|mute|unmute) (?:(?:the|my|this|that|current|currently playing|active|open|playing|browser|web|page|youtube|embedded|foreground|html5) )*video(?: (?:playback|that's playing|that is playing|playing|here|on (?:the|this|my) page|in (?:the|my|this) (?:current |active |browser )?(?:browser|tab|window)))?"#)
    private static let codeName = Rule(#"^(?:in )?(?:vs ?code|visual studio code) | (?:in|inside|on|within) (?:vs ?code|visual studio code)$"#)
    private static let godotName = Rule(#"^(?:in )?godot | (?:in|with|using|on) godot$"#)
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
            if command != "terminal", integrated.full(command) != nil { return .menu(.code, "Terminal", "New Terminal") }
            if palette.full(command) != nil { return .menu(.code, "View", "Command Palette") }
            if definition.full(command) != nil { return .menu(.code, "Go", "Go to Definition") }
        }
        if App.terminal.matches(bundle) || said.contains("terminal ") || said.hasSuffix("in terminal") {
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

    func changed(_ s: Screen, id: Int?) -> Bool {
        guard let control = try? player(s) else { return false }
        return control.row.id == id && !control.requested
    }
}
